from itertools import count

from django.contrib.auth.models import Group, Permission
from django.db.models import Q

from .models import Rol

SYSTEM_ROLES = {
    'Superadministrador': ('ROL01', Rol.Alcance.COMUNA, 'Administración técnica. Requiere el privilegio de superusuario.'),
    'Coordinador': ('ROL02', Rol.Alcance.COMUNA, 'Gestión comunal y revisión de evidencias.'),
    'Delegado Municipal': ('ROL03', Rol.Alcance.DELEGACION, 'Gestión de registros y cuentas de su delegación.'),
    'Operador / Funcionario': ('ROL04', Rol.Alcance.DELEGACION, 'Registro operativo de su delegación.'),
    'Consultor': ('ROL05', Rol.Alcance.LECTURA, 'Consulta de registros de su delegación.'),
    'Cliente': ('ROL06', Rol.Alcance.LECTURA, 'Solo puede consultar las atenciones asociadas a su cuenta.'),
}
INTEGRATED_MODELS = ('organizacion', 'gestiontubo', 'actividadsgr', 'ausenciasgr', 'reclamosgr', 'carta', 'casosocial')
BUSINESS_MODELS = ('delegacion', 'itemmeta', 'tipoatencion', 'subatencion', 'atencion') + INTEGRATED_MODELS
ROLE_RULES = {
    # Technical access is granted through User.is_superuser, never a group name.
    'Superadministrador': {},
    'Coordinador': {model: ('view', 'add', 'change', 'delete') for model in BUSINESS_MODELS},
    'Delegado Municipal': {
        **{model: ('view', 'add', 'change', 'delete') for model in ('itemmeta', 'atencion', 'organizacion', 'gestiontubo', 'carta', 'casosocial')},
        'actividadsgr': ('view', 'add'), 'ausenciasgr': ('view', 'add'), 'reclamosgr': ('view', 'add'),
        # Lectura de catálogos: permite asignar Consultor sin escalar privilegios (decisiones.md).
        'delegacion': ('view',), 'tipoatencion': ('view',), 'subatencion': ('view',),
    },
    'Operador / Funcionario': {
        **{model: ('view', 'add', 'change') for model in ('atencion', 'organizacion', 'gestiontubo', 'carta', 'casosocial')},
        'actividadsgr': ('view', 'add'), 'ausenciasgr': ('view',), 'reclamosgr': ('view',),
    },
    'Consultor': {model: ('view',) for model in BUSINESS_MODELS},
    'Cliente': {'atencion': ('view',)},
}


def configure_groups():
    """Install the original municipal roles plus the isolated citizen portal."""
    for name in ROLE_RULES:
        group, _ = Group.objects.get_or_create(name=name)
        group.permissions.set(system_permissions(name))


def system_permissions(name):
    codenames = [f'{action}_{model}' for model, actions in ROLE_RULES[name].items() for action in actions]
    if name == 'Coordinador':
        codenames.extend(('revisar_evidencia', 'gestionar_periodossgr', 'view_alertasgr',
                          'configurar_alertassgr', 'revisar_pertinencia'))
    if name == 'Delegado Municipal':
        codenames.append('view_alertasgr')
    condition = Q(content_type__app_label='gestion', codename__in=codenames)
    if name == 'Delegado Municipal':
        condition |= Q(content_type__app_label='cuentas', codename__in=['view_cuentas', 'add_cuentas', 'change_cuentas'])
    return Permission.objects.filter(condition)


def grupos_comunales():
    # La etiqueta Superadministrador por sí sola nunca concede privilegios técnicos.
    return Group.objects.filter(
        Q(name='Coordinador') | (Q(rol_sgr__alcance=Rol.Alcance.COMUNA, rol_sgr__activo=True)
                                & ~Q(name__in=SYSTEM_ROLES))
    )


def permisos_fuera_de(usuario):
    return Permission.objects.exclude(Q(group__user=usuario) | Q(user=usuario))


def grupos_asignables(actor):
    if actor.is_superuser:
        return Group.objects.filter(Q(name__in=SYSTEM_ROLES) | Q(rol_sgr__activo=True))
    locales = [name for name, (_, alcance, _) in SYSTEM_ROLES.items() if alcance != Rol.Alcance.COMUNA]
    personalizados = (Q(rol_sgr__alcance__in=[Rol.Alcance.DELEGACION, Rol.Alcance.LECTURA], rol_sgr__activo=True)
                      & ~Q(name__in=SYSTEM_ROLES))
    return Group.objects.filter(Q(name__in=locales) | personalizados).exclude(
        permissions__in=permisos_fuera_de(actor))


def siguiente_codigo_rol():
    codigos = set(Rol.objects.values_list('codigo', flat=True))
    return next(f'ROL{numero:02d}' for numero in count(len(SYSTEM_ROLES) + 1) if f'ROL{numero:02d}' not in codigos)


def is_cliente(user):
    return user.is_authenticated and not user.is_superuser and user.groups.filter(name='Cliente').exists()


def can_manage_users(user):
    return user.is_authenticated and (user.is_superuser or (
        not is_cliente(user) and user.groups.filter(name='Delegado Municipal').exists()
        and user.has_perm('cuentas.view_cuentas') and hasattr(user, 'perfil')
    ))
