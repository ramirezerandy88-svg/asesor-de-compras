"""Avisos por correo (Gmail) y WhatsApp, y envío del historial por correo."""
import html
import re
import smtplib
import time
from email.message import EmailMessage
from pathlib import Path

import requests

from . import basedatos, config, favoritos, preferencias, reporte_html, utilidades


# ---------- Avisos por WhatsApp (CallMeBot) y correo: solo texto y enlace ----------
def _whatsapp_configurado():
    dig = re.sub(r"\D", "", config.CALLMEBOT_PHONE or "")
    return len(dig) >= 10 and bool(config.CALLMEBOT_APIKEY) and not config.CALLMEBOT_APIKEY.upper().startswith("PEGA")


def _trocear(texto, limite=900):
    partes, actual = [], ""
    for linea in texto.split("\n"):
        if actual and len(actual) + len(linea) + 1 > limite:
            partes.append(actual)
            actual = ""
        actual += ("\n" if actual else "") + linea
    if actual:
        partes.append(actual)
    return partes


def _enviar_whatsapp(texto):
    if not _whatsapp_configurado():
        return False, "WhatsApp no configurado: completa CALLMEBOT_PHONE y CALLMEBOT_APIKEY en el .env"
    try:
        for i, parte in enumerate(_trocear(texto)):
            if i:
                time.sleep(2)
            r = requests.get("https://api.callmebot.com/whatsapp.php",
                             params={"phone": config.CALLMEBOT_PHONE, "text": parte, "apikey": config.CALLMEBOT_APIKEY}, timeout=30)
            if r.status_code != 200 or "error" in r.text.lower():
                return False, f"CallMeBot respondió HTTP {r.status_code}: {r.text.strip()[:140]}"
        return True, "enviado"
    except Exception as e:
        return False, f"No se pudo contactar a CallMeBot: {e}"


def _validar_correo(c):
    return bool(re.fullmatch(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", str(c or "").strip()))


def _clave_correo():
    """La contraseña de aplicación de Google se muestra en bloques con espacios: los quitamos."""
    return re.sub(r"\s", "", config.EMAIL_PASSWORD_APP or "")


def _correo_configurado():
    clave = _clave_correo()
    return _validar_correo(config.EMAIL_REMITENTE) and bool(clave) and not clave.upper().startswith("PEGA")


def _destino_correo(usuario=None):
    """Correo de destino: el del usuario (guardado en su perfil), si no EMAIL_DESTINO, si no el propio remitente."""
    d = (preferencias._get_perfil(usuario).get("email_avisos", "") if usuario and usuario != "sistema" else "") or config.EMAIL_DESTINO or config.EMAIL_REMITENTE
    return d.strip() if _validar_correo(d) else ""


def _enviar_correo(asunto, texto, destino, html_cuerpo=None, adjuntos=None):
    if not _correo_configurado():
        return False, ("Correo no configurado. Ejecuta «python agente_compras.py --configurar-correo»: te pedirá "
                       "tu Gmail y tu contraseña de aplicación y los guarda por ti")
    if not destino:
        return False, "No tengo el correo de destino: dime «mi correo para avisos es tucorreo@gmail.com»"
    try:
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = asunto, config.EMAIL_REMITENTE, destino
        msg.set_content(texto)
        if html_cuerpo:
            msg.add_alternative(html_cuerpo, subtype="html")
        for ruta in adjuntos or []:
            msg.add_attachment(Path(ruta).read_bytes(), maintype="text", subtype="html", filename=Path(ruta).name)
        with smtplib.SMTP(config.EMAIL_SMTP, config.EMAIL_PUERTO, timeout=30) as srv:
            srv.starttls()
            srv.login(config.EMAIL_REMITENTE, _clave_correo())
            srv.send_message(msg)
        return True, f"enviado a {destino}"
    except smtplib.SMTPAuthenticationError:
        return False, ("Gmail rechazó el acceso. Revisa que EMAIL_PASSWORD_APP sea la contraseña de APLICACIÓN de 16 "
                       "caracteres (no tu contraseña normal), que la verificación en dos pasos esté activa y que "
                       "EMAIL_REMITENTE sea la misma cuenta que la generó")
    except (smtplib.SMTPException, OSError) as e:
        return False, f"Error de correo: {e}"


def enviar_notificacion(asunto, texto, usuario=None):
    """Envía por los canales de NOTIFICAR_CANALES. Devuelve [(canal, ok, detalle)]."""
    res = []
    for canal in config.NOTIFICAR_CANALES:
        if canal == "whatsapp":
            ok, det = _enviar_whatsapp(texto)
        elif canal in ("correo", "email", "gmail"):
            ok, det = _enviar_correo(asunto, texto, _destino_correo(usuario))
        else:
            ok, det = False, f"canal desconocido: {canal}"
        res.append((canal, ok, det))
    if not res:
        res.append(("ninguno", False, "NOTIFICAR_CANALES está vacío en el .env"))
    return res


_EJEMPLO_AVISO = ("Cambios de precio\n\n▼ Bajó 16%: $286 → $240 (Amazon) · mínimo registrado\n"
                  "Producto de ejemplo\nhttps://www.amazon.com.mx/")


def configurar_avisos(usuario: str, correo: str):
    """Registra o cambia el correo donde el usuario quiere recibir los avisos de precio y le envía un correo de prueba."""
    correo = str(correo or "").strip().lower()
    if not _validar_correo(correo):
        return {"error": "Ese correo no parece válido.", "reporte": "Ese correo no parece válido. Escríbelo como nombre@gmail.com"}
    preferencias._set_perfil(usuario, "email_avisos", correo)
    ok, det = _enviar_correo("Prueba del Asesor de compras",
                             f"Listo, {usuario}: a este correo te llegarán los avisos de precio de tus favoritos.\n\n"
                             f"Así se verá un aviso real:\n\n{_EJEMPLO_AVISO}", correo)
    if ok:
        return {"reporte": f"Guardé {correo} para tus avisos y te envié un correo de prueba. Revisa tu bandeja (y spam la primera vez)."}
    return {"reporte": f"Guardé {correo} para tus avisos, pero el correo de prueba no salió: {det}"}


def probar_aviso(usuario: str = "sistema", correo: str = ""):
    """Envía un aviso de prueba por los canales activos (correo y/o WhatsApp) para comprobar que las alertas funcionan."""
    if correo and _validar_correo(correo) and usuario != "sistema":
        preferencias._set_perfil(usuario, "email_avisos", correo.strip().lower())
    texto = (f"Prueba del Asesor de compras ({basedatos.ahora()}). Si ves este mensaje, tus avisos de precio funcionan.\n\n"
             f"Así se verá un aviso real:\n\n{_EJEMPLO_AVISO}")
    destino = correo.strip().lower() if _validar_correo(correo) else _destino_correo(usuario)
    res = []
    for canal in config.NOTIFICAR_CANALES:
        if canal in ("correo", "email", "gmail"):
            ok, det = _enviar_correo("Prueba del Asesor de compras", texto, destino)
        elif canal == "whatsapp":
            ok, det = _enviar_whatsapp(texto)
        else:
            ok, det = False, f"canal desconocido: {canal}"
        res.append((canal, ok, det))
    if not res:
        res.append(("ninguno", False, "NOTIFICAR_CANALES está vacío en el .env"))
    L = ["Resultado de la prueba de avisos:"]
    for canal, ok, det in res:
        L.append(f"- {canal}: {'OK: ' + det if ok else 'ERROR: ' + det}")
    return {"reporte": "\n".join(L)}


def _historial_correo(usuario, categoria=""):
    """Arma el historial como texto y como HTML con estilos en línea (Gmail no admite CSS avanzado ni SVG)."""
    favs = favoritos._favoritos(usuario, categoria=categoria)
    if not favs:
        return None
    por_cat = {}
    for f in favs:
        por_cat.setdefault(f["categoria"], []).append(f)
    momentos = {"favorable": "buen momento para comprar", "elevado": "precio elevado: conviene esperar",
                "habitual": "precio habitual"}
    resumen = " · ".join(f"{c} ({len(v)})" for c, v in sorted(por_cat.items()))
    T = [f"Tu historial de favoritos · {basedatos.ahora()}", f"{len(favs)} producto(s)", f"{resumen}"]
    H = ['<div style="font-family:Arial,Helvetica,sans-serif;max-width:640px;margin:auto;color:#1b2236">',
         '<h2 style="margin:0 0 4px">Tu historial de favoritos</h2>',
         f'<p style="color:#667085;margin:0 0 8px">{html.escape(usuario)} · {basedatos.ahora()} · {len(favs)} producto(s)</p>',
         f'<p style="margin:0 0 16px;font-size:14px">{html.escape(resumen)}</p>']
    for cat, lista in sorted(por_cat.items()):
        T.append(f"\n{cat} ({len(lista)})")
        H.append(f'<h3 style="border-bottom:2px solid #e4e7ee;padding-bottom:4px">{html.escape(cat)} ({len(lista)})</h3>')
        for f in lista:
            ev = favoritos._evaluar_timing(f)
            serie = ev["serie"]
            actual = serie[-1][1] if serie else f["precio_guardado"]
            cambio = (actual / f["precio_guardado"] - 1) * 100 if f["precio_guardado"] else 0
            if ev["estado"] == "insuficiente":
                momento = f"historial insuficiente ({ev['dias']}/{config.MIN_DIAS_HISTORIAL} días)"
            else:
                momento = momentos[ev["estado"]]
            if cambio <= -0.5:
                flecha, color = "▼", "#12805c"
            elif cambio >= 0.5:
                flecha, color = "▲", "#b42318"
            else:
                flecha, color = "=", "#667085"
            tienda = utilidades._nombre_tienda(f)
            enlace = utilidades._limpiar_enlace(f["enlace"])
            T += [f"• {f['titulo'][:80]}",
                  f"  {utilidades._fmt(f['precio_guardado'])} → {utilidades._fmt(actual)} {flecha} {cambio:+.1f}% · {tienda} · {momento}",
                  f"  {enlace}"]
            H.append(
                '<div style="border:1px solid #e4e7ee;border-radius:10px;padding:10px 12px;margin:8px 0">'
                f'<div style="font-weight:bold">{html.escape(f["titulo"][:90])}</div>'
                f'<div style="margin:4px 0">{utilidades._fmt(f["precio_guardado"])} → <b>{utilidades._fmt(actual)}</b> '
                f'<span style="color:{color};font-weight:bold">{flecha} {cambio:+.1f}%</span> · {tienda}</div>'
                f'<div style="color:#667085;font-size:13px">{momento}</div>'
                f'<a href="{html.escape(enlace)}" style="color:#2563eb">Ver producto</a></div>')
    pie = ("Los precios son los observados por el agente; no incluyen precios anteriores a que empezaras "
           "a seguir cada producto.")
    T += ["", pie]
    H.append(f'<p style="color:#667085;font-size:12px">{pie}</p></div>')
    return "\n".join(T), "".join(H), len(favs), {c: len(v) for c, v in por_cat.items()}


def enviar_historial(usuario: str, categoria: str = ""):
    """Envía a tu correo tu historial de favoritos (precios, cambios, momento de compra y enlaces), agrupado por categoría, con la página visual adjunta. categoria es opcional."""
    datos = _historial_correo(usuario, categoria)
    if not datos:
        return {"aviso": "No hay favoritos que enviar.", "reporte": "No tienes favoritos guardados (en esa categoría) para enviar."}
    texto, cuerpo_html, n, conteo = datos
    ruta = reporte_html.generar_reporte_html(usuario, categoria)
    destino = _destino_correo(usuario)
    ok, det = _enviar_correo("Tu historial de favoritos", texto, destino,
                             html_cuerpo=cuerpo_html, adjuntos=[ruta] if ruta else None)
    if not ok:
        return {"error": det, "reporte": f"No pude enviar el historial: {det}"}
    por_cat = "\n".join(f"   {c}: {k}" for c, k in sorted(conteo.items()))
    return {"reporte": f"Te envié tu historial ({n} producto(s)) a {destino}, organizado por categoría:\n{por_cat}\n"
                       "Adjunta va la página visual con gráficas (ábrela con doble clic en el navegador)."}


def _eventos_alerta(usuario):
    eventos = []
    for f in favoritos._favoritos(usuario):
        serie = favoritos._serie_precios(f)
        if not serie:
            continue
        actual = serie[-1][1]
        with basedatos.conexion() as c:
            u = c.execute("SELECT precio FROM avisos WHERE favorito_id=? ORDER BY id DESC LIMIT 1", (f["id"],)).fetchone()
        base = u["precio"] if u else f["precio_guardado"]
        if not base:
            continue
        pct = (actual / base - 1) * 100
        if abs(pct) < config.UMBRAL_AVISO_PCT:
            continue
        tipo = "bajó" if pct < 0 else "subió"
        extra = []
        previos = [p for _, p in serie[:-1]]
        if tipo == "bajó":
            if len(serie) >= config.MIN_DIAS_HISTORIAL and previos and actual < min(previos):
                extra.append("Nuevo mínimo registrado")
            with basedatos.conexion() as c:
                fila = c.execute("SELECT precio, precio_original FROM historial_precios WHERE REPLACE(enlace,'-','') LIKE ? ESCAPE '\\' "
                                 "AND precio_original IS NOT NULL ORDER BY id DESC LIMIT 1",
                                 (utilidades._patron_enlace(f["enlace"]),)).fetchone()
            if fila and favoritos._verificar_descuento(f["enlace"], fila["precio"], fila["precio_original"])["estado"] == "inflado":
                extra.append("El descuento publicado parece inflado")
        eventos.append({"fav": f, "tipo": tipo, "base": base, "actual": actual, "pct": pct, "extra": extra})
    return eventos


def _componer_aviso(eventos):
    """Mensaje de WhatsApp: solo notificación + enlace (sin análisis ni imágenes)."""
    L = ["Cambios de precio"]
    for e in eventos:
        f = e["fav"]
        icono = "▼ Bajó" if e["tipo"] == "bajó" else "▲ Subió"
        tienda = utilidades._nombre_tienda(f)
        etiquetas = []
        if any("mínimo" in x for x in e["extra"]):
            etiquetas.append("mínimo registrado")
        if any("inflado" in x for x in e["extra"]):
            etiquetas.append("descuento dudoso")
        cola = (" · " + ", ".join(etiquetas)) if etiquetas else ""
        L.append(f"\n{icono} {abs(e['pct']):.0f}%: {utilidades._fmt(e['base'])} → {utilidades._fmt(e['actual'])} ({tienda}){cola}")
        L.append(str(f["titulo"])[:60])
        L.append(utilidades._limpiar_enlace(f["enlace"]))
    return "\n".join(L)


def revisar_alertas(usuario: str):
    """Actualiza los precios de tus favoritos y, si alguno subió o bajó lo suficiente, te avisa por correo (o WhatsApp) con texto y enlace."""
    res = favoritos._actualizar_favoritos(usuario)
    if not res:
        return {"aviso": "No hay favoritos.", "reporte": "No tienes favoritos guardados para vigilar."}
    L = ["Seguimiento actualizado."]
    for r in res:
        if "error" in r:
            L.append(f"[{r['id']}] {r['titulo'][:50]}: {r['error']}")
    eventos = _eventos_alerta(usuario)
    if not eventos:
        L.append(f"Sin cambios de {config.UMBRAL_AVISO_PCT:g}% o más desde el último aviso: no envié mensaje.")
        return {"reporte": "\n".join(L)}
    texto = _componer_aviso(eventos)
    resultados = enviar_notificacion(f"{len(eventos)} cambio(s) de precio en tus favoritos", texto, usuario)
    enviados = [c for c, ok, _ in resultados if ok]
    if enviados:
        with basedatos.conexion() as c:
            for e in eventos:
                c.execute("INSERT INTO avisos (favorito_id,tipo,precio,fecha) VALUES (?,?,?,?)",
                          (e["fav"]["id"], e["tipo"], e["actual"], basedatos.ahora()))
        L.append("Aviso enviado por: " + ", ".join(enviados))
    else:
        L.append("No pude enviar el aviso (se repetirá en la próxima revisión):")
        for canal, _, det in resultados:
            L.append(f"   - {canal}: {det}")
    L.append("\nMensaje:\n" + texto)
    return {"reporte": "\n".join(L)}