from decimal import Decimal
from urllib.parse import urlencode

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .access import authorize, scoped
from .delegation import has_global_scope
from .models import ActividadSGR, MovimientoPeriodoSGR, PeriodoSGR


def puede_consultar_historico(user):
    return has_global_scope(user) or user.has_perm('gestion.validar_delegado')


class ComparacionPeriodosForm(forms.Form):
    base = forms.ModelChoiceField(label='Período base', queryset=PeriodoSGR.objects.none())
    comparado = forms.ModelChoiceField(label='Período de comparación', queryset=PeriodoSGR.objects.none())
    persona = forms.IntegerField(min_value=1, max_value=2**63 - 1, required=False, widget=forms.HiddenInput)

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        periodos = scoped(user, PeriodoSGR).filter(cerrado=True).select_related('delegacion').order_by('-inicio', 'pk')
        for nombre in ('base', 'comparado'):
            self.fields[nombre].queryset = periodos
            self.fields[nombre].label_from_instance = lambda p: f'{p.delegacion.nombre} · {p.inicio:%d/%m/%Y}–{p.fin:%d/%m/%Y}'
            self.fields[nombre].widget.attrs['class'] = 'form-select'

    def clean(self):
        datos = super().clean()
        base, comparado = datos.get('base'), datos.get('comparado')
        if base and comparado:
            if base.delegacion_id != comparado.delegacion_id:
                self.add_error('comparado', 'Selecciona dos períodos de la misma delegación.')
            elif base.inicio >= comparado.inicio:
                self.add_error('comparado', 'El período de comparación debe ser posterior al período base.')
        return datos


def ultimo_cierre(periodo):
    return periodo.movimientos.filter(accion=MovimientoPeriodoSGR.Accion.CIERRE).first()


def diferencias_por_persona(base, comparado, base_id, comparado_id):
    personas_base = {persona['id']: persona for persona in base['equipo']}
    personas_comparadas = {persona['id']: persona for persona in comparado['equipo']}
    filas = []
    for pk in personas_base.keys() | personas_comparadas.keys():
        antes = personas_base.get(pk)
        despues = personas_comparadas.get(pk)
        diferencia = None
        mismo_cargo = antes and despues and antes['cargo'] == despues['cargo']
        if mismo_cargo and antes['porcentaje'] is not None and despues['porcentaje'] is not None:
            diferencia = Decimal(despues['porcentaje']) - Decimal(antes['porcentaje'])
        filas.append({
            'id': pk, 'nombre': (despues or antes)['nombre'], 'antes': antes, 'despues': despues,
            'diferencia': diferencia, 'cambio_cargo': bool(antes and despues and not mismo_cargo),
            'enlace': '?' + urlencode({'base': base_id, 'comparado': comparado_id, 'persona': pk}),
        })
    return sorted(filas, key=lambda fila: (fila['nombre'].casefold(), fila['id']))


@login_required
@require_GET
def comparar_periodos(request):
    authorize(request.user, ActividadSGR)
    if not puede_consultar_historico(request.user):
        raise PermissionDenied('La comparación de períodos corresponde a supervisión.')
    form = ComparacionPeriodosForm(request.GET or None, user=request.user)
    contexto = {'titulo': 'Comparar trimestres cerrados', 'sgr_section': True, 'form': form}
    if form.is_valid():
        periodo_base = form.cleaned_data['base']
        periodo_comparado = form.cleaned_data['comparado']
        cierre_base = ultimo_cierre(periodo_base)
        cierre_comparado = ultimo_cierre(periodo_comparado)
        if cierre_base and cierre_comparado:
            filas = diferencias_por_persona(cierre_base.resultados, cierre_comparado.resultados,
                                            periodo_base.pk, periodo_comparado.pk)
            persona = next((fila for fila in filas if fila['id'] == form.cleaned_data['persona']), None)
            contexto.update(cierres=(cierre_base, cierre_comparado), filas=filas, persona=persona)
        else:
            form.add_error(None, 'No se encontró la copia de cierre para uno de los períodos.')
    return render(request, 'gestion/comparar_periodos.html', contexto)
