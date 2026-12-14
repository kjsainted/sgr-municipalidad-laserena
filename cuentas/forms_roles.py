from django import forms
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError

from .forms import GroupPermissionsForm
from .models import Rol
from .roles import SYSTEM_ROLES, siguiente_codigo_rol, system_permissions


class RolForm(GroupPermissionsForm):
    codigo = forms.CharField(label='Código', max_length=12, help_text='Identificador único, por ejemplo ROL07.')
    nombre = forms.CharField(label='Nombre', max_length=150, help_text='Nombre único que verán las cuentas asignadas.')
    descripcion = forms.CharField(label='Descripción', required=False, max_length=1000,
        widget=forms.Textarea(attrs={'rows': 3}), help_text='Describe para qué se usa este rol.')
    alcance = forms.ChoiceField(choices=Rol.Alcance.choices,
        help_text='Comuna abarca todas las delegaciones. Delegación y Solo lectura se limitan a la delegación de la cuenta.')
    activo = forms.BooleanField(label='Rol activo', required=False,
        help_text='Los roles inactivos conservan sus asignaciones, pero suspenden sus permisos.')

    def __init__(self, *args, grupo=None, consulta=False, **kwargs):
        self.grupo = grupo
        self.rol = getattr(grupo, 'rol_sgr', None)
        self.sistema = SYSTEM_ROLES.get(grupo.name) if grupo else None
        permisos = ()
        if self.sistema:
            codigo, alcance, descripcion = self.sistema
            permisos = system_permissions(grupo.name)
        elif self.rol:
            codigo, alcance, descripcion = self.rol.codigo, self.rol.alcance, self.rol.descripcion
            permisos = grupo.permissions.all() if self.rol.activo else self.rol.permisos_suspendidos.all()
        else:
            codigo = '' if consulta else siguiente_codigo_rol()
            alcance, descripcion = Rol.Alcance.DELEGACION, ''
            if grupo:
                permisos = grupo.permissions.all()
        super().__init__(*args, initial={
            'codigo': codigo, 'nombre': grupo.name if grupo else '', 'descripcion': descripcion,
            'alcance': alcance, 'activo': self.sistema is not None or self.rol is None or self.rol.activo,
            'permissions': [permission.pk for permission in permisos],
        }, **kwargs)
        if consulta:
            for field in self.fields.values():
                field.disabled = True
            self.fields['permissions'].queryset = self.fields['permissions'].queryset.filter(
                pk__in=self.initial['permissions'])

    def clean_codigo(self):
        codigo = self.cleaned_data['codigo'].upper()
        Rol._meta.get_field('codigo').run_validators(codigo)
        if Rol.objects.filter(codigo=codigo).exclude(grupo=self.grupo).exists():
            raise ValidationError('Ya existe un rol con ese código.')
        if codigo in {value[0] for value in SYSTEM_ROLES.values()}:
            raise ValidationError('Ese código pertenece a un rol del sistema.')
        return codigo

    def clean_nombre(self):
        nombre = self.cleaned_data['nombre']
        if nombre.casefold() in {name.casefold() for name in SYSTEM_ROLES}:
            raise ValidationError('Ese nombre pertenece a un rol del sistema.')
        if Group.objects.filter(name=nombre).exclude(pk=getattr(self.grupo, 'pk', None)).exists():
            raise ValidationError('Ya existe un rol con ese nombre.')
        return nombre

    def clean(self):
        data = super().clean()
        if data.get('alcance') == Rol.Alcance.LECTURA and any(
            not permission.codename.startswith('view_') for permission in data.get('permissions', ())
        ):
            self.add_error('permissions', 'Un rol de solo lectura admite únicamente permisos de consulta.')
        return data

    def save(self):
        data = self.cleaned_data
        grupo = self.grupo if self.grupo else Group()
        grupo.name = data['nombre']
        grupo.save()
        rol = self.rol or Rol(grupo=grupo)
        rol.codigo = data['codigo']
        rol.descripcion = data['descripcion']
        rol.alcance = data['alcance']
        rol.activo = data['activo']
        rol.save()
        if rol.activo:
            grupo.permissions.set(data['permissions'])
            rol.permisos_suspendidos.clear()
        else:
            grupo.permissions.clear()
            rol.permisos_suspendidos.set(data['permissions'])
        return grupo
