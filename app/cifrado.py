"""
Cifrado en reposo de las observaciones (v1.1, hallazgo L03).

Las observaciones son el único campo de texto libre: es donde con más
probabilidad podría quedar un dato sensible. Se cifran con Fernet
(AES-128-CBC + HMAC-SHA256, biblioteca cryptography), de modo que quien
copie o lea directamente kcv.db no vea su contenido. No se implementa
criptografía propia.
"""

import os

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app
from sqlalchemy.types import Text, TypeDecorator


class ErrorDescifrado(Exception):
    """El dato no pudo descifrarse (clave incorrecta o dato alterado)."""


def cargar_clave(app, produccion=False):
    """
    Orden de búsqueda: configuración -> variable KCV_DATA_KEY -> archivo local.
    En producción la clave debe venir del entorno; en desarrollo se genera una
    sola vez en instance/kcv_data.key con permisos 0600.
    """
    clave = app.config.get("KCV_DATA_KEY") or os.environ.get("KCV_DATA_KEY")
    if not clave:
        if produccion:
            raise RuntimeError("En producción debe definir KCV_DATA_KEY (clave Fernet).")
        ruta = os.path.join(app.instance_path, "kcv_data.key")
        if not os.path.exists(ruta):
            descriptor = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "wb") as archivo:
                archivo.write(Fernet.generate_key())
        with open(ruta, "rb") as archivo:
            clave = archivo.read().strip()
    app.extensions["kcv_fernet"] = Fernet(clave)


def _fernet():
    return current_app.extensions["kcv_fernet"]


class TextoCifrado(TypeDecorator):
    """Columna que se guarda cifrada y se entrega descifrada a la aplicación."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, valor, dialecto):
        if valor is None:
            return None
        return _fernet().encrypt(valor.encode("utf-8")).decode("ascii")

    def process_result_value(self, valor, dialecto):
        if valor is None:
            return None
        try:
            return _fernet().decrypt(valor.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError) as error:
            raise ErrorDescifrado() from error
