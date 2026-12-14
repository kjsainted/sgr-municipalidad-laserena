from math import ceil
import time
from uuid import uuid4

from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from . import intentos, recuperacion
from .forms import CodigoRecuperacionForm, MunicipalPasswordResetForm, MunicipalSetPasswordForm

SESSION_KEY = 'recuperacion_clave'
MENSAJE_NEUTRO = 'Si existe una cuenta activa asociada a ese correo, recibirás un código para recuperar tu contraseña.'
CODIGO_INVALIDO = 'El código es incorrecto, venció o ya se usó. Revisa el código o solicita otro.'


def sesion_vigente(request):
    sesion = request.session.get(SESSION_KEY)
    if sesion and time.time() >= sesion['vence']:
        request.session.pop(SESSION_KEY, None)
        return None
    return sesion


def registrar_envio(request, sesion):
    espera = recuperacion.solicitar_codigo(sesion['correo'], sesion['flujo'], intentos.direccion(request))
    sesion['reenviar_desde'] = time.time() + (espera or recuperacion.ESPERA_REENVIO)
    sesion['vence'] = time.time() + intentos.VENTANA
    request.session[SESSION_KEY] = sesion
    return espera


@sensitive_post_parameters()
@never_cache
@require_http_methods(['GET', 'POST'])
def solicitar(request):
    form = MunicipalPasswordResetForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        correo = form.cleaned_data['email']
        sesion = sesion_vigente(request)
        if sesion is None or recuperacion.correo_normalizado(sesion['correo']) != recuperacion.correo_normalizado(correo):
            sesion = {'correo': correo, 'flujo': str(uuid4())}
        if time.time() >= sesion.get('reenviar_desde', 0):
            registrar_envio(request, sesion)
        return redirect('cuentas:password_reset_done')
    return render(request, 'cuentas/password_reset.html', {'form': form, 'public_layout': True})


def pantalla_codigo(request, form, sesion, espera=None):
    local, dominio = sesion['correo'].rsplit('@', 1)
    segundos = espera if espera is not None else max(0, ceil(sesion['reenviar_desde'] - time.time()))
    response = render(request, 'cuentas/password_reset_done.html', {
        'form': form, 'public_layout': True, 'mensaje': MENSAJE_NEUTRO,
        'correo_enmascarado': f'{local[0]}***@{dominio}', 'espera': segundos,
        'reenvio_bloqueado': espera is not None,
    }, status=429 if espera is not None else 200)
    if espera is not None:
        response['Retry-After'] = str(espera)
    return response


@sensitive_post_parameters()
@never_cache
@require_http_methods(['GET', 'POST'])
def verificar(request):
    sesion = sesion_vigente(request)
    if sesion is None:
        return redirect('cuentas:password_reset')
    form = CodigoRecuperacionForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        if recuperacion.verificar_codigo(sesion['correo'], sesion['flujo'], form.cleaned_data['codigo'], intentos.direccion(request)):
            return redirect('cuentas:password_reset_confirm')
        form.add_error('codigo', CODIGO_INVALIDO)
    return pantalla_codigo(request, form, sesion)


@never_cache
@require_POST
def reenviar(request):
    sesion = sesion_vigente(request)
    if sesion is None:
        return redirect('cuentas:password_reset')
    espera = max(0, ceil(sesion['reenviar_desde'] - time.time()))
    if not espera:
        espera = registrar_envio(request, sesion)
    if espera:
        return pantalla_codigo(request, CodigoRecuperacionForm(), sesion, espera)
    return redirect('cuentas:password_reset_done')


@sensitive_post_parameters()
@never_cache
@require_http_methods(['GET', 'POST'])
def nueva_clave(request):
    sesion = sesion_vigente(request)
    if sesion is None:
        return redirect('cuentas:password_reset')
    post = request.method == 'POST'
    with transaction.atomic():
        solicitud = recuperacion.vigente(sesion['flujo'], bloquear=post)
        if solicitud is None or not solicitud.verificado:
            return redirect('cuentas:password_reset_done')
        form = MunicipalSetPasswordForm(solicitud.user, request.POST if post else None)
        if post and form.is_valid():
            user = form.save()
            solicitud.delete()
        else:
            return render(request, 'cuentas/password_reset_confirm.html', {'form': form, 'public_layout': True})
    intentos.limpiar('login-cuenta', user.username)
    request.session.pop(SESSION_KEY, None)
    return redirect('cuentas:password_reset_complete')
