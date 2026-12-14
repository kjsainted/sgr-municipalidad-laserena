from contextlib import contextmanager
from pathlib import Path
from random import Random
import re

import pytest
from PIL import Image
from django.urls import reverse

from gestion.models import ActividadSGR, Evidencia

MAX_PHOTO_BYTES = 2 * 1024 * 1024


@pytest.fixture
def actividad(mundo, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / 'media'
    return ActividadSGR.objects.create(
        delegacion=mundo['a'], responsable=mundo['users']['editor_a'], item=mundo['meta_a'],
        cargo='social', descripcion='Visita a terreno', solicitante_nombre='Camila Rojas',
        solicitante_telefono='912345678',
    )


@pytest.fixture
def formulario_movil(client, actividad, live_server, settings):
    client.force_login(actividad.responsable)
    cookie = {
        'name': settings.SESSION_COOKIE_NAME,
        'value': client.cookies[settings.SESSION_COOKIE_NAME].value,
        'url': live_server.url,
    }
    url = live_server.url + reverse('gestion:evidencia_enviar', args=['actividad', actividad.pk])
    return abrir_formulario_movil(url, cookie)


@contextmanager
def abrir_formulario_movil(url, cookie):
    playwright = pytest.importorskip('playwright.sync_api')
    with playwright.sync_playwright() as p:
        if not Path(p.chromium.executable_path).exists():
            pytest.skip('Chromium es necesario para verificar la carga de fotos en el navegador.')
        browser = p.chromium.launch()
        try:
            context = browser.new_context(viewport={'width': 375, 'height': 812}, locale='es-CL')
            context.add_cookies([cookie])
            page = context.new_page()
            assert page.goto(url).status == 200
            page.get_by_label('Descripción de la evidencia').fill('Visita realizada en terreno')
            yield page, playwright.expect
        finally:
            browser.close()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('dimensiones,peso_excedido', [((2100, 1700), True), ((1701, 50), False)])
def test_foto_grande_se_reduce_y_se_envia_desde_el_formulario(formulario_movil, tmp_path, dimensiones, peso_excedido):
    foto = tmp_path / 'foto-sintetica.png'
    ancho, alto = dimensiones
    Image.frombytes('RGB', dimensiones, Random(12).randbytes(ancho * alto * 3)).save(foto)
    assert (foto.stat().st_size > MAX_PHOTO_BYTES) == peso_excedido

    with formulario_movil as (page, expect):
        page.get_by_label('Fotografía de la evidencia').set_input_files(foto)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.get_by_role('button', name='Enviar evidencia').click()
        expect(page.get_by_role('heading', name=re.compile(r'^Evidencia \d+$'))).to_be_visible()

    evidencia = Evidencia.objects.get()
    assert evidencia.archivo.size < MAX_PHOTO_BYTES
    with evidencia.archivo.open('rb') as archivo, Image.open(archivo) as imagen:
        assert imagen.format == 'JPEG'
        assert max(imagen.size) == 1600


@pytest.mark.django_db(transaction=True)
def test_foto_grande_indecodificable_muestra_mensaje_sin_post(formulario_movil, tmp_path):
    foto = tmp_path / 'foto-indecodificable.png'
    foto.write_bytes(b'x' * (3 * 1024 * 1024 + 1))
    posts = []
    with formulario_movil as (page, expect):
        page.on('request', lambda request: posts.append(request.url) if request.method == 'POST' else None)
        page.get_by_label('Fotografía de la evidencia').set_input_files(foto)
        page.get_by_role('button', name='Enviar evidencia').click()

        aviso = page.get_by_role('alert').filter(has_text='No pudimos reducir esta foto')
        expect(aviso).to_be_visible()
        expect(aviso).to_be_focused()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not posts
    assert not Evidencia.objects.exists()
