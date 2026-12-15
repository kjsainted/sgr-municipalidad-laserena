from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.utils import timezone


class PeriodoSGR(models.Model):
    delegacion = models.ForeignKey('gestion.Delegacion', on_delete=models.PROTECT)
    inicio = models.DateField()
    fin = models.DateField()
    cerrado = models.BooleanField(default=False)

    class Meta:
        default_permissions = ()
        permissions = [('gestionar_periodossgr', 'Puede cerrar y reabrir períodos SGR')]
        constraints = [
            models.UniqueConstraint(fields=('delegacion', 'inicio'), name='periodo_sgr_inicio_unico'),
            models.CheckConstraint(condition=models.Q(fin__gte=models.F('inicio')), name='periodo_sgr_fechas_validas'),
        ]


class MovimientoPeriodoSGR(models.Model):
    class Accion(models.TextChoices):
        CIERRE = 'cierre', 'Cierre'
        REAPERTURA = 'reapertura', 'Reapertura'

    periodo = models.ForeignKey(PeriodoSGR, related_name='movimientos', on_delete=models.PROTECT)
    accion = models.CharField(max_length=10, choices=Accion.choices)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    fecha = models.DateTimeField(default=timezone.now, editable=False)
    motivo = models.CharField(max_length=500)
    resultados = models.JSONField(default=dict, blank=True, encoder=DjangoJSONEncoder)

    class Meta:
        default_permissions = ()
        ordering = ('-pk',)
