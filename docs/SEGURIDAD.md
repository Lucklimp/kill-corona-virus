# Documentación de seguridad

Esta aplicación **no es completamente segura** ni está preparada para producción. Implementa los
controles proporcionales a su alcance académico y documenta lo que queda fuera.

## Reglas de validación (definidas en `app/reglas.py`)

| Campo | Tipo | Formato / longitud | Rango / valores | Regla de negocio |
|---|---|---|---|---|
| Código | Texto | `KCV-` + 4 dígitos ASCII (8 caracteres), se pasa a mayúsculas | — | Único (validador + restricción UNIQUE) |
| Alias | Texto | 3 a 30 caracteres; letras, dígitos, espacio, `-`, `_`; espacios colapsados | — | Sin RUT, correo ni teléfono |
| Edad | Entero | Solo dígitos ASCII, 1 a 3 cifras | 0 a 120 | — |
| Fecha | Fecha | `AAAA-MM-DD`, fecha existente | 01-12-2019 a hoy | No futura; "recuperado" exige ≥ 14 días |
| Estado | Opción | Clave de lista controlada | sospechoso, confirmado, en_seguimiento, recuperado, descartado | — |
| Región | Opción | Clave de lista controlada | zona_norte, zona_centro, zona_sur, zona_austral | — |
| Observaciones | Texto opcional | Máx. 300 caracteres, sin caracteres de control; vacío → NULL | — | Sin RUT, correo ni teléfono |

Tipos de validación:

- **Sintáctica:** forma del dato (regex del código, solo dígitos en edad, formato de fecha, longitud).
- **Semántica:** significado del dato (la fecha existe, la edad está en rango, el estado pertenece a la lista).
- **Reglas de negocio:** decisiones del dominio del proyecto (código único, fecha no anterior a la
  pandemia ni futura, "recuperado" solo con ≥ 14 días, prohibición de datos personales reales).

## Controles implementados

| Control | Dónde | Prueba que lo verifica |
|---|---|---|
| Validación en servidor como autoridad | `validators.py` | `test_validaciones.py`, `test_peticion_sin_campos_omitiendo_el_navegador` |
| Segunda defensa en la base (CHECK, UNIQUE, NOT NULL) | `models.py` | `test_restriccion_de_base_de_datos_como_segunda_defensa` |
| ORM sin SQL concatenado | `repositorio.py` | `test_inyeccion_sql_se_guarda_como_texto_y_no_altera_la_base` |
| Escape de salida (Jinja2) + CSP sin scripts en línea | plantillas, `__init__.py` | `test_xss_se_muestra_escapado_y_no_se_ejecuta`, `test_cabeceras_de_seguridad` |
| CSRF en el formulario | Flask-WTF `CSRFProtect` | `test_csrf_rechaza_post_sin_token`, `test_csrf_acepta_post_con_token_valido` |
| Métodos HTTP restringidos | `routes.py` | `test_metodos_no_permitidos`, `test_lista_no_acepta_post` |
| Límite de tamaño de solicitud (16 KB) | `config.py` | `test_solicitud_demasiado_grande` |
| Errores genéricos sin trazas | `__init__.py` | `test_error_interno_no_expone_detalles` |
| Bitácora sin valores ingresados | `routes.py` | `test_logs_no_registran_valores_ingresados` |
| Clave secreta desde el entorno; obligatoria en producción | `config.py` | `test_produccion_exige_clave_secreta` |
| Depuración desactivada por defecto y en producción | `config.py` | `test_produccion_desactiva_depuracion` |
| Solo campos esperados (sin asignación masiva) | `routes.py` | `test_campo_extra_inyectado_es_ignorado` |
| Solo dígitos ASCII en campos numéricos | `reglas.py` | `test_edad_invalida[١٢]` |

## Controles agregados en la v1.1 (ES3)

| Control | Dónde | Prueba que lo verifica |
|---|---|---|
| Inicio de sesión obligatorio y roles (registrador / supervisor) | `auth.py`, `routes.py` | `test_rutas_exigen_sesion`, `test_registrador_no_puede_eliminar` |
| Contraseñas con hash scrypt y política de 12+ caracteres | `auth.py` | `test_contrasena_guardada_con_hash_scrypt`, `test_politica_de_contrasena` |
| Bloqueo de 15 min tras 5 intentos fallidos | `auth.py` | `test_bloqueo_tras_intentos_fallidos`, `test_bloqueo_expira` |
| Renovación y vencimiento de la sesión (30 min) | `auth.py`, `config.py` | `test_sesion_se_renueva_al_iniciar_sesion` |
| Observaciones cifradas en reposo (Fernet) | `cifrado.py`, `models.py` | `test_observaciones_cifradas_en_la_base` |
| Observaciones visibles solo para el supervisor | `lista.html` | `test_registrador_no_recibe_observaciones` |
| Supresión auditada de un caso | `routes.py` | `test_supervisor_elimina_caso` |
| `Cache-Control: no-store` y `Vary: Cookie` | `__init__.py` | `test_paginas_con_datos_no_se_cachean` |
| Permisos 0600 para base, logs y clave | `__init__.py`, `cifrado.py` | `test_base_de_datos_queda_con_permisos_0600` |
| Detección de RUT sin guion y teléfonos +56 | `reglas.py` | `test_nuevos_formatos_de_datos_personales_rechazados` |
| Dependencias sin vulnerabilidades conocidas | `requirements.txt` | `pip-audit` (`evidencias/v11_pip_audit.txt`) |
| Sin claves escritas en el código | `config.py` | `test_clave_de_pruebas_no_esta_escrita_en_el_codigo` |

## Fuera del alcance (riesgos residuales)

- **Servidor de producción y HTTPS:** el servidor de Flask es solo para desarrollo; un despliegue real
  requiere un servidor WSGI detrás de un proxy con TLS (las cookies `Secure` ya se activan en producción).
- **Límite de frecuencia por IP:** el bloqueo es por cuenta; no se limita el volumen de peticiones por IP.
- **Enumeración de usuarios por el mensaje de bloqueo:** solo una cuenta existente puede aparecer
  bloqueada. Se aceptó para informar claramente al personal; se mitiga en parte con el tiempo de
  respuesta igualado.
- **Gestión de claves:** `kcv_data.key` queda en el mismo equipo que la base; en producción la clave
  debe venir del entorno o de un gestor de secretos y respaldarse por separado.
- **Detección de datos personales:** sigue siendo por patrones; no reconoce, por ejemplo, un nombre real.
