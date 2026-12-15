from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .operacion import leer_estado, segundos_desde


@login_required
@require_safe
@never_cache
def monitoreo(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    estado = leer_estado('monitoreo')
    antiguedad = segundos_desde(estado, timezone.now())
    return render(request, 'gestion/monitoreo.html', {
        'titulo': 'Monitoreo operativo', 'chequeos': estado.get('chequeos', []),
        'minutos': int(antiguedad // 60) if antiguedad is not None else None,
        'desactualizado': antiguedad is not None and antiguedad >= 180,
    })
