"""Revisión periódica de precios y envío programado del historial."""
import time

from . import avisos, basedatos, config


def seguimiento_global():
    with basedatos.conexion() as c:
        usuarios = [r["usuario"] for r in c.execute("SELECT DISTINCT usuario FROM favoritos").fetchall()]
    if not usuarios:
        print("No hay favoritos que seguir todavía.")
        return
    for u in usuarios:
        print(f"\n[{basedatos.ahora()}] Revisando favoritos de {u}...")
        print(avisos.revisar_alertas(u).get("reporte"))


def enviar_historial_todos():
    """Manda el historial por correo a cada usuario que tenga favoritos (útil como resumen semanal programado)."""
    with basedatos.conexion() as c:
        usuarios = [r["usuario"] for r in c.execute("SELECT DISTINCT usuario FROM favoritos").fetchall()]
    if not usuarios:
        print("No hay favoritos que enviar todavía.")
        return
    for u in usuarios:
        print(f"[{basedatos.ahora()}] {u}: {avisos.enviar_historial(u)['reporte']}")


def seguimiento_continuo():
    print(f" Seguimiento activo: se revisan los precios cada {config.SEGUIMIENTO_HORAS} h. Ctrl+C para salir.")
    while True:
        seguimiento_global()
        time.sleep(config.SEGUIMIENTO_HORAS * 3600)
