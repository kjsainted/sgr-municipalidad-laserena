from io import BytesIO, StringIO

import pytest
from django.contrib.auth.models import Group, Permission, User
from django.core.management import call_command
from django.urls import reverse
from openpyxl import load_workbook

from cuentas.models import Rol
from cuentas.roles import configure_groups
from gestion.exportacion import FILA_ENCABEZADO
from gestion.models import Delegacion

pytestmark = pytest.mark.django_db


@pytest.fixture
def tecnico(client):
    user = User.objects.create_superuser('tecnico_roles', 'soporte@example.test', 'Prueba#Roles2026')
    client.force_login(user)
    return user


def permiso(codename):
    return Permission.objects.get(content_type__app_label='gestion', codename=codename)


def datos_rol(alcance=Rol.Alcance.DELEGACION, **cambios):
    return {
        'codigo': 'ROL27', 'nombre': 'Equipo de planificación', 'descripcion': 'Perfil de prueba sintético',
        'alcance': alcance, 'activo': 'on', 'permissions': [permiso('view_itemmeta').pk], **cambios,
    }


def crear_rol(client, alcance=Rol.Alcance.DELEGACION, **cambios):
    data = datos_rol(alcance, **cambios)
    response = client.post(reverse('cuentas:rol_crear'), data)
    assert response.status_code == 302, response.context and response.context['form'].errors
    return Group.objects.get(name=data['nombre'])


def datos_usuario(mundo, role):
    return {
        'username': 'encargada_prueba', 'email': 'encargada@example.test', 'first_name': 'Camila',
        'last_name': 'Rojas', 'rut': '11111111-1', 'is_active': 'on', 'role': role,
        'delegacion': mundo['a'].pk, 'new_password': 'Otra#Clave2026Rol',
    }


def asignar(client, mundo, grupo):
    url = reverse('cuentas:usuario_crear')
    form = client.get(url).context['form']
    assert grupo in form.fields['role'].queryset
    response = client.post(url, datos_usuario(mundo, grupo.name))
    assert response.status_code == 302, response.context and response.context['form'].errors
    user = User.objects.get(username='encargada_prueba')
    assert list(user.groups.all()) == [grupo]
    return user


def test_crear_editar_retirar_y_reactivar_rol_con_cuenta(client, tecnico, mundo):
    grupo = crear_rol(client)
    editar = reverse('cuentas:rol_editar', args=[grupo.pk])
    detalle = reverse('cuentas:rol_detalle', args=[grupo.pk])
    datos = datos_rol(nombre='Planificación territorial', descripcion='Consulta de metas')
    assert client.post(editar, datos).url == detalle
    grupo.refresh_from_db()
    assert grupo.name == datos['nombre']
    assert grupo.rol_sgr.descripcion == datos['descripcion']
    assert 'Consulta de metas' in client.get(detalle).content.decode()
    user = asignar(client, mundo, grupo)
    assert user.has_perm('gestion.view_itemmeta')
    assert client.post(reverse('cuentas:rol_retirar', args=[grupo.pk])).status_code == 302
    grupo.refresh_from_db()
    assert not grupo.rol_sgr.activo
    assert not User.objects.get(pk=user.pk).has_perm('gestion.view_itemmeta')
    assert user.groups.filter(pk=grupo.pk).exists()
    roles = client.get(reverse('cuentas:usuario_crear')).context['form'].fields['role'].queryset
    assert grupo not in roles
    assert client.post(editar, datos).status_code == 302
    assert User.objects.get(pk=user.pk).has_perm('gestion.view_itemmeta')


def test_se_elimina_solamente_un_rol_personalizado_sin_cuentas(client, tecnico):
    grupo = crear_rol(client)
    assert client.post(reverse('cuentas:rol_retirar', args=[grupo.pk])).status_code == 302
    assert not Group.objects.filter(pk=grupo.pk).exists()


def test_reserva_roles_del_sistema_y_solo_superadmin_administra(client, tecnico, mundo):
    grupo = Group.objects.get(name='Coordinador')
    ids = set(grupo.permissions.values_list('pk', flat=True))
    detalle = reverse('cuentas:rol_detalle', args=[grupo.pk])
    editar = reverse('cuentas:rol_editar', args=[grupo.pk])
    retirar = reverse('cuentas:rol_retirar', args=[grupo.pk])
    assert client.get(editar).url == detalle
    response = client.get(detalle)
    assert response.context['form'].fields['permissions'].disabled
    assert permiso('revisar_evidencia').pk in response.context['form']['permissions'].value()
    assert 'Puede aprobar o rechazar evidencias como coordinador' in response.content.decode()
    assert client.post(editar, datos_rol(permissions=[])).status_code == 403
    assert client.post(retirar).status_code == 403
    assert Group.objects.filter(pk=grupo.pk, name='Coordinador').exists()
    assert set(grupo.permissions.values_list('pk', flat=True)) == ids
    client.force_login(mundo['users']['admin_a'])
    for url in (reverse('cuentas:roles'), reverse('cuentas:rol_crear'), detalle, editar):
        assert client.get(url).status_code == 403
    assert client.post(retirar).status_code == 403


@pytest.mark.parametrize('alcance', [Rol.Alcance.COMUNA, Rol.Alcance.DELEGACION])
def test_rol_asignado_aplica_alcance_y_se_muestra_en_cabecera(client, tecnico, mundo, alcance):
    grupo = crear_rol(client, alcance)
    user = asignar(client, mundo, grupo)
    client.force_login(user)
    listado = client.get(reverse('gestion:listado', args=['metas']))
    es_comunal = alcance == Rol.Alcance.COMUNA
    assert listado.context['role_label'] == grupo.name
    esperado = {mundo['meta_a']} | ({mundo['meta_b']} if es_comunal else set())
    assert set(listado.context['page_obj']) == esperado
    detalle = client.get(reverse('gestion:detalle', args=['metas', mundo['meta_b'].pk]))
    assert detalle.status_code == (200 if es_comunal else 404)


@pytest.mark.parametrize('codename', ['add_itemmeta', 'change_itemmeta'])
def test_solo_lectura_rechaza_permisos_de_escritura(client, tecnico, codename):
    response = client.post(reverse('cuentas:rol_crear'),
        datos_rol(Rol.Alcance.LECTURA, permissions=[permiso(codename).pk]))
    assert response.status_code == 200
    assert 'permissions' in response.context['form'].errors
    assert not Rol.objects.filter(codigo='ROL27').exists()


def test_coordinador_sin_metadatos_conserva_ambito_comunal(client, mundo):
    user = mundo['users']['coordinador']
    Rol.objects.filter(grupo__name='Coordinador').delete()
    client.force_login(user)
    page = client.get(reverse('gestion:listado', args=['metas'])).context['page_obj']
    assert set(page) == {mundo['meta_a'], mundo['meta_b']}


def test_delegado_solo_asigna_roles_locales_con_permisos_propios(client, tecnico, mundo):
    permitido = crear_rol(client, Rol.Alcance.LECTURA)
    superior = crear_rol(client, codigo='ROL28', nombre='Revisión ampliada', permissions=[permiso('revisar_evidencia').pk])
    comunal = crear_rol(client, Rol.Alcance.COMUNA, codigo='ROL29', nombre='Consulta comunal')
    client.force_login(mundo['users']['admin_a'])
    url = reverse('cuentas:usuario_crear')
    for grupo in (superior, comunal):
        response = client.post(url, datos_usuario(mundo, grupo.name))
        assert 'role' in response.context['form'].errors
        assert not User.objects.filter(username='encargada_prueba').exists()
    assert asignar(client, mundo, permitido).has_perm('gestion.view_itemmeta')


def test_delegado_asigna_consultor_porque_lee_sus_catalogos(client, mundo):
    # El Delegado lee delegaciones, tipos y subatenciones: los permisos de Consultor son un subconjunto de los suyos.
    client.force_login(mundo['users']['admin_a'])
    user = asignar(client, mundo, Group.objects.get(name='Consultor'))
    assert not user.has_perm('gestion.add_atencion')
    assert user.perfil.delegacion_id == mundo['a'].pk


def test_inicializacion_preserva_rol_permisos_asignacion_y_revision(client, tecnico, tmp_path):
    delegacion = Delegacion.objects.create(codigo='QA01', nombre='Delegación de ensayo', direccion='Oficina de ensayo')
    grupo = crear_rol(client, Rol.Alcance.COMUNA)
    user = asignar(client, {'a': delegacion}, grupo)
    permisos = list(grupo.permissions.values_list('pk', flat=True))
    configure_groups()
    call_command('seed_demo', '--update-names', '--credentials-file', str(tmp_path / 'cuentas.json'), stdout=StringIO())
    grupo.refresh_from_db()
    assert grupo.rol_sgr.alcance == Rol.Alcance.COMUNA
    assert list(grupo.permissions.values_list('pk', flat=True)) == permisos
    assert user.groups.filter(pk=grupo.pk).exists()
    assert Group.objects.get(name='Coordinador').permissions.filter(pk=permiso('revisar_evidencia').pk).exists()


def test_listado_de_roles_busca_pagina_y_exporta_filtro(client, tecnico, mundo):
    grupo = crear_rol(client, Rol.Alcance.COMUNA)
    url = reverse('cuentas:roles')
    page = client.get(url, {'tamano': 5}).context['page_obj']
    assert len(page) == 5 and page.has_next()
    response = client.get(url, {'q': 'ROL27', 'estado': 'Activo'})
    assert [fila['grupo'] for fila in response.context['filas_roles']] == [grupo]
    export = client.get(url + response.context['export_url'])
    sheet = load_workbook(BytesIO(export.content)).active
    assert list(sheet.values)[FILA_ENCABEZADO:] == [('ROL27', grupo.name, 'Comuna', 'Activo')]
