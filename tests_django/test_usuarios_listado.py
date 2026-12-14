from io import BytesIO

import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from openpyxl import load_workbook

from cuentas.models import Perfil
from gestion.exportacion import FILA_ENCABEZADO
from gestion.management.commands.seed_demo import fictitious_rut

pytestmark = pytest.mark.django_db


def test_busqueda_estado_y_paginacion(client, mundo):
    actor = mundo['users']['admin_a']
    accounts = [
        User.objects.create(username=f'ensayo_{index:02}', first_name='Camila', last_name='Rojas',
                            email=f'ensayo_{index:02}@example.test', is_active=index != 0)
        for index in range(17)
    ]
    Perfil.objects.bulk_create([
        Perfil(user=account, delegacion=mundo['a'], rut=fictitious_rut(23000000 + index))
        for index, account in enumerate(accounts)
    ])
    client.force_login(actor)
    url = reverse('cuentas:usuarios')
    filters = {'q': 'Camila Rojas', 'estado': 'Activo'}
    response = client.get(url, filters)
    assert response.context['page_obj'].paginator.count == 16
    assert [account.username for account in response.context['usuarios']] == [u.username for u in accounts[1:16]]
    next_page = client.get(url + response.context['next_url'])
    assert next_page.context['page_obj'].number == 2
    assert [account.username for account in next_page.context['usuarios']] == ['ensayo_16']
    inactive = client.get(url, {**filters, 'estado': 'Inactivo'})
    assert [account.username for account in inactive.context['usuarios']] == ['ensayo_00']
    assert 'Correo' in response.content.decode() and 'Centro' in response.content.decode()


def test_excel_respeta_estado_busqueda_y_ambito(client, mundo):
    actor = mundo['users']['admin_a']
    own = mundo['users']['editor_a']
    foreign = mundo['users']['lector_b']
    other = mundo['users']['lector_a']
    User.objects.filter(pk=own.pk).update(first_name='=1+1', email='coincide@example.test', is_active=False)
    User.objects.filter(pk=foreign.pk).update(email='coincide-externo@example.test', is_active=False)
    User.objects.filter(pk=other.pk).update(email='coincide-activo@example.test')
    client.force_login(actor)
    response = client.get(reverse('cuentas:usuarios'), {
        'exportar': 'excel', 'q': 'coincide', 'estado': 'Inactivo', 'tamano': '5', 'pagina': '3',
    })
    assert response.status_code == 200
    assert response['Content-Disposition'] == 'attachment; filename="sgr-usuarios.xlsx"'
    sheet = load_workbook(BytesIO(response.content)).active
    assert list(sheet.values)[FILA_ENCABEZADO:] == [
        ('=1+1', 'coincide@example.test', 'Operador / Funcionario', 'Centro', 'Inactivo'),
    ]
    assert sheet.cell(FILA_ENCABEZADO + 1, 1).data_type == 's'
    assert 'Inactivo' in sheet['A3'].value


def test_estado_conserva_cuenta_y_ambito_ajeno_responde_404(client, mundo):
    client.force_login(mundo['users']['admin_a'])
    own = mundo['users']['editor_a']
    foreign = mundo['users']['lector_b']
    for route in ('usuario_detalle', 'usuario_editar'):
        assert client.get(reverse(f'cuentas:{route}', args=[foreign.pk])).status_code == 404
    assert client.post(reverse('cuentas:usuario_estado', args=[foreign.pk]), {'estado': 'Inactivo'}).status_code == 404
    url = reverse('cuentas:usuario_estado', args=[own.pk])
    for estado in ('Inactivo', 'Activo'):
        assert client.post(url, {'estado': estado}).status_code == 302
        own.refresh_from_db()
        assert own.is_active == (estado == 'Activo')
