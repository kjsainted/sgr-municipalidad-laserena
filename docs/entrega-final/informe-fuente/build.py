"""Genera docs/entrega-final/informe-final.pdf desde las fuentes de esta carpeta.

Uso (desde la raíz del repositorio, con el entorno del proyecto que incluye Playwright):
    PYPDF_PY=/ruta/a/python-con-pypdf .venv/bin/python docs/entrega-final/informe-fuente/build.py
El índice se numera en dos pasadas: se renderiza, se ubica cada título con pypdf y se vuelve a renderizar.
"""
import csv, html, json, os, re, shutil, subprocess, sys, tempfile, xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
SALIDA = Path(os.environ.get('SGR_INFORME_PDF', AQUI.parent / 'informe-final.pdf'))
PYPDF = os.environ.get('PYPDF_PY', sys.executable)
e = lambda t: html.escape(str(t))
MESES = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()

def git(*a): return subprocess.run(['git', *a], cwd=RAIZ, capture_output=True, text=True, check=True).stdout
def tabla(cab, filas, clase='', anchos=None):
    th = ''.join(f'<th{f" style=\"width:{anchos[i]}\"" if anchos and anchos[i] else ""}>{c}</th>' for i, c in enumerate(cab))
    tr = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in f) + '</tr>' for f in filas)
    return f'<table class="{clase}"><thead><tr>{th}</tr></thead>{tr}</table>'
def tag(estado):
    return {'Completo': '<span class="tag C">Completo</span>', 'Parcial': '<span class="tag P">Parcial</span>',
            'Pendiente': '<span class="tag X">Pendiente</span>', 'Exitosa': '<span class="tag C">Exitosa</span>',
            'Fallida': '<span class="tag X">Fallida</span>', 'No ejecutada': '<span class="tag N">No ejecutada</span>',
            'Aprobado': '<span class="tag C">Aprobado</span>', 'Fallido': '<span class="tag X">Fallido</span>',
            'No evaluado': '<span class="tag N">No evaluado</span>', 'Parcial*': '<span class="tag P">Parcial</span>',
            'Cumplido': '<span class="tag C">Cumplido</span>', 'Cumplido parcialmente': '<span class="tag P">Cumplido parcialmente</span>'}[estado]

T = {}
hoy = datetime.now()
T['FECHA'] = f'{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}'

# ---------------- Matriz
M = list(csv.DictReader(open(RAIZ / 'docs/trazabilidad/matriz.csv', encoding='utf-8-sig')))
cnt = Counter(x['Estado'] for x in M)
T['N_COMPLETO'], T['N_PARCIAL'], T['N_PENDIENTE'] = cnt['Completo'], cnt['Parcial'], cnt['Pendiente']
pct = lambda n: f'{100 * n / len(M):.0f}'
T['PCT_COMPLETO'], T['PCT_PARCIAL'], T['PCT_PENDIENTE'] = pct(cnt['Completo']), pct(cnt['Parcial']), pct(cnt['Pendiente'])
T['PCT_CP'] = pct(cnt['Completo'] + cnt['Parcial'])
def limpio(t):
    t = re.sub(r'\[reconstruido: ([^\]]*)\]', r'\1', t)
    t = re.sub(r'\[(Alta|Media|Baja)\]', '', t).replace('«8ore tapas» [palabra ilegible]', 'multietapa')
    return re.sub(r'\s+', ' ', t).strip()
def titulo(t, n=95):
    t = limpio(t); s = t.split(' CA:')[0]
    s = s.split('. ')[0] if len(s) > n else s
    return (s[:n] + '…') if len(s) > n else s
def brecha(t, n=210):
    t = limpio(t); m = re.search(r'falta[n]?:?\s*(.*)', t, re.I)
    b = m.group(1) if m else t
    return (b[:n] + '…') if len(b) > n else b
grupos = list(dict.fromkeys(x['Grupo'] for x in M))
filas = []
for g in grupos:
    c = Counter(x['Estado'] for x in M if x['Grupo'] == g)
    filas.append([e(g), f'<span class="num">{c["Completo"]}</span>', c['Parcial'], c['Pendiente'], f'<b>{sum(c.values())}</b>'])
filas.append(['<b>Total</b>', f'<b>{cnt["Completo"]}</b>', f'<b>{cnt["Parcial"]}</b>', f'<b>{cnt["Pendiente"]}</b>', f'<b>{len(M)}</b>'])
T['TABLA_ESTADOS_GRUPO'] = tabla(['Fuente', 'Completo', 'Parcial', 'Pendiente', 'Total'], filas)
porg = defaultdict(list)
for x in M:
    if x['Estado'] == 'Completo': porg[x['Grupo']].append(x)
T['LISTA_COMPLETOS'] = tabla(['Fuente', 'Requisitos completos'],
    [[e(g), '; '.join(f'<b>{e(x["ID"])}</b> {e(titulo(x["Requisito o criterio"], 70))}' for x in xs)] for g, xs in porg.items()],
    'compacta', ['22%', None])
T['TABLA_PARCIALES'] = tabla(['ID', 'Requisito', 'Qué falta'],
    [[f'<b>{e(x["ID"])}</b>', e(titulo(x['Requisito o criterio'], 80)), e(brecha(x['Alcance o brecha'], 170))] for x in M if x['Estado'] == 'Parcial'],
    'compacta', ['12%', '36%', None])
T['TABLA_PENDIENTES'] = tabla(['ID', 'Requisito', 'Brecha'],
    [[f'<b>{e(x["ID"])}</b>', e(titulo(x['Requisito o criterio'], 120)), e(limpio(x['Alcance o brecha']))] for x in M if x['Estado'] == 'Pendiente'],
    '', ['12%', '38%', None]) if cnt['Pendiente'] else (
    '<p>Las 161 filas de la matriz quedaron clasificadas como completas o parciales. '
    'Las validaciones de producción que siguen abiertas se registran en las filas parciales y en la sección 11.</p>'
)
anexo = []
for g in grupos:
    xs = [x for x in M if x['Grupo'] == g]
    anexo.append(f'<h3>{e(g)} ({len(xs)})</h3>' + tabla(['ID', 'Requisito o criterio', 'Estado', 'Alcance o brecha'],
        [[f'<b>{e(x["ID"])}</b>', e(titulo(x['Requisito o criterio'], 170)), tag(x['Estado']), e(limpio(x['Alcance o brecha'])[:260] + ('…' if len(limpio(x['Alcance o brecha'])) > 260 else ''))] for x in xs],
        'compacta', ['10%', '36%', '10%', None]))
T['MATRIZ_ANEXO'] = ''.join(anexo)
tres = {'RNF-002': 'Rendimiento', 'RNF-018': 'Monitoreo operativo', 'SIN-ID-4-6': 'Pertinencia del trabajo'}
T['TABLA_TRES_REQUISITOS'] = tabla(['ID y requisito', 'Estado al 15-12', 'Implementación y verificación'], [
    [f'<b>{e(x["ID"])}</b><br>{e(tres[x["ID"]])}', tag(x['Estado']), e(x['Alcance o brecha'])]
    for x in M if x['ID'] in tres
], 'compacta sin-corte', ['23%', '15%', None])
with (AQUI / 'pruebas/rendimiento-2026-12-15.csv').open(encoding='utf-8', newline='') as archivo:
    rendimiento = list(csv.DictReader(archivo))
T['TABLA_RENDIMIENTO'] = tabla(['Operación', 'Muestras', 'Percentil 95', 'Máximo', 'Objetivo'], [
    [e(x['operacion']), x['muestras'], x['p95'].replace('.', ',') + ' s',
     x['maximo'].replace('.', ',') + ' s', x['objetivo'] + ' s'] for x in rendimiento
], 'compacta sin-corte', ['39%', None, None, None, None])

# ---------------- Suite
def suite(p):
    r = ET.parse(p).getroot(); s = r.find('testsuite') if r.tag == 'testsuites' else r
    return s
S = suite(AQUI / 'pruebas/suite-2026-12-14.xml')
tot, fal, err, skp = (int(S.get(k)) for k in ('tests', 'failures', 'errors', 'skipped'))
T.update(SUITE_TOTAL=tot, SUITE_FAIL=fal, SUITE_ERR=err, SUITE_SKIP=skp, SUITE_OK=tot - fal - err - skp,
         SUITE_TIEMPO=f'{float(S.get("time")):.1f}'.replace('.', ','), SUITE_FECHA='14-12-2026',
         SUITE_COMMIT=(AQUI / 'pruebas/commit.txt').read_text().split()[0])
txt = (AQUI / 'pruebas/suite-2026-12-14.txt').read_text().strip().splitlines()
T['SUITE_SALIDA'] = e('$ REDIS_URL=redis://127.0.0.1:6380/13 .venv/bin/python -m pytest -p no:cacheprovider -q --junitxml=…/suite-2026-12-14.xml\n' + '\n'.join(txt[:8] + ['…'] + txt[-3:]))
porarch = Counter(); tiempo = Counter()
for c in S.iter('testcase'):
    f = c.get('classname').split('.')[-1]; porarch[f] += 1; tiempo[f] += float(c.get('time'))
arch = sorted(porarch.items(), key=lambda kv: (-kv[1], kv[0]))
mitad = (len(arch) + 1) // 2
fil = []
for i in range(mitad):
    a = arch[i]; b = arch[i + mitad] if i + mitad < len(arch) else ('', '')
    fil.append([f'<code>{a[0]}</code>', f'<span class="num">{a[1]}</span>', f'<code>{b[0]}</code>' if b[0] else '', f'<span class="num">{b[1]}</span>'])
T['TABLA_POR_ARCHIVO'] = tabla(['Archivo', 'Casos', 'Archivo', 'Casos'], fil, 'compacta')
D = suite(AQUI / 'pruebas/demo-regresion.xml')
T['DEMO_RESUMEN'] = f'{int(D.get("tests")) - int(D.get("failures")) - int(D.get("errors"))} de {D.get("tests")} aprobadas en {float(D.get("time")):.1f} s'.replace('.', ',')

# ---------------- Git y GitHub
commits = [l.split('|', 3) for l in (AQUI / 'datos/commits-main.txt').read_text().splitlines()]
T['N_COMMITS'] = len(commits)
prs = json.load(open(AQUI / 'datos/prs.json'))
T['N_PR'] = len(prs)
PERSONA = {'Harold': 'Harold Concha', 'kj': 'Keoni Vergara', 'zoroikami': 'Keoni Vergara', 'Claudio': 'Claudio Romo',
           'Marcos Ortiz': 'Marcos Ortiz (fuera de la nómina)', 'Equipo SGR La Serena': 'Identidad compartida «Equipo SGR La Serena»',
           'Codex': 'Codex (asistente de IA)'}
CUENTA = {'Hvsh-bit': 'Harold Concha', 'kjsainted': 'Keoni Vergara', 'Bogotor': 'Claudio Romo', 'MarcosOrtiz07': 'Marcos Ortiz (fuera de la nómina)'}
stat = defaultdict(lambda: [0, 0, 0, '9999', '0000'])
for autor in sorted({c[2] for c in commits}):
    out = git('log', 'origin/main', '--no-merges', f'--author=^{re.escape(autor)} <', '--shortstat', '--format=%ad', '--date=short')
    p = PERSONA.get(autor, autor)
    for l in out.splitlines():
        if re.match(r'\d{4}-\d\d-\d\d$', l): stat[p][0] += 1; stat[p][3] = min(stat[p][3], l); stat[p][4] = max(stat[p][4], l)
        m = re.search(r'(\d+) insertion', l); stat[p][1] += int(m.group(1)) if m else 0
        m = re.search(r'(\d+) deletion', l); stat[p][2] += int(m.group(1)) if m else 0
prc = Counter(CUENTA.get(p['author']['login'], p['author']['login']) for p in prs)
orden = ['Harold Concha', 'Keoni Vergara', 'Claudio Romo', 'Marcos Ortiz (fuera de la nómina)', 'Identidad compartida «Equipo SGR La Serena»', 'Codex (asistente de IA)']
T['TABLA_COMMITS'] = tabla(['Autor', 'Commits en main (sin merges)', 'Líneas agregadas', 'Líneas eliminadas', 'Período', 'PR abiertos por su cuenta'],
    [[f'<b>{e(p)}</b>', f'<span class="num">{stat[p][0]}</span>', f'<span class="num">{stat[p][1]:,}</span>'.replace(',', '.'), f'<span class="num">{stat[p][2]:,}</span>'.replace(',', '.'),
      f'{stat[p][3]} a {stat[p][4]}', f'<span class="num">{prc.get(p, 0)}</span>'] for p in orden if stat[p][0]],
    '', ['30%', None, None, None, '22%', None]) + \
    f'<p class="landscape-note">Total: {len(commits)} commits sin merges en <code>main</code>. Las líneas incluyen documentación, datos y capturas versionadas, por lo que no miden por sí solas el esfuerzo.</p>'
claude = sum(1 for r in git('log', 'origin/main', '--format=%B%x1e').split('\x1e') if re.search(r'Co-Authored-By: Claude', r, re.I))
T['N_CLAUDE'] = claude
REP = {'Harold Concha': ['f1e1c07', 'bcc9d5d', 'd400c8a', 'a79cb1a', '0aa47aa'], 'Keoni Vergara': ['ec5d780', 'ac5bc52', 'c79f4ae', 'f1a2236', '65248ad', '59f4b49'],
       'Claudio Romo': ['952c3d0', '1a475be', '3b76dc4'], 'Marcos Ortiz (fuera de la nómina)': ['9b341bc']}
filas = []
for p, hs in REP.items():
    for h in hs:
        c = next(c for c in commits if c[0] == h)
        filas.append([e(p), f'<code>{h}</code>', c[1], e(c[3])])
T['COMMITS_REPRESENTATIVOS'] = tabla(['Integrante', 'Commit', 'Fecha', 'Mensaje'], filas, 'compacta', ['20%', '10%', '12%', None])
ramas = [l.split('|') for l in (AQUI / 'datos/ramas.txt').read_text().splitlines() if l.startswith('origin/') and l.split('|')[0] != 'origin/main']
T['N_RAMAS'] = len(ramas)
pr_por_rama = defaultdict(list)
for p in prs: pr_por_rama[p['headRefName']].append(f'#{p["number"]}')
mitad = (len(ramas) + 1) // 2
def celda_rama(r): return [f'<code>{e(r[0][7:])}</code>', r[1], e(PERSONA.get(r[2], r[2]).replace(' (asistente de IA)', '')), ', '.join(pr_por_rama.get(r[0][7:], [])) or '—']
T['TABLA_RAMAS'] = tabla(['Rama', 'Último commit', 'Autor del último commit', 'PR'], [celda_rama(r) for r in sorted(ramas, key=lambda r: r[1], reverse=True)], 'compacta', ['42%', '14%', '28%', None])
est = {'MERGED': '<span class="tag C">Integrado</span>', 'OPEN': '<span class="tag A">Abierto</span>', 'CLOSED': '<span class="tag N">Cerrado</span>'}
T['TABLA_PR'] = tabla(['#', 'Título', 'Autor', 'Rama', 'Estado', 'Fecha'],
    [[p['number'], e(p['title'][:90]), e(CUENTA.get(p['author']['login'], p['author']['login'])), f'<code>{e(p["headRefName"])}</code>', est[p['state']], (p['mergedAt'] or p['createdAt'])[:10]] for p in prs],
    'compacta', ['5%', '38%', '15%', '22%', '9%', None])
T['TABLA_PR'] += f'<p class="landscape-note">{len(prs)} pull requests: {sum(p["state"] == "MERGED" for p in prs)} integrados, {sum(p["state"] == "OPEN" for p in prs)} abiertos y {sum(p["state"] == "CLOSED" for p in prs)} cerrado sin integrar. Por autor: ' + ', '.join(f'{k} {v}' for k, v in prc.most_common()) + '.</p>'

PLAN = [
 ('SGR-01', 'Prototipo base de interfaz web institucional', 'Reemplazado por la interfaz Django con identidad municipal (sección 4).'),
 ('SGR-02', 'Matriz interactiva de trazabilidad en pantalla', 'La trazabilidad vigente es documental: <code>docs/trazabilidad/matriz.md</code> (Anexo A).'),
 ('SGR-03', 'Control de acceso y autenticación por delegación', 'Implementado (RNF-004 completo; RNF-005 parcial).'),
 ('SGR-04', 'Parametrización territorial de las 6 delegaciones', 'Implementado: 6 delegaciones más la de demostración.'),
 ('SGR-05', 'Formulario de registro dinámico según cargo', 'Implementado (RF-003 completo).'),
 ('SGR-06', 'Código de evidencia EVI-2026-XXXX', 'Reemplazado por el código inmutable ÁREA-MMDD-id (RF-011 completo).'),
 ('SGR-07', 'Carga y validación de fotografía', 'Implementado con evidencia privada (RF-012 parcial: falta PDF).'),
 ('SGR-08', 'Detección de registro duplicado', 'Unicidad (delegación + nombre) con error en el formulario.'),
 ('SGR-09', 'Validación de campos obligatorios', 'Implementado en navegador y servidor (sección 4.3).'),
 ('SGR-10', 'Bandeja de evidencias pendientes', 'Implementado: «Evidencias por revisar».'),
 ('SGR-11', 'Visor fotográfico de validación', 'Implementado: detalle de evidencia con la fotografía.'),
 ('SGR-12', 'Aprobación y rechazo de evidencias', 'Implementado (RF-013 parcial: falta «solicitar corrección»).'),
 ('SGR-13', 'Registro único de persona usuaria', 'Casos sociales identifican al usuario por RUT (RF-015 parcial).'),
 ('SGR-14', 'Gestiones sucesivas, límite de 3 etapas', 'Casos con hasta tres gestiones y máximo de 3 devoluciones (RF-015 parcial).'),
 ('SGR-15', 'Tablero Kanban de compromisos', 'Implementado: tubo con arrastre (RF-016 a RF-020 completos).'),
 ('SGR-16', 'Formulario de compromiso vecinal', 'Implementado.'),
 ('SGR-17', 'Alertas por vencimiento de plazos', 'Bandeja persistente con destinatarios, causa, fecha, enlace y marca de revisión (RF-037).'),
 ('SGR-18', 'Cumplimiento ponderado', 'Implementado (RF-024 parcial).'),
 ('SGR-19', 'Semáforo proporcional diario', 'Implementado con umbral del 60 % del objetivo (RF-027 parcial).'),
 ('SGR-20', 'Tablero resumen de delegación', 'Implementado: resultado de la delegación (RF-029 completo).'),
 ('SGR-21', 'Configuración de períodos y ponderaciones', 'Cierre y reapertura auditados de trimestres calendario (RN-013). Quedan períodos personalizados y validación de suma de ponderadores.'),
 ('SGR-22', 'Bitácora de auditoría de cambios', 'Historial de estados, evidencias, cierres, reaperturas y pertinencia. La auditoría general sigue parcial (RNF-008).'),
]
T['TABLA_PLANNER'] = tabla(['Tarea', 'Descripción en Planner', 'Estado en Planner', 'Contraste con la versión final'],
    [[f'<b>{a}</b>', e(b), 'Completada', c] for a, b, c in PLAN], 'compacta', ['9%', '33%', '12%', None])

# ---------------- Varios
PAL = [('--primary', '#C41230', 'Rojo institucional'), ('--primary-dark', '#8B1D19', 'Rojo oscuro (títulos)'), ('--accent', '#DB3334', 'Acento'),
       ('--text-main', '#2b2525', 'Texto'), ('--text-muted', '#6e6360', 'Texto secundario'), ('--border-color', '#eadfdc', 'Bordes'),
       ('--state-active', '#1e7e4a', 'Estado activo / verde'), ('--state-active-bg', '#eaf6ee', 'Fondo activo')]
T['PALETA'] = ''.join(f'<div class="sw"><div style="background:{c}"></div><span><b>{c}</b><br>{e(n)}<br><code>{v}</code></span></div>' for v, c, n in PAL)
cap = json.load(open(AQUI / 'img/app/capturas.json'))
cod = json.load(open(AQUI / 'img/codex/adaptabilidad.json'))
fil = [[f'<code>{x["url"]}</code>', f'{x["ancho"]} px', f'{x["ancho_documento"]} px', '<span class="tag C">Sin desborde</span>'] for x in cap if 'ancho_documento' in x]
fil += [[f'<code>{x["ruta"]}</code>', f'{x["ancho"]} × {x["alto"]} px', f'{x["ancho_documento"]} px', '<span class="tag C">Sin desborde</span>'] for x in cod]
T['TABLA_ADAPTABILIDAD'] = tabla(['Pantalla', 'Ancho de la ventana', 'Ancho del documento', 'Resultado'], fil, 'compacta')
T['FICHAS'] = (AQUI / 'fichas.html').read_text()
T['TABLA_RESTRICCIONES'] = tabla(['Tabla', 'Restricción', 'Tipo', 'Regla'], [
 ['gestion_tipoatencion, subatencion, itemmeta, organizacion, gestiontubo', '<code>*_nombre_ambito</code>', 'UNIQUE', 'Nombre único dentro de la delegación (delegacion + nombre).'],
 ['gestion_metafuncionario', '<code>meta_funcionario_unica</code>', 'UNIQUE', 'Una meta individual por ítem y funcionario (item + funcionario).'],
 ['gestion_itemmeta', '<code>meta_cantidad_no_negativa</code>', 'CHECK', 'meta_cantidad ≥ 0.'],
 ['gestion_casosocial', '<code>caso_social_devoluciones_max_3</code>', 'CHECK', 'devoluciones ≤ 3.'],
 ['gestion_historialestado', '<code>historial_estado_un_registro</code>', 'CHECK', 'Cada transición pertenece a un compromiso o a una carta, nunca a ambos.'],
 ['gestion_evidencia', '<code>evidencia_un_destino</code>', 'CHECK (XOR)', 'Una evidencia corresponde a una actividad o a un compromiso, exactamente uno.'],
 ['gestion_evidencia', '<code>evidencia_revision_completa</code>', 'CHECK', 'Pendiente sin revisor ni fecha; aprobada o rechazada con revisor y fecha.'],
 ['Varias', 'código, folio, prefijo de secuencia, RUT del perfil', 'UNIQUE (campo)', 'Identificadores únicos.'],
 ['gestion_atencion', '<code>(delegacion, deleted_at, created_at)</code>', 'INDEX', 'Listado por delegación ordenado por fecha.'],
], 'compacta', ['30%', '24%', '12%', None])
aws = (AQUI / 'pruebas/aws-2026-12-15.txt').read_text()
T['AWS_CABECERAS'] = e(aws.strip())
deps = [l.split('==') for l in (RAIZ / 'requirements.in').read_text().split() if '==' in l]
USO = {'Django': 'Framework web: ORM, formularios, autenticación, plantillas.', 'mysqlclient': 'Conector de MySQL.', 'channels': 'WebSocket y avisos en tiempo real.',
       'channels-redis': 'Capa de canales sobre Redis.', 'daphne': 'Servidor ASGI (HTTP y WebSocket).', 'Pillow': 'Decodificación y recodificación de fotografías.',
       'openpyxl': 'Exportación a Excel.', 'python-dotenv': 'Lectura de variables de entorno desde .env.'}
T['TABLA_DEPENDENCIAS'] = tabla(['Paquete', 'Versión', 'Uso'], [[f'<code>{a}</code>', b, USO.get(a, '')] for a, b in deps], '', ['22%', '12%', None]) + \
    '<p class="landscape-note">Desarrollo y pruebas (<code>requirements-dev.txt</code>): pytest 9.2.0, pytest-django 4.14.0, pytest-asyncio 1.4.1 y Playwright 1.64.1. Frontend sin CDN: Bootstrap 5.3.3, SweetAlert2 11.14.5 y fuentes locales.</p>'
env = [l for l in (RAIZ / '.env.example').read_text().splitlines()]
T['ENV_EJEMPLO'] = e('\n'.join(env))
pa = (AQUI / 'pruebas/pip-audit-2026-12-14.txt').read_text().strip()
pa20 = (AQUI / 'pruebas/pip-audit-2026-12-15.txt').read_text().strip()
T['PIPAUDIT'] = e('# 15-12 · versión desplegada en AWS (Django 5.2.20)\n$ pip-audit -r requirements.txt\n' + '\n'.join(pa20.splitlines()[1:])
                  + '\n\n# 14-12 · antecedente (Django 5.2.19, revisión ed38d09)\n$ pip-audit -r requirements.txt\n' + '\n'.join(pa.splitlines()[1:]))

CASOS = [
 ('CP-01', 'Ingreso con credenciales válidas', 'Sesión abierta y destino según rol (cliente → Mis atenciones)', 'Destinos correctos para los seis roles', 'Exitosa', '<code>test_login_destinations</code>'),
 ('CP-02', 'Contraseña errada y fuerza bruta', 'Mensaje neutro; pausa tras 5 fallos por cuenta o 20 por IP', 'Mensaje neutro (fig. 4.14); bloqueo y liberación comprobados', 'Exitosa', '<code>test_limite_intentos</code> (15)'),
 ('CP-03', 'Recuperación por código', 'Código de 6 dígitos, vence en 10 min, inválido al 5.º fallo', 'Comportamiento esperado; correo recibido en Mailpit', 'Exitosa', '<code>test_recuperacion_codigo</code> (7)'),
 ('CP-04', 'Abrir un registro de otra delegación', 'HTTP 404, sin revelar existencia', 'HTTP 404 (TUB-00011 desde Centro demostración)', 'Exitosa', 'capturas.json · <code>test_other_scope_objects_hidden_everywhere</code>'),
 ('CP-05', 'Cliente abre un módulo interno', 'HTTP 403', 'HTTP 403 (fig. 6.4)', 'Exitosa', '<code>test_client_readonly</code> (11)'),
 ('CP-06', 'Compromiso sin teléfono del vecino', 'Rechazo con mensaje', 'Rechazado', 'Exitosa', '<code>test_alta_en_tubo_exige_telefono_y_normaliza_rut</code>'),
 ('CP-07', 'Fecha fuera de la semana abierta', 'Rechazo: «la semana anterior cierra el lunes siguiente»', 'Rechazado (fig. 4.9 y 4.11)', 'Exitosa', '<code>test_cierre_semanal_lunes_y_martes</code>'),
 ('CP-08', 'Octavo ingreso del día', 'Rechazo, también con otra fecha', 'Rechazado', 'Exitosa', '<code>test_tope_ingreso_hoy_no_se_elude_con_fechas_distintas</code>'),
 ('CP-09', 'Avanzar un compromiso por los estados', 'Cambio de columna e historial con autor y fecha', 'Ingresado → Pendiente → En proceso → Realizado con historial', 'Exitosa', 'Recorrido 14-12 (fig. 8.4, 8.5) · <code>test_historial_estados</code>'),
 ('CP-10', 'Arrastrar y soltar tarjetas', 'Solo columnas habilitadas; sin transiciones duplicadas', 'Comportamiento esperado', 'Exitosa', '<code>test_tablero_dnd</code> (26)'),
 ('CP-11', 'Evidencia desde el teléfono', 'Envío pendiente y visible para la coordinadora', 'Pendiente y visible en la web', 'Exitosa', 'Recorrido 14-12 (fig. 8.25) · <code>test_evidencias</code>'),
 ('CP-12', 'Archivo falso o mayor a 5 MiB', 'Rechazo, sin archivo huérfano; una foto de entre 2 y 5 MiB se acepta', 'Rechazado (fig. 4.12); foto de 3,5 MiB aceptada', 'Exitosa', '<code>test_archivo_falso_o_grande_rechazado</code>, <code>test_foto_de_entre_2_y_5_mib_se_acepta</code>'),
 ('CP-13', 'Autorrevisión de evidencia', 'Denegada aunque tenga el permiso', 'Denegada', 'Exitosa', '<code>test_no_autorrevision_incluso_con_permiso</code>'),
 ('CP-14', 'Rechazo sin motivo', 'Error «Explica qué debe corregir el funcionario»', 'Error mostrado (fig. 4.13)', 'Exitosa', '<code>test_rechazo_motivo_reenvio_y_decision_inmutable</code>'),
 ('CP-15', 'Aprobar un envío reemplazado', 'Rechazado: solo se revisa el último envío', 'Rechazado', 'Exitosa', '<code>test_no_se_puede_aprobar_envio_antiguo</code>'),
 ('CP-16', 'Compromiso Realizado con evidencia aprobada', 'Suma una vez en «Soluciones de ingresos al tubo»', 'Suma una vez', 'Exitosa', '<code>test_resultados_sgr_exige_evidencia_a_compromisos_web</code>'),
 ('CP-17', 'Topes, felicitaciones y reclamos', 'Ítem ≤ 120 %; final entre 0 % y 150 %; −30 % por reclamo', 'Cálculos esperados', 'Exitosa', '<code>test_sgr_completo</code>, <code>test_resultados_muestran_semaforo_…</code>'),
 ('CP-18', 'Semáforo con ausencias', 'Objetivo al día descuenta ausencias; naranjo desde 60 %', 'Cálculo esperado', 'Exitosa', '<code>test_semaforo_objetivo_al_dia_…</code>'),
 ('CP-19', 'Sincronización en tiempo real web ↔ móvil', 'Un cambio en una sesión refresca las otras pantallas de la delegación sin recargar', 'Compromiso nuevo y cierre desde el teléfono visibles en la web del delegado sin recarga', 'Exitosa', 'Recorrido 14-12 (fig. 8.28) · <code>test_realtime_modulos</code> (17)'),
 ('CP-20', 'Exportación con texto tipo fórmula', 'Celda de texto, no fórmula', 'Celda de texto', 'Exitosa', '<code>test_excel_preserves_user_input_as_text_…</code>'),
 ('CP-21', 'Consulta pública con folio y código', 'Muestra solo con código válido', 'Comportamiento esperado', 'Exitosa', '<code>test_public_consultation</code> (17)'),
 ('CP-22', 'Adaptabilidad 375/768/1366/1920 px', 'Sin desplazamiento horizontal', 'Ancho del documento = ancho de la ventana en las 11 mediciones', 'Exitosa', 'Tabla de la sección 4.4'),
 ('CP-23', 'Cabeceras y TLS en AWS', 'HSTS, DENY, nosniff, cookies Secure, TLS 1.2+', 'Todo presente; TLS 1.3 (14-12 y 15-12)', 'Exitosa', '<code>pruebas/aws-2026-12-15.txt</code>'),
 ('CP-24', 'Dependencias sin vulnerabilidades conocidas', '0 avisos en pip-audit', '0 avisos con Django 5.2.20, desplegado en AWS el 15-12. El 14-12 hubo 7 avisos con Django 5.2.19.', 'Exitosa', '<code>pruebas/pip-audit-2026-12-15.txt</code> · antecedente <code>pip-audit-2026-12-14.txt</code>'),
 ('CP-25', 'Regresión con Django 5.2.20 (parche)', 'Sin fallas', '498 aprobadas y 8 omitidas, de 506 (316,1 s)', 'Exitosa', '<code>django-5.2.20.xml</code> (validación local previa al despliegue)'),
 ('CP-26', '<code>seed_demo_flujo --reiniciar</code> conserva el historial sembrado', 'El compromiso en vivo mantiene Ingresado→Pendiente→En proceso, sin fechas futuras', 'Falló el 14-12 (se borraba un paso sembrado). Tras la corrección del 15-12, el reinicio repone la cadena completa con fechas pasadas, también en AWS (<code>a1843f8</code>)', 'Exitosa', '<code>test_historial_sembrado_en_el_pasado_y_restaurado_al_reiniciar</code> (PR 31) · AWS 15-12'),
 ('CP-27', 'Datos demo con los tres colores del semáforo', 'Un funcionario en verde, uno en naranjo y uno en rojo', 'Falló el 14-12 (sin rojo). Tras la corrección del 15-12: verde, naranjo y rojo en cinco días del trimestre (12, 30, 55, 80 y 90) y en AWS tras desplegar <code>a1843f8</code>', 'Exitosa', 'Fig. 8.13 · <code>test_semaforo_del_equipo_muestra_los_tres_colores</code> (PR 31) · AWS 15-12'),
 ('CP-28', 'PWA y cámara en teléfono físico', 'Instalación y foto real', '—', 'No ejecutada', 'DEMO-01'),
 ('CP-29', 'Correo a buzón externo', 'Código recibido fuera de Mailpit', '—', 'No ejecutada', 'Bitácora'),
 ('CP-30', 'Rendimiento (2 s / 5 s)', 'Registros y consultas en hasta 2 s. Tablero en hasta 5 s.', 'Los cuatro recorridos cumplieron sus objetivos con seis sesiones concurrentes en el ensayo local.', 'Exitosa', 'RNF-002 · sección 10.3'),
 ('CP-31', 'Integración continua (GitHub Actions)', 'Pipeline remoto aprobado', 'El job no inicia (0 pasos) por restricción de la cuenta', 'No ejecutada', '<code>gh run list</code>'),
 ('CP-32', 'Cerrar, reabrir y comparar trimestres', 'Preservar resultados y parámetros del cierre. Registrar la reapertura.', 'La copia se conservó y los cambios operativos quedaron bloqueados hasta la reapertura.', 'Exitosa', '<code>test_cierre_periodos_sgr</code> y <code>test_historico_sgr</code>'),
 ('CP-33', 'Alertas SGR por destinatario', 'Generar, consultar y marcar revisada sin duplicar avisos.', 'Bandeja visible en el ámbito autorizado e historial de revisión.', 'Exitosa', '<code>test_alertas_sgr</code>'),
 ('CP-34', 'Monitoreo operativo', 'Detectar 5xx, fallos de integración, espacio y tareas atrasadas o fallidas.', 'Alertas y acceso restringido comprobados. Docker detectó fallo y recuperación de un respaldo.', 'Exitosa', 'RNF-018 · <code>test_monitoreo_sgr</code>'),
 ('CP-35', 'Revisar pertinencia de una actividad', 'Excluir o acreditar con motivo e historial, sin autorrevisión.', 'El puntaje y la evidencia vinculada al tubo se actualizaron. Se respetaron ámbito y cierre trimestral.', 'Exitosa', 'SIN-ID-4-6 · <code>test_pertinencia_sgr</code>'),
 ('CP-36', 'Restauración aislada', 'Restaurar MySQL y comprobar la integridad y los archivos privados.', 'Base y dos referencias restauradas en 8 s. Se rechazaron las copias con alteración o archivo ausente.', 'Exitosa', 'RNF-010 · DEMO-11'),
]
T['TABLA_CASOS'] = tabla(['ID', 'Caso', 'Resultado esperado', 'Resultado obtenido', 'Estado', 'Evidencia'],
    [[f'<b>{a}</b>', b, c, d, tag(s), f] for a, b, c, d, s, f in CASOS], 'compacta', ['6%', '18%', '22%', '21%', '10%', None])
PROB = [
 ('13-12', 'Primera ejecución de evidencias: 18 aprobadas y 1 fallida.', 'FileResponse cerraba la conexión dentro de una transacción artificial de pytest. Se usaron transacciones reales de petición en ese caso.', 'Corregido'),
 ('13-12', 'Primera regresión general: 411 aprobadas, 1 fallida.', 'La prueba esperaba el hito inmediato del caso social; se actualizó al requisito vigente (sin hito hasta aprobar la evidencia).', 'Corregido'),
 ('13-12', 'Prueba visual esperaba 1,25 % y la interfaz muestra 1,3 %.', 'Aserción ajustada al redondeo a un decimal; la fórmula no cambió.', 'Corregido'),
 ('13-12', 'Suite ampliada: 442 aprobadas y 2 fallidas (tiempo real y arrastre).', 'Escritor y ASGI de prueba en bases Redis distintas; el arrastre caía bajo la cabecera fija. Se compartió Redis aislado y se centró el gesto sin animación.', 'Corregido'),
 ('13-12', 'AWS: URL histórica 503; dominio y certificado de una IP anterior.', 'Respaldo, actualización del dominio y emisión de TLS.', 'Corregido'),
 ('13-12', 'Validación ACME: HTTP 403.', 'Lectura habilitada solo en el directorio público ACME.', 'Corregido'),
 ('13-12', 'AWS: 502 tras reemplazar el contenedor web.', 'Nginx conservaba el upstream anterior. <code>deploy_ec2.sh</code> recrea el proxy y reintenta.', 'Corregido'),
 ('14-12', '8 fallos en <code>test_client_readonly</code> y <code>test_qa_hallazgos</code>.', 'Apuntaban al editor de permisos anterior y a la columna de cargo. Corregidos en <code>7f068ee</code> conservando las comprobaciones de seguridad.', 'Corregido'),
 ('14-12', '2 casos de QA fallaron al exigirse la fecha de compromiso.', 'Se incorporó la fecha comprometida a sus datos de prueba.', 'Corregido'),
 ('14-12', 'Django 5.2.19 con 7 avisos de seguridad (pip-audit).', 'Actualización a 5.2.20: la regresión completa pasó en local y se desplegó en AWS el 15-12 (<code>f47bd2a</code>).', 'Corregido'),
 ('14-12', '<code>seed_demo_flujo --reiniciar</code> borra una transición sembrada con fecha futura.', 'El historial sembrado queda a más tardar el día anterior, y el reinicio rehace completo el historial de los dos compromisos del recorrido (15-12).', 'Corregido'),
 ('14-12', 'Los datos demo no producen un funcionario en rojo.', 'Causa: <code>seed_presentacion</code> creaba un ítem de Apoyo administrativo con meta 80 y ponderador 100, distinto de la matriz (240 y 20 %). Se alineó el ítem con la matriz, la carga usa la meta real y completa las actividades al avance del día, y Camila recibe dos felicitaciones sintéticas (15-12).', 'Corregido'),
 ('15-12', 'La prueba optativa de ayuda de formularios requería <code>SGR_QA_OUTPUT</code>.', 'Se configuró el directorio de capturas. El caso y las cinco pruebas de monitoreo y pertinencia aprobaron al repetirlos.', 'Corregido'),
]
T['TABLA_PROBLEMAS'] = tabla(['Fecha', 'Problema detectado', 'Corrección aplicada o propuesta', 'Estado'],
    [[a, b, c, {'Corregido': '<span class="tag C">Corregido</span>', 'Pendiente': '<span class="tag X">Pendiente</span>', 'Validado, sin desplegar': '<span class="tag P">Validado, sin desplegar</span>'}[d]] for a, b, c, d in PROB],
    'compacta', ['8%', '30%', None, '14%'])
HIST = [
 ('13-12', 'Suite ampliada final', '<code>8ab66e5</code>', '446', '0', '0', '0', '344,5'),
 ('14-12', 'Regresión local', '<code>62f1d77</code>', '448', '0', '0', '8', '208,2'),
 ('14-12', 'Cierre del encargo 4', '<code>06c6372</code>', '470', '0', '0', '8', '254,9'),
 ('14-12', 'Cierre de la auditoría', '<code>2477692</code>', '495', '0', '0', '8', '244,8'),
 ('14-12 23:28', 'Regresión de referencia', f'<code>{T["SUITE_COMMIT"]}</code>', f'<b>{T["SUITE_OK"]}</b>', str(fal), str(err), str(skp), T['SUITE_TIEMPO']),
 ('14-12 23:38', 'Misma regresión con Django 5.2.20', f'<code>{T["SUITE_COMMIT"]}</code> + parche', '498', '0', '0', '8', '316,1'),
 ('14-12', 'Regresión complementaria de la demo', f'<code>{T["SUITE_COMMIT"]}</code>', D.get('tests'), '0', '0', '0', f'{float(D.get("time")):.1f}'.replace('.', ',')),
 ('15-12', 'Validación del cierre trimestral', 'Rama local · migración 0020', '502', '0', '0', '8', '—'),
 ('15-12', 'Alertas y comparación histórica', 'Rama local · migración 0021', '508', '0', '0', '8', '288,9'),
 ('15-12', '<b>Regresión ampliada</b>', 'Rama local · migración 0022', '<b>521</b>', '1', '0', '0', '480,0'),
 ('15-12', 'Repetición de la prueba de capturas y cinco casos de monitoreo y pertinencia', 'Rama local · migración 0022', '6', '0', '0', '0', '9,44'),
 ('15-12', 'Repetición para el informe (monitoreo, pertinencia y carga HTTP)', 'Rama local · migración 0022', '6', '0', '0', '0', '12,20'),
 ('15-12 04:47', 'Regresión con la corrección de los datos demo (CP-26 y CP-27)', 'Rama del PR 31 sobre <code>f47bd2a</code>', '520', '0', '0', '9', '286,8'),
]
T['TABLA_HISTORIAL'] = tabla(['Fecha', 'Ejecución', 'Código', 'Aprobadas', 'Fallidas', 'Errores', 'Omitidas', 'Tiempo (s)'], [list(h) for h in HIST], 'compacta') + \
    '<p>La regresión del 15-12 dejó un caso pendiente por la falta de un directorio de capturas. Su repetición aprobó. La cobertura total fue de 522 casos distintos, con las pruebas optativas de navegador, tiempo real y carga activadas.</p>'
T['TABLA_RESUMEN_ESTADOS'] = tabla(['Clasificación', 'Cantidad', 'Detalle'], [
 [tag('Exitosa'), '<b>522</b> casos distintos del 15-12', 'Regresión ampliada y repetición del caso de capturas. También se verificaron el monitoreo y el respaldo en Docker local.'],
 [tag('Fallida'), '1 en la primera corrida del 15-12', 'La prueba de capturas requería el directorio de salida. Aprobó al repetirla con el entorno configurado. Los casos CP-24, CP-26 y CP-27 fallaron el 14-12 y aprobaron el 15-12, tras actualizar Django y corregir los datos de demostración.'],
 [tag('No ejecutada'), 'Validaciones de ambiente y casos manuales', 'Teléfono físico, recepción externa de correo, recuperación y rendimiento de producción, integración continua y registro manual de los casos DEMO de la tabla B.2.'],
], '', ['18%', '26%', None])
noej = [
 ['DEMO-01, 02, 04 a 08 y 10', 'Casos manuales de la demostración, pendientes de registro humano en la bitácora. El recorrido equivalente a DEMO-03 se ejecutó el 14-12 con teléfono emulado (sección 8.8), pero no reemplaza su registro manual.'],
 ['Teléfono físico', 'Instalación de la PWA y cámara real.'], ['Correo externo', 'Entrega del código a un buzón real fuera de Mailpit.'],
 ['Carga en producción', 'Medición con infraestructura, concurrencia y volumen municipal (RNF-002).'],
 ['Recuperación en producción', 'Medición de RPO y RTO con volumen municipal (RNF-010).'],
 ['GitHub Actions', 'El job no inicia (0 pasos) por restricción administrativa de la cuenta.'],
]
T['TABLA_NO_EJECUTADAS'] = tabla(['Prueba', 'Motivo'], noej, 'compacta', ['48%', None])
OW = [
 ('A01 · Control de acceso roto', 'Ámbito por delegación, permisos por acción, CSRF, autorrevisión, acceso anónimo.', 'Objeto de otra delegación → 404; cliente → 403; sin sesión → 302 al ingreso (AWS); POST sin CSRF rechazado.', 'Aprobado', '<code>test_other_scope_objects_hidden_everywhere</code>, <code>test_csrf_is_required_for_mutation</code>, AWS'),
 ('A02 · Fallos criptográficos', 'TLS, HSTS, cookies, hash de contraseñas y códigos.', 'TLS 1.3, HSTS 1 año + preload, cookies Secure/HttpOnly/SameSite, PBKDF2, códigos con hash. Cifrado en reposo no evaluado.', 'Aprobado', 'AWS, <code>check --deploy</code>'),
 ('A03 · Inyección', 'XSS, fórmulas en Excel, SQL.', 'Texto escapado; celdas como texto; ORM parametrizado. Una URL con <code>\' OR 1=1--</code> en AWS sin sesión solo redirige al ingreso. Inyección SQL autenticada activa no evaluada.', 'Aprobado', '<code>test_nombres_aleatorios_y_escape_xss</code>, <code>test_excel_preserves_…</code>'),
 ('A04 · Diseño inseguro', 'Reglas de evidencia y concurrencia.', 'Se deniegan autorrevisión, revisión obsoleta y reescritura de decisiones; bloqueo de fila.', 'Aprobado', '<code>test_no_se_puede_aprobar_envio_antiguo</code>, <code>test_concurrency</code>'),
 ('A05 · Configuración incorrecta', 'DEBUG, cabeceras, hosts, /media/.', 'DEBUG desactivado (404 propio), X-Frame-Options DENY, nosniff, Referrer-Policy, COOP; /media/ → 404; host no permitido → 400.', 'Aprobado', 'AWS, <code>test_configuration</code>, <code>test_host_no_permitido</code>'),
 ('A06 · Componentes vulnerables', 'Auditoría de dependencias fijadas.', 'Django 5.2.20 desplegado en AWS el 15-12 (f47bd2a): pip-audit sin vulnerabilidades conocidas y regresión aprobada (498 aprobadas y 8 omitidas, de 506). La versión anterior, 5.2.19, tenía 7 avisos el 14-12.', 'Aprobado', '<code>pip-audit-2026-12-15.txt</code> y <code>pip-audit-2026-12-14.txt</code>; notas de versión de Django 5.2.20 (docs.djangoproject.com/en/5.2/releases/5.2.20/)'),
 ('A07 · Identificación y autenticación', 'Fuerza bruta, recuperación, sesión.', 'Límites en Redis por cuenta e IP; respuesta neutra; código de un solo uso. MFA no implementado.', 'Aprobado', '<code>test_limite_intentos</code>, <code>test_recuperacion_codigo</code>'),
 ('A08 · Integridad de software y datos', 'Archivos subidos, guardado atómico.', 'Decodificación real de la imagen, límite de 5 MiB por evidencia, limpieza ante falla. Firma de la cadena de suministro no evaluada.', 'Aprobado', '<code>test_archivo_falso_o_grande_rechazado</code>, <code>test_no_hay_archivo_despues_de_fallar_guardado</code>'),
 ('A09 · Registro y monitoreo', 'Historial y supervisión técnica.', 'Historial de estados, decisiones y cierres. Panel técnico y alertas operativas verificados localmente y en AWS el 15-12. La auditoría general sigue parcial (RNF-008).', 'Parcial*', '<code>test_historial_estados</code> y <code>test_monitoreo_sgr</code>'),
 ('A10 · SSRF', 'Entradas que provoquen peticiones del servidor.', 'La aplicación no descarga URLs indicadas por el usuario; la evidencia llega como archivo. Prueba SSRF activa no ejecutada.', 'No evaluado', 'Revisión de código'),
]
T['TABLA_OWASP'] = tabla(['Categoría', 'Control evaluado', 'Resultado obtenido', 'Estado', 'Evidencia'],
    [[f'<b>{a}</b>', b, c, tag(d), f] for a, b, c, d, f in OW], 'compacta', ['14%', '17%', '36%', '9%', None])
OBJ = [
 ('Registrar atenciones, actividades, casos y cartas con códigos y ámbito', 'Cumplido', 'Módulos operativos; RF-003, RF-009 a RF-011 completos.'),
 ('Seguir compromisos en el tubo con plazos e historial', 'Cumplido', 'RF-016 a RF-020 completos; recorrido 14-12.'),
 ('Respaldar con evidencia revisada por el coordinador', 'Cumplido parcialmente', 'Flujo completo web + móvil; faltan PDF como evidencia y «solicitar corrección» (RF-012, RF-013).'),
 ('Calcular cumplimiento y semáforo', 'Cumplido parcialmente', 'Cálculo por ítem, funcionario, equipo y delegación. Copias auditadas y comparación de trimestres. Queda definir vigencias futuras de indicadores.'),
 ('Proteger el acceso por rol y delegación', 'Cumplido', 'Sección 6 y OWASP A01 a A08 aprobados, incluida la actualización de Django desplegada (A06).'),
 ('Desplegar en AWS y documentar', 'Cumplido', 'HTTPS 200 con c6210b0 el 15-12, con migraciones, alertas, respaldo y monitoreo en operación. Falta medir carga y recuperación con volumen municipal.'),
]
T['TABLA_OBJETIVOS'] = tabla(['Objetivo específico', 'Grado', 'Sustento'], [[e(a), tag(b), e(c)] for a, b, c in OBJ], '', ['38%', '18%', None])
DEMO = [('DEMO-01', 'Instalar la PWA y adjuntar una foto a una actividad', 'Pendiente (teléfono físico)'), ('DEMO-02', 'Rechazar, reenviar y aprobar', 'Pendiente'),
        ('DEMO-03', 'Cerrar y validar un compromiso del tubo', 'Pendiente de registro manual; recorrido equivalente ejecutado el 14-12 con teléfono emulado'),
        ('DEMO-04', 'Mostrar vencimiento y cierre tardío', 'Pendiente'), ('DEMO-05', 'Consultar los tres hitos de un caso social', 'Pendiente'),
        ('DEMO-06', 'Comprobar roles, delegación y exportación', 'Pendiente'), ('DEMO-07', 'Validar cuentas y conjunto sintético', 'Pendiente'),
        ('DEMO-08', 'Distinguir coordinación y acción realizada', 'Pendiente'), ('DEMO-09', 'Comprobación HTTP de la entrada móvil en Daphne local', 'Aprobado, 5 de 5'),
        ('DEMO-10', 'Comprobar delegaciones y catálogos', 'Pendiente'),
        ('DEMO-11', 'Restaurar MySQL y archivos privados en Docker aislado', 'Aprobado. Base restaurada y dos referencias a archivos privados verificadas en 8 s.')]
T['BITACORA'] = '<h3>B.1 Ejecuciones registradas</h3>' + T['TABLA_HISTORIAL'].split('<p>')[0] + \
    '<p class="landscape-note">Antecedentes de la bitácora: los validadores heredados de RUT (2 unittest y 2 Node) aprobaron; <code>makemigrations --check</code> sin cambios y <code>check --deploy --fail-level WARNING</code> sin advertencias.</p>' + \
    '<h3>B.2 Casos manuales de la demostración</h3>' + tabla(['Caso', 'Descripción', 'Estado'], [[f'<b>{a}</b>', e(b), e(c)] for a, b, c in DEMO], 'compacta', ['11%', '45%', None]) + \
    '<h3>B.3 Comprobación pasiva de AWS (15-12-2026)</h3><pre>' + e(aws.strip()) + '</pre>'

# ---------------- TOC y ensamblado
def documento(toc_html):
    cuerpo = ''.join((AQUI / p).read_text() for p in ('parte1.html', 'parte2.html'))
    for k, v in T.items(): cuerpo = cuerpo.replace(f'@@{k}@@', str(v))
    cuerpo = cuerpo.replace('@@TOC@@', toc_html)
    faltan = set(re.findall(r'@@([A-Z_]+)@@', cuerpo))
    if faltan: raise SystemExit(f'Marcadores sin valor: {faltan}')
    return f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><base href="{AQUI.as_uri()}/"><title>Informe final · SGR · Sistema de Gestión de Resultados</title><link rel="stylesheet" href="estilo.css"></head><body>{cuerpo}</body></html>'
def entradas():
    s = ''.join((AQUI / p).read_text() for p in ('parte1.html', 'parte2.html'))
    out = []
    for m in re.finditer(r'<h([12]) id="([^"]+)"[^>]*>(.*?)</h\1>', s):
        if m.group(2) == 'indice': continue
        out.append((int(m.group(1)), m.group(2), re.sub('<[^>]+>', '', m.group(3))))
    return out
def toc(paginas):
    h = []
    for nivel, ident, texto in entradas():
        pg = paginas.get(ident, '')
        h.append(f'<div class="l{nivel}"><a class="t" href="#{ident}">{e(texto)}</a><span class="dots"></span><span class="pg">{pg}</span></div>')
    return ''.join(h)
def render(html_texto, pdf):
    from playwright.sync_api import sync_playwright
    ruta = pdf.with_suffix('.html')
    ruta.write_text(html_texto, encoding='utf-8')
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pagina = browser.new_page()
        pagina.goto(ruta.as_uri(), wait_until='networkidle')
        imagenes_faltantes = pagina.evaluate(
            'Array.from(document.images).filter(imagen => !imagen.naturalWidth).map(imagen => imagen.getAttribute("src"))'
        )
        if imagenes_faltantes:
            raise SystemExit(f'No se cargaron las imágenes: {imagenes_faltantes}')
        pagina.pdf(
            path=str(pdf), format='A4', print_background=True, prefer_css_page_size=True,
            margin={'top': '17mm', 'bottom': '18mm', 'left': '16mm', 'right': '16mm'},
            display_header_footer=True, header_template='<span></span>',
            footer_template='<div style="font-size:7.5px;color:#8a7b7d;width:100%;padding:0 16mm;display:flex;justify-content:space-between;font-family:Helvetica,Arial"><span>SGR · Informe final · Proyecto Integrado · INACAP La Serena</span><span>Página <span class="pageNumber"></span> de <span class="totalPages"></span></span></div>',
        )
        browser.close()


def ubicar(pdf):
    codigo = '''
import json
import sys
from pypdf import PdfReader

lector = PdfReader(sys.argv[1])
paginas = {
    nombre.lstrip('/'): lector.get_destination_page_number(destino) + 1
    for nombre, destino in lector.named_destinations.items()
}
print(json.dumps(paginas))
'''
    resultado = subprocess.run([PYPDF, '-c', codigo, str(pdf)], capture_output=True, text=True, check=True)
    paginas = json.loads(resultado.stdout)
    faltantes = [ident for _, ident, _ in entradas() if ident not in paginas]
    if faltantes:
        raise SystemExit(f'Títulos sin destino en el índice: {faltantes}')
    return {ident: paginas[ident] for _, ident, _ in entradas()}

if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='sgr-informe-') as carpeta:
        preliminar = Path(carpeta) / 'informe-verificado.pdf'
        marcador = {ident: '00' for _, ident, _ in entradas()}
        render(documento(toc(marcador)), preliminar)
        paginas = ubicar(preliminar)
        render(documento(toc(paginas)), preliminar)
        if ubicar(preliminar) != paginas:
            raise SystemExit('La paginación cambió después de insertar el índice.')
        with tempfile.NamedTemporaryFile(dir=SALIDA.parent, prefix=f'.{SALIDA.name}.', delete=False) as archivo:
            temporal = Path(archivo.name)
        try:
            shutil.copyfile(preliminar, temporal)
            temporal.chmod(0o644)
            temporal.replace(SALIDA)
        finally:
            temporal.unlink(missing_ok=True)
    print('PDF:', SALIDA, '· destinos verificados:', len(paginas))
