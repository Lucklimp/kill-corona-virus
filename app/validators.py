"""
Validación de entradas del lado del servidor.

El servidor es la autoridad: aunque el navegador valide, una petición HTTP
manipulada puede saltarse el HTML, por lo que todas las reglas se aplican aquí.

Cada función valida un campo y devuelve el valor normalizado o lanza
ErrorValidacion. validar_caso() las combina y agrega las reglas de negocio
que dependen de varios campos o de la base de datos.
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime

from . import reglas

CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ErrorValidacion(ValueError):
    """Error con un mensaje apto para mostrar al usuario."""


@dataclass
class Resultado:
    datos: dict = field(default_factory=dict)
    errores: dict = field(default_factory=dict)

    @property
    def es_valido(self):
        return not self.errores


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def _texto(valor):
    """Normaliza: None -> '', elimina espacios en los extremos."""
    if valor is None:
        return ""
    if not isinstance(valor, str):
        raise ErrorValidacion("El valor debe ser texto.")
    return valor.strip()


def _sin_datos_personales(texto, sujeto):
    """sujeto incluye el verbo conjugado, p. ej. 'El alias parece'."""
    for tipo, patron in reglas.PATRONES_DATOS_PERSONALES.items():
        if patron.search(texto):
            raise ErrorValidacion(f"{sujeto} contener un {tipo}. Use solo datos ficticios.")


# ---------------------------------------------------------------------------
# Validaciones por campo (sintácticas + semánticas de un solo campo)
# ---------------------------------------------------------------------------
def validar_codigo(valor):
    codigo = _texto(valor).upper()
    if not codigo:
        raise ErrorValidacion("El código del caso es obligatorio.")
    if len(codigo) != reglas.CODIGO_LONGITUD or not reglas.CODIGO_PATRON.fullmatch(codigo):
        raise ErrorValidacion(
            f"El código debe tener el formato {reglas.CODIGO_EJEMPLO} "
            "(KCV- y 4 dígitos)."
        )
    return codigo


def validar_alias(valor):
    alias = re.sub(r"\s+", " ", _texto(valor))  # colapsa espacios internos
    if not alias:
        raise ErrorValidacion("El alias es obligatorio y no puede contener solo espacios.")
    if len(alias) < reglas.ALIAS_MIN:
        raise ErrorValidacion(f"El alias debe tener al menos {reglas.ALIAS_MIN} caracteres.")
    if len(alias) > reglas.ALIAS_MAX:
        raise ErrorValidacion(f"El alias no puede superar {reglas.ALIAS_MAX} caracteres.")
    if not reglas.ALIAS_PATRON.fullmatch(alias):
        raise ErrorValidacion(
            "El alias solo admite letras, números, espacios, guion y guion bajo."
        )
    _sin_datos_personales(alias, "El alias parece")
    return alias


def validar_edad(valor):
    texto = _texto(valor)
    if not texto:
        raise ErrorValidacion("La edad es obligatoria.")
    if not reglas.EDAD_PATRON.fullmatch(texto):
        raise ErrorValidacion("La edad debe ser un número entero sin decimales ni signos.")
    edad = int(texto)
    if not reglas.EDAD_MIN <= edad <= reglas.EDAD_MAX:
        raise ErrorValidacion(
            f"La edad debe estar entre {reglas.EDAD_MIN} y {reglas.EDAD_MAX} años."
        )
    return edad


def validar_fecha(valor, hoy=None):
    texto = _texto(valor)
    hoy = hoy or date.today()
    if not texto:
        raise ErrorValidacion("La fecha de registro es obligatoria.")
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", texto):
        raise ErrorValidacion("La fecha no es válida. Use el formato AAAA-MM-DD.")
    try:
        # strptime además rechaza fechas inexistentes, como 2024-02-30.
        fecha = datetime.strptime(texto, reglas.FECHA_FORMATO).date()
    except ValueError:
        raise ErrorValidacion("La fecha no es válida. Use el formato AAAA-MM-DD.") from None
    if fecha < reglas.FECHA_MINIMA:
        raise ErrorValidacion(
            f"La fecha no puede ser anterior al {reglas.FECHA_MINIMA.strftime('%d-%m-%Y')}."
        )
    if fecha > hoy:
        raise ErrorValidacion("La fecha de registro no puede ser futura.")
    return fecha


def validar_opcion(valor, permitidas, nombre_campo):
    opcion = _texto(valor)
    if not opcion:
        raise ErrorValidacion(f"Debe seleccionar {nombre_campo}.")
    if opcion not in permitidas:
        # Valor fuera de la lista: solo puede llegar con una petición manipulada.
        raise ErrorValidacion(f"El valor ingresado para {nombre_campo} no está permitido.")
    return opcion


def validar_observaciones(valor):
    texto = _texto(valor)
    if not texto:
        return None  # campo opcional: vacío o solo espacios se guarda como nulo
    if len(texto) > reglas.OBSERVACIONES_MAX:
        raise ErrorValidacion(
            f"Las observaciones no pueden superar {reglas.OBSERVACIONES_MAX} caracteres."
        )
    if CONTROL.search(texto):
        raise ErrorValidacion("Las observaciones contienen caracteres no permitidos.")
    _sin_datos_personales(texto, "Las observaciones parecen")
    return texto


# ---------------------------------------------------------------------------
# Validación completa del formulario + reglas de negocio
# ---------------------------------------------------------------------------
def validar_caso(formulario, codigo_existe=lambda codigo: False, hoy=None):
    """
    Valida todos los campos y devuelve un Resultado con los datos normalizados
    o con un mensaje de error por campo.

    codigo_existe: función inyectada que consulta la base de datos. Se recibe
    como parámetro para que el validador no dependa directamente del ORM.
    """
    hoy = hoy or date.today()
    res = Resultado()
    validadores = {
        "codigo": validar_codigo,
        "alias": validar_alias,
        "edad": validar_edad,
        "fecha_registro": lambda v: validar_fecha(v, hoy),
        "estado": lambda v: validar_opcion(v, reglas.ESTADOS, "el estado"),
        "region": lambda v: validar_opcion(v, reglas.REGIONES, "la región"),
        "observaciones": validar_observaciones,
    }
    for campo, funcion in validadores.items():
        try:
            res.datos[campo] = funcion(formulario.get(campo))
        except ErrorValidacion as error:
            res.errores[campo] = str(error)

    # Reglas de negocio: solo se evalúan si los campos involucrados son válidos.
    if "codigo" in res.datos and codigo_existe(res.datos["codigo"]):
        res.errores["codigo"] = "Ya existe un caso registrado con ese código."

    if res.datos.get("estado") == "recuperado" and "fecha_registro" in res.datos:
        dias = (hoy - res.datos["fecha_registro"]).days
        if dias < reglas.DIAS_MINIMOS_RECUPERADO:
            res.errores["estado"] = (
                f"Un caso solo puede registrarse como recuperado si su fecha tiene "
                f"al menos {reglas.DIAS_MINIMOS_RECUPERADO} días de antigüedad."
            )

    if not res.es_valido:
        res.datos = {}
    return res
