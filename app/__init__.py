"""
Fábrica de la aplicación Kill Corona Virus (uso académico, datos ficticios).
"""

import logging
import os
from datetime import date
from logging.handlers import RotatingFileHandler

import click
from flask import Flask, render_template
from flask_wtf.csrf import CSRFError, CSRFProtect

from .cifrado import ErrorDescifrado, cargar_clave
from .config import CONFIGURACIONES, ProductionConfig
from .models import db

csrf = CSRFProtect()
log = logging.getLogger("kcv")


def create_app(nombre_config=None, overrides=None):
    nombre_config = nombre_config or os.environ.get("KCV_ENV", "development")
    configuracion = CONFIGURACIONES.get(nombre_config)
    if configuracion is None:
        raise RuntimeError(f"Entorno de configuración desconocido: {nombre_config}")
    if configuracion is ProductionConfig:
        ProductionConfig.verificar()

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(configuracion)
    if overrides:
        app.config.update(overrides)

    if not app.testing:
        # v1.1 (hallazgos L01 y L02): todo archivo nuevo (base, logs, clave) se
        # crea legible solo por el usuario que ejecuta la aplicación.
        os.umask(0o077)
    os.makedirs(app.instance_path, exist_ok=True)
    _restringir(app.instance_path, 0o700)
    cargar_clave(app, produccion=configuracion is ProductionConfig)
    app.config.setdefault(
        "SQLALCHEMY_DATABASE_URI",
        "sqlite:///" + os.path.join(app.instance_path, app.config["BASE_DATOS"]).replace("\\", "/"),
    )

    _configurar_logs(app)
    db.init_app(app)
    csrf.init_app(app)

    from .auth import bp as bp_auth
    from .routes import bp
    app.register_blueprint(bp_auth)
    app.register_blueprint(bp)

    ruta_db = app.config["SQLALCHEMY_DATABASE_URI"].replace("sqlite:///", "", 1)
    _restringir(ruta_db, 0o600)

    _registrar_errores(app)
    _registrar_cabeceras(app)
    _registrar_comandos(app)
    return app


def _configurar_logs(app):
    """Bitácora de eventos: registra acciones y resultados, nunca los valores ingresados."""
    if app.testing or log.handlers or not app.config.get("KCV_LOG_ARCHIVO", True):
        return
    carpeta = os.path.join(app.root_path, "..", "logs")
    os.makedirs(carpeta, exist_ok=True)
    manejador = RotatingFileHandler(
        os.path.join(carpeta, "kcv.log"), maxBytes=200_000, backupCount=3, encoding="utf-8"
    )
    manejador.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    log.addHandler(manejador)
    log.setLevel(logging.INFO)
    _restringir(manejador.baseFilename, 0o600)


def _registrar_errores(app):
    """Mensajes útiles para el usuario sin exponer trazas ni detalles internos."""

    def pagina(titulo, mensaje, codigo):
        return render_template("error.html", titulo=titulo, mensaje=mensaje), codigo

    @app.errorhandler(CSRFError)
    def csrf_invalido(error):
        log.warning("CSRF_RECHAZADO | motivo=%s", error.description)
        return pagina("Solicitud no válida",
                      "El formulario expiró o no es válido. Recargue la página e intente nuevamente.", 400)

    @app.errorhandler(400)
    def solicitud_incorrecta(error):
        return pagina("Solicitud no válida", "La solicitud no pudo procesarse.", 400)

    @app.errorhandler(403)
    def prohibido(error):
        return pagina("Acceso denegado", "Su perfil no tiene permiso para realizar esta acción.", 403)

    @app.errorhandler(ErrorDescifrado)
    def error_descifrado(error):
        log.error("ERROR_DESCIFRADO | revise KCV_DATA_KEY")
        return pagina("Error interno", "Ocurrió un problema. Intente más tarde.", 500)

    @app.errorhandler(404)
    def no_encontrado(error):
        return pagina("Página no encontrada", "La dirección solicitada no existe.", 404)

    @app.errorhandler(405)
    def metodo_no_permitido(error):
        return pagina("Método no permitido", "Esta acción no está disponible.", 405)

    @app.errorhandler(413)
    def demasiado_grande(error):
        return pagina("Solicitud demasiado grande", "Los datos enviados superan el tamaño permitido.", 413)

    @app.errorhandler(500)
    def error_interno(error):
        log.error("ERROR_INTERNO | %s", type(error).__name__)
        return pagina("Error interno", "Ocurrió un problema. Intente más tarde.", 500)


def _registrar_cabeceras(app):
    @app.after_request
    def cabeceras_seguridad(respuesta):
        respuesta.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "form-action 'self'; frame-ancestors 'none'; base-uri 'self'"
        )
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["X-Frame-Options"] = "DENY"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        if respuesta.mimetype == "text/html":
            # v1.1 (hallazgo D03 y aviso PYSEC-2026-2151): las páginas con datos
            # no deben quedar en la caché del navegador ni de un proxy.
            respuesta.headers["Cache-Control"] = "no-store, max-age=0"
            respuesta.headers["Pragma"] = "no-cache"
            respuesta.headers["Vary"] = "Cookie"
        return respuesta


def _registrar_comandos(app):
    @app.cli.command("init-db")
    def init_db():
        """Crea las tablas de la base de datos si no existen."""
        db.create_all()
        _restringir(app.config["SQLALCHEMY_DATABASE_URI"].replace("sqlite:///", "", 1), 0o600)
        click.echo(f"Base de datos lista: {app.config['SQLALCHEMY_DATABASE_URI']}")

    @app.cli.command("crear-usuario")
    @click.argument("usuario")
    @click.option("--rol", type=click.Choice(["registrador", "supervisor"]), default="registrador")
    def crear_usuario_cli(usuario, rol):
        """Crea un usuario del personal; la contraseña se pide sin mostrarla."""
        from .auth import ClaveInvalida, crear_usuario

        db.create_all()
        clave = click.prompt("Contraseña (mínimo 12 caracteres)", hide_input=True, confirmation_prompt=True)
        try:
            crear_usuario(usuario, clave, rol)
        except ClaveInvalida as error:
            raise click.ClickException(str(error))
        click.echo(f"Usuario {usuario.lower()} creado con rol {rol}.")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Agrega casos de demostración 100 % ficticios (no duplica)."""
        from . import repositorio
        from .validators import validar_caso

        db.create_all()
        demo = [
            {"codigo": "KCV-0001", "alias": "Paciente Alfa", "edad": "34", "fecha_registro": "2024-03-10",
             "estado": "recuperado", "region": "zona_centro", "observaciones": "Caso ficticio de demostración."},
            {"codigo": "KCV-0002", "alias": "Paciente Beta", "edad": "67", "fecha_registro": "2024-05-22",
             "estado": "confirmado", "region": "zona_sur", "observaciones": ""},
            {"codigo": "KCV-0003", "alias": "Caso Gamma", "edad": "8", "fecha_registro": "2025-01-15",
             "estado": "descartado", "region": "zona_norte", "observaciones": "Sin síntomas simulados."},
            {"codigo": "KCV-0004", "alias": "Caso Delta", "edad": "45", "fecha_registro": date.today().isoformat(),
             "estado": "sospechoso", "region": "zona_austral", "observaciones": ""},
        ]
        creados = 0
        for caso in demo:
            res = validar_caso(caso, codigo_existe=repositorio.codigo_existe)
            if res.es_valido:  # los datos de demo pasan por el mismo validador
                repositorio.crear_caso(res.datos)
                creados += 1
        click.echo(f"Casos ficticios agregados: {creados} (total: {repositorio.contar_casos()})")


def _restringir(ruta, modo):
    """Aplica permisos restrictivos (en Windows solo tiene efecto parcial; ver guía)."""
    try:
        if ruta and os.path.exists(ruta):
            os.chmod(ruta, modo)
    except OSError:
        log.warning("PERMISOS_NO_APLICADOS | ruta=%s", os.path.basename(ruta))
