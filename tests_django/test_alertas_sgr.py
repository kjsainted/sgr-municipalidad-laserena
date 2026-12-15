from datetime import date, datetime, timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from gestion.alertas import actualizar_alertas
from gestion.models import (ActividadSGR, AlertaSGR, AusenciaSGR, Carta, Evidencia, GestionTubo,
                            PoliticaAlertasSGR)
from tests_django.test_evidencias_galeria import foto


pytestmark = pytest.mark.django_db
HOY = date(2026, 12, 15)


@pytest.fixture
def casos_alertas(mundo, settings, tmp_path, monkeypatch):
    settings.MEDIA_ROOT = tmp_path
    fecha_local = timezone.localdate
    nacimiento_actividad = date(2026, 12, 4)
    monkeypatch.setattr(timezone, 'localdate', lambda valor=None: nacimiento_actividad if valor is None else fecha_local(valor))
    responsable = mundo['users']['editor_a']
    responsable.date_joined = timezone.make_aware(datetime(2026, 9, 1, 12))
    responsable.save(update_fields=['date_joined'])
    responsable.perfil.cargo_sgr = 'administrativo'
    responsable.perfil.save(update_fields=['cargo_sgr'])
    actividad = ActividadSGR.objects.create(
        delegacion=mundo['a'], responsable=responsable, cargo='administrativo', item=mundo['meta_a'],
        fecha=nacimiento_actividad, descripcion='Visita de prueba',
        solicitante_nombre='Persona de prueba', solicitante_telefono='912345678', verificacion='pendiente',
    )
    monkeypatch.setattr(timezone, 'localdate', lambda valor=None: HOY if valor is None else fecha_local(valor))
    gestion = GestionTubo.objects.create(
        delegacion=mundo['a'], responsable=responsable, nombre='Visita vecinal',
        fecha_solicitud=date(2026, 12, 8), fecha_compromiso=date(2026, 12, 13), solicitante='Persona de prueba',
    )
    Carta.objects.create(
        delegacion=mundo['a'], encargado=responsable, nombre='Carta de prueba',
        numero_ingreso='123', fecha_actividad=HOY,
    )
    anterior = Evidencia.objects.create(actividad=actividad, autor=responsable, archivo=foto(), descripcion='Anterior')
    nueva = Evidencia.objects.create(actividad=actividad, autor=responsable, archivo=foto(), descripcion='Actual')
    return gestion, anterior, nueva


def test_genera_alertas_vigentes_y_conserva_el_historial(mundo, casos_alertas):
    gestion, anterior, nueva = casos_alertas
    coordinador = mundo['users']['coordinador']
    assert actualizar_alertas(mundo['a'], HOY, simular=True) == (10, 0)
    assert not AlertaSGR.objects.exists()
    assert actualizar_alertas(mundo['a'], HOY) == (10, 0)
    assert actualizar_alertas(mundo['a'], HOY) == (0, 0)
    propias = AlertaSGR.objects.filter(destinatario=coordinador, activa=True)
    assert set(propias.values_list('tipo', flat=True)) == set(AlertaSGR.Tipo.values)
    aviso_evidencia = propias.get(tipo=AlertaSGR.Tipo.EVIDENCIA)
    assert aviso_evidencia.responsable == nueva.autor
    assert aviso_evidencia.detectada_en and aviso_evidencia.motivo
    assert aviso_evidencia.enlace == reverse('gestion:evidencia_detalle', args=[nueva.pk])
    assert not AlertaSGR.objects.filter(enlace=reverse('gestion:evidencia_detalle', args=[anterior.pk])).exists()
    aviso_tubo = propias.get(origen=AlertaSGR.Origen.TUBO)
    gestion.estado = 'Realizado'
    gestion.save(update_fields=['estado'])
    assert actualizar_alertas(mundo['a'], HOY) == (0, 2)
    aviso_tubo.refresh_from_db()
    assert aviso_tubo.resuelta_en and aviso_tubo.activa is None
    gestion.estado = 'Pendiente'
    gestion.save(update_fields=['estado'])
    assert actualizar_alertas(mundo['a'], HOY) == (2, 0)
    assert AlertaSGR.objects.filter(destinatario=coordinador, clave=aviso_tubo.clave).count() == 2


def test_bandeja_y_revision_respetan_destinatario_y_ambito(client, mundo, casos_alertas):
    actualizar_alertas(mundo['a'], HOY)
    coordinador, delegado = mundo['users']['coordinador'], mundo['users']['admin_a']
    propia = AlertaSGR.objects.filter(destinatario=coordinador).first()
    ajena = AlertaSGR.objects.get(destinatario=delegado, clave=propia.clave)
    client.force_login(coordinador)
    bandeja = reverse('gestion:alertas')
    assert client.get(bandeja).context['pendientes'] == 5
    assert client.post(reverse('gestion:alerta_revisar', args=[ajena.pk])).status_code == 404
    assert client.get(reverse('gestion:alerta_revisar', args=[propia.pk])).status_code == 405
    assert client.post(reverse('gestion:alerta_revisar', args=[propia.pk])).status_code == 302
    propia.refresh_from_db()
    revisada = propia.revisada_en
    assert revisada and propia.activa
    assert client.post(reverse('gestion:alerta_revisar', args=[propia.pk])).status_code == 302
    propia.refresh_from_db()
    assert propia.revisada_en == revisada and AlertaSGR.objects.filter(destinatario=coordinador).count() == 5
    assert client.get(bandeja).context['pendientes'] == 4
    assert 'Revisada' in client.get(bandeja, {'estado': 'historial'}).content.decode()
    ajena.refresh_from_db()
    assert ajena.revisada_en is None

    sesion = client.session
    sesion['active_delegation_id'] = mundo['b'].pk
    sesion.save()
    assert client.get(bandeja).context['pendientes'] == 0
    assert client.post(reverse('gestion:alerta_revisar', args=[propia.pk])).status_code == 404
    client.force_login(mundo['users']['cliente_1'])
    assert client.get(bandeja).status_code == 403


def test_configuracion_se_aplica_desde_su_vigencia_y_queda_auditada(client, mundo, casos_alertas):
    coordinador, delegado = mundo['users']['coordinador'], mundo['users']['admin_a']
    url = reverse('gestion:alertas_configurar')
    manana = HOY + timedelta(days=1)
    datos = {
        'delegacion': mundo['a'].pk, 'audiencia': 'coordinacion',
        'dias_sin_registro': 20, 'umbral_avance': 75, 'vigente_desde': manana,
    }
    client.force_login(delegado)
    assert client.post(url, datos).status_code == 403
    client.force_login(coordinador)
    assert client.post(url, {**datos, 'vigente_desde': HOY - timedelta(days=1)}).status_code == 200
    assert not PoliticaAlertasSGR.objects.exists()
    assert client.post(url, datos).status_code == 302
    politica = PoliticaAlertasSGR.objects.get()
    assert politica.autor == coordinador and politica.creada_en and politica.vigente_desde == manana
    assert actualizar_alertas(mundo['a'], HOY) == (10, 0)
    actualizar_alertas(mundo['a'], manana)
    vigentes = AlertaSGR.objects.filter(activa=True)
    assert not vigentes.filter(destinatario=delegado).exists()
    assert not vigentes.filter(tipo=AlertaSGR.Tipo.INACTIVIDAD).exists()
    assert vigentes.get(tipo=AlertaSGR.Tipo.AVANCE).politica == politica
    assert AlertaSGR.objects.filter(destinatario=delegado, activa__isnull=True).count() == 5
    assert 'Coordinación' in client.get(url).content.decode()


def test_ausencias_justificadas_no_generan_alerta_por_falta_de_registros(mundo, casos_alertas):
    AusenciaSGR.objects.create(
        delegacion=mundo['a'], responsable=mundo['users']['editor_a'], registrado_por=mundo['users']['admin_a'],
        desde=date(2026, 12, 7), hasta=date(2026, 12, 14), motivo='vacaciones',
    )
    salida = StringIO()
    call_command('generar_alertas', delegacion=mundo['a'].pk, stdout=salida)
    assert '8 nuevas, 0 resueltas' in salida.getvalue()
    assert not AlertaSGR.objects.filter(tipo=AlertaSGR.Tipo.INACTIVIDAD).exists()
