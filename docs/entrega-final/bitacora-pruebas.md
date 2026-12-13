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
