from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from cuentas.models import Perfil
from gestion.models import ActividadSGR, GestionTubo, MovimientoPeriodoSGR, PeriodoSGR
from tests_django.test_evidencias_galeria import foto


pytestmark = pytest.mark.django_db


@pytest.fixture
def trimestre_cerrable(mundo, monkeypatch):
    monkeypatch.setattr(timezone, 'localdate', lambda: date(2026, 10, 1))
    item = mundo['meta_a']
    item.meta_cantidad = 10
    item.ponderador = 100
    item.save()
    responsable = mundo['users']['editor_a']
    actividad = ActividadSGR.objects.create(
        delegacion=mundo['a'], responsable=responsable, item=item, cargo='administrativo',
        fecha=date(2026, 9, 30), descripcion='Atención de prueba', solicitante_nombre='Persona ficticia',
        solicitante_telefono='912345678',
    )
    datos = {'anio': 2026, 'trimestre': 3, 'responsable': responsable.pk}
    return actividad, datos


def cambiar(client, datos, accion, motivo='Motivo de Coordinación'):
    return client.post(reverse('gestion:gestionar_periodo'), {**datos, 'accion': accion, 'motivo': motivo})


def test_cierre_congela_las_metas_y_la_reapertura_conserva_la_copia(client, mundo, trimestre_cerrable):
    _, datos = trimestre_cerrable
    coordinador = mundo['users']['coordinador']
    client.force_login(coordinador)
    url = reverse('gestion:resultados_sgr')
    assert client.get(url, datos).context['total'] == Decimal(10)
    assert cambiar(client, datos, 'cierre').status_code == 302
    periodo = PeriodoSGR.objects.get(delegacion=mundo['a'])
    assert periodo.cerrado
    cierre = periodo.movimientos.get()
    assert cierre.autor == coordinador
    assert cierre.motivo == 'Motivo de Coordinación'

    item = mundo['meta_a']
    assert client.post(reverse('gestion:meta_configurar', args=[item.pk]), {
        'indicador': 'cantidad', 'meta_cantidad': 20, 'ponderador': 100, 'cargo_sgr': '',
    }).status_code == 302
    assert item.__class__.objects.get(pk=item.pk).meta_cantidad == 20
    congelada = client.get(url, datos)
    assert congelada.context['cierre'] == cierre
    assert Decimal(congelada.context['detalle_cerrado']['porcentaje']) == 10
    assert congelada.context['detalle_cerrado']['indicadores'][0]['meta']['cantidad'] == 10
    assert 'Copia del cierre' in congelada.content.decode()
    assert cambiar(client, datos, 'cierre').status_code == 302
    assert periodo.movimientos.count() == 1
    assert cambiar(client, datos, 'reapertura', '').status_code == 302
    assert periodo.movimientos.count() == 1

    assert cambiar(client, datos, 'reapertura', 'Rectificación autorizada').status_code == 302
    periodo.refresh_from_db()
    assert not periodo.cerrado
    reapertura = periodo.movimientos.first()
    assert reapertura.accion == MovimientoPeriodoSGR.Accion.REAPERTURA
    assert reapertura.autor == coordinador and reapertura.motivo == 'Rectificación autorizada'
    assert client.get(url, datos).context['total'] == 5
    anterior = client.get(url, {**datos, 'cierre': cierre.pk})
    assert Decimal(anterior.context['detalle_cerrado']['porcentaje']) == 10


def test_periodo_cerrado_impide_cambios_en_registros_y_evidencia(client, mundo, trimestre_cerrable, settings, tmp_path):
    actividad, datos = trimestre_cerrable
    settings.MEDIA_ROOT = tmp_path
    coordinador = mundo['users']['coordinador']
    funcionario = actividad.responsable
    gestion = GestionTubo.objects.create(
        delegacion=actividad.delegacion, responsable=funcionario, nombre='Gestión de prueba',
        fecha_solicitud=actividad.fecha, solicitante='Persona ficticia', solicitante_telefono='912345678',
    )
    client.force_login(funcionario)
    adjuntar = reverse('gestion:evidencia_enviar', args=['actividad', actividad.pk])
    assert client.post(adjuntar, {'archivo': foto(), 'descripcion': 'Visita realizada'}).status_code == 302
    evidencia = actividad.evidencias.get()

    client.force_login(coordinador)
    assert cambiar(client, datos, 'cierre').status_code == 302
    revision = client.post(reverse('gestion:evidencia_detalle', args=[evidencia.pk]), {'estado': 'aprobada'})
    assert 'está cerrado' in revision.content.decode()
    evidencia.refresh_from_db()
    assert evidencia.estado == 'pendiente'
    assert client.post(reverse('gestion:archivar', args=['tubo', gestion.pk])).status_code == 302
    gestion.refresh_from_db()
    assert gestion.deleted_at is None

    client.force_login(funcionario)
    intento = client.post(adjuntar, {'archivo': foto(), 'descripcion': 'Otro respaldo'})
    assert 'está cerrado' in intento.content.decode()
    assert actividad.evidencias.count() == 1
    assert client.post(reverse('gestion:tubo_mover', args=[gestion.pk]), {'desde': 'Ingresado'}).status_code == 302
    gestion.refresh_from_db()
    assert gestion.estado == 'Ingresado' and not gestion.historial_estados.exists()

    registrar = reverse('gestion:actividad_crear')
    campos = {'cargo': 'administrativo', 'item': actividad.item_id, 'fecha': '2026-09-30',
              'descripcion': 'Registro adicional', 'solicitante_nombre': 'Persona ficticia',
              'solicitante_telefono': '912345678', 'es_accion': 'on'}
    response = client.post(registrar, campos)
    assert 'está cerrado' in response.content.decode()
    assert client.post(registrar, {**campos, 'fecha': '2026-10-01'}).status_code == 302
    assert ActividadSGR.objects.filter(descripcion='Registro adicional', fecha=date(2026, 10, 1)).exists()

    client.force_login(coordinador)
    assert cambiar(client, datos, 'reapertura').status_code == 302
    assert client.post(reverse('gestion:evidencia_detalle', args=[evidencia.pk]), {'estado': 'aprobada'}).status_code == 302
    evidencia.refresh_from_db()
    assert evidencia.estado == 'aprobada'


def test_gestion_del_periodo_respeta_el_rol_y_la_delegacion_activa(client, mundo, trimestre_cerrable):
    _, datos = trimestre_cerrable
    client.force_login(mundo['users']['admin_a'])
    assert cambiar(client, datos, 'cierre').status_code == 403
    client.force_login(mundo['users']['coordinador'])
    sesion = client.session
    sesion['active_delegation_id'] = mundo['a'].pk
    sesion.save()
    assert cambiar(client, {**datos, 'responsable': mundo['users']['lector_b'].pk}, 'cierre').status_code == 302
    assert not PeriodoSGR.objects.exists()
    assert cambiar(client, {**datos, 'trimestre': 4}, 'cierre').status_code == 302
    assert not PeriodoSGR.objects.exists()
    assert cambiar(client, datos, 'cierre').status_code == 302
    assert PeriodoSGR.objects.get().delegacion == mundo['a']

    client.force_login(mundo['users']['lector_b'])
    response = client.get(reverse('gestion:resultados_sgr'), datos)
    assert response.status_code == 200
    assert 'Copia del cierre' not in response.content.decode()


def test_coordinacion_puede_reabrir_aunque_no_queden_funcionarios_en_la_delegacion(client, mundo, trimestre_cerrable):
    _, datos = trimestre_cerrable
    client.force_login(mundo['users']['coordinador'])
    assert cambiar(client, datos, 'cierre').status_code == 302
    periodo = PeriodoSGR.objects.get()
    Perfil.objects.filter(delegacion=mundo['a']).update(delegacion=mundo['b'])

    url = reverse('gestion:gestionar_periodo')
    assert 'Centro' in client.get(url).content.decode()
    assert client.post(url, {'periodo': periodo.pk, 'motivo': 'Rectificación administrativa'}).status_code == 302
    periodo.refresh_from_db()
    assert not periodo.cerrado
    assert periodo.movimientos.first().motivo == 'Rectificación administrativa'
