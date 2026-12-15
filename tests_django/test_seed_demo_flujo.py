"""Datos sintéticos del flujo de demostración: repetibles, listos para cada paso y reiniciables."""
import json
import stat

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from gestion.management.commands.seed_demo_flujo import COMPROMISO_A_REVISAR, COMPROMISO_EN_VIVO, COMPROMISOS, DELEGACION
from gestion.models import ActividadSGR, Delegacion, Evidencia, GestionTubo

pytestmark = pytest.mark.django_db


@pytest.fixture
def entorno(settings, tmp_path):
    settings.BASE_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / 'media'
    return tmp_path / 'claves.json'


def preparar(ruta, *args):
    call_command('seed_demo_flujo', '--credentials-file', str(ruta), *args)


def test_datos_repetibles_y_listos_para_cada_paso(client, entorno):
    preparar(entorno)
    conteos = (ActividadSGR.objects.count(), GestionTubo.objects.count(), Evidencia.objects.count())
    preparar(entorno)
    assert (ActividadSGR.objects.count(), GestionTubo.objects.count(), Evidencia.objects.count()) == conteos
    org = Delegacion.objects.get(nombre=DELEGACION)
    assert GestionTubo.objects.filter(delegacion=org).count() == len(COMPROMISOS) + 1  # + el de seed_presentacion
    estados = set(GestionTubo.objects.filter(delegacion=org).values_list('estado', flat=True))
    assert estados == {'Ingresado', 'Pendiente', 'En proceso', 'Realizado'}
    en_vivo = GestionTubo.objects.get(delegacion=org, nombre=COMPROMISO_EN_VIVO)
    assert en_vivo.estado == 'En proceso' and en_vivo.exige_evidencia and not en_vivo.evidencias.exists()
    assert en_vivo.responsable.username == 'demo_funcionaria' and en_vivo.fecha_compromiso
    assert GestionTubo.objects.get(nombre=COMPROMISO_A_REVISAR).evidencias.get().estado == 'pendiente'
    assert Evidencia.objects.filter(estado='aprobada').count() == sum(1 for c in COMPROMISOS if c[4] == 'aprobada')
    assert GestionTubo.objects.filter(delegacion=org, estado__in=['Ingresado', 'Pendiente', 'En proceso'],
                                      fecha_compromiso__lt=timezone.localdate()).exists()
    demo = get_user_model().objects.filter(username__startswith='demo_')
    assert demo.count() == 7 and all(u.email.endswith('@example.test') for u in demo)
    claves = json.loads(entorno.read_text())
    assert {'demo_funcionaria', 'demo_social', 'demo_administrativo'} <= set(claves)
    assert stat.S_IMODE(entorno.stat().st_mode) == 0o600


def test_cumplimiento_del_funcionario_y_de_la_delegacion(client, entorno):
    preparar(entorno, '--nuevas-claves')
    funcionaria = get_user_model().objects.get(username='demo_funcionaria')
    client.force_login(get_user_model().objects.get(username='demo_coordinadora'))
    hoy = timezone.localdate()
    respuesta = client.get(reverse('gestion:resultados_sgr'),
                           {'anio': hoy.year, 'trimestre': (hoy.month - 1) // 3 + 1, 'responsable': funcionaria.pk})
    tubo = [f for f in respuesta.context['resultados'] if 'TUBO' in f['meta'].nombre.upper()]
    assert tubo and tubo[0]['porcentaje'] is not None
    colores = {f['semaforo']['color'] for f in respuesta.context['equipo']}
    assert 'verde' in colores and colores & {'naranjo', 'rojo'}
    assert respuesta.context['salon']['total'] is not None


def test_reiniciar_deja_el_recorrido_como_al_inicio(client, entorno, settings):
    from tests_django.test_evidencias_galeria import foto
    preparar(entorno, '--nuevas-claves')
    funcionaria = get_user_model().objects.get(username='demo_funcionaria')
    en_vivo = GestionTubo.objects.get(nombre=COMPROMISO_EN_VIVO)
    client.force_login(funcionaria)
    assert client.post(reverse('gestion:evidencia_enviar', args=['tubo', en_vivo.pk]),
                       {'archivo': foto(), 'descripcion': 'Canal despejado'}).status_code == 302
    GestionTubo.objects.filter(pk=en_vivo.pk).update(estado='Realizado')
    ensayo = GestionTubo.objects.create(delegacion=en_vivo.delegacion, nombre='Compromiso de ensayo', solicitante='Vecina',
                                        responsable=funcionaria, fecha_compromiso=timezone.localdate())
    preparar(entorno, '--reiniciar')
    en_vivo.refresh_from_db()
    assert en_vivo.estado == 'En proceso' and not en_vivo.evidencias.exists()
    assert not GestionTubo.objects.filter(pk=ensayo.pk).exists()
    assert GestionTubo.objects.filter(nombre='Orientación para una solicitud vecinal').exists()
    assert GestionTubo.objects.get(nombre=COMPROMISO_A_REVISAR).evidencias.get().estado == 'pendiente'
