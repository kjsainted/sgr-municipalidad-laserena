from pathlib import Path
from xml.sax.saxutils import escape
import copy, json, os, subprocess, xml.etree.ElementTree as ET
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

DOC=Path(__file__).resolve().parent; ROOT=DOC.parents[1]; OUT=Path(os.environ.get('SGR_DELIVERY_DIR', str(DOC)))
OUT.mkdir(exist_ok=True)
tests=ET.parse(DOC/'pruebas/suite-final.xml').getroot().find('testsuite')
nt=int(tests.get('tests')); nf=int(tests.get('failures')); ne=int(tests.get('errors')); ns=int(tests.get('skipped'))
result=f'{nt-nf-ne-ns} aprobadas, {nf} fallidas, {ne} errores y {ns} omitidas, de {nt} pruebas recogidas'
matrix_summary = (ROOT / 'docs/trazabilidad/matriz.md').read_text(encoding='utf-8').split('| Estado | Filas |\n', 1)[1]
matrix_totals = [
    [cell.strip().strip('*') for cell in row.strip().strip('|').split('|')]
    for row in matrix_summary.split('\n\n', 1)[0].splitlines()[1:]
]
github_main = 'https://github.com/kjsainted/sgr-municipalidad-laserena/blob/main/'
test_log_url = github_main + 'docs/entrega-final/bitacora-pruebas.md'
font_dir = Path(os.environ.get('SGR_FONT_DIR', '/usr/share/fonts/truetype/dejavu'))
pdfmetrics.registerFont(TTFont('DV', str(font_dir / 'DejaVuSans.ttf')))
pdfmetrics.registerFont(TTFont('DVB', str(font_dir / 'DejaVuSans-Bold.ttf')))
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='BodySGR',fontName='DV',fontSize=9.4,leading=14,spaceAfter=9,textColor=colors.HexColor('#302526')))
styles.add(ParagraphStyle(name='TitleSGR',fontName='DVB',fontSize=24,leading=29,spaceAfter=18,textColor=colors.HexColor('#8b1d19')))
styles.add(ParagraphStyle(name='HeadingSGR',fontName='DVB',fontSize=16,leading=21,spaceAfter=13,textColor=colors.HexColor('#8b1d19')))
styles.add(ParagraphStyle(name='SmallSGR',fontName='DV',fontSize=7.6,leading=10.5,spaceAfter=6))
styles.add(ParagraphStyle(name='CellSGR',fontName='DV',fontSize=8,leading=11))
story=[]; md=[]; page_titles=[]
def p(text,style='BodySGR',*,link=None):
    pdf_text = escape(text).replace('\n','<br/>')
    if link:
        pdf_text = f'<link href="{escape(link)}" color="#8B1D19">{pdf_text}</link>'
        text = f'[{text}]({link})'
    story.append(Paragraph(pdf_text,styles[style]));md.append(text+'\n')
def title(text,new=True):
    if new:story.append(PageBreak())
    story.append(Paragraph(escape(text),styles['HeadingSGR']));md.append('\n# '+text+'\n');page_titles.append(text)
def table(head,rows,widths=None):
    data=[[Paragraph(escape(str(t)),styles['CellSGR']) for t in row] for row in [head]+rows]
    t=Table(data,colWidths=widths or [174*mm/len(head)]*len(head),repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#f4dddd')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,-1),.35,colors.HexColor('#d8cccc'))]))
    story.extend([t,Spacer(1,10)])
    md.extend(['| '+' | '.join(map(str,head))+' |','|'+'---|'*len(head)]+['| '+' | '.join(str(v).replace('\n',' / ') for v in row)+' |' for row in rows]+[''])
def pic(path,caption,maxh=135*mm):
    path=DOC/path
    im=Image(str(path));scale=min(174*mm/im.imageWidth,maxh/im.imageHeight)
    im.drawWidth=im.imageWidth*scale;im.drawHeight=im.imageHeight*scale
    story.append(KeepTogether([im,Spacer(1,5),Paragraph(escape(caption),styles['SmallSGR'])]));md.extend([caption+'\n',f'![{caption}]({path.relative_to(DOC)})\n'])

story.append(Spacer(1,25*mm))
p('SGR\nSistema de Gestión de Resultados','TitleSGR')
p('Delegaciones municipales de La Serena','HeadingSGR')
p('Informe final · versión candidata del 14 de diciembre de 2026')
table(['Dato','Identificación'],[
('Asignatura','Proyecto Integrado · INACAP La Serena'),('Integrantes','Keoni Vergara · Claudio Romo · Harold Concha'),
('Docente','Jorge Cortes'),('Sección','TIHI43-P2-C1'),('Repositorio','github.com/kjsainted/sgr-municipalidad-laserena'),
('Código desplegado','8ab66e52c0e43d5781b312fe1c08534f336a1715 (verificado el 13 de diciembre). [COMPLETAR: commit desplegado tras el merge final]'),
('Estado de la entrega','Versión candidata validada localmente el 14 de diciembre. PWA web instalable probada en teléfono emulado.')],[40*mm,134*mm])
p('Las capturas y datos de demostración son sintéticos. El informe distingue implementación, pruebas locales y comprobaciones pendientes. La PWA es una aplicación web instalable de uso en línea; no se presenta como aplicación nativa.')

title('1. Índice y control documental')
for s in ['2. Resumen ejecutivo','3. Requerimientos y funcionalidades','4. Diseño de interfaces','5. Documentación técnica y casos de uso','6. Seguridad','7. Trabajo colaborativo','8. Manual de usuario por perfil','9. Configuración, instalación y despliegue','10. Plan y resultados de pruebas','11. Conclusiones y recomendaciones','12. Anexos y matriz de trazabilidad']:
    p(s);story[-1]._index_heading=s
p('Esta versión documental incorpora la regresión local y la trazabilidad del 14 de diciembre. Las referencias a AWS y sus capturas corresponden a la revisión 8ab66e5 verificada el 13 de diciembre. [COMPLETAR: confirmación de despliegue]')
p('La matriz cita el código y la ejecución que respaldan cada estado. Una fila parcial conserva la brecha indicada, incluso cuando su prueba de cobertura aprobó. Los antecedentes de noviembre se conservan como referencia histórica.')

title('2. Resumen ejecutivo')
p('El problema municipal descrito en los antecedentes es la dispersión del registro de atenciones, compromisos y resultados en planillas. Esto dificulta seguir responsables y plazos, consolidar la matriz SGR y conocer el cumplimiento de cada delegación. El proyecto centraliza estos datos y aplica reglas comunes en el servidor.')
p('El objetivo es facilitar el registro diario, la trazabilidad del seguimiento y la consulta de resultados por funcionario, equipo y delegación. La solución integra atenciones ciudadanas, actividades, tubo de trabajo, casos sociales, cartas y organizaciones; incorpora evidencia privada y revisión por coordinador.')
p('Los funcionarios registran actividades y compromisos; los delegados administran su ámbito; los coordinadores consultan la comuna y revisan evidencias; los consultores leen y exportan; los ciudadanos consultan sus atenciones y el soporte técnico administra la plataforma.')
p('La entrega de diciembre incorpora una PWA para trabajar desde el teléfono. El responsable adjunta una fotografía, el coordinador aprueba o rechaza con observación y el sistema conserva el historial. Las actividades nuevas de la web requieren aprobación antes de aportar al indicador. Las decisiones previas de registros históricos se conservan.')
p('La demostración utiliza una funcionaria ficticia, Camila Rojas, y una meta de 80 atenciones durante el trimestre. Aprobar una actividad puntuable produce un cumplimiento de 1,25%, presentado como 1,3% por redondeo. Este ejemplo ilustra el cálculo; no representa un resultado de operación municipal real.')
p('La versión fue desplegada y verificada en https://sgr-32-202-143-19.sslip.io. Se comprobaron HTTPS, salud con commit identificable, WebSocket y el recorrido de evidencia con sesiones separadas. Queda por comprobar la instalación/cámara en teléfono físico y confirmar con el docente la aceptación de PWA como formato móvil.')

title('3. Requerimientos y funcionalidades')
table(['Estado','Filas'],matrix_totals,[134*mm,40*mm])
p('Las referencias R01–R10 agrupan las funciones descritas en el informe. La matriz canónica de la sección 12 contiene el estado y la evidencia de cada requisito.')
requirements=[
('R01','Autenticación y recuperación','Verificado localmente','Ingreso y recuperación en tres pasos con código de seis dígitos, vigencia y reenvío limitado.'),
('R02','Roles, usuarios y delegación','Verificado localmente','Mantenedor de roles con alcance efectivo. Listado de cuentas con búsqueda, estado, paginación y Excel.'),
('R03','Registrar y seguir actividades/compromisos','Implementado','ActividadSGR, GestionTubo, fechas, estados e historial.'),
('R04','Carga de evidencia móvil','Implementado en PWA','Foto privada JPEG/PNG, autor, destino y fecha; navegador móvil emulado.'),
('R05','Revisión por coordinador','Implementado','Aprobar/rechazar, motivo, no autorrevisión y control de último envío.'),
('R06','Resultados y métricas','Implementado','Meta ajustada, ponderación, semáforos y resultados por ámbito.'),
('R07','Portal y consulta ciudadana','Implementado','Cuenta propietaria o consulta pública mediante folio/código.'),
('R08','AWS operativo y versión identificable','Verificación del 13-12','HTTPS 200 y recorrido de evidencia comprobados en AWS para 8ab66e5.'),
('R09','Móvil físico e instalación','Parcialmente verificado','PWA y emulación probadas; cámara/instalación en teléfono físico pendientes.'),
('R10','Documentación y evidencias','Preparado','Informe, manuales, diagramas, presentación y resultados de pruebas.')]
table(['ID','Necesidad','Estado','Relación con el producto'],requirements,[13*mm,43*mm,36*mm,82*mm])
p('La pauta no especifica una tecnología móvil. Se adopta PWA para reutilizar autenticación y reglas de servidor. Su aceptación académica debe confirmarse con el docente; no se declara que exista APK, IPA o publicación en tiendas.')

title('4. Diseño de interfaces')
p('La navegación comparte identidad municipal, tipografía legible, enlaces por rol y mensajes de validación. Trabajo en terreno ofrece tarjetas de actividades y compromisos; la revisión del coordinador se presenta en una pantalla con fotografía, autor, fecha y decisión. Los errores se muestran junto al formulario sin guardar datos inválidos.')
pic(Path('capturas/04-aprobacion-web.png'),'Captura local: evidencia aprobada en sesión de coordinadora. Datos y respaldo sintéticos.',125*mm)
p('El formulario acepta cámara o selector de archivos mediante un campo compatible con teléfonos. La captura nativa depende del navegador y debe probarse en el dispositivo final. Se revisó que las páginas nuevas no desborden horizontalmente a 375, 768 y 1280 px.')
title('4.1. Validación y experiencia móvil')
pic(Path('capturas/02-envio-movil.png'),'Captura local en teléfono emulado: envío pendiente de revisión, con archivo privado.',165*mm)
p('La PWA web instalable prepara la foto en el navegador del teléfono antes de enviarla. Reduce a JPEG si supera 2 MiB o si su lado mayor pasa de 1600 px. Si no logra preparar una foto grande, avisa y permite elegir otra. La carga admite JPEG y PNG. [PENDIENTE: admitir documentos PDF (RF-012)]')
p('Las actividades conservan su código único al editarse. En los compromisos nuevos del tubo registrados desde la web, el estado Realizado y una evidencia aprobada habilitan un aporte, sujeto a las demás reglas SGR. Los compromisos anteriores conservan su regla de cálculo.')
p('El rechazo exige una explicación. El reenvío conserva la evidencia anterior y abre una nueva revisión. Sin conexión se muestra un aviso explícito; no se promete guardado ni sincronización diferida. La PWA no almacena respuestas privadas en caché.')

title('5. Arquitectura de la solución')
pic(Path('diagramas/arquitectura.png'),'Arquitectura aplicada en AWS; también validada en el entorno local.',110*mm)
p('Django concentra modelos, formularios, autorización y vistas. Daphne sirve HTTP y WebSocket. MySQL conserva datos, restricciones y transacciones; Redis permite distribuir avisos entre procesos. Nginx termina HTTPS y entrega estáticos. Los archivos privados se entregan mediante vistas autenticadas y no mediante una URL pública de media.')
p('Una escritura válida se confirma en MySQL y luego publica un aviso mínimo por transaction.on_commit. El navegador vuelve a solicitar contenido autorizado. Esta separación evita anunciar transacciones revertidas y evita transportar datos personales en el evento.')
p('La PWA utiliza el mismo servidor y sesión. Un service worker devuelve un aviso si falla la navegación por falta de red; no cachea consultas ni fotografías. El manifiesto permite instalación en navegadores compatibles sobre HTTPS.')

title('5.1. Requerimientos y casos de uso')
pic(Path('diagramas/requerimientos.png'),'Requerimientos agrupados y componentes que los satisfacen.',105*mm)
pic(Path('diagramas/casos-uso.png'),'Casos de uso generales y actores del producto.',105*mm)

title('5.2. Fichas de casos de uso')
cases=[
('CU01 · Acceder','Todos los usuarios con cuenta','Cuenta activa; sesión no iniciada.','Ingresar usuario/correo y contraseña; validar; abrir ámbito permitido.','Credenciales inválidas o límite de intentos: rechazar.','Sesión autenticada; ningún privilegio procede del navegador.'),
('CU02 · Registrar actividad','Operador / Funcionario','Cargo e ítem compatibles; delegación activa.','Completar datos; validar fecha, solicitante y cupo; guardar.','Fecha cerrada, ítem ajeno o cupo diario agotado: error.','Actividad nueva pendiente de evidencia/revisión.'),
('CU03 · Seguir compromiso','Funcionario / Delegado','Permiso de cambio y compromiso de su ámbito.','Consultar tablero; avanzar estado con observación; revisar historial.','Estado cambió por otro usuario: pedir recarga, sin duplicar transición.','Estado e historial conservados con autor y fecha.'),
('CU04 · Enviar evidencia','Funcionario responsable','Destino accesible y pertenencia como responsable.','Elegir foto; escribir descripción; validar; guardar archivo privado.','Archivo falso, mayor a 2 MiB o destino ajeno: rechazar.','Nuevo envío pendiente; actividad deja de sumar hasta revisión.'),
('CU05 · Revisar evidencia','Coordinador','Permiso revisar_evidencia; envío actual y pendiente; revisor distinto del autor/responsable.','Abrir evidencia; decidir; indicar motivo si rechaza; confirmar.','Autorrevisión, envío antiguo o decisión repetida: rechazar.','Decisión con revisor y fecha; actividad se recalcula.'),
('CU06 · Consultar resultados','Funcionario / Delegado / Coordinador / Consultor','Permiso de consulta y período válido.','Seleccionar funcionario y trimestre; interpretar meta, avance y semáforo.','Sin datos o meta aplicable: informar, sin inventar un porcentaje.','Resultado autorizado; registros archivados fuera de listados habituales.'),
('CU07 · Configurar metas y cuentas','Delegado / Soporte','Permisos específicos y ámbito válido.','Elegir ítem o cuenta; validar relación; guardar cambios permitidos.','Delegación o privilegios no autorizados: rechazar.','Configuración válida; contraseñas conservadas como hashes.'),
('CU08 · Consultar atención','Ciudadano','Cuenta propietaria o folio/código válido.','Consultar listado/detalle propio o formulario público.','Objeto ajeno/código incorrecto: no revelar datos.','Información limitada al acceso concedido.'),
('CU09 · Poner en servicio','Soporte técnico','Servidor AWS autorizado, secretos y certificados privados.','Respaldar; aplicar revisión; migrar; estáticos; iniciar; verificar.','Health, HTTPS o servicios fallan: detener aceptación y diagnosticar.','Commit 8ab66e5 desplegado; salud, HTTPS y flujo funcional comprobados en AWS.')]
for i,c in enumerate(cases):
    if i in (3,6):title('5.2. Fichas de casos de uso · continuación')
    p(c[0],'HeadingSGR')
    for label,value in zip(['Actor','Precondición','Flujo principal','Alternativa/error','Postcondición'],c[1:]):p(f'{label}: {value}')

title('5.3. Clases y modelo entidad-relación')
pic(Path('diagramas/clases.png'),'Clases principales, herencia abstracta y asociaciones.',100*mm)
pic(Path('diagramas/relaciones.png'),'Relaciones principales del modelo implementado.',110*mm)
p('El modelo detallado con atributos y multiplicidades está en diagramas/modelos_django.mmd y en el anexo modelo-datos.mmd. Perfil tiene relación 1:0..1 con User. Una evidencia corresponde exactamente a una actividad o un compromiso, nunca a ambos.')
p('Campos incorporados desde el 13 de diciembre en el anexo editable modelo-datos.mmd: GestionTubo.exige_evidencia (0018) y ActividadSGR.codigo (0019).')

title('5.4. Reglas de negocio y base de datos')
for text in [
'Normalización: usuarios, delegaciones, tipos, subatenciones, metas, actividades y evidencias se representan por entidades con claves foráneas. No se repiten archivos como columnas dentro del compromiso. Los resultados se calculan desde los registros; no se almacena un porcentaje redundante que pueda quedar desactualizado.',
'Integridad: nombres de catálogo únicos por delegación, cantidades no negativas, relaciones protegidas y validaciones de RUT, cargo y coherencia tipo/subatención. Evidencia utiliza una restricción XOR de destino y una restricción de decisión completa (revisor y fecha).',
'Concurrencia: los códigos usan secuencias y transacciones. En evidencias, carga y revisión bloquean la misma fila de actividad/compromiso con select_for_update; una revisión vieja no puede sobrescribir un reenvío posterior. La verificación histórica también toma ese bloqueo.',
'Seguimiento: deleted_at implementa archivado lógico. HistorialEstado conserva las transiciones del tubo y cartas. En evidencias, cada reenvío es una fila nueva y las decisiones no se editan por la interfaz.',
'Cálculo: una acción debe cumplir las reglas de solicitante, teléfono y ejecución. Las nuevas actividades de la web quedan pendientes hasta aprobación; las históricas conservan su verificación previa. Cada ítem tiene tope de 120%; felicitaciones y reclamos ajustan el resultado final entre 0% y 150%.',
'Metas y tiempo: ausencias ajustan días hábiles; no se presume un calendario de feriados no entregado. Se exige la ventana semanal y el máximo de siete ingresos diarios por funcionario. El semáforo compara con el objetivo al día; naranjo comienza en 60% de ese objetivo.',
'Optimización: índices para consultas frecuentes por delegación/fecha, paginación, select_related/prefetch_related donde corresponden y una consulta común para listados, actualización de tablas y exportación. La cola de evidencias excluye envíos superados mediante Exists. No se acredita una prueba de carga de producción en esta entrega.'
]:p(text)

title('6. Seguridad')
table(['Control','Aplicación'],[
('Autenticación','Sesión Django, hashes de contraseña, validadores y contadores de intentos en Redis.'),
('Recuperación','Código de seis dígitos guardado como hash con clave. Dura 10 minutos, se consume al verificarlo y se invalida tras cinco fallos. Reenvío desde los 45 s y límites en Redis por cuenta e IP.'),
('Autorización','Permisos Django por rol y acción. El ámbito de los roles personalizados se aplica en servidor. Un delegado solo asigna perfiles locales cuyos permisos ya posee.'),
('Entrada y salida','ModelForms, ORM parametrizado, escape de plantillas, CSRF, lista de orden permitido y Excel como texto.'),
('Archivos','JPEG/PNG completamente decodificados; máximo 2 MiB; nombre aleatorio y metadatos retirados.'),
('Privacidad','Vista autenticada de archivo, Cache-Control no-store, nosniff y bloqueo público de /media/.'),
('Transporte y secretos','HTTPS y cookies seguras en producción. .env, .private, fotos y certificados fuera de Git.'),
('Trazabilidad','Historial de transiciones; autor y fecha de envíos; revisor, fecha y motivo de decisiones.')],[39*mm,135*mm])
p('El flujo responde con un mensaje genérico y enmascara el correo ingresado. La búsqueda de la cuenta y el envío SMTP se procesan fuera de la petición. Se comprobó recepción local en Mailpit. La entrega a un buzón externo se verifica después del despliegue.')

title('6.1. Pruebas básicas basadas en OWASP')
p('Se aplicó la clasificación OWASP Top 10 (2021) a la comprobación local del 14 de diciembre. El registro detalla los controles, las pruebas asociadas y el alcance de cada resultado.')
p('Registro OWASP A01–A10 en la bitácora',link=test_log_url+'#owasp-top-10-2021')
table(['Categoría','Evaluación realizada','Evidencia / límite'],[
('A01 · Control de acceso','Ámbito, CSRF, autorrevisión y acceso anónimo a /movil/.','Pruebas aprobadas. Objetos ajenos ocultos y redirección a ingreso en Daphne.'),
('A02 · Criptografía','Configuración de cookies y entrega privada de archivos.','Chequeos aprobados. TLS operativo y cifrado en reposo quedan sin evaluar el 14-12.'),
('A03 · Inyección','Escape en evidencia y texto en celdas de XLSX.','Pruebas aprobadas. Inyección SQL activa sin evaluar.'),
('A04 · Diseño inseguro','Bloqueo del destino y revisión del último envío.','Pruebas aprobadas. Se deniegan autorrevisión, revisión obsoleta y edición de decisiones.'),
('A05 · Configuración','Hosts, cabeceras y protección de /media/.','Chequeos aprobados. Daphne local respondió 404 para /media/. Nginx se revisó en código.'),
('A06 · Componentes','Inventario de dependencias Python.','Coincidieron siete versiones. CVE y vigencia de versiones sin evaluar.'),
('A07 · Autenticación','Respuesta neutra, límites en Redis y código de seis dígitos de un solo uso.','Pruebas de vigencia, reenvío, reutilización y clave anterior. El ingreso conserva su comportamiento ante caída de Redis. MFA sin evaluar.'),
('A08 · Integridad','Formato y tamaño de fotos, permiso de carga y guardado atómico.','Pruebas aprobadas. Cadena de suministro firmada sin evaluar.'),
('A09 · Registro y monitoreo','Historial de transiciones y decisiones de evidencia.','Pruebas aprobadas. Auditoría general, alertas y monitoreo centralizado sin evaluar.'),
('A10 · SSRF','Revisión del flujo de carga y persistencia local.','El flujo recibe archivos multipart. La prueba activa y el resto de la aplicación quedan sin evaluar.')],[34*mm,67*mm,73*mm])

title('7. Trabajo colaborativo')
p('Integrantes informados por el equipo: Keoni Vergara, Claudio Romo y Harold Concha. La evidencia se toma del historial Git existente y conserva la autoría registrada. La identidad de Keoni se vincula al autor kj del repositorio; se conservan los demás alias históricos en las referencias. No se fabrican aportes ni revisiones académicas.')
table(['Autor registrado','Commit','Aporte documentado'],[
('Claudio','952c3d0','Filtro de atenciones por responsable.'),('Claudio','1a475be','Filtro de atenciones por rango de fechas.'),
('Claudio','3b76dc4','Superadministrador global y recorte de imagen.'),
('Harold','bafa282','Redirección de IP pública y manejo de host no permitido.'),('Harold','d9c546e','Integración del PR #25: resúmenes y Resultados SGR.'),
('Keoni (autor kj)','59f4b49','Documentación compatible con Jekyll.'),('zoroikami','a4891b0','Filtro de fechas del portal ciudadano.'),('zoroikami','65248ad','Interfaz y precarga de roles/permisos.')],[32*mm,28*mm,114*mm])
p('El historial registra los PR #25, #27 y #29. El PR #29 se integró el 13 de diciembre en c4a4004. El corte de trabajo del 14 de diciembre parte de 5c7e0e0 en main y registra los siguientes commits locales.')
table(['Rama','Commits','Cambios del 14 de diciembre'],[
('feature/evidencias-cierre','0b6841c · 57019e1 · 62f1d77','Reducción de fotos, evidencia en compromisos web y código inmutable de actividades.'),
('docs/trazabilidad-final','16b4eaf · dc94554 · fabd7e8','Bitácora con regresión y comprobaciones OWASP, matriz canónica y entrega regenerada.'),
('feature/recuperacion-roles-usuarios','f1e1c07 · 49bbcca · 5273767 · 7f068ee · 06c6372','Listado de Usuarios, mantenedor de Roles, recuperación por código y lectura de catálogos para el Delegado.')],[53*mm,43*mm,78*mm])
p('La rama documental parte de feature/evidencias-cierre. El encargo de Roles, Usuarios y recuperación parte de docs/trazabilidad-final en fabd7e8. Las ramas están pendientes de integración a main. El trabajo contó con asistencia de Codex y de Claude (commits 7f068ee, 06c6372 y los de sincronización y cierre).')
p('Procedimiento para completar evidencia individual: mostrar el commit o PR, describir el problema, explicar el cambio y su prueba. Adjuntar el registro de tareas real si el equipo dispone de uno; no se inventó una bitácora histórica de asignaciones.')

title('8. Manual de usuario por perfil')
table(['Perfil','Recorrido habitual'],[
('Operador / Funcionario','Iniciar sesión → Trabajo en terreno → Registrar actividad → completar ítem/cargo/fecha → guardar → abrir evidencias → seleccionar foto y describir → enviar → consultar decisión.'),
('Coordinador','Iniciar sesión → elegir ámbito → Trabajo en terreno → Evidencias por revisar → abrir fotografía → aprobar o rechazar → escribir motivo si rechaza → guardar → consultar Resultados SGR.'),
('Delegado Municipal','Consultar registros de su delegación → gestionar cuentas y metas con permisos → seguir compromisos → registrar ausencias/reclamos autorizados → consultar resultados. No sustituye al coordinador en la revisión del nuevo flujo.'),
('Consultor','Iniciar sesión → módulo permitido → buscar/filtrar → abrir detalle → exportar. No dispone de creación ni revisión de evidencias.'),
('Cliente','Iniciar sesión → Mis atenciones → filtrar fechas → abrir atención propia. La consulta pública alternativa requiere folio/código.'),
('Superadministrador','Administración técnica global, roles y mantenimiento. La revisión de evidencia tampoco permite autorrevisión.')],[38*mm,136*mm])
p('En el teléfono: abrir la URL HTTPS en Chrome/Safari, iniciar sesión y visitar /movil/. Usar Instalar aplicación o Añadir a pantalla de inicio cuando el navegador lo ofrezca. La cámara requiere permiso del dispositivo; elegir JPEG/PNG hasta 2 MiB. Se necesita Internet.')
p('Si una evidencia se rechaza, abrirla, leer el motivo y seleccionar Enviar nueva evidencia. El registro anterior permanece visible. Si otro envío ya la reemplazó, la pantalla lo informa y bloquea la revisión antigua.')
p('Para cambiar la contraseña, utilizar la pantalla de cuenta y la contraseña actual. Si se olvidó, seleccionar «¿Olvidaste tu contraseña?» y seguir los tres pasos de la sección 8.8.')

title('8.1. Ejemplo visual del recorrido')
pic(Path('capturas/03-validacion.png'),'Rechazo sin motivo: validación en servidor y error visible.',105*mm)
pic(Path('capturas/05-resumen.png'),'Resultado local de la actividad de demostración tras aprobación.',105*mm)


manuals=[
('8.2. Operador / Funcionario','01-movil.png',[
'1. Iniciar sesión y abrir Trabajo en terreno. La pantalla muestra las actividades y compromisos del responsable.',
'2. Registrar la actividad con fecha, cargo, ítem, solicitante y teléfono. Al guardarla queda pendiente y recibe un código ÁREA-MMDD-pk que se conserva al editarla.',
'3. Abrir Adjuntar evidencia, tomar o seleccionar una foto JPEG o PNG y escribir una descripción. El navegador del teléfono intenta reducir las fotos que superan 2 MiB o 1600 px de lado mayor. Si la preparación falla, elegir otra foto.',
'4. Pulsar Enviar evidencia. Consultar la decisión; si se rechaza, corregir el respaldo mediante Enviar nueva evidencia.',
'5. Abrir el compromiso en Tubo de trabajo y registrar el cambio de estado. Si se creó desde la web con la regla nueva, suma una vez cuando está Realizado y tiene una evidencia aprobada, propia o de una actividad de origen, si cumple las demás reglas. Los anteriores conservan su cálculo.']),
('8.3. Coordinador','04-aprobacion-web.png',[
'1. Iniciar sesión con el perfil Coordinador y abrir Trabajo en terreno.',
'2. En Evidencias por revisar, abrir el envío más reciente. Revisar foto, descripción, autor y destino. El nombre de descarga incluye el código del destino y el número de envío.',
'3. Seleccionar Aprobar o Rechazar. Para rechazar, registrar el motivo y guardar. El funcionario puede reenviar la foto corregida. [PENDIENTE: decisión independiente «Solicitar corrección» (RF-013)]',
'4. Consultar Resultados SGR para comprobar el avance. En el tubo, el funcionario cambia el estado y la aprobación habilita el cómputo del compromiso nuevo cuando ya está Realizado y cumple las demás reglas.',
'5. No revisar un envío propio. Una decisión final permanece en el historial y un nuevo respaldo requiere un reenvío.']),
('8.4. Delegado Municipal','07-resumen-delegado.png',[
'1. Iniciar sesión; confirmar que la cabecera muestra la delegación asignada.',
'2. Abrir Tubo de trabajo o el módulo requerido y filtrar los registros de su ámbito. Abrir un detalle para consultar responsable, fechas y seguimiento.',
'3. Abrir Usuarios para buscar, filtrar y exportar cuentas de su delegación. Al crear o editar, elegir un rol local autorizado según sus propios permisos.',
'4. En Resultados SGR, elegir un funcionario, mes y trimestre; pulsar Consultar para interpretar cumplimiento y semáforo.',
'5. Solicitar al coordinador la revisión de las nuevas evidencias; el delegado no sustituye ese rol.']),
('8.5. Consultor','08-consultor.png',[
'1. Iniciar sesión y abrir un módulo disponible en el menú, como Atenciones ciudadanas.',
'2. Escribir un término de búsqueda o seleccionar filtros; consultar la tabla y abrir el código del registro.',
'3. Revisar la información autorizada y utilizar Exportar cuando el módulo lo permita.',
'4. Este perfil consulta; no puede crear, modificar, archivar ni aprobar evidencias.']),
('8.6. Cliente / ciudadano','09-portal-ciudadano.png',[
'1. Iniciar sesión y abrir Mis atenciones. El listado corresponde a la cuenta propietaria.',
'2. Seleccionar fechas inicial y final si necesita acotar la búsqueda; aplicar el filtro.',
'3. Abrir una atención propia y consultar su información y estado.',
'4. Sin cuenta, utilizar Consulta ciudadana con el folio y código recibido. El folio solo no autoriza acceso.',
'5. Para recuperar la cuenta, seguir la sección 8.8 desde la pantalla de ingreso.']),
('8.7. Superadministrador técnico','10-soporte.png',[
'1. Acceder con la cuenta técnica independiente. Elegir una delegación en cabecera para acotar Usuarios o dejar el ámbito en Todas las delegaciones.',
'2. Abrir Roles y permisos para consultar los perfiles del sistema y administrar los personalizados. Abrir Usuarios para crear, editar, activar o desactivar cuentas y exportar el listado filtrado.',
'3. Mantener separadas las cuentas técnicas y de demostración. No compartir accesos administrativos con los evaluadores.',
'4. Antes de desplegar, conservar respaldo de MySQL y archivos privados, identificar el commit y revisar las migraciones.',
'5. Después del cambio, comprobar HTTPS, salud, sesiones, WebSocket y un flujo sintético. La revisión de evidencia tampoco permite autorrevisión.'])]
for heading,screenshot,steps in manuals:
    title(heading)
    for step in steps:p(step)
    pic(Path('capturas')/screenshot,'Captura local con datos y cuentas sintéticos.',120*mm)

title('8.8. Recuperar la contraseña')
p('1. En el ingreso, seleccionar «¿Olvidaste tu contraseña?». Escribir el correo asociado a la cuenta y pulsar Enviar código. La pantalla muestra un mensaje genérico.')
p('2. En la misma sesión, ingresar o pegar los seis dígitos que llegaron al correo. Las flechas desplazan el foco entre las casillas. Pulsar Verificar código antes de 10 minutos. Se puede reenviar desde los 45 segundos, sujeto a los límites de solicitudes. Tras cinco fallos hay que solicitar otro código.')
p('3. Escribir y confirmar la nueva contraseña según las reglas visibles. Pulsar Guardar contraseña y volver al ingreso con la clave nueva.')
pic(Path('capturas/15-recuperacion-verificacion.png'),'Chromium a 375 px: casillas del código y correo enmascarado.',112*mm)

title('8.9. Administrar Roles')
p('1. Con una cuenta de superadministrador, abrir Roles y permisos. Buscar por código o nombre o filtrar por estado. Exportar Excel descarga todos los resultados del filtro.')
p('2. Pulsar Crear rol. Indicar código, nombre, descripción y alcance. Comuna permite consultar delegaciones según los permisos del rol. Delegación se limita a la delegación de la cuenta. Solo lectura admite permisos de consulta en ese mismo ámbito.')
p('3. Marcar los permisos de la matriz y guardar. Los roles activos aparecen al asignar una cuenta. Los seis roles del sistema se consultan con su configuración definida en el código.')
p('4. Abrir la ficha para editar o retirar un rol personalizado. Si tiene cuentas asignadas, el retiro suspende sus permisos y conserva las asignaciones. Editar y marcar Rol activo permite reactivarlo. Si carece de cuentas asignadas, el retiro lo elimina.')
pic(Path('capturas/11-roles-listado.png'),'Roles y permisos con un perfil comunal sintético.',108*mm)

title('8.10. Administrar Usuarios')
p('1. Abrir Usuarios. Buscar por nombre, usuario o correo. Elegir estado y tamaño de página. Exportar Excel descarga el conjunto autorizado con los filtros aplicados.')
p('2. Abrir Ver para consultar la ficha y el cargo municipal. Usar Crear usuario o Editar para asociar un rol activo y una delegación de base. Solo el superadministrador puede asignar roles comunales.')
p('3. Usar Activar o Desactivar en el listado para cambiar el acceso de la cuenta. La ficha y su relación con los registros se conservan.')
pic(Path('capturas/13-usuarios-listado.png'),'Usuarios de demostración con estado, rol y delegación de base.',115*mm)

title('9. Configuración e instalación')
p('Referencia de esta validación: Python 3.12.14, Django 5.2.19, MySQL 8.4.13, Redis de la imagen 7.4-alpine, Mailpit v1.27 y Chromium/Playwright. Producción dispone de Dockerfile con Python 3.11. Las versiones completas de bibliotecas están fijadas en requirements.txt y requirements-dev.txt.')
p('Recomendación inicial de capacidad, pendiente de dimensionamiento por carga: 2 vCPU, 4 GiB de RAM y 20 GiB de disco para aplicación y servicios de demostración. El almacenamiento de evidencias y respaldos debe dimensionarse según retención y volumen de uso.')
table(['Configuración','Ejemplo sin secretos'],[
('DJANGO_SECRET_KEY','Valor aleatorio privado, nunca publicar.'),('DJANGO_DEBUG','true local; false en producción.'),
('DJANGO_ALLOWED_HOSTS','localhost,127.0.0.1 local; dominio público en AWS.'),('CSRF_TRUSTED_ORIGINS','https://dominio-del-sistema en producción.'),
('DB_ENGINE / DB_NAME','django.db.backends.mysql / sgr_django'),('DB_USER / DB_PASSWORD','Cuenta dedicada y contraseña privada.'),
('DB_HOST / DB_PORT','127.0.0.1 / 3307 local; mysql / 3306 en Compose.'),('REDIS_URL','redis://127.0.0.1:6380/0 local.'),
('EMAIL_HOST / EMAIL_PORT','127.0.0.1 / 1025 en Mailpit; SMTP privado en producción.'),('MEDIA_ROOT','Directorio persistente privado para archivos.'),
('COOKIE_SECURE / SECURE_SSL_REDIRECT','true en producción HTTPS.')],[61*mm,113*mm])
p('Instalación local: crear entorno virtual; instalar requirements-dev.txt y bibliotecas mysqlclient del sistema; ejecutar scripts/configure_local.py; iniciar docker compose up -d mysql redis mailpit; esperar estado healthy; ejecutar migrate; cargar seed_presentacion; ejecutar check; iniciar daphne -b 127.0.0.1 -p 3000 config.asgi:application.')
p('No reutilizar contraseñas de desarrollo ni exponer MySQL/Redis/SMTP de pruebas a Internet. Las credenciales de demostración se conservan en .private/presentacion.json y no se adjuntan al informe. El comando seed_demo corresponde a la carga extensa histórica, mientras seed_presentacion prepara el caso breve de esta exposición.')

title('9.1. AWS y verificación de funcionamiento')
p('URL vigente: https://sgr-32-202-143-19.sslip.io. La instancia EC2 existente utilizaba un dominio y certificado de una IP anterior. Se respaldaron MySQL, media, configuración y certificado; se desplegó el commit 8ab66e5, se aplicaron las migraciones hasta 0017 y se recopilaron estáticos. Se actualizó el dominio permitido y se emitió un certificado Let’s Encrypt válido hasta el 13 de marzo de 2027.')
p('Procedimiento previsto: disponer de la instancia y acceso autorizado; preparar secretos privados y TLS; respaldar MySQL y media; integrar el cambio revisado a main; ejecutar deploy_ec2.sh https://dominio. El script exige main limpio, aplica migraciones, collectstatic e inicia servicios. Verificar después el commit en /api/health/.')
p('La migración 0017 crea el registro de evidencias y concede revisar_evidencia al grupo Coordinador sin restablecer otros permisos personalizados. El archivo de evidencia se guarda en el volumen media persistente, fuera de la imagen. La ruta pública /media/ continúa bloqueada.')
p('Aceptación de despliegue: acceso HTTPS válido; sesión de funcionaria y coordinador; envío de foto desde teléfono físico; decisión visible; cálculo actualizado; WebSocket entre sesiones del mismo ámbito; rechazo entre ámbitos; correo de recuperación entregado; respaldo y restauración documentados.')
p('Verificación en AWS: /api/health/ respondió HTTP 200 con el commit esperado; MySQL 8.4.13 y sus zonas horarias, Redis y SMTP Mailpit respondieron; no quedaron migraciones pendientes y check --deploy no emitió advertencias. La renovación TLS diaria está habilitada para el dominio actual. Mailpit captura correo de pruebas: no se acredita entrega a buzones externos.')

title('9.2. Evidencia del despliegue en AWS')
p('Las siguientes capturas corresponden a la URL HTTPS vigente y a la delegación Centro (demostración). La funcionaria envía el respaldo y la coordinadora lo decide desde otra sesión. Se verificaron rechazo con motivo, reenvío, aprobación de actividad y compromiso, indicador, WebSocket y aviso sin conexión.')
pic(Path('aws/capturas/04-aprobacion-web.png'),'AWS: aprobación por Daniela Soto de una evidencia sintética.',150*mm)
title('9.3. Resultados del caso desplegado')
pic(Path('aws/capturas/05-resumen.png'),'AWS: resultado de Camila Rojas, 1 actividad sobre meta 80.',150*mm)
p('La instancia es t3.small (2 vCPU y 2 GiB de RAM), con disco de 20 GiB. Es un ambiente académico; no se ha dimensionado para carga municipal. Las cuentas de demostración están activas; las contraseñas se conservan en /opt/sgr/.private/presentacion.json y no forman parte de esta entrega pública. Si la IP cambia al reiniciar el laboratorio, hay que actualizar dominio permitido, origen CSRF y certificado.')

title('10. Plan y resultados de pruebas')
p('Objetivo: comprobar acceso, integridad del registro, revisión de evidencia, efecto en resultados y experiencia móvil. Se usa MySQL y Redis reales con una base de pruebas aislada; los recorridos de navegador emplean datos ficticios.')
p('El XML de la regresión de cierre del 14 de diciembre en feature/recuperacion-roles-usuarios registra '+result+'. Duró '+f'{float(tests.get("time")):.2f}'.replace('.', ',')+' s. Las omisiones corresponden a recorridos optativos.')
table(['Prueba / grupo','Esperado','Resultado registrado'],[
('Evidencias y reglas asociadas','Carga privada, revisión, código inmutable y cálculo del tubo.','Pruebas incluidas en la suite del 14-12. Chromium a 375 px cubrió el envío de una foto grande reducida.'),
('Recuperación, roles y usuarios','Código por correo, ámbito efectivo y filtros en Excel.','Pruebas de cierre y recorrido Chromium con entrega SMTP local a Mailpit.'),
('Recorrido móvil/escritorio','Rechazo, reenvío, aprobación y resultado correcto.','6 comprobaciones aprobadas en el recorrido local del 13-12.'),
('Métricas del caso','1 actividad / meta 80 = 1,25%.','Interfaz muestra 1,3% por redondeo a un decimal.'),
('Esquema y configuración','Coherencia de migraciones y chequeo de producción.','Migraciones gestion 0018–0019 y cuentas 0008–0009. Chequeo de cierre sin cambios de esquema pendientes ni advertencias de configuración.'),
('AWS · 13-12','HTTP 200 y commit identificable.','HTTPS 200, commit 8ab66e5 y 7 comprobaciones en el recorrido registrado.'),
('GitHub Actions · 13-12','Ejecutar pipeline remoto.','La restricción administrativa de la cuenta impidió iniciar la ejecución registrada.'),
('Pruebas heredadas','Validadores Python y JavaScript.','2 unittest y 2 pruebas Node aprobadas.'),
('DEMO-09 · Daphne local','Salud, acceso móvil, manifiesto, service worker y acceso a /media/.','5 de 5 comprobaciones HTTP aprobadas el 14-12.')],[45*mm,65*mm,64*mm])
p('[PENDIENTE: ejecutar DEMO-01 a DEMO-08 y DEMO-10]. Incluyen PWA y cámara en teléfono físico, revisión y reenvío, compromiso con evidencia, cierre tardío, caso social, permisos y exportación, cuentas sintéticas, coordinación y catálogos.')
p('Casos de demostración en la bitácora',link=test_log_url+'#casos-manuales-de-la-demo')
p('El resultado de la suite se conserva en pruebas/suite-final.xml. Los recorridos del 13 de diciembre tienen sus propios archivos JSON y capturas.')

title('10.1. Hallazgos, correcciones y repetición')
table(['Hallazgo','Corrección o decisión','Comprobación posterior'],[
('No existía carga real de evidencia.','Modelo privado, formulario JPEG/PNG, vistas y pantalla móvil.','Pruebas de archivo real, falso, sobredimensionado, permisos y navegador.'),
('Verificación del delegado no correspondía al flujo exigido.','Permiso del coordinador, rechazo con motivo y separación de autor/revisor.','Revisión autorizada y denegación de autorrevisión.'),
('Riesgo de aprobar un envío antiguo.','Bloqueo de fila padre y comprobación del último envío.','Envío antiguo rechazado; decisión final conservada.'),
('Prueba previa esperaba hito inmediato del caso social.','Actualizar el caso de prueba al requisito de evidencia aprobada.','Primero fecha_visita es nula; después de aprobación aparece la fecha.'),
('Prueba de descarga cerraba conexión dentro de una transacción artificial.','Ejecutar el caso con transacciones reales de petición.','Descarga, cabeceras y cierre de sesión comprobados.'),
('Prueba visual esperaba 1,25%, pero la UI redondea a un decimal.','Aserción de interfaz corregida a 1,3%; fórmula conservada.','Recorrido de navegador aprobado.'),
('QA de WebSocket y arrastre fallaban.','Compartir la base Redis aislada; centrar el destino bajo la cabecera fija sin desplazamiento animado.','Repetición con eventos reales y arrastre nativo; ver XML final.'),
('URL antigua y dominio/certificado desactualizados.','Respaldar, actualizar dominio, emitir TLS y desplegar la revisión. Corregir permisos del directorio público ACME.','HTTPS y flujo en AWS aprobados; IP actual documentada.'),
('Proxy devolvía 502 tras reemplazar web.','Recrear Nginx para resolver el nuevo upstream; añadir este paso a deploy_ec2.sh.','Salud HTTP 200 y navegador funcionando.')],[46*mm,66*mm,62*mm])
p('Durante la preparación se resolvieron dependencias del entorno y espacio temporal. No se cambiaron requisitos de producción para simular las pruebas: se mantuvieron MySQL y Redis reales, y las versiones fijadas de Python/Django.')

title('11. Conclusiones y recomendaciones')
p('La versión candidata permite un recorrido trazable desde la actividad o compromiso hasta su evidencia y revisión. La autorización se aplica en el servidor; la decisión queda asociada a una persona y fecha; los indicadores usan actividades válidas, evitando contar los nuevos registros pendientes.')
p('El sistema facilita priorizar compromisos vencidos, revisar carga de trabajo y comparar avance con metas. Los resultados de la demostración son sintéticos: no se cuantifica ahorro de tiempo ni mejora de servicio sin medición en operación municipal.')
p('La versión web y el flujo PWA están operativos en AWS y se verificaron con un teléfono emulado. Quedan pendientes la aceptación académica del formato PWA y la instalación/cámara en teléfono físico. El correo está configurado con Mailpit para pruebas, sin entrega externa. No se implementó escritura sin conexión ni aplicación nativa.')
p('Recomendaciones: comprobar la URL antes de la exposición y ensayar con cuentas limitadas en dos dispositivos; aplicar políticas de retención y respaldo de evidencias; incorporar monitoreo y alertas; realizar análisis de dependencias y prueba de carga con datos sintéticos; programar una revisión de accesibilidad y seguridad externa antes del uso municipal real.')

title('12. Anexos y matriz de trazabilidad')
table(['Estado','Filas'],matrix_totals,[134*mm,40*mm])
p('Matriz canónica de trazabilidad (Markdown)',link=github_main+'docs/trazabilidad/matriz.md')
p('Matriz canónica de trazabilidad (CSV)',link=github_main+'docs/trazabilidad/matriz.csv')
table(['Necesidad','Artefacto / caso','Evidencia'],[
('R01–R02','cuentas, access, delegation · CU01','test_recuperacion_codigo, test_roles_crud, test_usuarios_listado, test_authorization.'),
('R03','models_integrado, seguimiento · CU02–CU03','test_reglas_decididas, test_historial_estados, test_tablero_dnd.'),
('R04–R05','models_evidencias, evidencias, views_evidencias · CU04–CU05','test_evidencias; check_evidencias; capturas 02–04.'),
('R06','integrado, views_integrado · CU06','test_salon_delegacion, test_sgr_completo; captura 05.'),
('R07','public_views, portal · CU08','test_public_consultation, test_client_readonly.'),
('R08','Dockerfile, deploy, deploy_ec2.sh · CU09','HTTPS y commit 8ab66e5 comprobados el 13-12. Capturas en aws/.'),
('R09','pwa.py, manifest y service worker','Recorrido Chromium con móvil emulado; teléfono físico pendiente.'),
('R10','Informe, presentación, diagramas y bitácora','Paquete de entrega de esta revisión.')],[26*mm,75*mm,73*mm])
p('Repositorio: https://github.com/kjsainted/sgr-municipalidad-laserena. Los diagramas detallados, capturas y fuentes editables acompañan el informe. Las referencias a pruebas son archivos reales del proyecto; su resultado efectivo se consulta en el XML de la ejecución.')
p('La exposición tiene 10 minutos estrictos y 5 minutos de preguntas independientes. El guion adjunto reparte la participación entre Keoni Vergara, Harold Concha y Claudio Romo. No se usa el tiempo de preguntas para terminar contenidos pendientes.')

def footer(c,doc):
    c.setStrokeColor(colors.HexColor('#8b1d19'));c.line(18*mm,18*mm,192*mm,18*mm)
    c.setFont('DV',7);c.setFillColor(colors.HexColor('#625252'))
    c.drawString(18*mm,13*mm,'SGR · Entrega de diciembre 2026 · Datos sintéticos · Validación local y AWS')
    c.drawRightString(192*mm,13*mm,str(doc.page))
class IndexedDoc(SimpleDocTemplate):
    def afterFlowable(self,flowable):
        if isinstance(flowable,Paragraph) and flowable.style.name=='HeadingSGR':
            self.headings[flowable.getPlainText()]=self.page

def report_document():
    document=IndexedDoc(str(OUT/'informe-final.pdf'),pagesize=(210*mm,297*mm),leftMargin=18*mm,rightMargin=18*mm,topMargin=18*mm,bottomMargin=25*mm,title='SGR · Informe final',author='Keoni Vergara, Claudio Romo y Harold Concha')
    document.headings={}
    return document
first=report_document()
first.build(copy.deepcopy(story),onFirstPage=footer,onLaterPages=footer)
for i,flowable in enumerate(story):
    heading=getattr(flowable,'_index_heading',None)
    if heading == '5. Documentación técnica y casos de uso': heading='5. Arquitectura de la solución'
    if heading == '9. Configuración, instalación y despliegue': heading='9. Configuración e instalación'
    if heading and heading in first.headings:
        story[i]=Paragraph(escape(heading)+' · página '+str(first.headings[heading]),styles['BodySGR'])
doc=SimpleDocTemplate(str(OUT/'informe-final.pdf'),pagesize=(210*mm,297*mm),leftMargin=18*mm,rightMargin=18*mm,topMargin=18*mm,bottomMargin=25*mm,title='SGR · Informe final de la versión candidata',author='Equipo SGR · Keoni Vergara, Claudio Romo y Harold Concha')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
(DOC/'informe-final.md').write_text('\n'.join(md))

slides=[
('Un registro común para seguir resultados','Keoni · 0:00–0:50', ['Atenciones y compromisos dispersos en planillas.','Dificultad para conocer responsables, plazos y cumplimiento.','SGR conecta registro, seguimiento y resultados.'],None,
'Presentar el problema municipal sin afirmar ahorros no medidos. Explicar que la información dispersa dificulta consolidar resultados y seguir compromisos.'),
('Quién usa el sistema','Keoni · 0:50–1:40',['Funcionario: registra y adjunta evidencia.','Delegado: gestiona su equipo y metas.','Coordinador: consulta la comuna y revisa evidencias.','Consultor y ciudadano: acceso de consulta autorizado.'],None,
'Distinguir cargo municipal de rol de acceso. Explicar que los permisos y la delegación se aplican en el servidor.'),
('Un caso, de principio a fin','Harold · 1:40–2:10',['Camila Rojas: funcionaria ficticia de Centro.','Meta: 80 atenciones durante el trimestre.','Actividad y compromiso con responsable y fecha.','Respaldo sintético; revisión desde otra cuenta.'],None,
'Presentar únicamente este caso. Tener listas las sesiones de funcionaria y coordinadora, la foto sintética y el registro para evitar tiempos muertos.'),
('Demostración en vivo','Harold · 2:10–6:40',['1. Abrir actividad y seguimiento.','2. Cargar evidencia desde el teléfono.','3. Revisar como coordinadora y aprobar.','4. Volver a resultados.'],DOC/'aws/capturas/04-aprobacion-web.png',
'Abrir la instancia preparada para la exposición y mostrar el código de la actividad. Cargar la foto y aprobar la evidencia de esa actividad desde la otra sesión. La captura corresponde al ensayo de AWS del 13 de diciembre. Si hay tiempo, mostrar rechazo con motivo y reenvío.'),
('Qué significa el resultado','Claudio · 6:40–8:10',['1 actividad aprobada / meta 80 = 1,25%.','La interfaz redondea a 1,3%.','El semáforo compara avance con el objetivo al día.','Permite priorizar atrasos y revisar carga del equipo.'],DOC/'aws/capturas/05-resumen.png',
'Mostrar el indicador de la actividad y explicar la fórmula con datos sintéticos. En el tubo, un compromiso nuevo de la web suma una vez si está Realizado, tiene evidencia aprobada propia o de su actividad de origen y cumple las demás reglas SGR. Los compromisos anteriores conservan su cálculo.'),
('Pruebas y evidencia','Claudio · 8:10–8:50',[result+'.','MySQL y Redis reales; navegador con sesiones separadas.','Código de recuperación, roles por alcance y Excel filtrado.','Evidencia privada, controles de acceso y autorrevisión.'],None,
'Citar la regresión de cierre con MySQL y Redis locales. Mencionar la entrega del código de recuperación en Mailpit y mostrar una comprobación de la bitácora.'),
('Estado real de la entrega','Keoni · 8:50–9:20',['PWA web instalable con carga privada y revisión.','14 de diciembre: validación local de la versión candidata.','13 de diciembre: verificación AWS del commit 8ab66e5.','Pendiente verificar instalación y cámara en teléfono físico.'],None,
'La comprobación en AWS corresponde al commit 8ab66e5. La instalación y cámara en teléfono físico, la aceptación académica de la PWA y la confirmación del despliegue final quedan pendientes.'),
('Decisiones con trazabilidad','Claudio · 9:20–10:00',['Qué se hizo, quién lo hizo y con qué respaldo.','Qué compromisos requieren atención.','Cómo avanza cada equipo respecto de sus metas.','Siguiente paso: ensayo en teléfono físico y validación con usuarios.'],None,
'Cerrar dentro de los diez minutos. Los cinco minutos de preguntas son independientes. Cada integrante debe conocer el flujo y sus límites.')]

prs=Presentation();prs.slide_width=Inches(13.333);prs.slide_height=Inches(7.5)
def textbox(slide,x,y,w,h,text,size=24,bold=False,color='302526'):
    sh=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));tf=sh.text_frame;tf.word_wrap=True
    for i,line in enumerate(text.split('\n')):
        par=tf.paragraphs[0] if i==0 else tf.add_paragraph();par.text=line;par.font.name='DejaVu Sans';par.font.size=Pt(size);par.font.bold=bold;par.font.color.rgb=RGBColor.from_string(color);par.space_after=Pt(16)
    return sh
script=['# Guion de exposición · 10 minutos + 5 de preguntas\n','Equipo: Keoni Vergara, Harold Concha y Claudio Romo. Docente: Jorge Cortes. Sección: TIHI43-P2-C1.\n',
'Antes del ensayo, preparar sesiones independientes, una foto sintética y una actividad. Si ya fue aprobada en un ensayo, enviar otra evidencia para que vuelva a pendiente y recupere el puntaje al aprobarse. Confirmar que la PWA cumple el formato móvil esperado. La URL de AWS comprobada el 13 de diciembre fue https://sgr-32-202-143-19.sslip.io con el commit 8ab66e5. [COMPLETAR: confirmación de despliegue]\n']
for i,(heading,time,bullets,img,notes) in enumerate(slides,1):
    s=prs.slides.add_slide(prs.slide_layouts[6]);s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor.from_string('FFFAF8')
    band=s.shapes.add_shape(1,0,0,prs.slide_width,Inches(.16));band.fill.solid();band.fill.fore_color.rgb=RGBColor.from_string('8B1D19');band.line.fill.background()
    textbox(s,.65,.45,12,1,heading,30,True,'8B1D19');textbox(s,.67,1.42,12,.45,time,14,False,'806060')
    textbox(s,.65,2.15,5 if img else 11.7,4.7,'\n'.join('• '+x for x in bullets),21 if img else 25)
    if img:
        from PIL import Image as PILImage
        with PILImage.open(img) as photo:w,h=photo.size
        fac=min(6.4/w,4.7/h);s.shapes.add_picture(str(img),Inches(6.2+(6.4-w*fac)/2),Inches(2),width=Inches(w*fac),height=Inches(h*fac))
    textbox(s,.67,7.03,11,.3,'SGR · Municipalidad de La Serena · Datos sintéticos / versión candidata',10,False,'806060')
    textbox(s,12.2,7.03,.5,.3,str(i),10,False,'806060')
    s.notes_slide.notes_text_frame.text=notes
    script+=['## '+time+' · '+heading+'\n',notes+'\n']
prs.save(OUT/'presentacion.pptx')
script+=['## Preguntas para ensayar\n',
'- ¿Quién puede aprobar? El coordinador autorizado; nunca el autor ni el responsable del mismo envío.\n',
'- ¿Una foto aprobada siempre suma? No. También deben cumplirse las reglas SGR del solicitante, teléfono, acción, cargo e ítem.\n',
'- ¿La PWA funciona sin Internet? Informa la desconexión; no guarda ni sincroniza operaciones fuera de línea.\n',
'- ¿Cómo protegen otras delegaciones? Consultas acotadas y autorización en cada vista, también en archivos y exportación.\n',
'- ¿Qué cambió con el nuevo flujo? Las actividades nuevas de la web esperan evidencia/revisión; las históricas conservan su estado.\n',
'- ¿Cuándo suma un compromiso del tubo? Si es nuevo y se creó desde la web, suma una vez al quedar Realizado y tener evidencia aprobada propia o de su actividad de origen, siempre que cumpla las demás reglas SGR. Los compromisos anteriores conservan su cálculo.\n',
'- ¿Qué queda por validar? Instalación y cámara en teléfono físico, aceptación del formato PWA, correo externo y despliegue final. El recorrido de AWS del 13 de diciembre se hizo con 8ab66e5.\n']
(DOC/'guion-10-minutos.md').write_text('\n'.join(script))
(OUT/'guion-10-minutos.md').write_text('\n'.join(script))
print(json.dumps({'informe':str(OUT/'informe-final.pdf'),'presentacion':str(OUT/'presentacion.pptx'),'tests':result},ensure_ascii=False))
