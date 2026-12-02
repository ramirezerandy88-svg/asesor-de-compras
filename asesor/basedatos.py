"""Base de datos SQLite: conexión y creación/migración de tablas."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from . import config


@contextmanager
def conexion():
    c = sqlite3.connect(config.DB_NAME)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def inicializar_bd():
    with conexion() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS historial_precios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            termino TEXT, titulo TEXT, precio REAL, enlace TEXT, fecha TEXT
        );
        CREATE TABLE IF NOT EXISTS favoritos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT, titulo TEXT, precio_guardado REAL, enlace TEXT, fecha TEXT
        );
        CREATE TABLE IF NOT EXISTS seguimiento_precios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            favorito_id INTEGER, precio REAL, fecha TEXT, fuente TEXT
        );
        CREATE TABLE IF NOT EXISTS perfil (
            usuario TEXT, clave TEXT, valor TEXT, fecha TEXT,
            PRIMARY KEY (usuario, clave)
        );
        CREATE TABLE IF NOT EXISTS ultima_recomendacion (
            usuario TEXT PRIMARY KEY, datos TEXT, pendiente INTEGER, fecha TEXT
        );
        CREATE TABLE IF NOT EXISTS conversaciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT, mensaje TEXT, respuesta TEXT, fecha TEXT
        );
        CREATE TABLE IF NOT EXISTS cache_busquedas (
            clave TEXT PRIMARY KEY, datos TEXT, ts REAL
        );
        CREATE TABLE IF NOT EXISTS cuota_api (
            api TEXT PRIMARY KEY, restante INTEGER, limite INTEGER, ts TEXT
        );
        CREATE TABLE IF NOT EXISTS avisos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            favorito_id INTEGER, tipo TEXT, precio REAL, fecha TEXT
        );
        """)
        # Migraciones para bases creadas con versiones anteriores
        for tabla, col, tipo in [
            ("historial_precios", "tienda", "TEXT DEFAULT 'mercadolibre'"),
            ("favoritos", "modelo", "TEXT"),
            ("favoritos", "plataforma", "TEXT DEFAULT 'mercadolibre'"),
            ("favoritos", "caracteristicas", "TEXT"),
            ("favoritos", "categoria", "TEXT"),
            ("historial_precios", "precio_original", "REAL"),
            ("favoritos", "tienda_nombre", "TEXT"),
        ]:
            try:
                c.execute(f"ALTER TABLE {tabla} ADD COLUMN {col} {tipo}")
            except sqlite3.OperationalError:
                pass
