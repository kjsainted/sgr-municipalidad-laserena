"""Datos sintéticos para demostrar el flujo completo del compromiso en la delegación «Centro (demostración)».

Recorrido: ingreso del compromiso → estados en el tubo → carga de evidencia → revisión y aprobación →
cumplimiento y cierre, desde el funcionario y desde la delegación. Todo es ficticio (nombres inventados,
correos @example.test, fotos generadas) y solo toca la delegación de demostración. Repetible: no duplica.
"""
import json
import os
import secrets
from datetime import datetime, time, timedelta
from decimal import Decimal
from io import BytesIO
from math import ceil, floor
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from cuentas.models import Perfil
from gestion.integrado import limites_trimestre, titulo_item
from gestion.management.commands.cargar_matriz_sgr import MATRIZ, TUBO
from gestion.models import (ActividadSGR, Atencion, Delegacion, Evidencia, GestionTubo, HistorialEstado, ItemMeta,
                            Organizacion, SubAtencion, TipoAtencion)

DELEGACION = 'Centro (demostración)'
MARCA = ' · demostración'
EQUIPO = {
    # alias: (nombre, apellido, cargo, rol, ritmo respecto del objetivo al día). Con las felicitaciones de
    # FELICITACIONES, Camila queda en verde, Valeria en naranjo y Tomás bajo el umbral (rojo) en todo el trimestre.
    'demo_funcionaria': ('Camila', 'Rojas', 'organizaciones', 'Operador / Funcionario', 1.08),
    'demo_social': ('Valeria', 'Pinto', 'social', 'Operador / Funcionario', 0.72),
    'demo_administrativo': ('Tomás', 'Herrera', 'administrativo', 'Operador / Funcionario', 0.35),
}
FELICITACIONES = {'demo_funcionaria': 2}
VECINOS = ['Marta Ríos', 'Jorge Lagos', 'Ana Villalobos', 'Pedro Castillo', 'Rosa Fuentealba', 'Luis Cárcamo',
           'Elena Saavedra', 'Andrés Molina', 'Paula Contreras', 'Hugo Reyes', 'Sofía Bravo', 'Raúl Espinoza']
# Compromisos del tubo: (nombre, estado, responsable, días de compromiso desde hoy, foto: None | 'aprobada' | 'pendiente').
COMPROMISOS = [
    ('Poda de árbol en pasaje Los Aromos', 'Ingresado', 'demo_funcionaria', 6, None),
    ('Reparación de luminaria en calle Las Acacias', 'Ingresado', 'demo_social', 9, None),
    ('Retiro de escombros en sitio eriazo', 'Pendiente', 'demo_funcionaria', -2, None),
    ('Coordinación de operativo de salud', 'Pendiente', 'demo_social', 2, None),
    ('Limpieza de canal de regadío, sector norte', 'En proceso', 'demo_funcionaria', 4, None),
    ('Mantención de plaza Los Naranjos', 'En proceso', 'demo_funcionaria', 5, 'pendiente'),
    ('Reunión con junta de vecinos Villa El Sol', 'En proceso', 'demo_social', 7, None),
    ('Instalación de señalética en paradero', 'Realizado', 'demo_funcionaria', -6, 'aprobada'),
    ('Bacheo en pasaje 12', 'Realizado', 'demo_funcionaria', -12, 'aprobada'),
    ('Retiro de microbasural en esquina norte', 'Realizado', 'demo_funcionaria', -20, 'aprobada'),
    ('Pintura de cancha vecinal', 'Realizado', 'demo_funcionaria', -28, 'aprobada'),
    ('Despeje de vereda con ramas caídas', 'Realizado', 'demo_social', -15, 'aprobada'),
]
COMPROMISO_EN_VIVO = 'Limpieza de canal de regadío, sector norte'
COMPROMISO_A_REVISAR = 'Mantención de plaza Los Naranjos'
# Compromiso que crea seed_presentacion y usa el guion del 13-12: se conserva al reiniciar.
COMPROMISO_PRESENTACION = 'Orientación para una solicitud vecinal'
EQUIPO_CARGOS = sorted({datos[2] for datos in EQUIPO.values()})
FLUJO = ['Ingresado', 'Pendiente', 'En proceso', 'Realizado']
COLORES = [('#3f6e3a', '#9cc58f'), ('#2e5a7a', '#9bc4dd'), ('#7a5a2e', '#d8b98b'), ('#5c3f6e', '#c3a7d6')]


def foto_sintetica(titulo, indice):
    """JPEG ficticio generado: no usa fotografías reales."""
    from PIL import Image, ImageDraw, ImageFont
    # La fuente por defecto escalable de Pillow incluye tildes; el mapa de bits antiguo no.
    import unicodedata
    grande, chica = ImageFont.load_default(size=30), ImageFont.load_default(size=22)
    # Esa fuente no trae tildes y el contenedor no garantiza otras: el texto de la imagen va sin ellas.
    plano = lambda texto: ''.join(c for c in unicodedata.normalize('NFD', texto) if unicodedata.category(c) != 'Mn')
    oscuro, claro = COLORES[indice % len(COLORES)]
    imagen = Image.new('RGB', (960, 720), claro)
    dibujo = ImageDraw.Draw(imagen)
    dibujo.rectangle([0, 430, 960, 720], fill=oscuro)
    for x in range(0, 960, 80):
        dibujo.line([(x, 430), (480, 250)], fill='#ffffff', width=2)
    dibujo.rectangle([40, 40, 920, 130], fill='#ffffff')
    dibujo.text((60, 52), plano(f'Foto sintética · {titulo[:44]}'), fill='#302526', font=grande)
    dibujo.text((60, 92), plano('SGR · Municipalidad de La Serena · datos de demostración'), fill='#8b1d19', font=chica)
    salida = BytesIO()
    imagen.save(salida, 'JPEG', quality=82)
    return ContentFile(salida.getvalue(), name='sintetica.jpg')


def dias_habiles(inicio, fin):
    dia, dias = inicio, []
    while dia <= fin:
        if dia.weekday() < 5:
            dias.append(dia)
        dia += timedelta(days=1)
    return dias


class Command(BaseCommand):
    help = 'Prepara datos sintéticos para la demostración del flujo del compromiso (repetible).'

    def add_arguments(self, parser):
        parser.add_argument('--credentials-file', type=Path,
                            help='Archivo JSON (permisos 600) donde se guardan las claves de las cuentas demo.')
        parser.add_argument('--nuevas-claves', action='store_true',
                            help='Asigna claves nuevas a las cuentas demo de la delegación de demostración.')
        parser.add_argument('--reiniciar', action='store_true',
                            help='Deja el recorrido como al inicio: sin la foto en vivo y sin compromisos de ensayo.')

    def handle(self, *args, credentials_file=None, nuevas_claves=False, reiniciar=False, **options):
        ruta = credentials_file or Path(settings.BASE_DIR) / '.private' / 'presentacion.json'
        call_command('seed_presentacion', stdout=open(os.devnull, 'w'))
        claves = {}
        # Reúne las claves que dejó seed_presentacion con las del archivo pedido.
        for origen in (Path(settings.BASE_DIR) / '.private' / 'presentacion.json', ruta):
            if origen.exists():
                claves.update(json.loads(origen.read_text()))
        with transaction.atomic():
            org = Delegacion.objects.get(nombre=DELEGACION)
            if not ItemMeta.objects.filter(delegacion=org, nombre=titulo_item('social', TUBO)).exists():
                call_command('cargar_matriz_sgr', delegacion=org.pk, aplicar=True, stdout=open(os.devnull, 'w'))
            self.alinear_matriz(org)
            usuarios = self.equipo(org, claves, nuevas_claves)
            if reiniciar:
                self.reiniciar(org, usuarios)
            self.actividades(org, usuarios)
            self.compromisos(org, usuarios)
            self.vinculos(org, usuarios)
        ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, 'w') as salida:
            json.dump(claves, salida, ensure_ascii=False, indent=1)
        self.stdout.write(f'Demostración lista en «{DELEGACION}». Claves en {ruta} (permisos 600).')

    def equipo(self, org, claves, nuevas_claves):
        modelo = get_user_model()
        usuarios = {alias: modelo.objects.get(username=alias) for alias in
                    ('demo_funcionaria', 'demo_coordinadora', 'demo_delegado', 'demo_consultora', 'demo_cliente')}
        for alias, (nombre, apellido, cargo, rol, _) in EQUIPO.items():
            usuario, creado = modelo.objects.get_or_create(username=alias, defaults={
                'first_name': nombre, 'last_name': apellido, 'email': f'{alias}@example.test'})
            if creado:
                usuario.groups.add(Group.objects.get(name=rol))
                Perfil.objects.create(user=usuario, delegacion=org, rut=self.rut_ficticio(60 + list(EQUIPO).index(alias)))
                claves[alias] = self.clave(usuario)
            elif not hasattr(usuario, 'perfil') or usuario.perfil.delegacion_id != org.pk:
                raise CommandError(f'{alias} existe fuera de la delegación de demostración; no se modificó.')
            if usuario.perfil.cargo_sgr != cargo:
                Perfil.objects.filter(pk=usuario.perfil.pk).update(cargo_sgr=cargo)
                usuario.perfil.cargo_sgr = cargo
            usuarios[alias] = usuario
        if nuevas_claves:
            for alias, usuario in usuarios.items():
                claves[alias] = self.clave(usuario)
        return usuarios

    @staticmethod
    def clave(usuario):
        clave = secrets.token_urlsafe(14)
        usuario.set_password(clave)
        usuario.save(update_fields=['password'])
        return clave

    @staticmethod
    def rut_ficticio(numero):
        cuerpo = str(17000000 + numero)
        total = sum(int(d) * (2 + i % 6) for i, d in enumerate(reversed(cuerpo)))
        dv = 11 - total % 11
        return cuerpo + '-' + ('0' if dv == 11 else 'K' if dv == 10 else str(dv))

    @staticmethod
    def alinear_matriz(org):
        """Los ítems de la delegación de demostración con la meta y el ponderador de la matriz SGR.

        seed_presentacion creaba «Atención de usuario…» con meta 80 y ponderador 100, y cargar_matriz_sgr no
        corrige un ítem existente; eso inflaba el resultado de Tomás (CP-27)."""
        for cargo in EQUIPO_CARGOS:
            hoja, filas = MATRIZ[cargo]
            for nombre, peso, meta, _ in filas:
                ItemMeta.objects.filter(delegacion=org, nombre=titulo_item(cargo, nombre)).exclude(
                    meta_cantidad=meta, ponderador=Decimal(peso) * 100).update(
                    meta_cantidad=meta, ponderador=Decimal(peso) * 100, descripcion=f'Matriz SGR, {hoja}.')

    def actividades(self, org, usuarios):
        """Actividades del trimestre con ritmos distintos: verde, naranjo y rojo en el semáforo del equipo.

        Es una carga inicial histórica, como la de una migración: se inserta en bloque porque el registro diario
        (ActividadSGR.save) solo admite la semana abierta. Se respeta el tope de 7 actividades por día.
        Cada ejecución completa lo que falta hasta el avance de hoy, así los colores no se corren con los días.
        """
        from gestion.integrado import AREAS_VERIFICACION
        hoy = timezone.localdate()
        inicio, fin = limites_trimestre(hoy.year, (hoy.month - 1) // 3 + 1)
        transcurridos, totales = dias_habiles(inicio, hoy), dias_habiles(inicio, fin)
        if not transcurridos:
            return
        avance = len(transcurridos) / len(totales)
        delegado = usuarios['demo_delegado']
        for alias, (_, _, cargo, _, ritmo) in EQUIPO.items():
            usuario = usuarios[alias]
            propias = ActividadSGR.objects.filter(responsable=usuario, fecha__range=(inicio, fin))
            por_dia = {}
            for fecha in propias.values_list('fecha', flat=True):
                por_dia[fecha] = por_dia.get(fecha, 0) + 1
            sembradas = propias.filter(descripcion__endswith=MARCA)
            # Bajo el umbral se trunca, para que una meta de 1 no dé 100 % a quien va en rojo.
            redondeo = floor if ritmo < 0.6 else ceil
            nuevas = []

            def agregar(n, item, nombre, **extra):
                fecha = transcurridos[(n * 7 + len(nombre)) % len(transcurridos)]
                while por_dia.get(fecha, 0) >= 7:
                    fecha = transcurridos[(transcurridos.index(fecha) + 1) % len(transcurridos)]
                por_dia[fecha] = por_dia.get(fecha, 0) + 1
                vecino = VECINOS[(n + len(nombre)) % len(VECINOS)]
                nuevas.append(ActividadSGR(
                    delegacion=org, responsable=usuario, item=item, cargo=cargo, fecha=fecha, es_accion=True,
                    descripcion=f'{nombre.capitalize()} con {vecino}{MARCA}', solicitante_nombre=vecino,
                    solicitante_telefono=f'9{40000000 + n:08d}',
                    created_at=timezone.make_aware(datetime.combine(fecha, time(9, 30))), **extra))

            items = []
            for nombre, _, _, _ in MATRIZ[cargo][1]:
                if nombre in (TUBO, 'EMERGENCIA'):
                    continue
                item = ItemMeta.objects.get(delegacion=org, nombre=titulo_item(cargo, nombre))
                items.append(item)
                objetivo = min(redondeo(item.meta_cantidad * avance * ritmo), item.meta_cantidad * 2)
                hechas = sembradas.filter(item=item, felicitacion=False).count()
                for n in range(hechas, objetivo):
                    agregar(n, item, nombre)
            felicitadas = sembradas.filter(felicitacion=True).count()
            for n in range(felicitadas, FELICITACIONES.get(alias, 0)):
                agregar(n, items[0], 'Felicitación de la junta de vecinos', felicitacion=True, informado_por=delegado,
                        respaldo_formal='Carta de la junta de vecinos al delegado (dato de demostración).')
            ActividadSGR.objects.bulk_create(nuevas, batch_size=200)
            area = AREAS_VERIFICACION.get(cargo, 'SGR')
            for pk, fecha in ActividadSGR.objects.filter(responsable=usuario, descripcion__endswith=MARCA,
                                                         codigo__isnull=True).values_list('pk', 'fecha'):
                ActividadSGR.objects.filter(pk=pk).update(codigo=f'{area}-{fecha:%m%d}-{pk}')

    def compromisos(self, org, usuarios):
        hoy = timezone.localdate()
        coordinadora = usuarios['demo_coordinadora']
        for indice, (nombre, estado, alias, dias, foto) in enumerate(COMPROMISOS):
            responsable = usuarios[alias]
            gestion = GestionTubo.all_objects.filter(delegacion=org, nombre=nombre).first()
            if gestion is None:
                solicitud = hoy - timedelta(days=max(6, 18 - dias)) if dias < 0 else hoy - timedelta(days=3 + indice % 4)
                vecino = VECINOS[indice % len(VECINOS)]
                gestion = GestionTubo.objects.create(
                    delegacion=org, nombre=nombre, estado=estado, responsable=responsable, exige_evidencia=True,
                    descripcion=f'Solicitud de {vecino} gestionada por la delegación (dato de demostración).',
                    fecha_solicitud=solicitud, fecha_compromiso=hoy + timedelta(days=dias), origen='EXT',
                    solicitante=vecino, solicitante_telefono=f'9{50000000 + indice:08d}', territorio='Centro',
                    apoyo='Dirección de Operaciones' if indice % 2 else 'Dirección de Aseo y Ornato')
                self.historial(gestion, estado, responsable, solicitud)
            if foto and not gestion.evidencias.exists():
                evidencia = Evidencia(gestion=gestion, autor=responsable, descripcion=f'Trabajo realizado: {nombre.lower()}',
                                      archivo=foto_sintetica(nombre, indice))
                evidencia.save()
                if foto == 'aprobada':
                    Evidencia.objects.filter(pk=evidencia.pk).update(
                        estado='aprobada', revisado_por=coordinadora, revisado_en=timezone.now(),
                        motivo='Respaldo correcto (revisión de demostración).')

    @staticmethod
    def historial(gestion, estado, autor, solicitud):
        """Cambios de estado con fechas pasadas, para que el tubo muestre el recorrido de cada compromiso.

        Los pasos van a las 10:00, cada dos días desde la solicitud o más seguidos si no caben: el último queda a
        más tardar ayer, nunca con fecha futura (CP-26)."""
        pasos = FLUJO[:FLUJO.index(estado) + 1]
        momento = timezone.make_aware(datetime.combine(solicitud, time(10, 0)))
        disponibles = (timezone.localdate() - timedelta(days=1) - solicitud).days
        paso = timedelta(days=min(2, max(1, disponibles // max(1, len(pasos) - 1))))
        for anterior, nuevo in zip(pasos, pasos[1:]):
            momento += paso
            HistorialEstado.objects.create(gestion_tubo=gestion, estado_anterior=anterior, estado_nuevo=nuevo,
                                           autor=autor, fecha=momento, fecha_objetivo=gestion.fecha_compromiso,
                                           observacion=f'Avance a {nuevo.lower()} (dato de demostración).')

    @staticmethod
    def vinculos(org, usuarios):
        """Una atención abierta y una organización para vincular al registrar el compromiso en vivo."""
        tipo, _ = TipoAtencion.objects.get_or_create(delegacion=org, nombre='Orientación municipal')
        sub, _ = SubAtencion.objects.get_or_create(delegacion=org, tipo=tipo, nombre='Información de trámites')
        Atencion.objects.get_or_create(delegacion=org, solicitante_nombre='Marta Ríos',
            descripcion='Solicita poda de un árbol que cubre el alumbrado del pasaje (dato de demostración).',
            defaults={'tipo': tipo, 'subatencion': sub, 'responsable': usuarios['demo_funcionaria'],
                      'solicitante_rut': '12345678-5', 'estado': 'Ingresada'})
        Organizacion.objects.get_or_create(delegacion=org, nombre='Junta de Vecinos Los Aromos (demostración)',
            defaults={'familia': 'territorial', 'subfamilia': 'Junta de vecinos', 'socios_activos': 42,
                      'domicilio': 'Pasaje Los Aromos 120', 'descripcion': 'Organización ficticia para la demostración.'})

    @classmethod
    def reiniciar(cls, org, usuarios):
        """Vuelve al inicio del recorrido: quita lo hecho en vivo, repone el historial sembrado y archiva los ensayos.

        El historial de los dos compromisos del recorrido se rehace completo: antes se borraba lo de las últimas
        24 horas, que también alcanzaba a un paso sembrado (CP-26). Las actividades sembradas del trimestre se
        regeneran al avance de hoy, salvo las que ya tienen una revisión de pertinencia."""
        hoy = timezone.localdate()
        nombres = [c[0] for c in COMPROMISOS] + [COMPROMISO_PRESENTACION]
        datos = {c[0]: c for c in COMPROMISOS}
        for nombre in (COMPROMISO_EN_VIVO, COMPROMISO_A_REVISAR):
            gestion = GestionTubo.all_objects.filter(delegacion=org, nombre=nombre).first()
            if gestion is None:
                continue
            for evidencia in gestion.evidencias.all():
                evidencia.archivo.delete(save=False)
                evidencia.delete()
            _, estado, alias, dias, _ = datos[nombre]
            gestion.historial_estados.all().delete()
            GestionTubo.all_objects.filter(pk=gestion.pk).update(
                estado=estado, responsable=usuarios[alias], fecha_compromiso=hoy + timedelta(days=dias), deleted_at=None)
            gestion.refresh_from_db()
            cls.historial(gestion, estado, usuarios[alias], gestion.fecha_solicitud)
        inicio, fin = limites_trimestre(hoy.year, (hoy.month - 1) // 3 + 1)
        ActividadSGR.objects.filter(delegacion=org, responsable__username__in=list(EQUIPO), fecha__range=(inicio, fin),
                                    descripcion__endswith=MARCA, revisiones_pertinencia__isnull=True).delete()
        ensayo = GestionTubo.objects.filter(delegacion=org).exclude(nombre__in=nombres)
        ensayo.update(deleted_at=timezone.now())
