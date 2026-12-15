from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .integrado import (BONO_FELICITACION, DESCUENTO_RECLAMO, FACTOR_NARANJO, MAX_FELICITACIONES,
                        TOPE_FINAL, TOPE_ITEM, limites_trimestre)
from .models import AusenciaSGR, Delegacion, GestionTubo, MovimientoPeriodoSGR, PeriodoSGR
from .resultados import calcular_resultados, total_equipo


def bloquear_delegaciones(*ids):
    """Serializa los cambios que pueden incidir en el cierre de la delegación."""
    list(Delegacion.all_objects.select_for_update().filter(pk__in=ids).order_by('pk').values_list('pk', flat=True))


def rango_registro(obj):
    if isinstance(obj, AusenciaSGR):
        return obj.delegacion_id, obj.desde, obj.hasta
    fecha = obj.fecha_solicitud if isinstance(obj, GestionTubo) else obj.fecha
    return obj.delegacion_id, fecha, fecha


def verificar_periodos_abiertos(*rangos):
    """Debe ejecutarse en la transacción que guarda el registro."""
    bloquear_delegaciones(*(delegacion for delegacion, _, _ in rangos))
    for delegacion, desde, hasta in set(rangos):
        periodo = PeriodoSGR.objects.filter(delegacion_id=delegacion, cerrado=True,
                                            inicio__lte=hasta, fin__gte=desde).order_by('inicio').first()
        if periodo:
            raise ValidationError(
                f'El período del {periodo.inicio:%d/%m/%Y} al {periodo.fin:%d/%m/%Y} está cerrado. '
                'Solicita la reapertura a Coordinación para modificar sus registros.'
            )


def guardar_resultados(org, funcionarios, anio, trimestre, hoy):
    equipo, detalles, salon, _ = calcular_resultados(org, funcionarios, anio, trimestre, hoy)
    personas = []
    for fila in equipo:
        funcionario = fila['funcionario']
        items, _, _, _, _ = detalles[funcionario.pk]
        indicadores = []
        for item in items:
            meta = item['meta']
            indicadores.append({
                **{clave: valor for clave, valor in item.items() if clave != 'meta'},
                'meta': {'nombre': meta.nombre, 'cantidad': meta.meta_cantidad, 'ponderador': meta.ponderador},
            })
        personas.append({
            'id': funcionario.pk, 'nombre': funcionario.get_full_name() or funcionario.username,
            'cargo': fila['cargo'], 'base': fila['base'], 'porcentaje': fila['porcentaje'],
            'semaforo': fila['semaforo'], 'felicitaciones': fila['felicitaciones'],
            'reclamos': fila['reclamos'], 'indicadores': indicadores,
        })
    return {
        'equipo': personas, 'total_equipo': total_equipo(equipo), 'salon': salon,
        'reglas': {
            'version': 'Matriz SGR · 1', 'tope_item': TOPE_ITEM, 'tope_final': TOPE_FINAL,
            'umbral_semaforo': FACTOR_NARANJO * 100, 'bono': BONO_FELICITACION,
            'max_felicitaciones': MAX_FELICITACIONES, 'descuento': DESCUENTO_RECLAMO,
        },
    }


@transaction.atomic
def cambiar_estado_periodo(delegacion, anio, trimestre, accion, motivo, autor, funcionarios):
    bloquear_delegaciones(delegacion.pk)
    inicio, fin = limites_trimestre(anio, trimestre)
    hoy = timezone.localdate()
    if fin >= hoy:
        raise ValidationError('El trimestre se puede cerrar después de su último día.')
    periodo, _ = PeriodoSGR.objects.get_or_create(delegacion=delegacion, inicio=inicio, defaults={'fin': fin})
    cerrado = accion == MovimientoPeriodoSGR.Accion.CIERRE
    if periodo.cerrado == cerrado:
        raise ValidationError('El período ya estaba cerrado.' if cerrado else 'El período ya estaba abierto.')
    resultados = guardar_resultados(delegacion.pk, funcionarios, anio, trimestre, fin) if cerrado else {}
    MovimientoPeriodoSGR.objects.create(
        periodo=periodo, accion=accion, motivo=motivo, autor=autor, resultados=resultados,
    )
    periodo.cerrado = cerrado
    periodo.save(update_fields=['cerrado'])
