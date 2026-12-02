"""
Modelo de datos. Las restricciones de la base de datos repiten las reglas
esenciales como segunda línea de defensa: aunque alguien insertara datos sin
pasar por el validador, SQLite rechazaría valores fuera de rango o de lista.
"""

from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint

from . import reglas
from .cifrado import TextoCifrado

db = SQLAlchemy()


def _en_lista(columna, valores):
    lista = ", ".join(f"'{v}'" for v in valores)  # valores fijos del código, no del usuario
    return f"{columna} IN ({lista})"


class Caso(db.Model):
    __tablename__ = "casos"

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(reglas.CODIGO_LONGITUD), unique=True, nullable=False)
    alias = db.Column(db.String(reglas.ALIAS_MAX), nullable=False)
    edad = db.Column(db.Integer, nullable=False)
    fecha_registro = db.Column(db.Date, nullable=False)
    estado = db.Column(db.String(20), nullable=False)
    region = db.Column(db.String(20), nullable=False)
    # v1.1: cifrada en reposo (el largo de 300 lo controla el validador, porque
    # el texto cifrado es más largo que el original).
    observaciones = db.Column(TextoCifrado, nullable=True)
    creado_en = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        CheckConstraint(
            f"edad BETWEEN {reglas.EDAD_MIN} AND {reglas.EDAD_MAX}", name="ck_edad_rango"
        ),
        CheckConstraint(
            f"length(alias) BETWEEN {reglas.ALIAS_MIN} AND {reglas.ALIAS_MAX}",
            name="ck_alias_longitud",
        ),
        CheckConstraint(_en_lista("estado", reglas.ESTADOS), name="ck_estado_lista"),
        CheckConstraint(_en_lista("region", reglas.REGIONES), name="ck_region_lista"),
        CheckConstraint(f"length(codigo) = {reglas.CODIGO_LONGITUD}", name="ck_codigo_longitud"),
    )

    @property
    def estado_texto(self):
        return reglas.ESTADOS.get(self.estado, self.estado)

    @property
    def region_texto(self):
        return reglas.REGIONES.get(self.region, self.region)


class Usuario(db.Model):
    """Personal autorizado (v1.1, hallazgos D01, D02 y D11)."""

    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    usuario = db.Column(db.String(30), unique=True, nullable=False)
    hash_clave = db.Column(db.String(255), nullable=False)  # scrypt con sal (Werkzeug)
    rol = db.Column(db.String(20), nullable=False)
    activo = db.Column(db.Boolean, nullable=False, default=True)
    intentos_fallidos = db.Column(db.Integer, nullable=False, default=0)
    bloqueado_hasta = db.Column(db.DateTime, nullable=True)  # UTC sin zona horaria

    __table_args__ = (
        CheckConstraint(_en_lista("rol", reglas.ROLES), name="ck_usuario_rol"),
        CheckConstraint("intentos_fallidos >= 0", name="ck_usuario_intentos"),
    )

    @property
    def es_supervisor(self):
        return self.rol == "supervisor"

    @property
    def rol_texto(self):
        return reglas.ROLES.get(self.rol, self.rol)
