<div align="center">

<h1>Asesor de compras</h1>

<h3>Un agente que busca por ti en Amazon México y otras tiendas del país,<br>compara las opciones y te dice cuál conviene más.</h3>

<p>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="LLM local con Ollama" src="https://img.shields.io/badge/LLM%20local-Ollama-000000">
  <img alt="APIs de RapidAPI" src="https://img.shields.io/badge/APIs-RapidAPI-0055DA">
  <img alt="Base de datos SQLite" src="https://img.shields.io/badge/datos-SQLite-003B57?logo=sqlite&logoColor=white">
  <a href="LICENSE"><img alt="Licencia MIT" src="https://img.shields.io/badge/licencia-MIT-green"></a>
</p>

<p>
  <a href="#descripción-del-agente">Descripción</a> ·
  <a href="#demostración">Demostración</a> ·
  <a href="#herramientas">Herramientas</a> ·
  <a href="#diagrama-de-flujo-general">Diagrama de flujo</a> ·
  <a href="#instalación">Instalación</a> ·
  <a href="#guía-rápida-de-uso">Guía rápida</a> ·
  <a href="#comandos">Comandos</a>
</p>

</div>

---

## Descripción del agente

**Asesor de compras** es un agente de inteligencia artificial que te ayuda a decidir qué comprar. Le describes lo que necesitas en tus palabras, por ejemplo *«quiero unos audífonos bluetooth para correr, máximo 800 pesos»*, y el agente:

1. entiende la categoría, tu presupuesto y lo que pediste (gancho, resistencia al sudor...);
2. busca al mismo tiempo en **Amazon México** y en **otras tiendas de México** (Liverpool, Coppel, Walmart, SHEIN, Office Depot... vía Google Shopping);
3. compara precio, características y reseñas, y te da **3 opciones** (de más de una tienda cuando las hay) con una **recomendación razonada**;
4. guarda la que elijas en tus favoritos y **te avisa por correo** si baja o sube de precio.

Es un agente porque **decide por sí mismo qué herramienta usar** en cada mensaje: un modelo de lenguaje local (Ollama) elige entre 22 herramientas y Python las ejecuta. Todo corre en tu computadora y tus datos se quedan en una base SQLite junto al programa.

### Qué puede hacer

| | |
|---|---|
| **Top 3 con recomendación** | Puntúa cada producto por costo, características y reseñas, y explica por qué recomienda la opción 1 frente a las otras dos. |
| **Varias tiendas** | Si las tres mejores son de la misma tienda, la mejor opción de otra tienda entra al top 3 para que puedas comparar. |
| **Entiende lo que pides** | Detecta presupuesto («máximo 800 pesos», «15 mil») y requisitos por uso: correr, programar, gaming, home office... |
| **Índice de confianza** | Calificación, número de reseñas, vendedor, entrega y marca; avisa cuando hay pocos datos. |
| **Mismo producto en varias tiendas** | Agrupa publicaciones equivalentes y te muestra dónde está más barato. |
| **Favoritos con seguimiento** | Guarda la opción que elijas, registra su precio y te dice si es buen momento para comprar o conviene esperar. |
| **Descuentos dudosos** | Compara el «precio anterior» publicado con los precios que realmente ha observado. |
| **Avisos y resumen por correo** | Te escribe cuando un favorito cambia de precio y te manda tu historial organizado por categoría. |
| **Página de historial** | Genera una página con tarjetas y gráficas de la evolución de precios. |
| **Cuida tu cuota** | Caché de 12 h por búsqueda y reserva de peticiones para no agotar los planes gratis. |

Categorías con reglas propias: audífonos, laptops, celulares, sillas y teclados. Cualquier otro producto también funciona: la búsqueda sale de lo que escribas.

## Demostración

<div align="center">
  <a href="https://youtu.be/obHHB-hVIAM">
    <img src="https://img.youtube.com/vi/obHHB-hVIAM/maxresdefault.jpg" alt="Video de demostración del Asesor de compras" width="760">
  </a>
  <br><sub><b><a href="https://youtu.be/obHHB-hVIAM">Ver el video de demostración en YouTube</a></b> (2:09): el agente funcionando en el chat web.</sub>
</div>

<details>
<summary><b>Captura del chat web</b></summary>
<br>
<div align="center">
  <img src="docs/captura-chat.png" alt="Chat web del asesor recomendando audífonos para correr" width="760">
  <br><sub>Búsqueda real en el chat web (<code>python agente_compras.py --web</code>).</sub>
</div>
</details>

## Herramientas

### Herramientas del agente

Son las funciones que el modelo puede elegir en cada paso. Están registradas en [`asesor/controlador.py`](asesor/controlador.py); el modelo ve su nombre, sus parámetros y la descripción de cada una.

| Grupo | Herramienta | Qué hace |
|---|---|---|
| **Búsqueda y asesoría** | `asesorar_compra` | Asesoría completa: interpreta la necesidad, busca en ambas fuentes, extrae características, empareja, puntúa y entrega el top 3 con la recomendación. |
| | `plan_de_busqueda` | Detecta categoría, presupuesto y requisitos y arma las consultas, sin buscar todavía. |
| | `buscar_amazon` | Búsqueda directa solo en Amazon México, ordenada por precio. |
| | `buscar_tiendas` | Búsqueda directa en otras tiendas de México vía Google Shopping, con filtro opcional de precio. |
| | `extraer_caracteristicas` | Saca las características de un título, separando lo confirmado de lo no confirmado. |
| **Análisis de la recomendación** | `comparar_productos` | Vuelve a mostrar la comparación del último top 3 sin buscar de nuevo. |
| | `emparejar_productos` | Indica qué opciones están en varias tiendas (mismo modelo). |
| | `indice_confianza` | Explica el índice de confianza de una opción: factores y datos que faltan. |
| | `verificar_descuento` | Comprueba si el descuento publicado es real comparándolo con los precios observados. |
| **Favoritos y precios** | `guardar_favorito` | Guarda la opción que eligió el usuario y la clasifica por categoría. |
| | `consultar_historial` | Muestra los favoritos con su precio guardado y el último observado, y abre la página visual. |
| | `consultar_precio_actual` | Vuelve a consultar las tiendas para actualizar el precio de los favoritos. |
| | `recomendar_timing` | Analiza el historial de precios y recomienda comprar o esperar. |
| | `registrar_precio` | Registra a mano un precio que el usuario vio. |
| | `cambiar_categoria` | Mueve un favorito a otra categoría (Escolar, Electrodomésticos...). |
| | `eliminar_favorito` | Borra un favorito y su seguimiento. |
| **Avisos** | `revisar_alertas` | Actualiza precios y avisa por correo (o WhatsApp) si alguno cambió lo suficiente. |
| | `enviar_historial` | Manda por correo el historial de favoritos con la página visual adjunta. |
| | `configurar_avisos` | Registra el correo donde el usuario quiere recibir los avisos. |
| | `probar_aviso` | Envía un aviso de prueba por los canales activos. |
| **Perfil y cuota** | `perfil_usuario` | Consulta, guarda o borra preferencias: marcas, solo nuevos, Prime, presupuesto habitual. |
| | `estado_cuota` | Muestra cuántas peticiones quedan en cada API. |

Solo `asesorar_compra`, `buscar_amazon`, `buscar_tiendas`, `consultar_precio_actual` y `revisar_alertas` consultan las APIs; las demás trabajan con los datos ya guardados y no gastan cuota.

### Herramientas externas

| Herramienta | Para qué se usa |
|---|---|
| [Ollama](https://ollama.com) con `qwen2.5:7b` | Modelo de lenguaje local que decide qué herramienta usar y con qué parámetros. |
| [Real-Time Amazon Data](https://rapidapi.com/letscrape-6bRBa3QguO5/api/real-time-amazon-data) (RapidAPI) | Productos, precios, calificaciones e insignias de Amazon México. |
| [Real-Time Product Search](https://rapidapi.com/letscrape-6bRBa3QguO5/api/real-time-product-search) (RapidAPI) | Ofertas de otras tiendas de México a través de Google Shopping. |
| SQLite | Favoritos, historial de precios, perfil, conversaciones y caché de búsquedas. |
| Gmail (SMTP con contraseña de aplicación) | Avisos de precio y envío del historial. |
| CallMeBot (opcional) | Avisos por WhatsApp. |
| Python: `requests`, `python-dotenv` y `http.server` | Llamadas a las APIs, lectura del `.env` y el chat web local. |

## Diagrama de flujo general

El trabajo está repartido: el **modelo local decide qué herramienta usar** y **Python hace lo que debe ser exacto** (extraer características, emparejar, puntuar y calcular precios), porque los modelos pequeños se equivocan en cuentas y pueden inventar especificaciones. Las peticiones más comunes (elegir una opción, pedir el historial, buscar un producto) se resuelven con atajos directos, sin pasar por el modelo.

```mermaid
flowchart TD
    U([Mensaje del usuario]) --> PR[Aprende preferencias del mensaje:<br>marca, solo nuevos, correo]
    PR --> E1{¿Eligió una opción de<br>la última recomendación?}
    E1 -->|sí| GF[guardar_favorito]
    E1 -->|no| E2{¿Pide su historial?}
    E2 -->|sí| EH[enviar_historial por correo]
    E2 -->|no| E3{¿Describe un producto<br>que quiere comprar?}
    E3 -->|sí| AC
    E3 -->|no| LLM[Ollama lee el mensaje y elige<br>una herramienta, en JSON]
    LLM --> E4{¿Ya puede responder?}
    E4 -->|no| EJ[Python ejecuta la herramienta]
    EJ --> E5{¿La herramienta<br>trae un reporte?}
    E5 -->|no, máx. 8 pasos| LLM
    E5 -->|sí| FIN
    E4 -->|sí| FIN([Respuesta al usuario])
    GF --> FIN
    EH --> FIN

    subgraph AC [asesorar_compra]
        A1[Detecta categoría,<br>presupuesto y requisitos] --> A2[Busca en paralelo]
        A2 --> T1[(Amazon México)]
        A2 --> T2[(Otras tiendas<br>vía Google Shopping)]
        T1 --> A3[Descarta accesorios, usados<br>y lo que excede el presupuesto]
        T2 --> A3
        A3 --> A4[Extrae características<br>y empareja entre tiendas]
        A4 --> A5[Puntúa costo, características,<br>reseñas y confianza]
        A5 --> A6[Top 3 con variedad de tiendas<br>y recomendación razonada]
    end

    AC --> FIN
    FIN --> DB[(SQLite: favoritos, historial,<br>perfil y caché)]
    DB --> SEG[Seguimiento programado:<br>revisa precios y avisa por correo]
```

<details>
<summary><b>Estructura del proyecto</b></summary>

```
agente_compras.py        punto de entrada (consola, web y comandos)
asesor/
  config.py              lee el .env y define las constantes
  tiendas.py             Amazon y Google Shopping: búsqueda, caché y cuota
  catalogo.py            categorías, requisitos por uso y presupuesto
  extraccion.py          características a partir del título (sin inventar datos)
  analisis.py            índice de confianza y emparejamiento entre tiendas
  recomendador.py        top 3, comparación y recomendación
  favoritos.py           favoritos, historial de precios y descuentos
  avisos.py              correo (Gmail) y WhatsApp (CallMeBot)
  controlador.py         el agente: decide qué herramienta usar
  web.py                 chat en el navegador (solo librería estándar)
  reporte_html.py        página visual del historial
  preferencias.py        perfil y preferencias del usuario
  seguimiento.py         revisión periódica de precios
  basedatos.py           SQLite
docs/                    imágenes del README
```

</details>

## Instalación

**Necesitas:** Python 3.10 o superior, [Ollama](https://ollama.com) y una cuenta gratis de [RapidAPI](https://rapidapi.com).

1. **Suscríbete al plan gratis (Basic)** de estas dos APIs con la misma cuenta de RapidAPI. Las dos usan la misma key:
   - [Real-Time Amazon Data](https://rapidapi.com/letscrape-6bRBa3QguO5/api/real-time-amazon-data): Amazon México.
   - [Real-Time Product Search](https://rapidapi.com/letscrape-6bRBa3QguO5/api/real-time-product-search): otras tiendas de México vía Google Shopping.

2. **Instala el proyecto:**

   ```bash
   git clone https://github.com/ramirezerandy88-svg/asesor-de-compras.git
   cd asesor-de-compras
   python -m venv .venv
   .venv\Scripts\activate            # Mac/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ollama pull qwen2.5:7b
   ```

3. **Ejecútalo una vez para configurarlo:**

   ```bash
   python agente_compras.py
   ```

   Te pide tu RapidAPI key y, si quieres avisos, tu Gmail con una [contraseña de aplicación](https://myaccount.google.com/apppasswords). Los guarda en un archivo `.env` que **nunca se sube al repositorio**. En [`.env.example`](.env.example) están todas las opciones.

## Guía rápida de uso

1. **Abre el chat.** Ejecuta `python agente_compras.py --web` y se abrirá en tu navegador (`http://127.0.0.1:8000`). Escribe tu nombre arriba a la derecha: tus favoritos se guardan con ese nombre. Si prefieres la consola, usa `python agente_compras.py`.
2. **Di qué necesitas, para qué y cuánto quieres gastar.** Por ejemplo: *«Necesito una laptop para ingeniería en sistemas, máximo 15000 pesos»*. Mientras más claro el uso, mejores requisitos detecta.
3. **Lee la recomendación.** Arriba verás por qué conviene la opción 1 en **costo, características y reseñas**; abajo, las 3 opciones con su tienda, precio, reseñas, índice de confianza y enlace.
4. **Elige la que te gustó.** Responde con el número, por ejemplo *«la 2»*, y queda guardada en tus favoritos con seguimiento de precio.
5. **Dale seguimiento.** Pregunta *«¿lo compro o espero?»*, *«revisa mis alertas»* o *«mándame mi historial»*. Para que revise los precios solo, programa `python agente_compras.py --seguimiento` una vez al día en el Programador de tareas de Windows (o con `cron`).

## Comandos

| Comando | Qué hace |
|---|---|
| `python agente_compras.py` | Chat en la consola. |
| `python agente_compras.py --web` | Chat en el navegador, en `http://127.0.0.1:8000` (solo accesible desde tu equipo). |
| `python agente_compras.py --seguimiento` | Revisa una vez los precios de tus favoritos y avisa por correo si cambiaron. |
| `python agente_compras.py --seguimiento-continuo` | Lo mismo, repetido cada `SEGUIMIENTO_HORAS` horas. |
| `python agente_compras.py --enviar-historial` | Te manda tu historial de favoritos por correo. |
| `python agente_compras.py --probar-aviso [correo]` | Envía un correo de prueba. |
| `python agente_compras.py --diagnostico` | Prueba cada API y muestra el motivo exacto de un error (403, 429...). |
| `python agente_compras.py --configurar-correo` | Cambia tu Gmail o tu contraseña de aplicación. |

<details>
<summary><b>Más ejemplos de lo que le puedes pedir</b></summary>

- «Busco una silla ergonómica para home office, que no pase de 4 mil»
- «Quiero unos audífonos bluetooth para correr, máximo 800 pesos»
- «¿El descuento de la opción 1 es real?»
- «¿Por qué la opción 3 tiene ese índice de confianza?»
- «Prefiero la marca Sony» o «solo productos nuevos» (se guarda en tu perfil)
- «Mueve el favorito 4 a Electrodomésticos»
- «¿Cuántas consultas me quedan?»

</details>

## Limitaciones

- **Planes gratis:** cada API da 100 consultas al mes, y una asesoría gasta hasta 2 de cada una. La caché de 12 h evita repetir búsquedas.
- **Enlaces de otras tiendas:** llevan a la ficha de Google Shopping, desde donde se entra a la tienda.
- **Reseñas:** algunas tiendas no publican calificaciones en Google Shopping; esas opciones puntúan más bajo y el asesor lo indica.
- **Historial de precios:** solo conoce los precios que el propio agente ha observado desde que empezaste a usarlo.
- **Características:** se extraen del título del producto; lo que no aparece ahí se marca como «sin confirmar», no como ausente.

## Créditos

Proyecto de [ramirezerandy88-svg](https://github.com/ramirezerandy88-svg), desarrollado con ayuda de **Claude** (Anthropic) y **Gemini** (Google).

Los datos de productos vienen de las APIs [Real-Time Amazon Data](https://rapidapi.com/letscrape-6bRBa3QguO5/api/real-time-amazon-data) y [Real-Time Product Search](https://rapidapi.com/letscrape-6bRBa3QguO5/api/real-time-product-search) de OpenWeb Ninja en RapidAPI. Este proyecto no está afiliado a Amazon, Google ni a las tiendas mencionadas.

## Licencia

[MIT](LICENSE) © 2026 ramirezerandy88-svg
