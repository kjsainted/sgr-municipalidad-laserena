"""Private, append-only evidence submissions and their coordinator's decision."""
import uuid
from pathlib import Path

from django.conf import settings
from django.db import models
from django.utils import timezone

from cuentas.storage import private_photo_storage


def evidence_path(instance, filename):
    return f'evidencias/{uuid.uuid4().hex}{Path(filename).suffix.lower()}'


class Evidencia(models.Model):
    actividad = models.ForeignKey('gestion.ActividadSGR', null=True, blank=True,
        on_delete=models.PROTECT, related_name='evidencias')
    gestion = models.ForeignKey('gestion.GestionTubo', null=True, blank=True,
        on_delete=models.PROTECT, related_name='evidencias')
    archivo = models.ImageField(upload_to=evidence_path, storage=private_photo_storage)
    descripcion = models.CharField('Descripción de la evidencia', max_length=500)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='evidencias_enviadas')
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    ESTADOS = [('pendiente', 'Pendiente de revisión'), ('aprobada', 'Aprobada'), ('rechazada', 'Rechazada')]
    estado = models.CharField(max_length=12, choices=ESTADOS, default='pendiente', editable=False)
    revisado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.PROTECT, related_name='evidencias_revisadas', editable=False)
    revisado_en = models.DateTimeField(null=True, blank=True, editable=False)
    motivo = models.CharField(max_length=500, blank=True, editable=False)

    class Meta:
        ordering = ['-created_at', '-pk']
        default_permissions = ()
        permissions = [('revisar_evidencia', 'Puede aprobar o rechazar evidencias como coordinador')]
        constraints = [
            models.CheckConstraint(condition=(
                models.Q(actividad__isnull=False, gestion__isnull=True)
                | models.Q(actividad__isnull=True, gestion__isnull=False)), name='evidencia_un_destino'),
            models.CheckConstraint(condition=(
                models.Q(estado='pendiente', revisado_por__isnull=True, revisado_en__isnull=True)
                | models.Q(estado__in=['aprobada', 'rechazada'], revisado_por__isnull=False,
                           revisado_en__isnull=False)), name='evidencia_revision_completa'),
        ]

    @property
    def destino(self):
        return self.actividad if self.actividad_id else self.gestion
