"""
Punto de entrada para el servidor de desarrollo local.
Uso: python run.py   (escucha solo en 127.0.0.1, no exponer a Internet)
"""
from dotenv import load_dotenv

load_dotenv()  # carga .env local antes de crear la aplicación

from app import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
