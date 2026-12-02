"""
Reglas de validación de Kill Corona Virus.

Este módulo es la única fuente de verdad para límites, formatos y valores
permitidos. Lo usan el validador del servidor, el modelo de base de datos y
las plantillas HTML, de modo que una regla se cambia en un solo lugar.
"""

import re
from datetime import date

# --- Código del caso -------------------------------------------------------
# Formato: KCV- seguido de exactamente 4 dígitos (ej.: KCV-0001).
CODIGO_PATRON = re.compile(r"KCV-[0-9]{4}")
CODIGO_EJEMPLO = "KCV-0001"
CODIGO_LONGITUD = 8

# --- Alias ficticio --------------------------------------------------------
# Solo letras (incluye tildes y ñ), dígitos, espacio, guion y guion bajo.
ALIAS_MIN = 3
ALIAS_MAX = 30
ALIAS_PATRON = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 _-]+")

# --- Edad simulada ---------------------------------------------------------
EDAD_MIN = 0
EDAD_MAX = 120
EDAD_PATRON = re.compile(r"[0-9]{1,3}")  # solo dígitos ASCII (\d acepta dígitos de otros alfabetos)

# --- Fecha ficticia de registro --------------------------------------------
FECHA_FORMATO = "%Y-%m-%d"  # formato que envía <input type="date">
# Regla de negocio: no se aceptan fechas anteriores al inicio de la pandemia
# (primeros casos reportados en diciembre de 2019) ni fechas futuras.
FECHA_MINIMA = date(2019, 12, 1)

# --- Estado del caso (lista controlada) -------------------------------------
ESTADOS = {
    "sospechoso": "Sospechoso",
    "confirmado": "Confirmado",
    "en_seguimiento": "En seguimiento",
    "recuperado": "Recuperado",
    "descartado": "Descartado",
}
# Regla de negocio ficticia del ejercicio: un caso solo puede registrarse
# como "recuperado" si su fecha de registro tiene al menos 14 días.
DIAS_MINIMOS_RECUPERADO = 14

# --- Región o zona simulada (lista controlada) -------------------------------
REGIONES = {
    "zona_norte": "Zona Norte",
    "zona_centro": "Zona Centro",
    "zona_sur": "Zona Sur",
    "zona_austral": "Zona Austral",
}

# --- Observaciones (opcional) ----------------------------------------------
OBSERVACIONES_MAX = 300

# --- Protección de datos personales ----------------------------------------
# Regla ética y de negocio: el sistema trabaja solo con datos ficticios, por
# lo que se rechazan textos con apariencia de RUT, correo o teléfono.
# v1.1: se amplió la detección tras el análisis dinámico (hallazgos D08a y D08b):
# ahora se reconoce el RUT sin puntos ni guion y cualquier número con prefijo +56.
PATRONES_DATOS_PERSONALES = {
    "RUT": re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b|\b\d{7,8}[\dkK]\b"),
    "correo electrónico": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "teléfono": re.compile(r"(\+?56\s?)?\b9\s?\d{4}\s?\d{4}\b|\+56(\s?\d){8,9}\b"),
}

# --- Autenticación (v1.1) ---------------------------------------------------
USUARIO_PATRON = re.compile(r"[a-z0-9_.]{3,30}")
CLAVE_MIN = 12          # longitud mínima de contraseña del personal
CLAVE_MAX = 128
CLAVES_COMUNES = {"contraseña123", "password1234", "123456789012", "qwertyuiop12", "killcoronavirus"}
ROLES = {
    "registrador": "Registrador",   # registra casos y ve la lista sin observaciones
    "supervisor": "Supervisor",     # además ve observaciones y puede suprimir casos
}
MAX_INTENTOS_LOGIN = 5
MINUTOS_BLOQUEO = 15
MINUTOS_SESION = 30
