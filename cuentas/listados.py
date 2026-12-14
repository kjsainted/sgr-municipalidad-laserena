from io import BytesIO
from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from gestion.exportacion import FILA_ENCABEZADO, FUENTE, ROJO_OSCURO

ESTADOS = ('Activo', 'Inactivo')
TAMANOS = (5, 15, 30)


def filtros(request):
    estado = request.GET.get('estado', '')
    tamano = request.GET.get('tamano', '15')
    return {
        'q': request.GET.get('q', '').strip()[:140],
        'estado': estado if estado in ESTADOS else '',
        'tamano': next((size for size in TAMANOS if str(size) == tamano), 15),
    }


def pagina_listado(request, queryset, state):
    page = Paginator(queryset, state['tamano']).get_page(request.GET.get('pagina'))

    def enlace(**params):
        return '?' + urlencode({**state, **params})

    return {
        'page_obj': page,
        'state': state,
        'estados': ESTADOS,
        'tamanos': TAMANOS,
        'prev_url': enlace(pagina=page.previous_page_number()) if page.has_previous() else '',
        'next_url': enlace(pagina=page.next_page_number()) if page.has_next() else '',
        'pagination': [
            {'number': number, 'url': enlace(pagina=number) if isinstance(number, int) else '',
             'current': number == page.number}
            for number in page.paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1)
        ],
        'export_url': enlace(exportar='excel'),
    }


def libro_cuentas(titulo, columnas, filas, state):
    libro = Workbook()
    hoja = libro.active
    hoja.title = titulo
    hoja['A1'] = 'Ilustre Municipalidad de La Serena · Sistema de Gestión de Resultados'
    hoja['A2'] = titulo
    hoja['A3'] = ' · '.join(filter(None, (
        f'Búsqueda «{state["q"]}»' if state['q'] else '',
        f'Estado: {state["estado"]}' if state['estado'] else '',
    ))) or 'Sin filtros'
    hoja['A3'].data_type = 's'
    anchos = [len(label) for label in columnas]
    for indice, label in enumerate(columnas, 1):
        cell = hoja.cell(FILA_ENCABEZADO, indice, label)
        cell.font = Font(name=FUENTE, color='FFFFFF', bold=True)
        cell.fill = PatternFill('solid', fgColor=ROJO_OSCURO)
    for numero, fila in enumerate(filas, FILA_ENCABEZADO + 1):
        for indice, value in enumerate(fila, 1):
            texto = str(value)
            hoja.cell(numero, indice, texto).data_type = 's'
            anchos[indice - 1] = max(anchos[indice - 1], len(texto))
    for indice, ancho in enumerate(anchos, 1):
        hoja.column_dimensions[get_column_letter(indice)].width = min(max(ancho + 3, 12), 60)
    ultima = get_column_letter(len(columnas))
    for numero in range(1, 4):
        hoja.merge_cells(f'A{numero}:{ultima}{numero}')
    hoja.freeze_panes = f'A{FILA_ENCABEZADO + 1}'
    hoja.auto_filter.ref = f'A{FILA_ENCABEZADO}:{ultima}{hoja.max_row}'
    salida = BytesIO()
    libro.save(salida)
    response = HttpResponse(salida.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="sgr-{titulo.lower()}.xlsx"'
    return response
