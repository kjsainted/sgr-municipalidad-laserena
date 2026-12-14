import re
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core import mail
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from cuentas import intentos
from cuentas.models import RecuperacionClave
from cuentas.vistas_recuperacion import SESSION_KEY

pytestmark = pytest.mark.django_db
CLAVE_ANTERIOR = 'Ensayo#Privado2026'
CLAVE_NUEVA = 'Ensayo#Recuperado2026'


def url(paso):
    return reverse(f'cuentas:password_reset{paso}')


def solicitar(client, correo='editor_a@example.test', **extra):
    return client.post(url(''), {'email': correo}, **extra)


def codigo_mail():
    return re.search(r'\b[0-9]{6}\b', mail.outbox[-1].body).group()


def verificar(client, codigo, **extra):
    return client.post(url('_done'), {'codigo': codigo}, **extra)


def nueva_clave(client, clave):
    return client.post(url('_confirm'), {'new_password1': clave, 'new_password2': clave})


def test_respuesta_neutra_y_correo_enmascarado(client, mundo):
    otro = Client()
    assert solicitar(client).url == solicitar(otro, 'editor_b@example.test').url == url('_done')
    conocido = client.get(url('_done'))
    desconocido = otro.get(url('_done'))
    for response in (conocido, desconocido):
        assert response.context['correo_enmascarado'] == 'e***@example.test'
        assert response.context['mensaje'] in response.content.decode()
        assert 'no-store' in response['Cache-Control']
    assert conocido.context['mensaje'] == desconocido.context['mensaje']
    assert [message.to for message in mail.outbox] == [['editor_a@example.test']]


def test_codigo_unico_valida_y_la_clave_anterior_deja_de_funcionar(client, mundo):
    user = mundo['users']['editor_a']
    with patch('cuentas.recuperacion.secrets.randbelow', return_value=12345):
        assert solicitar(client).status_code == 302
    codigo = codigo_mail()
    assert codigo == '012345'
    solicitud = RecuperacionClave.objects.get(user=user)
    assert codigo != solicitud.codigo_hash and len(solicitud.codigo_hash) == 64
    invalido = verificar(client, '000000')
    assert 'codigo' in invalido.context['form'].errors
    assert b'value="000000"' not in invalido.content
    assert client.get(url('_confirm')).url == url('_done')
    assert verificar(client, codigo).url == url('_confirm')
    assert 'codigo' in verificar(client, codigo).context['form'].errors
    assert 'new_password2' in nueva_clave(client, '123').context['form'].errors
    assert nueva_clave(client, CLAVE_NUEVA).url == url('_complete')
    assert not RecuperacionClave.objects.filter(user=user).exists()
    assert verificar(client, codigo).url == url('')
    assert client.get(url('_confirm')).url == url('')
    login = reverse('cuentas:login')
    assert client.post(login, {'username': user.username, 'password': CLAVE_ANTERIOR}).status_code == 200
    assert client.post(login, {'username': user.username, 'password': CLAVE_NUEVA}).status_code == 302


def test_codigo_vencido_y_protegido_por_sesion(client, mundo):
    solicitar(client)
    codigo = codigo_mail()
    assert verificar(Client(), codigo).url == url('')
    RecuperacionClave.objects.update(vence=timezone.now() - timedelta(seconds=1))
    assert 'codigo' in verificar(client, codigo).context['form'].errors
    assert nueva_clave(client, CLAVE_NUEVA).url == url('_done')


def test_reenvio_rechaza_antes_de_45_segundos_y_reemplaza_codigo(client, mundo):
    with patch('cuentas.recuperacion.secrets.randbelow', side_effect=[321456, 654123]):
        solicitar(client)
        anterior = codigo_mail()
        rechazo = client.post(url('_resend'))
        assert rechazo.status_code == 429 and 1 <= int(rechazo['Retry-After']) <= 45
        assert len(mail.outbox) == 1
        # Simula el paso de los 45 s en el navegador y en Redis, sin dormir.
        session = client.session
        session[SESSION_KEY]['reenviar_desde'] = 0
        session.save()
        intentos.limpiar('recuperacion-reenvio', 'editor_a@example.test')
        assert client.post(url('_resend')).url == url('_done')
    assert len(mail.outbox) == 2 and codigo_mail() != anterior
    assert 'codigo' in verificar(client, anterior).context['form'].errors
    assert verificar(client, codigo_mail()).url == url('_confirm')


def test_cinco_fallos_invalidan_el_codigo_y_el_sexto_no_lo_recupera(client, mundo):
    with patch('cuentas.recuperacion.secrets.randbelow', return_value=999999):
        solicitar(client)
    for indice in range(5):
        assert 'codigo' in verificar(client, '888888', REMOTE_ADDR=f'198.51.100.{indice + 1}').context['form'].errors
    solicitud = RecuperacionClave.objects.get(user=mundo['users']['editor_a'])
    assert solicitud.intentos == 5 and not solicitud.codigo_hash and not solicitud.verificado
    assert 'codigo' in verificar(client, codigo_mail(), REMOTE_ADDR='203.0.113.1').context['form'].errors
    assert client.get(url('_confirm')).url == url('_done')


def test_redis_limita_solicitudes_por_cuenta_aun_si_cambia_la_ip(client, mundo):
    correo = mundo['users']['editor_a'].email
    limite = intentos.LIMITES['recuperacion-cuenta']
    for indice in range(limite + 1):
        intentos.limpiar('recuperacion-reenvio', correo)
        nuevo_cliente = Client()
        assert solicitar(nuevo_cliente, correo.upper(), REMOTE_ADDR=f'203.0.113.{indice + 1}').url == url('_done')
    assert len(mail.outbox) == limite


@pytest.mark.django_db(transaction=True)
def test_teclado_y_pegado_del_codigo_en_chromium(live_server, mundo, tmp_path):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': 375, 'height': 840}, locale='es-CL')
        page.goto(live_server.url + url(''))
        page.get_by_label('Correo electrónico').fill('editor_a@example.test')
        page.get_by_role('button', name='Enviar código').click()
        expect(page.get_by_text('e***@example.test')).to_be_visible()
        casillas = page.get_by_role('textbox', name=re.compile(r'Dígito [1-6] de 6'))
        expect(casillas).to_have_count(6)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(tmp_path / 'recuperacion-02-verificar.png'), full_page=True)
        casillas.nth(0).press('ArrowRight')
        expect(casillas.nth(1)).to_be_focused()
        codigo = codigo_mail()
        casillas.nth(1).evaluate("""(input, code) => {
            const transfer = new DataTransfer();
            transfer.setData('text/plain', code);
            input.dispatchEvent(new ClipboardEvent('paste', {clipboardData: transfer, bubbles: true}));
        }""", codigo)
        for indice, digito in enumerate(codigo):
            expect(casillas.nth(indice)).to_have_value(digito)
        expect(casillas.nth(5)).to_be_focused()
        casillas.nth(5).press('ArrowLeft')
        expect(casillas.nth(4)).to_be_focused()
        page.get_by_role('button', name='Verificar código').click()
        expect(page.get_by_text('Paso 3 de 3 · Nueva clave')).to_be_visible()
        browser.close()
