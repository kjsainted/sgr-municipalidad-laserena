from django.conf import settings
from django.db import models
from django.utils import timezone

from .models_integrado import ActividadSGR


class RevisionPertinenciaSGR(models.Model):
    actividad = models.ForeignKey(ActividadSGR, on_delete=models.PROTECT, related_name='revisiones_pertinencia')
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    estado_anterior = models.CharField(max_length=12, choices=ActividadSGR.Pertinencia.choices)
    estado = models.CharField(max_length=12, choices=ActividadSGR.Pertinencia.choices)
    motivo = models.CharField(max_length=500)
    fecha = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        default_permissions = ()
        ordering = ('-pk',)
