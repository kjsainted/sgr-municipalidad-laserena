"""A small, repeatable, fictitious story for the final presentation; no outgoing mail."""
import json
import os
import secrets
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from cuentas.models import Perfil
from cuentas.roles import configure_groups
from gestion.models import ActividadSGR, Atencion, Delegacion, GestionTubo, ItemMeta, TipoAtencion, SubAtencion
from gestion.integrado import titulo_item
from gestion.management.commands.cargar_matriz_sgr import MATRIZ


class Command(BaseCommand):
    help = 'Prepara un caso ficticio de exposición; conserva cuentas, contraseñas y registros existentes.'

    def handle(self, *args, **options):
        path = Path(settings.BASE_DIR) / '.private' / 'presentacion.json'
        path.parent.mkdir(mode=0o700, exist_ok=True)
        credentials = json.loads(path.read_text()) if path.exists() else {}
        with transaction.atomic():
            if Group.objects.filter(name__in=['Coordinador', 'Delegado Municipal', 'Operador / Funcionario']).count() < 3:
                configure_groups()
            org, _ = Delegacion.objects.get_or_create(nombre='Centro (demostración)',
                defaults={'direccion': 'Oficina municipal de demostración'})
            accounts = [('demo_funcionaria', 'Operador / Funcionario', 'Camila', 'Rojas', '11111111-1'),
                        ('demo_coordinadora', 'Coordinador', 'Daniela', 'Soto', '22222222-2'),
                        ('demo_delegado', 'Delegado Municipal', 'Mateo', 'Pérez', '33333333-3'),
                        ('demo_consultora', 'Consultor', 'Emilia', 'Navarro', '44444444-4'),
                        ('demo_cliente', 'Cliente', 'Diego', 'Fuentes', '55555555-5')]
            users = {}
            for alias, role, first, last, rut in accounts:
                user, created = get_user_model().objects.get_or_create(username=alias,
                    defaults={'first_name': first, 'last_name': last, 'email': alias + '@example.test'})
                if created:
                    password = secrets.token_urlsafe(20)
                    user.set_password(password); user.save(update_fields=['password'])
                    user.groups.add(Group.objects.get(name=role))
                    Perfil.objects.create(user=user, delegacion=org, rut=rut,
                                          cargo_sgr='administrativo' if alias == 'demo_funcionaria' else '')
                    credentials[alias] = password
                elif not hasattr(user, 'perfil') or user.perfil.delegacion_id != org.pk:
                    raise CommandError(f'{alias} ya existe fuera del ámbito de demostración; no se modificó.')
                users[alias] = user
            users['demo_delegado'].user_permissions.add(Permission.objects.get(codename='validar_delegado'))
            # Misma meta y ponderador que la matriz SGR: cargar_matriz_sgr no corrige un ítem que ya existe.
            hoja, filas = MATRIZ['administrativo']
            _, peso, meta, unidad = next(f for f in filas if f[0] == 'ATENCIÓN DE USUARIO TELÉFONO Y PRESENCIAL')
            item, _ = ItemMeta.all_objects.get_or_create(delegacion=org,
                nombre=titulo_item('administrativo', 'ATENCIÓN DE USUARIO TELÉFONO Y PRESENCIAL'), defaults={'unidad_medida': unidad,
                    'meta_cantidad': meta, 'ponderador': Decimal(peso) * 100, 'cargo_sgr': 'administrativo',
                    'descripcion': f'Matriz SGR, {hoja}.'})
            gestion, _ = GestionTubo.all_objects.get_or_create(delegacion=org, nombre='Orientación para una solicitud vecinal',
                defaults={'responsable': users['demo_funcionaria'], 'solicitante': 'Valentina Muñoz',
                    'solicitante_telefono': '900000001', 'descripcion': 'Confirmar antecedentes y orientar sobre el trámite municipal.',
                    'fecha_compromiso': timezone.localdate()})
            ActividadSGR.objects.get_or_create(delegacion=org, responsable=users['demo_funcionaria'],
                descripcion='Orientación telefónica a Valentina Muñoz sobre su solicitud municipal.',
                defaults={'item': item, 'cargo': 'administrativo', 'solicitante_nombre': 'Valentina Muñoz',
                    'solicitante_telefono': '900000001', 'gestion_tubo': gestion, 'verificacion': 'pendiente'})
            tipo, _ = TipoAtencion.objects.get_or_create(delegacion=org, nombre='Orientación municipal')
            sub, _ = SubAtencion.objects.get_or_create(delegacion=org, tipo=tipo, nombre='Información de trámites')
            Atencion.objects.get_or_create(delegacion=org, cliente=users['demo_cliente'],
                descripcion='Consulta ficticia sobre requisitos de un trámite municipal.',
                defaults={'tipo': tipo, 'subatencion': sub, 'responsable': users['demo_funcionaria'],
                    'solicitante_rut': users['demo_cliente'].perfil.rut, 'solicitante_nombre': 'Diego Fuentes'})
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as output:
            json.dump(credentials, output)
        self.stdout.write('Caso preparado. Credenciales conservadas solo en .private/presentacion.json.')
