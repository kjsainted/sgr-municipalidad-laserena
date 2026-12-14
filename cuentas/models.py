import uuid
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models

from cuentas.rut import RutError, normalize_rut
from .storage import private_photo_storage


def photo_upload_path(instance, filename):
    extension = Path(filename).suffix.lower()
    return f'perfiles/{uuid.uuid4().hex}{extension}'


class Perfil(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='perfil')
    delegacion = models.ForeignKey('gestion.Delegacion', on_delete=models.PROTECT, blank=True, null=True)
    cargo_sgr = models.CharField('Cargo municipal', max_length=30, blank=True)
    rut = models.CharField('RUT', max_length=12, unique=True, blank=True, null=True)
    foto = models.ImageField('Foto', upload_to=photo_upload_path, storage=private_photo_storage, blank=True)
    telefono = models.CharField('Teléfono', max_length=25, blank=True,
        validators=[RegexValidator(r'^\+?[0-9 ()-]{7,25}$', 'Ingresa un teléfono válido, por ejemplo +56 9 1234 5678.')])

    class Meta:
        permissions = [
            ('view_cuentas', 'Puede consultar cuentas de su delegación'),
            ('add_cuentas', 'Puede crear cuentas en su delegación'),
            ('change_cuentas', 'Puede editar cuentas de su delegación'),
        ]

    def clean(self):
        super().clean()
        global_access = self.user_id is not None and self.user.is_superuser
        if not global_access and not self.delegacion_id:
            raise ValidationError({'delegacion': 'Selecciona una delegación.'})
        if not self.rut and global_access:
            return
        try:
            self.rut = normalize_rut(self.rut)
        except RutError as exc:
            raise ValidationError({'rut': str(exc)}) from exc

    def save(self, *args, **kwargs):
        self.rut = None if self.user.is_superuser and not self.rut else normalize_rut(self.rut)
        super().save(*args, **kwargs)

    @property
    def cargo_nombre(self):
        from gestion.integrado import CARGOS
        return dict(CARGOS).get(self.cargo_sgr, 'Sin cargo asignado')

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class Rol(models.Model):
    class Alcance(models.TextChoices):
        COMUNA = 'comuna', 'Comuna'
        DELEGACION = 'delegacion', 'Delegación'
        LECTURA = 'lectura', 'Solo lectura'

    grupo = models.OneToOneField(Group, on_delete=models.CASCADE, related_name='rol_sgr')
    codigo = models.CharField('Código', max_length=12, unique=True,
        validators=[RegexValidator(r'\AROL[0-9]{2,9}\Z', 'Usa el formato ROL seguido de al menos dos dígitos.')])
    descripcion = models.TextField('Descripción', max_length=1000, blank=True)
    alcance = models.CharField(max_length=10, choices=Alcance.choices, default=Alcance.DELEGACION)
    activo = models.BooleanField(default=True)
    permisos_suspendidos = models.ManyToManyField(Permission, blank=True, related_name='+')

    class Meta:
        default_permissions = ()


class RecuperacionClave(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='recuperacion_clave')
    flujo = models.UUIDField(unique=True)
    codigo_hash = models.CharField(max_length=64, blank=True)
    credencial = models.CharField(max_length=64)
    vence = models.DateTimeField()
    intentos = models.PositiveSmallIntegerField(default=0)
    verificado = models.BooleanField(default=False)

    class Meta:
        default_permissions = ()
