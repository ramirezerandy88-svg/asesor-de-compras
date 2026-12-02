"""Favoritos, historial de precios, momento de compra y verificación de descuentos."""
import json
import re
import statistics
import webbrowser
from datetime import datetime
from difflib import SequenceMatcher

from . import basedatos, catalogo, config, recomendador, reporte_html, tiendas, utilidades


def _registrar_precio(favorito_id, precio, fuente):
    with basedatos.conexion() as c:
        c.execute("INSERT INTO seguimiento_precios (favorito_id,precio,fecha,fuente) VALUES (?,?,?,?)",
                  (favorito_id, precio, basedatos.ahora(), fuente))


def guardar_favorito(usuario: str, opcion: int = 0, titulo: str = ""):
    """Guarda como favorito el producto que el usuario eligió de la última recomendación (opcion = 1, 2 o 3) y lo clasifica por categoría. Se usa automáticamente cuando el usuario dice cuál le gustó, sin que pida 'favorito'."""
    rec = recomendador._cargar_recomendacion(usuario)
    if not rec or not rec.get("opciones"):
        return {"error": "No hay una recomendación reciente de la que elegir. Pídeme primero una búsqueda."}
    ops = rec["opciones"]
    sel = None
    try:
        if opcion and 1 <= int(opcion) <= len(ops):
            sel = ops[int(opcion) - 1]
    except (ValueError, TypeError):
        pass
    if sel is None and titulo:
        tn = utilidades._norm(titulo)
        mejor = max(ops, key=lambda o: SequenceMatcher(None, tn, utilidades._norm(o["titulo"])).ratio()
                    + (0.5 if tn in utilidades._norm(o["titulo"]) else 0))
        if tn in utilidades._norm(mejor["titulo"]) or SequenceMatcher(None, tn, utilidades._norm(mejor["titulo"])).ratio() > 0.4:
            sel = mejor
    if sel is None:
        return {"error": f"No identifiqué cuál elegiste. Dime el número (1 a {len(ops)})."}

    categoria = catalogo.clasificar_producto(sel["titulo"], rec.get("categoria"))
    por_modelo = False
    if categoria == "Otros":                       # las reglas no lo reconocieron: lo intenta el modelo local
        deducida = catalogo.clasificar_con_llm(sel["titulo"])
        if deducida:
            categoria, por_modelo = deducida, True
    with basedatos.conexion() as c:
        ya = c.execute("SELECT id FROM favoritos WHERE usuario=? AND enlace=?", (usuario, sel["enlace"])).fetchone()
        if ya:
            recomendador._guardar_recomendacion(usuario, rec, pendiente=0)
            return {"ok": True, "id": ya["id"], "reporte": f"Ese producto ya estaba en tus favoritos (id {ya['id']})."}
        cur = c.execute(
            "INSERT INTO favoritos (usuario,titulo,precio_guardado,enlace,fecha,modelo,plataforma,caracteristicas,categoria,"
            "tienda_nombre) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (usuario, sel["titulo"], sel["precio"], sel["enlace"], basedatos.ahora(), sel.get("modelo"), sel["tienda"],
             json.dumps(sel["confirmadas"], ensure_ascii=False), categoria, sel.get("tienda_nombre")))
        fid = cur.lastrowid
    _registrar_precio(fid, sel["precio"], "seleccion")
    recomendador._guardar_recomendacion(usuario, rec, pendiente=0)
    tienda = utilidades._nombre_tienda(sel)
    txt = (f"Guardé en tus favoritos (id {fid}): {sel['titulo']}\n"
           f"   Categoría: {categoria} | Precio registrado: {utilidades._fmt(sel['precio'])} en {tienda} | {datetime.now():%Y-%m-%d}\n"
           f"   Le daré seguimiento de precio. Pídeme «muéstrame mi historial», «¿lo compro o espero?» o «revisa mis alertas».")
    if por_modelo:
        txt += f"\n   (Deduje la categoría con el modelo local; si no es correcta dime: «mueve el favorito {fid} a Escolar».)"
    elif categoria == "Otros":
        txt += f"\n   No reconocí su categoría. Si quieres clasificarlo, dime por ejemplo: «mueve el favorito {fid} a Escolar»."
    return {"ok": True, "id": fid, "reporte": txt}


def cambiar_categoria(usuario: str, favorito_id: int, categoria: str):
    """Mueve un favorito a otra categoría (por ejemplo Escolar, Maquillaje y belleza, Electrodomésticos). Acepta categorías nuevas."""
    cat = catalogo._resolver_categoria(categoria)
    if not cat:
        return {"error": "Dime el nombre de la categoría."}
    with basedatos.conexion() as c:
        cur = c.execute("UPDATE favoritos SET categoria=? WHERE id=? AND usuario=?", (cat, int(favorito_id), usuario))
    if not cur.rowcount:
        return {"error": "No encontré ese favorito."}
    return {"ok": True, "reporte": f"Listo: el favorito {favorito_id} ahora está en «{cat}»."}


def eliminar_favorito(usuario: str, id: int):
    """Elimina un favorito por su id."""
    with basedatos.conexion() as c:
        cur = c.execute("DELETE FROM favoritos WHERE id=? AND usuario=?", (int(id), usuario))
        if cur.rowcount:
            c.execute("DELETE FROM seguimiento_precios WHERE favorito_id=?", (int(id),))
            c.execute("DELETE FROM avisos WHERE favorito_id=?", (int(id),))
    return {"ok": cur.rowcount > 0, "reporte": "Favorito eliminado." if cur.rowcount else "No encontré ese favorito."}


def _favoritos(usuario, consulta="", categoria=""):
    with basedatos.conexion() as c:
        filas = [dict(f) for f in c.execute("SELECT * FROM favoritos WHERE usuario=? ORDER BY id", (usuario,)).fetchall()]
        for f in filas:
            if not f.get("categoria"):
                f["categoria"] = catalogo.clasificar_producto(f["titulo"])
                c.execute("UPDATE favoritos SET categoria=? WHERE id=?", (f["categoria"], f["id"]))
    if categoria:
        cat = catalogo._resolver_categoria(categoria)
        filas = [f for f in filas if cat and utilidades._norm(f["categoria"]) == utilidades._norm(cat)]
    if consulta:
        q = utilidades._norm(consulta)
        palabras = [w for w in re.findall(r"[a-z0-9]+", q) if len(w) > 3]
        filtrados = [f for f in filas if any(w[:5] in utilidades._norm(f["titulo"]) for w in palabras)]
        filas = filtrados or filas
    return filas


def _serie_precios(fav):
    """Un precio (el mínimo) por día, combinando seguimiento y búsquedas anteriores de la misma publicación."""
    patron = utilidades._patron_enlace(fav["enlace"])
    with basedatos.conexion() as c:
        a = c.execute("SELECT substr(fecha,1,10) d, MIN(precio) p FROM seguimiento_precios WHERE favorito_id=? GROUP BY d",
                      (fav["id"],)).fetchall()
        b = c.execute("SELECT substr(fecha,1,10) d, MIN(precio) p FROM historial_precios WHERE REPLACE(enlace,'-','') LIKE ? ESCAPE '\\' GROUP BY d",
                      (patron,)).fetchall()
    serie = {}
    for r in list(b) + list(a):
        serie[r["d"]] = min(serie.get(r["d"], r["p"]), r["p"])
    return sorted(serie.items())


def _evaluar_timing(fav):
    """Evalúa el momento de compra con el historial observado. estado: insuficiente, favorable, habitual o elevado."""
    serie = _serie_precios(fav)
    r = {"serie": serie, "dias": len(serie), "estado": "insuficiente"}
    if len(serie) < config.MIN_DIAS_HISTORIAL:
        return r
    fecha, actual = serie[-1]
    prev = [p for _, p in serie[:-1]]
    prom = statistics.mean(prev)
    var = (actual / prom - 1) * 100
    r.update({"fecha": fecha, "actual": actual, "promedio": prom, "minimo": min(prev), "maximo": max(prev),
              "variacion": var, "dias_previos": len(prev),
              "estado": "favorable" if var <= -5 else ("elevado" if var >= 5 else "habitual")})
    return r


def consultar_historial(usuario: str, consulta: str = "", categoria: str = ""):
    """Muestra tus productos favoritos (opcionalmente de una categoría) con precio guardado y última observación, y abre una página visual con tarjetas y gráficas. No hace búsquedas nuevas."""
    favs = _favoritos(usuario, consulta, categoria)
    if not favs:
        if categoria:
            return {"aviso": "sin favoritos en esa categoría",
                    "reporte": f"No tienes favoritos en la categoría «{catalogo._resolver_categoria(categoria)}»."}
        return {"aviso": "No hay favoritos guardados.", "reporte": "Aún no tienes productos guardados. Cuando te recomiende opciones y me digas cuál te gustó, la guardaré automáticamente."}
    L = ["Tus productos guardados:"]
    por_cat = {}
    for f in favs:
        por_cat.setdefault(f["categoria"], []).append(f)
    for cat, lista in por_cat.items():
        L.append(f"\n{cat} ({len(lista)})")
        for f in lista:
            serie = _serie_precios(f)
            tienda = utilidades._nombre_tienda(f)
            L.append(f"  [{f['id']}] {f['titulo'][:80]}")
            L.append(f"     Guardado el {str(f['fecha'])[:10]} a {utilidades._fmt(f['precio_guardado'])} en {tienda}")
            if serie:
                d, p = serie[-1]
                cambio = (p / f["precio_guardado"] - 1) * 100 if f["precio_guardado"] else 0
                flecha = "▼" if cambio <= -0.5 else ("▲" if cambio >= 0.5 else "=")
                L.append(f"     {flecha} Última observación ({d}): {utilidades._fmt(p)} ({cambio:+.1f}% vs. guardado) · {len(serie)} día(s) de registro")
            L.append(f"     {utilidades._limpiar_enlace(f['enlace'])}")
    ruta = reporte_html.generar_reporte_html(usuario, categoria)
    if ruta:
        L.append(f"\nHistorial visual (tarjetas y gráficas): {ruta}")
        if config.ABRIR_NAVEGADOR:
            try:
                webbrowser.open(ruta.as_uri())
                L.append("   Lo abrí en tu navegador.")
            except Exception:
                pass
    return {"reporte": "\n".join(L)}


def registrar_precio(usuario: str, favorito_id: int, precio: float):
    """Registra manualmente un precio observado (que el usuario vio) para un favorito."""
    p = utilidades._num(precio)
    if not p or p <= 0:
        return {"error": "El precio debe ser un número positivo."}
    with basedatos.conexion() as c:
        f = c.execute("SELECT id FROM favoritos WHERE id=? AND usuario=?", (int(favorito_id), usuario)).fetchone()
    if not f:
        return {"error": "No encontré ese favorito."}
    _registrar_precio(int(favorito_id), p, "manual")
    return {"ok": True, "reporte": f"Registré {utilidades._fmt(p)} para el favorito {favorito_id}."}


def _buscar_publicacion(fav):
    termino = " ".join(str(fav["titulo"]).split()[:8])
    if fav.get("plataforma") == "amazon":
        items, err = tiendas.buscar_amazon_api(termino, 20)
    else:
        items, err = tiendas.buscar_tiendas_api(termino, 40)
    if err:
        return None, err
    objetivo = utilidades._id_enlace(fav["enlace"])
    for i in items or []:
        if utilidades._id_enlace(i["enlace"]) == objetivo:
            return i, None
    tn = utilidades._norm(fav["titulo"])
    # Por título solo se acepta la misma tienda (Coppel no es Liverpool aunque vendan el mismo modelo)
    candidatos = [i for i in items or [] if not fav.get("tienda_nombre") or i.get("tienda_nombre") == fav["tienda_nombre"]]
    mejor = max(candidatos, key=lambda i: SequenceMatcher(None, tn, utilidades._norm(i["titulo"])).ratio(), default=None)
    if mejor and SequenceMatcher(None, tn, utilidades._norm(mejor["titulo"])).ratio() >= 0.75:
        return mejor, None
    return None, "No encontré la publicación en los resultados actuales."


def _actualizar_favoritos(usuario, favorito_id=None):
    favs = _favoritos(usuario)
    if favorito_id:
        favs = [f for f in favs if f["id"] == int(favorito_id)]
    res = []
    for f in favs:
        item, err = _buscar_publicacion(f)
        if item:
            _registrar_precio(f["id"], item["precio"], "consulta")
            res.append({"id": f["id"], "titulo": f["titulo"], "precio": item["precio"], "guardado": f["precio_guardado"]})
        else:
            res.append({"id": f["id"], "titulo": f["titulo"], "error": err})
    return res


def consultar_precio_actual(usuario: str, favorito_id: int = 0):
    """Actualiza el precio de los favoritos consultando de nuevo las tiendas (gasta cuota; usa caché reciente) y lo registra en el historial."""
    res = _actualizar_favoritos(usuario, favorito_id or None)
    if not res:
        return {"aviso": "No hay favoritos para actualizar.", "reporte": "No tienes favoritos guardados para actualizar."}
    L = ["Precios actualizados:"]
    for r in res:
        if "error" in r:
            L.append(f"- [{r['id']}] {r['titulo'][:60]}: {r['error']}")
        else:
            cambio = (r["precio"] / r["guardado"] - 1) * 100 if r["guardado"] else 0
            L.append(f"- [{r['id']}] {r['titulo'][:60]}: {utilidades._fmt(r['precio'])} ({cambio:+.1f}% vs. precio guardado {utilidades._fmt(r['guardado'])})")
    L.append("(Los datos de Amazon pueden tener hasta 12 h por la caché que protege tu cuota.)")
    return {"reporte": "\n".join(L)}


def recomendar_timing(usuario: str, favorito_id: int = 0):
    """Analiza el historial de precios de un favorito y recomienda comprar o esperar. Si hay poco historial, lo dice."""
    favs = _favoritos(usuario)
    if favorito_id:
        favs = [f for f in favs if f["id"] == int(favorito_id)]
    if not favs:
        return {"aviso": "No hay favoritos.", "reporte": "No tienes favoritos guardados para analizar."}
    L = []
    for f in favs[:5]:
        ev = _evaluar_timing(f)
        L.append(f"[{f['id']}] {f['titulo'][:70]}")
        if ev["estado"] == "insuficiente":
            L.append(f"   Historial insuficiente: {ev['dias']} día(s) con registro (necesito al menos {config.MIN_DIAS_HISTORIAL}). "
                     f"No puedo recomendar comprar o esperar sin fundamento todavía. Actualiza el precio en distintos días.")
            continue
        estado, rec = {
            "favorable": ("favorable (por debajo de su promedio)", "COMPRAR: el precio está por debajo de lo habitual."),
            "elevado": ("elevado (por encima de su promedio)", "ESPERAR: el precio está por encima de lo habitual."),
            "habitual": ("habitual", "SIN VENTAJA CLARA: si lo necesitas, el precio es normal; si no, puedes seguir observando."),
        }[ev["estado"]]
        L.append(f"   Precio actual ({ev['fecha']}): {utilidades._fmt(ev['actual'])} → {estado}")
        L.append(f"   Historial previo ({ev['dias_previos']} día(s)): promedio {utilidades._fmt(ev['promedio'])}, mínimo {utilidades._fmt(ev['minimo'])}, "
                 f"máximo {utilidades._fmt(ev['maximo'])}; variación vs. promedio {ev['variacion']:+.1f}%")
        if ev["actual"] <= ev["minimo"] * 1.02:
            L.append("   Está en o cerca de su mínimo registrado.")
        L.append(f"   Recomendación: {rec}")
        if ev["dias"] < 7:
            L.append("   Aviso: es poco historial (menos de 7 días); la conclusión puede cambiar.")
        L.append("   Nota: el historial es el que has acumulado tú con búsquedas; no incluye precios previos a que empezaras a seguirlo.")
    return {"reporte": "\n".join(L)}


# ---------- Detector de descuentos falsos ----------
def _historial_enlace(enlace):
    patron = utilidades._patron_enlace(enlace)
    with basedatos.conexion() as c:
        filas = c.execute("SELECT substr(fecha,1,10) d, MIN(precio) p FROM historial_precios WHERE REPLACE(enlace,'-','') LIKE ? ESCAPE '\\' "
                          "GROUP BY d ORDER BY d", (patron,)).fetchall()
    return [(r["d"], r["p"]) for r in filas]


def _verificar_descuento(enlace, precio, precio_original):
    """Compara el 'precio anterior' publicado con los precios que realmente se han observado de esa publicación."""
    if not precio_original or precio_original <= precio:
        return {"estado": "sin_descuento", "texto": "No publica un descuento."}
    pct = round((1 - precio / precio_original) * 100)
    serie = _historial_enlace(enlace)
    if len(serie) < config.MIN_DIAS_HISTORIAL:
        return {"estado": "no_verificable",
                "texto": f"Publica {pct}% de descuento (precio anterior {utilidades._fmt(precio_original)}). No lo puedo verificar todavía: "
                         f"solo {len(serie)} día(s) de historial (necesito {config.MIN_DIAS_HISTORIAL})."}
    precios = [p for _, p in serie]
    maximo, mediana = max(precios), statistics.median(precios)
    real = round((1 - precio / mediana) * 100)
    real_txt = (f"el descuento real contra su mediana observada ({utilidades._fmt(mediana)}) es {real}%, no {pct}%"
                if real > 0 else f"hoy cuesta {utilidades._fmt(precio)}, sin ahorro frente a su mediana observada ({utilidades._fmt(mediana)})")
    if precio_original > maximo * 1.10:
        return {"estado": "inflado",
                "texto": f"Descuento dudoso: el precio anterior publicado ({utilidades._fmt(precio_original)}) es mayor que el máximo que he "
                         f"observado ({utilidades._fmt(maximo)}); {real_txt}."}
    return {"estado": "consistente",
            "texto": f"Descuento consistente con el historial observado (máximo {utilidades._fmt(maximo)}); {real_txt}."}


def verificar_descuento(usuario: str, opcion: int = 0, favorito_id: int = 0):
    """Verifica si el descuento publicado de una opción recomendada (opcion) o de tus favoritos es real, comparándolo con el historial de precios observado."""
    L = []
    if opcion:
        rec = recomendador._cargar_recomendacion(usuario)
        try:
            o = rec["opciones"][int(opcion) - 1] if int(opcion) >= 1 else None
        except Exception:
            o = None
        if not o:
            return {"error": "No encontré esa opción en la última recomendación."}
        v = _verificar_descuento(o["enlace"], o["precio"], o.get("precio_original"))
        L.append(f"Opción {opcion} — {o['titulo'][:70]}\n   {v['texto']}")
    else:
        favs = _favoritos(usuario)
        if favorito_id:
            favs = [f for f in favs if f["id"] == int(favorito_id)]
        if not favs:
            return {"aviso": "No hay favoritos.", "reporte": "No tienes favoritos para revisar."}
        for f in favs:
            with basedatos.conexion() as c:
                fila = c.execute("SELECT precio, precio_original FROM historial_precios WHERE REPLACE(enlace,'-','') LIKE ? ESCAPE '\\' "
                                 "AND precio_original IS NOT NULL ORDER BY id DESC LIMIT 1",
                                 (utilidades._patron_enlace(f["enlace"]),)).fetchone()
            if fila:
                v = _verificar_descuento(f["enlace"], fila["precio"], fila["precio_original"])
                L.append(f"[{f['id']}] {f['titulo'][:60]}\n   {v['texto']}")
            else:
                L.append(f"[{f['id']}] {f['titulo'][:60]}\n   En su última consulta no publicaba descuento.")
    L.append("Nota: solo conozco los precios que el agente ha observado; no veo el historial completo de la tienda.")
    return {"reporte": "\n".join(L)}
