"""Conocimiento de categorías: guías por producto, requisitos, consultas y clasificación de favoritos."""
import json
import re

import requests

from . import config, utilidades


CATEGORIAS = {
    "audifonos": {
        "nombre": "audífonos",
        "detectar": r"audifon|auricular|earbud|headphone|airpods|diadema",
        "base": ["audífonos bluetooth", "audífonos inalámbricos"],
        "claves": ["tipo", "bluetooth_version", "anc", "ip", "autonomia_h", "microfono", "ajuste_seguro", "deportivo"],
        "excluir": r"\b(funda|protector|almohadillas?|repuesto|reemplazo|cubierta|soporte para|adaptador|cable)\b",
        "precio_min": 100,
        "reglas": [
            (r"ejercicio|correr|corro|running|gym|deporte|entren|trotar|fitness", [
                {"clave": "deportivo", "etiqueta": "diseño deportivo", "busqueda": "deportivos"},
                {"clave": "ajuste_seguro", "alt": "deportivo", "etiqueta": "ajuste seguro (gancho/aleta)",
                 "busqueda": "con gancho"},
                {"clave": "ip_nivel", "min": 4, "etiqueta": "resistencia al sudor (IPX4 o superior)"}]),
            (r"no se caig|no se muev|sujet|firmes|se mantengan|se sostenga|ajuste", [
                {"clave": "ajuste_seguro", "alt": "deportivo", "etiqueta": "ajuste seguro (gancho/aleta)",
                 "busqueda": "con gancho"}]),
            (r"cancelacion|ruido|\banc\b|aislar", [
                {"clave": "anc", "etiqueta": "cancelación de ruido", "busqueda": "cancelación de ruido"}]),
            (r"agua|lluvia|sudor|resistent|alberca|nadar", [
                {"clave": "ip_nivel", "min": 4, "etiqueta": "resistencia al agua (IPX4 o superior)"}]),
            (r"bateria|autonomia|duracion|muchas horas|dure", [
                {"clave": "autonomia_h", "min": 20, "etiqueta": "autonomía ≥ 20 h (con estuche)"}]),
            (r"llamadas|microfono|reuniones|zoom|teams", [
                {"clave": "microfono", "etiqueta": "micrófono para llamadas"}]),
        ],
        "guia": [
            "Ajuste: para correr busca modelos con gancho/aleta (ear hook) o diseño deportivo; los intrauriculares lisos se caen con facilidad.",
            "Resistencia: IPX4 o superior protege del sudor; IPX7 soporta lluvia fuerte.",
            "Bluetooth 5.0 o superior y autonomía de al menos 6 h por carga (20 h o más con estuche).",
            "Cancelación de ruido: útil en transporte u oficina; al correr en calle conviene poder oír el entorno.",
        ],
    },
    "laptop": {
        "nombre": "laptop",
        "detectar": r"laptop|portatil|notebook|computadora|macbook",
        "base": ["laptop", "laptop computadora portátil"],
        "claves": ["procesador", "ram_gb", "almacenamiento_gb", "ssd", "pantalla_pulg", "gpu_dedicada"],
        "excluir": r"\b(funda|mochila|base para|cooler|cargador|adaptador|bateria para|repuesto|skin|protector|stand|soporte para|pantalla para|teclado para)\b",
        "precio_min": 3000,
        "reglas": [
            (r"ingenieria|sistemas|program|desarroll|codigo|software|computacion|informatica", [
                {"clave": "ram_gb", "min": 8, "etiqueta": "RAM ≥ 8 GB (ideal 16 GB)", "busqueda": "16gb ram"},
                {"clave": "almacenamiento_gb", "min": 256, "etiqueta": "almacenamiento ≥ 256 GB"},
                {"clave": "ssd", "etiqueta": "almacenamiento SSD"},
                {"clave": "proc_nivel", "min": 5, "etiqueta": "procesador Core i5 / Ryzen 5 o superior"}]),
            (r"estudi|escuela|universidad|tarea|carrera|clases", [
                {"clave": "ram_gb", "min": 8, "etiqueta": "RAM ≥ 8 GB"},
                {"clave": "ssd", "etiqueta": "almacenamiento SSD"}]),
            (r"gaming|juegos|videojuego|gamer", [
                {"clave": "gpu_dedicada", "etiqueta": "GPU dedicada", "busqueda": "gamer"},
                {"clave": "ram_gb", "min": 16, "etiqueta": "RAM ≥ 16 GB"}]),
            (r"diseno|edicion|render|video", [
                {"clave": "ram_gb", "min": 16, "etiqueta": "RAM ≥ 16 GB"},
                {"clave": "gpu_dedicada", "etiqueta": "GPU dedicada"}]),
        ],
        "guia": [
            "RAM: 16 GB es lo ideal para programar con IDE, Docker o máquinas virtuales; 8 GB es el mínimo razonable.",
            "Almacenamiento: SSD de 512 GB o más; evita discos HDD.",
            "Procesador: Core i5 / Ryzen 5 o superior (Apple M1 o superior también rinde muy bien). Evita Celeron/Pentium para ingeniería.",
            "Pantalla de 14 a 15.6\" Full HD. La GPU dedicada solo es necesaria para juegos, edición o machine learning.",
            "Revisa el sistema operativo: algunas laptops económicas vienen sin Windows (FreeDOS).",
        ],
    },
    "celular": {
        "nombre": "celular",
        "detectar": r"celular|smartphone|telefono|movil|iphone",
        "base": ["celular smartphone", "smartphone"],
        "claves": ["almacenamiento_gb", "ram_gb", "camara_mp", "bateria_mah", "procesador", "pantalla_pulg", "5g", "nfc", "operador"],
        "excluir": r"\b(funda|mica|protector|cargador|cable|case|vidrio|soporte|audifonos|bateria externa)\b",
        "precio_min": 1000,
        "reglas": [
            (r"camara|foto|fotograf|video|selfie", [
                {"clave": "camara_mp", "min": 48, "etiqueta": "cámara principal ≥ 48 MP", "busqueda": "cámara"}]),
            (r"bateria|dure|autonomia|todo el dia", [
                {"clave": "bateria_mah", "min": 4500, "etiqueta": "batería ≥ 4,500 mAh"}]),
            (r"\b5g\b", [{"clave": "5g", "etiqueta": "conectividad 5G"}]),
            (r"juegos|gaming|rapido|fluido", [{"clave": "ram_gb", "min": 6, "etiqueta": "RAM ≥ 6 GB"}]),
            (r"nfc|pagos|pagar", [{"clave": "nfc", "etiqueta": "NFC (pagos)"}]),
        ],
        "guia": [
            "Cámara: los megapíxeles no lo son todo; el tamaño del sensor y la estabilización óptica (OIS) importan más y casi nunca aparecen en el título.",
            "Almacenamiento: 128 GB es el mínimo actual; 256 GB si guardas muchas fotos y videos.",
            "RAM de 6 a 8 GB, batería de 5,000 mAh o más, y NFC si pagas con el celular.",
            "Verifica que sea liberado: algunos modelos vienen bloqueados a Telcel o AT&T.",
        ],
    },
    "silla": {
        "nombre": "silla",
        "detectar": r"\bsilla|sillon",
        "base": ["silla ergonómica oficina", "silla de escritorio"],
        "claves": ["ergonomica", "lumbar", "reposabrazos", "altura_ajustable", "reclinable", "malla", "cabecera", "peso_max_kg"],
        "excluir": r"\b(funda|cubierta|repuesto|almohadilla|cojin|protector|ruedas de repuesto)\b",
        "precio_min": 500,
        "reglas": [
            (r"ergonomic", [{"clave": "ergonomica", "etiqueta": "ergonómica", "busqueda": "ergonómica"}]),
            (r"muchas horas|todo el dia|jornada|trabajar|oficina|home office|escritorio|programar", [
                {"clave": "lumbar", "etiqueta": "soporte lumbar"},
                {"clave": "altura_ajustable", "etiqueta": "altura ajustable"},
                {"clave": "reposabrazos", "etiqueta": "reposabrazos"}]),
            (r"espalda|lumbar|dolor", [{"clave": "lumbar", "etiqueta": "soporte lumbar"}]),
            (r"calor|fresc|transpir|malla", [{"clave": "malla", "etiqueta": "malla transpirable"}]),
            (r"cuello|cabecera|cabeza", [{"clave": "cabecera", "etiqueta": "cabecera"}]),
            (r"reclin|descans", [{"clave": "reclinable", "etiqueta": "respaldo reclinable"}]),
        ],
        "guia": [
            "Soporte lumbar: es lo más importante para jornadas largas; idealmente ajustable.",
            "Altura ajustable con pistón de gas, y reposabrazos regulables para no cargar los hombros.",
            "Malla transpirable si hace calor; asiento de espuma de alta densidad si prefieres firmeza.",
            "Revisa el peso máximo soportado: a mayor capacidad, normalmente mejor estructura.",
        ],
    },
    "teclado": {
        "nombre": "teclado",
        "detectar": r"teclado",
        "base": ["teclado mecánico", "teclado mecánico inalámbrico"],
        "claves": ["mecanico", "switches", "formato", "inalambrico", "rgb", "hot_swap", "layout_espanol"],
        "excluir": r"\b(keycaps|teclas de repuesto|cubre teclado|protector|funda|reposamunecas|alfombrilla|mousepad)\b",
        "precio_min": 150,
        "reglas": [
            (r"mecanic", [{"clave": "mecanico", "etiqueta": "mecánico", "busqueda": "mecánico"}]),
            (r"inalambric|bluetooth|wireless|sin cable", [{"clave": "inalambrico", "etiqueta": "inalámbrico/Bluetooth"}]),
            (r"compact|poco espacio|pequeno|\b60%|\b65%|\b75%|tkl", [{"clave": "compacto", "etiqueta": "formato compacto"}]),
            (r"silencios|no haga ruido|oficina compartida", [{"clave": "silencioso", "etiqueta": "switches silenciosos"}]),
            (r"retroilumin|\bluz\b|rgb|iluminad", [{"clave": "rgb", "etiqueta": "retroiluminación"}]),
            (r"espanol|latam", [{"clave": "layout_espanol", "etiqueta": "distribución en español (ñ)"}]),
            (r"hot ?swap|cambiar switches", [{"clave": "hot_swap", "etiqueta": "hot-swap"}]),
        ],
        "guia": [
            "Switches: lineales (rojos) suaves y rápidos; táctiles (cafés/marrones) buen equilibrio para teclear código; clicky (azules) muy ruidosos.",
            "Formato: TKL o 75% ahorra espacio; 100% si usas teclado numérico.",
            "Distribución: si necesitas la ñ y los símbolos del español, busca 'español' o 'latam'; muchos mecánicos vienen en ANSI inglés.",
            "Conectividad: cable para latencia mínima; Bluetooth/2.4G para comodidad. Hot-swap permite cambiar switches sin soldar.",
        ],
    },
}


def _detectar_categoria(texto):
    t = utilidades._norm(texto)
    for clave, cat in CATEGORIAS.items():
        if re.search(cat["detectar"], t):
            return clave
    return None


# Un número seguido de una de estas unidades no es dinero («hasta 30 horas», «pro max 256gb», «menos de 2 kg»).
# El primer lookahead impide que el número se recorte («256gb» no puede leerse como «25»).
NO_ES_DINERO = (r"(?![\d.,]*\d)(?!\s*(?:(?:gb|tb|mb|kg|gr|g|mah|mp|hz|ghz|w|v|h|hr|hrs|horas?|hours?|min|minutos|"
                r"mm|cm|m|metros?|km|pulgadas|pulg|in|lt?|litros?|ml|a[nñ]os?|meses|d[ií]as?|personas|piezas|pzas|"
                r"unidades|velocidades|niveles|puertos|teclas|ppp|dpi)\b|%))")


def _a_monto(s, mil=None):
    s = str(s).rstrip(".,")
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
        s = s.replace(".", "")
    v = utilidades._num(s)
    if v and mil:
        v *= 1000
    return v


def _extraer_presupuesto(texto):
    t = utilidades._norm(texto)
    m = (re.search(r"(?:\bmenos de|\bmaximo|\bmax\.?|\bhasta|\bno mas de|\bno pase de|\bpor debajo de|"
                   r"\bpresupuesto(?:\s+maximo)?(?:\s+de)?|\btope(?:\s+de)?|\bgastar)\s*\$?\s*(\d[\d,\.]*)"
                   + NO_ES_DINERO + r"\s*(mil\b|k\b)?", t)
         or re.search(r"\$\s*(\d[\d,\.]*)\s*(mil\b|k\b)?", t))
    if not m:
        return None
    return _a_monto(m.group(1), m.group(2))


def leer_presupuesto(valor):
    """Presupuesto que manda el modelo como parámetro: acepta 15000, "15,000", "$15 mil" o "15k"."""
    if valor is None or isinstance(valor, (int, float)):
        return utilidades._num(valor)
    m = re.search(r"(\d[\d,\.]*)\s*(mil\b|k\b)?", utilidades._norm(valor))
    return _a_monto(m.group(1), m.group(2)) if m else None


def _requisitos_numericos(t):
    reqs = []
    m = (re.search(r"(\d{2,4})\s*(gb|tb)\s*(?:de\s*)?(?:almacenamiento|memoria interna|memoria|rom|ssd|espacio|disco)", t)
         or re.search(r"(?:almacenamiento|ssd|disco)\s*(?:de\s*)?(\d{2,4})\s*(gb|tb)", t))
    if m:
        v = int(m.group(1)) * (1024 if m.group(2) == "tb" else 1)
        reqs.append({"clave": "almacenamiento_gb", "min": v, "etiqueta": f"almacenamiento ≥ {v} GB", "busqueda": f"{v}gb"})
    m = re.search(r"(\d{1,2})\s*gb\s*(?:de\s*)?ram", t) or re.search(r"ram\s*(?:de\s*)?(\d{1,2})\s*gb", t)
    if m:
        v = int(m.group(1))
        reqs.append({"clave": "ram_gb", "min": v, "etiqueta": f"RAM ≥ {v} GB", "busqueda": f"{v}gb ram"})
    return reqs


def _detectar_requisitos(texto, categoria):
    t = utilidades._norm(texto)
    reqs = _requisitos_numericos(t)
    if categoria:
        for rx, lista in CATEGORIAS[categoria]["reglas"]:
            if re.search(rx, t):
                reqs.extend(lista)
    vistos, unicos = set(), []
    for r in reqs:
        if r["clave"] not in vistos:
            vistos.add(r["clave"])
            unicos.append(r)
    return unicos


def _construir_consultas(categoria, producto, reqs):
    bases = CATEGORIAS[categoria]["base"] if categoria else [producto]
    base_norm = utilidades._norm(bases[0])
    mods = [r["busqueda"] for r in reqs if r.get("busqueda") and utilidades._norm(r["busqueda"]) not in base_norm]
    consultas = []
    if mods:
        consultas.append(f"{bases[0]} {' '.join(mods[:2])}")
        if len(mods) > 1:
            consultas.append(f"{bases[0]} {mods[0]}")
    consultas.append(bases[0])
    consultas.extend(bases[1:])
    vistos, final = set(), []
    for q in consultas:
        if q.lower() not in vistos:
            vistos.add(q.lower())
            final.append(q)
    return final


# ---------- Clasificación de favoritos ----------
CATEGORIAS_FAV = {
    "Maquillaje y belleza": r"maquillaje|labial|rimel|mascara de pestanas|sombra|rubor|delineador|corrector|perfume|crema facial|serum|shampoo|acondicionador|esmalte|skincare|brocha|iluminador|desmaquillante|secadora de cabello|plancha de cabello|rizador",
    "Electrodomésticos": r"licuadora|refrigerador|microondas|lavadora|cafetera|aspiradora|freidora|horno|tostador|plancha|batidora|ventilador|purificador|extractor|olla|estufa|secadora|arrocera|hervidor|procesador de alimentos|exprimidor|aire acondicionado|calentador|robot aspirador",
    "Escolar": r"cuaderno|libreta|mochila|lapiz|lapices|pluma|boligrafo|calculadora|papeleria|marcatextos|carpeta|colores|escuadra|diccionario|sacapuntas|pegamento",
    "Hogar y oficina": r"silla|sillon|escritorio|mueble|colchon|almohada|cortina|lampara|organizador|librero|sabanas|cobija|tapete|repisa|impresora|tinta|toner",
    "Tecnología": r"audifon|auricular|laptop|computadora|celular|smartphone|tablet|teclado|mouse|monitor|cargador|bocina|smartwatch|reloj inteligente|camara|consola|bluetooth|disco duro|memoria usb|router|televisor|iphone|ipad|macbook|power bank|microfono",
    "Deportes": r"pesas|mancuernas|bicicleta|yoga|balon|bandas elasticas|caminadora|guantes de box|raqueta|patines|colchoneta|proteina|natacion",
    "Ropa y calzado": r"camisa|playera|pantalon|vestido|zapatos|tenis|sudadera|chamarra|calcetines|botas|sandalias|bolsa|lentes",
    "Juguetes y bebé": r"juguete|lego|muneca|peluche|bebe|panal|carriola|rompecabezas|juego de mesa|figura de accion",
    "Mascotas": r"perro|\bgato\b|mascota|croquetas|arenero",
    "Herramientas y auto": r"taladro|herramienta|llanta|aceite|destornillador|\bauto\b|automovil|multimetro|\bllave\b",
}
_CAT_BASE = {"audifonos": "Tecnología", "laptop": "Tecnología", "celular": "Tecnología",
             "teclado": "Tecnología", "silla": "Hogar y oficina"}


def clasificar_producto(titulo, categoria_clave=None):
    """Asigna una categoría de favoritos con reglas de palabras clave. Devuelve 'Otros' si no la reconoce."""
    if categoria_clave in _CAT_BASE:
        return _CAT_BASE[categoria_clave]
    t = utilidades._norm(titulo)
    for nombre, rx in CATEGORIAS_FAV.items():
        if re.search(rx, t):
            return nombre
    return "Otros"


def clasificar_con_llm(titulo):
    """Pide al modelo local (Ollama) que elija UNA categoría de la lista. Devuelve None si no hay modelo o la respuesta no es válida."""
    opciones = list(CATEGORIAS_FAV)
    try:
        r = requests.post(
            f"{config.OLLAMA_URL}/api/chat",
            json={"model": config.MODELO_ACTIVO, "stream": False, "format": "json",
                  "options": {"temperature": 0, "num_ctx": 2048},
                  "messages": [{"role": "user", "content":
                                "Clasifica este producto de una tienda en línea en UNA de estas categorías: "
                                + "; ".join(opciones) + ". Si no encaja en ninguna responde «Otros».\n"
                                f"Producto: {titulo}\n"
                                'Responde SOLO con JSON: {"categoria": "<nombre exacto de la categoría>"}'}]},
            timeout=60)
        r.raise_for_status()
        elegida = str(json.loads(r.json()["message"]["content"]).get("categoria", "")).strip()
    except Exception:
        return None
    for o in opciones:
        if utilidades._norm(elegida) == utilidades._norm(o):
            return o
    return None


def _resolver_categoria(texto):
    """Convierte lo que escribe el usuario ('maquillaje', 'electrodoméstico') en un nombre de categoría."""
    t = utilidades._norm(texto).strip()
    if len(t) < 3:
        return None
    nombres = list(CATEGORIAS_FAV) + ["Otros"]
    for nombre in nombres:
        if t in utilidades._norm(nombre):
            return nombre
    for nombre in nombres:
        for palabra in re.findall(r"[a-z]+", utilidades._norm(nombre)):
            if len(palabra) > 4 and len(t) > 4 and (palabra.startswith(t[:6]) or t.startswith(palabra[:6])):
                return nombre
    return str(texto).strip().title()[:30]
