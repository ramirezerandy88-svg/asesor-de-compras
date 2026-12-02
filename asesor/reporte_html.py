"""Página visual del historial (tarjetas y gráficas)."""
import html
import re
import statistics

from . import basedatos, config, favoritos, utilidades


# ---------- Historial visual (página HTML) ----------
_HTML_CSS = """
:root{--bg:#f4f6fb;--card:#fff;--txt:#1b2236;--sub:#667085;--line:#e4e7ee;--azul:#2563eb;--verde:#12805c;--verde-bg:#dcf5ea;--rojo:#b42318;--rojo-bg:#fde4e1;--gris-bg:#eceff5}
@media (prefers-color-scheme:dark){:root{--bg:#0f1420;--card:#171e2e;--txt:#e8ecf5;--sub:#9aa5bd;--line:#273049;--azul:#6ea0ff;--verde:#4ade9a;--verde-bg:#12392c;--rojo:#ff8a7a;--rojo-bg:#431d19;--gris-bg:#222b40}}
*{box-sizing:border-box}body{margin:0;font-family:Arial,Helvetica,sans-serif;background:var(--bg);color:var(--txt);padding:24px}
.wrap{max-width:1100px;margin:0 auto}h1{margin:0 0 4px;font-size:26px}.sub{color:var(--sub);font-size:13px;margin-bottom:20px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:20px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px}.tile b{display:block;font-size:26px;margin-top:4px}.tile span{font-size:12px;color:var(--sub);text-transform:uppercase;letter-spacing:.04em}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:18px}.chip{border:1px solid var(--line);background:var(--card);color:var(--txt);padding:7px 14px;border-radius:999px;cursor:pointer;font-size:13px}.chip.on{background:var(--azul);color:#fff;border-color:var(--azul)}
.grupo h2{font-size:18px;margin:22px 0 10px}.grupo h2 small{color:var(--sub);font-weight:normal}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;display:flex;flex-direction:column;gap:10px}
.top{display:flex;justify-content:space-between;gap:8px;align-items:flex-start}.tienda{font-size:11px;background:var(--gris-bg);padding:3px 9px;border-radius:999px;white-space:nowrap}
.titulo{font-size:14px;line-height:1.35;font-weight:bold}.precio{font-size:28px;font-weight:bold}
.cambio{display:inline-block;margin-left:8px;font-size:13px;padding:3px 9px;border-radius:999px;vertical-align:middle}
.baja{background:var(--verde-bg);color:var(--verde)}.sube{background:var(--rojo-bg);color:var(--rojo)}.igual{background:var(--gris-bg);color:var(--sub)}
.det{font-size:12px;color:var(--sub);line-height:1.6}.nota{font-size:12px;color:var(--sub);background:var(--gris-bg);border-radius:10px;padding:10px;text-align:center}
.tag{font-size:12px;font-weight:bold;padding:6px 10px;border-radius:10px;display:inline-block}
.btn{margin-top:auto;display:block;text-align:center;text-decoration:none;background:var(--azul);color:#fff;padding:9px;border-radius:10px;font-size:13px}
.pie{margin-top:26px;font-size:12px;color:var(--sub)}
"""


def _svg_sparkline(valores, ancho=260, alto=64, color="#2563eb"):
    if len(valores) < 2:
        return ""
    mn, mx = min(valores), max(valores)
    rango = (mx - mn) or 1
    pad = 7
    pts = []
    for i, v in enumerate(valores):
        x = pad + i * (ancho - 2 * pad) / (len(valores) - 1)
        y = alto - pad - (v - mn) / rango * (alto - 2 * pad)
        pts.append((x, y))
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    ux, uy = pts[-1]
    return (f'<svg viewBox="0 0 {ancho} {alto}" width="100%" height="{alto}" role="img" aria-label="Evolución del precio">'
            f'<polyline fill="none" stroke="{color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" points="{path}"/>'
            f'<circle cx="{ux:.1f}" cy="{uy:.1f}" r="4.5" fill="{color}"/></svg>')


def _tarjeta_html(f):
    e = html.escape
    ev = favoritos._evaluar_timing(f)
    serie = ev["serie"]
    actual = serie[-1][1] if serie else f["precio_guardado"]
    guardado = f["precio_guardado"] or actual
    cambio = (actual / guardado - 1) * 100 if guardado else 0
    clase, flecha = ("baja", "▼") if cambio <= -0.5 else (("sube", "▲") if cambio >= 0.5 else ("igual", "●"))
    tienda = utilidades._nombre_tienda(f)
    tags = {"favorable": ("  Buen momento para comprar", "baja"), "elevado": ("Conviene esperar", "sube"),
            "habitual": ("Precio habitual", "igual"),
            "insuficiente": (f"  Historial insuficiente ({ev['dias']}/{config.MIN_DIAS_HISTORIAL} días)", "igual")}
    ttxt, tcls = tags[ev["estado"]]
    spark = _svg_sparkline([p for _, p in serie], color="#12805c" if clase == "baja" else ("#b42318" if clase == "sube" else "#2563eb"))
    if not spark:
        spark = '<div class="nota">Aún no hay suficientes observaciones para dibujar la gráfica.<br>Actualiza tus precios en distintos días.</div>'
    det = [f"Guardado: {utilidades._fmt(guardado)} el {e(str(f['fecha'])[:10])}", f"{len(serie)} día(s) con observaciones"]
    if len(serie) >= 2:
        ps = [p for _, p in serie]
        det.append(f"Mínimo {utilidades._fmt(min(ps))} · Promedio {utilidades._fmt(statistics.mean(ps))} · Máximo {utilidades._fmt(max(ps))}")
    return (
        f'<div class="card" data-cat="{e(f["categoria"])}">'
        f'<div class="top"><div class="titulo">{e(str(f["titulo"])[:95])}</div><span class="tienda">{tienda}</span></div>'
        f'<div><span class="precio">{utilidades._fmt(actual)}</span><span class="cambio {clase}">{flecha} {cambio:+.1f}%</span></div>'
        f'{spark}<div class="det">{"<br>".join(e(d) for d in det)}</div>'
        f'<div><span class="tag {tcls}">{e(ttxt)}</span></div>'
        f'<a class="btn" href="{e(utilidades._limpiar_enlace(f["enlace"]))}" target="_blank" rel="noopener">Ver producto</a></div>')


def generar_reporte_html(usuario, categoria=""):
    favs = favoritos._favoritos(usuario, categoria=categoria)
    if not favs:
        return None
    bajaron = subieron = 0
    ahorro = 0.0
    for f in favs:
        serie = favoritos._serie_precios(f)
        actual = serie[-1][1] if serie else f["precio_guardado"]
        if f["precio_guardado"]:
            d = actual - f["precio_guardado"]
            if d / f["precio_guardado"] <= -0.005:
                bajaron += 1
                ahorro += -d
            elif d / f["precio_guardado"] >= 0.005:
                subieron += 1
    grupos = {}
    for f in favs:
        grupos.setdefault(f["categoria"], []).append(f)
    chips = ['<button class="chip on" data-cat="*">Todas</button>'] + [
        f'<button class="chip" data-cat="{html.escape(c)}">{html.escape(c)} ({len(v)})</button>' for c, v in grupos.items()]
    secciones = "".join(
        f'<section class="grupo"><h2>{html.escape(c)} <small>({len(v)})</small></h2><div class="grid">'
        + "".join(_tarjeta_html(f) for f in v) + "</div></section>" for c, v in grupos.items())
    js = ("document.querySelectorAll('.chip').forEach(function(ch){ch.addEventListener('click',function(){var c=ch.dataset.cat;"
          "document.querySelectorAll('.chip').forEach(function(x){x.classList.toggle('on',x===ch)});"
          "document.querySelectorAll('.card').forEach(function(k){k.style.display=(c==='*'||k.dataset.cat===c)?'':'none'});"
          "document.querySelectorAll('.grupo').forEach(function(g){var v=[].some.call(g.querySelectorAll('.card'),function(k){return k.style.display!=='none'});g.style.display=v?'':'none'});});});")
    doc = (
        '<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>Mi historial de compras</title><style>{_HTML_CSS}</style></head><body><div class="wrap">'
        f'<h1> Mi historial de compras</h1><div class="sub">{html.escape(usuario)} · actualizado {basedatos.ahora()}</div>'
        '<div class="tiles">'
        f'<div class="tile"><span>Productos</span><b>{len(favs)}</b></div>'
        f'<div class="tile"><span>Bajaron de precio</span><b style="color:var(--verde)">▼ {bajaron}</b></div>'
        f'<div class="tile"><span>Subieron de precio</span><b style="color:var(--rojo)">▲ {subieron}</b></div>'
        f'<div class="tile"><span>Ahorro vs. lo guardado</span><b>{utilidades._fmt(ahorro)}</b></div></div>'
        f'<div class="chips">{"".join(chips)}</div>{secciones}'
        '<div class="pie">Los precios son los observados por el agente en las búsquedas y actualizaciones que has hecho; '
        'no incluyen precios anteriores a que empezaras a seguir cada producto.</div>'
        f'</div><script>{js}</script></body></html>')
    carpeta = config.BASE_DIR / "reportes"
    carpeta.mkdir(exist_ok=True)
    nombre = re.sub(r"[^a-zA-Z0-9_-]+", "_", usuario) or "usuario"
    ruta = carpeta / f"historial_{nombre}.html"
    ruta.write_text(doc, encoding="utf-8")
    return ruta
