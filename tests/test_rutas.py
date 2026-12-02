"""
Pruebas de integración: envían peticiones HTTP reales a la aplicación,
incluidas peticiones manipuladas que omiten las validaciones del navegador.
"""

import pytest

from app import reglas
from app.models import Caso, db
from tests.conftest import cliente_con_sesion, crear_app_prueba


# ------------------------------------------------------------ A. entradas válidas
def test_registro_valido_redirige_y_aparece_en_lista(client, datos_validos, contar):
    r = client.post("/casos/nuevo", data=datos_validos())
    assert r.status_code == 302 and r.headers["Location"].endswith("/casos")
    assert contar() == 1
    lista = client.get("/casos").get_data(as_text=True)
    assert "KCV-0100" in lista and "Paciente Prueba" in lista


def test_registro_con_opcional_vacio_guarda_nulo(client, app, datos_validos):
    client.post("/casos/nuevo", data=datos_validos(observaciones="   "))
    with app.app_context():
        assert db.session.query(Caso).one().observaciones is None


def test_lista_vacia_muestra_mensaje(client):
    assert "Aún no hay casos registrados." in client.get("/casos").get_data(as_text=True)


def test_codigo_en_minusculas_se_normaliza(client, app, datos_validos):
    client.post("/casos/nuevo", data=datos_validos(codigo="kcv-0555"))
    with app.app_context():
        assert db.session.query(Caso).one().codigo == "KCV-0555"


def test_persistencia_entre_reinicios(ruta_db, datos_validos):
    primera = crear_app_prueba(ruta_db)
    cliente_con_sesion(primera, "supervisor1").post("/casos/nuevo", data=datos_validos())
    segunda = crear_app_prueba(ruta_db)  # simula cerrar y volver a abrir la aplicación
    assert "KCV-0100" in cliente_con_sesion(segunda, "supervisor1").get("/casos").get_data(as_text=True)


# ----------------------------------------------------------- B. entradas inválidas
CASOS_INVALIDOS = [
    ({"alias": ""}, "El alias es obligatorio"),
    ({"alias": "     "}, "no puede contener solo espacios"),
    ({"edad": "treinta"}, "número entero"),
    ({"edad": "30.5"}, "número entero"),
    ({"edad": "121"}, "entre 0 y 120"),
    ({"edad": "-1"}, "número entero"),
    ({"fecha_registro": "2024-02-30"}, "La fecha no es válida"),
    ({"fecha_registro": "01/06/2024"}, "La fecha no es válida"),
    ({"fecha_registro": "2099-01-01"}, "no puede ser futura"),
    ({"estado": "aprobado"}, "no está permitido"),
    ({"region": "marte"}, "no está permitido"),
    ({"alias": "ab"}, "al menos 3"),
    ({"alias": "a" * 31}, "no puede superar 30"),
    ({"observaciones": "x" * 301}, "no pueden superar 300"),
    ({"codigo": "KCV-12"}, "formato KCV-0001"),
    ({"observaciones": "Paciente con RUT 12.345.678-9"}, "parecen contener un RUT"),
]


@pytest.mark.parametrize("cambio, mensaje", CASOS_INVALIDOS)
def test_entrada_invalida_no_crea_registro(client, datos_validos, contar, cambio, mensaje):
    r = client.post("/casos/nuevo", data=datos_validos(**cambio))
    assert r.status_code == 422
    assert mensaje in r.get_data(as_text=True)
    assert contar() == 0


def test_codigo_duplicado(client, datos_validos, contar):
    client.post("/casos/nuevo", data=datos_validos())
    r = client.post("/casos/nuevo", data=datos_validos(alias="Otro Alias"))
    assert r.status_code == 422
    assert "Ya existe un caso registrado con ese código." in r.get_data(as_text=True)
    assert contar() == 1


# ------------------------------------------- C. peticiones manipuladas y bordes
def test_peticion_sin_campos_omitiendo_el_navegador(client, contar):
    r = client.post("/casos/nuevo", data={})  # sin required ni maxlength del HTML
    assert r.status_code == 422 and contar() == 0


def test_campo_extra_inyectado_es_ignorado(client, app, datos_validos):
    client.post("/casos/nuevo", data=datos_validos(id="999", creado_en="1900-01-01"))
    with app.app_context():
        caso = db.session.query(Caso).one()
        assert caso.id != 999 and caso.creado_en.year != 1900


def test_bordes_validos_se_guardan(client, contar, datos_validos):
    r = client.post("/casos/nuevo", data=datos_validos(
        edad=str(reglas.EDAD_MAX), alias="a" * reglas.ALIAS_MAX,
        observaciones="y" * reglas.OBSERVACIONES_MAX, fecha_registro="2019-12-01"))
    assert r.status_code == 302 and contar() == 1


def test_valores_previos_se_conservan_tras_error(client, datos_validos):
    html = client.post("/casos/nuevo", data=datos_validos(edad="999")).get_data(as_text=True)
    assert 'value="Paciente Prueba"' in html  # el usuario no pierde lo escrito
