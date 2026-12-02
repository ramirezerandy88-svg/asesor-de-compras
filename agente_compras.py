"""
ASESOR PERSONAL DE COMPRAS (agente autónomo)
Amazon México + otras tiendas de México vía Google Shopping (RapidAPI) + Ollama (LLM local) + SQLite

Uso:
    python agente_compras.py                         -> chat en consola
    python agente_compras.py --web                   -> interfaz de chat en el navegador (http://127.0.0.1:8000)
    python agente_compras.py --seguimiento           -> revisa una vez los precios de favoritos y avisa por correo si cambiaron
    python agente_compras.py --seguimiento-continuo  -> lo repite cada SEGUIMIENTO_HORAS horas
    python agente_compras.py --probar-aviso [correo] -> manda un correo de prueba (al correo indicado o al del .env)
    python agente_compras.py --diagnostico           -> prueba cada API y muestra el motivo exacto de un error (403, 429...)
    python agente_compras.py --enviar-historial      -> manda tu historial de favoritos por correo (útil como resumen semanal)
    python agente_compras.py --configurar-correo     -> asistente: registra TU Gmail y TU contraseña de aplicación

Reparto de trabajo:
  * El LLM (controlador) decide QUÉ herramienta usar y con qué parámetros.
  * Python hace el trabajo determinista: extraer características, emparejar,
    calcular confianza, puntuar y calcular historial (los LLM locales fallan en cuentas
    y tienden a inventar especificaciones).
"""
import sys

from asesor import asistente, avisos, basedatos, config, controlador, seguimiento, tiendas, web


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    basedatos.inicializar_bd()
    if config._ENV_ENCONTRADO is None:
        print(f"No encontré el archivo de configuración .env; lo crearé en: {config.ENV_PATH}")
    elif config._ENV_ENCONTRADO.name != ".env":
        print(f"Tu archivo de configuración se llama «{config._ENV_ENCONTRADO.name}»; renómbralo a «.env» (con el punto).")
    if "--configurar-correo" in sys.argv:
        asistente.configuracion_inicial(forzar_correo=True)
        sys.exit()
    necesita_api = any(a in sys.argv for a in ("--seguimiento", "--seguimiento-continuo"))
    if necesita_api and not config.RAPIDAPI_KEY:
        print(f"Falta RAPIDAPI_KEY (busqué en {config.ENV_PATH}). Ejecuta «python agente_compras.py» para configurarla.")
        sys.exit(1)
    if "--probar-aviso" in sys.argv:
        i = sys.argv.index("--probar-aviso")
        extra = sys.argv[i + 1] if len(sys.argv) > i + 1 else ""
        print(avisos.probar_aviso("sistema", extra if "@" in extra else "")["reporte"])
        sys.exit()
    if "--diagnostico" in sys.argv:
        print(tiendas.diagnostico_apis()["reporte"])
        sys.exit()
    if "--enviar-historial" in sys.argv:
        seguimiento.enviar_historial_todos()
        sys.exit()
    if "--seguimiento" in sys.argv:
        seguimiento.seguimiento_global()
        sys.exit()
    if "--seguimiento-continuo" in sys.argv:
        seguimiento.seguimiento_continuo()
        sys.exit()

    if "--web" in sys.argv:
        asistente.configuracion_inicial()
        controlador.configurar_ollama()
        web.iniciar()
        sys.exit()

    print("=" * 70)
    print(f"ASESOR DE COMPRAS · Amazon {config.AMAZON_COUNTRY} + tiendas de México  (escribe 'salir')")
    print("=" * 70)
    asistente.configuracion_inicial()          # solo pregunta lo que falte (key y correo)
    controlador.configurar_ollama()

    usuario_actual = input("\nTu nombre: ").strip() or "Usuario"
    memoria_chat = controlador.cargar_memoria(usuario_actual)

    while True:
        mensaje = input(f"\n[{usuario_actual}]: ").strip()
        if not mensaje:
            print("   (No recibí texto. Escribe tu mensaje y presiona Enter. Si no ves lo que escribes, "
                  "prueba en una ventana de PowerShell fuera de VS Code.)")
            continue
        if mensaje.lower() in ("salir", "exit", "quit"):
            print("Sesión finalizada.")
            break
        print(f"\n Recibí: {mensaje}")
        print(" Pensando...")
        respuesta, pasos = controlador.controlador_agente(mensaje, usuario_actual, memoria_chat)
        if pasos:
            print("\n     Decisiones del controlador    ")
            for p in pasos:
                print(f"Paso {p['paso']}: {p['pensamiento']} -> {p['herramienta']}({p['parametros']})")
        print(f"\nAgente:\n{respuesta}")
