"""Extracción de características desde los títulos de los productos (reglas, sin inventar datos)."""
import re

from . import catalogo, utilidades


MARCAS = ["Apple", "Samsung", "Xiaomi", "Redmi", "Motorola", "Huawei", "Honor", "Oppo", "Realme",
          "Vivo", "ZTE", "Nokia", "Google", "OnePlus", "Sony", "JBL", "Bose", "Anker", "Soundcore", "QCY",
          "Skullcandy", "Sennheiser", "Beats", "Jabra", "Philips", "Haylou", "Edifier", "Lenovo", "HP", "Dell",
          "Asus", "Acer", "MSI", "Gigabyte", "Microsoft", "LG", "Logitech", "Razer", "Redragon", "HyperX",
          "Corsair", "SteelSeries", "Keychron", "Epomaker", "Royal Kludge", "Teclast", "Cooler Master",
          "Steelcase", "Herman Miller", "Ticova", "Yeyian", "Vorago", "Techzone", "Acteck", "Perfect Choice",
          "Mpow", "Soundpeats", "Tcl"]

_SPEC = re.compile(
    r"^(?:\d+(?:\.\d+)?)(?:gb|tb|mah|mp|hz|w|h|hrs|mm|cm|kg|ghz|mhz|pulgadas|in|v|a|g|m|x|ms)$|"
    r"^ip[x\d]\d?$|^(?:5g|4g|3g|bt\d(?:\.\d)?|usb|rgb|tws|anc|led|hd|fhd|4k|2k|8k|ssd|ddr\d|nfc)$|^\d+$|"
    r"^i[3579]-?\w*$|^m[1-4]$|^r[3579]-?\d{4}\w*$|^(?:rtx|gtx)\d+\w*$|^wi-?fi\d?e?$|^windows\d+$|^usb-?c\d?$")

_BOOLS = {
    "bluetooth": r"bluetooth|\bbt\s*\d|inalambric|wireless|\btws\b",
    "tws": r"\btws\b|true wireless|totalmente inalambric",
    "anc": r"\banc\b|cancelacion (?:activa )?de ruido|noise cancel|reduccion de ruido",
    "microfono": r"microfono|\bmic\b|llamadas|manos libres|handsfree",
    "deportivo": r"deportiv|sport|running|correr|\bgym\b|ejercicio|entrenamiento|workout",
    "ajuste_seguro": r"ear ?hook|gancho|aleta|secure fit|ear ?wing|wingtip|antideslizante|no se caen|ajuste seguro|ajuste firme|sujecion",
    "estuche_carga": r"estuche de carga|charging case|case de carga|con estuche",
    "ssd": r"\bssd\b|nvme",
    "gpu_dedicada": r"\brtx\b|\bgtx\b|geforce|radeon|nvidia|\bmx\s?\d{3}\b",
    "5g": r"\b5g\b",
    "nfc": r"\bnfc\b",
    "ergonomica": r"ergonomic",
    "lumbar": r"lumbar",
    "reposabrazos": r"reposabrazos|apoyabrazos|brazos ajustables|armrest|con brazos",
    "reclinable": r"reclinable|reclina|recline",
    "malla": r"\bmalla\b|\bmesh\b|transpirable|respirable",
    "cabecera": r"cabecera|reposacabezas|headrest|apoyacabezas",
    "altura_ajustable": r"altura ajustable|regulable|ajustable en altura|piston|gas lift|elevacion",
    "mecanico": r"mecanic|mechanical",
    "inalambrico": r"inalambric|wireless|bluetooth|2\.4 ?g",
    "rgb": r"\brgb\b|retroiluminad|backlit|iluminad",
    "hot_swap": r"hot[- ]?swap",
    "layout_espanol": r"\bespanol\b|spanish|latam|latino",
    "compacto": r"\b(?:60|65|75)\s*%|compact|\bmini\b|\btkl\b|tenkeyless",
    "silencioso": r"silent|silencios|quiet|\bsilencio",
}
_RE_BOOLS = {k: re.compile(v) for k, v in _BOOLS.items()}


def _ram_almacenamiento(t):
    ram = alm = None
    m = re.search(r"(\d{1,3})\s*gb\s*(?:de\s*)?ram", t) or re.search(r"ram\s*(?:de\s*)?(\d{1,3})\s*gb", t)
    if m:
        ram = int(m.group(1))
    m = (re.search(r"(\d{1,4})\s*(gb|tb)\s*(?:de\s*)?(?:ssd|almacenamiento|rom|memoria interna|nvme|emmc|disco)", t)
         or re.search(r"(?:ssd|rom|almacenamiento|disco)\s*(?:de\s*)?(\d{1,4})\s*(gb|tb)", t))
    if m:
        alm = int(m.group(1)) * (1024 if m.group(2) == "tb" else 1)
    if ram is None or alm is None:
        t2 = re.sub(r"(?:hasta|up to|expandible a?)\s*\d+\s*(?:gb|tb)", " ", t)
        for n, u in re.findall(r"(\d{1,4})\s*(gb|tb)\b", t2):
            v = int(n) * (1024 if u == "tb" else 1)
            if ram is None and v in (2, 3, 4, 6, 8, 12, 16, 24, 32) and u == "gb":
                ram = v
            elif alm is None and v >= 64:
                alm = v
    return ram, alm


def _detectar_modelo(titulo, t):
    m = re.search(r"iphone\s*(\d{1,2})\s*(pro max|pro|plus|mini)?", t)
    if m:
        return "iPhone " + m.group(1) + (" " + m.group(2).title() if m.group(2) else "")
    for tok in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]{1,14}", titulo):
        tl = tok.lower()
        if _SPEC.match(tl):
            continue
        if re.search(r"[a-z]", tl) and re.search(r"\d", tl):
            return tok
    return None


_GENERICAS = set(utilidades._norm(x) for x in (
    "audifonos audifono auriculares auricular laptop notebook computadora teclado mouse silla sillon celular smartphone "
    "telefono bluetooth inalambricos inalambrico inalambrica deportivos deportivo deportiva nuevo nueva original premium "
    "alta calidad mini pro sport sports gamer gaming wireless true tws pack set kit universal para con de smart "
    "ergonomica ergonomico oficina escritorio mecanico mecanica portatil impermeable impermeables microfono"
).split())


def _marca_probable(titulo):
    """Primera palabra del inicio del título que no sea genérica: posible marca (no verificada)."""
    for tok in re.findall(r"[A-Za-zÁÉÍÓÚáéíóúÑñ][A-Za-zÁÉÍÓÚáéíóúÑñ0-9\-]{2,}", titulo)[:3]:
        if utilidades._norm(tok) not in _GENERICAS:
            return tok
    return None


def extraer_caracteristicas_texto(titulo):
    """Extrae características SOLO de lo que dice el título. Lo que no aparece no se incluye."""
    t = utilidades._norm(titulo)
    f = {}
    halladas = []
    for m in MARCAS:
        mm = re.search(r"\b" + re.escape(utilidades._norm(m)) + r"\b", t)
        if mm:
            halladas.append((mm.start(), m))
    if halladas:
        halladas.sort()
        f["marca"] = halladas[0][1]
        f["marcas"] = [m for _, m in halladas]   # p. ej. "Soundcore by Anker" -> ambas
    else:
        mp = _marca_probable(str(titulo))
        if mp:
            f["marca_probable"] = mp
    mod = _detectar_modelo(str(titulo), t)
    if mod:
        f["modelo"] = mod
        f["modelo_norm"] = utilidades._norm(mod).replace(" ", "").replace("-", "")
    for k, rx in _RE_BOOLS.items():
        if rx.search(t):
            f[k] = True

    if re.search(r"over[- ]?ear|diadema|headband|supra", t):
        f["tipo"] = "diadema"
    elif re.search(r"ear ?hook|gancho", t):
        f["tipo"] = "in-ear con gancho"
    elif re.search(r"tws|in[- ]?ear|intrauricular|earbud|botones", t):
        f["tipo"] = "in-ear"

    m = re.search(r"(?:bluetooth|bt)\s*v?\.?\s*(\d(?:\.\d)?)", t)
    if m:
        f["bluetooth_version"] = float(m.group(1))
    m = re.search(r"\bip(x|\d)(\d)\b", t)
    if m:
        f["ip"] = "IP" + m.group(1).upper() + m.group(2)
        f["ip_nivel"] = int(m.group(2))
    horas = re.findall(r"(?<![\d.])(\d{1,3})\s*(?:h|hr|hrs|horas|hours)\b", t)
    if horas:
        f["autonomia_h"] = max(int(x) for x in horas)
    ram, alm = _ram_almacenamiento(t)
    if ram:
        f["ram_gb"] = ram
    if alm:
        f["almacenamiento_gb"] = alm
    m = re.search(r"(\d{1,2}(?:[.,]\d{1,2})?)\s*(?:\"|”|''|pulgadas|pulg\b|inch(?:es)?\b|in\b)", t)
    if m:
        v = float(m.group(1).replace(",", "."))
        if 4 <= v <= 40:
            f["pantalla_pulg"] = v
    mp = re.findall(r"(\d{2,3})\s*mp\b", t)
    if mp:
        f["camara_mp"] = max(int(x) for x in mp)
    m = re.search(r"(\d{3,5})\s*mah", t)
    if m:
        f["bateria_mah"] = int(m.group(1))
    kg = re.findall(r"(\d{2,3})\s*kg\b", t)
    if kg:
        f["peso_max_kg"] = max(int(x) for x in kg)

    # Procesador
    m = re.search(r"\bcore\s*(?:ultra\s*)?i?([3579])\b|\bi([3579])[- ]\d{4,5}|\bi([3579])\b", t)
    if m:
        n = int(next(g for g in m.groups() if g))
        f["procesador"], f["proc_nivel"] = f"Intel Core i{n}", n
    else:
        m = re.search(r"ryzen\s*([3579])\b", t)
        if m:
            f["procesador"], f["proc_nivel"] = f"AMD Ryzen {m.group(1)}", int(m.group(1))
        elif re.search(r"\bm([1-4])\b", t) and re.search(r"apple|macbook", t):
            f["procesador"], f["proc_nivel"] = "Apple M" + re.search(r"\bm([1-4])\b", t).group(1), 8
        elif re.search(r"celeron|pentium|athlon|\bn[1-9]\d{2,3}\b", t):
            f["procesador"], f["proc_nivel"] = "Gama básica (Celeron/Pentium/N-series)", 2
        else:
            m = re.search(r"(snapdragon\s*\w+(?:\s*gen\s*\d)?|dimensity\s*\d+\w*|helio\s*\w+|exynos\s*\d+|tensor\s*\w*|a\d{2}\s*bionic|unisoc\s*\w+)", t)
            if m:
                f["procesador"] = m.group(1).title()

    # Teclados
    m = (re.search(r"switch(?:es)?\s*(?:mecanic\w*\s*)?(rojos?|azules?|marron(?:es)?|cafe|negros?|red|blue|brown|black|silver|gateron|cherry|outemu|kailh)", t)
         or re.search(r"\b(rojos?|azules?|marron(?:es)?|red|blue|brown|black|silver)\s*switch", t))
    if m:
        f["switches"] = m.group(1)
    m = re.search(r"\b(60|65|75|80|96|100)\s*%", t)
    if m:
        f["formato"] = m.group(1) + "%"
    elif re.search(r"\btkl\b|tenkeyless", t):
        f["formato"] = "TKL"

    if re.search(r"reacondicionad|renewed|refurbish|remanufactur|seminuev|\busado|open box|caja abierta|segunda mano", t):
        f["condicion"] = "reacondicionado/usado"
    m = re.search(r"\b(telcel|at&t|movistar|unefon|liberado|desbloqueado)\b", t)
    if m:
        f["operador"] = m.group(1)
    return f


ETIQUETAS = {
    "marca": "Marca", "modelo": "Modelo", "tipo": "Tipo", "bluetooth_version": "Bluetooth", "anc": "Cancelación de ruido",
    "ip": "Resistencia (IP)", "autonomia_h": "Autonomía (h)", "microfono": "Micrófono",
    "ajuste_seguro": "Ajuste seguro (gancho/aleta)", "deportivo": "Diseño deportivo", "estuche_carga": "Estuche de carga",
    "procesador": "Procesador", "ram_gb": "RAM (GB)", "almacenamiento_gb": "Almacenamiento (GB)", "ssd": "SSD",
    "pantalla_pulg": "Pantalla (pulg)", "gpu_dedicada": "GPU dedicada", "camara_mp": "Cámara (MP)",
    "bateria_mah": "Batería (mAh)", "5g": "5G", "nfc": "NFC", "operador": "Operador/liberación",
    "ergonomica": "Ergonómica", "lumbar": "Soporte lumbar", "reposabrazos": "Reposabrazos", "reclinable": "Reclinable",
    "malla": "Malla transpirable", "cabecera": "Cabecera", "altura_ajustable": "Altura ajustable",
    "peso_max_kg": "Peso máx. (kg)", "mecanico": "Mecánico", "switches": "Switches", "formato": "Formato",
    "inalambrico": "Inalámbrico/Bluetooth", "rgb": "Retroiluminación/RGB", "hot_swap": "Hot-swap",
    "layout_espanol": "Distribución en español", "silencioso": "Silencioso", "compacto": "Compacto",
}


def _mostrar_caracteristicas(feats, claves):
    """Devuelve (confirmadas {etiqueta: valor}, no_confirmadas [etiquetas])."""
    mostrar = claves if claves else [k for k in ETIQUETAS if k in feats]
    conf, falta = {}, []
    for k in mostrar:
        v = feats.get(k)
        if v in (None, False):
            falta.append(ETIQUETAS.get(k, k))
        else:
            conf[ETIQUETAS.get(k, k)] = "Sí" if v is True else v
    return conf, falta


def extraer_caracteristicas(texto: str):
    """Extrae características de un título o descripción de producto, separando lo confirmado de lo no confirmado."""
    feats = extraer_caracteristicas_texto(texto)
    cat = catalogo._detectar_categoria(texto)
    conf, falta = _mostrar_caracteristicas(feats, catalogo.CATEGORIAS[cat]["claves"] if cat else [])
    return {"categoria": cat, "confirmadas": conf, "no_confirmadas": falta,
            "nota": "Solo se extrae lo que el texto dice; lo no confirmado no significa que no exista."}
