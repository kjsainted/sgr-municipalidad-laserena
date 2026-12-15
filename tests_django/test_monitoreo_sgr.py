import json
from datetime import timedelta
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from django.core.management import call_command
from django.db import OperationalError
from django.http import HttpResponse
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

from gestion import operacion


# monitorear_sgr llama a close_old_connections(), que consulta la base real aunque la prueba simule su caída.
@pytest.mark.django_db
def test_mide_errores_integraciones_capacidad_y_tareas(settings, tmp_path, monkeypatch, caplog):
    settings.SGR_OPERACION_DIR = tmp_path
    settings.CACHES = {**settings.CACHES, 'operacion': {
        **settings.CACHES['operacion'], 'KEY_PREFIX': f'sgr-prueba-{uuid4().hex}',
    }}
    settings.EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    monkeypatch.setattr(operacion, 'get_connection', Mock(side_effect=OSError('contraseña sintética')))
    monkeypatch.setattr(operacion, 'connection', Mock(cursor=Mock(side_effect=OperationalError('hostname privado'))))
    monkeypatch.setattr(operacion, 'disk_usage', lambda ruta: SimpleNamespace(used=90, total=100))

    ahora = timezone.now()
    assert operacion.guardar_estado('alertas', {'ok': True, 'fecha': (ahora - timedelta(hours=2)).isoformat()})
    assert operacion.guardar_estado('respaldo', {'ok': False, 'fecha': ahora.isoformat(), 'uso_disco': 86})
    registrar_error = operacion.ErroresHTTPMiddleware(lambda request: HttpResponse(status=503))
    assert registrar_error(RequestFactory().get('/privado/?dato=sensible')).status_code == 503

    salida = StringIO()
    call_command('monitorear_sgr', stdout=salida)
    estado = operacion.leer_estado('monitoreo')
    assert json.loads(salida.getvalue()) == estado
    chequeos = {c['nombre']: c for c in estado['chequeos']}
    assert chequeos['Redis']['ok']
    assert not chequeos['Base de datos']['ok'] and not chequeos['SMTP']['ok']
    assert chequeos['Errores HTTP 5xx']['detalle'].startswith('1 en')
    assert not chequeos['Archivos de evidencia']['ok'] and not chequeos['Disco de respaldos']['ok']
    assert 'fuera del intervalo' in chequeos['Generación de alertas SGR']['detalle']
    assert 'Falló' in chequeos['Respaldo automático']['detalle']
    assert 'Alertas operativas SGR' in caplog.text
    assert all(texto not in salida.getvalue() + caplog.text for texto in ('contraseña', 'hostname', 'sensible'))


def test_panel_solo_tecnico_y_advierte_si_monitor_deja_de_publicar(client, mundo, admin_user, settings, tmp_path):
    settings.SGR_OPERACION_DIR = tmp_path
    url = reverse('gestion:monitoreo')
    assert client.get(url).status_code == 302
    client.force_login(mundo['users']['coordinador'])
    assert client.get(url).status_code == 403
    client.force_login(admin_user)
    assert 'Todavía no hay mediciones' in client.get(url).content.decode()

    operacion.guardar_estado('monitoreo', {
        'fecha': (timezone.now() - timedelta(minutes=4)).isoformat(),
        'chequeos': [
            {'nombre': 'Base de datos', 'ok': True, 'detalle': 'Con conexión'},
            {'nombre': 'Respaldo automático', 'ok': False, 'detalle': 'Falló la última ejecución'},
        ],
    })
    pagina = client.get(url)
    contenido = pagina.content.decode()
    assert pagina.status_code == 200 and 'no-store' in pagina.headers['Cache-Control']
    assert 'El monitor dejó de publicar' in contenido
    assert 'Respaldo automático' in contenido
    assert '<span class="badge-status activo">Correcto</span>' in contenido
    assert '<span class="badge-status inactivo">Alerta</span>' in contenido
