"""Medición HTTP optativa contra MySQL y Redis locales, con datos de prueba desechables."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from math import ceil
from threading import Barrier
from time import perf_counter
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from cuentas.models import Perfil
from gestion.integrado import limites_trimestre, trimestres_anteriores
from gestion.management.commands.seed_demo import fictitious_rut
from gestion.models import ActividadSGR, Atencion, ItemMeta


@pytest.mark.skipif(os.getenv('SGR_RUN_PERFORMANCE') != '1', reason='Medición optativa con carga sintética')
@pytest.mark.django_db(transaction=True)
def test_latencia_registro_consulta_y_tablero(live_server, mundo, settings):
    personas = [mundo['users']['editor_a']]
    rol = Group.objects.get(name='Operador / Funcionario')
    for n in range(5):
        persona = get_user_model().objects.create(username=f'operador-carga-{n}')
        persona.groups.add(rol)
        Perfil.objects.create(user=persona, delegacion=mundo['a'], rut=fictitious_rut(27000000 + n))
        personas.append(persona)
    hoy = timezone.localdate()
    Perfil.objects.filter(user__in=personas).update(cargo_sgr='administrativo')
    anio, trimestre = next(trimestres_anteriores(hoy.year, (hoy.month - 1) // 3 + 1, 1))
    inicio, _ = limites_trimestre(anio, trimestre)

    ItemMeta.objects.bulk_create([
        ItemMeta(delegacion=mundo['a'], codigo=f'IT-ENS-{n:02d}', nombre=f'Meta sintética {n}',
                 unidad_medida='Acciones', meta_cantidad=100, cargo_sgr='administrativo')
        for n in range(1, 50)
    ])
    metas = list(ItemMeta.objects.filter(delegacion=mundo['a']))
    base = {'delegacion': mundo['a'], 'solicitante_rut': '12345678-5', 'solicitante_nombre': 'Persona ficticia'}
    Atencion.objects.bulk_create([
        Atencion(**base, tipo=mundo['tipo_a'], subatencion=mundo['sub_a'], responsable=personas[n % 6],
                 folio=f'ATN-ENS-{n:05d}', descripcion='Atención de carga sintética')
        for n in range(1800)
    ], batch_size=300)
    ActividadSGR.objects.bulk_create([
        ActividadSGR(delegacion=mundo['a'], responsable=personas[n % 6], item=metas[n % len(metas)],
                     codigo=f'SGR-ENS-{n:04d}', fecha=inicio + timedelta(days=n // 30), cargo='administrativo',
                     created_at=timezone.make_aware(datetime.combine(inicio + timedelta(days=n // 30), time(12))),
                     descripcion='Actividad de carga sintética', solicitante_nombre='Persona ficticia',
                     solicitante_telefono='912345678')
        for n in range(1800)
    ], batch_size=300)

    crear_atencion = reverse('gestion:crear', args=['atenciones'])
    crear_actividad = reverse('gestion:actividad_crear')
    listado = reverse('gestion:listado', args=['atenciones'])
    resultados = reverse('gestion:resultados_sgr')
    cookies = []
    for persona in personas:
        cliente = Client()
        cliente.force_login(persona)
        assert cliente.get(crear_atencion).status_code == 200
        cookies.append((cliente.cookies[settings.SESSION_COOKIE_NAME].value, cliente.cookies[settings.CSRF_COOKIE_NAME].value))

    barrera = Barrier(len(personas))

    def recorrido(n):
        sesion, csrf = cookies[n]
        cabeceras = {'Cookie': f'{settings.SESSION_COOKIE_NAME}={sesion}; {settings.CSRF_COOKIE_NAME}={csrf}'}

        def solicitar(ruta, destino=None, **campos):
            datos = urlencode({'csrfmiddlewaretoken': csrf, **campos}).encode() if campos else None
            peticion = Request(live_server.url + ruta, data=datos, headers=cabeceras)
            comienzo = perf_counter()
            with urlopen(peticion, timeout=12) as respuesta:
                contenido = respuesta.read()
                duracion = perf_counter() - comienzo
                assert respuesta.status == 200
                assert urlparse(respuesta.url).path == (destino or ruta.split('?')[0]), (
                    contenido.decode().partition('error-summary')[2].partition('</div>')[0]
                )
            return duracion, contenido

        mediciones = {'Registro de atención': [], 'Registro SGR': [], 'Consulta filtrada': [], 'Tablero consolidado': []}
        for vuelta in range(4):
            barrera.wait(timeout=30)
            tiempo, contenido = solicitar(crear_atencion, listado, tipo=mundo['tipo_a'].pk,
                subatencion=mundo['sub_a'].pk, solicitante_nombre='Persona de ensayo HTTP',
                solicitante_rut='12345678-5', descripcion=f'Carga HTTP atención {n}-{vuelta}', estado='Ingresada')
            mediciones['Registro de atención'].append(tiempo)
            tiempo, contenido = solicitar(crear_actividad, resultados, cargo='administrativo', item=mundo['meta_a'].pk,
                fecha=hoy.isoformat(), solicitante_nombre='Persona de ensayo HTTP', solicitante_telefono='912345678',
                descripcion=f'Carga HTTP SGR {n}-{vuelta}', es_accion='on')
            mediciones['Registro SGR'].append(tiempo)
            tiempo, contenido = solicitar(f'{listado}?q=ATN-ENS')
            assert b'ATN-ENS-' in contenido
            mediciones['Consulta filtrada'].append(tiempo)
            parametros = urlencode({'anio': anio, 'trimestre': trimestre, 'responsable': personas[n].pk})
            tiempo, contenido = solicitar(f'{resultados}?{parametros}')
            assert b'Resultado de la delegaci' in contenido and b'Actividad de carga sint' in contenido
            mediciones['Tablero consolidado'].append(tiempo)
        return mediciones

    with ThreadPoolExecutor(max_workers=6) as grupo:
        muestras = list(grupo.map(recorrido, range(6)))
    assert Atencion.objects.filter(descripcion__startswith='Carga HTTP atención').count() == 24
    assert ActividadSGR.objects.filter(descripcion__startswith='Carga HTTP SGR').count() == 24
    for operacion, limite in [('Registro de atención', 2), ('Registro SGR', 2),
                              ('Consulta filtrada', 2), ('Tablero consolidado', 5)]:
        tiempos = sorted(t for usuario in muestras for t in usuario[operacion])
        p95 = tiempos[ceil(0.95 * len(tiempos)) - 1]
        print(f'{operacion} · {len(tiempos)} muestras · p95={p95:.3f} s · máx={max(tiempos):.3f} s')
        assert max(tiempos) <= limite
