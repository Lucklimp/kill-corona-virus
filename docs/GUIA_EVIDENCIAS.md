# Guía de capturas y evidencias

Todas las capturas deben salir de **la aplicación ejecutándose en su propio equipo** y de **pruebas
ejecutadas por el equipo**. Guárdelas en la carpeta `evidencias/` con el nombre indicado; luego
insértelas en el informe donde aparece el marcador `[INSERTAR CAPTURA REAL …]` correspondiente.

Preparación (una sola vez):

```
flask --app app init-db
flask --app app seed-demo
python run.py            # luego abrir http://127.0.0.1:5000
```

## Cómo saltarse la validación del navegador (necesario para algunas capturas)

El formulario tiene validación HTML (`required`, `maxlength`, `min`/`max`). Para demostrar que el
**servidor** rechaza datos aunque el navegador sea omitido:

1. En el formulario presione **F12** (herramientas de desarrollo) → pestaña **Elementos / Inspector**.
2. Haga clic derecho sobre la etiqueta `<form id="form-caso" …>` → **Editar como HTML** y agregue
   la palabra `novalidate` dentro de la etiqueta. Presione fuera del cuadro para aplicar.
3. Si necesita superar un `maxlength`, haga doble clic sobre ese atributo en el campo y bórrelo.

Esto simula a un usuario que manipula la página: es exactamente el escenario que la validación del
servidor debe controlar. Incluya en la captura el mensaje de error y, si es posible, el panel F12.

## Lista de capturas

| N° | Archivo | Qué hacer | Resultado esperado | Informe |
|---|---|---|---|---|
| 01 | `01_inicio.png` | Abrir `http://127.0.0.1:5000` | Inicio con el total de casos | Evidencia 1 |
| 02 | `02_formulario.png` | Clic en "Registrar caso" | Formulario vacío con todos los campos | Evidencia 1 |
| 03 | `03_registro_valido.png` | Código `KCV-0100`, alias `Paciente Prueba`, edad `30`, fecha cualquiera pasada, estado Confirmado, zona Centro, observación corta → Guardar | Mensaje verde "Caso KCV-0100 registrado correctamente." | Evidencia 1 |
| 04 | `04_lista_registros.png` | Ver la lista (tras el paso 03) | Tabla con KCV-0001 a KCV-0004 y KCV-0100 | Evidencia 1 |
| 05 | `05_rechazo_obligatorio.png` | Con `novalidate`: alias con solo espacios, resto válido (código `KCV-0101`) | "El alias es obligatorio y no puede contener solo espacios." y el caso NO aparece en la lista | Evidencia 2 |
| 06 | `06_rechazo_edad_rango.png` | Con `novalidate`: edad `121`, código `KCV-0102` | "La edad debe estar entre 0 y 120 años." | Evidencia 2 |
| 07 | `07_rechazo_valor_no_permitido.png` | F12: en el `<select id="estado">` cambie el `value` de una opción a `aprobado`, selecciónela y guarde | "El valor ingresado para el estado no está permitido." | Evidencia 2 |
| 08 | `08_rechazo_longitud.png` | Con `novalidate` y sin `maxlength` en observaciones: pegue 301 caracteres (genere el texto con `python -c "print('x'*301)"`) | "Las observaciones no pueden superar 300 caracteres." | Evidencia 2 |
| 08b | `08b_rechazo_datos_personales.png` | Observaciones: `RUT 12.345.678-9` (no requiere F12) | "Las observaciones parecen contener un RUT. Use solo datos ficticios." | Evidencia 2 |
| 08c | `08c_rechazo_codigo_duplicado.png` | Registrar con código `KCV-0001` (ya existe por seed-demo) | "Ya existe un caso registrado con ese código." | Evidencia 2 |
| 09 | `09_pytest_resultado.png` | En la terminal: `python -m pytest` | Línea final `106 passed` (capture el final de la salida) | Evidencia 4 |
| 10a | `10a_borde_valido.png` | Código `KCV-0103`, alias de exactamente 30 caracteres (`aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`), edad `120`, fecha `2019-12-01` | Se guarda correctamente | Evidencia 3 |
| 10b | `10b_borde_invalido.png` | Con `novalidate`: código `KCV-0104`, fecha `2019-11-30` | "La fecha no puede ser anterior al 01-12-2019." | Evidencia 3 |
| 11a | `11a_xss_escapado.png` | Código `KCV-0105`, observaciones `<script>alert('xss')</script>` → Guardar y ver la lista | No aparece ninguna alerta; el texto se ve literal en la tabla | Evidencia 5 |
| 11b | `11b_csrf_rechazado.png` | F12: borre el `<input type="hidden" name="csrf_token">` y guarde un caso válido | "El formulario expiró o no es válido…" (error 400) | Evidencia 5 |
| 11c | `11c_cabeceras_seguridad.png` | F12 → Red/Network → recargar → clic en la petición del documento → Encabezados de respuesta | Se ven `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff` | Evidencia 5 |

Recomendaciones para que las evidencias sean legibles (criterio 3 de la rúbrica):
use zoom del navegador al 100 % o 110 %, recorte solo la zona relevante, evite datos personales en
pestañas o barras visibles y no edite el contenido de las capturas.

Después de tomarlas, puede revisar `logs/kcv.log`: verá eventos `CASO_CREADO`,
`VALIDACION_RECHAZADA` y `CSRF_RECHAZADO` **sin** los valores ingresados (sirve como evidencia de
trazabilidad para la sección 3.3 del informe).
