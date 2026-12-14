"""Brechas de la auditoría del 14-12: colores coherentes, metas del Coordinador, fecha de compromiso,
folio al guardar, privacidad en Resultados SGR y evidencia visible desde la actividad."""
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from gestion.models import ActividadSGR, Atencion, AusenciaSGR, GestionTubo, ItemMeta, ReclamoSGR

pytestmark = pytest.mark.django_db


def periodo(mundo, user):
    hoy = timezone.localdate()
    return {'anio': hoy.year, 'trimestre': (hoy.month - 1) // 3 + 1, 'responsable': user.pk}


def actividad(mundo, user=None, **extra):
    datos = dict(delegacion=mundo['a'], responsable=user or mundo['users']['editor_a'], item=mundo['meta_a'],
                 cargo='social', fecha=timezone.localdate(), descripcion='Visita municipal',
                 solicitante_nombre='Camila Rojas', solicitante_telefono='912345678')
    datos.update(extra)
    return ActividadSGR.objects.create(**datos)


# RN-008 / HU-16: el color del cumplimiento por ítem usa la misma regla que el semáforo del funcionario.
def test_color_por_item_sigue_la_regla_del_semaforo(client, mundo):
    ItemMeta.objects.filter(pk=mundo['meta_a'].pk).update(meta_cantidad=40, ponderador=100)
    actividad(mundo)
    client.force_login(mundo['users']['editor_a'])
    respuesta = client.get(reverse('gestion:resultados_sgr'), periodo(mundo, mundo['users']['editor_a']))
    luz = respuesta.context['detalle']['semaforo']
    html = respuesta.content.decode()
    for fila in respuesta.context['resultados']:
        if fila['porcentaje'] is None:
            continue
        esperado = ('verde' if fila['porcentaje'] >= luz['objetivo']
                    else 'naranjo' if fila['porcentaje'] >= luz['umbral'] else 'rojo')
        assert fila['color'] == esperado
        assert f'sgr-sem-{esperado}' in html
    assert 'sgr-sem-amarillo' not in html


# HU-04 / HU-05: el Coordinador configura metas; el Operador no.
def test_coordinador_configura_metas_y_operador_no(client, mundo):
    url = reverse('gestion:meta_configurar', args=[mundo['meta_a'].pk])
    client.force_login(mundo['users']['coordinador'])
    assert client.get(url).status_code == 200
    respuesta = client.get(reverse('gestion:resultados_sgr'), periodo(mundo, mundo['users']['editor_a']))
    assert url in respuesta.content.decode()
    client.force_login(mundo['users']['editor_a'])
    assert client.get(url).status_code == 403


# RF-017 / RF-019 / HU-02: todo compromiso del tubo tiene fecha y por eso puede vencer.
def test_tubo_exige_fecha_de_compromiso(client, mundo):
    client.force_login(mundo['users']['editor_a'])
    datos = {'nombre': 'Poda en pasaje', 'origen': 'EXT', 'solicitante': 'Camila Rojas',
             'solicitante_telefono': '912345678', 'responsable': mundo['users']['editor_a'].pk,
             'fecha_solicitud': timezone.localdate().isoformat()}
    respuesta = client.post(reverse('gestion:crear', args=['tubo']), datos)
    assert respuesta.status_code == 200 and respuesta.context['form'].errors.get('fecha_compromiso')


def test_actividad_que_ingresa_al_tubo_lleva_fecha_de_compromiso(client, mundo):
    client.force_login(mundo['users']['editor_a'])
    hoy = timezone.localdate()
    base = {'item': mundo['meta_a'].pk, 'cargo': 'social', 'fecha': hoy.isoformat(), 'es_accion': 'on',
            'descripcion': 'Solicitud de poda en pasaje', 'solicitante_nombre': 'Vecina',
            'solicitante_telefono': '912345678', 'ingresar_tubo': 'on'}
    respuesta = client.post(reverse('gestion:actividad_crear'), base)
    assert respuesta.status_code == 200 and respuesta.context['form'].errors.get('fecha_compromiso_tubo')
    plazo = hoy + timedelta(days=7)
    respuesta = client.post(reverse('gestion:actividad_crear'), {**base, 'fecha_compromiso_tubo': plazo.isoformat()},
                            follow=True)
    gestion = GestionTubo.objects.get()
    assert gestion.fecha_compromiso == plazo
    mensaje = ' '.join(str(m) for m in respuesta.context['messages'])
    assert ActividadSGR.objects.get().codigo in mensaje and gestion.codigo in mensaje


# SIN-ID-3-47: al guardar se muestra el identificador de la atención.
def test_guardar_atencion_muestra_el_folio(client, mundo):
    client.force_login(mundo['users']['editor_a'])
    respuesta = client.post(reverse('gestion:crear', args=['atenciones']), {
        'solicitante_nombre': 'Camila Rojas', 'solicitante_rut': '12345678-5', 'tipo': mundo['tipo_a'].pk,
        'subatencion': mundo['sub_a'].pk, 'descripcion': 'Solicitud de prueba', 'estado': 'Ingresada'}, follow=True)
    folio = Atencion.objects.latest('pk').folio
    assert folio in ' '.join(str(m) for m in respuesta.context['messages'])


# RNF-005 / RNF-009: ausencias, reclamos y el aviso a RRHH de un colega no se muestran a un Operador.
def test_operador_no_ve_datos_sensibles_de_un_colega(client, mundo):
    colega = mundo['users']['admin_a']
    hoy = timezone.localdate()
    AusenciaSGR.objects.create(delegacion=mundo['a'], responsable=colega, desde=hoy, hasta=hoy,
                               motivo='licencia', registrado_por=mundo['users']['coordinador'])
    ReclamoSGR.objects.create(delegacion=mundo['a'], responsable=colega, fecha=hoy, usuario_nombre='Vecino',
                              situacion='Reclamo escrito de prueba', medio_escrito='correo', registrado_por=mundo['users']['coordinador'])
    client.force_login(mundo['users']['editor_a'])
    html = client.get(reverse('gestion:resultados_sgr'), periodo(mundo, colega)).content.decode()
    assert 'Ausencias del período' not in html and 'Reclamo escrito de prueba' not in html
    client.force_login(mundo['users']['coordinador'])
    html = client.get(reverse('gestion:resultados_sgr'), periodo(mundo, colega)).content.decode()
    assert 'Reclamo escrito de prueba' in html


# RF-012 / HU-06: la evidencia de una actividad se abre desde su fila; HU-18: del total al detalle.
def test_resultados_enlazan_evidencia_y_detalle_por_funcionario(client, mundo, settings, tmp_path):
    from tests_django.test_evidencias_galeria import foto
    settings.MEDIA_ROOT = tmp_path
    registro = actividad(mundo)
    client.force_login(mundo['users']['editor_a'])
    assert client.post(reverse('gestion:evidencia_enviar', args=['actividad', registro.pk]),
                       {'archivo': foto(), 'descripcion': 'Visita en terreno'}).status_code == 302
    evidencia = registro.evidencias.get()
    client.force_login(mundo['users']['coordinador'])
    html = client.get(reverse('gestion:resultados_sgr'), periodo(mundo, mundo['users']['editor_a'])).content.decode()
    assert reverse('gestion:evidencia_detalle', args=[evidencia.pk]) in html
    assert f"responsable={mundo['users']['admin_a'].pk}" in html
