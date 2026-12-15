# Bitácora de validación · 13 de diciembre de 2026

Código de aplicación: `8ab66e52c0e43d5781b312fe1c08534f336a1715`.
Los resultados pertenecen a esta sesión de revisión; no se atribuyen ensayos no observados a los integrantes.

| Ejecución | Resultado observado | Corrección / repetición |
|---|---|---|
| Primera ejecución de evidencias | 18 aprobadas y 1 fallida | El cierre de FileResponse cerraba la conexión dentro de una transacción artificial de pytest. Se usaron transacciones reales de petición en ese caso. |
| Primera regresión general | 411 aprobadas, 1 fallida y 32 omitidas | La prueba anterior esperaba visita inmediata en el caso social. Se actualizó al nuevo requisito: no hay hito hasta aprobar la evidencia. Faltaba Chromium para algunas pruebas opcionales. |
| Evidencias y reglas asociadas | 28 aprobadas | Se comprobó el hito posterior a aprobación y el flujo privado. Más adelante se agregaron dos casos de evidencia; los 30 están incluidos en la suite final. |
| Navegador móvil/escritorio local | 6 comprobaciones aprobadas | El indicador usa redondeo a un decimal: 1,25% se ve como 1,3%. La aserción respeta ese formato. |
| Primera suite ampliada | 442 aprobadas y 2 fallidas | El escritor y el ASGI de pruebas usaban bases Redis distintas. El arrastre terminaba sobre la cabecera fija debido al desplazamiento animado. |
| Repetición de recorridos opcionales | Aprobados | Se compartió Redis aislado; el gesto de ratón centra origen/destino sin animación. Se mantienen WebSocket real, drag/drop nativo y todas las aserciones. |
| Suite ampliada final | **446 aprobadas, 0 fallidas, 0 errores, 0 omitidas; 344,51 s** | `pruebas/suite-final.xml` y `pruebas/suite-final.txt`. MySQL y Redis reales; esquema de prueba desechable. |
| Validadores heredados | 2 unittest + 2 pruebas Node aprobadas | Resultados en `pruebas/legacy-python.txt` y `pruebas/legacy-node.txt`. |
| Esquema/configuración local | Aprobados | `makemigrations --check --dry-run`; `check --deploy --fail-level WARNING` con configuración de producción; `collectstatic`; `verify_environment`. |
| AWS inicial | URL histórica 503; instancia con dominio y certificado de una IP anterior | Se identificó la instancia SGR existente, se respaldaron datos y configuración y se actualizó el dominio. No se modificaron otras instancias. |
| ACME / certificado | Primera validación HTTP 403; repetición satisfactoria | Se habilitó lectura solo del directorio público ACME. Let's Encrypt emitió certificado para el dominio actual. |
| Activación AWS | 502 mientras Nginx conservaba upstream/configuración anterior | Se recreó Nginx y se repitió la comprobación. `deploy_ec2.sh` incorpora recreación del proxy y reintento ante conexión rechazada; `bash -n` aprobado. |
| AWS definitivo | **HTTPS 200, commit esperado y 7 comprobaciones aprobadas** | `pruebas/aws-health.json`, `pruebas/aws-verificacion.txt`, `aws/resultado-navegador.json` y `aws/capturas/`. |
| GitHub Actions #93 | No iniciado por restricción administrativa de la cuenta | No produjo pasos ni logs. No se declara CI remoto aprobado; la ejecución local y AWS están documentadas aparte. |
| Dispositivo físico, carga, CVE y pentest externo | **No ejecutados** | La emulación no sustituye instalación/cámara reales ni acredita capacidad para uso municipal. |

El navegador automatizado del entorno necesita confiar en su proxy TLS. Para este recorrido se fijó la clave
pública específica del proxy, sin desactivar indiscriminadamente la validación de certificados. HTTPS se
verificó también con curl en el servidor AWS y el certificado servido es de Let's Encrypt. No se confunde
la autoridad del proxy de pruebas con el certificado de producción.

El flujo AWS solo escribió en la delegación `Centro (demostración)` con cuentas y fotografías sintéticas.
Se usaron sesiones separadas para responsable y coordinadora. SMTP corresponde a Mailpit: se verificó su
conexión, pero no entrega de correo a destinatarios externos.

## Repetición local

```bash
python -m playwright install chromium
SGR_RUN_FULL_QA=1 SGR_RUN_REALTIME_QA=1 SGR_RUN_FORM_HELP_QA=1 \
  python -m pytest tests_django -q --junitxml=resultado.xml
python -m unittest discover -s tests -p 'test_*.py'
node --test tests/test_*.cjs
python manage.py seed_presentacion
python tests_browser/check_evidencias.py
```

Las variables de conexión de pruebas deben apuntar a MySQL/Redis locales o dedicados a QA.
El script de evidencias del repositorio rechaza hosts de producción para evitar escrituras accidentales.

<a id="ejecucion-local-del-14-de-diciembre-de-2026"></a>
## Ejecución local del 14 de diciembre de 2026

Rama `docs/trazabilidad-final`. Código probado `62f1d77ec8164d89b86249d17551b546669058f1` de `feature/evidencias-cierre`. MySQL local en 3307, Redis local en 6380, Python 3.14.7 y Django 5.2.19. La suite usó el esquema desechable configurado para pytest. La ejecución ampliada histórica de 446 aprobadas se conserva en Git, revisión documental `b0dafe3`. Los archivos de resultado en esta rama corresponden al 14 de diciembre.

| Comando | Resultado observado |
| --- | --- |
| `git merge-base --is-ancestor 5c7e0e0 HEAD && test -f gestion/migrations/0017_evidencias_privadas.py` | Código 0. |
| `nc -z 127.0.0.1 3307 && nc -z 127.0.0.1 6380` | Ambos puertos disponibles. |
| `.venv/bin/python -m pytest -p no:cacheprovider --collect-only -q` | 456 pruebas recolectadas. |
| `.venv/bin/python -m pytest -q -p no:cacheprovider --junitxml=docs/entrega-final/pruebas/suite-final.xml` | **448 aprobadas, 0 fallidas, 0 errores, 8 omitidas en 208,20 s.** La evidencia de esta corrida histórica se conserva en el commit documental `fabd7e8`. |
| `.venv/bin/python -m unittest discover -s tests -p 'test_*.py'` | 2 de 2 aprobadas en validación de RUT. |
| `node --test tests/test_*.cjs` | 2 de 2 aprobadas en validación de RUT. |
| `.venv/bin/python manage.py check` | 0 problemas. |
| `DJANGO_DEBUG=false COOKIE_SECURE=true SECURE_SSL_REDIRECT=true .venv/bin/python manage.py check --deploy --fail-level WARNING` | 0 advertencias y 0 errores. |
| `DJANGO_ALLOWED_HOSTS=127.0.0.1 DJANGO_DEBUG=false COOKIE_SECURE=true SECURE_SSL_REDIRECT=false .venv/bin/daphne -b 127.0.0.1 -p 49518 config.asgi:application` | 5 comprobaciones HTTP aprobadas en loopback. Véase [DEMO-09](#demo-09). |

Las ocho omisiones fueron optativas por configuración: seis de QA de navegador (`SGR_RUN_FULL_QA`), una de tiempo real ASGI (`SGR_RUN_REALTIME_QA`) y una de ayuda visual (`SGR_RUN_FORM_HELP_QA`). Sí corrieron las pruebas de evidencia en Chromium a 375 px, incluido el envío de una foto grande redimensionada. Las comprobaciones de concurrencia de la suite ejercitan operaciones puntuales. Estrés, latencia bajo carga, prueba en teléfono físico y verificación actual de AWS quedaron **no ejecutados**. El respaldo del 13 de diciembre identifica el commit `8ab66e5`. La verificación del despliegue de la revisión de cierre está pendiente. [Verificación AWS del 13-12](pruebas/aws-verificacion.txt).

### Regresión por archivo y requisito de la base documental

Los IDs identifican el área que cada archivo ayuda a verificar. Los nodos que respaldan el estado vigente figuran en la [matriz](../trazabilidad/matriz.md). Las cifras de esta tabla corresponden a la corrida conservada en `fabd7e8`. Los archivos de pruebas del paquete se actualizan con la corrida de cierre del encargo 4.

| Archivo | Aprobadas | Fallidas / errores | Omitidas | Requisitos relacionados |
| --- | ---: | ---: | ---: | --- |
| [test_accounts.py](../../tests_django/test_accounts.py) | 18 | 0 / 0 | 0 | HU-26, RF-002, RNF-004, RNF-009, RNF-014, SIN-ID-3-10, SIN-ID-3-11, SIN-ID-3-5, SIN-ID-3-6, SIN-ID-3-7, SIN-ID-3-79, SIN-ID-3-8, SIN-ID-3-80, SIN-ID-3-87 |
| [test_authorization.py](../../tests_django/test_authorization.py) | 3 | 0 / 0 | 0 | RNF-004 |
| [test_ayudas_formularios.py](../../tests_django/test_ayudas_formularios.py) | 3 | 0 / 0 | 1 | RNF-011, RNF-012 |
| [test_browser_scripts_integrados.py](../../tests_django/test_browser_scripts_integrados.py) | 3 | 0 / 0 | 0 | RNF-011, RNF-013, SIN-ID-UE6-5 |
| [test_cambio_correo.py](../../tests_django/test_cambio_correo.py) | 14 | 0 / 0 | 0 | RNF-004, RNF-009, SIN-ID-3-11 |
| [test_cartas.py](../../tests_django/test_cartas.py) | 16 | 0 / 0 | 0 | RF-018, RF-019, RF-032, RF-033 |
| [test_casos_sociales.py](../../tests_django/test_casos_sociales.py) | 16 | 0 / 0 | 0 | CA-04, HU-03, RF-015, RF-032, RN-012 |
| [test_client_readonly.py](../../tests_django/test_client_readonly.py) | 11 | 0 / 0 | 0 | RNF-004, RNF-005, CA-07 |
| [test_codes.py](../../tests_django/test_codes.py) | 5 | 0 / 0 | 0 | CA-08, HU-23, RF-034, RNF-003, SIN-ID-3-86 |
| [test_concurrency.py](../../tests_django/test_concurrency.py) | 2 | 0 / 0 | 0 | CA-08, RF-034, RNF-003 |
| [test_configuration.py](../../tests_django/test_configuration.py) | 3 | 0 / 0 | 0 | RNF-006, SIN-ID-UE5-3 |
| [test_crud.py](../../tests_django/test_crud.py) | 21 | 0 / 0 | 0 | CA-07, HU-20, HU-26, HU-27, HU-29, RF-004, RF-032, RF-033, RNF-005, RNF-007, RNF-011, SIN-ID-3-12, SIN-ID-3-15, SIN-ID-3-80, SIN-ID-3-81, SIN-ID-3-82, SIN-ID-3-84, SIN-ID-UE5-3 |
| [test_delegation_roles.py](../../tests_django/test_delegation_roles.py) | 18 | 0 / 0 | 0 | CA-07, RF-001, RF-002, SIN-ID-3-11, SIN-ID-3-83, SIN-ID-3-9 |
| [test_descriptions.py](../../tests_django/test_descriptions.py) | 12 | 0 / 0 | 0 | SIN-ID-3-13, SIN-ID-3-14 |
| [test_domain.py](../../tests_django/test_domain.py) | 5 | 0 / 0 | 0 | HU-27, RF-004, RN-002, RNF-007, SIN-ID-3-13, SIN-ID-3-14 |
| [test_errors.py](../../tests_django/test_errors.py) | 4 | 0 / 0 | 0 | RNF-011, SIN-ID-3-84, SIN-ID-UE5-3 |
| [test_evidencias.py](../../tests_django/test_evidencias.py) | 21 | 0 / 0 | 0 | CA-01, CA-02, CA-09, HU-01, HU-06, HU-07, HU-09, HU-11, HU-30, RF-012, RF-013, RF-014, RF-022, RF-028, RF-036, RN-003, RN-009, RN-010, RNF-005, RNF-006, RNF-008, RNF-009, RNF-013, RNF-017, SIN-ID-3-86, SIN-ID-3-87, SIN-ID-UE1-12, SIN-ID-UE1-13, SIN-ID-UE5-3, SIN-ID-UE6-5 |
| [test_evidencias_cierre.py](../../tests_django/test_evidencias_cierre.py) | 9 | 0 / 0 | 0 | HU-09, HU-10, RF-009, RF-011, RF-014, RF-020, RF-022, RN-003, RN-009, RN-010, RNF-013, RNF-017, SIN-ID-4-5, SIN-ID-UE1-12, SIN-ID-UE1-13, SIN-ID-UE6-5 |
| [test_exportacion_excel.py](../../tests_django/test_exportacion_excel.py) | 2 | 0 / 0 | 0 | HU-20, RF-033, RNF-016 |
| [test_historial_estados.py](../../tests_django/test_historial_estados.py) | 10 | 0 / 0 | 0 | CA-09, HU-13, HU-15, HU-24, HU-30, RF-018, RF-035, RF-036, RNF-008 |
| [test_host_no_permitido.py](../../tests_django/test_host_no_permitido.py) | 2 | 0 / 0 | 0 | RNF-006, SIN-ID-UE5-3 |
| [test_integrado.py](../../tests_django/test_integrado.py) | 15 | 0 / 0 | 0 | CA-08, HU-12, HU-23, RF-010, RF-016, RF-017, RF-018, RF-023, RF-024, RN-005, RNF-003, RNF-007, SIN-ID-4-2, SIN-ID-4-3, SIN-ID-4-4, SIN-ID-4-5, SIN-ID-4-7, SIN-ID-4-8, SIN-ID-4-9 |
| [test_limite_intentos.py](../../tests_django/test_limite_intentos.py) | 15 | 0 / 0 | 0 | RNF-004, SIN-ID-3-5, SIN-ID-3-6, SIN-ID-3-7, SIN-ID-3-8 |
| [test_login_destinations.py](../../tests_django/test_login_destinations.py) | 6 | 0 / 0 | 0 | SIN-ID-3-5 |
| [test_migracion_0018.py](../../tests_django/test_migracion_0018.py) | 1 | 0 / 0 | 0 | RF-014, RF-020, RN-009 |
| [test_nuevos_requisitos_browser.py](../../tests_django/test_nuevos_requisitos_browser.py) | 9 | 0 / 0 | 0 | RNF-011 |
| [test_perfil_funciones.py](../../tests_django/test_perfil_funciones.py) | 5 | 0 / 0 | 0 | RF-003 |
| [test_periodo_opciones.py](../../tests_django/test_periodo_opciones.py) | 7 | 0 / 0 | 0 | HU-04, RF-003, RF-005 |
| [test_plazos_tableros.py](../../tests_django/test_plazos_tableros.py) | 23 | 0 / 0 | 0 | CA-03, HU-02, HU-12, HU-13, HU-14, RF-019 |
| [test_portal_dates.py](../../tests_django/test_portal_dates.py) | 7 | 0 / 0 | 0 | RF-032, RNF-005, HU-29 |
| [test_provision_superadmin.py](../../tests_django/test_provision_superadmin.py) | 2 | 0 / 0 | 0 | RF-002, RNF-004 |
| [test_public_consultation.py](../../tests_django/test_public_consultation.py) | 17 | 0 / 0 | 0 | RNF-004, RNF-009, SIN-ID-UE5-3 |
| [test_qa_hallazgos.py](../../tests_django/test_qa_hallazgos.py) | 5 | 0 / 0 | 0 | HU-02, RF-017 |
| [test_qa_navegador.py](../../tests_django/test_qa_navegador.py) | 0 | 0 / 0 | 6 | RF-016, RF-018, RF-033, RNF-013, SIN-ID-3-15 |
| [test_realtime.py](../../tests_django/test_realtime.py) | 5 | 0 / 0 | 0 | RF-034, RNF-005, HU-23 |
| [test_realtime_modulos.py](../../tests_django/test_realtime_modulos.py) | 17 | 0 / 0 | 0 | CA-01, HU-18, HU-23 |
| [test_realtime_navegador.py](../../tests_django/test_realtime_navegador.py) | 0 | 0 / 0 | 1 | CA-01, HU-18, RNF-013 |
| [test_reglas_decididas.py](../../tests_django/test_reglas_decididas.py) | 9 | 0 / 0 | 0 | HU-01, HU-03, HU-04, HU-05, HU-07, RF-006, RF-007, RF-008, RF-009, RF-010, RF-015, RF-023, RF-024, RN-004, RN-005, RN-011, RN-012, RNF-015, SIN-ID-4-1, SIN-ID-4-2, SIN-ID-4-4 |
| [test_resumenes_compactos.py](../../tests_django/test_resumenes_compactos.py) | 2 | 0 / 0 | 0 | RF-019, RF-021, RNF-011 |
| [test_resumenes_visual.py](../../tests_django/test_resumenes_visual.py) | 1 | 0 / 0 | 0 | RNF-013 |
| [test_rut_funcionario.py](../../tests_django/test_rut_funcionario.py) | 7 | 0 / 0 | 0 | RF-002, RF-010, SIN-ID-4-1 |
| [test_salon_delegacion.py](../../tests_django/test_salon_delegacion.py) | 14 | 0 / 0 | 0 | CA-06, HU-06, HU-08, HU-18, RF-008, RF-028, RF-029, RF-030, RF-031, SIN-ID-4-10 |
| [test_seed.py](../../tests_django/test_seed.py) | 2 | 0 / 0 | 0 | SIN-ID-UE2-3, SIN-ID-UE2-4, SIN-ID-UE6-3 |
| [test_sgr_completo.py](../../tests_django/test_sgr_completo.py) | 8 | 0 / 0 | 0 | CA-05, HU-16, HU-17, HU-21, RF-007, RF-023, RF-025, RF-026, RF-027, RN-002, RN-003, RN-004, RN-005, RN-006, RN-007, RN-008, RN-011, RNF-014, SIN-ID-4-7, SIN-ID-4-8, SIN-ID-4-9 |
| [test_tablero_cartas.py](../../tests_django/test_tablero_cartas.py) | 17 | 0 / 0 | 0 | RF-018, RF-019, RF-021 |
| [test_tablero_dnd.py](../../tests_django/test_tablero_dnd.py) | 26 | 0 / 0 | 0 | RNF-012, SIN-ID-3-84 |
| [test_textos_largos.py](../../tests_django/test_textos_largos.py) | 4 | 0 / 0 | 0 | RNF-011, RNF-013 |
| [test_tiempo_real_integracion.py](../../tests_django/test_tiempo_real_integracion.py) | 9 | 0 / 0 | 0 | CA-01, RF-022, HU-18 |
| [test_tubo_datos_obligatorios.py](../../tests_django/test_tubo_datos_obligatorios.py) | 6 | 0 / 0 | 0 | SIN-ID-4-1, SIN-ID-4-2 |
| [test_tubo_matriz.py](../../tests_django/test_tubo_matriz.py) | 2 | 0 / 0 | 0 | RF-021 |
| [test_usability.py](../../tests_django/test_usability.py) | 5 | 0 / 0 | 0 | RNF-011, RF-010, SIN-ID-3-15 |
| [test_usuario_detalle.py](../../tests_django/test_usuario_detalle.py) | 4 | 0 / 0 | 0 | RF-002, RF-008, RNF-005 |

### Estado funcional del backend

- **Operativo en la regresión local**. Inicio de sesión, recuperación por código, CRUD de Roles, listado y exportación de Usuarios, permisos por delegación, registro de atenciones, seguimiento de tubo y cartas, evidencias privadas y resultados SGR.
- **Simulación o emulación**. Datos sintéticos en MySQL y Redis locales. La suite prueba la indisponibilidad del correo y el envío en memoria. El recorrido adicional recibe el código en Mailpit y comprueba las pantallas en Chromium, con instalación y cámara en teléfono físico pendientes.
- **Pendiente**. Entrega de correo a un buzón externo después del despliegue, cierre y versionado de períodos, auditoría general, umbrales configurables, alertas y prueba de estrés. [Estado y evidencia por requisito](../trazabilidad/matriz.md).

### Casos manuales de la demo

Usar una instancia local con las migraciones de `62f1d77` y datos sintéticos. `.venv/bin/python manage.py seed_presentacion` prepara el caso local de presentación. Las pruebas automáticas relacionadas son referencias de cobertura y cada resultado humano se registra en su propio caso.

<a id="demo-01"></a>
#### DEMO-01 · Instalar la PWA y adjuntar una foto a una actividad

- **Requisito** RF-009, RF-011, RF-012, RF-014, CA-01, SIN-ID-UE1-12, SIN-ID-UE6-5.
- **Módulo** Actividades, /movil/, Evidencias y Resultados SGR.
- **Precondiciones** Funcionario y Coordinador sintéticos, teléfono con cámara, mismo ámbito y meta de 80 para el ítem. Foto sintética superior a 3 MB sin información personal.
- **Pasos** 1. Instalar la PWA desde /movil/ en el teléfono. 2. Registrar una actividad realizada con contacto sintético, anotar su código y consultar el avance. 3. Capturar la foto y enviarla. 4. Aprobar desde otra sesión como Coordinador. 5. Volver a Resultados y refrescar.
- **Esperado** Código único. Foto enviada sin HTTP 413. Mientras está pendiente, la actividad aporta cero; al aprobarla, la cantidad aumenta en uno. Con meta efectiva de 80 y avance inicial cero, el resultado del ítem es 1,25 % y se presenta como 1,3 %.
- **Obtenido** por ejecutar (humano)
- **Estado** Pendiente.
- **Evidencia** Adjuntar capturas sintéticas de instalación, envío, revisión y resultado. Cobertura emulada en [test_evidencias_cierre.py](../../tests_django/test_evidencias_cierre.py).
- **Responsable** Equipo de demo, roles Funcionario y Coordinador.
- **Fecha** 15-12-2026, prevista.

<a id="demo-02"></a>
#### DEMO-02 · Rechazar, reenviar y aprobar

- **Requisito** RF-013, RF-014, CA-02, HU-11.
- **Módulo** Cola de revisión de evidencias.
- **Precondiciones** Actividad nueva puntuable con evidencia pendiente y dos sesiones del mismo ámbito con roles Funcionario y Coordinador.
- **Pasos** 1. Intentar rechazar sin motivo. 2. Rechazar con una observación sintética. 3. Revisar motivo y puntaje como Funcionario. 4. Enviar una foto corregida. 5. Aprobar el nuevo envío y abrir el historial.
- **Esperado** Se exige motivo; el rechazo conserva actor y fecha y el ítem no suma. Cada reenvío conserva su antecedente, la decisión original es inmutable y la nueva aprobación habilita el aporte.
- **Obtenido** por ejecutar (humano)
- **Estado** Pendiente.
- **Evidencia** Adjuntar captura del historial y puntaje. Automatización en [test_evidencias.py](../../tests_django/test_evidencias.py).
- **Responsable** Equipo de demo, roles Funcionario y Coordinador.
- **Fecha** 15-12-2026, prevista.

<a id="demo-03"></a>
#### DEMO-03 · Cerrar y validar un compromiso del tubo

- **Requisito** RF-014, RF-016, RF-018, RF-020, SIN-ID-UE1-12, SIN-ID-UE1-13.
- **Módulo** Tubo de trabajo, /movil/ y Resultados SGR.
- **Precondiciones** Migración 0018 aplicada, cuentas sintéticas y meta del tipo Soluciones al ingreso al tubo.
- **Pasos** 1. Crear en la web un compromiso con nombre y teléfono sintéticos; registrar tasa y numerador. 2. Avanzarlo por los estados permitidos hasta Realizado. 3. Adjuntar evidencia desde /movil/. 4. Aprobar como Coordinador. 5. Consultar el indicador individual y SALON, volver a refrescar.
- **Esperado** El compromiso ingresa al denominador desde el alta. Realizarlo sin aprobación mantiene el numerador. Una aprobación válida lo aumenta una vez. Se conserva historial con autor, fecha y observación.
- **Obtenido** por ejecutar (humano)
- **Estado** Pendiente.
- **Evidencia** Adjuntar historial y resultados inicial/final. Cobertura automática en [test_evidencias_cierre.py](../../tests_django/test_evidencias_cierre.py).
- **Responsable** Equipo de demo, roles Funcionario y Coordinador.
- **Fecha** 15-12-2026, prevista.

<a id="demo-04"></a>
#### DEMO-04 · Mostrar vencimiento y cierre tardío

- **Requisito** RF-018, RF-019, CA-03, HU-14.
- **Módulo** Tableros de tubo y cartas.
- **Precondiciones** Registros sintéticos con fecha comprometida pasada, una próxima y una vigente para el mismo ámbito.
- **Pasos** 1. Abrir ambos tableros. 2. Comparar tarjetas y resumen de vencidos. 3. Cerrar el registro vencido con una observación. 4. Revisar su historial.
- **Esperado** El vencido se distingue en tarjeta y resumen. El cierre tardío preserva su condición y la observación. La alerta de CA-03 queda pendiente de implementación.
- **Obtenido** por ejecutar (humano)
- **Estado** Pendiente.
- **Evidencia** Adjuntar tarjetas antes y después y vista de historial. Automatización en [test_plazos_tableros.py](../../tests_django/test_plazos_tableros.py).
- **Responsable** Equipo de demo, rol Delegado Municipal.
- **Fecha** 15-12-2026, prevista.

<a id="demo-05"></a>
#### DEMO-05 · Consultar los tres hitos de un caso social

- **Requisito** RF-015, RN-012, CA-04, HU-03.
- **Módulo** Casos sociales y Actividades.
- **Precondiciones** Gestor social, Coordinador y persona usuaria sintéticos. Caso con visita programada.
- **Pasos** 1. Vincular visita, entrega de informe y entrega de beneficio al caso. 2. Adjuntar y aprobar evidencia por actividad. 3. Abrir el detalle del caso y revisar fechas y plazos.
- **Esperado** Una sola ficha contiene la identidad y los tres hitos. Cada hito aparece al validar su gestión, con su fecha y resultado de plazo.
- **Obtenido** por ejecutar (humano)
- **Estado** Pendiente.
- **Evidencia** Adjuntar captura de ficha y plazos sintéticos. Automatización en [test_casos_sociales.py](../../tests_django/test_casos_sociales.py) y [test_reglas_decididas.py](../../tests_django/test_reglas_decididas.py).
- **Responsable** Equipo de demo, roles Gestor Social y Coordinador.
- **Fecha** 15-12-2026, prevista.

<a id="demo-06"></a>
#### DEMO-06 · Comprobar roles, delegación y exportación

- **Requisito** RNF-005, RF-032, RF-033, CA-07, SIN-ID-3-82.
- **Módulo** Atenciones, contexto de delegación y Excel.
- **Precondiciones** Dos delegaciones y registros sintéticos; Funcionario y Consultor limitados al primer ámbito.
- **Pasos** 1. Verificar que las cuentas acceden solo al ámbito asignado. 2. Consultar desde la cuenta limitada el detalle sintético del otro ámbito preparado para la prueba. 3. Filtrar atenciones locales por responsable y fecha. 4. Exportar y comparar filas con el listado.
- **Esperado** El detalle ajeno responde 404 y el Consultor queda en lectura. El Excel mantiene ámbito, fechas, filtros y encabezados. Las filas coinciden con el listado filtrado, incluida la parte que queda en otras páginas.
- **Obtenido** por ejecutar (humano)
- **Estado** Pendiente.
- **Evidencia** Adjuntar captura del 404 y planilla con filas sintéticas. Automatización en [test_crud.py](../../tests_django/test_crud.py) y [test_exportacion_excel.py](../../tests_django/test_exportacion_excel.py).
- **Responsable** Equipo de demo, roles Funcionario y Consultor.
- **Fecha** 15-12-2026, prevista.

<a id="demo-07"></a>
#### DEMO-07 · Validar cuentas y conjunto sintético de presentación

- **Requisito** SIN-ID-UE2-3, SIN-ID-UE2-4, SIN-ID-UE6-3, SIN-ID-UE6-4.
- **Módulo** Cuentas de demostración y datos de presentación.
- **Precondiciones** Datos de presentación preparados por la persona responsable; cuenta funcional disponible para cada rol del guion.
- **Pasos** 1. Ingresar con cada cuenta de la demo local. 2. Cotejar roles, alcance, datos visibles, objetivos, descripciones y archivos. 3. Registrar los recorridos disponibles y la conformidad de los datos sintéticos.
- **Esperado** Todas las cuentas de presentación entran con su rol y la demo muestra exclusivamente ejemplos sintéticos. El responsable revisa el efecto de `seed_demo --update-names` sobre las cuentas de revisión antes de exponer.
- **Obtenido** por ejecutar (humano)
- **Estado** Pendiente.
- **Evidencia** Registrar conformidad por rol sin transcribir credenciales. [Comando de presentación](../../gestion/management/commands/seed_presentacion.py) · [Pruebas de seed](../../tests_django/test_seed.py).
- **Responsable** Responsable humano de la demo y de las cuentas.
- **Fecha** 15-12-2026, prevista.

<a id="demo-08"></a>
#### DEMO-08 · Distinguir coordinación y acción realizada

- **Requisito** SIN-ID-4-5, RF-014, RN-003.
- **Módulo** Actividades y Resultados SGR.
- **Precondiciones** Dos actividades sintéticas del mismo ítem y con datos completos, una de coordinación y otra de realización.
- **Pasos** 1. Desmarcar «La acción fue realizada» en la preparatoria. 2. Marcar tal acción en la realizada. 3. Enviar y aprobar la evidencia de ambas. 4. Revisar el detalle y avance del ítem.
- **Esperado** La coordinación queda en historial con motivo de exclusión. Solo la actividad realizada agrega una unidad al avance.
- **Obtenido** por ejecutar (humano)
- **Estado** Pendiente.
- **Evidencia** Adjuntar detalle de los dos resultados. Automatización de elegibilidad en [test_integrado.py](../../tests_django/test_integrado.py).
- **Responsable** Equipo de demo, roles Funcionario y Coordinador.
- **Fecha** 15-12-2026, prevista.

<a id="demo-09"></a>
#### DEMO-09 · Comprobación HTTP de la entrada móvil en Daphne local

- **Requisito** RNF-005, SIN-ID-UE5-3, SIN-ID-UE6-5.
- **Módulo** Salud, inicio móvil y servicio de archivos.
- **Precondiciones** Daphne ejecutándose en `127.0.0.1:49518` con la configuración indicada arriba. Se desactivó la redirección HTTPS solo para estas consultas de loopback.
- **Pasos** Consultar por GET `/api/health/`, `/movil/`, `/manifest.webmanifest`, `/service-worker.js` y `/media/sgr-verificacion-local.png`, como visitante anónimo.
- **Esperado** Salud 200 con cabeceras de protección; móvil redirige a inicio de sesión; manifiesto y service worker responden con configuración instalable; ruta de archivo responde 404.
- **Obtenido** Salud 200 con estado `ok`, `X-Content-Type-Options: nosniff` y `X-Frame-Options: DENY`. Móvil 302 hacia ingreso. Manifiesto 200 con inicio /movil/ y `standalone`. Service worker 200 con `Cache-Control: no-cache`. Ruta /media/ 404.
- **Estado** Aprobado, 5 de 5 comprobaciones locales.
- **Evidencia** Respuestas observadas registradas arriba. [Rutas](../../gestion/urls.py) · [Configuración PWA](../../gestion/pwa.py).
- **Responsable** Codex, ejecución del encargo 2.
- **Fecha** 14-12-2026.

<a id="demo-10"></a>
#### DEMO-10 · Comprobar delegaciones y catálogos

- **Requisito** RF-001, RF-004, SIN-ID-3-9, SIN-ID-3-13, SIN-ID-3-14, SIN-ID-3-80.
- **Módulo** Delegaciones, Tipo de Atención y Sub Atención.
- **Precondiciones** Cuenta administrativa sintética con atribución para crear unidades y catálogos. Atención de prueba asociada al catálogo.
- **Pasos** 1. Crear una delegación sintética y elegirla en el selector. 2. Crear un tipo y subtipo vinculados y usarlos en una atención. 3. Intentar archivar el catálogo aún referenciado. 4. Editar y desactivar la nueva delegación. 5. Comprobar el selector y la relación histórica.
- **Esperado** Se guardan códigos únicos; los filtros y asignaciones ofrecen la nueva delegación activa; el archivo de catálogo referenciado se bloquea; el selector excluye la delegación inactiva y las relaciones existentes se conservan.
- **Obtenido** por ejecutar (humano)
- **Estado** Pendiente.
- **Evidencia** Adjuntar capturas del selector y de la validación de dependencias. [Vistas de Gestión](../../gestion/views.py) · [Pruebas de CRUD](../../tests_django/test_crud.py).
- **Responsable** Equipo de demo, administración técnica.
- **Fecha** 15-12-2026, prevista.

### OWASP Top 10 (2021)

| Categoría | Control observado | Comprobación del 14-12-2026 | Resultado y alcance |
| --- | --- | --- | --- |
| A01 · Control de acceso roto | Permisos por operación y ámbito, separación autor/revisor, protección CSRF y descargas privadas. [access.py](../../gestion/access.py#L14) · [views_evidencias.py](../../gestion/views_evidencias.py#L73) | `test_crud.py::test_other_scope_objects_hidden_everywhere` (variantes), `test_crud.py::test_csrf_is_required_for_mutation`, `test_evidencias.py::test_no_autorrevision_incluso_con_permiso` y [DEMO-09](#demo-09). | Aprobadas. Objetos ajenos ocultos, POST sin CSRF rechazado y autorrevisión denegada. /movil/ anónimo redirige a ingreso. |
| A02 · Fallos criptográficos | Cookies HttpOnly, Secure y SameSite configuradas, HSTS y TLS 1.2/1.3 en Nginx. [settings.py](../../config/settings.py#L126) · [nginx.conf](../../deploy/nginx.conf#L14) | `check --deploy --fail-level WARNING` con DEBUG desactivado, cookies seguras y redirección HTTPS activada. `test_evidencias.py::test_archivo_privado_sesion_y_cabeceras`. | Aprobado el chequeo de configuración y la entrega privada. TLS operativo y cifrado en reposo no evaluados en esta sesión. |
| A03 · Inyección | Escape en plantillas y escritura de valores de usuario como texto en XLSX. [evidencia_detalle.html](../../templates/gestion/evidencia_detalle.html) · [exportacion.py](../../gestion/exportacion.py#L127) | `test_evidencias.py::test_nombres_aleatorios_y_escape_xss` y `test_crud.py::test_excel_preserves_user_input_as_text_instead_of_executable_formula`. | Aprobadas. Se observó texto escapado y tipo de celda texto. Inyección SQL activa no evaluada. |
| A04 · Diseño inseguro | Bloqueo de destino y evidencia durante la revisión; decisión única y solo sobre el último envío. [evidencias.py](../../gestion/evidencias.py#L62) | `test_evidencias.py::test_no_autorrevision_incluso_con_permiso`, `test_evidencias.py::test_no_se_puede_aprobar_envio_antiguo` y `test_evidencias.py::test_rechazo_motivo_reenvio_y_decision_inmutable`. | Aprobadas. El sistema deniega autorrevisión, revisión obsoleta y reescritura de decisiones. |
| A05 · Configuración de seguridad incorrecta | Hosts permitidos, middleware de seguridad, límites de carga, `nosniff`, `DENY` y bloqueo de /media/ en Nginx. [settings.py](../../config/settings.py#L25) · [nginx.conf](../../deploy/nginx.conf#L19) | `check --deploy`, [test_configuration.py](../../tests_django/test_configuration.py), [test_host_no_permitido.py](../../tests_django/test_host_no_permitido.py) y [DEMO-09](#demo-09). | Aprobadas. Daphne local mostró cabeceras esperadas y 404 para /media/. El bloqueo de Nginx se revisó en código. |
| A06 · Componentes vulnerables y obsoletos | Versiones fijadas de dependencias Python. [requirements.txt](../../requirements.txt) · [Dockerfile](../../Dockerfile#L5) | Revisión de declaraciones y consulta local mediante `importlib.metadata.version` para Django, Channels, Daphne, mysqlclient, redis, Pillow y openpyxl. | Las siete versiones instaladas consultadas coinciden con las fijadas. CVE y vigencia de versiones no evaluadas. |
| A07 · Fallos de identificación y autenticación | Sesión individual, respuesta neutra y código de seis dígitos guardado como hash con clave. Límites por cuenta e IP en Redis. [recuperacion.py](../../cuentas/recuperacion.py) | [test_limite_intentos.py](../../tests_django/test_limite_intentos.py) y [test_recuperacion_codigo.py](../../tests_django/test_recuperacion_codigo.py). | Aprobadas. El código se consume al verificarlo y expira a los 10 minutos. La regresión conserva el ingreso cuando Redis no responde. MFA y entrega de correo externo pendientes de evaluación. |
| A08 · Fallos de integridad de software y datos | Decodificación y recodificación de fotos, verificación de formato y tamaño, validación de permiso en servidor y guardado atómico. [forms.py](../../cuentas/forms.py#L27) · [evidencias.py](../../gestion/evidencias.py#L37) | `test_evidencias.py::test_archivo_falso_o_grande_rechazado`, `test_evidencias.py::test_no_hay_archivo_despues_de_fallar_guardado` y `test_evidencias.py::test_otra_persona_no_adjunta_y_delegado_no_salta_revision`. | Aprobadas. Archivos no válidos rechazados, guardado fallido limpia archivo y se revalida autorización. Cadena de suministro firmada no evaluada. |
| A09 · Fallos de registro y monitoreo | Persistencia de autor, fecha, observación y estado en revisiones y transiciones. [models_evidencias.py](../../gestion/models_evidencias.py#L16) · [seguimiento.py](../../gestion/seguimiento.py#L44) | `test_historial_estados.py::test_transicion_de_tablero_conserva_historial_visible_sin_duplicar_reintento` (tubo y cartas) y `test_evidencias.py::test_rechazo_motivo_reenvio_y_decision_inmutable`. | Aprobadas. Historial de negocio trazable; auditoría general, alertas y monitoreo centralizado no evaluados. |
| A10 · Falsificación de solicitudes del lado del servidor (SSRF) | La carga de evidencias recibe archivos multipart, los almacena localmente y sirve mediante una vista privada. [views_evidencias.py](../../gestion/views_evidencias.py#L59) · [evidencias.py](../../gestion/evidencias.py#L13) | Revisión del recorrido de recepción y persistencia. Prueba SSRF activa no ejecutada. | En este recorrido se observó entrada de archivo, sin descarga de una URL indicada por el usuario. SSRF en el conjunto de la aplicación no evaluada. |

## Cierre del encargo 4 · 14 de diciembre de 2026

Rama `feature/recuperacion-roles-usuarios`. Código probado `06c6372` (Usuarios, Roles, recuperación por código, ajuste de las pruebas del rol Cliente y lectura de catálogos para el Delegado). MySQL local en 3307, Redis local en 6380, Python 3.14.7 y Django 5.2.19.

| Comando | Resultado observado |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider --collect-only -q` | 478 pruebas recolectadas. |
| `.venv/bin/python -m pytest -q -p no:cacheprovider --junitxml=docs/entrega-final/pruebas/suite-final.xml` | **470 aprobadas, 0 fallidas, 0 errores, 8 omitidas en 254,86 s.** Evidencia histórica conservada en el commit documental `9b6a5ba`. |
| `.venv/bin/python -m unittest discover -s tests -p 'test_*.py'` | 2 de 2 aprobadas. |
| `node --test tests/test_*.cjs` | 2 de 2 aprobadas. |
| `.venv/bin/python manage.py makemigrations --check --dry-run` | Sin cambios pendientes. |
| `DJANGO_DEBUG=false COOKIE_SECURE=true SECURE_SSL_REDIRECT=true .venv/bin/python manage.py check --deploy --fail-level WARNING` | 0 problemas. |

Las ocho omisiones son las mismas optativas de la ejecución anterior. Una corrida intermedia de esta rama registró 8 fallos en `test_client_readonly.py` y `test_qa_hallazgos.py`: apuntaban al antiguo editor de permisos y a la columna de cargo del listado. Se corrigieron en `7f068ee` conservando sus comprobaciones de seguridad. `test_authorization.py`, `test_delegation_roles.py` y `test_evidencias.py` pasaron sin modificaciones.

<a id="regresion-de-cierre"></a>
## Cierre de la auditoría local · 14 de diciembre de 2026

Rama `feature/cierre-auditoria`. Código de aplicación probado `2477692`. La matriz actualizada en `94db7bb` describe el estado de los requisitos al cierre.

| Comprobación | Resultado observado |
| --- | --- |
| `.venv/bin/python -m pytest -q -p no:cacheprovider --junitxml=docs/entrega-final/pruebas/suite-final.xml` | **495 aprobadas, 0 fallidas, 0 errores y 8 omitidas, de 503 recolectadas (244,75 s).** [XML](pruebas/suite-final.xml) · [resumen](pruebas/suite-final.txt). |
| Pruebas adicionales de QA, ayuda y tiempo real | Nueve aprobadas inicialmente. Los dos casos restantes pasaron al repetirlos después de incorporar la fecha comprometida a sus datos de prueba. |
| Verificación independiente del formulario en Chromium | El campo de fecha aparece cuando se marca el ingreso al tubo y se exige para guardar. El navegador bloquea un segundo envío y vuelve a habilitar el botón al regresar a la página. |

La regresión acredita el semáforo, la configuración de metas por el Coordinador, la fecha de compromiso, el folio de confirmación, el acceso a evidencia desde Resultados y la visibilidad de los datos del equipo según permisos. Las pruebas optativas se registran aparte de la corrida general.

La verificación de AWS corresponde al commit `8ab66e5` del 13 de diciembre. Siguen pendientes la verificación del despliegue de la revisión de cierre y la prueba de instalación y cámara en un teléfono físico.

<a id="cierre-trimestral-y-dependencias-15-12-2026"></a>
## Cierre trimestral y dependencias · 15-12-2026

La validación local usó Django 5.2.20, MySQL y Redis. La migración `gestion.0020_periodos_sgr` quedó aplicada en MySQL local y se comprobó el permiso de cierre y reapertura del grupo Coordinador.

| Comprobación | Resultado observado |
| --- | --- |
| Regresión completa en MySQL y Redis | 502 aprobadas y 8 omitidas de 510 casos, sin fallas ni errores. |
| Cierre y reapertura | Cuatro pruebas aprobadas. Cubren la conservación de metas y resultados tras cambiar una meta, el bloqueo de escrituras y evidencias, el motivo y autor de la reapertura, el ámbito y la reapertura de una delegación sin funcionarios activos. |
| Navegación en Chromium a 390 px | Coordinación pudo consultar un trimestre, abrir el formulario de cierre y navegar a la lista de períodos cerrados. |
| Esquema y configuración | `manage.py check` pasó y `makemigrations --check --dry-run` confirmó que el modelo coincide con la migración. |
| Dependencias fijadas | `pip-audit -r requirements.txt` no encontró vulnerabilidades conocidas en el catálogo consultado. |

Los casos de cierre están en [test_cierre_periodos_sgr.py](../../tests_django/test_cierre_periodos_sgr.py). El lanzamiento anterior en AWS se documenta en [Entrega final](README.md#despliegue-verificado-el-14-de-diciembre).

<a id="alertas-operativas-y-comparacion-historica-15-12-2026"></a>
## Alertas operativas y comparación histórica · 15-12-2026

La migración `gestion.0021_alertas_sgr` quedó aplicada en MySQL local. La generación para la delegación sintética creó seis avisos y la repetición creó cero. Dos ciclos del comando periódico también conservaron el conjunto de avisos.

| Comprobación | Resultado observado |
| --- | --- |
| Alertas y configuración | Cuatro pruebas aprobadas. Comprueban las cuatro causas, las evidencias vigentes, ausencia justificada, destinatario, ámbito, marca de revisión y vigencia de configuración. |
| Comparación de trimestres | Dos pruebas aprobadas. Comprueban el uso de las metas, objetivos y reglas guardadas y la selección de períodos dentro de la delegación autorizada. |
| Navegación a 390 px | Chromium abrió la bandeja con avisos, la configuración y la comparación desde Resultados SGR sin desbordamiento horizontal. |
| Configuración de operación | Compose validó el servicio periódico y su imagen compartida con la aplicación. El comando completó dos ciclos contra MySQL local. |
| Regresión completa | 508 aprobadas y 8 omitidas de 516 casos, sin fallas ni errores, en 288,90 s. |

[Casos de alertas](../../tests_django/test_alertas_sgr.py) · [Casos de comparación](../../tests_django/test_historico_sgr.py)

## Respaldo y recuperación · 15-12-2026

#### DEMO-11 · Restaurar MySQL y archivos privados en un entorno aislado

- **Entorno** Docker local, MySQL 8.4, esquema real de Django y datos sintéticos. Se crearon una foto de perfil y una evidencia vinculada al tubo.
- **Pasos** Generar una copia con `deploy/respaldar_sgr.sh`, verificar sus sumas y restaurarla con `deploy/verificar_restauracion_sgr.sh`. Repetir con un archivo alterado, simular un fallo de autenticación en el origen y comprobar una copia que tiene un archivo ausente.
- **Esperado** Restaurar el esquema y verificar las dos referencias de media. El verificador debe rechazar la corrupción y los archivos ausentes. Una falla de MySQL debe dejar intacto el conjunto de copias publicadas.
- **Obtenido** Ensayo aprobado. Se restauró MySQL y se verificaron dos referencias a archivos privados en 8 s. El verificador rechazó el archivo alterado y detectó el archivo ausente. La autenticación fallida no publicó una carpeta incompleta.
- **Alcance** La periodicidad de doce horas quedó configurada en Compose. Los objetivos de recuperación para el ambiente de operación requieren validación con sus datos y su infraestructura.

<a id="rendimiento-monitoreo-y-pertinencia-15-12-2026"></a>
## Rendimiento, monitoreo y pertinencia · 15-12-2026

Se aplicó `gestion.0022_pertinencia_y_rendimiento` en MySQL local. La migración crea el historial de revisión, añade un índice por delegación y fecha y concede al Coordinador el permiso de pertinencia.

| Comprobación | Resultado observado |
| --- | --- |
| Revisión de pertinencia | Tres pruebas aprobadas. Verifican motivo y autor, ajuste del puntaje y su restitución, respaldo de la actividad vinculada al tubo, ámbito de delegación, prohibición de autorrevisión y protección del trimestre cerrado. |
| Monitoreo automático | Dos pruebas aprobadas. Verifican el conteo real en Redis, alertas por fallos simulados de MySQL y SMTP, ocupación de disco, tareas atrasadas o fallidas, antigüedad del monitor y acceso restringido del panel. |
| Imagen de despliegue en Docker local | La imagen se construyó y el monitor leyó el mismo volumen privado que la tarea de alertas y el respaldo. Comprobó MySQL 8.4, Redis y SMTP de Mailpit. Un fallo de autenticación en la base sintética activó la alerta de respaldo. Tras un respaldo correcto, las nueve mediciones quedaron en estado correcto. |
| Redis inaccesible | El monitor publicó la alerta y mostró el contador HTTP como indisponible. MySQL y SMTP siguieron reportando su estado. |
| Navegación a 390 px | Chromium abrió el panel técnico y la revisión de pertinencia con sus respectivos permisos. La cuenta de Coordinación recibió HTTP 403 al abrir el panel de monitoreo. |
| Regresión ampliada | 521 pruebas aprobadas en 480 s, incluida la prueba de rendimiento y los recorridos optativos de navegador y WebSocket. La prueba de ayudas de formulario requirió configurar `SGR_QA_OUTPUT` para guardar las capturas. Al repetir ese caso junto con las cinco pruebas de monitoreo y pertinencia, las seis aprobaron en 9,44 s. Los 522 casos quedaron aprobados entre ambas ejecuciones. |
| Esquema y configuración | Django informó cero problemas en el chequeo de despliegue y confirmó que no hay cambios de modelo pendientes de migrar. Compose y los scripts de despliegue y respaldo pasaron la validación de sintaxis. |

### Tiempos bajo carga local

Ensayo HTTP reproducible con seis sesiones autenticadas simultáneas, 1.800 atenciones, 1.800 actividades y 50 ítems sintéticos en una delegación del esquema desechable de pytest. Se midió la lectura completa de la respuesta y se incluyeron las redirecciones posteriores al registro. La prueba confirmó que los 48 registros nuevos quedaron guardados. El entorno usó MySQL y Redis locales, Django 5.2.20 y Python 3.14.7.

| Operación | Muestras | Percentil 95 | Máximo | Objetivo |
| --- | ---: | ---: | ---: | ---: |
| Registro de atención | 24 | 0,272 s | 0,275 s | 2 s |
| Registro de actividad SGR | 24 | 0,413 s | 0,438 s | 2 s |
| Consulta filtrada | 24 | 0,343 s | 0,345 s | 2 s |
| Tablero consolidado del trimestre | 24 | 0,498 s | 0,509 s | 5 s |

La prueba local cumplió los cuatro objetivos. Queda pendiente medir el entorno de producción con el volumen y la concurrencia municipal.

[Prueba de rendimiento](../../tests_django/test_rendimiento_sgr.py) · [Pruebas de monitoreo](../../tests_django/test_monitoreo_sgr.py) · [Pruebas de pertinencia](../../tests_django/test_pertinencia_sgr.py)

<a id="despliegue-aws-del-15-de-diciembre"></a>
## Despliegue en AWS · 15-12-2026

La instancia SGR de `us-east-1` publicó el commit `f47bd2afc74b078e0ccbf6d643ba959f5101264b` integrado mediante el PR 30. Se aplicaron las migraciones `0020_periodos_sgr`, `0021_alertas_sgr` y `0022_pertinencia_y_rendimiento`.

| Comprobación | Resultado observado |
| --- | --- |
| Candidato de despliegue | 16 pruebas focalizadas aprobadas en MySQL y Redis locales. Matriz de 161 filas verificada. Django y Compose aprobaron sus comprobaciones de configuración. |
| Punto de recuperación previo | Se restauró en MySQL aislado la copia previa a la actualización. Se verificaron seis referencias de archivos privados en 17 s. También se generó una copia inmediata antes de aplicar las migraciones. |
| Aplicación y servicios | `GET /api/health/` respondió HTTP 200 con la revisión esperada. Alertas SGR y respaldo automático completaron su primer ciclo. El monitoreo publicó nueve mediciones correctas y se verificaron las sumas SHA-256 del respaldo automático. |
| Acceso y funciones | Por HTTPS se comprobaron monitoreo, alertas, cierre y comparación de períodos, pertinencia, PWA y conexión WebSocket autenticada. Una sesión descartable confirmó las atribuciones de Coordinación y el rechazo HTTP 403 en el panel técnico. |
| Acceso de demostración | La clave guardada para `demo_coordinadora` no coincidió con la cuenta activa. La verificación de sus permisos se completó con la sesión de prueba descartable. |
| Integración continua | GitHub Actions devolvió un fallo administrativo antes de iniciar el trabajo por un bloqueo de facturación. El registro de GitHub quedó sin pasos ejecutados. |

La medición de latencia con carga municipal y la validación de objetivos de recuperación a escala de operación siguen pendientes. [Aplicación en AWS](https://sgr-184-193-118-61.sslip.io/) · [PR 30](https://github.com/kjsainted/sgr-municipalidad-laserena/pull/30) · [Ejecución de GitHub Actions](https://github.com/kjsainted/sgr-municipalidad-laserena/actions/runs/49482038800).

<a id="datos-de-demostracion-15-12-2026"></a>
## Corrección de los datos de demostración · 15-12-2026

Rama `docs/informe-final-y-datos-demo` (PR 31) sobre `f47bd2a`. Corrige los casos CP-26 y CP-27 del informe final.

| Hallazgo | Causa | Corrección |
| --- | --- | --- |
| `seed_demo_flujo --reiniciar` dejaba un hueco en el historial del compromiso del recorrido. | El historial sembrado podía quedar con fecha futura, y el reinicio borraba todo lo de las últimas 24 horas, incluido ese paso. | Los pasos sembrados quedan a las 10:00 y a más tardar el día anterior. El reinicio rehace completo el historial de los dos compromisos del recorrido. |
| El semáforo de la demostración no mostraba ningún funcionario en rojo. | `seed_presentacion` creaba el ítem «Atención de usuario teléfono y presencial (Apoyo administrativo)» con meta 80 y ponderador 100, y `cargar_matriz_sgr` no corrige ítems existentes. La carga usaba la meta de la matriz (240), así que Tomás quedaba en 71,6 %. Además, las actividades se cargaban una sola vez y los colores se corrían con los días. | El ítem sigue la matriz (240 y 20 %). La carga usa la meta real, trunca bajo el umbral, completa las actividades al avance del día y suma dos felicitaciones sintéticas a Camila. |

| Comprobación | Resultado observado |
| --- | --- |
| `tests_django/test_seed_demo_flujo.py` | 10 aprobadas. Incluye el historial tras reiniciar y el semáforo en los días 12, 30, 55, 80 y 90 del trimestre. |
| Barrido del semáforo, cada cuatro días entre el 7 y el 91, y el día 92 del cuarto trimestre | Verde, naranjo y rojo en todas las fechas medidas. En los primeros días del trimestre, Valeria puede quedar en verde por el redondeo de metas pequeñas. |
| Regresión completa en MySQL y Redis, sobre la rama del PR 31 | 520 aprobadas y 9 omitidas de 529 casos, sin fallas ni errores, en 286,8 s. |
| Base local tras `seed_demo_flujo --reiniciar` | Camila 105,4 % (verde), Valeria 58,9 % (naranjo) y Tomás 20,0 % (rojo). TUB-00017 conserva Ingresado → Pendiente → En proceso, sin fechas futuras. |

[Pruebas de los datos de demostración](../../tests_django/test_seed_demo_flujo.py) · [XML de la regresión](informe-fuente/pruebas/suite-2026-12-15-datos-demo.xml)

<a id="despliegue-aws-pr31-15-12-2026"></a>
## Despliegue en AWS del PR 31 · 15-12-2026

La instancia SGR de `us-east-1` publicó `a1843f8b8769b7ebc552563c44c2c47b193ffb6a` (fusión del PR 31). El despliegue no trae migraciones.

| Comprobación | Resultado observado |
| --- | --- |
| Preparación | Antes de actualizar se reprodujeron en AWS ambos síntomas: Tomás en naranjo y un paso con fecha futura en el compromiso en vivo. Las siete claves demo guardadas en el host coincidieron con sus cuentas, incluida `demo_coordinadora`. |
| Respaldo | Copia de MySQL y del volumen de archivos antes de actualizar. |
| Aplicación | Despliegue por SSM con código de salida 0. `GET /api/health/` respondió HTTP 200 con `a1843f8`. Pasaron las comprobaciones de Django y del entorno. |
| Datos de demostración | Tras `seed_demo_flujo --reiniciar`, el compromiso en vivo tiene sus dos transiciones sembradas, sin fechas futuras (CP-26). El semáforo muestra a Camila en verde, a Valeria en naranjo y a Tomás en rojo (CP-27). Se conservaron las claves vigentes. |
| Comprobación pasiva externa | Cabeceras de seguridad, HTTP → HTTPS 301, `/media/` 404, rutas privadas con 302 al ingreso y TLS 1.3. [Salida](informe-fuente/pruebas/aws-2026-12-15.txt). |

Integración continua: GitHub Actions no inició el job del PR 31 por el bloqueo de facturación de la cuenta (0 pasos). La regresión de la rama se ejecutó localmente: 520 aprobadas, 9 omitidas y 0 fallas de 529.

<a id="despliegue-aws-pr34-15-12-2026"></a>
## Despliegue en AWS del PR 34 · 15-12-2026

La instancia publicó `db8e15f5e2d906c717907b50ac1eb57bd3756730` (fusión del PR 34). El cambio afecta solo a la plantilla del monitoreo operativo: la tabla usa `records-table sgr-data-table` y el estado se muestra como insignia, «Correcto» en verde y «Alerta» en rojo. No trae migraciones ni modifica los datos de demostración. El despliegue incluyó respaldo previo y comprobaciones del entorno.

| Comprobación | Resultado observado |
| --- | --- |
| Pruebas locales | `test_monitoreo_sgr` comprueba las dos insignias. Junto con `test_qa_hallazgos` y `test_client_readonly`: 18 aprobadas. |
| Comprobación pasiva externa | `GET /api/health/` responde HTTP 200 con `db8e15f`. `/monitoreo/` sin sesión redirige (302) al ingreso. Se mantienen las cabeceras de seguridad, `/media/` 404 y TLS 1.3. [Salida](informe-fuente/pruebas/aws-2026-12-15.txt). |

<a id="evidencias-5mib-15-12-2026"></a>
## Evidencias de hasta 5 MiB · 15-12-2026

El límite de las fotos de evidencia sube de 2 a 5 MiB (PR 36). `validated_photo` recibe el límite como parámetro, así que la foto de perfil mantiene 2 MiB. El navegador solo recomprime las fotos de más de 5 MiB o con lado mayor de más de 1600 px. Nginx pasa de 3 a 6 MiB por petición, para la foto, la descripción y el formato multipart.

| Comprobación | Resultado observado |
| --- | --- |
| Foto real de unos 3,5 MiB | Aceptada y guardada con su tamaño (`test_foto_de_entre_2_y_5_mib_se_acepta`). |
| Archivo de 5 MiB + 1 o que no es imagen | Rechazado, sin evidencia creada (`test_archivo_falso_o_grande_rechazado`, CP-12). |
| Foto indecodificable de más de 5 MiB en el teléfono | Aviso visible y enfocado, sin envío al servidor. |
| Foto de perfil de 2 MiB + 1 | Sigue rechazada (`test_accounts`). |
| Regresión completa en MySQL y Redis | 521 aprobadas y 9 omitidas de 530 casos, sin fallas ni errores, en 273,9 s. |

[XML de la regresión](informe-fuente/pruebas/suite-2026-12-15-evidencias-5mib.xml)

<a id="despliegue-aws-pr36-15-12-2026"></a>
## Despliegue en AWS del PR 36 · 15-12-2026

La instancia publicó `c6210b03b69688e3426381ef343d2a007b95d9f7` (fusión del PR 36), mediante SSM y `deploy_ec2.sh`. El despliegue no trae migraciones ni modifica los datos de demostración.

| Comprobación | Resultado observado |
| --- | --- |
| Primer intento | `verify_environment` no encontró el servidor SMTP de pruebas: `mailpit` no tiene política de reinicio y quedó apagado al reiniciarse la instancia. El fallo ocurrió antes de recrear los servicios; el sitio siguió sirviendo `db8e15f`. |
| Segundo intento | Con `mailpit` iniciado, el despliegue terminó con código 0. Antes de migrar se respaldó MySQL; no había migraciones pendientes. Se conservaron las cuentas y contraseñas. |
| Límites en el servidor | `nginx -T` muestra `client_max_body_size 6m`. La aplicación reporta 5 MiB para evidencias y 2 MiB para la foto de perfil. Todos los servicios están en ejecución, `mailpit` incluido. |
| Comprobación pasiva externa | `GET /api/health/` responde HTTP 200 con `c6210b0`. `/static/sgr/evidencias.js` usa 5 MiB. Se mantienen las cabeceras de seguridad, HTTP → HTTPS 301, `/media/` 404, las rutas privadas con 302 al ingreso y TLS 1.3. [Salida](informe-fuente/pruebas/aws-2026-12-15.txt). |

Integración continua: GitHub Actions sigue bloqueado por la facturación de la cuenta. La regresión de la rama se ejecutó localmente (sección anterior).
