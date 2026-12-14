"""Organiza un formulario en secciones y decide el ancho de cada campo (patrón común de los formularios)."""
from django import forms, template

from gestion.widgets import SelectRemoto

register = template.Library()

TIPOS_MEDIOS = {'date', 'datetime-local', 'time', 'number', 'tel', 'email'}


def es_medio(form, campo):
    nombre, widget = campo.name, campo.field.widget
    if nombre in getattr(form, 'campos_anchos', ()):
        return False
    if nombre in getattr(form, 'campos_medios', ()) or nombre.endswith('_rut'):
        return True
    if isinstance(widget, (forms.CheckboxInput, forms.Textarea, SelectRemoto, forms.SelectMultiple)):
        return False
    if isinstance(widget, forms.Select):
        return True
    return (widget.attrs.get('type') or getattr(widget, 'input_type', '')) in TIPOS_MEDIOS


@register.filter
def bloques(form):
    """[{'titulo': str|None, 'campos': [{'campo': BoundField, 'medio': bool}]}] según form.secciones."""
    secciones = getattr(form, 'secciones', ())
    seccion_de = {nombre: indice for indice, (_, nombres) in enumerate(secciones) for nombre in nombres}
    resultado = [{'titulo': None, 'campos': []}] + [{'titulo': titulo, 'campos': []} for titulo, _ in secciones]
    actual = 0
    for campo in form.visible_fields():
        if campo.name in seccion_de:
            actual = seccion_de[campo.name] + 1
        resultado[actual]['campos'].append({'campo': campo, 'medio': es_medio(form, campo)})
    return [bloque for bloque in resultado if bloque['campos']]
