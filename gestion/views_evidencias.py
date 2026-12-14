from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from .access import authorize, scoped
from .evidencias import EvidenciaForm, RevisionForm, enviar, revisar
from .models import ActividadSGR, Evidencia, GestionTubo


def destino_autorizado(user, tipo, pk):
    model = {'actividad': ActividadSGR, 'tubo': GestionTubo}.get(tipo)
    if model is None:
        raise Http404
    authorize(user, model)
    query = scoped(user, model)
    # Mobile field work is personal. Delegates, coordinators and readers retain their scoped consultation.
    return get_object_or_404(query, pk=pk)


def evidencia_autorizada(user, pk):
    evidencia = get_object_or_404(Evidencia.objects.select_related('actividad', 'gestion', 'autor', 'revisado_por'), pk=pk)
    destino_autorizado(user, 'actividad' if evidencia.actividad_id else 'tubo',
                      evidencia.actividad_id or evidencia.gestion_id)
    return evidencia


@login_required
@never_cache
@require_GET
def movil(request):
    authorize(request.user, ActividadSGR)
    actividades = scoped(request.user, ActividadSGR).filter(responsable=request.user).select_related('item')
    gestiones = scoped(request.user, GestionTubo).filter(responsable=request.user) if request.user.has_perm('gestion.view_gestiontubo') else GestionTubo.objects.none()
    pendientes = Evidencia.objects.none()
    can_review = request.user.has_perm('gestion.revisar_evidencia')
    if can_review:
        pendientes = Evidencia.objects.filter(estado='pendiente').filter(
            Q(actividad__in=scoped(request.user, ActividadSGR))
            | Q(gestion__in=scoped(request.user, GestionTubo))).select_related('actividad', 'gestion', 'autor')
        posteriores = Evidencia.objects.filter(pk__gt=OuterRef('pk')).filter(
            Q(actividad_id=OuterRef('actividad_id')) | Q(gestion_id=OuterRef('gestion_id')))
        pendientes = pendientes.annotate(reemplazada=Exists(posteriores)).filter(reemplazada=False)
    return render(request, 'gestion/movil.html', {'titulo': 'Trabajo en terreno',
        'actividades': Paginator(actividades, 10).get_page(request.GET.get('actividades')),
        'gestiones': Paginator(gestiones, 10).get_page(request.GET.get('gestiones')),
        'pendientes': Paginator(pendientes, 10).get_page(request.GET.get('revisiones')),
        'can_review': can_review})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def enviar_evidencia(request, tipo, pk):
    destino = destino_autorizado(request.user, tipo, pk)
    if destino.responsable_id != request.user.pk:
        raise PermissionDenied('Solo el funcionario responsable puede adjuntar la evidencia.')
    authorize(request.user, type(destino), 'add' if tipo == 'actividad' else 'change')
    form = EvidenciaForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        evidence = enviar(destino, request.user, **form.cleaned_data)
        messages.success(request, 'Evidencia enviada. El coordinador debe revisarla.')
        return redirect('gestion:evidencia_detalle', pk=evidence.pk)
    return render(request, 'gestion/evidencia_enviar.html', {'titulo': 'Adjuntar evidencia',
        'destino': destino, 'form': form, 'evidencias': destino.evidencias.select_related('autor', 'revisado_por')})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def detalle(request, pk):
    evidence = evidencia_autorizada(request.user, pk)
    current = evidence.destino.evidencias.first().pk == evidence.pk
    can_review = request.user.has_perm('gestion.revisar_evidencia') and request.user.pk not in (
        evidence.autor_id, evidence.destino.responsable_id) and evidence.estado == 'pendiente' and current
    form = RevisionForm(request.POST or None)
    if request.method == 'POST':
        if not can_review:
            raise PermissionDenied('No puedes revisar este envío.')
        if form.is_valid():
            try:
                revisar(evidence, request.user, **form.cleaned_data)
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, 'Revisión registrada.')
                return redirect('gestion:evidencia_detalle', pk=pk)
    return render(request, 'gestion/evidencia_detalle.html', {'titulo': 'Evidencia', 'evidencia': evidence,
        'can_review': can_review, 'current': current, 'form': form,
        'tipo': 'actividad' if evidence.actividad_id else 'tubo'})


@login_required
@never_cache
@require_GET
def archivo(request, pk):
    evidence = evidencia_autorizada(request.user, pk)
    extension = '.png' if evidence.archivo.name.endswith('.png') else '.jpg'
    nombre = f'evidencia-{evidence.destino.codigo}-{pk}{extension}'
    try:
        response = FileResponse(evidence.archivo.open('rb'), filename=nombre)
    except FileNotFoundError as exc:
        raise Http404 from exc
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Content-Security-Policy'] = "default-src 'none'; sandbox"
    return response
