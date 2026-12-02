"""Controlador del agente: el modelo local (Ollama) decide qué herramienta usar."""
import inspect
import json
import re

import requests

from . import avisos, basedatos, catalogo, config, extraccion, favoritos, preferencias, recomendador, tiendas, utilidades


HERRAMIENTAS = {
    "asesorar_compra": recomendador.asesorar_compra,
    "plan_de_busqueda": recomendador.plan_de_busqueda,
    "buscar_amazon": tiendas.buscar_amazon,
    "buscar_tiendas": tiendas.buscar_tiendas,
    "extraer_caracteristicas": extraccion.extraer_caracteristicas,
    "comparar_productos": recomendador.comparar_productos,
    "emparejar_productos": recomendador.emparejar_productos,
    "indice_confianza": recomendador.indice_confianza,
    "recomendar_timing": favoritos.recomendar_timing,
    "verificar_descuento": favoritos.verificar_descuento,
    "guardar_favorito": favoritos.guardar_favorito,
    "cambiar_categoria": favoritos.cambiar_categoria,
    "consultar_historial": favoritos.consultar_historial,
    "eliminar_favorito": favoritos.eliminar_favorito,
    "perfil_usuario": preferencias.perfil_usuario,
    "registrar_precio": favoritos.registrar_precio,
    "consultar_precio_actual": favoritos.consultar_precio_actual,
    "revisar_alertas": avisos.revisar_alertas,
    "enviar_historial": avisos.enviar_historial,
    "probar_aviso": avisos.probar_aviso,
    "configurar_avisos": avisos.configurar_avisos,
    "estado_cuota": tiendas.estado_cuota,
}


def _catalogo_herramientas():
    lineas = []
    for nombre, fn in HERRAMIENTAS.items():
        params = [p for p in inspect.signature(fn).parameters if p not in ("usuario", "_")]
        doc = (inspect.getdoc(fn) or "").split("\n")[0]
        lineas.append(f"- {nombre}({', '.join(params)}): {doc}")
    return "\n".join(lineas)


def construir_prompt(usuario):
    rec = recomendador._cargar_recomendacion(usuario)
    if rec and rec.get("opciones"):
        estado = (f"Hay una recomendación reciente con {len(rec['opciones'])} opciones"
                  + (" PENDIENTE de que el usuario elija una." if rec.get("pendiente") else " (ya se guardó la elegida)."))
    else:
        estado = "No hay recomendación reciente."
    return f"""
Eres el controlador de un asesor personal de compras (Amazon México y otras tiendas de México vía Google Shopping). Fecha: {basedatos.ahora()}. Usuario: {usuario}.
Responde SIEMPRE en español. Preferencias guardadas del usuario: {preferencias._resumen_perfil(usuario)}.
Estado: {estado}

HERRAMIENTAS DISPONIBLES:
{_catalogo_herramientas()}

REGLAS DE DECISIÓN:
1. Si el usuario describe una necesidad o pide recomendar, buscar o comparar un producto (incluso si dice que no sabe qué características elegir), llama asesorar_compra UNA vez con necesidad = el mensaje completo del usuario. No pidas permiso: la herramienta ya entrega el top 3, la comparación y cuál conviene más.
2. Pregunta al usuario (accion "responder") SOLO si no se entiende qué producto busca.
3. Si el usuario elige una de las opciones recomendadas (por número o por nombre), llama guardar_favorito con opcion=N. No esperes a que diga "favorito".
4. Si piden volver a ver o comparar lo ya recomendado, usa comparar_productos (no gasta cuota). Para explicar un puntaje usa indice_confianza.
5. "Mi historial", "mis favoritos", "qué guardé", "cuánto costaba" -> enviar_historial (lo manda DIRECTO al correo del usuario; con categoria si la mencionan). "Actualiza precios" -> consultar_precio_actual. "¿Lo compro o espero?" -> recomendar_timing.
6. Preferencias o datos del perfil -> perfil_usuario. "Mueve el favorito N a <categoría>" -> cambiar_categoria.
6b. "¿El descuento es real?" -> verificar_descuento. "Avísame", "revisa si cambiaron los precios" -> revisar_alertas. "Mándame mi historial por correo" -> enviar_historial. "Prueba mis avisos" -> probar_aviso. "Mi correo para avisos es …" -> configurar_avisos.
7. La cuota de Amazon es limitada: no repitas búsquedas con el mismo término y prefiere herramientas locales cuando basten.
8. Nunca inventes productos, precios ni especificaciones: usa solo lo que devuelven las herramientas.
9. Si un resultado trae "error", díselo al usuario tal cual. Nunca digas que no hay productos cuando hubo un error.
10. Los resultados con "reporte" se muestran tal cual al usuario; no hace falta reescribirlos.

FORMATO (devuelve ÚNICAMENTE JSON válido):
Usar herramienta: {{"pensamiento": "breve", "accion": "nombre_herramienta", "parametros": {{}}}}
Responder:        {{"pensamiento": "breve", "accion": "responder", "respuesta": "texto final"}}
"""


def _extraer_json(texto):
    texto = texto.strip()
    if texto.startswith("```"):
        texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto, flags=re.DOTALL).strip()
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", texto, flags=re.DOTALL)
        if m:
            return json.loads(m.group(0))
        raise


def validar_decision(d):
    if not isinstance(d, dict):
        return "No es un objeto JSON."
    accion = d.get("accion")
    if accion == "responder":
        return None if str(d.get("respuesta", "")).strip() else "Falta el campo 'respuesta'."
    if accion not in HERRAMIENTAS:
        return f"La acción '{accion}' no existe. Opciones: {list(HERRAMIENTAS) + ['responder']}"
    if not isinstance(d.get("parametros", {}), dict):
        return "'parametros' debe ser un objeto."
    return None


def pensar(contexto, usuario):
    mensajes = [{"role": "system", "content": construir_prompt(usuario)}] + contexto
    error = "sin detalle"
    for _ in range(3):
        try:
            r = requests.post(
                f"{config.OLLAMA_URL}/api/chat",
                json={"model": config.MODELO_ACTIVO, "messages": mensajes, "format": "json", "stream": False,
                      "options": {"temperature": 0.1, "num_ctx": 4096}},
                timeout=600)
            r.raise_for_status()
            decision = _extraer_json(r.json()["message"]["content"])
            error = validar_decision(decision)
            if error is None:
                return decision
        except requests.exceptions.ConnectionError:
            return {"accion": "responder", "respuesta": "No me pude conectar a Ollama. Ábrelo o ejecuta 'ollama serve'."}
        except requests.exceptions.RequestException as e:
            return {"accion": "responder", "respuesta": f"Error con Ollama ({config.MODELO_ACTIVO}): {e}"}
        except (json.JSONDecodeError, KeyError) as e:
            error = f"JSON inválido ({e})"
        mensajes = mensajes + [{"role": "user",
                                "content": f"Tu salida fue inválida: {error}. Devuelve SOLO JSON válido con el formato indicado."}]
    return {"accion": "responder", "respuesta": f"No logré generar una decisión válida ({error})."}


def ejecutar_herramienta(accion, parametros, usuario):
    fn = HERRAMIENTAS[accion]
    sig = inspect.signature(fn)
    p = {k: v for k, v in parametros.items() if k in sig.parameters and k != "usuario"}
    if "usuario" in sig.parameters:
        p["usuario"] = usuario
    faltan = [n for n, x in sig.parameters.items()
              if x.default is inspect._empty and x.kind not in (x.VAR_KEYWORD, x.VAR_POSITIONAL) and n not in p]
    if faltan:
        return {"error": f"Faltan parámetros obligatorios: {faltan}"}, p
    try:
        return fn(**p), p
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}, p


MEMORIA_INTERCAMBIOS = 4      # intercambios que recuerda el chat: el modelo local tiene contexto corto (num_ctx 4096)


def cargar_memoria(usuario, n=MEMORIA_INTERCAMBIOS):
    with basedatos.conexion() as c:
        filas = c.execute("SELECT mensaje,respuesta FROM conversaciones WHERE usuario=? ORDER BY id DESC LIMIT ?",
                          (usuario, n)).fetchall()
    memoria = []
    for f in reversed(filas):
        memoria.append({"role": "user", "content": f["mensaje"]})
        memoria.append({"role": "assistant", "content": f["respuesta"][:500]})
    return memoria


_ORD = {"primera": 1, "primero": 1, "uno": 1, "segunda": 2, "segundo": 2, "dos": 2,
        "tercera": 3, "tercero": 3, "tres": 3}
_NUM = r"(\d|primera|primero|uno|segunda|segundo|dos|tercera|tercero|tres)"


def _a_indice(v):
    return int(v) if v.isdigit() else _ORD.get(v)


def _detectar_eleccion(mensaje, usuario):
    """Atajo determinista: con una recomendación pendiente, entiende «la 2», «opción 3» y también frases
    como «la 2 es la mejor para mí» o «me quedo con la segunda»."""
    rec = recomendador._cargar_recomendacion(usuario)
    if not rec or not rec.get("pendiente") or not rec.get("opciones"):
        return None
    n = len(rec["opciones"])
    t = utilidades._norm(mensaje).strip(" .!¡?¿")

    # 1) respuesta corta: «la 2», «opción 3 por favor», «me gustó la 1»
    m = re.fullmatch(r"(?:me gust[oa]|me quedo con|prefiero|elijo|quiero|me decido por|guarda|guardame)?\s*"
                     r"(?:la|el|esa|ese|opcion|numero|#)?\s*(?:opcion\s*)?" + _NUM + r"(?:\s*(?:por favor|gracias))?", t)
    if m:
        idx = _a_indice(m.group(1))
        return idx if idx and 1 <= idx <= n else None

    # 2) frase natural: solo si es corta, no es pregunta, no niega, expresa preferencia y nombra UNA sola opción
    if len(t.split()) > 18 or "?" in mensaje:
        return None
    if re.search(r"\b(no|nunca|tampoco|ninguna|ninguno|compara\w*|por que|porque|cual|cuales|como|cuanto|explica\w*|muestra\w*|busca\w*)\b", t):
        return None
    if not re.search(r"gust|prefier|mejor|elij|quedo|decid|quiero|guard|conviene|me llevo|esa es|esta es|va la", t):
        return None
    citadas = {_a_indice(x) for x in re.findall(r"(?:\bla|\bel|\bopcion|\bnumero|#)\s*(?:opcion\s*)?" + _NUM, t)}
    if len(citadas) != 1:
        return None
    idx = citadas.pop()
    return idx if idx and 1 <= idx <= n else None


def _detectar_historial(mensaje):
    """Atajo determinista: si piden su historial/favoritos, devuelve (True, categoria) para enviarlo directo por correo."""
    t = utilidades._norm(mensaje)
    if not re.search(r"\bhistorial\b|\bmis favoritos\b|\bmis productos guardados\b", t):
        return False, ""
    if re.search(r"elimin|borr|quita|mueve|cambia|agrega|anade|guarda", t):
        return False, ""
    for nombre in list(catalogo.CATEGORIAS_FAV) + ["Otros"]:
        if utilidades._norm(nombre) in t:
            return True, nombre
    return True, ""


_OTRAS = (r"favorit|historial|precio|alerta|cuota|correo|perfil|preferencia|elimin|borr|mueve|compar|descuento|confianza|"
          r"opcion|lo compro|espero|actualiza|revisa|aviso|consult|cuantas|cuantos|guarda|registr")
_PEDIDO = r"quiero|necesito|busco|buscar|recomiend|recomienda|sugier|ayudame|me conviene|comprar|cual es mejor|que me aconsej"


def _detectar_compra(mensaje):
    """Atajo determinista: si describe un producto que quiere comprar, se llama asesorar_compra sin depender del modelo."""
    t = utilidades._norm(mensaje)
    if re.search(_OTRAS, t) or len(t.split()) < 3:
        return False
    return bool(catalogo._detectar_categoria(t) or re.search(_PEDIDO, t))


def _guardar_conversacion(usuario, mensaje, respuesta):
    with basedatos.conexion() as c:
        c.execute("INSERT INTO conversaciones (usuario,mensaje,respuesta,fecha) VALUES (?,?,?,?)",
                  (usuario, mensaje, respuesta, basedatos.ahora()))


def controlador_agente(mensaje, usuario, memoria):
    """Bucle de decisión: el LLM elige herramientas, Python las ejecuta, y se repite hasta poder responder."""
    traza, vistas = [], set()
    aprendido = preferencias._aprender_preferencias(usuario, mensaje)
    memoria.append({"role": "user", "content": mensaje})

    def cerrar(texto):
        if aprendido:
            texto += "\n\n Guardé en tu perfil: " + "; ".join(aprendido)
        memoria.append({"role": "assistant", "content": texto[:500]})
        del memoria[:-2 * MEMORIA_INTERCAMBIOS]      # descarta lo más viejo para no desbordar el contexto
        _guardar_conversacion(usuario, mensaje, texto)
        return texto, traza

    # Atajo: el usuario eligió una opción recién recomendada -> guardar automáticamente
    idx = _detectar_eleccion(mensaje, usuario)
    if idx:
        res, params = ejecutar_herramienta("guardar_favorito", {"opcion": idx}, usuario)
        traza.append({"paso": 1, "pensamiento": f"El usuario eligió la opción {idx}; la guardo automáticamente.",
                      "herramienta": "guardar_favorito", "parametros": params,
                      "resultado": json.dumps(res, ensure_ascii=False)[:300]})
        return cerrar(res.get("reporte") or res.get("error") or "Listo.")

    # Atajo: piden su historial -> se envía directo por correo
    pide, cat = _detectar_historial(mensaje)
    if pide:
        res, params = ejecutar_herramienta("enviar_historial", {"categoria": cat} if cat else {}, usuario)
        traza.append({"paso": 1, "pensamiento": "Pidió su historial; lo envío directo por correo.",
                      "herramienta": "enviar_historial", "parametros": params,
                      "resultado": json.dumps(res, ensure_ascii=False)[:300]})
        return cerrar(res.get("reporte") or res.get("error") or "Listo.")

    # Atajo: pide recomendación de un producto -> asesoría completa (Amazon + otras tiendas) directo
    if _detectar_compra(mensaje):
        res, params = ejecutar_herramienta("asesorar_compra", {"necesidad": mensaje}, usuario)
        traza.append({"paso": 1, "pensamiento": "Describe un producto que quiere comprar; hago la asesoría completa en ambas tiendas.",
                      "herramienta": "asesorar_compra", "parametros": {"necesidad": mensaje},
                      "resultado": json.dumps(res, ensure_ascii=False, default=str)[:300]})
        return cerrar(res.get("reporte") or res.get("error") or "No pude completar la asesoría.")

    contexto = list(memoria)
    respuesta_final, ultimo_resultado = None, None
    for paso in range(1, config.MAX_PASOS + 1):
        decision = pensar(contexto, usuario)
        accion = decision.get("accion")
        if accion == "responder":
            respuesta_final = decision["respuesta"]
            break

        parametros = decision.get("parametros", {}) or {}
        if accion == "asesorar_compra" and not parametros.get("necesidad"):
            parametros["necesidad"] = mensaje
        firma = accion + json.dumps(parametros, sort_keys=True, default=str)
        contexto.append({"role": "assistant", "content": json.dumps(decision, ensure_ascii=False)})
        if firma in vistas:
            contexto.append({"role": "user", "content":
                "Ya ejecutaste esa acción con esos parámetros. Usa los datos que ya tienes o cambia de estrategia."})
            continue
        vistas.add(firma)

        resultado, params_reales = ejecutar_herramienta(accion, parametros, usuario)
        ultimo_resultado = resultado
        texto = json.dumps(resultado, ensure_ascii=False, default=str)
        traza.append({"paso": paso, "pensamiento": decision.get("pensamiento", ""), "herramienta": accion,
                      "parametros": params_reales, "resultado": texto[:250]})

        if isinstance(resultado, dict) and resultado.get("reporte"):
            respuesta_final = resultado["reporte"]      # texto determinista: sin riesgo de que el LLM invente cifras
            break
        contexto.append({"role": "user", "content":
            f"Resultado de '{accion}': {texto[:3000]}\nAnaliza: ¿necesitas otra acción o ya puedes responder?"})

    if respuesta_final is None:
        contexto.append({"role": "user", "content": "Límite de pasos alcanzado. Responde ahora con lo que ya tienes."})
        d = pensar(contexto, usuario)
        respuesta_final = d.get("respuesta") or (
            "No logré completar la tarea: " + json.dumps(ultimo_resultado, ensure_ascii=False, default=str)[:600])
    return cerrar(respuesta_final)


ejecutar_agente = controlador_agente   # alias


def configurar_ollama():
    
    try:
        tags = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=5).json()
        modelos = [m["name"] for m in tags.get("models", [])]
        # Los modelos de embeddings no sirven para conversar: se evitan al elegir uno automáticamente
        para_chat = [m for m in modelos if not re.search(r"embed|minilm|bge|rerank", m.lower())] or modelos
        if not modelos:
            print(" Ollama está activo pero no tiene modelos. Ejecuta: ollama pull qwen2.5:7b")
            return False
        if config.MODELO_ENV:
            coincidencia = next((m for m in modelos if m == config.MODELO_ENV or m.startswith(config.MODELO_ENV + ":")), None)
            if coincidencia:
                config.MODELO_ACTIVO = coincidencia
                print(f"  Modelo: {config.MODELO_ACTIVO}")
            else:
                print(f" No se encontró '{config.MODELO_ENV}'. Disponibles: {modelos}")
                config.MODELO_ACTIVO = para_chat[0]
                print(f"  Usando automáticamente: {config.MODELO_ACTIVO}")
        else:
            config.MODELO_ACTIVO = para_chat[0]
            print(f"  Modelo de Ollama detectado: {config.MODELO_ACTIVO}")
        return True
    except Exception:
        print(" Ollama no responde. Ábrelo o ejecuta 'ollama serve' en otra terminal.")
        return False