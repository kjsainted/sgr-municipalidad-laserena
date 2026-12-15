from time import sleep

from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from django.utils import timezone

from gestion.alertas import actualizar_alertas
from gestion.models import Delegacion
from gestion.operacion import guardar_estado


class Command(BaseCommand):
    help = 'Genera, actualiza y resuelve las alertas de las delegaciones activas.'

    def add_arguments(self, parser):
        parser.add_argument('--delegacion', type=int, help='ID de una delegación activa.')
        parser.add_argument('--simular', action='store_true', help='Calcula el resultado sin escribir alertas.')
        parser.add_argument('--cada', type=int, help='Intervalo en segundos para repetir la tarea.')

    def handle(self, *args, **options):
        intervalo = options['cada']
        if intervalo is not None and intervalo <= 0:
            raise CommandError('El intervalo debe ser mayor que cero.')
        delegaciones = Delegacion.objects.filter(estado='Activo').order_by('pk')
        if options['delegacion'] is not None:
            delegaciones = delegaciones.filter(pk=options['delegacion'])
            if not delegaciones.exists():
                raise CommandError('La delegación indicada no está activa.')
        programada = intervalo is not None and options['delegacion'] is None and not options['simular']
        while True:
            nuevas, resueltas = 0, 0
            try:
                for delegacion in delegaciones.iterator():
                    creadas, cerradas = actualizar_alertas(delegacion, simular=options['simular'])
                    nuevas += creadas
                    resueltas += cerradas
            except Exception:
                if programada:
                    guardar_estado('alertas', {'ok': False, 'fecha': timezone.now().isoformat()})
                raise
            if programada:
                guardar_estado('alertas', {'ok': True, 'fecha': timezone.now().isoformat()})
            etiqueta = 'Simulación' if options['simular'] else 'Alertas procesadas'
            self.stdout.write(f'{etiqueta}: {nuevas} nuevas, {resueltas} resueltas.', ending='\n')
            self.stdout.flush()
            if intervalo is None:
                return
            sleep(intervalo)
            close_old_connections()
