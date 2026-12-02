"""
Pruebas de las medidas de protección de datos de la v1.1 (ES3, criterio 2.1.4.2).
Cada prueba verifica una corrección de un hallazgo del análisis de la v1.0.
"""

import os
import re
import sqlite3
import stat
import sys
from datetime import datetime, timedelta, timezone

import pytest

from app import auth, config, reglas
from app.models import Caso, Usuario, db
from app.validators import ErrorValidacion, validar_observaciones
from tests.conftest import CLAVES, cliente_con_sesion

SOLO_POSIX = pytest.mark.skipif(sys.platform.startswith("win"), reason="permisos POSIX")


def _login(cliente, usuario, clave):
    return cliente.post("/login", data={"usuario": usuario, "clave": clave})


# ---------------------------------------- P1: acceso sin autenticación (D01, D02)
@pytest.mark.parametrize("ruta", ["/", "/casos", "/casos/nuevo"])
def test_rutas_exigen_sesion(anonimo, ruta):
    r = anonimo.get(ruta)
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")


def test_registro_anonimo_no_crea_caso(anonimo, contar, datos_validos):
    assert anonimo.post("/casos/nuevo", data=datos_validos()).status_code == 302
    assert contar() == 0


def test_login_correcto_y_cierre_de_sesion(anonimo):
    assert _login(anonimo, "registrador1", CLAVES["registrador1"]).status_code == 302
    assert anonimo.get("/casos").status_code == 200
    assert anonimo.get("/logout").status_code == 405          # cerrar sesión solo por POST
    anonimo.post("/logout")
    assert anonimo.get("/casos").status_code == 302


@pytest.mark.parametrize("usuario, clave", [("registrador1", "incorrecta-123"), ("no_existe", "lo-que-sea-123")])
def test_login_fallido_mensaje_generico(anonimo, usuario, clave):
    r = _login(anonimo, usuario, clave)
    assert r.status_code == 401 and "Usuario o contraseña incorrectos." in r.get_data(as_text=True)


def test_sesion_se_renueva_al_iniciar_sesion(anonimo):
    with anonimo.session_transaction() as s:
        s["dato_previo"] = "fijado-por-atacante"
    _login(anonimo, "registrador1", CLAVES["registrador1"])
    with anonimo.session_transaction() as s:
        assert "dato_previo" not in s and "uid" in s


def test_sesion_vence_a_los_30_minutos(app):
    assert app.permanent_session_lifetime == timedelta(minutes=reglas.MINUTOS_SESION)


# ------------------------------------------------- P2: fuerza bruta (D11)
def test_bloqueo_tras_intentos_fallidos(anonimo):
    for _ in range(reglas.MAX_INTENTOS_LOGIN):
        _login(anonimo, "registrador1", "clave-equivocada")
    r = _login(anonimo, "registrador1", CLAVES["registrador1"])       # ni con la clave correcta
    assert r.status_code == 401 and "bloqueada temporalmente" in r.get_data(as_text=True)


def test_bloqueo_expira(app, anonimo):
    with app.app_context():
        u = db.session.query(Usuario).filter_by(usuario="registrador1").one()
        u.bloqueado_hasta = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
        db.session.commit()
    assert _login(anonimo, "registrador1", CLAVES["registrador1"]).status_code == 302


# ------------------------------------------- P3: contraseñas del personal
def test_contrasena_guardada_con_hash_scrypt(app):
    with app.app_context():
        u = db.session.query(Usuario).filter_by(usuario="supervisor1").one()
        assert u.hash_clave.startswith("scrypt:") and CLAVES["supervisor1"] not in u.hash_clave


@pytest.mark.parametrize("clave", ["corta", "password1234", "aaaaaaaaaaaaaaa", "juanperez-2026-x"])
def test_politica_de_contrasena(app, clave):
    with app.app_context(), pytest.raises(auth.ClaveInvalida):
        auth.crear_usuario("juanperez", clave, "registrador")


def test_comando_crear_usuario_rechaza_clave_debil(app):
    r = app.test_cli_runner().invoke(args=["crear-usuario", "otro.usuario"], input="corta\ncorta\n")
    assert r.exit_code != 0 and "entre 12 y 128" in r.output


def test_comando_crear_usuario(app):
    r = app.test_cli_runner().invoke(args=["crear-usuario", "nuevo.usuario", "--rol", "supervisor"],
                                     input="Clave-Muy-Segura-99\nClave-Muy-Segura-99\n")
    assert r.exit_code == 0, r.output
    with app.app_context():
        assert db.session.query(Usuario).filter_by(usuario="nuevo.usuario").one().rol == "supervisor"


def test_logs_de_login_no_contienen_la_clave(anonimo, caplog):
    import logging
    caplog.set_level(logging.INFO, logger="kcv")
    _login(anonimo, "registrador1", "Clave-Secreta-Marcada-77")
    assert "LOGIN_FALLIDO" in caplog.text and "Clave-Secreta-Marcada-77" not in caplog.text


# -------------------------------------- P4: minimización por rol y supresión (D12)
def test_registrador_no_recibe_observaciones(client, registrador, datos_validos):
    client.post("/casos/nuevo", data=datos_validos(observaciones="Texto reservado de prueba"))
    assert "Texto reservado de prueba" in client.get("/casos").get_data(as_text=True)
    html = registrador.get("/casos").get_data(as_text=True)
    assert "Texto reservado de prueba" not in html and "Reservado al supervisor" in html


def test_registrador_no_puede_eliminar(client, registrador, datos_validos, contar):
    client.post("/casos/nuevo", data=datos_validos())
    assert registrador.post("/casos/KCV-0100/eliminar").status_code == 403
    assert contar() == 1


def test_supervisor_elimina_caso(client, datos_validos, contar, caplog):
    import logging
    caplog.set_level(logging.INFO, logger="kcv")
    client.post("/casos/nuevo", data=datos_validos())
    r = client.post("/casos/KCV-0100/eliminar")
    assert r.status_code == 302 and contar() == 0
    assert "CASO_ELIMINADO | codigo=KCV-0100 | usuario=supervisor1" in caplog.text


@pytest.mark.parametrize("ruta, esperado", [("/casos/KCV-9999/eliminar", 404), ("/casos/no-valido/eliminar", 404)])
def test_eliminar_inexistente_o_invalido(client, ruta, esperado):
    assert client.post(ruta).status_code == esperado


def test_eliminar_solo_por_post(client):
    assert client.get("/casos/KCV-0100/eliminar").status_code == 405


# ------------------------------------------- P5: cifrado en reposo (L03)
def test_observaciones_cifradas_en_la_base(client, app, ruta_db, datos_validos):
    client.post("/casos/nuevo", data=datos_validos(observaciones="Síntoma ficticio confidencial"))
    with sqlite3.connect(ruta_db) as con:
        crudo = con.execute("SELECT observaciones FROM casos").fetchone()[0]
    assert crudo.startswith("gAAAAA") and "confidencial" not in crudo      # token Fernet
    with app.app_context():
        assert db.session.query(Caso).one().observaciones == "Síntoma ficticio confidencial"


def test_clave_incorrecta_no_revela_datos(client, app, datos_validos):
    from cryptography.fernet import Fernet
    client.post("/casos/nuevo", data=datos_validos(observaciones="Dato protegido"))
    app.extensions["kcv_fernet"] = Fernet(Fernet.generate_key())           # clave equivocada
    r = client.get("/casos")
    assert r.status_code == 500 and "Dato protegido" not in r.get_data(as_text=True)


def test_produccion_exige_clave_de_datos(monkeypatch):
    from app import create_app
    monkeypatch.setattr(config.ProductionConfig, "SECRET_KEY", "k" * 64)
    monkeypatch.delenv("KCV_DATA_KEY", raising=False)
    with pytest.raises(RuntimeError, match="KCV_DATA_KEY"):
        create_app("production")


# ------------------------------------------- P6: caché de páginas (D03)
@pytest.mark.parametrize("ruta", ["/casos", "/casos/nuevo", "/"])
def test_paginas_con_datos_no_se_cachean(client, ruta):
    r = client.get(ruta)
    assert "no-store" in r.headers["Cache-Control"] and r.headers["Vary"] == "Cookie"


# --------------------------------- P7: detección de datos personales (D08)
@pytest.mark.parametrize("texto", ["rut 123456789", "RUT 9876543k", "Fono +56 2 2345 6789", "+56912345678"])
def test_nuevos_formatos_de_datos_personales_rechazados(texto):
    with pytest.raises(ErrorValidacion):
        validar_observaciones(texto)


@pytest.mark.parametrize("texto", ["Fiebre de 38 grados por 3 días", "Control el 2024-05-10", "Caso KCV-0001 relacionado"])
def test_sin_falsos_positivos_en_textos_comunes(texto):
    assert validar_observaciones(texto) == texto


# -------------------------------- P8: permisos de archivos (L01, L02)
@SOLO_POSIX
def test_base_de_datos_queda_con_permisos_0600(app, ruta_db):
    assert app.test_cli_runner().invoke(args=["init-db"]).exit_code == 0
    assert stat.S_IMODE(os.stat(ruta_db).st_mode) == 0o600


@SOLO_POSIX
def test_clave_de_cifrado_local_con_permisos_0600(tmp_path):
    from types import SimpleNamespace
    from app.cifrado import cargar_clave
    falsa = SimpleNamespace(config={}, instance_path=str(tmp_path), extensions={})
    cargar_clave(falsa)
    assert stat.S_IMODE(os.stat(tmp_path / "kcv_data.key").st_mode) == 0o600
    assert "kcv_fernet" in falsa.extensions


# --------------------------------------- Bandit B105: clave en el código
def test_clave_de_pruebas_no_esta_escrita_en_el_codigo():
    fuente = open(config.__file__, encoding="utf-8").read()
    assert "clave-solo-para-pruebas-automatizadas" not in fuente
    assert re.fullmatch(r"[0-9a-f]{64}", config.TestingConfig.SECRET_KEY)
