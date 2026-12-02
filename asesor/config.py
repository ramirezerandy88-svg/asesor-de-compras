"""Configuración: lee el .env y define las constantes del programa (rutas, claves, umbrales)."""
import os
import re
from pathlib import Path

from dotenv import load_dotenv


_BASE = Path(__file__).resolve().parent.parent
_ENV_ENCONTRADO = next((p for p in (_BASE / ".env", _BASE / "env", _BASE / ".env.txt") if p.exists()), None)
ENV_PATH = _ENV_ENCONTRADO or (_BASE / ".env")      # aquí se guarda lo que pida el asistente


if _ENV_ENCONTRADO:
    load_dotenv(_ENV_ENCONTRADO, override=True)


# CONFIGURACIÓN
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "")      # una sola key para las dos APIs de RapidAPI

# Otras tiendas de México (Liverpool, Coppel, Walmart, Mercado Libre...) vía Google Shopping: API «Real-Time Product Search»
TIENDAS_HOST = os.getenv("TIENDAS_HOST", "real-time-product-search.p.rapidapi.com")
TIENDAS_PAIS = os.getenv("TIENDAS_PAIS", "mx")
TIENDAS_IDIOMA = os.getenv("TIENDAS_IDIOMA", "es")
TIENDAS_TIMEOUT = int(os.getenv("TIENDAS_TIMEOUT", "30"))       # segundos que se espera antes de rendirse
TIENDAS_ACTIVO = os.getenv("USAR_TIENDAS", "1") != "0"          # pon USAR_TIENDAS=0 en el .env para buscar solo en Amazon
CACHE_TIENDAS_MIN = int(os.getenv("CACHE_TIENDAS_MIN", "720"))  # su plan gratis también es de 100 consultas al mes

AMAZON_HOST = os.getenv("AMAZON_HOST", "real-time-amazon-data.p.rapidapi.com")
AMAZON_COUNTRY = os.getenv("AMAZON_COUNTRY", "MX")
CACHE_AMAZON_MIN = int(os.getenv("CACHE_AMAZON_MIN", "720"))
RESERVA_CUOTA = int(os.getenv("RESERVA_CUOTA", "10"))

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
MODELO_ENV = os.getenv("OLLAMA_MODEL", "").strip()
BASE_DIR = Path(__file__).resolve().parent.parent
_db = Path(os.getenv("DB_NAME", "mercadolibre_agente.db"))
DB_NAME = str(_db if _db.is_absolute() else BASE_DIR / _db)   # la base queda junto al script, sin importar desde dónde lo ejecutes
DEBUG = os.getenv("DEBUG", "0") == "1"

MAX_PASOS = int(os.getenv("MAX_PASOS", "8"))
CACHE_MINUTOS = int(os.getenv("CACHE_MINUTOS", "30"))
MAX_CONSULTAS = int(os.getenv("MAX_CONSULTAS_ASESORIA", "2"))   # consultas por asesoría (cada una gasta 1 petición por tienda)
MIN_RESULTADOS = int(os.getenv("MIN_RESULTADOS", "6"))          # si hay menos, el agente amplía la búsqueda
MIN_DIAS_HISTORIAL = int(os.getenv("MIN_DIAS_HISTORIAL", "3"))  # días distintos necesarios para opinar sobre el momento de compra
SEGUIMIENTO_HORAS = int(os.getenv("SEGUIMIENTO_HORAS", "24"))
UMBRAL_AVISO_PCT = float(os.getenv("UMBRAL_AVISO_PCT", "5"))     # % mínimo de cambio para avisarte
ABRIR_NAVEGADOR = os.getenv("ABRIR_NAVEGADOR", "1") == "1"
NOTIFICAR_CANALES = [c.strip().lower() for c in os.getenv("NOTIFICAR_CANALES", "correo").split(",") if c.strip()]
CALLMEBOT_PHONE = os.getenv("CALLMEBOT_PHONE", "").strip()
CALLMEBOT_APIKEY = os.getenv("CALLMEBOT_APIKEY", "").strip()
EMAIL_REMITENTE = os.getenv("EMAIL_REMITENTE", "").strip()
EMAIL_PASSWORD_APP = os.getenv("EMAIL_PASSWORD_APP", "").strip()
EMAIL_DESTINO = os.getenv("EMAIL_DESTINO", "").strip()
EMAIL_SMTP = os.getenv("EMAIL_SMTP", "smtp.gmail.com")
EMAIL_PUERTO = int(os.getenv("EMAIL_PUERTO", "587"))
MODELO_ACTIVO = MODELO_ENV or "llama3.2"


def _guardar_env(clave, valor):
    """Escribe o actualiza CLAVE=valor en el archivo de configuración sin tocar las demás líneas."""
    lineas = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    nueva = f"{clave}={valor}"
    for i, l in enumerate(lineas):
        if re.match(rf"\s*{re.escape(clave)}\s*=", l):
            lineas[i] = nueva
            break
    else:
        lineas.append(nueva)
    ENV_PATH.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    os.environ[clave] = str(valor)