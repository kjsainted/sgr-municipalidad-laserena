"""Widgets de formulario compartidos."""
from django import forms
from django.urls import reverse


class SelectRemoto(forms.Select):
    """Lista que busca en el servidor: el HTML lleva solo la opción elegida, no el catálogo completo.

    La validación sigue a cargo del ModelChoiceField y de su queryset; el widget solo evita enviar
    cientos de opciones al navegador. El script de formularios agrega el buscador.
    """

    def __init__(self, campo, attrs=None, vacio='Sin vincular'):
        self.campo = campo
        self.vacio = vacio
        super().__init__(attrs)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context['widget']['attrs']['data-autocompletar-url'] = reverse('gestion:autocompletar', args=[self.campo])
        context['widget']['attrs']['data-vacio'] = self.vacio
        return context

    def optgroups(self, name, value, attrs=None):
        elegidos = [str(v) for v in value if v not in (None, '')]
        opciones = [self.create_option(name, '', self.vacio, not elegidos, 0)]
        iterador = self.choices
        queryset = getattr(iterador, 'queryset', None)
        if elegidos and queryset is not None:
            etiqueta = iterador.field.label_from_instance
            for indice, obj in enumerate(queryset.filter(pk__in=elegidos), start=1):
                opciones.append(self.create_option(name, str(obj.pk), etiqueta(obj), True, indice))
        return [(None, opciones, 0)]
