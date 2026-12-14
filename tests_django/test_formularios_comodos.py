"""Formularios con secciones y búsqueda en el servidor para listas largas (atención vinculada, organización)."""
from datetime import timedelta
import re

import pytest
from django.urls import reverse
from django.utils import timezone

from gestion.autocompletar import LIMITE
from gestion.models import Atencion, GestionTubo, Organizacion

URL = 'gestion:autocompletar'


def buscar(client, campo, q, **extra):
    return client.get(reverse(URL, args=[campo]), {'q': q, **extra})


def datos_tubo(mundo, **cambios):
    return {'nombre': 'Poda en pasaje', 'origen': 'EXT', 'solicitante': 'Camila Rojas',
            'solicitante_telefono': '912345678', 'responsable': mundo['users']['editor_a'].pk,
            'fecha_solicitud': timezone.localdate().isoformat(),
            'fecha_compromiso': (timezone.localdate() + timedelta(days=7)).isoformat(), **cambios}


def test_busqueda_exige_dos_caracteres(client, mundo):
    client.force_login(mundo['users']['editor_a'])
    data = buscar(client, 'atencion', 'A').json()
    assert data['resultados'] == [] and 'al menos 2' in data['mensaje']


def test_busqueda_solo_atenciones_abiertas_de_la_propia_delegacion(client, mundo):
    Atencion.objects.filter(pk=mundo['atn_2'].pk).update(estado='Resuelta')
    client.force_login(mundo['users']['editor_a'])
    ids = [r['id'] for r in buscar(client, 'atencion', 'centro').json()['resultados']]
    assert ids == [mundo['atn_a'].pk]
    # Una atención de otra delegación no aparece aunque coincida el texto.
    assert buscar(client, 'atencion', 'Norte').json()['resultados'] == []
    # También se busca por folio y por RUT, sin distinguir mayúsculas.
    folio = mundo['atn_a'].folio
    assert buscar(client, 'atencion', folio.lower()).json()['resultados'][0]['id'] == mundo['atn_a'].pk


def test_busqueda_limita_resultados_y_avisa_que_hay_mas(client, mundo):
    for numero in range(LIMITE + 3):
        Atencion.objects.create(delegacion=mundo['a'], tipo=mundo['tipo_a'], subatencion=mundo['sub_a'],
                                responsable=mundo['users']['editor_a'], solicitante_rut='12345678-5',
                                solicitante_nombre=f'Vecina Repetida {numero}', descripcion='Ensayo')
    client.force_login(mundo['users']['editor_a'])
    data = buscar(client, 'atencion', 'repetida').json()
    assert len(data['resultados']) == LIMITE and data['mas'] is True


def test_cuenta_global_busca_en_la_delegacion_elegida(client, mundo):
    client.force_login(mundo['users']['coordinador'])
    assert 'delegación' in buscar(client, 'atencion', 'Norte').json()['mensaje']
    ids = [r['id'] for r in buscar(client, 'atencion', 'Norte', delegacion=mundo['b'].pk).json()['resultados']]
    assert ids == [mundo['atn_b'].pk]


def test_cuenta_de_delegacion_no_puede_cambiar_de_delegacion_por_parametro(client, mundo):
    client.force_login(mundo['users']['editor_a'])
    assert buscar(client, 'atencion', 'Norte', delegacion=mundo['b'].pk).json()['resultados'] == []


def test_busqueda_respeta_permisos_y_campos_conocidos(client, mundo):
    client.force_login(mundo['users']['cliente_1'])
    assert buscar(client, 'organizacion', 'club').status_code == 403
    client.force_login(mundo['users']['editor_a'])
    assert buscar(client, 'usuarios', 'ad').status_code == 404


def test_busqueda_de_organizaciones(client, mundo):
    propia = Organizacion.objects.create(delegacion=mundo['a'], nombre='Club Los Aromos', familia='funcional')
    Organizacion.objects.create(delegacion=mundo['b'], nombre='Club Los Pinos', familia='funcional')
    client.force_login(mundo['users']['editor_a'])
    assert [r['id'] for r in buscar(client, 'organizacion', 'club').json()['resultados']] == [propia.pk]


def test_formulario_del_tubo_no_envia_el_catalogo_completo(client, mundo):
    client.force_login(mundo['users']['editor_a'])
    html = client.get(reverse('gestion:crear', args=['tubo'])).content.decode()
    campo = re.search(r'<select name="atencion".*?</select>', html, re.S).group(0)
    assert 'data-autocompletar-url' in campo and mundo['atn_a'].folio not in campo
    assert 'Nueva gestión en el tubo' in html
    for seccion in ('Solicitud', 'Solicitante', 'Seguimiento', 'Vínculos'):
        assert f'<legend class="form-section-title">{seccion}</legend>' in html


def test_edicion_muestra_solo_la_atencion_vinculada(client, mundo):
    gestion = GestionTubo.objects.create(delegacion=mundo['a'], nombre='Poda', solicitante='JJVV',
                                         responsable=mundo['users']['editor_a'], atencion=mundo['atn_a'])
    client.force_login(mundo['users']['editor_a'])
    html = client.get(reverse('gestion:editar', args=['tubo', gestion.pk])).content.decode()
    campo = re.search(r'<select name="atencion".*?</select>', html, re.S).group(0)
    assert mundo['atn_a'].folio in campo and mundo['atn_2'].folio not in campo
    assert 'Editar gestión del tubo' in html and gestion.codigo in html


def test_guardar_con_atencion_elegida_y_rechazar_una_ajena(client, mundo):
    client.force_login(mundo['users']['editor_a'])
    url = reverse('gestion:crear', args=['tubo'])
    assert client.post(url, datos_tubo(mundo, atencion=mundo['atn_a'].pk)).status_code == 302
    assert GestionTubo.objects.get(nombre='Poda en pasaje').atencion == mundo['atn_a']
    respuesta = client.post(url, datos_tubo(mundo, nombre='Poda ajena', atencion=mundo['atn_b'].pk))
    assert respuesta.status_code == 200 and respuesta.context['form'].errors.get('atencion')


def test_atencion_muestra_responsable_y_fecha_automaticos(client, mundo):
    client.force_login(mundo['users']['editor_a'])
    html = client.get(reverse('gestion:crear', args=['atenciones'])).content.decode()
    assert 'Nueva atención ciudadana' in html
    assert '<dt>Responsable</dt>' in html and 'Se registran al guardar' in html
    assert '<legend class="form-section-title">Solicitante</legend>' in html


@pytest.mark.django_db(transaction=True)
def test_buscador_en_navegador_elige_y_guarda(live_server, client, mundo):
    from django.conf import settings
    from playwright.sync_api import expect, sync_playwright

    client.force_login(mundo['users']['editor_a'])
    cookie = client.cookies[settings.SESSION_COOKIE_NAME].value
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={'width': 375, 'height': 900}, locale='es-CL')
        context.add_cookies([{'name': settings.SESSION_COOKIE_NAME, 'value': cookie, 'url': live_server.url}])
        page = context.new_page()
        page.goto(live_server.url + reverse('gestion:crear', args=['tubo']))
        buscador = page.get_by_role('combobox', name='Atención vinculada')
        buscador.fill('ali')
        opcion = page.get_by_role('option', name=re.compile('Alicia Centro'))
        expect(opcion).to_be_visible()
        buscador.press('ArrowDown')
        buscador.press('Enter')
        expect(page.locator('.autocompletar-elegido:not([hidden])')).to_contain_text(f"{mundo['atn_a'].folio} · Alicia Centro")
        expect(page.locator('.autocompletar-lista li')).to_have_count(0)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.get_by_label('Actividad, solicitud o problema').fill('Poda desde el navegador')
        page.get_by_label('Nombre del solicitante').fill('Camila Rojas')
        page.get_by_label('Teléfono del solicitante').fill('912345678')
        page.get_by_label('Responsable').select_option(str(mundo['users']['editor_a'].pk))
        page.get_by_label('Fecha de compromiso').fill((timezone.localdate() + timedelta(days=7)).isoformat())
        page.get_by_role('button', name='Crear registro', exact=True).click()
        page.wait_for_url('**/gestion/tubo/')
        browser.close()
    assert GestionTubo.objects.get(nombre='Poda desde el navegador').atencion_id == mundo['atn_a'].pk
