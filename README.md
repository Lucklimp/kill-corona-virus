# Kill Corona Virus (v1.1)

> **v1.1 (ES3):** autenticación con roles, bloqueo por intentos, cifrado de observaciones,
> permisos restrictivos de archivos, cabeceras anticaché, supresión de casos y dependencias
> actualizadas tras auditoría. Ver `docs/ANALISIS_SEGURIDAD.md`.

Aplicación web académica (Desarrollo Seguro CI3064, Evaluación Sumativa 2) para registrar y consultar
**casos ficticios** de coronavirus. Su objetivo es demostrar validación segura de entradas, controles
de seguridad durante el ciclo de vida y pruebas automatizadas.

> **Uso exclusivamente educativo.** No ingrese datos de personas reales. El servidor incluido es de
> desarrollo: úselo solo en `127.0.0.1` y nunca lo exponga a Internet.

## Tecnologías

| Componente | Herramienta |
|---|---|
| Lenguaje | Python 3.10 o superior (probado con 3.12) |
| Framework | Flask 3.0 |
| Formularios / CSRF | Flask-WTF 1.2 |
| Base de datos | SQLite mediante Flask-SQLAlchemy / SQLAlchemy 2.0 (ORM) |
| Pruebas | pytest 8 + cliente de pruebas de Flask |
| Interfaz | HTML5 (Jinja2), CSS3 y JavaScript sin dependencias externas |

## Inicio rápido

- Linux (Debian/Ubuntu): ver [docs/INSTALACION_LINUX.md](docs/INSTALACION_LINUX.md)
- Windows 11 (PowerShell): ver [docs/INSTALACION_WINDOWS.md](docs/INSTALACION_WINDOWS.md)
- Capturas para el informe: ver [docs/GUIA_EVIDENCIAS.md](docs/GUIA_EVIDENCIAS.md)
- Controles de seguridad y límites: ver [docs/SEGURIDAD.md](docs/SEGURIDAD.md)

Resumen (con el entorno virtual activado):

```
pip install -r requirements.txt
flask --app app init-db
flask --app app seed-demo
flask --app app crear-usuario supervisor.demo --rol supervisor
python run.py            # abrir http://127.0.0.1:5000  (detener con Ctrl+C)
python -m pytest         # 147 pruebas automatizadas
```

## Estructura

```
kill_corona_virus/
├── app/
│   ├── __init__.py      # fábrica de la app, CSRF, cabeceras, errores, logs, comandos CLI
│   ├── config.py        # configuración por entorno (desarrollo, producción, pruebas)
│   ├── reglas.py        # ÚNICA fuente de límites, formatos y valores permitidos
│   ├── validators.py    # validación del servidor (sintáctica, semántica y de negocio)
│   ├── models.py        # modelo SQLAlchemy con restricciones CHECK y UNIQUE
│   ├── repositorio.py   # acceso a datos (ORM, sin SQL concatenado)
│   ├── routes.py        # rutas: /, /casos/nuevo, /casos
│   ├── templates/       # plantillas Jinja2 (escape automático)
│   └── static/          # css/styles.css y js/formulario.js
├── tests/               # conftest.py, test_validaciones.py, test_rutas.py, test_seguridad.py
├── docs/                # guías de instalación, evidencias y seguridad
├── evidencias/          # carpeta para guardar capturas y resultados reales
├── instance/            # aquí se crea kcv.db (no se sube al repositorio)
├── logs/                # aquí se crea kcv.log (no se sube al repositorio)
├── .env.example         # ejemplo de configuración SIN secretos reales
├── requirements.txt
├── pytest.ini
└── run.py               # servidor de desarrollo local (127.0.0.1:5000)
```

## Rutas disponibles

| Ruta | Métodos | Función |
|---|---|---|
| `/login` | GET, POST | Inicio de sesión (bloqueo tras 5 intentos) |
| `/logout` | POST | Cierre de sesión |
| `/` | GET | Inicio con total de casos (requiere sesión) |
| `/casos/nuevo` | GET, POST | Formulario de registro (requiere sesión; POST con CSRF) |
| `/casos` | GET | Lista de casos (observaciones solo para supervisor) |
| `/casos/<codigo>/eliminar` | POST | Supresión de un caso (solo supervisor) |

Cualquier otro método devuelve 405 y cualquier otra ruta, 404, con mensajes genéricos.

## Errores frecuentes

| Problema | Solución |
|---|---|
| `flask: command not found` / no se reconoce `flask` | El entorno virtual no está activado. Actívelo y reintente. |
| `No module named flask` | Ejecute `pip install -r requirements.txt` con el entorno activado. |
| La lista aparece vacía | Ejecute `flask --app app seed-demo` o registre un caso. |
| "El formulario expiró o no es válido" | El token CSRF venció (1 hora) o se reinició la app sin `KCV_SECRET_KEY` fija. Recargue el formulario. |
| `RuntimeError: En producción debe definir KCV_SECRET_KEY` | Defina una clave de al menos 32 caracteres en `.env` o use `KCV_ENV=development`. |
| Puerto 5000 ocupado | Cierre la otra aplicación o cambie `port=5000` en `run.py`. |
