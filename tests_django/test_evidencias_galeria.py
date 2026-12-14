"""Al abrir una gestión del tubo se ven las fotos adjuntas: las propias y las de sus actividades de origen."""
import re
from io import BytesIO

import pytest
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from gestion.models import ActividadSGR, Evidencia, GestionTubo

pytestmark = pytest.mark.django_db


def foto(nombre='respaldo.png'):
    stream = BytesIO()
    Image.new('RGB', (80, 60), '#8b1d19').save(stream, 'PNG')
    return SimpleUploadedFile(nombre, stream.getvalue(), 'image/png')


@pytest.fixture
def gestion(mundo, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return GestionTubo.objects.create(delegacion=mundo['a'], nombre='Poda en pasaje', solicitante='JJVV Centro',
                                      responsable=mundo['users']['editor_a'], estado='En proceso')


def adjuntar(client, tipo, pk, descripcion):
    respuesta = client.post(reverse('gestion:evidencia_enviar', args=[tipo, pk]),
                            {'archivo': foto(), 'descripcion': descripcion})
    assert respuesta.status_code == 302
    return Evidencia.objects.latest('pk')


def imagenes(html):
    return re.findall(r'<img[^>]+src="(/evidencias/\d+/archivo/)"', html)


def test_detalle_muestra_fotos_de_la_gestion_y_de_sus_actividades(client, mundo, gestion):
    actividad = ActividadSGR.objects.create(delegacion=mundo['a'], responsable=mundo['users']['editor_a'],
        item=mundo['meta_a'], cargo='social', fecha=timezone.localdate(), descripcion='Visita municipal',
        solicitante_nombre='Camila Rojas', solicitante_telefono='912345678', gestion_tubo=gestion)
    client.force_login(mundo['users']['editor_a'])
    propia = adjuntar(client, 'tubo', gestion.pk, 'Poda terminada')
    de_actividad = adjuntar(client, 'actividad', actividad.pk, 'Visita en terreno')
    html = client.get(reverse('gestion:detalle', args=['tubo', gestion.pk])).content.decode()
    assert sorted(imagenes(html)) == sorted(reverse('gestion:evidencia_archivo', args=[e.pk])
                                            for e in (propia, de_actividad))
    assert 'Fotos adjuntas (2)' in html
    assert reverse('gestion:evidencia_detalle', args=[propia.pk]) in html
    assert 'Pendiente de revisión' in html and actividad.codigo in html


def test_detalle_sin_fotos_lo_indica(client, mundo, gestion):
    client.force_login(mundo['users']['editor_a'])
    html = client.get(reverse('gestion:detalle', args=['tubo', gestion.pk])).content.decode()
    assert imagenes(html) == [] and 'Esta gestión aún no tiene fotos adjuntas.' in html


def test_consultor_ve_las_fotos_y_puede_abrirlas(client, mundo, gestion):
    client.force_login(mundo['users']['editor_a'])
    propia = adjuntar(client, 'tubo', gestion.pk, 'Poda terminada')
    client.force_login(mundo['users']['lector_a'])
    html = client.get(reverse('gestion:detalle', args=['tubo', gestion.pk])).content.decode()
    assert imagenes(html) == [reverse('gestion:evidencia_archivo', args=[propia.pk])]
    assert client.get(reverse('gestion:evidencia_archivo', args=[propia.pk])).status_code == 200
