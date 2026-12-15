import json
from time import sleep

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from gestion.operacion import comprobar_operacion, guardar_estado, logger


class Command(BaseCommand):
    help = 'Mide las integraciones, el almacenamiento, los errores HTTP y las tareas del SGR.'

    def add_arguments(self, parser):
        parser.add_argument('--cada', type=int, help='Intervalo en segundos para repetir las mediciones.')

    def handle(self, *args, **options):
        intervalo = options['cada']
        if intervalo is not None and intervalo <= 0:
            raise CommandError('El intervalo debe ser mayor que cero.')
        settings.SGR_OPERACION_DIR.mkdir(parents=True, mode=0o700, exist_ok=True)
        while True:
            close_old_connections()
            estado = comprobar_operacion()
            if not guardar_estado('monitoreo', estado):
                raise CommandError('No fue posible publicar el estado operativo.')
            alertas = [chequeo['nombre'] for chequeo in estado['chequeos'] if not chequeo['ok']]
            if alertas:
                logger.warning('Alertas operativas SGR: %s', ', '.join(alertas))
            self.stdout.write(json.dumps(estado, ensure_ascii=False))
            self.stdout.flush()
            if intervalo is None:
                return
            sleep(intervalo)
