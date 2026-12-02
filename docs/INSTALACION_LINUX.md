# Instalación y ejecución en Linux (Debian / Ubuntu)

Todos los comandos se ejecutan desde la carpeta `kill_corona_virus` (donde está `requirements.txt`).

## 1. Verificar Python y pip

```bash
python3 --version          # debe ser 3.10 o superior
python3 -m pip --version
```

Si falta pip o el módulo venv (frecuente en Debian/Ubuntu):

```bash
sudo apt update
sudo apt install python3-venv python3-pip
```

## 2. Crear y activar el entorno virtual

```bash
python3 -m venv .venv
source .venv/bin/activate
```

El prompt debería mostrar `(.venv)`. Para salir del entorno más tarde: `deactivate`.

## 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

## 4. Configurar la clave secreta (recomendado)

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Copie la clave impresa y reemplace el valor de `KCV_SECRET_KEY` en `.env` (por ejemplo con `nano .env`).
Si no lo hace, la app genera una clave temporal en cada arranque (funciona, pero los formularios
abiertos dejan de ser válidos al reiniciar). **No suba `.env` al repositorio.**

Restrinja los permisos del archivo de secretos (mínimo privilegio):

```bash
chmod 600 .env
```

## 5. Inicializar la base de datos

```bash
flask --app app init-db       # crea instance/kcv.db
flask --app app seed-demo     # agrega 4 casos ficticios (KCV-0001 a KCV-0004)
```

`seed-demo` puede ejecutarse varias veces: no duplica registros.


### 5.1 Crear los usuarios del personal (v1.1)

Desde la v1.1 la aplicación exige iniciar sesión. Cree al menos un supervisor y un registrador
(la contraseña se pide dos veces, sin mostrarse, y debe tener 12 caracteres o más):

```
flask --app app crear-usuario supervisor.demo --rol supervisor
flask --app app crear-usuario registrador.demo --rol registrador
```

- **Registrador:** registra casos y ve la lista sin observaciones.
- **Supervisor:** además ve las observaciones y puede eliminar casos.
- Tras 5 intentos fallidos, la cuenta se bloquea 15 minutos. La sesión vence a los 30 minutos.

> **Si venía usando la v1.0:** la base cambió (observaciones cifradas y tabla de usuarios). Elimine
> la base anterior (`rm instance/kcv.db`) y vuelva a ejecutar `init-db` y `seed-demo`.
> La primera ejecución crea `instance/kcv_data.key`: es la clave de cifrado de las observaciones.
> Si se pierde, las observaciones guardadas no se pueden recuperar.

## 6. Ejecutar la aplicación

```bash
python run.py
```

Abra `http://127.0.0.1:5000` en el navegador. El servidor escucha solo en la máquina local.

- **Detener:** `Ctrl + C` en la terminal.
- **Reiniciar:** volver a ejecutar `python run.py`. Los registros se conservan en `instance/kcv.db`.

## 7. Ejecutar las pruebas

```bash
python -m pytest
```

Las pruebas usan una base temporal propia y **no modifican** `instance/kcv.db`.
Para guardar el resultado como evidencia:

```bash
python -m pytest | tee evidencias/09_pytest_resultado.txt
```

## 8. Dónde quedan los resultados

| Elemento | Ubicación |
|---|---|
| Base de datos | `instance/kcv.db` |
| Bitácora de eventos | `logs/kcv.log` |
| Capturas y resultados para el informe | `evidencias/` (ver `docs/GUIA_EVIDENCIAS.md`) |

## 9. Volver a empezar desde cero (opcional)

```bash
rm instance/kcv.db
flask --app app init-db
flask --app app seed-demo
```

## 10. Análisis de seguridad (ES3)

```
pip install -r requirements-seguridad.txt
bandit -r app                        # análisis estático del código
pip-audit -r requirements.txt        # vulnerabilidades conocidas en dependencias
```

Para el análisis dinámico, con la aplicación ejecutándose en otra terminal, defina las variables con
las credenciales de prueba (`KCV_PRUEBA_USUARIO`, `KCV_PRUEBA_CLAVE`, `KCV_PRUEBA_SUPERVISOR`,
`KCV_PRUEBA_CLAVE_SUP`) y ejecute `python seguridad/analisis_dinamico.py`. El script solo acepta
`127.0.0.1` o `localhost`. Ver `docs/ANALISIS_SEGURIDAD.md`.
