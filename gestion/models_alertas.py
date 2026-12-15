from django.conf import settings
from django.db import models
from django.utils import timezone


class PoliticaAlertasSGR(models.Model):
    class Audiencia(models.TextChoices):
        COORDINACION = 'coordinacion', 'Coordinación'
        SUPERVISION = 'supervision', 'Coordinación y Delegado Municipal'

    delegacion = models.ForeignKey('gestion.Delegacion', on_delete=models.PROTECT)
    audiencia = models.CharField(max_length=16, choices=Audiencia.choices, default=Audiencia.SUPERVISION)
    dias_sin_registro = models.PositiveSmallIntegerField(default=5)
    umbral_avance = models.PositiveSmallIntegerField(default=60)
    vigente_desde = models.DateField(default=timezone.localdate)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        default_permissions = ()
        permissions = [('configurar_alertassgr', 'Puede configurar destinatarios y umbrales de alertas SGR')]
        ordering = ('-vigente_desde', '-pk')
        indexes = [models.Index(fields=('delegacion', 'vigente_desde'))]
        constraints = [
            models.CheckConstraint(condition=models.Q(dias_sin_registro__range=(1, 60)), name='alertas_dias_validos'),
            models.CheckConstraint(condition=models.Q(umbral_avance__range=(1, 100)), name='alertas_umbral_valido'),
        ]


class AlertaSGR(models.Model):
    class Tipo(models.TextChoices):
        VENCIMIENTO = 'vencimiento', 'Vencimiento'
        EVIDENCIA = 'evidencia', 'Evidencia pendiente'
        INACTIVIDAD = 'inactividad', 'Ausencia de registros'
        AVANCE = 'avance', 'Avance bajo el umbral'

    class Origen(models.TextChoices):
        TUBO = 'gestiontubo', 'Tubo de trabajo'
        CARTA = 'carta', 'Tubo de cartas'
        SGR = 'actividadsgr', 'Resultados SGR'

    delegacion = models.ForeignKey('gestion.Delegacion', on_delete=models.PROTECT)
    destinatario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='alertas_sgr')
    responsable = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    politica = models.ForeignKey(PoliticaAlertasSGR, null=True, blank=True, on_delete=models.PROTECT)
    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    origen = models.CharField(max_length=15, choices=Origen.choices)
    clave = models.CharField(max_length=90)
    motivo = models.CharField(max_length=300)
    enlace = models.CharField(max_length=240)
    detectada_en = models.DateTimeField(default=timezone.now, editable=False)
    revisada_en = models.DateTimeField(null=True, blank=True)
    resuelta_en = models.DateTimeField(null=True, blank=True)
    # NULL permite conservar varios episodios resueltos de una misma condición en MySQL.
    activa = models.BooleanField(default=True, null=True)

    class Meta:
        default_permissions = ('view',)
        ordering = ('-detectada_en', '-pk')
        constraints = [
            models.UniqueConstraint(fields=('delegacion', 'destinatario', 'clave', 'activa'),
                                    name='alerta_activa_unica_por_destinatario'),
            models.CheckConstraint(condition=models.Q(activa=True, resuelta_en__isnull=True)
                                    | models.Q(activa__isnull=True, resuelta_en__isnull=False),
                                    name='alerta_estado_resolucion_valido'),
        ]
