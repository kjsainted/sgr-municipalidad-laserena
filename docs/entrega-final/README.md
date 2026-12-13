# Entrega final · versión candidata

Fecha de preparación: 13 de diciembre de 2026. Equipo: Keoni Vergara, Claudio Romo y Harold Concha.
Docente: Jorge Cortes. Asignatura: Proyecto Integrado. Sección: TIHI43-P2-C1.

## Alcance verificado

La nueva ruta `/movil/` es una **PWA (aplicación web instalable)**, con acceso autenticado y uso en línea.
Permite adjuntar fotografías JPEG/PNG de hasta 2 MiB a una actividad o a un compromiso del tubo.
La foto se decodifica completamente y se vuelve a codificar; se descartan nombres originales y metadatos.
El archivo se sirve exclusivamente por una vista privada. Nginx sigue bloqueando `/media/`.

El responsable envía la evidencia. El coordinador, con `gestion.revisar_evidencia`, decide si la aprueba o
rechaza; el rechazo exige motivo. No se admite autorrevisión. Cada reenvío crea un antecedente nuevo y
solo el envío más reciente puede decidirse; una decisión ya emitida no se sobrescribe.

Las actividades nuevas registradas desde la web quedan pendientes y no suman hasta aprobar la evidencia.
La migración conserva los estados de las actividades históricas. Al adjuntar evidencia a una actividad
histórica, esta también pasa a revisión. Las reglas de nombre, teléfono, acción realizada, cargo y meta
siguen aplicándose: aprobar una foto no garantiza puntaje si otra regla no se cumple.

En el tubo, aprobar una evidencia no cambia automáticamente el estado del compromiso: el funcionario
actualiza el seguimiento por el recorrido existente. El historial conserva autor, fecha y observación.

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
La suite ampliada se ejecutó con `SGR_RUN_FULL_QA=1 SGR_RUN_REALTIME_QA=1 SGR_RUN_FORM_HELP_QA=1`
y Chromium de Playwright instalado: **446 aprobadas, 0 fallos, 0 errores y 0 omitidas**.
GitHub Actions no pudo iniciar por una restricción administrativa de la cuenta; no se declara CI remoto aprobado.
La evidencia detallada se adjunta en el informe, archivos XML/JSON y bitácora.

## Despliegue verificado

URL vigente: **https://sgr-32-202-143-19.sslip.io**. Ruta móvil: `/movil/`.
Código en ejecución: `8ab66e52c0e43d5781b312fe1c08534f336a1715`.

El 13 de diciembre se respaldaron MySQL, `media/`, configuración y certificado de la instancia existente.
Se desplegó esta revisión, se aplicaron las migraciones hasta 0017, se recopilaron estáticos y se emitió
un certificado Let's Encrypt para la IP actual. Se actualizó la renovación TLS diaria y se recreó Nginx
para que resolviera la nueva dirección interna del contenedor web.

`/api/health/` responde 200 con el commit esperado. MySQL, Redis, SMTP Mailpit, las migraciones y
`check --deploy` se verificaron en AWS. El recorrido de navegador pasó **7 comprobaciones** con las
cuentas sintéticas de la funcionaria y la coordinadora, incluida la conexión WebSocket.
El correo está capturado en Mailpit; no se acredita entrega a buzones externos.

Las cinco cuentas están habilitadas. Sus contraseñas quedan en `/opt/sgr/.private/presentacion.json`,
accesible solo por administración del servidor; no se incluyen en el repositorio ni en los documentos.
Los respaldos previos están en `/opt/sgr/.private/backups/final-20261213/`.

Antes de exponer: abrir la URL desde el teléfono real, instalar la PWA y probar la cámara; confirmar su
aceptación académica con el docente. La IP pública puede cambiar al detener/reiniciar el laboratorio:
si ocurre, hay que actualizar dominio, origen CSRF y certificado. Una ejecución del seed no reinicia
estados ni contraseñas; un nuevo envío de evidencia vuelve a dejar la actividad pendiente.

No revertir la migración 0017 con evidencias reales sin un plan de conservación de sus registros y archivos.

## Documentos

- `informe-final.pdf` y su fuente `informe-final.md`: documentación consolidada y estado real.
- `presentacion.pptx`: ocho diapositivas con notas para una exposición de 10 minutos.
- `guion-10-minutos.md`: reparto de intervención, demostración y preparación de preguntas.
- `diagramas/`: arquitectura, requerimientos, casos de uso, clases y modelo de datos vigente.
- `capturas/`: capturas locales; `aws/capturas/`: capturas del servidor AWS. Todas usan datos sintéticos.
- `pruebas/` y `bitacora-pruebas.md`: resultados verificables y correcciones.
- `generar_entrega.py`: genera PDF, PPTX, Markdown y guion con ReportLab y python-pptx (fuentes DejaVu).
