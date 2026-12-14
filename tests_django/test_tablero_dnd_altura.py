"""Arrastre en un tablero largo: la columna destino recibe la tarjeta a cualquier altura de su fila."""
from pathlib import Path

import pytest
from django.conf import settings

from gestion.models import GestionTubo


@pytest.mark.django_db(transaction=True)
def test_soltar_abajo_en_la_columna_vecina_de_la_misma_fila(client, mundo, live_server):
    playwright = pytest.importorskip('playwright.sync_api')
    expect, sync_playwright = playwright.expect, playwright.sync_playwright
    largo = 'Antecedentes extensos de la solicitud para alargar la tarjeta. ' * 6
    gestiones = [GestionTubo.objects.create(delegacion=mundo['a'], nombre=f'Gestión larga {n}', descripcion=largo,
                                            estado='Ingresado', solicitante='Vecina de prueba',
                                            responsable=mundo['users']['editor_a']) for n in range(4)]
    client.force_login(mundo['users']['editor_a'])
    with sync_playwright() as p:
        if not Path(p.chromium.executable_path).exists():
            pytest.skip('Instala Chromium para verificar el arrastre real.')
        browser = p.chromium.launch()
        # 1280 px: Ingresado y Pendiente comparten fila; Pendiente vacía es mucho más baja que Ingresado.
        context = browser.new_context(viewport={'width': 1280, 'height': 900}, locale='es-CL')
        context.add_cookies([{'name': settings.SESSION_COOKIE_NAME,
                              'value': client.cookies[settings.SESSION_COOKIE_NAME].value, 'url': live_server.url}])
        page = context.new_page()
        assert page.goto(live_server.url + '/tubo/').status == 200
        tablero = page.locator('[data-tablero-dnd]')
        expect(tablero).to_have_class(__import__('re').compile('tubo-dnd-listo'))
        ultima = page.locator('.tubo-columna[data-estado="Ingresado"] .tubo-tarjeta').last
        codigo = ultima.locator('.tubo-codigos strong').text_content().strip()
        ultima.scroll_into_view_if_needed()
        pendiente = page.locator('.tubo-columna[data-estado="Pendiente"]')
        caja_tablero, caja_tarjeta, caja_pendiente = tablero.bounding_box(), ultima.bounding_box(), pendiente.bounding_box()
        assert caja_tarjeta['y'] > caja_pendiente['y'] + 400, 'la tarjeta debe quedar muy por debajo del inicio de Pendiente'
        # Soltar en el carril de Pendiente, a la altura de la tarjeta (el usuario está abajo en la página).
        punto = {'x': caja_pendiente['x'] - caja_tablero['x'] + 60,
                 'y': caja_tarjeta['y'] - caja_tablero['y'] + 20}
        ultima.locator('.tubo-codigos').drag_to(tablero, target_position=punto)
        expect(page.get_by_role('dialog')).to_be_visible()
        page.get_by_role('button', name='Mover tarjeta', exact=True).click()
        expect(pendiente.locator('.tubo-tarjeta')).to_have_count(1)
        browser.close()
    assert GestionTubo.objects.get(codigo=codigo).estado == 'Pendiente'


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('ancho', [390, 1280])
def test_barra_de_destinos_recibe_la_tarjeta_desde_cualquier_altura(client, mundo, live_server, ancho):
    """Con la fase siguiente fuera de la pantalla, la barra fija de destinos permite soltar sin desplazarse."""
    playwright = pytest.importorskip('playwright.sync_api')
    expect, sync_playwright = playwright.expect, playwright.sync_playwright
    largo = 'Antecedentes extensos de la solicitud para alargar la tarjeta. ' * 6
    for n in range(4):
        GestionTubo.objects.create(delegacion=mundo['a'], nombre=f'Gestión pendiente {n}', descripcion=largo,
                                   estado='Pendiente', solicitante='Vecina de prueba',
                                   responsable=mundo['users']['editor_a'])
    client.force_login(mundo['users']['editor_a'])
    with sync_playwright() as p:
        if not Path(p.chromium.executable_path).exists():
            pytest.skip('Instala Chromium para verificar el arrastre real.')
        browser = p.chromium.launch()
        context = browser.new_context(viewport={'width': ancho, 'height': 900}, locale='es-CL')
        context.add_cookies([{'name': settings.SESSION_COOKIE_NAME,
                              'value': client.cookies[settings.SESSION_COOKIE_NAME].value, 'url': live_server.url}])
        page = context.new_page()
        assert page.goto(live_server.url + '/tubo/').status == 200
        expect(page.locator('[data-tablero-dnd]')).to_have_class(__import__('re').compile('tubo-dnd-listo'))
        barra = page.locator('.tubo-dnd-barra')
        expect(barra).to_be_hidden()
        ultima = page.locator('.tubo-columna[data-estado="Pendiente"] .tubo-tarjeta').last
        codigo = ultima.locator('.tubo-codigos strong').text_content().strip()
        ultima.scroll_into_view_if_needed()
        asa = ultima.locator('.tubo-codigos').bounding_box()
        page.mouse.move(asa['x'] + 20, asa['y'] + 10)
        page.mouse.down()
        page.mouse.move(asa['x'] + 40, asa['y'] + 30, steps=5)
        zona = barra.locator('[data-estado="En proceso"]')
        expect(zona).to_be_visible()
        expect(barra.locator('[data-estado]')).to_have_count(1)
        caja = zona.bounding_box()
        page.mouse.move(caja['x'] + caja['width'] / 2, caja['y'] + caja['height'] / 2, steps=8)
        page.mouse.up()
        expect(page.get_by_role('dialog')).to_be_visible()
        page.get_by_role('button', name='Mover tarjeta', exact=True).click()
        page.wait_for_load_state('networkidle')
        expect(barra).to_be_hidden()
        browser.close()
    assert GestionTubo.objects.get(codigo=codigo).estado == 'En proceso'
