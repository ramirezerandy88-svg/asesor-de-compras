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
  <a href="#cómo-se-ve">Cómo se ve</a> ·
  <a href="#qué-hace">Qué hace</a> ·
  <a href="#instalación">Instalación</a> ·
  <a href="#comandos">Comandos</a> ·
  <a href="#cómo-funciona">Cómo funciona</a> ·
  <a href="#créditos">Créditos</a>
</p>

</div>

---

Le describes lo que necesitas en tus palabras, por ejemplo *«quiero unos audífonos bluetooth para correr, máximo 800 pesos»*, y el asesor:

1. entiende la categoría, tu presupuesto y lo que pediste (gancho, resistencia al sudor...);
2. busca al mismo tiempo en **Amazon México** y en **otras tiendas de México** (Liverpool, Coppel, Walmart, SHEIN, Office Depot... vía Google Shopping);
3. compara precio, características y reseñas, y te da **3 opciones** (de más de una tienda cuando las hay) con una **recomendación razonada**;
4. guarda la que elijas en tus favoritos y **te avisa por correo** si baja o sube de precio.

Todo corre en tu computadora: el modelo de lenguaje es local (Ollama) y tus datos se quedan en una base SQLite junto al programa.

## Cómo se ve

<div align="center">
  <img src="docs/captura-chat.png" alt="Chat web del asesor recomendando audífonos para correr" width="760">
  <br><sub>Búsqueda real en el chat web (<code>python agente_compras.py --web</code>).</sub>
</div>

## Qué hace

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

3. **Ejecútalo:**

   ```bash
   python agente_compras.py
   ```

   La primera vez te pide tu RapidAPI key y, si quieres avisos, tu Gmail con una [contraseña de aplicación](https://myaccount.google.com/apppasswords). Los guarda en un archivo `.env` que **nunca se sube al repositorio**. En [`.env.example`](.env.example) están todas las opciones.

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
<summary><b>Ejemplos de lo que le puedes pedir</b></summary>

- «Necesito una laptop para ingeniería en sistemas, máximo 15000 pesos»
- «Busco una silla ergonómica para home office, que no pase de 4 mil»
- «La 2» (después de una recomendación: la guarda en favoritos)
- «¿Lo compro o espero?»
- «¿El descuento de la opción 1 es real?»
- «Mándame mi historial»
- «Prefiero la marca Sony» o «solo productos nuevos» (se guarda en tu perfil)

</details>

## Cómo funciona

El trabajo está repartido: el **modelo local decide qué herramienta usar**, y **Python hace lo que debe ser exacto** (extraer características, emparejar, puntuar y calcular precios), porque los modelos pequeños se equivocan en cuentas y pueden inventar especificaciones. Las peticiones más comunes (buscar un producto, elegir una opción, pedir el historial) ni siquiera pasan por el modelo.

```mermaid
flowchart LR
    U([Tu mensaje]) --> C{Controlador}
    C -- atajo directo --> A[Asesoría de compra]
    C -- otras peticiones --> L[Ollama elige la herramienta] --> H[Herramientas]
    A --> T[(Amazon México)]
    A --> G[(Otras tiendas<br>Google Shopping)]
    T --> P[Extraer características<br>emparejar y puntuar]
    G --> P
    P --> R[Top 3 + recomendación]
    R --> F[(SQLite: favoritos,<br>historial y caché)]
    F --> V[Avisos por correo<br>y página de historial]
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
