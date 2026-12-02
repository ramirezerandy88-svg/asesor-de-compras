"""Perfil y preferencias del usuario."""
import re

from . import basedatos, extraccion, utilidades


def _get_perfil(usuario):
    with basedatos.conexion() as c:
        return {f["clave"]: f["valor"] for f in
                c.execute("SELECT clave, valor FROM perfil WHERE usuario=?", (usuario,)).fetchall()}


def _set_perfil(usuario, clave, valor):
    with basedatos.conexion() as c:
        c.execute("INSERT OR REPLACE INTO perfil VALUES (?,?,?,?)", (usuario, clave.lower().strip(), str(valor), basedatos.ahora()))


def _aprender_preferencias(usuario, mensaje):
    """Detecta preferencias estables en el mensaje y las guarda. Devuelve lo aprendido."""
    t = utilidades._norm(mensaje)
    aprendido = []
    if re.search(r"solo (?:productos )?nuevos|nunca reacondicionad|que sea nuevo|siempre nuevo|sin reacondicionad", t):
        _set_perfil(usuario, "condicion", "nuevo")
        aprendido.append("condición: solo productos nuevos")
    elif re.search(r"acepto (?:usados|reacondicionad)|reacondicionado esta bien|no importa (?:si es )?(?:usado|reacondicionad)", t):
        _set_perfil(usuario, "condicion", "cualquiera")
        aprendido.append("condición: acepto usados/reacondicionados")
    if re.search(r"solo prime|con prime|prefiero prime|que tenga prime|siempre prime", t):
        _set_perfil(usuario, "prime", "si")
        aprendido.append("prefieres envío Prime")
    if re.search(r"prefiero|siempre compro|marca favorita|me gustan? las marcas?|me gusta la marca|solo marca", t):
        marcas = [m for m in extraccion.MARCAS if re.search(r"\b" + re.escape(utilidades._norm(m)) + r"\b", t)]
        if marcas:
            previas = [x for x in _get_perfil(usuario).get("marcas_preferidas", "").split(",") if x]
            nuevas = previas + [m for m in marcas if m not in previas]
            _set_perfil(usuario, "marcas_preferidas", ",".join(nuevas))
            aprendido.append("marcas preferidas: " + ", ".join(nuevas))
    m = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", str(mensaje))
    # Las palabras clave se buscan fuera de la dirección (si no, "gmail" de la propia dirección lo activaría)
    t_sin_direccion = t.replace(m.group(0).lower(), " ") if m else t
    if m and re.search(r"correo|e-?mail|\bmail\b|gmail|avis|notific|alert", t_sin_direccion):
        _set_perfil(usuario, "email_avisos", m.group(0).lower())
        aprendido.append("correo para avisos: " + m.group(0).lower())
    return aprendido


def _resumen_perfil(usuario):
    p = _get_perfil(usuario)
    return "; ".join(f"{k}={v}" for k, v in p.items()) or "(sin preferencias guardadas)"


def perfil_usuario(usuario: str, accion: str = "ver", clave: str = "", valor: str = ""):
    """Consulta, guarda o borra preferencias del usuario. accion: ver, guardar o borrar. Ejemplos de clave: marcas_preferidas, condicion, prime, presupuesto_habitual."""
    accion = utilidades._norm(accion)
    if accion == "guardar":
        if not clave or valor in (None, ""):
            return {"error": "Para guardar necesito clave y valor."}
        _set_perfil(usuario, clave, valor)
        return {"ok": True, "guardado": {clave: valor}}
    if accion == "borrar":
        with basedatos.conexion() as c:
            cur = c.execute("DELETE FROM perfil WHERE usuario=? AND clave=?", (usuario, clave.lower().strip()))
        return {"ok": cur.rowcount > 0, "borrado": clave}
    p = _get_perfil(usuario)
    if not p:
        return {"aviso": "Aún no hay preferencias guardadas.", "reporte": "Aún no tengo preferencias guardadas tuyas. Se irán guardando cuando me las menciones (por ejemplo: «prefiero la marca Soundcore» o «solo productos nuevos»)."}
    return {"perfil": p, "reporte": "Tu perfil guardado:\n" + "\n".join(f"- {k}: {v}" for k, v in p.items())
            + "\nPuedes pedirme cambiar o borrar cualquiera."}
