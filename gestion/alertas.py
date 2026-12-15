from datetime import timedelta
from itertools import chain
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from .evidencias import pendientes_vigentes
from .integrado import dias_habiles, limites_trimestre, trimestre_de
from .models import AlertaSGR, Carta, Delegacion, Evidencia, GestionTubo, PoliticaAlertasSGR
from .periodos import bloquear_delegaciones
from .resultados import calcular_resultados


def politica_vigente(delegacion_id, hoy):
    return PoliticaAlertasSGR.objects.filter(delegacion_id=delegacion_id, vigente_desde__lte=hoy).first()


def destinatarios_alerta(delegacion_id, audiencia):
    roles = Q(groups__name='Coordinador')
    if audiencia == PoliticaAlertasSGR.Audiencia.SUPERVISION:
        roles |= Q(groups__name='Delegado Municipal', perfil__delegacion_id=delegacion_id)
    cuentas = get_user_model().objects.filter(roles, is_active=True).exclude(groups__name='Cliente').distinct()
    return [usuario for usuario in cuentas if usuario.has_perm('gestion.view_alertasgr')]


def alerta(tipo, origen, clave, responsable_id, motivo, enlace):
    return {
        'tipo': tipo, 'origen': origen, 'clave': clave, 'responsable_id': responsable_id,
        'motivo': motivo, 'enlace': enlace,
    }


def alertas_de_plazos(delegacion, hoy):
    for gestion in GestionTubo.objects.filter(delegacion=delegacion, fecha_compromiso__lte=hoy).exclude(estado='Realizado'):
        yield alerta(AlertaSGR.Tipo.VENCIMIENTO, AlertaSGR.Origen.TUBO,
                     f'tubo:{gestion.pk}:{gestion.fecha_compromiso}:{gestion.responsable_id}', gestion.responsable_id,
                     f'El compromiso {gestion.codigo}, con plazo al {gestion.fecha_compromiso:%d/%m/%Y}, sigue abierto.',
                     reverse('gestion:detalle', args=['tubo', gestion.pk]))
    for carta in Carta.objects.filter(delegacion=delegacion, estado='En proceso', fecha_actividad__lte=hoy):
        yield alerta(AlertaSGR.Tipo.VENCIMIENTO, AlertaSGR.Origen.CARTA,
                     f'carta:{carta.pk}:{carta.fecha_actividad}:{carta.encargado_id}', carta.encargado_id,
                     f'La carta {carta.codigo}, con plazo al {carta.fecha_actividad:%d/%m/%Y}, sigue en proceso.',
                     reverse('gestion:detalle', args=['cartas', carta.pk]))


def alertas_de_evidencias(delegacion):
    gestiones = GestionTubo.objects.filter(delegacion=delegacion)
    candidatos = Evidencia.objects.filter(Q(actividad__delegacion=delegacion) | Q(gestion__in=gestiones))
    for evidencia in pendientes_vigentes(candidatos).select_related('actividad', 'gestion'):
        destino = evidencia.destino
        origen = AlertaSGR.Origen.SGR if evidencia.actividad_id else AlertaSGR.Origen.TUBO
        yield alerta(AlertaSGR.Tipo.EVIDENCIA, origen, f'evidencia:{evidencia.pk}:{destino.responsable_id}',
                     destino.responsable_id, f'La evidencia de {destino.codigo} está pendiente de revisión.',
                     reverse('gestion:evidencia_detalle', args=[evidencia.pk]))


def alertas_de_resultados(delegacion, hoy, politica):
    anio, trimestre = trimestre_de(hoy)
    inicio, _ = limites_trimestre(anio, trimestre)
    funcionarios = get_user_model().objects.filter(is_active=True, perfil__delegacion=delegacion).exclude(
        Q(groups__name='Cliente') | Q(perfil__cargo_sgr=''),
    )
    if not funcionarios.exists():
        return
    equipo, detalles, _, _ = calcular_resultados(delegacion.pk, funcionarios, anio, trimestre, hoy)
    ayer = hoy - timedelta(days=1)
    dias_computables = dias_habiles(inicio, ayer)
    for fila in equipo:
        funcionario = fila['funcionario']
        _, _, ausencias, _, _ = detalles[funcionario.pk]
        dias_ausente = set()
        for ausencia in ausencias:
            dias_ausente.update(dias_habiles(max(inicio, ausencia.desde), min(ayer, ausencia.hasta)))
        ultimo = fila['ultimo']
        desde = max(inicio, timezone.localdate(funcionario.date_joined),
                    ultimo + timedelta(days=1) if ultimo else inicio)
        dias_sin_registro = sum(dia >= desde for dia in dias_computables - dias_ausente)
        identidad = f'{anio}:{trimestre}:{funcionario.pk}:{politica.pk or 0}'
        enlace = reverse('gestion:resultados_sgr') + '?' + urlencode(
            {'anio': anio, 'trimestre': trimestre, 'responsable': funcionario.pk},
        )
        if dias_sin_registro >= politica.dias_sin_registro:
            yield alerta(AlertaSGR.Tipo.INACTIVIDAD, AlertaSGR.Origen.SGR, f'inactividad:{identidad}', funcionario.pk,
                         f'Sin actividades registradas durante al menos {politica.dias_sin_registro} días hábiles disponibles.',
                         enlace)
        umbral = fila['semaforo']['objetivo'] * politica.umbral_avance / 100
        if fila['porcentaje'] is not None and fila['porcentaje'] < umbral:
            yield alerta(AlertaSGR.Tipo.AVANCE, AlertaSGR.Origen.SGR, f'avance:{identidad}', funcionario.pk,
                         f'El avance está por debajo del {politica.umbral_avance}% del objetivo al día.', enlace)


@transaction.atomic
def actualizar_alertas(delegacion, hoy=None, simular=False):
    bloquear_delegaciones(delegacion.pk)
    hoy = hoy or timezone.localdate()
    ahora = timezone.now()
    vigencia = politica_vigente(delegacion.pk, hoy)
    politica = vigencia or PoliticaAlertasSGR()
    destinatarios = destinatarios_alerta(delegacion.pk, politica.audiencia)
    activas = AlertaSGR.objects.filter(delegacion=delegacion, activa=True)
    anteriores = {(clave, usuario): pk for pk, clave, usuario in activas.values_list('pk', 'clave', 'destinatario_id')}
    vigentes, nuevas = set(), []
    if destinatarios:
        candidatas = chain(alertas_de_plazos(delegacion, hoy), alertas_de_evidencias(delegacion),
                           alertas_de_resultados(delegacion, hoy, politica))
        for candidata in candidatas:
            for usuario in destinatarios:
                if not usuario.has_perm(f'gestion.view_{candidata["origen"]}'):
                    continue
                identidad = candidata['clave'], usuario.pk
                vigentes.add(identidad)
                if identidad not in anteriores:
                    nuevas.append(AlertaSGR(**candidata, delegacion=delegacion, destinatario=usuario,
                                            politica=vigencia, detectada_en=ahora))
    resueltas = [pk for identidad, pk in anteriores.items() if identidad not in vigentes]
    if not simular:
        AlertaSGR.objects.bulk_create(nuevas, batch_size=200)
        activas.filter(pk__in=resueltas).update(activa=None, resuelta_en=ahora)
    return len(nuevas), len(resueltas)
