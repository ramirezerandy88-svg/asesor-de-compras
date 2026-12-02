"""Conexión con las tiendas (RapidAPI): Amazon México y otras tiendas de México vía Google Shopping.
Normaliza los resultados, guarda caché y cuida la cuota mensual de cada API."""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from . import basedatos, config, utilidades


def _normalizar_amazon(p):
    precio = utilidades._num(p.get("product_price"))
    titulo, enlace = p.get("product_title"), p.get("product_url")
    if not titulo or precio is None or not enlace:
        return None
    n_res = utilidades._num(p.get("product_num_ratings"))
    out = {
        "tienda": "amazon",
        "titulo": str(titulo)[:140],
        "precio": precio,
        "moneda": p.get("currency") or "MXN",
        "enlace": utilidades._limpiar_enlace(enlace),
        "rating": utilidades._num(p.get("product_star_rating")),
        "num_resenas": int(n_res) if n_res is not None else None,
        "condicion": "nuevo",
        "prime": bool(p.get("is_prime")),
        "mas_vendido": bool(p.get("is_best_seller")),
        "eleccion_amazon": bool(p.get("is_amazon_choice")),
        "entrega": p.get("delivery"),
    }
    orig = utilidades._num(p.get("product_original_price"))
    if orig and orig > precio:
        out["precio_original"] = orig
        out["descuento_pct"] = round((1 - precio / orig) * 100)
    return out


def _normalizar_tienda(p):
    """Normaliza un producto de Google Shopping (API «Real-Time Product Search»): cada uno trae su tienda real."""
    titulo, enlace = p.get("product_title"), p.get("product_page_url")
    precio = utilidades._num(p.get("price"))                 # "$899.00 ahora" -> 899.0
    tienda = str(p.get("store_name") or "").strip()
    if not titulo or precio is None or not enlace or not tienda:
        return None
    if "amazon" in tienda.lower():
        return None          # Amazon ya se consulta directo con su propia API (más datos y sin duplicados)
    rating = utilidades._num(p.get("product_rating"))
    n_res = utilidades._num(p.get("product_num_reviews"))
    envio = p.get("shipping")
    out = {
        "tienda": "google",
        "tienda_nombre": tienda[:40],
        "titulo": str(titulo)[:140],
        "precio": precio,
        "moneda": "MXN",
        "enlace": utilidades._limpiar_enlace(enlace),
        "rating": rating if rating and 0 < rating <= 5 else None,
        "num_resenas": int(n_res) if n_res is not None else None,
        "condicion": "nuevo",
        "envio_gratis": (True if isinstance(envio, str) and "gratis" in utilidades._norm(envio) else None),
        "vendedor": tienda[:40],
    }
    # "Por lo general, $595" es el precio habitual; "$224.75/mes x 4" son mensualidades y se ignoran
    orig_txt = str(p.get("original_price") or "")
    if orig_txt and "/mes" not in orig_txt and not re.search(r"\bx\s*\d+", orig_txt):
        orig = utilidades._num(orig_txt)
        if orig and orig > precio:
            out["precio_original"] = orig
            out["descuento_pct"] = round((1 - precio / orig) * 100)
    return out


def _mensaje_servidor(resp):
    """Texto con el que RapidAPI explica por qué rechazó la petición."""
    try:
        m = resp.json().get("message")
        if m:
            return str(m)[:200]
    except Exception:
        pass
    return (getattr(resp, "text", "") or "sin mensaje").strip()[:200]


def _pista_http(code):
    return {401: "key inválida",
            403: "no estás suscrito a esta API o la key no es válida",
            404: "la ruta no existe: revisa AMAZON_HOST / TIENDAS_HOST en el .env",
            429: "llegaste al límite de tu plan: cuota mensual o peticiones por minuto"}.get(code, "error del servidor")


def _guardar_cuota(api, headers):
    def _i(k):
        v = headers.get(k)
        return int(v) if v and str(v).isdigit() else None
    restante, limite = _i("x-ratelimit-requests-remaining"), _i("x-ratelimit-requests-limit")
    if restante is None:
        return
    with basedatos.conexion() as c:
        c.execute("INSERT OR REPLACE INTO cuota_api VALUES (?,?,?,?)", (api, restante, limite, basedatos.ahora()))


def _cuota_restante(api):
    with basedatos.conexion() as c:
        f = c.execute("SELECT restante FROM cuota_api WHERE api=?", (api,)).fetchone()
    return f["restante"] if f else None


def _registrar_historial(termino, items):
    with basedatos.conexion() as c:
        c.executemany(
            "INSERT INTO historial_precios (termino,titulo,precio,enlace,fecha,tienda,precio_original) VALUES (?,?,?,?,?,?,?)",
            [(termino.lower().strip(), i["titulo"], i["precio"], i["enlace"], basedatos.ahora(), i["tienda"], i.get("precio_original"))
             for i in items])


def _leer_cache(clave, minutos):
    with basedatos.conexion() as c:
        f = c.execute("SELECT datos, ts FROM cache_busquedas WHERE clave=?", (clave,)).fetchone()
    if f and time.time() - f["ts"] < minutos * 60:
        return json.loads(f["datos"])
    return None


def _guardar_cache(clave, items):
    with basedatos.conexion() as c:
        c.execute("INSERT OR REPLACE INTO cache_busquedas VALUES (?,?,?)",
                  (clave, json.dumps(items, ensure_ascii=False), time.time()))


def _consultar(nombre, api, host, params, timeout):
    """Hace una búsqueda en RapidAPI respetando la reserva de cuota. Devuelve (json, error)."""
    restante = _cuota_restante(api)
    if restante is not None and restante <= config.RESERVA_CUOTA:
        return None, f"Cuota de {nombre} casi agotada (quedan {restante}). Solo uso caché."
    try:
        r = requests.get(f"https://{host}/search", params=params, timeout=timeout,
                         headers={"x-rapidapi-key": config.RAPIDAPI_KEY, "x-rapidapi-host": host})
        _guardar_cuota(api, r.headers)
        r.raise_for_status()
        datos = r.json()
    except requests.exceptions.HTTPError as e:
        code = e.response.status_code
        return None, f"{nombre} HTTP {code} ({_pista_http(code)}) · RapidAPI dice: «{_mensaje_servidor(e.response)}»"
    except requests.exceptions.Timeout:
        return None, f"{nombre} no respondió en {timeout} s (API lenta). Intenta de nuevo en unos minutos."
    except Exception as e:
        return None, f"{nombre} error de red/JSON: {e}"
    if config.DEBUG:
        print(f"\n[DEBUG] {nombre}:", json.dumps(datos, ensure_ascii=False)[:1500])
    return (datos if isinstance(datos, dict) else {}), None


def buscar_amazon_api(termino, limite=20, condicion="NEW", usar_cache=True):
    """Consulta Amazon (Real-Time Amazon Data). Devuelve (items, error). Respeta caché y reserva de cuota."""
    if not config.RAPIDAPI_KEY:
        return None, "Falta RAPIDAPI_KEY en el archivo .env."
    clave = f"AMZ|{config.AMAZON_COUNTRY}|{termino.lower().strip()}|{condicion}"
    if usar_cache and (items := _leer_cache(clave, config.CACHE_AMAZON_MIN)) is not None:
        return items[:limite], None
    datos, err = _consultar("Amazon", "amazon", config.AMAZON_HOST,
                            {"query": termino, "page": 1, "country": config.AMAZON_COUNTRY,
                             "sort_by": "RELEVANCE", "product_condition": condicion}, 30)
    if err:
        return None, err
    items = [n for n in (_normalizar_amazon(p) for p in (datos.get("data") or {}).get("products") or []) if n]
    if items:
        _guardar_cache(clave, items)
        _registrar_historial(termino, items)
    return items[:limite], None


def buscar_tiendas_api(termino, limite=30, usar_cache=True):
    """Consulta otras tiendas de México (Liverpool, Coppel, Walmart, Mercado Libre...) vía Google Shopping.
    Devuelve (items, error). Respeta caché y reserva de cuota."""
    if not config.RAPIDAPI_KEY:
        return None, "Falta RAPIDAPI_KEY en el archivo .env."
    if not config.TIENDAS_ACTIVO:
        return [], None
    clave = f"GS|{config.TIENDAS_PAIS}|{termino.lower().strip()}"
    if usar_cache and (items := _leer_cache(clave, config.CACHE_TIENDAS_MIN)) is not None:
        return items[:limite], None
    datos, err = _consultar("Otras tiendas (Google Shopping)", "tiendas", config.TIENDAS_HOST,
                            {"q": termino, "country": config.TIENDAS_PAIS, "language": config.TIENDAS_IDIOMA,
                             "limit": 40, "page": 1, "sort_by": "BEST_MATCH", "product_condition": "NEW",
                             "return_filters": "false"}, config.TIENDAS_TIMEOUT)
    if err:
        return None, err
    items = [n for n in (_normalizar_tienda(p) for p in (datos.get("data") or {}).get("products") or []) if n]
    if items:
        _guardar_cache(clave, items)
        _registrar_historial(termino, items)
    return items[:limite], None


def _buscar_ambas(consulta):
    """Consulta Amazon y las demás tiendas en paralelo. Devuelve (otras, err_otras, amazon, err_amazon)."""
    with ThreadPoolExecutor(2) as ex:
        ft = ex.submit(buscar_tiendas_api, consulta, 30)
        fa = ex.submit(buscar_amazon_api, consulta, 20)
        otras, err_ot = ft.result()
        am, err_am = fa.result()
    return otras or [], err_ot, am or [], err_am


def _resultado_directo(termino, items, err, vacio, limite, pmin=None, pmax=None):
    if err:
        return {"error": err, "reporte": f"{err}"}
    items = [i for i in (items or []) if (pmin is None or i["precio"] >= pmin) and (pmax is None or i["precio"] <= pmax)]
    if not items:
        return {"aviso": vacio}
    items = sorted(items, key=lambda i: i["precio"])
    return {"termino": termino, "total": len(items), "estadisticas": utilidades._estadisticas([i["precio"] for i in items]),
            "resultados_ordenados_por_precio": items[:max(1, min(int(limite or 10), 20))]}


def buscar_amazon(termino: str, limite: int = 10):
    """Búsqueda directa solo en Amazon México, ordenada por precio (gasta 1 petición de cuota)."""
    items, err = buscar_amazon_api(termino, 20)
    return _resultado_directo(termino, items, err, "Amazon no devolvió resultados para ese término.", limite)


def buscar_tiendas(termino: str, limite: int = 10, precio_min=None, precio_max=None):
    """Búsqueda directa en otras tiendas de México (Liverpool, Coppel, Walmart, Mercado Libre...) vía Google Shopping, ordenada por precio, con filtro opcional de precio (gasta 1 petición de cuota)."""
    items, err = buscar_tiendas_api(termino, 30)
    return _resultado_directo(termino, items, err, "Las tiendas no devolvieron resultados con esos criterios.", limite,
                              utilidades._num(precio_min), utilidades._num(precio_max))


def estado_cuota():
    """Muestra cuántas peticiones quedan en cada API (Amazon y otras tiendas)."""
    with basedatos.conexion() as c:
        filas = [dict(f) for f in c.execute("SELECT * FROM cuota_api").fetchall()]
    if not filas:
        return {"aviso": "Aún no hay datos de cuota.", "reporte": "Aún no hay datos de cuota: se registran después de la primera consulta a cada API."}
    return {"reporte": " Cuota de las APIs:\n" + "\n".join(
        f"- {f['api']}: quedan {f['restante']} de {f['limite']} (actualizado {f['ts']})" for f in filas)}


def diagnostico_apis():
    """Prueba cada API con una consulta mínima y muestra el estado, el mensaje exacto de RapidAPI y la cuota restante (usa hasta 1 petición por API)."""
    k = config.RAPIDAPI_KEY or ""
    L = ["DIAGNÓSTICO DE LAS APIs (gasta como máximo 1 petición por API)"]
    if not k:
        L.append("ERROR: No hay RAPIDAPI_KEY cargada. Revisa tu archivo .env.")
        return {"reporte": "\n".join(L)}
    L.append(f"Key cargada: {k[:4]}…{k[-4:]} ({len(k)} caracteres)"
             + ("  tiene espacios o comillas: quítalos del .env" if re.search(r"[\s'\"]", k) else ""))
    pruebas = [
        ("Otras tiendas (Google Shopping)", config.TIENDAS_HOST, "tiendas",
         {"q": "audifonos", "country": config.TIENDAS_PAIS, "language": config.TIENDAS_IDIOMA, "limit": 1,
          "return_filters": "false"}),
        ("Amazon", config.AMAZON_HOST, "amazon",
         {"query": "audifonos", "page": 1, "country": config.AMAZON_COUNTRY, "sort_by": "RELEVANCE", "product_condition": "NEW"}),
    ]
    for nombre, host, clave_cuota, params in pruebas:
        try:
            r = requests.get(f"https://{host}/search", params=params, headers={"x-rapidapi-key": k, "x-rapidapi-host": host}, timeout=60)
        except requests.exceptions.Timeout:
            L.append(f"\nAVISO {nombre}: no respondió en 60 s. No es un problema de tu key: la API está lenta o saturada. Repite en unos minutos.")
            continue
        except Exception as e:
            L.append(f"\nERROR {nombre}: sin conexión ({e})")
            continue
        _guardar_cuota(clave_cuota, r.headers)
        h = {a.lower(): b for a, b in r.headers.items()}
        ok = r.status_code == 200
        L.append(f"\n{'OK' if ok else 'ERROR'} {nombre}: HTTP {r.status_code}"
                 + ("" if ok else f" · RapidAPI dice: «{_mensaje_servidor(r)}»"))
        rest, lim, reinicio = h.get("x-ratelimit-requests-remaining"), h.get("x-ratelimit-requests-limit"), h.get("x-ratelimit-requests-reset")
        if rest is not None:
            dias = f" · se reinicia en ~{int(reinicio) / 86400:.1f} días" if reinicio and reinicio.isdigit() else ""
            L.append(f"   Cuota del plan: quedan {rest} de {lim}{dias}")
        if h.get("x-ratelimit-remaining") is not None:
            L.append(f"   Límite por minuto: quedan {h.get('x-ratelimit-remaining')} de {h.get('x-ratelimit-limit')}")
        if r.status_code == 403:
            L.append("   → RapidAPI no reconoce tu suscripción con esa key. Entra a la página de esta API en RapidAPI → «Pricing» y "
                     "confirma que tu plan gratis (Basic) aparece como suscrito, usando la MISMA cuenta/app de esa key.")
        elif r.status_code == 429:
            L.append("   → " + ("Cuota agotada: espera al reinicio o sube de plan." if rest == "0" else
                                 "Si «quedan» más de 0, es el límite por minuto: espera 1 minuto y repite."))
        elif r.status_code == 401:
            L.append("   → Key inválida: cópiala de nuevo desde RapidAPI.")
        elif r.status_code == 404:
            L.append("   → La ruta no existe: revisa AMAZON_HOST / TIENDAS_HOST en el .env.")
    return {"reporte": "\n".join(L)}
