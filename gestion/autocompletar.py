"""Búsqueda en el servidor para listas largas de los formularios (atención vinculada, organización)."""
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .access import authorize, delegation_id
from .delegation import active_delegation, has_global_scope
from .models import Atencion, Delegacion, Organizacion

MINIMO = 2
LIMITE = 20

CAMPOS = {
    # Solo atenciones abiertas pueden originar una gestión (mismo criterio que GestionTuboForm).
    'atencion': {
        'model': Atencion, 'filtro': Q(estado__in=['Ingresada', 'En proceso']),
        'buscar': ['folio', 'solicitante_nombre', 'solicitante_rut'], 'orden': '-created_at',
        'texto': lambda a: f'{a.folio} · {a.solicitante_nombre}',
    },
    'organizacion': {
        'model': Organizacion, 'filtro': Q(),
        'buscar': ['nombre', 'registro_pj'], 'orden': 'nombre',
        'texto': lambda o: o.nombre,
    },
}


def delegacion_de_busqueda(user, pedida):
    """La misma delegación que usa el formulario: la propia, la activa o la elegida por una cuenta global."""
    if not has_global_scope(user):
        return delegation_id(user)
    activa = active_delegation(user)
    if activa:
        return activa
    if pedida and str(pedida).isdigit():
        return Delegacion.objects.filter(pk=int(pedida), estado='Activo', deleted_at__isnull=True).values_list(
            'pk', flat=True).first()
    return None


@login_required
@never_cache
@require_GET
def autocompletar(request, campo):
    config = CAMPOS.get(campo)
    if config is None:
        raise Http404
    model = config['model']
    authorize(request.user, model)
    termino = request.GET.get('q', '').strip()[:60]
    if len(termino) < MINIMO:
        return JsonResponse({'resultados': [], 'mas': False, 'mensaje': f'Escribe al menos {MINIMO} caracteres.'})
    org = delegacion_de_busqueda(request.user, request.GET.get('delegacion'))
    if org is None:
        return JsonResponse({'resultados': [], 'mas': False, 'mensaje': 'Elige primero la delegación.'})
    condicion = Q()
    for nombre in config['buscar']:
        condicion |= Q(**{f'{nombre}__icontains': termino})
    query = model.objects.filter(delegacion_id=org, deleted_at__isnull=True).filter(config['filtro']).filter(condicion).order_by(config['orden'])
    filas = list(query[:LIMITE + 1])
    resultados = [{'id': obj.pk, 'texto': config['texto'](obj)} for obj in filas[:LIMITE]]
    return JsonResponse({'resultados': resultados, 'mas': len(filas) > LIMITE,
                         'mensaje': '' if resultados else 'Sin coincidencias en tu delegación.'})
