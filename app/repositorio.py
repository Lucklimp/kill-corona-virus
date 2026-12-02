"""
Capa de acceso a datos. Las rutas no escriben consultas: llaman a estas
funciones, que usan el ORM (consultas parametrizadas, sin concatenar texto
del usuario en SQL).
"""

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from .models import Caso, db


class ErrorPersistencia(Exception):
    """Error de base de datos traducido a un mensaje genérico."""


class CodigoDuplicado(ErrorPersistencia):
    """El código ya existe (la restricción UNIQUE de la base lo detectó)."""


def codigo_existe(codigo):
    return db.session.execute(
        db.select(Caso.id).where(Caso.codigo == codigo)
    ).first() is not None


def crear_caso(datos):
    caso = Caso(**datos)
    db.session.add(caso)
    try:
        db.session.commit()
    except IntegrityError as error:
        db.session.rollback()
        # Cubre la condición de carrera: dos envíos simultáneos del mismo código.
        if "casos.codigo" in str(error.orig):
            raise CodigoDuplicado() from error
        raise ErrorPersistencia() from error
    except SQLAlchemyError as error:
        db.session.rollback()
        raise ErrorPersistencia() from error
    return caso


def listar_casos():
    return db.session.execute(
        db.select(Caso).order_by(Caso.fecha_registro.desc(), Caso.id.desc())
    ).scalars().all()


def contar_casos():
    return db.session.execute(db.select(db.func.count(Caso.id))).scalar_one()


# --------------------------------------------------------------- v1.1
def eliminar_caso(codigo):
    """Supresión de un caso (p. ej., si se ingresó un dato personal por error)."""
    caso = db.session.execute(db.select(Caso).where(Caso.codigo == codigo)).scalar_one_or_none()
    if caso is None:
        return False
    db.session.delete(caso)
    try:
        db.session.commit()
    except SQLAlchemyError as error:
        db.session.rollback()
        raise ErrorPersistencia() from error
    return True


def obtener_usuario(usuario):
    from .models import Usuario
    return db.session.execute(db.select(Usuario).where(Usuario.usuario == usuario)).scalar_one_or_none()


def obtener_usuario_por_id(id_usuario):
    from .models import Usuario
    return db.session.get(Usuario, id_usuario)


def guardar():
    try:
        db.session.commit()
    except SQLAlchemyError as error:
        db.session.rollback()
        raise ErrorPersistencia() from error


def agregar(objeto):
    db.session.add(objeto)
    guardar()
