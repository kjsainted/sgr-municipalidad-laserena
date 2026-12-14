from datetime import date

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


MIGRACION_BASE = [('gestion', '0017_evidencias_privadas')]


def migrar(destinos):
    executor = MigrationExecutor(connection)
    executor.migrate(destinos)
    return executor.loader.project_state(destinos).apps


def comprobar_datos_migrados(apps, gestion_id, codigos):
    gestion = apps.get_model('gestion', 'GestionTubo').objects.get(pk=gestion_id)
    assert not gestion.exige_evidencia
    assert (gestion.codigo, gestion.estado) == ('TUB-12345', 'Realizado')

    actividades = apps.get_model('gestion', 'ActividadSGR').objects.filter(pk__in=codigos)
    assert dict(actividades.values_list('pk', 'codigo')) == codigos
    assert set(actividades.values_list('gestion_tubo_id', flat=True)) == {gestion_id}


@pytest.mark.django_db(transaction=True)
def test_migraciones_evidencias_ida_y_vuelta(mundo):
    assert connection.vendor == 'mysql'
    assert connection.settings_dict['NAME'] == connection.settings_dict['TEST']['NAME']
    ultimos = MigrationExecutor(connection).loader.graph.leaf_nodes()
    try:
        anteriores = migrar(MIGRACION_BASE)
        gestion = anteriores.get_model('gestion', 'GestionTubo').objects.create(
            codigo='TUB-12345', nombre='Orientación anterior', delegacion_id=mundo['a'].pk,
            responsable_id=mundo['users']['editor_a'].pk, solicitante='Camila Rojas',
            solicitante_telefono='912345678', estado='Realizado',
        )
        modelo_actividad = anteriores.get_model('gestion', 'ActividadSGR')
        codigos = {}
        for cargo, area, fecha in (
            ('social', 'SOC', date(2026, 9, 3)),
            ('compras', 'CYP', date(2026, 11, 22)),
            ('cargo histórico', 'SGR', date(2026, 11, 22)),
        ):
            actividad = modelo_actividad.objects.create(
                delegacion_id=mundo['a'].pk, responsable_id=mundo['users']['editor_a'].pk,
                item_id=mundo['meta_a'].pk, gestion_tubo_id=gestion.pk, fecha=fecha, cargo=cargo,
                descripcion='Actividad histórica',
            )
            codigos[actividad.pk] = f'{area}-{fecha:%m%d}-{actividad.pk}'

        nuevos = migrar(ultimos)
        comprobar_datos_migrados(nuevos, gestion.pk, codigos)

        anteriores = migrar(MIGRACION_BASE)
        assert anteriores.get_model('gestion', 'GestionTubo').objects.filter(pk=gestion.pk).exists()
        assert anteriores.get_model('gestion', 'ActividadSGR').objects.filter(pk__in=codigos).count() == len(codigos)
    finally:
        nuevos = migrar(ultimos)

    comprobar_datos_migrados(nuevos, gestion.pk, codigos)
