"""
Configuración separada por entorno. Los secretos se leen desde variables de
entorno (o un archivo .env local que nunca se sube al repositorio).
"""

import os
import secrets
from datetime import timedelta


class Config:
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    DEBUG = False  # el depurador queda apagado salvo que se active explícitamente
    TESTING = False
    MAX_CONTENT_LENGTH = 16 * 1024  # 16 KB: el formulario nunca necesita más
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    WTF_CSRF_TIME_LIMIT = 3600  # el token CSRF vence en 1 hora
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)  # v1.1: la sesión vence
    BASE_DATOS = "kcv.db"


class DevelopmentConfig(Config):
    # Si no hay clave en el entorno, se genera una aleatoria en cada arranque.
    # Así nunca queda una clave escrita en el código.
    SECRET_KEY = os.environ.get("KCV_SECRET_KEY") or secrets.token_hex(32)
    DEBUG = os.environ.get("KCV_DEBUG") == "1"  # opt-in, solo en el equipo local


class ProductionConfig(Config):
    SECRET_KEY = os.environ.get("KCV_SECRET_KEY")
    SESSION_COOKIE_SECURE = True  # requiere HTTPS en un despliegue real

    @classmethod
    def verificar(cls):
        if not cls.SECRET_KEY or len(cls.SECRET_KEY) < 32:
            raise RuntimeError(
                "En producción debe definir KCV_SECRET_KEY con al menos 32 caracteres."
            )
        if not os.environ.get("KCV_DATA_KEY"):
            raise RuntimeError("En producción debe definir KCV_DATA_KEY (clave de cifrado de datos).")


class TestingConfig(Config):
    TESTING = True
    # v1.1 (hallazgo Bandit B105): ya no hay una clave escrita en el código.
    SECRET_KEY = secrets.token_hex(32)
    WTF_CSRF_ENABLED = False  # se activa explícitamente en la prueba de CSRF
    BASE_DATOS = "kcv_test.db"


CONFIGURACIONES = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
