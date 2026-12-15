"""Evidence operations share a parent row lock; old submissions cannot supersede new ones."""
from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from cuentas.forms import validated_photo
from .models import ActividadSGR, Evidencia
from .senales import notificar
from .access import authorize, scoped
from .periodos import rango_registro, verificar_periodos_abiertos

MAX_EVIDENCIA_BYTES = 5 * 1024 * 1024


def pendientes_vigentes(query):
    posteriores = Evidencia.objects.filter(pk__gt=OuterRef('pk')).filter(
        Q(actividad_id=OuterRef('actividad_id')) | Q(gestion_id=OuterRef('gestion_id')),
    )
    return query.filter(estado='pendiente').filter(~Exists(posteriores))


class EvidenciaForm(forms.Form):
    archivo = forms.FileField(label='Fotografía de la evidencia',
        help_text='JPEG o PNG de hasta 5 MiB. Puedes tomar una foto con la cámara o elegir un archivo.',
        widget=forms.FileInput(attrs={'accept': 'image/jpeg,image/png', 'capture': 'environment', 'class': 'form-control'}))
    descripcion = forms.CharField(label='Descripción de la evidencia', max_length=500,
        widget=forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}))

    def clean_archivo(self):
        return validated_photo(self.cleaned_data['archivo'], MAX_EVIDENCIA_BYTES)


class RevisionForm(forms.Form):
    estado = forms.ChoiceField(choices=[('aprobada', 'Aprobar'), ('rechazada', 'Rechazar')],
                              widget=forms.Select(attrs={'class': 'form-select'}))
    motivo = forms.CharField(label='Observación', required=False, max_length=500,
                            widget=forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}))

    def clean(self):
        data = super().clean()
        if data.get('estado') == 'rechazada' and not data.get('motivo'):
            self.add_error('motivo', 'Explica qué debe corregir el funcionario.')
        return data


def enviar(destino, user, archivo, descripcion):
    authorize(user, type(destino), 'add' if isinstance(destino, ActividadSGR) else 'change')
    if destino.responsable_id != user.pk or not user.is_active:
        raise PermissionDenied('Solo el funcionario responsable puede adjuntar la evidencia.')
    evidence = None
    try:
        with transaction.atomic():
            # The caller resolves the authorized parent. Recheck archival under the lock.
            destino = scoped(user, type(destino)).select_for_update().get(pk=destino.pk)
            if destino.responsable_id != user.pk:
                raise PermissionDenied
            verificar_periodos_abiertos(rango_registro(destino))
            field = 'actividad' if isinstance(destino, ActividadSGR) else 'gestion'
            evidence = Evidencia(**{field: destino}, autor=user, archivo=archivo, descripcion=descripcion)
            evidence.save()
            if field == 'actividad':
                ActividadSGR.objects.filter(pk=destino.pk).update(imagen_verificacion=True,
                    verificacion='pendiente', verificacion_motivo='', verificado_por=None, verificado_en=None)
            notificar(destino.delegacion_id, 'sgr', 'tubo')
            return evidence
    except Exception:
        if evidence and evidence.archivo.name:
            evidence.archivo.delete(save=False)
        raise


def revisar(evidencia, user, estado, motivo):
    if not user.is_active or not user.has_perm('gestion.revisar_evidencia'):
        raise PermissionDenied('La revisión corresponde al coordinador.')
    with transaction.atomic():
        authorize(user, type(evidencia.destino))
        destino = scoped(user, type(evidencia.destino)).select_for_update().get(pk=evidencia.destino.pk)
        evidencia = Evidencia.objects.select_for_update().get(pk=evidencia.pk)
        if user.pk in (evidencia.autor_id, destino.responsable_id):
            raise PermissionDenied('La revisión debe realizarla otra persona.')
        verificar_periodos_abiertos(rango_registro(destino))
        if evidencia.estado != 'pendiente':
            raise ValidationError('Esta evidencia ya fue revisada. La decisión se conserva en el historial.')
        if destino.evidencias.first().pk != evidencia.pk:
            raise ValidationError('Hay una evidencia más reciente. Revisa el último envío.')
        if estado not in ('aprobada', 'rechazada') or (estado == 'rechazada' and not motivo.strip()):
            raise ValidationError('Selecciona una decisión e indica el motivo del rechazo.')
        evidencia.estado, evidencia.motivo = estado, motivo.strip()
        evidencia.revisado_por, evidencia.revisado_en = user, timezone.now()
        evidencia.save(update_fields=['estado', 'motivo', 'revisado_por', 'revisado_en'])
        if evidencia.actividad_id:
            ActividadSGR.objects.filter(pk=destino.pk).update(
                verificacion='valida' if estado == 'aprobada' else 'no_valida',
                verificacion_motivo=evidencia.motivo, verificado_por=user, verificado_en=evidencia.revisado_en)
        notificar(destino.delegacion_id, 'sgr', 'tubo', *(('casos',) if evidencia.actividad_id else ()))
