from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .access import authorize, scoped
from .models import ActividadSGR, RevisionPertinenciaSGR
from .periodos import rango_registro, verificar_periodos_abiertos
from .senales import notificar


class RevisionPertinenciaForm(forms.Form):
    estado = forms.ChoiceField(label='Decisión', choices=[
        (ActividadSGR.Pertinencia.ACREDITADA, 'Acreditar el trabajo realizado'),
        (ActividadSGR.Pertinencia.EXCLUIDA, 'Excluir del puntaje'),
    ], widget=forms.Select(attrs={'class': 'form-select'}))
    motivo = forms.CharField(label='Motivo', max_length=500, widget=forms.Textarea(
        attrs={'class': 'form-control', 'rows': 3}),
        help_text='Describe la evidencia revisada y el fundamento de la decisión.')


@login_required
@require_http_methods(['GET', 'POST'])
@never_cache
def revisar_pertinencia(request, pk):
    authorize(request.user, ActividadSGR)
    consulta = scoped(request.user, ActividadSGR)
    actividad = get_object_or_404(consulta.select_related('item', 'responsable'), pk=pk)
    permiso = request.user.has_perm('gestion.revisar_pertinencia')
    propia = actividad.responsable_id == request.user.pk
    if not permiso and not propia:
        raise PermissionDenied
    puede_revisar = permiso and not propia
    form = RevisionPertinenciaForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST':
        if not puede_revisar:
            raise PermissionDenied('La revisión requiere una persona distinta del responsable.')
        if form.is_valid():
            try:
                with transaction.atomic():
                    actividad = get_object_or_404(consulta.select_for_update(), pk=pk)
                    if actividad.responsable_id == request.user.pk:
                        raise PermissionDenied
                    rangos = [rango_registro(actividad)]
                    if actividad.gestion_tubo_id:
                        rangos.append(rango_registro(actividad.gestion_tubo))
                    verificar_periodos_abiertos(*rangos)
                    datos = form.cleaned_data
                    if actividad.pertinencia == datos['estado']:
                        raise ValidationError('La actividad ya tiene esta decisión registrada.')
                    RevisionPertinenciaSGR.objects.create(
                        actividad=actividad, autor=request.user, estado_anterior=actividad.pertinencia, **datos,
                    )
                    consulta.filter(pk=pk).update(pertinencia=datos['estado'])
                    notificar(actividad.delegacion_id, 'sgr', 'tubo')
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, 'Decisión registrada en el historial de la actividad.')
                return redirect('gestion:actividad_pertinencia', pk=pk)
    return render(request, 'gestion/revision_pertinencia.html', {
        'titulo': 'Revisión de pertinencia', 'actividad': actividad, 'form': form,
        'trimestre': (actividad.fecha.month - 1) // 3 + 1,
        'puede_revisar': puede_revisar, 'revisiones': actividad.revisiones_pertinencia.select_related('autor'),
        'evidencias': actividad.evidencias.all(), 'sgr_section': True,
    })
