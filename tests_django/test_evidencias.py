from io import BytesIO
from random import Random

import pytest
from PIL import Image
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from gestion.models import ActividadSGR, Evidencia, GestionTubo

pytestmark = pytest.mark.django_db


def photo(name='respaldo.png'):
    stream = BytesIO()
    Image.new('RGB', (80, 60), '#8b1d19').save(stream, 'PNG')
    return SimpleUploadedFile(name, stream.getvalue(), 'image/png')


@pytest.fixture
def actividad(mundo, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return ActividadSGR.objects.create(delegacion=mundo['a'], responsable=mundo['users']['editor_a'],
        item=mundo['meta_a'], cargo='social', fecha=timezone.localdate(), descripcion='Visita municipal',
        solicitante_nombre='Camila Rojas', solicitante_telefono='912345678')


def enviar(client, actividad):
    response = client.post(reverse('gestion:evidencia_enviar', args=['actividad', actividad.pk]),
        {'archivo': photo(), 'descripcion': 'Visita realizada en terreno'})
    assert response.status_code == 302
    return Evidencia.objects.latest('pk')


def test_envio_revision_y_puntaje(client, mundo, actividad):
    client.force_login(mundo['users']['editor_a'])
    e = enviar(client, actividad)
    actividad.refresh_from_db()
    assert e.estado == 'pendiente' and not actividad.puntuable
    assert e.autor == mundo['users']['editor_a']
    assert e.archivo.storage.exists(e.archivo.name)
    with pytest.raises(ValueError):
        _ = e.archivo.url
    client.force_login(mundo['users']['coordinador'])
    r = client.post(reverse('gestion:evidencia_detalle', args=[e.pk]), {'estado': 'aprobada', 'motivo': 'Conforme'})
    assert r.status_code == 302
    e.refresh_from_db(); actividad.refresh_from_db()
    assert e.estado == 'aprobada' and e.revisado_por == mundo['users']['coordinador']
    assert e.revisado_en and actividad.puntuable


def test_rechazo_motivo_reenvio_y_decision_inmutable(client, mundo, actividad):
    client.force_login(mundo['users']['editor_a']); e = enviar(client, actividad)
    client.force_login(mundo['users']['coordinador'])
    url = reverse('gestion:evidencia_detalle', args=[e.pk])
    assert client.post(url, {'estado': 'rechazada'}).context['form'].errors
    assert client.post(url, {'estado': 'rechazada', 'motivo': 'Repetir foto legible'}).status_code == 302
    assert client.post(url, {'estado': 'aprobada'}).status_code == 403
    client.force_login(mundo['users']['editor_a']); nuevo = enviar(client, actividad)
    assert nuevo.pk != e.pk
    e.refresh_from_db(); actividad.refresh_from_db()
    assert e.estado == 'rechazada' and e.motivo == 'Repetir foto legible'
    assert actividad.verificacion == 'pendiente'


@pytest.mark.parametrize('alias', ['lector_b', 'cliente_1', 'cliente_2'])
def test_aislamiento_archivos_y_detalle(client, mundo, actividad, alias):
    client.force_login(mundo['users']['editor_a']); e = enviar(client, actividad)
    client.force_login(mundo['users'][alias])
    for name in ('evidencia_archivo', 'evidencia_detalle'):
        assert client.get(reverse('gestion:' + name, args=[e.pk])).status_code in (403, 404)


@pytest.mark.parametrize('alias', ['admin_a', 'lector_a', 'editor_a'])
def test_solo_coordinador_revisa(client, mundo, actividad, alias):
    client.force_login(mundo['users']['editor_a']); e = enviar(client, actividad)
    client.force_login(mundo['users'][alias])
    assert client.post(reverse('gestion:evidencia_detalle', args=[e.pk]), {'estado': 'aprobada'}).status_code == 403


def test_no_autorrevision_incluso_con_permiso(client, mundo, actividad):
    actor = mundo['users']['editor_a']
    actor.user_permissions.add(Permission.objects.get(codename='revisar_evidencia'))
    client.force_login(actor); e = enviar(client, actividad)
    assert client.post(reverse('gestion:evidencia_detalle', args=[e.pk]), {'estado': 'aprobada'}).status_code == 403


def test_no_se_puede_aprobar_envio_antiguo(client, mundo, actividad):
    client.force_login(mundo['users']['editor_a']); old = enviar(client, actividad); new = enviar(client, actividad)
    client.force_login(mundo['users']['coordinador'])
    assert client.post(reverse('gestion:evidencia_detalle', args=[old.pk]), {'estado': 'aprobada'}).status_code == 403
    assert client.post(reverse('gestion:evidencia_detalle', args=[new.pk]), {'estado': 'aprobada'}).status_code == 302


@pytest.mark.parametrize('upload', [lambda: SimpleUploadedFile('foto.png', b'<script>alert(1)</script>', 'image/png'),
                                  lambda: SimpleUploadedFile('foto.png', b'x' * (5 * 1024 * 1024 + 1), 'image/png')])
def test_archivo_falso_o_grande_rechazado(client, mundo, actividad, upload):
    client.force_login(mundo['users']['editor_a'])
    r = client.post(reverse('gestion:evidencia_enviar', args=['actividad', actividad.pk]),
                    {'archivo': upload(), 'descripcion': 'Visita municipal'})
    assert r.status_code == 200 and 'archivo' in r.context['form'].errors
    assert Evidencia.objects.count() == 0


def test_foto_de_entre_2_y_5_mib_se_acepta(client, mundo, actividad):
    lado = 1100
    stream = BytesIO()
    Image.frombytes('RGB', (lado, lado), Random(5).randbytes(lado * lado * 3)).save(stream, 'PNG')
    assert 3 * 1024 * 1024 < len(stream.getvalue()) < 5 * 1024 * 1024
    client.force_login(mundo['users']['editor_a'])
    r = client.post(reverse('gestion:evidencia_enviar', args=['actividad', actividad.pk]),
        {'archivo': SimpleUploadedFile('foto.png', stream.getvalue(), 'image/png'), 'descripcion': 'Visita municipal'})
    assert r.status_code == 302
    evidencia = Evidencia.objects.get()
    assert 3 * 1024 * 1024 < evidencia.archivo.size < 5 * 1024 * 1024


def test_nombres_aleatorios_y_escape_xss(client, mundo, actividad):
    client.force_login(mundo['users']['editor_a'])
    text = '<script>alert("XSS")</script>'
    r = client.post(reverse('gestion:evidencia_enviar', args=['actividad', actividad.pk]),
        {'archivo': photo('ubicacion-privada.png'), 'descripcion': text, 'estado': 'aprobada', 'autor': mundo['users']['coordinador'].pk})
    e = Evidencia.objects.get()
    assert 'ubicacion-privada' not in e.archivo.name and e.estado == 'pendiente'
    html = client.get(r.url).content.decode()
    assert text not in html and '&lt;script&gt;' in html


def test_csrf_y_get_no_modifican(client, mundo, actividad):
    client.force_login(mundo['users']['editor_a']); e = enviar(client, actividad)
    secure = Client(enforce_csrf_checks=True); secure.force_login(mundo['users']['coordinador'])
    url = reverse('gestion:evidencia_detalle', args=[e.pk])
    assert secure.get(url).status_code == 200
    assert secure.post(url, {'estado': 'aprobada'}).status_code == 403
    e.refresh_from_db(); assert e.estado == 'pendiente'


@pytest.mark.django_db(transaction=True)
def test_archivo_privado_sesion_y_cabeceras(client, mundo, actividad):
    client.force_login(mundo['users']['editor_a']); e = enviar(client, actividad)
    url = reverse('gestion:evidencia_archivo', args=[e.pk])
    r = client.get(url)
    assert r.status_code == 200 and 'no-store' in r['Cache-Control'] and r['X-Content-Type-Options'] == 'nosniff'
    r.close(); client.logout()
    assert client.get(url).status_code == 302


def test_otra_persona_no_adjunta_y_delegado_no_salta_revision(client, mundo, actividad):
    client.force_login(mundo['users']['editor_a']); enviar(client, actividad)
    delegado = mundo['users']['admin_a']
    delegado.user_permissions.add(Permission.objects.get(codename='validar_delegado'))
    client.force_login(delegado)
    assert client.post(reverse('gestion:evidencia_enviar', args=['actividad', actividad.pk]),
        {'archivo': photo(), 'descripcion': 'Otra foto'}).status_code == 403
    assert client.post(reverse('gestion:actividad_verificar', args=[actividad.pk]), {'verificacion': 'valida'}).status_code == 403


def test_evidencia_compromiso_y_archivado(client, mundo, actividad):
    g = GestionTubo.objects.create(delegacion=mundo['a'], responsable=mundo['users']['editor_a'],
        nombre='Visita sector Centro', descripcion='Revisar iluminación', solicitante='Camila Rojas')
    client.force_login(mundo['users']['editor_a'])
    url = reverse('gestion:evidencia_enviar', args=['tubo', g.pk])
    assert client.post(url, {'archivo': photo(), 'descripcion': 'Inspección realizada'}).status_code == 302
    e = Evidencia.objects.get(); assert e.gestion == g and e.actividad is None
    client.force_login(mundo['users']['coordinador'])
    assert client.post(reverse('gestion:evidencia_detalle', args=[e.pk]), {'estado': 'aprobada'}).status_code == 302
    g.refresh_from_db(); assert g.estado == 'Ingresado'
    g.deleted_at = timezone.now(); g.save()
    assert client.get(reverse('gestion:evidencia_archivo', args=[e.pk])).status_code == 404


def test_pwa_manifest_y_sin_cache_privada(client):
    data = client.get(reverse('gestion:manifest')).json()
    assert data['start_url'] == '/movil/' and data['display'] == 'standalone'
    sw = client.get(reverse('gestion:service_worker'))
    assert sw['Service-Worker-Allowed'] == '/'
    assert b'caches.open' not in sw.content and b'cache.put' not in sw.content


def test_nueva_actividad_web_requiere_evidencia(client, mundo):
    client.force_login(mundo['users']['editor_a'])
    r = client.post(reverse('gestion:actividad_crear'), {'item': mundo['meta_a'].pk, 'cargo': 'social',
        'fecha': timezone.localdate().isoformat(), 'descripcion': 'Orientación realizada',
        'solicitante_nombre': 'Camila Rojas', 'solicitante_telefono': '912345678', 'es_accion': 'on',
        'imagen_verificacion': 'on', 'verificacion': 'valida'})
    assert r.status_code == 302
    a = ActividadSGR.objects.get()
    assert not a.puntuable and not a.imagen_verificacion and a.verificacion == 'pendiente'


def test_cola_excluye_envios_anteriores_y_respeta_ambito_activo(client, mundo, actividad):
    from gestion.delegation import SESSION_KEY
    client.force_login(mundo['users']['editor_a'])
    anterior = enviar(client, actividad); actual = enviar(client, actividad)
    client.force_login(mundo['users']['coordinador'])
    page = client.get(reverse('gestion:movil'))
    assert [e.pk for e in page.context['pendientes']] == [actual.pk]
    session = client.session; session[SESSION_KEY] = mundo['b'].pk; session.save()
    assert client.get(reverse('gestion:evidencia_detalle', args=[actual.pk])).status_code == 404
    assert not list(client.get(reverse('gestion:movil')).context['pendientes'])


def test_no_hay_archivo_despues_de_fallar_guardado(client, mundo, actividad, monkeypatch):
    from gestion.evidencias import enviar as guardar
    from cuentas.forms import validated_photo
    storage = Evidencia._meta.get_field('archivo').storage
    original = Evidencia.save
    def fail(self, *args, **kwargs):
        original(self, *args, **kwargs)
        raise RuntimeError('Fallo simulado de persistencia')
    monkeypatch.setattr(Evidencia, 'save', fail)
    with pytest.raises(RuntimeError):
        guardar(actividad, mundo['users']['editor_a'], validated_photo(photo()), 'Respaldo')
    assert not Evidencia.objects.exists()
    assert not storage.listdir('evidencias')[1]
