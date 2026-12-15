from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .access import authorize, scoped
from .alertas import actualizar_alertas
from .models import AlertaSGR, Delegacion, PoliticaAlertasSGR


class PoliticaAlertasForm(forms.ModelForm):
    dias_sin_registro = forms.IntegerField(label='Días hábiles sin registros', min_value=1, max_value=60)
    umbral_avance = forms.IntegerField(label='Umbral (% del objetivo al día)', min_value=1, max_value=100)
    vigente_desde = forms.DateField(label='Vigente desde', widget=forms.DateInput(
        format='%Y-%m-%d', attrs={'type': 'date'}))

    class Meta:
        model = PoliticaAlertasSGR
        fields = ['delegacion', 'audiencia', 'dias_sin_registro', 'umbral_avance', 'vigente_desde']
        labels = {'delegacion': 'Delegación', 'audiencia': 'Destinatarios'}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        hoy = timezone.localdate()
        self.fields['delegacion'].queryset = scoped(user, Delegacion).filter(estado='Activo')
        self.fields['vigente_desde'].initial = hoy
        self.fields['vigente_desde'].widget.attrs['min'] = hoy.isoformat()
        for campo in self.fields.values():
            campo.widget.attrs['class'] = 'form-select' if isinstance(campo.widget, forms.Select) else 'form-control'

    def clean_vigente_desde(self):
        fecha = self.cleaned_data['vigente_desde']
        if fecha < timezone.localdate():
            raise forms.ValidationError('Elige hoy o una fecha futura para la nueva configuración.')
        return fecha


def alertas_propias(user):
    origenes = [origen for origen in AlertaSGR.Origen.values if user.has_perm(f'gestion.view_{origen}')]
    return scoped(user, AlertaSGR).filter(destinatario=user, origen__in=origenes)


@login_required
@require_GET
def bandeja(request):
    authorize(request.user, AlertaSGR)
    historial = request.GET.get('estado') == 'historial'
    pendientes = alertas_propias(request.user).filter(activa=True, revisada_en__isnull=True)
    query = alertas_propias(request.user) if historial else pendientes
    pagina = Paginator(query.select_related('delegacion', 'responsable'), 25).get_page(request.GET.get('pagina'))
    return render(request, 'gestion/alertas.html', {
        'titulo': 'Alertas SGR', 'pagina': pagina, 'historial': historial,
        'pendientes': pendientes.count(),
    })


@login_required
@require_POST
def marcar_revisada(request, pk):
    authorize(request.user, AlertaSGR)
    aviso = get_object_or_404(alertas_propias(request.user), pk=pk)
    AlertaSGR.objects.filter(pk=aviso.pk, revisada_en__isnull=True).update(revisada_en=timezone.now())
    messages.success(request, 'Alerta marcada como revisada.')
    return redirect('gestion:alertas')


@login_required
@require_POST
def generar(request):
    authorize(request.user, AlertaSGR)
    for delegacion in scoped(request.user, Delegacion).filter(estado='Activo').iterator():
        actualizar_alertas(delegacion)
    messages.success(request, 'Se actualizaron las alertas de tu ámbito.')
    return redirect('gestion:alertas')


@login_required
@require_http_methods(['GET', 'POST'])
def configurar(request):
    authorize(request.user, AlertaSGR)
    if not request.user.has_perm('gestion.configurar_alertassgr'):
        raise PermissionDenied('La configuración de alertas corresponde a Coordinación.')
    form = PoliticaAlertasForm(request.POST if request.method == 'POST' else None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        politica = form.save(commit=False)
        politica.autor = request.user
        politica.save()
        messages.success(request, 'Configuración guardada. Se aplicará desde la fecha de vigencia.')
        return redirect('gestion:alertas_configurar')
    historial = scoped(request.user, PoliticaAlertasSGR).select_related('delegacion', 'autor')
    pagina = Paginator(historial, 25).get_page(request.GET.get('pagina'))
    return render(request, 'gestion/alertas_configurar.html', {
        'titulo': 'Configuración de alertas', 'form': form, 'pagina': pagina,
    })
