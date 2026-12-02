"""Interfaz web local para conversar con el agente (solo librería estándar; escucha únicamente en tu computadora)."""
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import basedatos, config, controlador

_LOCK = threading.Lock()      # una petición a la vez: protege la cuota de las APIs y a Ollama
_MEMORIA = {}                 # memoria de conversación por usuario

PAGINA = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Asesor de compras</title>
<style>
:root{--bg:#f4f6fb;--card:#fff;--txt:#1b2236;--sub:#667085;--line:#e4e7ee;--azul:#2563eb;--yo:#2563eb;--bot:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#0f1420;--card:#171e2e;--txt:#e8ecf5;--sub:#9aa5bd;--line:#273049;--azul:#6ea0ff;--yo:#2f5fd0;--bot:#171e2e}}
*{box-sizing:border-box}html,body{height:100%}body{margin:0;font-family:Arial,Helvetica,sans-serif;background:var(--bg);color:var(--txt);display:flex;flex-direction:column}
header{display:flex;align-items:center;gap:12px;padding:12px 18px;background:var(--card);border-bottom:1px solid var(--line)}
header h1{font-size:18px;margin:0;flex:1}header small{color:var(--sub);font-weight:normal}
header input{border:1px solid var(--line);background:var(--bg);color:var(--txt);border-radius:8px;padding:6px 10px;width:150px}
#chat{flex:1;overflow-y:auto;padding:18px;display:flex;flex-direction:column;gap:12px;max-width:900px;width:100%;margin:0 auto}
.msg{max-width:92%;padding:12px 14px;border-radius:14px;line-height:1.5;font-size:14.5px;white-space:pre-wrap;word-wrap:break-word;border:1px solid var(--line)}
.yo{align-self:flex-end;background:var(--yo);color:#fff;border-color:var(--yo)}
.bot{align-self:flex-start;background:var(--bot)}
.bot a{color:var(--azul)}.err{border-color:#b42318}
details{margin-top:8px;font-size:12px;color:var(--sub)}summary{cursor:pointer}
.paso{margin:6px 0;padding-left:8px;border-left:3px solid var(--line)}
.chips{display:flex;flex-wrap:wrap;gap:8px;max-width:900px;width:100%;margin:0 auto;padding:0 18px}
.chip{border:1px solid var(--line);background:var(--card);color:var(--txt);padding:7px 14px;border-radius:999px;cursor:pointer;font-size:13px}
.chip:hover{border-color:var(--azul)}
form{display:flex;gap:10px;padding:14px 18px;max-width:900px;width:100%;margin:0 auto}
textarea{flex:1;resize:none;border:1px solid var(--line);background:var(--card);color:var(--txt);border-radius:12px;padding:11px 14px;font:inherit;max-height:140px}
button.send{background:var(--azul);color:#fff;border:0;border-radius:12px;padding:0 22px;font-size:15px;cursor:pointer}
button:disabled{opacity:.5;cursor:wait}
.pensando{color:var(--sub);font-style:italic}
</style></head><body>
<header><h1>Asesor de compras <small>Amazon + tiendas de México</small></h1>
<label>Nombre: <input id="usuario" placeholder="Tu nombre"></label></header>
<div id="chat"></div>
<div class="chips" id="chips"></div>
<form id="f"><textarea id="t" rows="1" placeholder="Escribe aquí… (Enter envía, Shift+Enter salto de línea)"></textarea>
<button class="send" id="b" type="submit">Enviar</button></form>
<script>
var chat=document.getElementById('chat'),t=document.getElementById('t'),b=document.getElementById('b'),u=document.getElementById('usuario');
try{u.value=localStorage.getItem('usuario')||''}catch(e){}
if(!u.value)u.value='Usuario';
u.addEventListener('change',function(){try{localStorage.setItem('usuario',u.value)}catch(e){}});
var ATAJOS=[['Mi historial por correo','Mándame mi historial'],['Revisar mis alertas','Revisa si cambiaron los precios de mis favoritos'],
 ['Audífonos para correr','Quiero unos audífonos bluetooth para correr, máximo 800 pesos'],['Laptop para ingeniería','Necesito una laptop para ingeniería en sistemas, máximo 15000 pesos']];
var chips=document.getElementById('chips');
ATAJOS.forEach(function(a){var c=document.createElement('button');c.type='button';c.className='chip';c.textContent=a[0];c.onclick=function(){enviar(a[1])};chips.appendChild(c)});
function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}
function enlazar(s){return esc(s).replace(/(https?:\/\/[^\s<]+)/g,'<a href="$1" target="_blank" rel="noopener">$1</a>')}
function burbuja(clase,html){var d=document.createElement('div');d.className='msg '+clase;d.innerHTML=html;chat.appendChild(d);chat.scrollTop=chat.scrollHeight;return d}
function enviar(texto){
  texto=(texto||'').trim();if(!texto||b.disabled)return;
  burbuja('yo',esc(texto));t.value='';b.disabled=true;
  var p=burbuja('bot pensando','Pensando… (los modelos locales pueden tardar un poco)');
  fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mensaje:texto,usuario:u.value.trim()||'Usuario'})})
  .then(function(r){return r.json()}).then(function(d){
    var h=enlazar(d.respuesta||d.error||'(sin respuesta)');
    if(d.pasos&&d.pasos.length){h+='<details><summary>Decisiones del controlador ('+d.pasos.length+')</summary>'+d.pasos.map(function(x){
      return '<div class="paso">Paso '+x.paso+': '+esc(String(x.pensamiento||''))+' → <b>'+esc(x.herramienta)+'</b>('+esc(JSON.stringify(x.parametros))+')</div>'}).join('')+'</details>'}
    p.className='msg bot'+(d.error?' err':'');p.innerHTML=h;chat.scrollTop=chat.scrollHeight;
  }).catch(function(e){p.className='msg bot err';p.textContent='No pude contactar al agente: '+e}).finally(function(){b.disabled=false;t.focus()});
}
document.getElementById('f').addEventListener('submit',function(e){e.preventDefault();enviar(t.value)});
t.addEventListener('keydown',function(e){if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();enviar(t.value)}});
burbuja('bot','¡Hola! Cuéntame qué producto necesitas y para qué lo usarás (puedes decir tu presupuesto). Te daré 3 opciones de Amazon y otras tiendas de México (Liverpool, Coppel, Walmart…), las compararé por reseñas, precio y características, y te diré cuál me parece mejor.\n\nSi me pides tu historial, te lo envío directo a tu correo.');
</script></body></html>"""


class _Manejador(BaseHTTPRequestHandler):
    def log_message(self, *a):          # sin ruido en la consola
        pass

    def _enviar(self, codigo, cuerpo, tipo="application/json; charset=utf-8"):
        datos = cuerpo if isinstance(cuerpo, bytes) else cuerpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._enviar(200, PAGINA, "text/html; charset=utf-8")
        else:
            self._enviar(404, json.dumps({"error": "no existe"}))

    def do_POST(self):
        if self.path != "/api/chat":
            return self._enviar(404, json.dumps({"error": "no existe"}))
        # Protección: solo páginas servidas por este mismo programa (evita que otro sitio le hable al agente)
        origen = self.headers.get("Origin")
        if origen and origen not in (f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"):
            return self._enviar(403, json.dumps({"error": "origen no permitido"}))
        try:
            n = int(self.headers.get("Content-Length", 0))
            datos = json.loads(self.rfile.read(n) or b"{}")
            mensaje = str(datos.get("mensaje", "")).strip()[:2000]
            usuario = str(datos.get("usuario", "")).strip()[:40] or "Usuario"
            if not mensaje:
                return self._enviar(400, json.dumps({"error": "Mensaje vacío."}))
            with _LOCK:
                if usuario not in _MEMORIA:
                    _MEMORIA[usuario] = controlador.cargar_memoria(usuario)
                respuesta, pasos = controlador.controlador_agente(mensaje, usuario, _MEMORIA[usuario])
            seguros = [{"paso": p["paso"], "pensamiento": p["pensamiento"], "herramienta": p["herramienta"],
                        "parametros": p["parametros"]} for p in pasos]
            self._enviar(200, json.dumps({"respuesta": respuesta, "pasos": seguros}, ensure_ascii=False, default=str))
        except Exception as e:
            self._enviar(500, json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))


def iniciar(puerto=8000, abrir=True):
    basedatos.inicializar_bd()
    servidor = None
    for p in range(puerto, puerto + 10):
        try:
            servidor = ThreadingHTTPServer(("127.0.0.1", p), _Manejador)
            break
        except OSError:
            continue
    if servidor is None:
        print(f"No pude abrir ningún puerto entre {puerto} y {puerto + 9}.")
        return
    url = f"http://127.0.0.1:{servidor.server_port}"
    print(f"Interfaz lista en {url}  (Ctrl+C para cerrar). Solo se puede abrir desde este equipo.")
    if abrir and config.ABRIR_NAVEGADOR:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nInterfaz cerrada.")
    finally:
        servidor.server_close()
