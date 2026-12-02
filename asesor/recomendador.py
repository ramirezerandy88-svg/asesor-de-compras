"""Asesoría de compra: arma el top 3, la comparación y la recomendación."""
import json
import re

from . import analisis, basedatos, catalogo, config, extraccion, favoritos, preferencias, tiendas, utilidades


def _preparar(item, categoria):
    item["feats"] = extraccion.extraer_caracteristicas_texto(item["titulo"])
    if item.get("condicion") in ("used", "usado", "reacondicionado", "refurbished", "reconditioned"):
        item["feats"]["condicion"] = "reacondicionado/usado"
    return item


_RUIDO_INICIO = (r"^\s*(?:hola[,!.\s]*)?(?:(?:quiero|necesito|busco|buscar|quisiera|me gustar[ií]a|estoy buscando|voy a comprar|comprar|"
                 r"ay[uú]dame a (?:encontrar|elegir)|recomi[eé]ndame|recomienda(?:me)?|sug[ií]ereme)\s+)+"
                 r"(?:(?:un|una|unos|unas|el|la|los|las|algo|alg[uú]n|alguna|mi|mis|buen[oa]s?)\s+)*")
_PRESUPUESTO = (r"\b(?:m[aá]ximo|max\.?|hasta|menos de|no m[aá]s de|por debajo de|presupuesto(?: m[aá]ximo)?(?: de)?|tope(?: de)?|gastar)"
                r"\s*\$?\s*\d[\d,\.]*" + catalogo.NO_ES_DINERO + r"\s*(?:mil\b|k\b)?\s*(?:pesos|mxn)?|\$\s*\d[\d,\.]*\s*(?:mil\b|k\b)?|\b\d[\d,\.]*\s*(?:pesos|mxn)\b")
_GENERICO_EXCLUIR = r"\b(repuesto|repuestos|refaccion|refacciones|reemplazo)\b"


def _inferir_producto(texto):
    """Deduce qué producto se busca (sin importar la categoría). Devuelve (consulta_completa, consulta_corta)."""
    t = re.sub(_PRESUPUESTO, " ", str(texto or ""), flags=re.I)
    t = re.sub(_RUIDO_INICIO, "", t, flags=re.I)
    t = re.sub(r"\b(?:por favor|gracias)\b|[?!¿¡]+|\.(?=\s|$)", " ", t, flags=re.I)
    t = re.sub(r"\s*,\s*", " ", t)
    palabras = t.split()
    while len(palabras) > 1 and palabras[min(len(palabras), 8) - 1].lower() in ("de", "para", "con", "y", "en", "a", "del", "la", "el", "un", "una") and len(palabras) >= 8:
        palabras.pop(7)
    largo = " ".join(palabras[:8]).strip()
    while largo.split() and largo.split()[-1].lower() in ("de", "para", "con", "y", "en", "a", "del", "la", "el", "un", "una"):
        largo = " ".join(largo.split()[:-1])
    corto = re.split(r"\s+(?:para|con|que|ideal|de uso)\s+", largo, maxsplit=1, flags=re.I)[0].strip()
    return largo, (corto if corto and corto.lower() != largo.lower() else "")


def _filtrar(items, categoria, presupuesto, perfil, vistos, excluir_extra=None):
    cat = dict(catalogo.CATEGORIAS.get(categoria, {}))
    if not cat.get("excluir") and excluir_extra:
        cat["excluir"] = excluir_extra
    kept, exc, sobre = [], {"reacondicionados": 0, "accesorios": 0, "fuera_presupuesto": 0}, []
    acepta_usados = perfil.get("condicion") == "cualquiera"
    for it in items:
        ident = utilidades._id_enlace(it["enlace"])
        if ident in vistos:
            continue
        vistos.add(ident)
        _preparar(it, categoria)
        if cat.get("excluir") and re.search(cat["excluir"], utilidades._norm(it["titulo"])):
            exc["accesorios"] += 1
            continue
        if not acepta_usados and it["feats"].get("condicion"):
            exc["reacondicionados"] += 1
            continue
        kept.append(it)
    # precio mínimo plausible (evita accesorios baratos), solo si no vacía todo
    pmin = cat.get("precio_min")
    if pmin:
        plaus = [i for i in kept if i["precio"] >= pmin]
        if plaus:
            exc["accesorios"] += len(kept) - len(plaus)
            kept = plaus
    if presupuesto:
        dentro = [i for i in kept if i["precio"] <= presupuesto]
        sobre = sorted([i for i in kept if i["precio"] > presupuesto], key=lambda i: i["precio"])
        exc["fuera_presupuesto"] = len(sobre)
        kept = dentro
    return kept, exc, sobre


def _ventajas_desventajas(g, grupos_top):
    o = g["oferta"]
    ven, des = [], []
    precios = [x["oferta"]["precio"] for x in grupos_top]
    if o["precio"] == min(precios) and len(grupos_top) > 1:
        ven.append(f"Es la más económica del top ({utilidades._fmt(o['precio'])})")
    elif len(grupos_top) > 1:
        des.append(f"Cuesta {utilidades._fmt(o['precio'] - min(precios))} más que la más barata del top")
    rs = [x["oferta"].get("rating") or 0 for x in grupos_top]
    if o.get("rating") and o["rating"] == max(rs) and len(grupos_top) > 1:
        ven.append(f"Mejor calificación del top ({o['rating']:.1f}★)")
    if o.get("num_resenas") is not None and o["num_resenas"] >= 500:
        ven.append(f"Muy reseñada ({o['num_resenas']:,} reseñas): calificación más fiable")
    if o.get("num_resenas") is not None and o["num_resenas"] < 20:
        des.append(f"Pocas reseñas ({o['num_resenas']}): su calificación es menos fiable")
    if o.get("rating") is None:
        des.append("La búsqueda no trae calificación")
    aj = g["ajuste"]
    if aj["total"]:
        if aj["cumple"] == aj["total"]:
            ven.append("Confirma todos los requisitos que pediste")
        sin = [d["etiqueta"] for d in aj["detalle"] if d["estado"] in ("no confirmado", "no cumple")]
        if sin:
            des.append("No confirma: " + ", ".join(sin[:3]))
    if o["tienda"] == "amazon" and o.get("prime"):
        ven.append("Envío Prime")
    if o["tienda"] != "amazon" and o.get("envio_gratis"):
        ven.append("Envío gratis")
    if len(g["ofertas"]) > 1:
        ven.append("Disponible en varias tiendas/publicaciones: puedes comparar oferta")
    if g["confianza"]["puntaje"] < 50:
        des.append("Índice de confianza bajo: pocos datos o señales débiles")
    return ven[:4], des[:3]


# Pesos del puntaje final: (precio, reseñas, características, confianza general). Cámbialos aquí si quieres.
PESOS = {"barato": (0.45, 0.20, 0.20, 0.15),
         "calidad": (0.15, 0.35, 0.30, 0.20),
         "equilibrado": (0.30, 0.30, 0.25, 0.15)}


def _s_resenas(o):
    """0-1 con promedio bayesiano: pocas reseñas jalan la calificación hacia 4.0 (poco fiable). None si no hay dato."""
    r, n = o.get("rating"), o.get("num_resenas")
    if r is None:
        return None
    n = n or 0
    m, c = 50, 4.0
    return ((n * r + m * c) / (n + m)) / 5


def _s_caracteristicas(g, claves):
    """0-1: requisitos pedidos que se confirman (70 %) + cuántas características de la categoría se confirman (30 %)."""
    feats = g["oferta"]["feats"]
    frac = (sum(1 for k in claves if feats.get(k) not in (None, False)) / len(claves)) if claves else min(1.0, len(feats) / 6)
    g["n_conf"], g["n_claves"] = (round(frac * len(claves)) if claves else len(feats)), len(claves)
    v = g["ajuste"]["valor"]
    return frac if v is None else 0.7 * v + 0.3 * frac


def _texto_resenas(o):
    r, n = o.get("rating"), o.get("num_resenas")
    if r is None:
        return "sin reseñas en los datos de la tienda"
    if n is None:
        return f"{r:.1f}★ (sin número de reseñas)"
    nivel = ("muy fiable" if n >= 500 else "fiable" if n >= 100 else "poco fiable: pocas reseñas" if n < 30 else "moderadamente fiable")
    return f"{r:.1f}★ con {n:,} reseñas ({nivel})"


def _analisis(top):
    """Compara las opciones en costo, características y reseñas y explica por qué se recomienda la opción 1.
    Devuelve (lineas_por_opcion, veredicto)."""
    def nombre(g):
        return f"opción {top.index(g) + 1} ({utilidades._nombre_tienda(g['oferta'])})"

    pmin = min(g["oferta"]["precio"] for g in top)
    lineas = []
    for n, g in enumerate(top, 1):
        o, aj = g["oferta"], g["ajuste"]
        dif = o["precio"] - pmin
        precio = utilidades._fmt(o["precio"]) + (" (la más barata)" if dif == 0 and len(top) > 1 else f" (+{utilidades._fmt(dif)} vs. la más barata)" if dif else "")
        carac = (((f"cumple {aj['cumple']}/{aj['total']} de lo que pediste; " if aj["total"] else "")
                  + f"{g['n_conf']}/{g['n_claves']} características clave confirmadas") if g["n_claves"]
                 else f"{g['n_conf']} dato(s) identificado(s) en el título")
        lineas.append(f"{n}) {utilidades._nombre_tienda(o)}\n     Reseñas: {_texto_resenas(o)}\n     Precio: {precio}\n     Características: {carac}")

    a, oa = top[0], top[0]["oferta"]
    encabezado = f"opción 1 · {utilidades._nombre_tienda(oa)} · {utilidades._fmt(oa['precio'])}"
    if len(top) == 1:
        return lineas, encabezado + "\n   Es la única opción que cumple tus criterios."
    barata = min(top, key=lambda g: g["oferta"]["precio"])
    mas_carac = max(top, key=lambda g: g["s_carac"])
    mejores_res = max(top, key=lambda g: g["s_res"] if g["s_res"] is not None else -1)
    gana_p = oa["precio"] <= barata["oferta"]["precio"]
    gana_c = a["s_carac"] >= mas_carac["s_carac"]
    gana_r = a["s_res"] is not None and a["s_res"] >= mejores_res["s_res"]

    V = [encabezado]
    V.append("   - Costo: " + ("es la más barata de las opciones." if gana_p else
                                f"cuesta {utilidades._fmt(oa['precio'] - barata['oferta']['precio'])} más que la {nombre(barata)}, la más barata."))
    aj = a["ajuste"]
    base = (f"cumple {aj['cumple']}/{aj['total']} de lo que pediste" if aj["total"]
            else f"{a['n_conf']} característica(s) confirmada(s) en el título")
    V.append(f"   - Características: {base}" + ("; es la que más confirma." if gana_c else f"; la {nombre(mas_carac)} confirma más."))
    if mejores_res["s_res"] is None:
        V.append("   - Reseñas: ninguna opción trae reseñas en los datos de la tienda.")
    else:
        om = mejores_res["oferta"]
        V.append(f"   - Reseñas: {_texto_resenas(oa)}" + ("; la mejor valorada al ponderar calificación y número de reseñas." if gana_r else
                 f"; la {nombre(mejores_res)} tiene mejores reseñas ({om['rating']:.1f}★ con {om.get('num_resenas') or 0:,} opiniones)."))
    gana = [k for k, v in (("costo", gana_p), ("características", gana_c), ("reseñas", gana_r)) if v]
    if len(gana) == 3:
        V.append("   Por qué esta: es la mejor en costo, características y reseñas a la vez.")
    elif gana:
        V.append("   Por qué esta: es la mejor en " + (", ".join(gana[:-1]) + " y " + gana[-1] if len(gana) > 1 else gana[0])
                 + "; sumando los tres criterios es la que más te conviene.")
    else:
        V.append("   Por qué esta: no gana en un solo criterio, pero sumando costo, características y reseñas es la de mejor equilibrio.")
    if a["confianza"]["puntaje"] < 45:
        V.append("   Ojo: hay pocos datos, tómala como orientación.")
    if top[1]["puntaje"] and a["puntaje"] - top[1]["puntaje"] < 0.03:
        V.append(f"   La {nombre(top[1])} queda muy cerca: si para ti pesa más otro criterio, también es buena elección.")
    return lineas, "\n".join(V)


def _top_variado(grupos, n=3):
    """Top n por puntaje, pero sin que las n opciones sean todas de la misma plataforma: si hay productos de otra
    tienda, el mejor de ellos ocupa el último lugar (así siempre puedes comparar entre tiendas)."""
    top = grupos[:n]
    plataformas = {g["oferta"]["tienda"] for g in top}
    if len(top) == n and len(plataformas) == 1:
        otra = next((g for g in grupos[n:] if g["oferta"]["tienda"] not in plataformas), None)
        if otra:
            otra["por_variedad"] = True
            top = top[:n - 1] + [otra]
    return top


def _guardar_recomendacion(usuario, rec, pendiente=1):
    with basedatos.conexion() as c:
        c.execute("INSERT OR REPLACE INTO ultima_recomendacion VALUES (?,?,?,?)",
                  (usuario, json.dumps(rec, ensure_ascii=False, default=str), pendiente, basedatos.ahora()))


def _cargar_recomendacion(usuario):
    with basedatos.conexion() as c:
        f = c.execute("SELECT datos, pendiente FROM ultima_recomendacion WHERE usuario=?", (usuario,)).fetchone()
    if not f:
        return None
    rec = json.loads(f["datos"])
    rec["pendiente"] = bool(f["pendiente"])
    return rec


_REDUNDANTES = ("Es la más económica", "Cuesta ", "Mejor calificación", "Muy reseñada", "Pocas reseñas", "Confirma todos los requisitos")


def _render_reporte(rec):
    """Reporte compacto: encabezado, recomendación y 3 tarjetas cortas (sin repetir datos)."""
    L = []
    cat = catalogo.CATEGORIAS.get(rec.get("categoria") or "", {})
    nombre = cat.get("nombre") or rec.get("producto") or "producto"
    ppto = f"máx. {utilidades._fmt(rec['presupuesto'])}" if rec.get("presupuesto") else "sin presupuesto"
    L.append(f"{nombre.capitalize()} · {ppto} · {rec.get('analizados', 0)} publicaciones → {rec.get('grupos', 0)} productos distintos")
    if rec.get("requisitos"):
        L.append("Pediste: " + "; ".join(r["etiqueta"] for r in rec["requisitos"]))
    if rec.get("perfil_aplicado"):
        L.append("Tu perfil: " + rec["perfil_aplicado"])
    for e in rec.get("errores", []):
        L.append(f"Aviso: {e}")
    exc = rec.get("excluidos", {})
    extra = [f"{v} {k.replace('_', ' ')}" for k, v in exc.items() if v]
    if extra:
        L.append("Descartados: " + ", ".join(extra))

    ops = rec.get("opciones", [])
    if not ops:
        L.append("\nNo encontré opciones que cumplan los criterios.")
        return "\n".join(L)

    L.append("")
    L.append(f"MI RECOMENDACIÓN: {rec.get('razon_mejor', '')}")
    L.append("\nLAS 3 OPCIONES:" if len(ops) == 3 else "\nOPCIONES:")
    for n, o in enumerate(ops, 1):
        tienda = utilidades._nombre_tienda(o)
        aj = o["ajuste"]
        L.append(f"\n{n}) {'[RECOMENDADA] ' if n == 1 else ''}{o['titulo'][:95]}")
        L.append(f"   {tienda} · {utilidades._fmt(o['precio'])} · {_texto_resenas(o)} · Confianza {o['confianza']['puntaje']}/100")
        if o.get("descuento_texto"):
            L.append(f"   {o['descuento_texto']}")
        carac = ", ".join(f"{k}: {v}" for k, v in list(o["confirmadas"].items())[:6])
        if aj["total"]:
            L.append(f"   Cumple {aj['cumple']}/{aj['total']} de lo que pediste" + (f" · {carac}" if carac else ""))
        elif carac:
            L.append(f"   Características: {carac}")
        if not aj["total"] and o["no_confirmadas"]:
            L.append("   Sin confirmar: " + ", ".join(o["no_confirmadas"][:3]))
        pros = [v for v in o["ventajas"] if not v.startswith(_REDUNDANTES)][:2]
        contras = [d for d in o["desventajas"] if not d.startswith(_REDUNDANTES)][:2]
        if pros:
            L.append("   A favor: " + "; ".join(pros))
        if contras:
            L.append("   En contra: " + "; ".join(contras))
        for of in o.get("otras_ofertas", [])[:1]:
            t2 = utilidades._nombre_tienda(of)
            L.append(f"   ↔ También en {t2}: {utilidades._fmt(of['precio'])}")
        if o.get("equivalencia") == "probable":
            L.append("   Emparejada por similitud de título: verifica que sea la misma versión.")
        if o["confianza"].get("nota"):
            L.append(f"   Ojo: {o['confianza']['nota']}")
        L.append(f"   {utilidades._limpiar_enlace(o['enlace'])}")

    if rec.get("guia"):
        L.append(f"\nConsejo: {rec['guia'][0]}")
    for n in rec.get("notas", []):
        L.append(n)
    L.append("\nDatos tomados de las tiendas (reseñas y título); el índice de confianza es orientativo.")
    L.append(f"¿Cuál te gustó? Dime el número (1 a {len(ops)}) y la guardo en tus favoritos con seguimiento de precio.")
    return "\n".join(L)


def plan_de_busqueda(necesidad: str, presupuesto_max=None, producto: str = ""):
    """Interpreta la necesidad: detecta categoría, presupuesto, requisitos y arma las consultas, sin buscar todavía."""
    necesidad, producto = str(necesidad or ""), str(producto or "")
    texto = f"{producto} {necesidad}"
    cat = catalogo._detectar_categoria(texto)
    ppto = catalogo.leer_presupuesto(presupuesto_max) or catalogo._extraer_presupuesto(necesidad)
    reqs = catalogo._detectar_requisitos(necesidad, cat)
    falta = []
    if not cat and not producto.strip():
        falta.append("qué producto buscas")
    return {
        "categoria": cat, "presupuesto": ppto, "requisitos": [r["etiqueta"] for r in reqs],
        "consultas": catalogo._construir_consultas(cat, producto.strip() or necesidad[:40], reqs) if (cat or producto.strip()) else [],
        "guia": catalogo.CATEGORIAS[cat]["guia"] if cat else [],
        "falta_informacion": falta,
    }


def asesorar_compra(usuario: str, necesidad: str, presupuesto_max=None, prioridad: str = "equilibrado", producto: str = ""):
    """Asesoría completa: planifica, busca en Amazon y otras tiendas de México (Google Shopping), extrae características, empareja, puntúa y entrega top 3 con comparación y mejor opción. necesidad = mensaje completo del usuario; producto solo si no es audífonos, laptop, celular, silla o teclado; prioridad: barato, calidad o equilibrado."""
    necesidad = str(necesidad or producto or "").strip()
    texto = f"{producto} {necesidad}"
    cat = catalogo._detectar_categoria(texto)
    producto = str(producto or "").strip()
    alternas = []
    if not cat and not producto:
        producto, corto = _inferir_producto(necesidad)
        alternas = [corto] if corto else []
    if not cat and not producto:
        return {"falta_informacion": "No identifiqué qué producto buscas.",
                "reporte": "No logré identificar qué producto necesitas. ¿Qué tipo de producto buscas (por ejemplo: audífonos, laptop, celular, silla, teclado u otro) y para qué lo usarás?"}

    perfil = preferencias._get_perfil(usuario)
    ppto = catalogo.leer_presupuesto(presupuesto_max) or catalogo._extraer_presupuesto(necesidad)
    reqs = catalogo._detectar_requisitos(necesidad, cat)
    consultas = catalogo._construir_consultas(cat, producto or necesidad[:40], reqs)
    if not cat:
        consultas = [producto] + alternas       # producto fuera de las 5 categorías: la consulta sale de lo que escribió el usuario
    claves = catalogo.CATEGORIAS[cat]["claves"] if cat else []
    max_q = max(1, config.MAX_CONSULTAS) if cat else max(2, config.MAX_CONSULTAS)
    excluir_extra = None if (cat or re.search(_GENERICO_EXCLUIR, utilidades._norm(necesidad))) else _GENERICO_EXCLUIR

    candidatos, sobre, busquedas, errores = [], [], [], []
    vistos = set()
    exc_total = {"reacondicionados": 0, "accesorios": 0, "fuera_presupuesto": 0}
    for consulta in consultas[:max_q]:
        ot, e_ot, am, e_am = tiendas._buscar_ambas(consulta)
        busquedas.append({"consulta": consulta, "amazon": len(am), "tiendas": len(ot)})
        for e in (e_ot, e_am):
            if e and e not in errores:
                errores.append(e)
        kept, exc, s = _filtrar(ot + am, cat, ppto, perfil, vistos, excluir_extra)
        candidatos.extend(kept)
        sobre.extend(s)
        for k in exc_total:
            exc_total[k] += exc[k]
        if e_ot and e_am and not ot and not am:
            break   # las dos tiendas rechazaron la petición: otra consulta solo gastaría intentos
        if len(candidatos) >= config.MIN_RESULTADOS:
            break   # ya hay suficiente información: el agente detiene búsquedas innecesarias

    rec = {"necesidad": necesidad, "categoria": cat, "producto": producto, "presupuesto": ppto,
           "prioridad": prioridad, "requisitos": [{"etiqueta": r["etiqueta"]} for r in reqs],
           "busquedas": busquedas, "errores": errores, "excluidos": exc_total, "opciones": [],
           "guia": catalogo.CATEGORIAS[cat]["guia"] if cat else [], "notas": []}

    if perfil:
        aplicados = [f"{k}={v}" for k, v in perfil.items() if k in ("marcas_preferidas", "condicion", "prime")]
        if aplicados:
            rec["perfil_aplicado"] = ", ".join(aplicados)
    if not ppto and perfil.get("presupuesto_habitual"):
        rec["notas"].append(f"Tu presupuesto habitual guardado es ${perfil['presupuesto_habitual']}; dime si quieres que lo use como tope.")

    if not candidatos:
        if not busquedas or all(b["amazon"] == 0 and b["tiendas"] == 0 for b in busquedas):
            if errores:
                txt = ("No pude consultar las tiendas: " + " | ".join(errores)
                       + "\n   Para ver el motivo exacto de cada API ejecuta: python agente_compras.py --diagnostico")
            else:
                txt = "Las tiendas no devolvieron resultados para esa búsqueda. Prueba con otros términos."
            return {"error": txt, "reporte": txt, "errores": errores}
        lineas = [_render_reporte(rec), ""]
        if sobre:
            lineas.append(f"Nada entra en {utilidades._fmt(ppto)}. Lo más cercano por encima del presupuesto:")
            for i in sobre[:3]:
                lineas.append(f"- {utilidades._fmt(i['precio'])} {i['titulo'][:70]} ({utilidades._nombre_tienda(i)}) {i['enlace']}")
            lineas.append("¿Quieres subir un poco el presupuesto?")
        return {"aviso": "sin resultados dentro de criterios", "reporte": "\n".join(lineas)}

    # Emparejar, puntuar y clasificar
    grupos = analisis.emparejar(candidatos)
    for g in grupos:
        g["ofertas"].sort(key=lambda o: o["precio"])
        g["oferta"] = g["ofertas"][0]
        o = g["oferta"]
        g["ajuste"] = analisis.evaluar_requisitos(o["feats"], reqs)
        g["confianza"] = analisis.calcular_confianza(o, o["feats"], g["ajuste"], claves)

    precios = [g["oferta"]["precio"] for g in grupos]
    pmin, pmax = min(precios), max(precios)
    w_p, w_r, w_c, w_f = PESOS.get(prioridad, PESOS["equilibrado"])
    marcas_pref = [utilidades._norm(m) for m in perfil.get("marcas_preferidas", "").split(",") if m]
    for g in grupos:
        o = g["oferta"]
        g["s_precio"] = 1 - (o["precio"] - pmin) / ((pmax - pmin) or 1)
        g["s_res"] = _s_resenas(o)
        g["s_carac"] = _s_caracteristicas(g, claves)
        s_conf = g["confianza"]["puntaje"] / 100
        s_res = g["s_res"] if g["s_res"] is not None else s_conf   # sin reseñas: no se premia ni se regala nota alta
        score = w_p * g["s_precio"] + w_r * s_res + w_c * g["s_carac"] + w_f * s_conf
        if g["s_res"] is None:
            score -= 0.05
        if marcas_pref and utilidades._norm(o["feats"].get("marca", "")) in marcas_pref:
            score += 0.05
        if perfil.get("prime") == "si" and o.get("prime"):
            score += 0.03
        g["puntaje"] = round(score, 4)
    grupos.sort(key=lambda g: g["puntaje"], reverse=True)
    top = _top_variado(grupos)

    opciones = []
    for g in top:
        o = g["oferta"]
        ven, des = _ventajas_desventajas(g, top)
        if g.get("por_variedad"):
            ven.insert(0, "Mejor opción de otra tienda: la incluí para que compares entre tiendas")
        conf, falta = extraccion._mostrar_caracteristicas(o["feats"], claves)
        opciones.append({
            "titulo": o["titulo"], "tienda": o["tienda"], "tienda_nombre": o.get("tienda_nombre"),
            "precio": o["precio"], "enlace": o["enlace"],
            "rating": o.get("rating"), "num_resenas": o.get("num_resenas"),
            "marca": o["feats"].get("marca"), "modelo": o["feats"].get("modelo"),
            "feats": o["feats"], "confirmadas": conf, "no_confirmadas": falta,
            "confianza": g["confianza"], "ajuste": g["ajuste"], "puntaje": g["puntaje"],
            "ventajas": ven, "desventajas": des, "equivalencia": g["equivalencia"],
            "descuento_pct": o.get("descuento_pct"), "precio_original": o.get("precio_original"),
            "otras_ofertas": [{"tienda": x["tienda"], "tienda_nombre": x.get("tienda_nombre"), "precio": x["precio"],
                               "enlace": x["enlace"]} for x in g["ofertas"][1:3]],
        })
    for op in opciones:
        if op.get("descuento_pct") and op["descuento_pct"] >= 15:
            op["descuento_texto"] = favoritos._verificar_descuento(op["enlace"], op["precio"], op["precio_original"])["texto"]
    rec["opciones"] = opciones
    rec["analizados"] = len(candidatos)
    rec["grupos"] = len(grupos)
    rec["comparativa"], rec["razon_mejor"] = _analisis(top)
    if opciones[0]["confianza"]["puntaje"] < 45:
        rec["notas"].append("Ojo: ninguna opción tiene datos sólidos: trata este resultado como orientativo.")
    if len(opciones) < 3:
        rec["notas"].append(f"Solo encontré {len(opciones)} producto(s) distintos que cumplen los criterios.")

    rec["reporte"] = _render_reporte(rec)
    _guardar_recomendacion(usuario, rec, pendiente=1)
    return {"reporte": rec["reporte"], "top3": [o["titulo"] for o in opciones]}


def comparar_productos(usuario: str):
    """Vuelve a mostrar la comparación del top 3 de la última recomendación, sin buscar de nuevo (no gasta cuota)."""
    rec = _cargar_recomendacion(usuario)
    if not rec or not rec.get("opciones"):
        return {"error": "No hay una recomendación previa. Primero usa asesorar_compra."}
    _guardar_recomendacion(usuario, rec, pendiente=1)
    return {"reporte": _render_reporte(rec)}


def emparejar_productos(usuario: str):
    """Muestra qué publicaciones de la última recomendación están en varias tiendas (mismo modelo), sin gastar cuota."""
    rec = _cargar_recomendacion(usuario)
    if not rec or not rec.get("opciones"):
        return {"error": "No hay una recomendación previa."}
    lineas = []
    for n, o in enumerate(rec["opciones"], 1):
        if o.get("otras_ofertas"):
            dets = ", ".join(f"{utilidades._nombre_tienda(x)} {utilidades._fmt(x['precio'])}" for x in o["otras_ofertas"])
            lineas.append(f"Opción {n} ({o['titulo'][:50]}): también en {dets}. Equivalencia {o.get('equivalencia')}.")
        else:
            lineas.append(f"Opción {n} ({o['titulo'][:50]}): solo se encontró una publicación equivalente.")
    return {"reporte": "\n".join(lineas)}


def indice_confianza(usuario: str, opcion: int = 1):
    """Explica el índice de confianza de una opción de la última recomendación (factores y qué datos faltan)."""
    rec = _cargar_recomendacion(usuario)
    if not rec or not rec.get("opciones"):
        return {"error": "No hay una recomendación previa."}
    try:
        n = int(opcion)
    except (TypeError, ValueError):
        n = 0
    if not 1 <= n <= len(rec["opciones"]):
        return {"error": f"Opción inválida: elige de 1 a {len(rec['opciones'])}."}
    o = rec["opciones"][n - 1]
    c = o["confianza"]
    L = [f"Índice de confianza de la opción {opcion}: {c['puntaje']}/100 (datos disponibles: {c['cobertura_datos']}% de los factores)"]
    for f in c["factores"]:
        if f["valor"] is None:
            L.append(f"- {f['nombre']} (peso {f['peso']}): sin dato → no se incluyó")
        else:
            L.append(f"- {f['nombre']} (peso {f['peso']}): {f['detalle']} → {round(f['valor'] * 100)}%")
    if c.get("nota"):
        L.append("" + c["nota"])
    L.append("Es una orientación, no una garantía de calidad.")
    return {"reporte": "\n".join(L)}