"""Evaluación de requisitos, índice de confianza y emparejamiento de productos entre tiendas."""
import math
import re

from . import utilidades


def evaluar_requisitos(feats, reqs):
    if not reqs:
        return {"valor": None, "detalle": [], "cumple": 0, "total": 0}
    det, tot = [], 0.0
    for r in reqs:
        v = feats.get(r["clave"])
        if r.get("min") is not None:
            if v is None:
                est, p = "no confirmado", 0.3
            elif v >= r["min"]:
                est, p = "cumple", 1.0
            else:
                est, p = "no cumple", 0.0
        else:
            if v:
                est, p = "cumple", 1.0
            elif r.get("alt") and feats.get(r["alt"]):
                est, p = "probable", 0.6
            else:
                est, p = "no confirmado", 0.3
        det.append({"etiqueta": r["etiqueta"], "estado": est})
        tot += p
    return {"valor": tot / len(reqs), "detalle": det,
            "cumple": sum(1 for d in det if d["estado"] == "cumple"), "total": len(reqs)}


def calcular_confianza(item, feats, ajuste, claves):
    """Índice de confianza 0-100 con sus factores. Es una orientación, no una garantía de calidad."""
    fs = []

    def add(nombre, peso, valor, detalle):
        fs.append({"nombre": nombre, "peso": peso, "valor": valor, "detalle": detalle})

    r, n = item.get("rating"), item.get("num_resenas")
    add("Calificación del producto", 25, (r / 5 if r else None), f"{r:.1f}/5" if r else "sin dato en la búsqueda")
    add("Cantidad de reseñas", 20, (min(1.0, math.log10(n + 1) / 3) if n is not None else None),
        f"{n:,} reseñas" if n is not None else "sin dato en la búsqueda")

    if item["tienda"] == "amazon":
        senales = [s for s, ok in (("Amazon's Choice", item.get("eleccion_amazon")), ("Más vendido", item.get("mas_vendido")),
                                   ("Prime", item.get("prime"))) if ok]
        v = min(1.0, 0.5 + 0.2 * bool(item.get("eleccion_amazon")) + 0.15 * bool(item.get("mas_vendido"))
                + 0.15 * bool(item.get("prime")))
        add("Tipo de vendedor / señales de la plataforma", 15, v,
            ", ".join(senales) or "sin insignias (la búsqueda no identifica al vendedor)")
    elif item.get("tienda_oficial"):
        add("Tipo de vendedor / señales de la plataforma", 15, 1.0, "tienda oficial")
    elif item.get("vendedor"):
        add("Tipo de vendedor / señales de la plataforma", 15, 0.5, f"vendido por {item['vendedor']}")
    else:
        add("Tipo de vendedor / señales de la plataforma", 15, None, "sin dato en la búsqueda")

    if claves:
        conf = sum(1 for k in claves if feats.get(k) not in (None, False))
        add("Información disponible", 10, conf / len(claves), f"{conf}/{len(claves)} características confirmadas")
    else:
        add("Información disponible", 10, min(1.0, len(feats) / 6), f"{len(feats)} datos identificados")

    if item["tienda"] == "amazon":
        if item.get("prime"):
            add("Condiciones de entrega", 10, 1.0, "Prime")
        elif item.get("entrega"):
            add("Condiciones de entrega", 10, 0.6, f"entrega: {str(item['entrega'])[:40]}")
        else:
            add("Condiciones de entrega", 10, None, "sin dato")
    else:
        eg = item.get("envio_gratis")
        add("Condiciones de entrega", 10, (None if eg is None else (0.9 if eg else 0.4)),
            "sin dato" if eg is None else ("envío gratis" if eg else "envío con costo"))

    add("Correspondencia con lo solicitado", 10, ajuste["valor"],
        f"{ajuste['cumple']}/{ajuste['total']} requisitos confirmados" if ajuste["total"] else "no hubo requisitos específicos")

    if feats.get("marca"):
        add("Marca identificable", 10, 1.0, f"marca conocida: {feats['marca']}")
    elif feats.get("marca_probable"):
        add("Marca identificable", 10, 0.6, f"marca probable (no verificada): {feats['marca_probable']}")
    else:
        add("Marca identificable", 10, 0.2, "el título no muestra marca: suele ser un producto genérico")

    con_dato = [f for f in fs if f["valor"] is not None]
    peso_dato = sum(f["peso"] for f in con_dato)
    puntaje = round(sum(f["peso"] * f["valor"] for f in con_dato) / peso_dato * 100) if peso_dato else 0
    nota = None
    if r is None and n is None:
        puntaje = min(puntaje, 60)
        nota = "Sin calificación ni reseñas en los datos: el puntaje se limitó a 60 y es poco fiable."
    elif peso_dato < 50:
        nota = "Puntaje basado en pocos datos."
    if nota is None and not feats.get("marca") and not feats.get("marca_probable"):
        nota = "El título no muestra marca: es típico de productos genéricos; revisa bien las reseñas."
    return {"puntaje": puntaje, "factores": fs, "cobertura_datos": peso_dato, "nota": nota}


_STOP = {"para", "con", "de", "el", "la", "los", "las", "y", "en", "un", "una", "por", "sin", "al", "del",
         "nuevo", "original", "pack", "color", "negro", "blanco", "azul", "rojo", "gris"}


def _tokens(titulo):
    return {w for w in re.findall(r"[a-z0-9]+", utilidades._norm(titulo)) if w not in _STOP and len(w) > 1}


def _mismo_producto(a, b):
    """Devuelve 'alta', 'probable' o None según si dos publicaciones parecen el mismo modelo."""
    fa, fb = a["feats"], b["feats"]
    if fa.get("condicion") != fb.get("condicion"):
        return None
    for k in ("almacenamiento_gb", "ram_gb"):
        if fa.get(k) and fb.get(k) and fa[k] != fb[k]:
            return None
    if fa.get("marcas") and fb.get("marcas") and not (set(fa["marcas"]) & set(fb["marcas"])):
        # Sub-marcas conocidas del mismo fabricante
        familias = [{"Soundcore", "Anker"}, {"Redmi", "Xiaomi"}, {"Beats", "Apple"}, {"Cooler Master"}]
        if not any(set(fa["marcas"]) & fam and set(fb["marcas"]) & fam for fam in familias):
            return None
    ma, mb = fa.get("modelo_norm"), fb.get("modelo_norm")
    if ma and mb:
        return "alta" if ma == mb else None
    ta, tb = _tokens(a["titulo"]), _tokens(b["titulo"])
    if ta and tb and len(ta & tb) / len(ta | tb) >= 0.65:
        return "probable"
    return None


def emparejar(candidatos):
    """Agrupa publicaciones equivalentes (de cualquier tienda). Devuelve lista de grupos."""
    grupos = []
    for it in candidatos:
        for g in grupos:
            eq = _mismo_producto(it, g["ofertas"][0])
            if eq:
                g["ofertas"].append(it)
                if eq == "probable":
                    g["equivalencia"] = "probable"
                break
        else:
            grupos.append({"ofertas": [it], "equivalencia": "alta"})
    return grupos
