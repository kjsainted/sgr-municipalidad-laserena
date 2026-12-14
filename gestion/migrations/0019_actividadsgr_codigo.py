from django.db import migrations, models


# Formato vigente antes de guardar el código en la base de datos.
AREAS = {
    'delegado': 'DEL', 'social': 'SOC', 'administrativo': 'APA', 'organizaciones': 'COM',
    'compras': 'CYP', 'planificacion': 'PYG', 'servicios': 'COS', 'seguridad': 'SEG',
}


def rellenar_codigos(apps, schema_editor):
    actividades = apps.get_model('gestion', 'ActividadSGR').objects.using(schema_editor.connection.alias)
    lote = []
    for actividad in actividades.only('id', 'cargo', 'fecha').order_by('pk').iterator(chunk_size=500):
        area = AREAS.get(actividad.cargo, 'SGR')
        actividad.codigo = f'{area}-{actividad.fecha:%m%d}-{actividad.pk}'
        lote.append(actividad)
        if len(lote) == 500:
            actividades.bulk_update(lote, ['codigo'])
            lote.clear()
    if lote:
        actividades.bulk_update(lote, ['codigo'])


class Migration(migrations.Migration):
    dependencies = [('gestion', '0018_gestiontubo_exige_evidencia')]

    operations = [
        migrations.AddField(
            model_name='actividadsgr',
            name='codigo',
            field=models.CharField('Código', max_length=30, null=True, blank=True, editable=False),
        ),
        migrations.RunPython(rellenar_codigos, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='actividadsgr',
            name='codigo',
            field=models.CharField('Código', max_length=30, null=True, blank=True, unique=True, editable=False),
        ),
    ]
