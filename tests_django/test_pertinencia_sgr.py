from datetime import date

import pytest
from django.urls import reverse
from django.utils import timezone

from gestion.integrado import contar_realizadas
from gestion.models import ActividadSGR, GestionTubo
from tests_django.test_evidencias_galeria import foto


@pytest.fixture
def actividad(mundo, monkeypatch):
    monkeypatch.setattr(timezone, 'localdate', lambda: date(2026, 10, 1))
    mundo['meta_a'].meta_cantidad = 10
    mundo['meta_a'].ponderador = 100
    mundo['meta_a'].save()
    return ActividadSGR.objects.create(
        delegacion=mundo['a'], responsable=mundo['users']['editor_a'], item=mundo['meta_a'],
        cargo='administrativo', fecha=date(2026, 9, 30), descripcion='Visita de ensayo',
        solicitante_nombre='Persona ficticia', solicitante_telefono='912345678',
    )


def test_exclusion_y_acreditacion_corrigen_resultados_y_guardan_historial(client, mundo, actividad):
    coordinador = mundo['users']['coordinador']
    client.force_login(coordinador)
    revision = reverse('gestion:actividad_pertinencia', args=[actividad.pk])
    param = {'anio': 2026, 'trimestre': 3, 'responsable': actividad.responsable_id}
    resultados = reverse('gestion:resultados_sgr')
    original = client.get(resultados, param)
    assert original.context['total'] == 10
    assert revision in original.content.decode()

    datos = {'estado': 'excluida', 'motivo': 'La visita no se realizó.'}
    assert client.post(revision, {**datos, 'motivo': '   '}).status_code == 200
    assert not actividad.revisiones_pertinencia.exists()
    assert client.post(revision, datos).status_code == 302
    corregido = client.get(resultados, param)
    assert corregido.context['total'] == 0
    assert corregido.context['resultados'][0]['cantidad'] == 0
    assert client.post(revision, datos).status_code == 200
    anterior = actividad.revisiones_pertinencia.get()
    assert (anterior.autor, anterior.estado_anterior, anterior.estado, anterior.motivo) == (
        coordinador, 'sin_revision', 'excluida', datos['motivo'],
    )

    assert client.post(revision, {'estado': 'acreditada', 'motivo': 'Acta de visita contrastada.'}).status_code == 302
    assert client.get(resultados, param).context['total'] == 10
    actividad.refresh_from_db()
    assert actividad.pertinencia == 'acreditada'
    ultima = actividad.revisiones_pertinencia.first()
    assert ultima.fecha >= anterior.fecha and ultima.estado_anterior == 'excluida'

    client.force_login(actividad.responsable)
    consulta = client.get(revision)
    assert consulta.status_code == 200 and datos['motivo'] in consulta.content.decode()
    assert 'Guardar decisión' not in consulta.content.decode()


def test_aprobar_foto_no_rehabilita_actividad_excluida(client, mundo, actividad, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    gestion = GestionTubo.objects.create(
        delegacion=actividad.delegacion, responsable=actividad.responsable, nombre='Compromiso de ensayo',
        fecha_solicitud=actividad.fecha, solicitante='Persona ficticia', solicitante_telefono='912345678',
        estado='Realizado', exige_evidencia=True,
    )
    ActividadSGR.objects.filter(pk=actividad.pk).update(gestion_tubo=gestion)
    client.force_login(actividad.responsable)
    assert client.post(reverse('gestion:evidencia_enviar', args=['actividad', actividad.pk]),
                       {'archivo': foto(), 'descripcion': 'Respaldo de ensayo'}).status_code == 302

    client.force_login(mundo['users']['coordinador'])
    evidencia = reverse('gestion:evidencia_detalle', args=[actividad.evidencias.get().pk])
    revision = reverse('gestion:actividad_pertinencia', args=[actividad.pk])
    assert revision in client.get(evidencia).content.decode()
    assert client.post(evidencia, {'estado': 'aprobada'}).status_code == 302
    assert contar_realizadas([gestion]) == 1
    assert client.post(revision, {'estado': 'excluida', 'motivo': 'El respaldo corresponde a otra tarea.'}).status_code == 302
    actividad.refresh_from_db()
    assert actividad.verificacion == 'valida' and not actividad.puntuable
    assert contar_realizadas([gestion]) == 0
    assert client.post(revision, {'estado': 'acreditada', 'motivo': 'Se confirmó el trabajo en terreno.'}).status_code == 302
    assert contar_realizadas([gestion]) == 1


def test_autorrevision_delegacion_y_periodo_cerrado(client, mundo, actividad):
    revision = reverse('gestion:actividad_pertinencia', args=[actividad.pk])
    datos = {'estado': 'excluida', 'motivo': 'No hubo trabajo realizado.'}
    client.force_login(actividad.responsable)
    assert client.post(revision, datos).status_code == 403
    client.force_login(mundo['users']['admin_a'])
    assert client.post(revision, datos).status_code == 403
    client.force_login(mundo['users']['coordinador'])
    session = client.session
    session['active_delegation_id'] = mundo['b'].pk
    session.save()
    assert client.post(revision, datos).status_code == 404
    session = client.session
    session['active_delegation_id'] = mundo['a'].pk
    session.save()

    assert client.post(reverse('gestion:gestionar_periodo'), {
        'anio': 2026, 'trimestre': 3, 'responsable': actividad.responsable_id,
        'accion': 'cierre', 'motivo': 'Cierre de ensayo',
    }).status_code == 302
    rechazo = client.post(revision, datos)
    assert 'está cerrado' in rechazo.content.decode()
    assert not actividad.revisiones_pertinencia.exists()
    actividad.refresh_from_db()
    assert actividad.pertinencia == 'sin_revision'
