# Instalación y ejecución en Windows 11 (PowerShell)

Abra **PowerShell** (no CMD) en la carpeta `kill_corona_virus`
(Explorador de archivos → clic derecho en la carpeta → "Abrir en Terminal").

## 1. Verificar Python y pip

```powershell
py --version              # debe ser 3.10 o superior
py -m pip --version
```

Si `py` no existe, instale Python desde python.org marcando **"Add python.exe to PATH"**, cierre y
vuelva a abrir PowerShell. (En algunos equipos el comando es `python` en lugar de `py`).

## 2. Crear y activar el entorno virtual

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

El prompt debería mostrar `(.venv)`. Para salir más tarde: `deactivate`.

### Si aparece "la ejecución de scripts está deshabilitada en este sistema"

Permita scripts solo para la sesión actual de PowerShell (no cambia la configuración del equipo):

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Alternativa permanente solo para su usuario: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## 3. Instalar dependencias

```powershell
pip install -r requirements.txt
```

## 4. Configurar la clave secreta (recomendado)

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
notepad .env
```

Reemplace el valor de `KCV_SECRET_KEY` por la clave impresa y guarde. **No suba `.env` al repositorio.**

## 5. Inicializar la base de datos

```powershell
flask --app app init-db       # crea instance\kcv.db
flask --app app seed-demo     # agrega 4 casos ficticios (KCV-0001 a KCV-0004)
```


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
> la base anterior (`Remove-Item instance\kcv.db`) y vuelva a ejecutar `init-db` y `seed-demo`.
> La primera ejecución crea `instance/kcv_data.key`: es la clave de cifrado de las observaciones.
> Si se pierde, las observaciones guardadas no se pueden recuperar.

### 5.2 Permisos de archivos en Windows

En Linux la aplicación deja `kcv.db`, `kcv.log` y `kcv_data.key` legibles solo por su usuario (0600).
En Windows `chmod` no controla quién puede leer un archivo; restrinja la carpeta con:

```powershell
icacls instance /inheritance:r /grant:r "$($env:USERNAME):(OI)(CI)F"
icacls logs /inheritance:r /grant:r "$($env:USERNAME):(OI)(CI)F"
```

## 6. Ejecutar la aplicación

```powershell
python run.py
```

Abra `http://127.0.0.1:5000` en el navegador. Si el Firewall de Windows pregunta, puede **cancelar**:
la aplicación solo escucha en la máquina local y no necesita acceso de red.

- **Detener:** `Ctrl + C` en PowerShell.
- **Reiniciar:** volver a ejecutar `python run.py`. Los registros se conservan en `instance\kcv.db`.

## 7. Ejecutar las pruebas

```powershell
python -m pytest
```

Para guardar el resultado como evidencia:

```powershell
python -m pytest | Tee-Object -FilePath evidencias\09_pytest_resultado.txt
```

## 8. Dónde quedan los resultados

| Elemento | Ubicación |
|---|---|
| Base de datos | `instance\kcv.db` |
| Bitácora de eventos | `logs\kcv.log` |
| Capturas para el informe | `evidencias\` (ver `docs\GUIA_EVIDENCIAS.md`) |

Para capturas use `Win + Shift + S` y guarde con los nombres de la guía de evidencias.

## 9. Volver a empezar desde cero (opcional)

```powershell
Remove-Item instance\kcv.db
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
