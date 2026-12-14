"""Emisión y comprobación del código de recuperación vinculado a la sesión."""
from datetime import timedelta
import logging
import secrets
from smtplib import SMTPException
import threading
from unicodedata import normalize

from django.conf import settings
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db import connections, transaction
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from . import intentos
from .forms import MunicipalPasswordResetForm
from .models import RecuperacionClave

VIGENCIA = 10 * 60
ESPERA_REENVIO = 45
MAX_INTENTOS = 5
logger = logging.getLogger(__name__)


def correo_normalizado(correo):
    return normalize('NFKC', correo).casefold()


def huella_codigo(flujo, codigo):
    return salted_hmac('sgr.recuperacion.codigo', f'{flujo}:{codigo}', algorithm='sha256').hexdigest()


def huella_credencial(user):
    return salted_hmac('sgr.recuperacion.credencial', f'{user.email}:{user.password}', algorithm='sha256').hexdigest()


def emitir(correo, flujo, vence):
    usuarios = list(MunicipalPasswordResetForm().get_users(correo))
    if len(usuarios) != 1:
        return
    with transaction.atomic():
        user = User.objects.select_for_update().filter(pk=usuarios[0].pk).first()
        if (user is None or not user.is_active or not user.has_usable_password()
                or correo_normalizado(user.email) != correo_normalizado(correo)):
            return
        if vence <= timezone.now() or RecuperacionClave.objects.filter(user=user, vence__gte=vence).exists():
            return
        codigo = f'{secrets.randbelow(1000000):06d}'
        RecuperacionClave.objects.update_or_create(user=user, defaults={
            'flujo': flujo, 'codigo_hash': huella_codigo(flujo, codigo), 'credencial': huella_credencial(user),
            'vence': vence, 'intentos': 0, 'verificado': False,
        })
    try:
        body = render_to_string('cuentas/password_reset_email.txt', {'codigo': codigo, 'minutos': VIGENCIA // 60})
        send_mail('Código de recuperación SGR', body, settings.DEFAULT_FROM_EMAIL, [user.email])
    except (SMTPException, OSError, ValueError):
        logger.warning('No se pudo enviar el código de recuperación SGR.')


def emitir_fuera_de_peticion(correo, flujo, vence):
    try:
        emitir(correo, flujo, vence)
    except Exception:
        logger.exception('No se pudo procesar la solicitud de recuperación SGR.')
    finally:
        connections.close_all()


def solicitar_codigo(correo, flujo, ip):
    if not intentos.permitir('recuperacion-ip', ip, exigir_redis=True):
        return intentos.VENTANA
    cuenta = correo_normalizado(correo)
    espera = intentos.enfriar('recuperacion-reenvio', cuenta, ESPERA_REENVIO)
    if espera:
        return espera
    if not intentos.permitir('recuperacion-cuenta', cuenta, exigir_redis=True):
        return intentos.VENTANA
    vence = timezone.now() + timedelta(seconds=VIGENCIA)
    if settings.EMAIL_BACKEND.endswith('locmem.EmailBackend'):
        emitir(correo, flujo, vence)
    else:
        # La búsqueda y el SMTP quedan fuera de la petición tanto para correos conocidos como desconocidos.
        threading.Thread(target=emitir_fuera_de_peticion, args=(correo, flujo, vence), daemon=True,
                         name='sgr-recuperacion').start()
    return 0


def vigente(flujo, *, bloquear=False):
    user_id = RecuperacionClave.objects.filter(flujo=flujo).values_list('user_id', flat=True).first()
    if user_id is None:
        return None
    usuarios = User.objects.select_for_update() if bloquear else User.objects
    user = usuarios.filter(pk=user_id).first()
    if user is None or not user.is_active:
        return None
    recuperaciones = RecuperacionClave.objects.select_for_update() if bloquear else RecuperacionClave.objects
    solicitud = recuperaciones.filter(user=user, flujo=flujo, vence__gt=timezone.now()).first()
    if solicitud and constant_time_compare(solicitud.credencial, huella_credencial(user)):
        return solicitud
    return None


def verificar_codigo(correo, flujo, codigo, ip):
    ip_admitida = intentos.permitir('recuperacion-validar-ip', ip, exigir_redis=True)
    if not ip_admitida or not intentos.permitir('recuperacion-validar-cuenta', correo_normalizado(correo), exigir_redis=True):
        return False
    with transaction.atomic():
        solicitud = vigente(flujo, bloquear=True)
        if solicitud is None or not solicitud.codigo_hash:
            return False
        solicitud.verificado = constant_time_compare(solicitud.codigo_hash, huella_codigo(flujo, codigo))
        if not solicitud.verificado:
            solicitud.intentos += 1
        if solicitud.verificado or solicitud.intentos >= MAX_INTENTOS:
            solicitud.codigo_hash = ''
        solicitud.save(update_fields=['codigo_hash', 'intentos', 'verificado'])
        return solicitud.verificado
