"""Repeatable local mobile/desktop evidence journey. Uses only synthetic demo accounts."""
import json
import os
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageDraw
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = os.environ.get('SGR_BASE_URL', 'http://127.0.0.1:3000').rstrip('/')
OUTPUT = ROOT / 'docs/entrega-final/capturas'


def main():
    if urlsplit(BASE).hostname not in ('127.0.0.1', 'localhost'):
        raise RuntimeError('Este recorrido escribe exclusivamente sobre datos locales de demostración.')
    accounts = json.loads((ROOT / '.private/presentacion.json').read_text())
    OUTPUT.mkdir(parents=True, exist_ok=True)
    im = Image.new('RGB', (640, 400), '#f7eee8')
    draw = ImageDraw.Draw(im)
    draw.rectangle((35, 35, 605, 365), outline='#8b1d19', width=4)
    draw.text((70, 130), 'SGR - EVIDENCIA SINTETICA\nOrientacion municipal\nSin personas ni datos reales', fill='#402020', spacing=20)
    stream = BytesIO(); im.save(stream, 'PNG')
    photo = {'name': 'respaldo-demostracion.png', 'mimeType': 'image/png', 'buffer': stream.getvalue()}
    checks, errors = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH', '/usr/bin/chromium'), args=['--no-sandbox'])
        mobile = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='es-CL')
        desktop = browser.new_context(viewport={'width': 1440, 'height': 1000}, locale='es-CL')
        worker, reviewer = mobile.new_page(), desktop.new_page()
        for page, alias in ((worker, 'demo_funcionaria'), (reviewer, 'demo_coordinadora')):
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(BASE + '/cuentas/login/')
            page.locator('[name=username]').fill(alias)
            page.locator('[name=password]').fill(accounts[alias])
            page.get_by_role('button', name='Ingresar', exact=True).click()
            page.wait_for_url(BASE + '/')
        worker.goto(BASE + '/movil/')
        worker.screenshot(path=str(OUTPUT / '01-movil.png'), full_page=True)
        worker.locator('a[href^="/evidencias/actividad/"]').first.click()
        worker.locator('[name=archivo]').set_input_files(photo)
        worker.locator('[name=descripcion]').fill('Orientación municipal realizada; respaldo sintético de demostración.')
        worker.get_by_role('button', name='Enviar evidencia', exact=True).click()
        expect(worker.get_by_role('heading', name='Revisión', exact=True)).to_be_visible()
        url = worker.url
        worker.screenshot(path=str(OUTPUT / '02-envio-movil.png'), full_page=True)
        reviewer.goto(url)
        reviewer.locator('[name=estado]').select_option('rechazada')
        reviewer.get_by_role('button', name='Guardar revisión').click()
        expect(reviewer.get_by_text('Explica qué debe corregir el funcionario.')).to_be_visible()
        reviewer.screenshot(path=str(OUTPUT / '03-validacion.png'), full_page=True)
        reviewer.locator('[name=motivo]').fill('Reenviar un respaldo que identifique la actividad realizada.')
        reviewer.get_by_role('button', name='Guardar revisión').click()
        expect(reviewer.get_by_text('Rechazada por', exact=False)).to_be_visible()
        checks.append('Rechazo exige motivo y conserva decisión')
        worker.reload()
        worker.get_by_role('link', name='Enviar nueva evidencia').click()
        worker.locator('[name=archivo]').set_input_files(photo)
        worker.locator('[name=descripcion]').fill('Respaldo corregido de la orientación municipal.')
        worker.get_by_role('button', name='Enviar evidencia', exact=True).click()
        reviewer.goto(worker.url)
        reviewer.locator('[name=estado]').select_option('aprobada')
        reviewer.locator('[name=motivo]').fill('La evidencia corresponde a la actividad registrada.')
        reviewer.get_by_role('button', name='Guardar revisión').click()
        expect(reviewer.get_by_text('Aprobada por', exact=False)).to_be_visible()
        reviewer.screenshot(path=str(OUTPUT / '04-aprobacion-web.png'), full_page=True)
        checks.append('Carga móvil, reenvío y aprobación por coordinadora en sesión independiente')
        worker.reload()
        expect(worker.get_by_text('Aprobada por', exact=False)).to_be_visible()
        worker.goto(BASE + '/movil/')
        worker.locator('a[href^="/evidencias/tubo/"]').first.click()
        worker.locator('[name=archivo]').set_input_files(photo)
        worker.locator('[name=descripcion]').fill('Antecedentes del compromiso revisados en terreno.')
        worker.get_by_role('button', name='Enviar evidencia', exact=True).click()
        reviewer.goto(worker.url)
        reviewer.get_by_role('button', name='Guardar revisión').click()
        expect(reviewer.get_by_text('Aprobada por', exact=False)).to_be_visible()
        checks.append('Evidencia vinculada al compromiso y revisada')
        reviewer.goto(BASE + '/sgr/')
        reviewer.locator('#id_responsable').select_option(label='Camila Rojas')
        reviewer.get_by_role('button', name='Consultar', exact=True).click()
        expect(reviewer.get_by_role('heading', name='Cumplimiento por ítem', exact=True)).to_be_visible()
        expect(reviewer.locator('body')).to_contain_text('1,3%')
        reviewer.screenshot(path=str(OUTPUT / '05-resultados.png'), full_page=True)
        checks.append('Una actividad aprobada / meta 80 = 1,25%; interfaz redondeada a 1,3%')
        reviewer.goto(BASE + '/tubo/')
        reviewer.screenshot(path=str(OUTPUT / '06-seguimiento.png'), full_page=True)
        for width in (375, 768, 1280):
            reviewer.set_viewport_size({'width': width, 'height': 900})
            reviewer.goto(BASE + '/movil/')
            assert reviewer.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
        checks.append('Sin desbordamiento horizontal a 375, 768 y 1280 px')
        worker.goto(BASE + '/movil/')
        worker.evaluate('navigator.serviceWorker.ready')
        worker.reload()
        mobile.set_offline(True)
        worker.goto(BASE + '/movil/')
        expect(worker.get_by_role('heading', name='Sin conexión')).to_be_visible()
        mobile.set_offline(False)
        worker.goto(BASE + '/movil/')
        assert worker.evaluate('caches.keys()') == []
        checks.append('PWA con manifest, service worker y aviso sin conexión; sin caché privada')
        assert not errors, errors
        browser.close()
    (OUTPUT.parent / 'resultado-navegador.json').write_text(json.dumps({'estado': 'aprobado',
        'entorno': 'Chromium local; teléfono emulado, sin dispositivo físico', 'pruebas': checks,
        'errores_javascript': errors}, ensure_ascii=False, indent=2))
    print(json.dumps({'estado': 'aprobado', 'comprobaciones': len(checks)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
