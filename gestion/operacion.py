"""Estado privado del sistema y recuentos agregados de operación."""
import json
import logging
from contextlib import suppress
from pathlib import Path
from shutil import disk_usage
from tempfile import NamedTemporaryFile
from time import time

from django.conf import settings
from django.core.cache import caches
from django.core.mail import get_connection
from django.db import connection
from django.utils import timezone
from django.utils.dateparse import parse_datetime

logger = logging.getLogger('sgr.operacion')


def guardar_estado(nombre, estado):
    ruta = settings.SGR_OPERACION_DIR / f'{nombre}.json'
    temporal = None
    try:
        ruta.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        with NamedTemporaryFile(mode='w', dir=ruta.parent, encoding='utf-8', delete=False) as archivo:
            temporal = Path(archivo.name)
            json.dump(estado, archivo, ensure_ascii=False)
        temporal.replace(ruta)
        return True
    except OSError:
        logger.error('No se pudo escribir el estado operativo de %s.', nombre)
        return False
    finally:
        if temporal:
            with suppress(OSError):
                temporal.unlink(missing_ok=True)


def leer_estado(nombre):
    try:
        estado = json.loads((settings.SGR_OPERACION_DIR / f'{nombre}.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return estado if isinstance(estado, dict) else {}


def segundos_desde(estado, ahora):
    try:
        fecha = parse_datetime(estado['fecha'])
        if fecha and timezone.is_aware(fecha):
            return (ahora - fecha).total_seconds()
    except (KeyError, TypeError, ValueError):
        pass
    return None


class ErroresHTTPMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        if respuesta.status_code >= 500:
            logger.warning('Error HTTP %d.', respuesta.status_code)
            clave = f'http-5xx:{int(time()) // 60}'
            try:
                cache = caches['operacion']
                cache.add(clave, 0, timeout=360)
                cache.incr(clave)
            except Exception:
                logger.warning('Contador HTTP 5xx temporalmente indisponible.')
        return respuesta


def estado_tarea(estado, ahora, max_minutos):
    antiguedad = segundos_desde(estado, ahora)
    if antiguedad is None:
        return False, 'Sin ejecuciones registradas'
    minutos = int(max(0, antiguedad) // 60)
    if estado.get('ok') is not True:
        return False, f'Falló la última ejecución, hace {minutos} min'
    if minutos >= max_minutos:
        return False, f'Última ejecución hace {minutos} min, fuera del intervalo'
    return True, f'Última ejecución correcta hace {minutos} min'


def comprobar_operacion():
    ahora = timezone.now()
    chequeos = []

    def agregar(nombre, ok, detalle):
        chequeos.append({'nombre': nombre, 'ok': ok, 'detalle': detalle})

    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            base_ok = cursor.fetchone() == (1,)
    except Exception:
        base_ok = False
        connection.close()
    agregar('Base de datos', base_ok, 'Con conexión' if base_ok else 'Sin respuesta')

    cache = caches['operacion']
    minuto = int(ahora.timestamp()) // 60
    claves = [f'http-5xx:{minuto - i}' for i in range(5)]
    try:
        sonda = ahora.isoformat()
        cache.set('sonda', sonda, timeout=60)
        redis_ok = cache.get('sonda') == sonda
        errores = sum(cache.get_many(claves).values())
    except Exception:
        redis_ok, errores = False, None
    agregar('Redis', redis_ok, 'Lectura y escritura correctas' if redis_ok else 'Sin respuesta')
    agregar('Errores HTTP 5xx', redis_ok and errores == 0,
            f'{errores} en 5 intervalos de un minuto' if redis_ok else 'Sin medición')

    correo_ok = False
    if settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend':
        try:
            with get_connection(timeout=3) as smtp:
                correo_ok = smtp.connection.noop()[0] == 250
        except Exception:
            pass
    agregar('SMTP', correo_ok, 'Servidor disponible' if correo_ok else 'Sin conexión SMTP comprobada')

    for nombre, ruta in [('Archivos de evidencia', settings.MEDIA_ROOT), ('Estado operativo', settings.SGR_OPERACION_DIR)]:
        try:
            disco = disk_usage(ruta)
            uso = 100 * disco.used // disco.total
            agregar(nombre, uso < 85, f'{uso} % ocupado')
        except OSError:
            agregar(nombre, False, 'Volumen no disponible')

    agregar('Generación de alertas SGR', *estado_tarea(leer_estado('alertas'), ahora, 45))
    respaldo = leer_estado('respaldo')
    agregar('Respaldo automático', *estado_tarea(respaldo, ahora, 14 * 60))
    uso_respaldo = respaldo.get('uso_disco')
    if type(uso_respaldo) is int and 0 <= uso_respaldo <= 100:
        agregar('Disco de respaldos', uso_respaldo < 85, f'{uso_respaldo} % ocupado en el último intento')
    else:
        agregar('Disco de respaldos', False, 'Sin medición')
    return {'fecha': ahora.isoformat(), 'chequeos': chequeos}
