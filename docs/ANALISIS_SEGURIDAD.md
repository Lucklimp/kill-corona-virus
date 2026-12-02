# Análisis de seguridad v1.0 → v1.1 (ES3)

Ambiente controlado: aplicación ejecutándose solo en `127.0.0.1:5000`, datos ficticios y base local.
Las salidas reales de cada herramienta están en `evidencias/` (prefijo `v10_` = antes, `v11_` = después).

| Herramienta | Tipo | v1.0 | v1.1 | Evidencia |
|---|---|---|---|---|
| Bandit 1.9.4 | Análisis estático (SAST) | 1 hallazgo (B105, severidad baja) | Sin hallazgos | `v10_bandit.txt`, `v11_bandit.txt` |
| pip-audit 2.10.1 | Dependencias (SCA) | 7 avisos en 4 paquetes (13 registros) | Sin vulnerabilidades conocidas | `v10_pip_audit_resumen.txt`, `v11_pip_audit.txt` |
| `seguridad/analisis_dinamico.py` | Pruebas dinámicas y revisión de archivos | 10 hallazgos, 7 controles OK | 18 controles OK, 0 hallazgos | `v10_analisis_dinamico.txt`, `v11_analisis_dinamico.txt` |
| pytest 9.0.3 | Pruebas automatizadas | 106 pruebas | 147 pruebas (41 nuevas) | `v11_pytest.txt` |

## Reproducir

Linux:

```bash
pip install -r requirements-seguridad.txt
bandit -r app
pip-audit -r requirements.txt
python run.py &                                  # o en otra terminal
export KCV_PRUEBA_USUARIO=registrador.demo KCV_PRUEBA_CLAVE='<su clave>'
export KCV_PRUEBA_SUPERVISOR=supervisor.demo KCV_PRUEBA_CLAVE_SUP='<su clave>'
python seguridad/analisis_dinamico.py http://127.0.0.1:5000 .
```

Windows PowerShell:

```powershell
pip install -r requirements-seguridad.txt
bandit -r app
pip-audit -r requirements.txt
# con python run.py ejecutándose en otra ventana:
$env:KCV_PRUEBA_USUARIO="registrador.demo"; $env:KCV_PRUEBA_CLAVE="<su clave>"
$env:KCV_PRUEBA_SUPERVISOR="supervisor.demo"; $env:KCV_PRUEBA_CLAVE_SUP="<su clave>"
python seguridad\analisis_dinamico.py http://127.0.0.1:5000 .
```

> La prueba D11 bloquea al registrador 15 minutos (es lo esperado). Para repetir el análisis
> completo, espere ese tiempo o recree la base. En Windows, L01 y L02 pueden informar permisos
> distintos porque NTFS usa ACL (ver `INSTALACION_WINDOWS.md`, sección 5.2).
