"""
Pruebas de seguridad: comprueban que los controles realmente funcionan.
"""

import logging
import re

import pytest
from sqlalchemy import inspect

from app import create_app, repositorio
from app.config import ProductionConfig
from app.models import Caso, db
from tests.conftest import cliente_con_sesion, crear_app_prueba


def test_inyeccion_sql_se_guarda_como_texto_y_no_altera_la_base(client, app, datos_validos):
    carga = "x'); DROP TABLE casos; --"
    r = client.post("/casos/nuevo", data=datos_validos(observaciones=carga))
    assert r.status_code == 302
    with app.app_context():
        assert "casos" in inspect(db.engine).get_table_names()   # la tabla sigue existiendo
        assert db.session.query(Caso).one().observaciones == carga  # se guardó literal


def test_inyeccion_sql_en_lista_controlada_es_rechazada(client, contar, datos_validos):
    r = client.post("/casos/nuevo", data=datos_validos(estado="confirmado' OR '1'='1"))
    assert r.status_code == 422 and contar() == 0


def test_xss_se_muestra_escapado_y_no_se_ejecuta(client, datos_validos):
    client.post("/casos/nuevo", data=datos_validos(observaciones="<script>alert('xss')</script>"))
    html = client.get("/casos").get_data(as_text=True)
    assert "<script>alert" not in html
    assert "&lt;script&gt;alert(&#39;xss&#39;)&lt;/script&gt;" in html


def test_xss_reflejado_en_formulario_con_error_tambien_se_escapa(client, datos_validos):
    html = client.post("/casos/nuevo", data=datos_validos(
        codigo='"><script>alert(1)</script>')).get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html


def test_csrf_rechaza_post_sin_token(ruta_db, datos_validos):
    app = crear_app_prueba(ruta_db, WTF_CSRF_ENABLED=True)
    r = cliente_con_sesion(app, "supervisor1").post("/casos/nuevo", data=datos_validos())
    assert r.status_code == 400
    assert "El formulario expiró o no es válido" in r.get_data(as_text=True)
    with app.app_context():
        assert db.session.query(Caso).count() == 0


def test_csrf_acepta_post_con_token_valido(ruta_db, datos_validos):
    app = crear_app_prueba(ruta_db, WTF_CSRF_ENABLED=True)
    cliente = cliente_con_sesion(app, "supervisor1")
    formulario = cliente.get("/casos/nuevo").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', formulario).group(1)
    r = cliente.post("/casos/nuevo", data=datos_validos(csrf_token=token))
    assert r.status_code == 302


def test_cabeceras_de_seguridad(client):
    r = client.get("/")
    assert "default-src 'self'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"


@pytest.mark.parametrize("metodo", ["put", "delete", "patch"])
def test_metodos_no_permitidos(client, metodo):
    assert getattr(client, metodo)("/casos").status_code == 405


def test_lista_no_acepta_post(client):
    assert client.post("/casos").status_code == 405


def test_solicitud_demasiado_grande(client, contar, datos_validos):
    r = client.post("/casos/nuevo", data=datos_validos(observaciones="x" * 20_000))
    assert r.status_code == 413 and contar() == 0


def test_error_interno_no_expone_detalles(client, datos_validos, monkeypatch):
    def falla(_datos):
        raise repositorio.ErrorPersistencia("detalle interno sqlite3 /ruta/secreta")
    monkeypatch.setattr(repositorio, "crear_caso", falla)
    r = client.post("/casos/nuevo", data=datos_validos())
    texto = r.get_data(as_text=True)
    assert r.status_code == 500 and "Ocurrió un problema" in texto
    assert "Traceback" not in texto and "sqlite3" not in texto and "/ruta/secreta" not in texto


def test_logs_no_registran_valores_ingresados(client, datos_validos, caplog):
    caplog.set_level(logging.INFO, logger="kcv")
    client.post("/casos/nuevo", data=datos_validos(edad="999", observaciones="dato-confidencial-xyz"))
    assert "VALIDACION_RECHAZADA" in caplog.text and "edad" in caplog.text
    assert "dato-confidencial-xyz" not in caplog.text


def test_produccion_exige_clave_secreta(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", None)
    with pytest.raises(RuntimeError):
        create_app("production")


def test_produccion_desactiva_depuracion(monkeypatch, tmp_path):
    from cryptography.fernet import Fernet
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "k" * 64)
    monkeypatch.setenv("KCV_DATA_KEY", Fernet.generate_key().decode())
    app = create_app("production", overrides={"SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'p.db').as_posix()}", "KCV_LOG_ARCHIVO": False})
    assert app.debug is False and app.config["SESSION_COOKIE_SECURE"] is True


def test_restriccion_de_base_de_datos_como_segunda_defensa(app):
    """Aunque se saltara el validador, SQLite rechaza una edad fuera de rango."""
    from datetime import date
    from sqlalchemy.exc import IntegrityError
    with app.app_context():
        db.session.add(Caso(codigo="KCV-0999", alias="Directo", edad=500, fecha_registro=date(2024, 1, 1),
                            estado="confirmado", region="zona_sur"))
        with pytest.raises(IntegrityError):
            db.session.commit()
