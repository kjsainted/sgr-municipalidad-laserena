import re
from contextlib import contextmanager
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from random import Random

import pytest
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from gestion.models import ActividadSGR, CasoSocial, Evidencia, GestionTubo, ItemMeta

MAX_PHOTO_BYTES = 5 * 1024 * 1024


@pytest.fixture
def actividad(mundo, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / 'media'
    return ActividadSGR.objects.create(
        delegacion=mundo['a'], responsable=mundo['users']['editor_a'], item=mundo['meta_a'],
        cargo='social', descripcion='Visita a terreno', solicitante_nombre='Camila Rojas',
        solicitante_telefono='912345678',
    )


@pytest.fixture
def formulario_movil(client, actividad, live_server, settings):
    client.force_login(actividad.responsable)
    cookie = {
        'name': settings.SESSION_COOKIE_NAME,
        'value': client.cookies[settings.SESSION_COOKIE_NAME].value,
        'url': live_server.url,
    }
    url = live_server.url + reverse('gestion:evidencia_enviar', args=['actividad', actividad.pk])
    return abrir_formulario_movil(url, cookie)


@contextmanager
def abrir_formulario_movil(url, cookie):
    playwright = pytest.importorskip('playwright.sync_api')
    with playwright.sync_playwright() as p:
        if not Path(p.chromium.executable_path).exists():
            pytest.skip('Chromium es necesario para verificar la carga de fotos en el navegador.')
        browser = p.chromium.launch()
        try:
            context = browser.new_context(viewport={'width': 375, 'height': 812}, locale='es-CL')
            context.add_cookies([cookie])
            page = context.new_page()
            assert page.goto(url).status == 200
            page.get_by_label('Descripción de la evidencia').fill('Visita realizada en terreno')
            yield page, playwright.expect
        finally:
            browser.close()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('dimensiones,peso_excedido', [((2100, 1700), True), ((1701, 50), False)])
def test_foto_grande_se_reduce_y_se_envia_desde_el_formulario(formulario_movil, tmp_path, dimensiones, peso_excedido):
    foto = tmp_path / 'foto-sintetica.png'
    ancho, alto = dimensiones
    Image.frombytes('RGB', dimensiones, Random(12).randbytes(ancho * alto * 3)).save(foto)
    assert (foto.stat().st_size > MAX_PHOTO_BYTES) == peso_excedido

    with formulario_movil as (page, expect):
        page.get_by_label('Fotografía de la evidencia').set_input_files(foto)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.get_by_role('button', name='Enviar evidencia').click()
        expect(page.get_by_role('heading', name=re.compile(r'^Evidencia \d+$'))).to_be_visible()

    evidencia = Evidencia.objects.get()
    assert evidencia.archivo.size < MAX_PHOTO_BYTES
    with evidencia.archivo.open('rb') as archivo, Image.open(archivo) as imagen:
        assert imagen.format == 'JPEG'
        assert max(imagen.size) == 1600


@pytest.mark.django_db(transaction=True)
def test_foto_grande_indecodificable_muestra_mensaje_sin_post(formulario_movil, tmp_path):
    foto = tmp_path / 'foto-indecodificable.png'
    foto.write_bytes(b'x' * (MAX_PHOTO_BYTES + 1))
    posts = []
    with formulario_movil as (page, expect):
        page.on('request', lambda request: posts.append(request.url) if request.method == 'POST' else None)
        page.get_by_label('Fotografía de la evidencia').set_input_files(foto)
        page.get_by_role('button', name='Enviar evidencia').click()

        aviso = page.get_by_role('alert').filter(has_text='No pudimos reducir esta foto')
        expect(aviso).to_be_visible()
        expect(aviso).to_be_focused()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not posts
    assert not Evidencia.objects.exists()


def enviar_foto(client, tipo, destino):
    foto = BytesIO()
    Image.new('RGB', (80, 60), '#8b1d19').save(foto, 'JPEG')
    response = client.post(reverse('gestion:evidencia_enviar', args=[tipo, destino.pk]), {
        'archivo': SimpleUploadedFile('respaldo.jpg', foto.getvalue(), 'image/jpeg'),
        'descripcion': 'Trabajo realizado en terreno',
    })
    assert response.status_code == 302
    return destino.evidencias.latest('pk')


def decidir_evidencia(client, evidencia, estado, motivo=''):
    response = client.post(reverse('gestion:evidencia_detalle', args=[evidencia.pk]), {
        'estado': estado, 'motivo': motivo,
    })
    assert response.status_code == 302
    evidencia.refresh_from_db()
    assert evidencia.estado == estado


def comprobar_indicadores_tubo(client, meta, realizadas, total, tasa):
    response = client.get('/sgr/')
    assert response.status_code == 200
    item = next(fila for fila in response.context['resultados'] if fila['meta'].pk == meta.pk)
    assert (item['cantidad'], item['ajustada'], item['porcentaje']) == (realizadas, total, tasa)
    salon = next(fila for fila in response.context['salon']['filas'] if fila['tipo'] == 'tubo')
    assert salon['avance'] == {'realizadas': realizadas, 'total': total, 'tasa': tasa}


@pytest.mark.django_db
def test_compromiso_derivado_desde_un_caso_web_exige_evidencia(client, mundo):
    operador = mundo['users']['editor_a']
    client.force_login(operador)
    response = client.post(reverse('gestion:crear', args=['casos']), {
        'nombre': 'Camila Rojas', 'descripcion': 'Orientación social',
        'fecha_ingreso': timezone.localdate().isoformat(), 'tipo': mundo['tipo_a'].pk,
        'subatencion': mundo['sub_a'].pk, 'usuario_rut': '12.345.678-5',
        'usuario_telefono': '912345678', 'responsable': operador.pk,
        'devoluciones': 0, 'estado': 'Abierto', 'ingresar_tubo': 'on',
        'fecha_compromiso_tubo': (timezone.localdate() + timedelta(days=7)).isoformat(),
    })
    assert response.status_code == 302
    assert CasoSocial.objects.get().gestion_tubo.exige_evidencia


@pytest.mark.django_db
@pytest.mark.parametrize('respaldo', ['tubo', 'actividad'])
def test_resultados_sgr_exige_evidencia_a_compromisos_web(client, mundo, settings, tmp_path, respaldo):
    settings.MEDIA_ROOT = tmp_path
    operador = mundo['users']['editor_a']
    coordinador = mundo['users']['coordinador']
    meta = ItemMeta.objects.create(delegacion=mundo['a'], nombre='Soluciones al ingreso al tubo',
                                   indicador='tubo', meta_cantidad=100, ponderador=20)
    historico = GestionTubo.objects.create(
        delegacion=mundo['a'], nombre='Orientación anterior', responsable=operador, estado='Realizado',
        solicitante='Camila Rojas', solicitante_telefono='912345678',
    )
    assert not historico.exige_evidencia
    client.force_login(operador)
    comprobar_indicadores_tubo(client, meta, realizadas=1, total=1, tasa=100)

    if respaldo == 'actividad':
        response = client.post(reverse('gestion:actividad_crear'), {
            'item': mundo['meta_a'].pk, 'cargo': 'social', 'fecha': timezone.localdate().isoformat(),
            'descripcion': 'Orientación en terreno', 'solicitante_nombre': 'Camila Rojas',
            'solicitante_telefono': '912345678', 'es_accion': 'on', 'ingresar_tubo': 'on',
            'fecha_compromiso_tubo': (timezone.localdate() + timedelta(days=7)).isoformat(),
        })
        assert response.status_code == 302
        destino = ActividadSGR.objects.get()
        compromiso = destino.gestion_tubo
    else:
        response = client.post(reverse('gestion:crear', args=['tubo']), {
            'nombre': 'Orientación en terreno', 'fecha_solicitud': timezone.localdate().isoformat(),
            'origen': 'EXT', 'solicitante': 'Camila Rojas', 'solicitante_telefono': '912345678',
            'fecha_compromiso': (timezone.localdate() + timedelta(days=7)).isoformat(),
            'responsable': operador.pk,
        })
        assert response.status_code == 302
        destino = compromiso = GestionTubo.objects.exclude(pk=historico.pk).get()

    assert compromiso.exige_evidencia
    comprobar_indicadores_tubo(client, meta, realizadas=1, total=2, tasa=50)
    for estado in ('Ingresado', 'Pendiente', 'En proceso'):
        response = client.post(reverse('gestion:tubo_mover', args=[compromiso.pk]), {'desde': estado})
        assert response.status_code == 302
    compromiso.refresh_from_db()
    assert compromiso.estado == 'Realizado'
    comprobar_indicadores_tubo(client, meta, realizadas=1, total=2, tasa=50)

    rechazada = enviar_foto(client, respaldo, destino)
    comprobar_indicadores_tubo(client, meta, realizadas=1, total=2, tasa=50)
    client.force_login(coordinador)
    decidir_evidencia(client, rechazada, 'rechazada', 'Repetir foto legible')
    client.force_login(operador)
    comprobar_indicadores_tubo(client, meta, realizadas=1, total=2, tasa=50)

    aprobada = enviar_foto(client, respaldo, destino)
    client.force_login(coordinador)
    decidir_evidencia(client, aprobada, 'aprobada')
    client.force_login(operador)
    comprobar_indicadores_tubo(client, meta, realizadas=2, total=2, tasa=100)

    segunda = enviar_foto(client, 'tubo', compromiso)
    respaldo_historico = enviar_foto(client, 'tubo', historico)
    client.force_login(coordinador)
    decidir_evidencia(client, segunda, 'aprobada')
    decidir_evidencia(client, respaldo_historico, 'aprobada')
    client.force_login(operador)
    comprobar_indicadores_tubo(client, meta, realizadas=2, total=2, tasa=100)


@pytest.mark.django_db
def test_codigo_se_guarda_una_vez_y_es_unico(actividad):
    otra = ActividadSGR.objects.create(
        delegacion=actividad.delegacion, responsable=actividad.responsable, item=actividad.item,
        cargo=actividad.cargo, fecha=actividad.fecha, descripcion='Otra visita',
    )
    codigo = f'SOC-{actividad.fecha:%m%d}-{actividad.pk}'
    assert actividad.codigo == codigo
    assert otra.codigo == f'SOC-{actividad.fecha:%m%d}-{otra.pk}'
    assert codigo != otra.codigo

    actividad.fecha -= timedelta(days=10)
    actividad.cargo = 'compras'
    actividad.codigo = 'CAMBIO-MANUAL'
    actividad.save()
    actividad.refresh_from_db()
    assert actividad.cargo == 'compras'
    assert actividad.fecha == otra.fecha - timedelta(days=10)
    assert actividad.codigo == codigo

    with pytest.raises(IntegrityError), transaction.atomic():
        ActividadSGR.objects.filter(pk=otra.pk).update(codigo=codigo)


@pytest.mark.django_db
@pytest.mark.parametrize('tipo', ['actividad', 'tubo'])
def test_descarga_nombra_evidencia_con_codigo_del_destino(client, actividad, tipo):
    destino = actividad
    if tipo == 'tubo':
        destino = GestionTubo.objects.create(
            delegacion=actividad.delegacion, responsable=actividad.responsable,
            nombre='Orientación en terreno', solicitante='Camila Rojas',
        )
    client.force_login(actividad.responsable)
    evidencia = enviar_foto(client, tipo, destino)
    descarga = client.get(reverse('gestion:evidencia_archivo', args=[evidencia.pk]))
    try:
        assert descarga.status_code == 200
        assert descarga['Content-Disposition'] == f'inline; filename="evidencia-{destino.codigo}-{evidencia.pk}.jpg"'
        assert destino.codigo not in evidencia.archivo.name
    finally:
        descarga.close()
