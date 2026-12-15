from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from gestion.models import ActividadSGR, PeriodoSGR


pytestmark = pytest.mark.django_db


@pytest.fixture
def dos_cierres(client, mundo, monkeypatch):
    hoy = date(2026, 3, 31)
    monkeypatch.setattr(timezone, 'localdate', lambda: hoy)
    item = mundo['meta_a']
    item.meta_cantidad = 10
    item.ponderador = 100
    item.save()
    responsable = mundo['users']['editor_a']
    for trimestre, fecha in [(1, date(2026, 3, 31)), (2, date(2026, 6, 30))]:
        hoy = fecha
        ActividadSGR.objects.create(
            delegacion=mundo['a'], responsable=responsable, item=item, cargo='administrativo',
            fecha=hoy, descripcion=f'Actividad del trimestre {trimestre}',
            solicitante_nombre='Persona de prueba', solicitante_telefono='912345678',
        )
    hoy = date(2026, 7, 1)
    client.force_login(mundo['users']['coordinador'])
    cerrar = reverse('gestion:gestionar_periodo')
    for trimestre, meta in [(1, 10), (2, 20)]:
        item.meta_cantidad = meta
        item.save(update_fields=['meta_cantidad'])
        response = client.post(cerrar, {
            'anio': 2026, 'trimestre': trimestre, 'responsable': responsable.pk,
            'accion': 'cierre', 'motivo': 'Cierre trimestral para verificación',
        })
        assert response.status_code == 302
    item.meta_cantidad = 50
    item.save(update_fields=['meta_cantidad'])
    return tuple(PeriodoSGR.objects.filter(delegacion=mundo['a']).order_by('inicio'))


def test_compara_objetivos_y_metas_guardados_por_cargo(client, mundo, dos_cierres):
    base, comparado = dos_cierres
    respuesta = client.get(reverse('gestion:comparar_periodos'), {
        'base': base.pk, 'comparado': comparado.pk, 'persona': mundo['users']['editor_a'].pk,
    })
    assert respuesta.status_code == 200
    fila = respuesta.context['persona']
    assert Decimal(fila['antes']['porcentaje']) == 10
    assert Decimal(fila['despues']['porcentaje']) == 5
    assert fila['diferencia'] == -5
    assert fila['antes']['indicadores'][0]['meta']['cantidad'] == 10
    assert fila['despues']['indicadores'][0]['meta']['cantidad'] == 20
    assert all(cierre.resultados['reglas']['version'] for cierre in respuesta.context['cierres'])
    contenido = respuesta.content.decode()
    assert 'Objetivo' in contenido and 'Indicadores de editor_a' in contenido


def test_comparacion_impide_consultar_fuera_del_ambito_y_entre_delegaciones(client, mundo, dos_cierres):
    base, comparado = dos_cierres
    assert client.post(reverse('gestion:gestionar_periodo'), {
        'anio': 2026, 'trimestre': 2, 'responsable': mundo['users']['lector_b'].pk,
        'accion': 'cierre', 'motivo': 'Cierre de otra delegación',
    }).status_code == 302
    otra = PeriodoSGR.objects.get(delegacion=mundo['b'])
    url = reverse('gestion:comparar_periodos')
    assert 'misma delegación' in client.get(url, {'base': base.pk, 'comparado': otra.pk}).content.decode()
    assert 'debe ser posterior' in client.get(url, {'base': comparado.pk, 'comparado': base.pk}).content.decode()
    sesion = client.session
    sesion['active_delegation_id'] = mundo['b'].pk
    sesion.save()
    respuesta = client.get(url, {'base': base.pk, 'comparado': comparado.pk})
    assert not respuesta.context['form'].is_valid()
    assert 'cierres' not in respuesta.context
    client.force_login(mundo['users']['editor_a'])
    assert client.get(url).status_code == 403
