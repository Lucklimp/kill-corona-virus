"""
Rutas (capa de presentación). No contienen reglas de validación ni SQL:
delegan en validators.py y repositorio.py.
"""

import logging
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from . import reglas, repositorio
from .auth import login_requerido, rol_requerido
from .validators import validar_caso

bp = Blueprint("casos", __name__)
log = logging.getLogger("kcv")

CAMPOS = ("codigo", "alias", "edad", "fecha_registro", "estado", "region", "observaciones")


def _contexto_formulario(valores=None, errores=None):
    return {
        "valores": valores or {},
        "errores": errores or {},
        "reglas": reglas,
        "hoy": date.today().isoformat(),
    }


@bp.get("/")
@login_requerido
def inicio():
    return render_template("index.html", total=repositorio.contar_casos())


@bp.route("/casos/nuevo", methods=["GET", "POST"])
@login_requerido
def nuevo_caso():
    if request.method == "GET":
        return render_template("formulario.html", **_contexto_formulario())

    # Solo se leen los campos esperados; cualquier campo extra se ignora.
    entrada = {campo: request.form.get(campo) for campo in CAMPOS}
    resultado = validar_caso(entrada, codigo_existe=repositorio.codigo_existe)

    if not resultado.es_valido:
        # Se registran los campos con error, nunca los valores enviados.
        log.info("VALIDACION_RECHAZADA | usuario=%s | campos=%s", g.usuario.usuario, sorted(resultado.errores))
        return render_template(
            "formulario.html", **_contexto_formulario(entrada, resultado.errores)
        ), 422

    try:
        caso = repositorio.crear_caso(resultado.datos)
    except repositorio.CodigoDuplicado:
        errores = {"codigo": "Ya existe un caso registrado con ese código."}
        return render_template("formulario.html", **_contexto_formulario(entrada, errores)), 422
    except repositorio.ErrorPersistencia:
        log.error("ERROR_PERSISTENCIA | operacion=crear_caso")
        abort(500)

    log.info("CASO_CREADO | codigo=%s | usuario=%s", caso.codigo, g.usuario.usuario)
    flash(f"Caso {caso.codigo} registrado correctamente.", "exito")
    return redirect(url_for("casos.lista_casos"))  # patrón POST-redirect-GET


@bp.get("/casos")
@login_requerido
def lista_casos():
    # Minimización por rol: la plantilla solo incluye observaciones para el supervisor.
    return render_template("lista.html", casos=repositorio.listar_casos())


@bp.post("/casos/<codigo>/eliminar")
@rol_requerido("supervisor")
def eliminar_caso(codigo):
    if not reglas.CODIGO_PATRON.fullmatch(codigo):
        abort(404)
    if not repositorio.eliminar_caso(codigo):
        abort(404)
    log.info("CASO_ELIMINADO | codigo=%s | usuario=%s", codigo, g.usuario.usuario)
    flash(f"Caso {codigo} eliminado.", "exito")
    return redirect(url_for("casos.lista_casos"))
