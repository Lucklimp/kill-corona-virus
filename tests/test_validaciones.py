"""
Pruebas unitarias del validador (sin servidor ni base de datos).
Cubren casos válidos, inválidos y de borde para cada campo.
"""

from datetime import date, timedelta

import pytest

from app import reglas
from app.validators import (
    ErrorValidacion, validar_alias, validar_caso, validar_codigo, validar_edad,
    validar_fecha, validar_observaciones, validar_opcion,
)

HOY = date(2026, 9, 14)


# --------------------------------------------------------------- edad (rango)
@pytest.mark.parametrize("valor, esperado", [
    ("0", 0),        # mínimo permitido
    ("1", 1),        # justo sobre el mínimo
    ("119", 119),    # justo bajo el máximo
    ("120", 120),    # máximo permitido
    (" 35 ", 35),    # se normalizan espacios externos
])
def test_edad_valida_y_limites(valor, esperado):
    assert validar_edad(valor) == esperado


@pytest.mark.parametrize("valor", [
    "-1",     # inmediatamente bajo el mínimo
    "121",    # inmediatamente sobre el máximo
    "abc",    # letras
    "35.5",   # decimal
    "3e1",    # notación científica
    "+5",     # signo
    "١٢",     # dígitos no ASCII que int() aceptaría
    "",       # vacío
    "   ",    # solo espacios
    "1000",   # más de 3 dígitos
])
def test_edad_invalida(valor):
    with pytest.raises(ErrorValidacion):
        validar_edad(valor)


# ------------------------------------------------------------ alias (longitud)
def test_alias_limites_de_longitud():
    assert validar_alias("a" * reglas.ALIAS_MIN) == "aaa"                  # exacto mínimo
    assert len(validar_alias("a" * reglas.ALIAS_MAX)) == reglas.ALIAS_MAX  # exacto máximo
    with pytest.raises(ErrorValidacion):
        validar_alias("a" * (reglas.ALIAS_MIN - 1))                          # 1 bajo el mínimo
    with pytest.raises(ErrorValidacion):
        validar_alias("a" * (reglas.ALIAS_MAX + 1))                          # 1 sobre el máximo


def test_alias_normaliza_espacios_y_acepta_tildes():
    assert validar_alias("  Caso    Ñandú  ") == "Caso Ñandú"


@pytest.mark.parametrize("valor", ["", "     ", "<script>", "Caso'; DROP", "Alias@demo", "12.345.678-9"])
def test_alias_invalido(valor):
    with pytest.raises(ErrorValidacion):
        validar_alias(valor)


# ------------------------------------------------------------- código (formato)
def test_codigo_valido_y_normalizado():
    assert validar_codigo("KCV-0001") == "KCV-0001"
    assert validar_codigo(" kcv-0042 ") == "KCV-0042"


@pytest.mark.parametrize("valor", ["", "KCV-001", "KCV-00001", "ABC-0001", "KCV0001", "KCV-00a1", "KCV-١٢٣٤"])
def test_codigo_invalido(valor):
    with pytest.raises(ErrorValidacion):
        validar_codigo(valor)


# ---------------------------------------------------------- fecha (formato/regla)
@pytest.mark.parametrize("valor", [
    "2019-12-01",           # límite inferior permitido
    "2024-02-29",           # año bisiesto
    HOY.isoformat(),        # límite superior: hoy
])
def test_fecha_valida(valor):
    assert validar_fecha(valor, hoy=HOY).isoformat() == valor


@pytest.mark.parametrize("valor", [
    "2019-11-30",                              # un día antes del mínimo
    (HOY + timedelta(days=1)).isoformat(),     # un día en el futuro
    "2024-02-30",                              # fecha inexistente
    "2023-02-29",                              # no bisiesto
    "15-03-2024",                              # formato incorrecto
    "2024-3-5",                                # sin ceros a la izquierda
    "mañana", "",
])
def test_fecha_invalida(valor):
    with pytest.raises(ErrorValidacion):
        validar_fecha(valor, hoy=HOY)


# ------------------------------------------------------ valores permitidos (listas)
@pytest.mark.parametrize("valor", list(reglas.ESTADOS))
def test_estados_permitidos(valor):
    assert validar_opcion(valor, reglas.ESTADOS, "el estado") == valor


@pytest.mark.parametrize("valor", ["aprobado", "Confirmado", "confirmado' OR '1'='1", ""])
def test_estado_fuera_de_lista(valor):
    with pytest.raises(ErrorValidacion):
        validar_opcion(valor, reglas.ESTADOS, "el estado")


def test_region_fuera_de_lista():
    with pytest.raises(ErrorValidacion):
        validar_opcion("region_metropolitana", reglas.REGIONES, "la región")


# ---------------------------------------------------- observaciones (opcional)
def test_observaciones_vacias_o_espacios_se_guardan_como_nulo():
    assert validar_observaciones("") is None
    assert validar_observaciones("     ") is None


def test_observaciones_limite_exacto_y_uno_mas():
    assert len(validar_observaciones("x" * reglas.OBSERVACIONES_MAX)) == reglas.OBSERVACIONES_MAX
    with pytest.raises(ErrorValidacion):
        validar_observaciones("x" * (reglas.OBSERVACIONES_MAX + 1))


@pytest.mark.parametrize("valor", [
    "Contactar a ana@correo.cl",     # correo
    "RUT 12.345.678-9",              # RUT
    "Llamar al +56 9 1234 5678",     # teléfono
    "texto\x00oculto",               # carácter de control
])
def test_observaciones_rechaza_datos_personales_y_control(valor):
    with pytest.raises(ErrorValidacion):
        validar_observaciones(valor)


def test_observaciones_acepta_caracteres_especiales_como_texto():
    texto = "Síntomas leves: fiebre & tos <leve> ¡ok!"
    assert validar_observaciones(texto) == texto


# ------------------------------------------------------------ reglas de negocio
def _caso(**cambios):
    base = {"codigo": "KCV-0100", "alias": "Caso Uno", "edad": "40", "fecha_registro": "2024-01-10",
            "estado": "confirmado", "region": "zona_sur", "observaciones": ""}
    base.update(cambios)
    return base


def test_caso_completo_valido():
    res = validar_caso(_caso(), hoy=HOY)
    assert res.es_valido
    assert res.datos["edad"] == 40 and res.datos["observaciones"] is None


def test_codigo_duplicado_es_rechazado():
    res = validar_caso(_caso(), codigo_existe=lambda c: c == "KCV-0100", hoy=HOY)
    assert "codigo" in res.errores and res.datos == {}


def test_recuperado_requiere_14_dias():
    hace_13 = (HOY - timedelta(days=13)).isoformat()
    hace_14 = (HOY - timedelta(days=14)).isoformat()
    assert "estado" in validar_caso(_caso(estado="recuperado", fecha_registro=hace_13), hoy=HOY).errores
    assert validar_caso(_caso(estado="recuperado", fecha_registro=hace_14), hoy=HOY).es_valido


def test_todos_los_campos_vacios_reportan_cada_error():
    res = validar_caso({}, hoy=HOY)
    assert set(res.errores) == {"codigo", "alias", "edad", "fecha_registro", "estado", "region"}
