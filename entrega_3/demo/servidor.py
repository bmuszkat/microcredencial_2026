"""
Demo de la Entrega 3 — modo local (spec `demo-entrega`)
=======================================================
Sirve la página en la propia compu y corre el agente REAL con una consulta libre. La API key la lee
Python del `.env`, igual que agente.py: nunca se manda al navegador, y todo texto que sale del servidor
pasa por una limpieza que borra keys e identificadores de organización.

    python entrega_3/demo/servidor.py            → abrir localhost:8000
    python entrega_3/demo/servidor.py --puerto 8080

Escucha solo en 127.0.0.1 (no hay opción para cambiarlo): nadie de la red puede usarlo.
"""

import argparse
import json
import os
import re
import sys
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Optional

DEMO = Path(__file__).resolve().parent
ENTREGA_3 = DEMO.parent
sys.path.insert(0, str(ENTREGA_3.parent / "entrega_2"))   # el paquete clinica (lee el .env)
sys.path.insert(0, str(ENTREGA_3))

HOST = "127.0.0.1"
PUERTO_POR_DEFECTO = 8000
MAX_CARACTERES = 1000
MAX_BYTES_PEDIDO = 16_000
PAGINA = DEMO / "index.html"

PATRON_KEY = re.compile(r"gsk_[A-Za-z0-9]{8,}|sk-ant-[A-Za-z0-9_-]+|AIza[0-9A-Za-z_-]{10,}|\bsk-[A-Za-z0-9_-]{16,}")
PATRON_ORG = re.compile(r"org_[A-Za-z0-9]+")


@dataclass
class Agente:
    """Lo que necesita el servidor para responder. `crear_modelo` None = no hay modo en vivo (y `motivo` dice por qué)."""
    crear_modelo: Optional[Callable] = None
    origen: Optional[str] = None
    motivo: Optional[str] = None
    rag: Optional[Callable] = None                   # None: agente.py crea el RAG real la primera vez que se usa
    secretos: set = field(default_factory=set)       # valores exactos que nunca pueden salir del servidor
    candado: threading.Lock = field(default_factory=threading.Lock)


def agente_real() -> Agente:
    """El modelo del .env, con el mismo código que agente.py (rag.crear_modelo)."""
    import rag
    from clinica.config import ConfiguracionError, detectar_proveedor
    try:
        proveedor = detectar_proveedor()
    except ConfiguracionError as e:
        return Agente(motivo=f"Configuración del .env inválida: {e}")
    secretos = {proveedor[1]} if proveedor else set()
    modelo, origen = rag.crear_modelo()
    if origen.startswith("SIMULACIÓN"):
        return Agente(motivo="El modo en vivo no está disponible: no hay una API key de Groq u OpenAI en el .env.",
                      secretos=secretos)
    return Agente(crear_modelo=lambda: modelo, origen=origen, secretos=secretos)


def limpiar(texto, secretos: set):
    """Borra keys (por patrón y por valor exacto) e identificadores de organización de cualquier texto que sale."""
    if isinstance(texto, str):
        for s in secretos | {v for k, v in os.environ.items() if k.endswith("_API_KEY") and len(v) >= 8}:
            texto = texto.replace(s, "[OCULTO]")
        return PATRON_ORG.sub("org_[OCULTO]", PATRON_KEY.sub("[OCULTO]", texto))
    if isinstance(texto, dict):
        return {k: limpiar(v, secretos) for k, v in texto.items()}
    if isinstance(texto, list):
        return [limpiar(v, secretos) for v in texto]
    return texto


def caso_desde_resultado(mensaje: str, resultado) -> dict:
    """Un ResultadoAgente con la misma forma que los casos grabados, para que la página lo reproduzca igual."""
    pasos = []
    for p in resultado.traza:
        if p["tipo"] in ("pide", "interceptada"):
            pasos.append({"tipo": p["tipo"], "herramienta": p["herramienta"], "argumentos": p["argumentos"]})
        elif p["tipo"] == "resultado":
            pasos.append({"tipo": "resultado", "herramienta": p["herramienta"], "texto": p["texto"]})
        else:
            pasos.append({"tipo": "responde", "texto": p["texto"]})
    if resultado.detalle:
        pasos.append({"tipo": "detalle", "texto": resultado.detalle})
    if resultado.texto_modelo and resultado.texto_modelo != resultado.respuesta:
        pasos.append({"tipo": "descartada", "texto": resultado.texto_modelo})
    return {"id": "vivo", "caso": "Consulta en vivo", "mensaje": mensaje, "enviado": resultado.texto_enviado,
            "pasos": pasos, "estado": resultado.estado, "motivo": resultado.motivo,
            "llamadas": resultado.iteraciones, "respuesta": resultado.respuesta}


def crear_manejador(agente: Agente, ejecutar: Callable):
    class Manejador(BaseHTTPRequestHandler):
        server_version = "DemoVisionSur"
        sys_version = ""

        def log_message(self, formato, *args):   # sin el contenido de las consultas
            sys.stderr.write(f"  {self.command} {self.path.split('?')[0]} → {args[1] if len(args) > 1 else ''}\n")

        def _responder(self, codigo: int, cuerpo: bytes, tipo: str) -> None:
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(cuerpo)

        def _json(self, codigo: int, datos: dict) -> None:
            cuerpo = json.dumps(limpiar(datos, agente.secretos), ensure_ascii=False).encode("utf-8")
            self._responder(codigo, cuerpo, "application/json; charset=utf-8")

        def _host_local(self) -> bool:
            """Contra DNS rebinding: solo se atiende si el navegador cree que habla con la propia compu."""
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
            return host in ("localhost", "127.0.0.1")

        def do_GET(self):
            if not self._host_local():
                return self._json(403, {"error": "solo se atiende desde localhost"})
            ruta = self.path.split("?")[0]
            if ruta in ("/", "/index.html"):
                return self._responder(200, PAGINA.read_bytes(), "text/html; charset=utf-8")
            if ruta == "/api/estado":
                return self._json(200, {"disponible": agente.crear_modelo is not None, "modelo": agente.origen,
                                        "motivo": agente.motivo})
            self._json(404, {"error": "no existe"})

        def do_POST(self):
            if not self._host_local():
                return self._json(403, {"error": "solo se atiende desde localhost"})
            if self.path.split("?")[0] != "/api/consulta":
                return self._json(404, {"error": "no existe"})
            # application/json obliga al navegador a pedir permiso (CORS) si la página es de otro sitio
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self._json(415, {"error": "se espera application/json"})
            largo = int(self.headers.get("Content-Length") or 0)
            if largo > MAX_BYTES_PEDIDO:
                return self._json(413, {"error": "pedido demasiado grande"})
            try:
                mensaje = json.loads(self.rfile.read(largo).decode("utf-8")).get("mensaje")
            except (ValueError, AttributeError):
                return self._json(400, {"error": "JSON inválido"})
            if not isinstance(mensaje, str) or not mensaje.strip():
                return self._json(400, {"error": "la consulta está vacía"})
            mensaje = mensaje.strip()
            if len(mensaje) > MAX_CARACTERES:
                return self._json(400, {"error": f"la consulta tiene más de {MAX_CARACTERES} caracteres"})
            if agente.crear_modelo is None:
                return self._json(503, {"error": agente.motivo})
            with agente.candado:   # una consulta por vez: no se disparan llamadas en paralelo contra el límite gratuito
                try:
                    resultado = ejecutar(mensaje, agente.crear_modelo(), rag=agente.rag)
                except Exception as e:   # el agente ya convierte los errores de la API en REVISION_HUMANA
                    return self._json(500, {"error": f"{type(e).__name__}: {e}"})
            self._json(200, {"caso": caso_desde_resultado(mensaje, resultado)})

    return Manejador


def crear_servidor(agente: Agente, puerto: int = PUERTO_POR_DEFECTO, ejecutar: Optional[Callable] = None):
    if ejecutar is None:
        import agente as modulo_agente
        ejecutar = modulo_agente.ejecutar
    return ThreadingHTTPServer((HOST, puerto), crear_manejador(agente, ejecutar))


def main(argv: Optional[list[str]] = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Demo de la Entrega 3 con el agente en vivo (solo en tu compu)")
    parser.add_argument("--puerto", type=int, default=PUERTO_POR_DEFECTO)
    args = parser.parse_args(argv)
    if not PAGINA.exists():
        print("Falta la página: corré primero python entrega_3/demo/generar.py")
        return 1
    agente = agente_real()
    servidor = crear_servidor(agente, args.puerto)
    print(f"Demo de la Entrega 3 en  localhost:{args.puerto}  (solo en esta compu)")
    print(f"Modo en vivo: {agente.origen}" if agente.crear_modelo else agente.motivo)
    print("Ctrl+C para cortar.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
