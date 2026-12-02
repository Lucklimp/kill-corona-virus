"""
Análisis dinámico de seguridad de Kill Corona Virus (ambiente controlado).

Ejecuta pruebas contra la aplicación corriendo SOLO en 127.0.0.1 y revisa
archivos locales del proyecto. Usa únicamente la biblioteca estándar.

Uso:
    python seguridad/analisis_dinamico.py [URL] [CARPETA_PROYECTO]
Variables opcionales (versión con autenticación):
    KCV_PRUEBA_USUARIO, KCV_PRUEBA_CLAVE           -> usuario rol registrador
    KCV_PRUEBA_SUPERVISOR, KCV_PRUEBA_CLAVE_SUP    -> usuario rol supervisor
"""

import http.cookiejar
import os
import random
import re
import sqlite3
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")
PROYECTO = sys.argv[2] if len(sys.argv) > 2 else "."
assert urllib.parse.urlparse(URL).hostname in ("127.0.0.1", "localhost"), "Solo se permite probar en el equipo local."

resultados = []


def registrar(id_, descripcion, ok, evidencia):
    resultados.append((id_, descripcion, "OK" if ok else "HALLAZGO", evidencia))
    print(f"[{'OK      ' if ok else 'HALLAZGO'}] {id_} {descripcion}\n           evidencia: {evidencia}")


class SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def cliente():
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), SinRedireccion())


def pedir(op, metodo, ruta, datos=None):
    cuerpo = urllib.parse.urlencode(datos).encode() if datos is not None else None
    req = urllib.request.Request(URL + ruta, data=cuerpo, method=metodo)
    try:
        r = op.open(req, timeout=10)
        return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")


def token(html):
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ""


def login(op, usuario, clave):
    _, _, html = pedir(op, "GET", "/login")
    return pedir(op, "POST", "/login", {"usuario": usuario, "clave": clave, "csrf_token": token(html)})


def registrar_caso(op, **cambios):
    _, _, html = pedir(op, "GET", "/casos/nuevo")
    datos = {"codigo": f"KCV-{random.randint(5000, 8999)}", "alias": "Caso Analisis", "edad": "40",
             "fecha_registro": "2024-05-10", "estado": "confirmado", "region": "zona_sur",
             "observaciones": "", "csrf_token": token(html)}
    datos.update(cambios)
    estado, cab, cuerpo = pedir(op, "POST", "/casos/nuevo", datos)
    return datos["codigo"], estado, cuerpo


tiene_login = pedir(cliente(), "GET", "/login")[0] == 200
print(f"Objetivo: {URL} | autenticación presente: {'sí' if tiene_login else 'no'}\n")

# ---------------------------------------------------------------- acceso
anonimo = cliente()
st, cab, html = pedir(anonimo, "GET", "/casos")
registrar("D01", "La lista de casos exige autenticación", st in (302, 401, 403),
          f"GET /casos sin sesión -> HTTP {st}" + (f" (Location: {cab.get('Location')})" if st == 302 else ""))
st, cab, _ = pedir(anonimo, "GET", "/casos/nuevo")
registrar("D02", "El formulario de registro exige autenticación", st in (302, 401, 403),
          f"GET /casos/nuevo sin sesión -> HTTP {st}")

# sesión de trabajo: con login si existe; si no, la sesión anónima basta
op = cliente()
if tiene_login:
    st, cab, _ = login(op, os.environ.get("KCV_PRUEBA_USUARIO", ""), os.environ.get("KCV_PRUEBA_CLAVE", ""))
    print(f"           (login de prueba -> HTTP {st})")

st, cab, html = pedir(op, "GET", "/casos")
cc = cab.get("Cache-Control", "(ausente)")
registrar("D03", "Las páginas con datos no se guardan en caché", "no-store" in cc, f"Cache-Control en /casos: {cc}")
faltan = [h for h in ("Content-Security-Policy", "X-Frame-Options", "X-Content-Type-Options") if h not in cab]
registrar("D04", "Cabeceras de seguridad presentes", not faltan, "faltan: " + (", ".join(faltan) or "ninguna"))

st, _, _ = pedir(op, "POST", "/casos/nuevo", {"codigo": "KCV-0999", "alias": "Sin Token", "edad": "1",
                                              "fecha_registro": "2024-01-01", "estado": "confirmado", "region": "zona_sur"})
registrar("D05", "Envío sin token CSRF es rechazado", st == 400, f"POST sin csrf_token -> HTTP {st}")

codigo, st, _ = registrar_caso(op, observaciones="<script>alert('kcv')</script>")
_, _, lista = pedir(op, "GET", "/casos")
registrar("D06", "Contenido HTML se muestra escapado (sin XSS)", "<script>alert('kcv')" not in lista and st == 302,
          f"registro {codigo} -> HTTP {st}; script literal en la lista: {'sí' if '<script>alert' in lista else 'no'}")

carga_sql = "x'); DROP TABLE casos; --"
codigo, st, _ = registrar_caso(op, observaciones=carga_sql)
st2, _, lista = pedir(op, "GET", "/casos")
registrar("D07", "Carga de inyección SQL no altera la base", st == 302 and st2 == 200,
          f"registro {codigo} -> HTTP {st}; GET /casos posterior -> HTTP {st2}")

for id_, texto in (("D08a", "Paciente con rut 123456789"), ("D08b", "Llamar al +56 2 2345 6789")):
    codigo, st, _ = registrar_caso(op, observaciones=texto)
    registrar(id_, f"Se rechaza dato personal en texto libre: «{texto}»", st == 422,
              f"POST -> HTTP {st} ({'rechazado' if st == 422 else 'ACEPTADO y guardado'})")

st, _, cuerpo = pedir(op, "GET", "/ruta-inexistente")
registrar("D09", "Errores sin detalles internos", "Traceback" not in cuerpo and "werkzeug" not in cuerpo.lower(), f"404 -> HTTP {st}, sin traza")
st, _, _ = pedir(op, "DELETE", "/casos")
registrar("D10", "Métodos HTTP restringidos", st == 405, f"DELETE /casos -> HTTP {st}")

# ----------------------------------------------- fuerza bruta y supresión
if tiene_login:
    atacante = cliente()
    for _ in range(5):
        login(atacante, os.environ.get("KCV_PRUEBA_USUARIO", ""), "clave-incorrecta")
    st, _, cuerpo = login(atacante, os.environ.get("KCV_PRUEBA_USUARIO", ""), os.environ.get("KCV_PRUEBA_CLAVE", ""))
    bloqueado = st != 302 and "bloqueada" in cuerpo
    registrar("D11", "Bloqueo tras 5 intentos fallidos de inicio de sesión", bloqueado,
              f"6.º intento (con la clave correcta) -> HTTP {st}, {'bloqueado' if bloqueado else 'acceso concedido'}")
else:
    registrar("D11", "Bloqueo tras intentos fallidos de inicio de sesión", False, "no existe inicio de sesión que proteger")

codigo, _, _ = registrar_caso(op, observaciones="Registro para prueba de supresión")
st, _, _ = pedir(op, "POST", f"/casos/{codigo}/eliminar", {"csrf_token": token(pedir(op, "GET", "/casos")[2])})
registrar("D12a", "Un usuario sin privilegio no puede eliminar casos" if tiene_login else "Existe supresión controlada de un caso",
          st == 403 if tiene_login else False, f"POST /casos/{codigo}/eliminar -> HTTP {st}")
if tiene_login and os.environ.get("KCV_PRUEBA_SUPERVISOR"):
    sup = cliente()
    login(sup, os.environ["KCV_PRUEBA_SUPERVISOR"], os.environ.get("KCV_PRUEBA_CLAVE_SUP", ""))
    st, _, _ = pedir(sup, "POST", f"/casos/{codigo}/eliminar", {"csrf_token": token(pedir(sup, "GET", "/casos")[2])})
    sigue = f"<td>{codigo}</td>" in pedir(sup, "GET", "/casos")[2]  # en la tabla, no en el aviso
    registrar("D12b", "El supervisor puede suprimir un caso y deja de aparecer", st == 302 and not sigue,
              f"POST eliminar -> HTTP {st}; aparece en la lista: {'sí' if sigue else 'no'}")

# ---------------------------------------------------- revisión de archivos
for id_, ruta in (("L01", "instance/kcv.db"), ("L02", "logs/kcv.log")):
    ruta_abs = os.path.join(PROYECTO, ruta)
    if os.path.exists(ruta_abs):
        modo = stat.S_IMODE(os.stat(ruta_abs).st_mode)
        registrar(id_, f"{ruta} no es legible por otros usuarios del sistema", not modo & 0o077, f"permisos {oct(modo)}")

ruta_db = os.path.join(PROYECTO, "instance/kcv.db")
if os.path.exists(ruta_db):
    with sqlite3.connect(ruta_db) as con:
        filas = con.execute("SELECT observaciones FROM casos WHERE observaciones IS NOT NULL").fetchall()
    en_claro = [f[0] for f in filas if "Registro para prueba" in f[0] or "<script>" in f[0] or "DROP TABLE" in f[0]]
    muestra = (filas[0][0][:60] + "…") if filas else "(sin datos)"
    registrar("L03", "Observaciones no se almacenan en texto claro", not en_claro,
              f"lectura directa de kcv.db con sqlite3: {muestra!r}")

ruta_log = os.path.join(PROYECTO, "logs/kcv.log")
if os.path.exists(ruta_log):
    contenido = open(ruta_log, encoding="utf-8", errors="replace").read()
    registrar("L04", "La bitácora no contiene los valores ingresados",
              "123456789" not in contenido and "DROP TABLE" not in contenido and "clave-incorrecta" not in contenido,
              f"{len(contenido.splitlines())} líneas revisadas")

print("\nResumen:", sum(r[2] == "OK" for r in resultados), "OK |", sum(r[2] == "HALLAZGO" for r in resultados), "hallazgos")
# Código de salida distinto de 0 si hay hallazgos: permite usar el script como compuerta en CI/CD.
sys.exit(1 if any(r[2] == "HALLAZGO" for r in resultados) else 0)

