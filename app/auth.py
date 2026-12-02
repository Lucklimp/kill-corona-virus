"""
Autenticación y autorización (v1.1).

- Contraseñas con hash scrypt y sal aleatoria (Werkzeug); nunca reversibles.
- Bloqueo temporal tras 5 intentos fallidos (fuerza bruta).
- Sesión renovada al iniciar sesión (fijación de sesión) y con vencimiento.
- Permisos verificados en el servidor en cada ruta (denegación por defecto).
"""

import logging
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from . import reglas, repositorio
from .models import Usuario

bp = Blueprint("auth", __name__)
log = logging.getLogger("kcv")

# Hash de referencia: si el usuario no existe se verifica igual contra él, para
# que el tiempo de respuesta no revele qué nombres de usuario existen.
_HASH_SIMULADO = generate_password_hash("usuario-inexistente-kcv")
MENSAJE_GENERICO = "Usuario o contraseña incorrectos."


def _ahora():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ClaveInvalida(ValueError):
    pass


def validar_clave(usuario, clave):
    if not reglas.CLAVE_MIN <= len(clave) <= reglas.CLAVE_MAX:
        raise ClaveInvalida(f"La contraseña debe tener entre {reglas.CLAVE_MIN} y {reglas.CLAVE_MAX} caracteres.")
    if usuario.lower() in clave.lower():
        raise ClaveInvalida("La contraseña no puede contener el nombre de usuario.")
    if clave.lower() in reglas.CLAVES_COMUNES or len(set(clave)) < 4:
        raise ClaveInvalida("La contraseña es demasiado común o repetitiva.")


def crear_usuario(usuario, clave, rol):
    usuario = (usuario or "").strip().lower()
    if not reglas.USUARIO_PATRON.fullmatch(usuario):
        raise ClaveInvalida("El usuario debe tener 3 a 30 caracteres: letras minúsculas, dígitos, punto o guion bajo.")
    if rol not in reglas.ROLES:
        raise ClaveInvalida("Rol no válido.")
    if repositorio.obtener_usuario(usuario):
        raise ClaveInvalida("El usuario ya existe.")
    validar_clave(usuario, clave)
    nuevo = Usuario(usuario=usuario, hash_clave=generate_password_hash(clave), rol=rol)
    repositorio.agregar(nuevo)
    log.info("USUARIO_CREADO | usuario=%s | rol=%s", usuario, rol)
    return nuevo


def autenticar(usuario, clave):
    """Devuelve (usuario | None, mensaje). Nunca registra la contraseña."""
    nombre = (usuario or "").strip().lower()[:30]
    cuenta = repositorio.obtener_usuario(nombre) if reglas.USUARIO_PATRON.fullmatch(nombre) else None
    if cuenta is None:
        check_password_hash(_HASH_SIMULADO, clave or "")
        log.warning("LOGIN_FALLIDO | usuario=desconocido")
        return None, MENSAJE_GENERICO
    if cuenta.bloqueado_hasta and cuenta.bloqueado_hasta > _ahora():
        log.warning("LOGIN_BLOQUEADO | usuario=%s", cuenta.usuario)
        return None, "Cuenta bloqueada temporalmente por intentos fallidos. Intente más tarde."
    if not cuenta.activo or not check_password_hash(cuenta.hash_clave, clave or ""):
        cuenta.intentos_fallidos += 1
        if cuenta.intentos_fallidos >= reglas.MAX_INTENTOS_LOGIN:
            cuenta.bloqueado_hasta = _ahora() + timedelta(minutes=reglas.MINUTOS_BLOQUEO)
            cuenta.intentos_fallidos = 0
            log.warning("CUENTA_BLOQUEADA | usuario=%s | minutos=%s", cuenta.usuario, reglas.MINUTOS_BLOQUEO)
        else:
            log.warning("LOGIN_FALLIDO | usuario=%s | intento=%s", cuenta.usuario, cuenta.intentos_fallidos)
        repositorio.guardar()
        return None, MENSAJE_GENERICO
    cuenta.intentos_fallidos = 0
    cuenta.bloqueado_hasta = None
    repositorio.guardar()
    log.info("LOGIN_OK | usuario=%s | rol=%s", cuenta.usuario, cuenta.rol)
    return cuenta, None


@bp.before_app_request
def cargar_usuario():
    id_usuario = session.get("uid")
    cuenta = repositorio.obtener_usuario_por_id(id_usuario) if id_usuario else None
    g.usuario = cuenta if cuenta is not None and cuenta.activo else None


def login_requerido(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if g.get("usuario") is None:
            return redirect(url_for("auth.login"))
        return vista(*args, **kwargs)
    return envoltura


def rol_requerido(rol):
    def decorador(vista):
        @wraps(vista)
        @login_requerido
        def envoltura(*args, **kwargs):
            if g.usuario.rol != rol:
                log.warning("ACCESO_DENEGADO | usuario=%s | ruta=%s", g.usuario.usuario, request.path)
                abort(403)
            return vista(*args, **kwargs)
        return envoltura
    return decorador


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")
    cuenta, mensaje = autenticar(request.form.get("usuario"), request.form.get("clave"))
    if cuenta is None:
        return render_template("login.html", error=mensaje, usuario=(request.form.get("usuario") or "")[:30]), 401
    session.clear()  # evita fijación de sesión: se descarta cualquier sesión previa
    session["uid"] = cuenta.id
    session.permanent = True  # vence según PERMANENT_SESSION_LIFETIME
    return redirect(url_for("casos.inicio"))


@bp.post("/logout")
def logout():
    if g.get("usuario"):
        log.info("LOGOUT | usuario=%s", g.usuario.usuario)
    session.clear()
    flash("Sesión cerrada.", "exito")
    return redirect(url_for("auth.login"))
