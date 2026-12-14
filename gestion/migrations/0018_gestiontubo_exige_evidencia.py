from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('gestion', '0017_evidencias_privadas')]

    operations = [
        migrations.AddField(
            model_name='gestiontubo',
            name='exige_evidencia',
            field=models.BooleanField(default=False, editable=False),
        ),
    ]
