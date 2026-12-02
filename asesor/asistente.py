"""Asistente de primera vez: pide key y Gmail y los guarda en el .env."""
import re

from . import avisos, config


def _pedir_secreto(texto):
    try:
        import getpass
        return getpass.getpass(texto).strip()
    except Exception:
        return input(texto).strip()


def configuracion_inicial(forzar_correo=False):
    """Asistente de primera vez: pide lo que falte y lo guarda. Cada persona usa SU propia key y SU propio Gmail."""
    
    if not config.RAPIDAPI_KEY:
        print("\nFalta tu RapidAPI key (gratis en rapidapi.com; suscríbete al plan gratis de «Real-Time Amazon Data» y de «Real-Time Product Search»).")
        k = input("   Pega tu RapidAPI key (Enter para omitir): ").strip()
        if k:
            config._guardar_env("RAPIDAPI_KEY", k)
            config.RAPIDAPI_KEY = k
            print(f"   Guardada en {config.ENV_PATH}")
    if "correo" in config.NOTIFICAR_CANALES and (forzar_correo or not avisos._correo_configurado()):
        print("\nAVISOS POR CORREO: te avisaré cuando bajen o suban de precio tus favoritos.")
        print("   Los avisos los envía TU Gmail y llegan a TU Gmail; nadie más participa.")
        print("   Necesito tu Gmail y una «contraseña de aplicación» (no es tu contraseña normal):")
        print("   1) Activa la verificación en 2 pasos en tu cuenta de Google.")
        print("   2) Entra a https://myaccount.google.com/apppasswords, escribe un nombre y pulsa Crear.")
        print("   3) Copia las 16 letras que te muestra (se ven una sola vez).")
        while True:
            c = input("\n   Tu Gmail (Enter para omitir): ").strip().lower()
            if not c:
                print("   Sin problema. Cuando quieras: python agente_compras.py --configurar-correo")
                break
            if not avisos._validar_correo(c):
                print("   Ese correo no parece válido (ejemplo: nombre@gmail.com).")
                continue
            p = ""
            while True:
                p = _pedir_secreto("   Contraseña de aplicación de 16 letras (no se muestra al escribir; Enter para cancelar): ")
                if not p or len(re.sub(r"\s", "", p)) == 16:
                    break
                print("   Debe tener 16 caracteres (con o sin espacios). Revisa que no sea tu contraseña normal.")
            if not p:
                print("   Cancelado. Cuando quieras: python agente_compras.py --configurar-correo")
                break
            config._guardar_env("EMAIL_REMITENTE", c)
            config._guardar_env("EMAIL_PASSWORD_APP", p)
            config._guardar_env("NOTIFICAR_CANALES", "correo")
            config.EMAIL_REMITENTE, config.EMAIL_PASSWORD_APP = c, p
            ok, det = avisos._enviar_correo("Prueba del Asesor de compras",
                                     "Listo: a este correo te llegarán los avisos de precio de tus favoritos.\n\n"
                                     f"Así se verá un aviso real:\n\n{avisos._EJEMPLO_AVISO}", c)
            print(f"   {'Listo: te envié un correo de prueba a ' + c + ' (revisa también spam).' if ok else 'Error: ' + det}")
            if not ok:
                print("   Tus datos quedaron guardados; corrige y repite con: python agente_compras.py --configurar-correo")
            break
