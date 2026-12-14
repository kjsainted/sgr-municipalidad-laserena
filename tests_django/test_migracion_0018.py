import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


MIGRACION_BASE = [('gestion', '0017_evidencias_privadas')]


def migrar(destinos):
    executor = MigrationExecutor(connection)
    executor.migrate(destinos)
    return executor.loader.project_state(destinos).apps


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
        nuevos = migrar(ultimos)
        actual = nuevos.get_model('gestion', 'GestionTubo').objects.get(pk=gestion.pk)
        assert not actual.exige_evidencia
        assert (actual.codigo, actual.estado) == ('TUB-12345', 'Realizado')

        anteriores = migrar(MIGRACION_BASE)
        assert anteriores.get_model('gestion', 'GestionTubo').objects.filter(pk=gestion.pk).exists()
    finally:
        nuevos = migrar(ultimos)

    assert not nuevos.get_model('gestion', 'GestionTubo').objects.get(pk=gestion.pk).exige_evidencia
