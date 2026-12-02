import pytest
from cryptography.fernet import Fernet
from werkzeug.security import generate_password_hash

from app import create_app
from app.models import Caso, Usuario, db

# Datos de prueba ficticios. La clave de cifrado se genera en cada ejecución.
CLAVE_DATOS = Fernet.generate_key().decode()
CLAVES = {"supervisor1": "Supervisor-Prueba-2026", "registrador1": "Registrador-Prueba-2026"}
ROLES = {"supervisor1": "supervisor", "registrador1": "registrador"}
HASHES = {u: generate_password_hash(c) for u, c in CLAVES.items()}  # se calculan una sola vez


def crear_app_prueba(ruta_db, **extra):
    """Cada prueba usa una base SQLite temporal: nunca toca instance/kcv.db."""
    config = {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{ruta_db.as_posix()}", "KCV_DATA_KEY": CLAVE_DATOS}
    config.update(extra)
    app = create_app("testing", overrides=config)
    with app.app_context():
        db.create_all()
        for usuario, rol in ROLES.items():
            if not db.session.query(Usuario).filter_by(usuario=usuario).first():
                db.session.add(Usuario(usuario=usuario, hash_clave=HASHES[usuario], rol=rol))
        db.session.commit()
    return app


def cliente_con_sesion(app, usuario):
    cliente = app.test_client()
    with app.app_context():
        uid = db.session.query(Usuario).filter_by(usuario=usuario).one().id
    with cliente.session_transaction() as sesion:
        sesion["uid"] = uid
    return cliente


@pytest.fixture
def ruta_db(tmp_path):
    return tmp_path / "kcv_test.db"


@pytest.fixture
def app(ruta_db):
    app = crear_app_prueba(ruta_db)
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture
def client(app):
    """Cliente con sesión de supervisor (ve todos los campos)."""
    return cliente_con_sesion(app, "supervisor1")


@pytest.fixture
def registrador(app):
    return cliente_con_sesion(app, "registrador1")


@pytest.fixture
def anonimo(app):
    return app.test_client()


@pytest.fixture
def contar(app):
    def _contar():
        with app.app_context():
            return db.session.query(Caso).count()
    return _contar


@pytest.fixture
def datos_validos():
    def _datos(**cambios):
        datos = {
            "codigo": "KCV-0100",
            "alias": "Paciente Prueba",
            "edad": "30",
            "fecha_registro": "2024-06-01",
            "estado": "confirmado",
            "region": "zona_centro",
            "observaciones": "Caso de prueba ficticio.",
        }
        datos.update(cambios)
        return datos
    return _datos
