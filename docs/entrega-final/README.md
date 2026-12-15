# Entrega final · validación local

Versión documental del 15 de diciembre de 2026. Equipo: Keoni Vergara, Claudio Romo y Harold Concha.
Docente: Jorge Cortes. Asignatura: Proyecto Integrado. Sección: TIHI43-P2-C1.

El informe incluye la actualización validada en local el 15 de diciembre, con la [matriz vigente](../trazabilidad/matriz.md). La aplicación se desplegó posteriormente en AWS con la revisión `c6210b0` (PR 30, 31, 34 y 36). La [bitácora del despliegue](bitacora-pruebas.md#despliegue-aws-del-15-de-diciembre) documenta la restauración de la copia previa, las migraciones y las comprobaciones de la versión publicada.

## Alcance verificado

La ruta `/movil/` es una **PWA web instalable** con acceso autenticado y uso en línea.
Permite adjuntar fotografías JPEG o PNG a una actividad o un compromiso del tubo. El navegador intenta
reducir a JPEG las fotos que superan 5 MiB o 1600 px de lado mayor. Si la preparación falla, muestra
un aviso. El servidor valida el archivo de hasta 5 MiB y lo recodifica, descartando nombres originales y metadatos.
El archivo se sirve exclusivamente por una vista privada. Nginx sigue bloqueando `/media/`.

El responsable envía la evidencia. El coordinador, con `gestion.revisar_evidencia`, decide si la aprueba o
rechaza; el rechazo exige motivo. No se admite autorrevisión. Cada reenvío crea un antecedente nuevo y
solo el envío más reciente puede decidirse; una decisión ya emitida no se sobrescribe.

Las actividades nuevas registradas desde la web quedan pendientes y suman cuando se aprueba la evidencia
y se cumplen las demás reglas SGR. Cada actividad tiene un código fijo que también identifica sus descargas.
La migración conserva los estados de las actividades históricas. Al adjuntar evidencia a una actividad
histórica, esta también pasa a revisión. Las reglas de nombre, teléfono, acción realizada, cargo y meta
siguen aplicándose: aprobar una foto no garantiza puntaje si otra regla no se cumple.

En el tubo, el funcionario actualiza el estado. Un compromiso nuevo registrado desde la web puede aportar
una vez, al estar Realizado y tener una evidencia aprobada propia o de su actividad de origen, siempre que
cumpla las demás reglas. Los compromisos anteriores conservan su cálculo. El historial registra autor, fecha
y observación. La opción independiente «Solicitar corrección» queda pendiente en RF-013. Tras un rechazo
con motivo, el responsable puede reenviar el respaldo.

La PWA no guarda páginas privadas ni fotografías en caché. Sin conexión informa que no se guardó nada.
No incluye sincronización diferida, paquete APK/IPA ni publicación en tiendas. La instalación y cámara
deben comprobarse también en el teléfono físico de la exposición. Confirmar la aceptación de PWA con el docente.

## Preparación de la demostración

1. Instalar según `docs/guia-tecnica.md`, configurar `.env` privado e iniciar MySQL, Redis y SMTP de pruebas.
2. Ejecutar `python manage.py migrate` y `python manage.py seed_presentacion`.
3. Las cinco cuentas sintéticas quedan en `.private/presentacion.json`. Nunca publicar este archivo.
4. Iniciar Daphne en un puerto libre. En este entorno de revisión se utilizó el puerto 3000.
5. Ingresar con la funcionaria Camila Rojas a `/movil/`, abrir su actividad y enviar una fotografía sintética.
6. En otra sesión, ingresar con Daniela Soto (Coordinador), abrir `/movil/` y revisar el envío.
7. Rechazar con una observación; reenviar desde la funcionaria y aprobar el nuevo envío.
8. Abrir `/sgr/`, elegir a Camila Rojas y consultar el trimestre. Una actividad válida de una meta de 80
   representa 1,25%; la interfaz muestra 1,3% por su redondeo a un decimal.
9. Abrir el compromiso desde `/movil/`, mostrar el seguimiento y adjuntar/revisar también su evidencia.

El caso es idempotente y usa una delegación de demostración separada. No ejecutar scripts de navegador
contra producción: escriben sobre el caso local. Las fotos de las capturas son material sintético rotulado.

## Verificación reproducible

```bash
python -m pytest tests_django
python manage.py makemigrations --check --dry-run
DJANGO_DEBUG=false COOKIE_SECURE=true SECURE_SSL_REDIRECT=true python manage.py check --deploy --fail-level WARNING
python manage.py collectstatic --noinput
python manage.py verify_environment
python tests_browser/check_evidencias.py
```

El último script utiliza Chromium local en `/usr/bin/chromium`; `CHROMIUM_PATH` permite elegir otra ruta.
`SGR_BASE_URL` admite únicamente localhost/127.0.0.1 para impedir cambios accidentales en producción.
El [XML del 14 de diciembre](pruebas/suite-final.xml) registra **495 aprobadas, 0 fallidas, 0 errores y
8 omitidas de 503 recolectadas** y cubre la preparación de una foto grande en Chromium. La
[bitácora](bitacora-pruebas.md#regresion-de-cierre) detalla las omisiones optativas,
la regresión, OWASP y los nueve casos manuales por ejecutar. La ejecución de GitHub Actions registrada
el 13 de diciembre no se inició por una restricción administrativa de la cuenta.

## Despliegue verificado el 14 de diciembre

URL operativa: **https://sgr-184-193-118-61.sslip.io**. Instancia EC2 `i-04f043e3b409d0e45` en `us-east-1`. El endpoint `/api/health/` respondió HTTP 200 con la revisión `ed38d091bd02ebc134d4082cd5bf9a6c2ef8152d`.

Se respaldaron MySQL y el volumen de evidencias antes de aplicar las migraciones. Se verificaron MySQL, Redis, la conexión SMTP local a Mailpit y la configuración de producción. Con una cuenta de demostración se comprobó el ingreso, el panel móvil autenticado y Resultados SGR. También se verificaron el manifiesto, el service worker y la protección de `/media/`. Queda pendiente probar la instalación y la cámara desde un teléfono físico.

## Despliegue verificado el 13 de diciembre

URL comprobada: **https://sgr-32-202-143-19.sslip.io**. Ruta móvil: `/movil/`.
Código verificado en esa ejecución: `8ab66e52c0e43d5781b312fe1c08534f336a1715`.

El 13 de diciembre se respaldaron MySQL, `media/`, configuración y certificado de la instancia existente.
Se desplegó esta revisión, se aplicaron las migraciones hasta 0017, se recopilaron estáticos y se emitió
un certificado Let's Encrypt para la IP actual. Se actualizó la renovación TLS diaria y se recreó Nginx
para que resolviera la nueva dirección interna del contenedor web.

`/api/health/` respondió 200 con el commit esperado. MySQL, Redis, SMTP Mailpit, las migraciones y
`check --deploy` se verificaron en AWS. El recorrido de navegador pasó **7 comprobaciones** con las
cuentas sintéticas de la funcionaria y la coordinadora, incluida la conexión WebSocket.
El correo está capturado en Mailpit; no se acredita entrega a buzones externos.

En la revisión del 13 de diciembre se habilitaron cinco cuentas sintéticas. Sus contraseñas quedaron en `/opt/sgr/.private/presentacion.json`,
accesible solo por administración del servidor; no se incluyen en el repositorio ni en los documentos.
Los respaldos previos están en `/opt/sgr/.private/backups/final-20261213/`.

Antes de exponer: abrir la URL desde el teléfono real, instalar la PWA y probar la cámara; confirmar su
aceptación académica con el docente. La IP pública puede cambiar al detener/reiniciar el laboratorio:
si ocurre, hay que actualizar dominio, origen CSRF y certificado. Una ejecución del seed no reinicia
estados ni contraseñas; un nuevo envío de evidencia vuelve a dejar la actividad pendiente.

No revertir la migración 0017 con evidencias reales sin un plan de conservación de sus registros y archivos.

## Documentos

- [Informe final en PDF](informe-final.pdf): documentación consolidada y evidencias de los doce puntos de la pauta. [Fuentes del informe](informe-fuente/) reúne las plantillas, el generador, los diagramas y los resultados de pruebas. [Borrador anterior](informe-final.md).
- `presentacion.pptx`: ocho diapositivas con notas para una exposición de 10 minutos.
- `guion-10-minutos.md`: reparto de intervención, demostración y preparación de preguntas.
- `diagramas/`: arquitectura, requerimientos, casos de uso, clases y modelo de datos vigente.
- `capturas/`: capturas locales; `aws/capturas/`: capturas del servidor AWS. Todas usan datos sintéticos.
- `pruebas/` y `bitacora-pruebas.md`: resultados verificables y correcciones.
- `generar_entrega.py`: genera PDF, PPTX, Markdown y guion con ReportLab y python-pptx (fuentes DejaVu).
