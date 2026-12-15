from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.contrib.auth import get_user_model
from django.db.models import Count, prefetch_related_objects
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.http import JsonResponse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .access import authorize, scoped
from .delegation import has_global_scope
from .forms_integrado import ActividadSGRForm, CambioPeriodoSGRForm, AusenciaSGRForm, PeriodoSGRForm, MetaFuncionarioForm, MetaSGRForm, ReclamoSGRForm
from .integrado import DESCUENTO_RECLAMO, limites_trimestre, semaforo, trimestre_de
from .models import ActividadSGR, AusenciaSGR, GestionTubo, ItemMeta, MetaFuncionario, MovimientoPeriodoSGR, PeriodoSGR, ReclamoSGR
from .periodos import bloquear_delegaciones, cambiar_estado_periodo, rango_registro, verificar_periodos_abiertos
from .resultados import calcular_resultados, total_equipo
from .ingreso_tubo import ingresar_al_tubo
from .senales import notificar
from .seguimiento import ObservacionCambioForm, registrar_cambio, TRANSICIONES_TUBO
from .plazos import con_plazos, contar_vencidos, etiquetar_plazos
from .views_historico import puede_consultar_historico


@login_required
@require_GET
def tablero(request):
    authorize(request.user, GestionTubo)
    hoy = timezone.localdate()
    query = con_plazos(scoped(request.user, GestionTubo).select_related('responsable', 'atencion', 'organizacion'))
    total = query.count()
    realizados = query.filter(estado='Realizado').count()
    columnas = []
    siguientes = {'Ingresado': 'Pendiente', 'Pendiente': 'En proceso', 'En proceso': 'Realizado'}
    colores = ['ingresado', 'pendiente', 'proceso', 'realizado']
    for (estado, _), color in zip(GestionTubo.ESTADOS, colores):
        registros = query.filter(estado=estado)
        columnas.append({'estado': estado, 'color': color, 'cantidad': registros.count(),
                         'registros': etiquetar_plazos(list(registros[:100]), hoy), 'siguiente': siguientes.get(estado)})
    # Hojas TUBO de la matriz: avance por colaborador (las solicitudes del delegado no suman, punto 1).
    conteo = query.order_by().values('responsable_id', 'estado').annotate(n=Count('pk'))
    porcolaborador = {}
    for fila in conteo:
        porcolaborador.setdefault(fila['responsable_id'], dict.fromkeys(dict(GestionTubo.ESTADOS), 0))[fila['estado']] = fila['n']
    cuentas = {u.pk: u for u in get_user_model().objects.filter(pk__in=porcolaborador)}
    colaboradores = sorted(({'nombre': cuentas[pk].get_full_name() or cuentas[pk].username,
                             'conteos': list(estados.values()),
                             'total': sum(estados.values()),
                             'porcentaje': estados['Realizado'] * 100 / sum(estados.values())}
                            for pk, estados in porcolaborador.items() if pk in cuentas),
                           key=lambda c: (-c['total'], c['nombre']))
    return render(request, 'gestion/tablero.html', {'titulo': 'Tubo de trabajo', 'columnas': columnas,
        'colaboradores': colaboradores, 'estados_tubo': GestionTubo.ESTADOS,
        'total': total, 'realizados': realizados, 'porcentaje': realizados * 100 / total if total else 0,
        'vencidos': contar_vencidos(query, hoy)})


@login_required
@require_POST
def mover(request, pk):
    authorize(request.user, GestionTubo, 'change')
    nota = ObservacionCambioForm(request.POST)
    if not nota.is_valid():
        messages.error(request, 'La observación no puede superar 2000 caracteres.')
        return redirect('gestion:tablero')
    with transaction.atomic():
        obj = get_object_or_404(scoped(request.user, GestionTubo).select_for_update(), pk=pk)
        destinos = TRANSICIONES_TUBO.get(obj.estado, ())
        destino = destinos[0] if destinos else None
        if not destino or request.POST.get('desde') != obj.estado:
            messages.error(request, 'La gestión cambió de estado. Revisa el tablero antes de continuar.')
        else:
            try:
                verificar_periodos_abiertos(rango_registro(obj))
            except ValidationError as exc:
                messages.error(request, exc.messages[0])
            else:
                anterior = obj.estado
                obj.estado = destino
                obj.save(update_fields=['estado', 'updated_at'])
                registrar_cambio(obj, anterior, request.user, nota.cleaned_data['observacion'])
                messages.success(request, f'{obj.codigo}: {destino}.')
    return redirect('gestion:tablero')


def initial_formulario(request):
    """Selección previa (delegación, funcionario, cargo) que acota las listas dependientes."""
    return {name: request.GET[name] for name in ('delegacion', 'responsable', 'cargo', 'caso')
            if request.GET.get(name, '').isascii() and request.GET.get(name, '').replace('_', '').isalnum()}


@login_required
@require_GET
def items_actividad(request):
    """RF-003: ítems vigentes del cargo del funcionario elegido, para recargar el formulario."""
    authorize(request.user, ActividadSGR, 'add')
    form = ActividadSGRForm(user=request.user, initial=initial_formulario(request))
    return JsonResponse({
        'cargo': form.cargo_efectivo, 'cargo_fijo': bool(form.cargo_asignado),
        'items': [{'id': item.pk, 'nombre': item.nombre} for item in form.fields['item'].queryset],
    })


@login_required
def registrar(request, ausencia=False, reclamo=False):
    if request.method not in ('GET', 'POST'):
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(['GET', 'POST'])
    if reclamo:
        model, form_class, titulo, aviso = ReclamoSGR, ReclamoSGRForm, 'Registrar reclamo', f'Reclamo registrado. Descuenta {DESCUENTO_RECLAMO}% del resultado del funcionario.'
    elif ausencia:
        model, form_class, titulo, aviso = AusenciaSGR, AusenciaSGRForm, 'Registrar ausencia', 'Ausencia registrada.'
    else:
        model, form_class, titulo, aviso = ActividadSGR, ActividadSGRForm, 'Registrar actividad SGR', None
    authorize(request.user, model, 'add')
    if (ausencia or reclamo) and not request.user.has_perm('gestion.validar_delegado'):
        raise PermissionDenied('Las ausencias y los reclamos deben ser registrados por el delegado.')
    form = form_class(request.POST if request.method == 'POST' else None, user=request.user,
                      initial=initial_formulario(request))
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        if model is ActividadSGR:
            obj.verificacion = 'pendiente'
            obj.imagen_verificacion = False
        if model is ActividadSGR and obj.felicitacion and obj.respaldo_formal and request.user.has_perm('gestion.validar_delegado'):
            obj.informado_por = request.user
        try:
            with transaction.atomic():
                verificar_periodos_abiertos(rango_registro(obj))
                obj.full_clean()
                obj.save()
                if model is ActividadSGR and form.cleaned_data.get('ingresar_tubo'):
                    gestion = ingresar_al_tubo(delegacion=obj.delegacion, responsable=obj.responsable,
                        descripcion=obj.descripcion, solicitante=obj.solicitante_nombre, telefono=obj.solicitante_telefono,
                        fecha=obj.fecha, sufijo=obj.codigo, solicitante_delegado=obj.solicitante_delegado,
                        observaciones=f'Ingresada desde la actividad {obj.codigo}.',
                        fecha_compromiso=form.cleaned_data.get('fecha_compromiso_tubo'))
                    GestionTubo.objects.filter(pk=gestion.pk).update(exige_evidencia=True)
                    ActividadSGR.objects.filter(pk=obj.pk).update(gestion_tubo=gestion)
                    aviso = f'Actividad {obj.codigo} registrada e ingresada al tubo como {gestion.codigo}. {obj.motivo_puntaje}'
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, aviso or f'Actividad registrada ({obj.codigo}). {obj.motivo_puntaje}')
            if model is ActividadSGR and obj.caso_id:
                return redirect('gestion:detalle', modulo='casos', pk=obj.caso_id)
            return redirect('gestion:resultados_sgr')
    return render(request, 'gestion/formulario.html', {'titulo': titulo,
        'items_url': reverse('gestion:items_actividad') if model is ActividadSGR else '',
        'form': form, 'sgr_section': True, 'return_url': reverse('gestion:resultados_sgr')})


def puede_gestionar_periodos(user):
    return has_global_scope(user) and user.has_perm('gestion.gestionar_periodossgr')


def parametros_periodo(form):
    return {campo: form.cleaned_data[campo] for campo in ('anio', 'trimestre')} | {
        'responsable': form.cleaned_data['responsable'].pk,
    }


@login_required
@require_http_methods(['GET', 'POST'])
def gestionar_periodo(request):
    authorize(request.user, ActividadSGR)
    if not puede_gestionar_periodos(request.user):
        raise PermissionDenied('El cierre y la reapertura corresponden a Coordinación.')
    periodos = scoped(request.user, PeriodoSGR).filter(cerrado=True).select_related('delegacion')
    if request.method == 'GET':
        pagina = Paginator(periodos.order_by('-inicio', 'delegacion__nombre', 'pk'), 25).get_page(request.GET.get('pagina'))
        return render(request, 'gestion/periodos_sgr.html', {
            'titulo': 'Períodos cerrados SGR', 'sgr_section': True, 'pagina': pagina,
        })
    if 'periodo' in request.POST:
        identificador = request.POST['periodo']
        if len(identificador) > 19 or not identificador.isascii() or not identificador.isdecimal():
            messages.error(request, 'Selecciona un período válido.')
            return redirect('gestion:gestionar_periodo')
        periodo = get_object_or_404(periodos, pk=int(identificador))
        motivo = request.POST.get('motivo', '').strip()
        if not motivo or len(motivo) > 500:
            messages.error(request, 'Escribe el motivo de la reapertura, hasta 500 caracteres.')
        else:
            anio, trimestre = trimestre_de(periodo.inicio)
            try:
                cambiar_estado_periodo(periodo.delegacion, anio, trimestre, 'reapertura', motivo, request.user, None)
            except ValidationError as exc:
                messages.error(request, exc.messages[0])
            else:
                messages.success(request, 'Período reabierto. Se conservó la copia del cierre anterior.')
        return redirect('gestion:gestionar_periodo')
    form = CambioPeriodoSGRForm(request.POST, user=request.user)
    if not form.is_valid():
        messages.error(request, 'Selecciona un período y funcionario válidos e indica el motivo (hasta 500 caracteres).')
        return redirect('gestion:resultados_sgr')
    datos = form.cleaned_data
    try:
        cambiar_estado_periodo(datos['responsable'].perfil.delegacion, datos['anio'], datos['trimestre'],
                               datos['accion'], datos['motivo'], request.user, form.fields['responsable'].queryset)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        aviso = 'Período cerrado. Se guardaron los resultados del trimestre.' if datos['accion'] == 'cierre' else (
            'Período reabierto. La copia del cierre anterior sigue disponible en el historial.')
        messages.success(request, aviso)
    return redirect(f"{reverse('gestion:resultados_sgr')}?{urlencode(parametros_periodo(form))}")


@login_required
@require_GET
def resultados(request):
    authorize(request.user, ActividadSGR)
    hoy = timezone.localdate()
    data = request.GET
    if not data:
        # Sin selección previa se muestra la propia cuenta; una cuenta sin delegación (p. ej. administración
        # técnica) abre con el primer funcionario disponible en vez de un error de validación.
        opciones = PeriodoSGRForm(user=request.user).fields['responsable'].queryset
        propio = opciones.filter(pk=request.user.pk).exists()
        elegido = request.user.pk if propio else opciones.order_by('perfil__delegacion_id', 'username').values_list('pk', flat=True).first()
        data = {'anio': hoy.year, 'trimestre': (hoy.month - 1) // 3 + 1, 'responsable': elegido or ''}
    form = PeriodoSGRForm(data, user=request.user)
    rows, actividades, ausencias, reclamos = [], [], [], []
    total = base = None
    equipo, detalle, objetivo_equipo = [], None, None
    salon = None
    ve_sensibles = (has_global_scope(request.user) or request.user.has_perm('gestion.validar_delegado')
                    or request.user.has_perm('gestion.add_ausenciasgr'))
    contexto_periodo = {}
    puede_gestionar = puede_gestionar_periodos(request.user)
    puede_comparar = puede_consultar_historico(request.user)
    if form.is_valid():
        anio, trimestre = form.cleaned_data['anio'], form.cleaned_data['trimestre']
        inicio, fin = limites_trimestre(anio, trimestre)
        funcionario = form.cleaned_data['responsable']
        delegacion = funcionario.perfil.delegacion
        periodo = PeriodoSGR.objects.filter(delegacion=delegacion, inicio=inicio).first()
        contexto_periodo = {
            'periodo': periodo, 'parametros_periodo': parametros_periodo(form),
            'inicio_periodo': inicio, 'fin_periodo': fin,
            'puede_gestionar_periodo': puede_gestionar and fin < hoy,
            'movimientos_periodo': periodo.movimientos.select_related('autor').defer('resultados') if periodo and puede_gestionar else (),
        }
        copia_historica = request.GET.get('cierre', '')
        archivos = periodo.movimientos.filter(accion=MovimientoPeriodoSGR.Accion.CIERRE) if periodo else None
        cierre = None
        if (archivos is not None and puede_gestionar and len(copia_historica) <= 19
                and copia_historica.isascii() and copia_historica.isdecimal()):
            cierre = get_object_or_404(archivos, pk=int(copia_historica))
        elif periodo and periodo.cerrado:
            cierre = archivos.first()
        if cierre:
            datos = cierre.resultados
            cerrados = datos['equipo']
            seleccionables = set(form.fields['responsable'].queryset.filter(
                perfil__delegacion_id=delegacion.pk).values_list('pk', flat=True))
            for fila in cerrados:
                fila['seleccionable'] = fila['id'] in seleccionables
                if not ve_sensibles and fila['id'] != request.user.pk:
                    fila['reclamos'] = None
            seleccionado = next((fila for fila in cerrados if fila['id'] == funcionario.pk), None)
            return render(request, 'gestion/resultados_sgr.html', {
                'titulo': 'Resultados SGR', 'sgr_section': True, 'filter_form': form,
                'cierre': cierre, 'delegacion_cerrada': delegacion,
                'equipo_cerrado': cerrados, 'detalle_cerrado': seleccionado,
                'salon': datos['salon'], 'total_equipo': datos['total_equipo'],
                'puede_gestionar_periodos': puede_gestionar, 'puede_comparar_periodos': puede_comparar, **contexto_periodo,
            })
        equipo, detalles, salon, objetivo_equipo = calcular_resultados(
            delegacion.pk, form.fields['responsable'].queryset, anio, trimestre, hoy,
        )
        if funcionario.pk in detalles:
            rows, actividades, ausencias, reclamos, detalle = detalles[funcionario.pk]
            prefetch_related_objects(actividades, 'evidencias')
            total, base = detalle['porcentaje'], detalle['base']
        if salon:
            salon['delegacion'] = delegacion
    for fila_equipo in equipo:
        if not ve_sensibles and fila_equipo['funcionario'].pk != request.user.pk:
            fila_equipo.update(reclamos=None, rrhh=False)
    ve_detalle_sensible = ve_sensibles or (detalle is not None and detalle['funcionario'].pk == request.user.pk)
    if not ve_detalle_sensible:
        ausencias, reclamos = [], []
    promedio_equipo = total_equipo(equipo)
    luz_equipo = semaforo(promedio_equipo, inicio, fin, hoy, []) if form.is_valid() else None
    resumen = {color: sum(1 for r in equipo if r['semaforo']['color'] == color) for color in ('verde', 'naranjo', 'rojo')}
    return render(request, 'gestion/resultados_sgr.html', {'titulo': 'Resultados SGR', 'sgr_section': True, 'filter_form': form,
        'resultados': rows, 'actividades': actividades, 'ausencias': ausencias, 'reclamos': reclamos, 'total': total, 'base': base,
        'detalle': detalle, 'equipo': equipo, 'total_equipo': promedio_equipo, 'resumen_semaforo': resumen,
        'objetivo_equipo': objetivo_equipo, 'salon': salon, 'luz_equipo': luz_equipo,
        've_detalle_sensible': ve_detalle_sensible, 'puede_configurar_metas': puede_configurar_metas(request.user),
        'puede_gestionar_periodos': puede_gestionar, 'puede_comparar_periodos': puede_comparar, **contexto_periodo})


def puede_configurar_metas(user):
    """HU-04/05: el Coordinador (ámbito comunal) o el delegado con la atribución configuran metas y ponderadores."""
    return user.has_perm('gestion.change_itemmeta') and (
        user.has_perm('gestion.validar_delegado') or has_global_scope(user))


@login_required
@transaction.atomic
def configurar_meta(request, pk):
    if request.method not in ('GET', 'POST'):
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(['GET', 'POST'])
    authorize(request.user, ItemMeta, 'change')
    if not puede_configurar_metas(request.user):
        raise PermissionDenied('La configuración corresponde al coordinador o al delegado.')
    items = scoped(request.user, ItemMeta)
    obj = get_object_or_404(items.select_for_update() if request.method == 'POST' else items, pk=pk)
    form = MetaSGRForm(request.POST if request.method == 'POST' else None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        bloquear_delegaciones(obj.delegacion_id)
        form.save()
        messages.success(request, 'Meta y ponderador actualizados.')
        return redirect('gestion:resultados_sgr')
    return render(request, 'gestion/formulario.html', {'titulo': f'Configurar {obj.nombre}', 'form': form,
        'sgr_section': True, 'return_url': reverse('gestion:resultados_sgr')})


@login_required
@require_POST
@transaction.atomic
def verificar_actividad(request, pk):
    """Columna «verificador válido» de la matriz: el delegado marca una actividad como válida (1) o no válida (0)."""
    authorize(request.user, ActividadSGR)
    if not request.user.has_perm('gestion.validar_delegado'):
        raise PermissionDenied('La verificación corresponde al delegado.')
    actividad = get_object_or_404(scoped(request.user, ActividadSGR).select_for_update(), pk=pk)
    try:
        verificar_periodos_abiertos(rango_registro(actividad))
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
        return redirect('gestion:resultados_sgr')
    if actividad.verificacion == 'pendiente' or actividad.evidencias.exists():
        raise PermissionDenied('Esta actividad requiere revisión de su evidencia por el coordinador.')
    estado = request.POST.get('verificacion')
    motivo = ' '.join(request.POST.get('motivo', '').split())[:200]
    if estado not in dict(ActividadSGR.VERIFICACION):
        messages.error(request, 'Elige si la actividad es válida o no válida.')
    elif estado == 'no_valida' and not motivo:
        messages.error(request, 'Indica el motivo por el que la actividad no es válida.')
    else:
        # update(): una actividad antigua puede apuntar a un ítem ya inactivo y no debe revalidarse entera.
        ActividadSGR.objects.filter(pk=actividad.pk).update(
            verificacion=estado, verificacion_motivo=motivo if estado == 'no_valida' else '',
            verificado_por=request.user, verificado_en=timezone.now())
        notificar(actividad.delegacion_id, 'sgr', *(('casos',) if actividad.caso_id else ()))
        messages.success(request, f'Actividad {actividad.codigo} marcada como {dict(ActividadSGR.VERIFICACION)[estado].lower()}.')
    destino = request.POST.get('next', '')
    if url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(destino)
    return redirect('gestion:resultados_sgr')


@login_required
@transaction.atomic
def meta_funcionario(request, pk, user_pk):
    """Ajuste individual de meta y ponderador de un ítem para un funcionario (lo configura el delegado)."""
    if request.method not in ('GET', 'POST'):
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(['GET', 'POST'])
    authorize(request.user, ItemMeta, 'change')
    if not puede_configurar_metas(request.user):
        raise PermissionDenied('La configuración corresponde al coordinador o al delegado.')
    items = scoped(request.user, ItemMeta)
    item = get_object_or_404(items.select_for_update() if request.method == 'POST' else items, pk=pk)
    funcionario = get_object_or_404(get_user_model().objects.filter(is_active=True, perfil__delegacion_id=item.delegacion_id)
                                    .exclude(groups__name='Cliente'), pk=user_pk)
    ajuste = MetaFuncionario.objects.filter(item=item, funcionario=funcionario).first()
    instancia = ajuste or MetaFuncionario(item=item, funcionario=funcionario, meta_cantidad=item.meta_cantidad,
                                          ponderador=item.ponderador)
    form = MetaFuncionarioForm(request.POST if request.method == 'POST' else None, instance=instancia)
    hoy = timezone.localdate()
    volver = (f"{reverse('gestion:resultados_sgr')}?anio={hoy.year}&trimestre={(hoy.month - 1) // 3 + 1}"
              f"&responsable={funcionario.pk}")
    if request.method == 'POST' and form.is_valid():
        bloquear_delegaciones(item.delegacion_id)
        if form.cleaned_data.get('quitar'):
            if ajuste:
                ajuste.delete()
            messages.success(request, 'El funcionario vuelve a la meta y el ponderador del cargo.')
        else:
            obj = form.save(commit=False)
            obj.actualizado_por = request.user
            obj.full_clean()
            obj.save()
            messages.success(request, 'Meta individual actualizada.')
        return redirect(volver)
    nombre = funcionario.get_full_name() or funcionario.username
    return render(request, 'gestion/formulario.html', {
        'titulo': f'Meta de {nombre}: {item.nombre}', 'form': form, 'sgr_section': True, 'return_url': volver,
        'subtitulo': f'Meta del cargo: {item.meta_cantidad} · ponderador {item.ponderador}%.'})
