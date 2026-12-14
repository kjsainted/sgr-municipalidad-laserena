from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms_roles import RolForm
from .listados import filtros, libro_cuentas, pagina_listado
from .models import Rol
from .roles import SYSTEM_ROLES, siguiente_codigo_rol


def exigir_superadmin(user):
    if not user.is_superuser:
        raise PermissionDenied


def datos_rol(grupo):
    sistema = SYSTEM_ROLES.get(grupo.name)
    rol = getattr(grupo, 'rol_sgr', None)
    if sistema:
        codigo, alcance, _ = sistema
        activo = True
    elif rol:
        codigo, alcance, activo = rol.codigo, rol.alcance, rol.activo
    else:
        codigo, alcance, activo = '', Rol.Alcance.DELEGACION, True
    return {'grupo': grupo, 'codigo': codigo, 'alcance': Rol.Alcance(alcance).label,
            'estado': 'Activo' if activo else 'Inactivo', 'sistema': sistema is not None}


@login_required
@never_cache
@require_GET
def roles(request):
    exigir_superadmin(request.user)
    selected = request.GET.get('grupo')
    if selected and selected.isascii() and selected.isdecimal() and len(selected) <= 12:
        return redirect('cuentas:rol_detalle', pk=selected)
    state = filtros(request)
    grupos = Group.objects.select_related('rol_sgr').order_by('rol_sgr__codigo', 'name')
    if state['q']:
        codigos_sistema = [name for name, (codigo, _, _) in SYSTEM_ROLES.items() if state['q'].upper() in codigo]
        grupos = grupos.filter(Q(name__icontains=state['q']) | Q(rol_sgr__codigo__icontains=state['q'])
                               | Q(rol_sgr__descripcion__icontains=state['q']) | Q(name__in=codigos_sistema))
    if state['estado'] == 'Activo':
        grupos = grupos.filter(Q(name__in=SYSTEM_ROLES) | Q(rol_sgr__activo=True) | Q(rol_sgr__isnull=True))
    elif state['estado'] == 'Inactivo':
        grupos = grupos.filter(rol_sgr__activo=False).exclude(name__in=SYSTEM_ROLES)
    if request.GET.get('exportar') == 'excel':
        filas = map(datos_rol, grupos)
        return libro_cuentas('Roles', ('Código', 'Rol', 'Alcance', 'Estado'), (
            (fila['codigo'], fila['grupo'].name, fila['alcance'], fila['estado']) for fila in filas
        ), state)
    context = pagina_listado(request, grupos, state)
    return render(request, 'cuentas/roles.html', {
        **context, 'filas_roles': [datos_rol(grupo) for grupo in context['page_obj']], 'titulo': 'Roles y permisos',
    })


def secciones_permisos(form):
    sections = {}
    actions = {'view': 'Consultar', 'add': 'Crear', 'change': 'Editar', 'delete': 'Eliminar'}
    for permission, widget in zip(form.fields['permissions'].queryset, form['permissions']):
        ct = permission.content_type
        model = ct.model_class()
        label = str(model._meta.verbose_name).capitalize() if model else ct.model
        account_permission = ct.app_label == 'cuentas' and permission.codename.endswith('_cuentas')
        key = (ct.app_label, 'cuentas' if account_permission else ct.model)
        section = sections.setdefault(key, {
            'name': 'Cuentas de la delegación' if account_permission else label, 'app': ct.app_label, 'items': [],
        })
        section['items'].append({'widget': widget, 'label': actions.get(permission.codename.split('_', 1)[0], permission.name)})
    return sorted(sections.values(), key=lambda section: (
        {'gestion': 0, 'cuentas': 1}.get(section['app'], 2), section['name'],
    ))


def presentar(request, form, grupo, consulta=False):
    titulo = grupo.name if consulta else 'Editar rol' if grupo else 'Crear rol'
    return render(request, 'cuentas/rol_form.html', {
        'form': form, 'grupo': grupo, 'consulta': consulta, 'titulo': titulo,
        'permission_sections': secciones_permisos(form),
    })


@login_required
@never_cache
@require_GET
def rol_detalle(request, pk):
    exigir_superadmin(request.user)
    grupo = get_object_or_404(Group.objects.select_related('rol_sgr'), pk=pk)
    return presentar(request, RolForm(grupo=grupo, consulta=True), grupo, consulta=True)


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def rol_form(request, pk=None):
    exigir_superadmin(request.user)
    with transaction.atomic():
        grupo = get_object_or_404(Group.objects.select_for_update(), pk=pk) if pk else None
        if grupo and grupo.name in SYSTEM_ROLES:
            if request.method == 'POST':
                raise PermissionDenied
            return redirect('cuentas:rol_detalle', pk=pk)
        form = RolForm(request.POST if request.method == 'POST' else None, grupo=grupo)
        if request.method == 'POST' and form.is_valid():
            try:
                with transaction.atomic():
                    grupo = form.save()
            except IntegrityError:
                form.add_error(None, 'Otro cambio ocupó el nombre o el código. Revisa los datos e inténtalo otra vez.')
            else:
                messages.success(request, 'El rol se guardó.')
                return redirect('cuentas:rol_detalle', pk=grupo.pk)
    return presentar(request, form, grupo)


@login_required
@require_POST
def rol_retirar(request, pk):
    exigir_superadmin(request.user)
    with transaction.atomic():
        grupo = get_object_or_404(Group.objects.select_for_update(), pk=pk)
        if grupo.name in SYSTEM_ROLES:
            raise PermissionDenied
        if grupo.user_set.exists():
            rol, _ = Rol.objects.get_or_create(grupo=grupo, defaults={'codigo': siguiente_codigo_rol()})
            if rol.activo:
                rol.permisos_suspendidos.set(grupo.permissions.all())
                grupo.permissions.clear()
                rol.activo = False
                rol.save(update_fields=['activo'])
            messages.success(request, 'El rol se desactivó y conserva las cuentas asignadas.')
        else:
            grupo.delete()
            messages.success(request, 'El rol se eliminó.')
    return redirect('cuentas:roles')
