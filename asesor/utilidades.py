"""Funciones pequeñas compartidas: normalizar texto, formatear dinero, convertir precios, limpiar enlaces."""
import re
import statistics
import unicodedata


def _norm(s):
    """Minúsculas y sin acentos (la ñ se vuelve n)."""
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def _fmt(p):
    return f"${p:,.0f}" if isinstance(p, (int, float)) else "s/d"


def _num(v):
    """Convierte cualquier formato de precio a float o None."""
    if v is None or v == "" or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, dict):
        for k in ("amount", "value", "price", "current", "fraction", "sale_price"):
            if k in v:
                return _num(v[k])
        return None
    s = re.sub(r"[^\d.,]", "", str(v))
    if not s:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if re.search(r",\d{1,2}$", s) else s.replace(",", "")
    elif "." in s and re.search(r"\.\d{3}$", s):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def _limpiar_enlace(url):
    """Quita parámetros de rastreo (todo lo que va después de ? o #). Los enlaces de Google Shopping se dejan
    completos porque el producto va justo en esos parámetros (prds=catalogid:...)."""
    url = str(url or "")
    if _ES_GOOGLE_SHOPPING.search(url):
        return url
    return url.split("#")[0].split("?")[0]


_ES_GOOGLE_SHOPPING = re.compile(r"google\.[a-z.]+/.*ibp=oshop")
_TIENDAS = {"amazon": "Amazon", "mercadolibre": "Mercado Libre", "google": "Google Shopping"}


def _id_enlace(url):
    """Identificador estable de una publicación: ASIN de Amazon, ID de Mercado Libre o ID de producto de Google Shopping."""
    url = str(url or "")
    m = (re.search(r"/dp/([A-Z0-9]{10})(?:[/?#]|$)", url) or re.search(r"(MLM-?\d+)", url)
         or re.search(r"((?:catalogid|productid):\d+)", url))
    if m:
        return m.group(1).replace("-", "")
    return url if _ES_GOOGLE_SHOPPING.search(url) else url.split("?")[0]


def _nombre_tienda(x):
    """Nombre para mostrar: la tienda real (Coppel, Liverpool...) si se conoce; si no, la plataforma."""
    if x.get("tienda_nombre"):
        return x["tienda_nombre"]
    codigo = x.get("tienda") or x.get("plataforma") or ""
    return _TIENDAS.get(codigo, codigo or "Tienda")


def _patron_enlace(url):
    """Patrón LIKE para hallar una publicación en la BD. Se compara sin guiones (MLM-123 = MLM123),
    junto con REPLACE(enlace,'-','') en el SQL, y se escapan los comodines % y _ de la URL."""
    ident = _id_enlace(url).replace("-", "")
    ident = ident.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{ident}%"


def _estadisticas(precios):
    if not precios:
        return {}
    return {"minimo": min(precios), "maximo": max(precios),
            "promedio": round(statistics.mean(precios), 2),
            "mediana": round(statistics.median(precios), 2)}
