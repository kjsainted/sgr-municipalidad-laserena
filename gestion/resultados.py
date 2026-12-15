from collections import defaultdict
from copy import copy
from decimal import Decimal

from django.db.models import Max

from .integrado import (CARGOS, MAX_FELICITACIONES, color_semaforo, limites_trimestre,
                        resultado_delegacion, resultado_final, resultado_item, semaforo, trimestres_anteriores)
from .models import ActividadSGR, AusenciaSGR, GestionTubo, ItemMeta, MetaFuncionario, ReclamoSGR


def meta_efectiva(meta, ajuste):
    """Copia del ítem con la meta y el ponderador individuales del funcionario, si el delegado los ajustó."""
    if ajuste is None:
        return meta
    propia = copy(meta)
    propia.meta_cantidad, propia.ponderador, propia.ajuste_individual = ajuste.meta_cantidad, ajuste.ponderador, True
    return propia


def agrupar_por(registros, atributo):
    grupos = defaultdict(list)
    for registro in registros:
        grupos[getattr(registro, atributo)].append(registro)
    return grupos


def calcular_resultados(org, funcionarios, anio, trimestre, hoy):
    inicio, fin = limites_trimestre(anio, trimestre)
    equipo, metricas_delegacion, detalles = [], [], {}
    salon = None
    metas = list(ItemMeta.objects.filter(delegacion_id=org, estado='Activo'))
    ajustes = {(a.item_id, a.funcionario_id): a for a in MetaFuncionario.objects.filter(item__in=metas)}
    todos = agrupar_por(ActividadSGR.objects.filter(delegacion_id=org, fecha__range=(inicio, fin))
                        .select_related('item'), 'responsable_id')
    todas_ausencias = agrupar_por(AusenciaSGR.objects.filter(delegacion_id=org, desde__lte=fin, hasta__gte=inicio),
                                'responsable_id')
    gestiones = list(GestionTubo.objects.filter(delegacion_id=org, fecha_solicitud__range=(inicio, fin)).only(
        'delegacion_id', 'responsable_id', 'estado', 'solicitante', 'solicitante_telefono', 'solicitante_cargo'))
    gestiones_por_responsable = agrupar_por(gestiones, 'responsable_id')
    todos_reclamos = agrupar_por(ReclamoSGR.objects.filter(delegacion_id=org, fecha__range=(inicio, fin)),
                               'responsable_id')
    # Hoja RECLAMOS: no pueden repetirse más de dos trimestres seguidos (se informa a RRHH).
    previos = [limites_trimestre(a, t) for a, t in trimestres_anteriores(anio, trimestre, 2)]
    con_reclamos_previos = [set(ReclamoSGR.objects.filter(delegacion_id=org, fecha__range=rango).values_list('responsable_id', flat=True))
                            for rango in previos]
    ultimos = dict(ActividadSGR.objects.filter(delegacion_id=org, fecha__lte=fin).values('responsable_id')
                   .annotate(ultimo=Max('fecha')).values_list('responsable_id', 'ultimo'))
    cargos = dict(CARGOS)
    objetivo_equipo = semaforo(None, inicio, fin, hoy, [])['objetivo']
    for user in funcionarios.filter(perfil__delegacion_id=org).select_related('perfil'):
        registros = todos[user.pk]
        libres = todas_ausencias[user.pk]
        propias = gestiones_por_responsable[user.pk]
        quejas = todos_reclamos[user.pk]
        por_item = agrupar_por(registros, 'item_id')
        metricas = [resultado_item(meta_efectiva(meta, ajustes.get((meta.pk, user.pk))),
                                   por_item[meta.pk], libres, inicio, fin, propias)
                    for meta in metas if not meta.cargo_sgr or meta.cargo_sgr == user.perfil.cargo_sgr]
        metricas_delegacion.extend(metricas)
        peso = sum(row['meta'].ponderador for row in metricas if row['porcentaje'] is not None)
        parcial = sum(row['ponderado'] for row in metricas if row['ponderado'] is not None) * 100 / peso if peso else None
        felicitaciones = sum(1 for a in registros if a.felicitacion and a.puntuable)
        final = resultado_final(parcial, felicitaciones, len(quejas))
        luz = semaforo(final, inicio, fin, hoy, libres)
        for row in metricas:
            row['color'] = color_semaforo(row['porcentaje'], luz)
        ultimo = ultimos.get(user.pk)
        fila = {'funcionario': user, 'cargo': cargos.get(user.perfil.cargo_sgr, 'Sin cargo asignado'),
                'base': parcial, 'porcentaje': final, 'felicitaciones': felicitaciones,
                'felicitaciones_validas': min(felicitaciones, MAX_FELICITACIONES), 'reclamos': len(quejas),
                'semaforo': luz, 'ultimo': ultimo, 'dias_sin_ingreso': (hoy - ultimo).days if ultimo else None,
                'ingresos': len(registros),
                'diarios': Decimal(len(registros)) / luz['transcurridos'] if luz['transcurridos'] else None,
                'rrhh': bool(quejas) and all(user.pk in previo for previo in con_reclamos_previos),
                'url_detalle': f'?anio={anio}&trimestre={trimestre}&responsable={user.pk}'}
        equipo.append(fila)
        detalles[user.pk] = (metricas, registros, libres, quejas, fila)
    # Hoja SALON: el equipo listado es toda la delegación, porque el ámbito de cada rol es su delegación.
    if equipo:
        salon = resultado_delegacion(metas, metricas_delegacion, gestiones)
        salon['semaforo'] = semaforo(salon['total'], inicio, fin, hoy, [])
        for fila_salon in salon['filas']:
            fila_salon['color'] = color_semaforo(fila_salon.get('porcentaje'), salon['semaforo'])

    equipo.sort(key=lambda fila: (fila['porcentaje'] is None, -(fila['porcentaje'] or 0)))
    return equipo, detalles, salon, objetivo_equipo


def total_equipo(equipo):
    valores = [fila['porcentaje'] for fila in equipo if fila['porcentaje'] is not None]
    return sum(valores) / len(valores) if valores else None
