"""
Presentación de la defensa — servidor local con la consulta en vivo (spec `presentacion-defensa`, design D5)
===========================================================================================================
Sirve presentacion/index.html SOLO en esta compu y corre la consulta libre por el recorrido integrado real
(`main.atender`), con la key del .env. La key nunca sale del servidor: ni en la página ni en las respuestas.
Las respuestas tampoco llevan el DNI ni la fecha de nacimiento del mensaje (segunda barrera, además de la
anonimización del recorrido).

    python entrega_4/presentacion/servidor.py            → http://localhost:8000
           --puerto N   --pausa N (segundos entre llamadas al LLM, por defecto 20)
"""

import argparse
import importlib.util
import json
import sys
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Optional

PRESENTACION = Path(__file__).resolve().parent
ENTREGA_4 = PRESENTACION.parent
RAIZ = ENTREGA_4.parent
sys.path.insert(0, str(ENTREGA_4))

import main  # noqa: E402  (agrega entrega_2/ y entrega_3/ al path)
import herramientas  # noqa: E402

HOST = "127.0.0.1"
PUERTO_POR_DEFECTO = 8000
MAX_CARACTERES = 1000
MAX_BYTES_PEDIDO = 16_000
PAGINA = PRESENTACION / "index.html"


def _demo_e3():
    """Los controles de la demo de la E3 (patrones de keys y org), sin duplicarlos."""
    spec = importlib.util.spec_from_file_location("servidor_demo_e3", RAIZ / "entrega_3" / "demo" / "servidor.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


limpiar_secretos = _demo_e3().limpiar


@dataclass
class Recorrido:
    """Lo que necesita el servidor. `atender` None = no hay modo en vivo (y `motivo` dice por qué)."""
    atender: Optional[Callable] = None      # mensaje → (ResultadoRecorrido, línea del registro)
    origen: Optional[str] = None
    motivo: Optional[str] = None
    secretos: set = field(default_factory=set)
    candado: threading.Lock = field(default_factory=threading.Lock)


def recorrido_real(pausa: float) -> Recorrido:
    """Los mismos componentes que `python entrega_4/main.py`, armados una sola vez."""
    from clinica.config import ConfiguracionError, detectar_proveedor
    try:
        proveedor = detectar_proveedor()
    except ConfiguracionError as e:
        return Recorrido(motivo=f"Configuración del .env inválida: {e}")
    secretos = {proveedor[1]} if proveedor else set()
    c = main.componentes_reales(pausa)
    if c is None:
        return Recorrido(motivo="No hay una API key en el .env: queda la demo grabada.", secretos=secretos)

    def atender(mensaje: str):
        return main.atender(mensaje, c.llm, c.modelo_agente, c.rag, proveedor=c.proveedor, modelo=c.modelo)
    return Recorrido(atender=atender, origen=c.descripcion, secretos=secretos)


# ── Respuesta con la misma forma que los casos grabados (design D4) ──────────

_TIPO_WORKFLOW = {"Regla": "regla", "LLM": "llm", "Sensor": "sensor"}


def _pasos(resultado: "main.ResultadoRecorrido") -> list[dict]:
    detalle = resultado.detalle
    if isinstance(detalle, dict) and detalle.get("traza") is not None:
        return [{"ok": p.ok, "numero": p.numero, "tipo": _TIPO_WORKFLOW.get(p.tipo, "regla"), "nombre": p.nombre,
                 "detalle": p.resultado} for p in detalle["traza"].pasos]
    if isinstance(detalle, main.agente.ResultadoAgente):
        pasos = []
        for p in detalle.traza:
            if p["tipo"] == "pide":
                pasos.append({"ok": True, "numero": None, "tipo": "llm", "nombre": "El modelo pide una herramienta",
                              "detalle": f"{p['herramienta']}({p['argumentos']})"})
            elif p["tipo"] == "interceptada":
                pasos.append({"ok": False, "numero": None, "tipo": "control",
                              "nombre": "Control de riesgo: actuador interceptado, no se ejecuta",
                              "detalle": f"{p['herramienta']}({p['argumentos']})"})
            elif p["tipo"] == "resultado":
                pasos.append({"ok": True, "numero": None, "tipo": "sensor", "nombre": p["herramienta"], "detalle": p["texto"]})
            else:
                pasos.append({"ok": True, "numero": None, "tipo": "llm", "nombre": "El modelo responde", "detalle": p["texto"]})
        return pasos
    return []   # el recorrido terminó antes (por ejemplo, en la verificación de identidad): se ve la regla


def caso_desde_resultado(resultado: "main.ResultadoRecorrido", entrada: dict) -> dict:
    return {"consulta": entrada["consulta"], "destino": resultado.destino, "regla": resultado.regla,
            "pasos": _pasos(resultado), "estado": resultado.estado, "motivo": entrada["motivo"],
            "respuesta": entrada["respuesta"], "prompts": entrada["version_prompt"],
            "duracion_seg": entrada["duracion_seg"]}


def fechas_de_nacimiento(mensaje: str) -> list[str]:
    """Las fechas completas del mensaje que el recorrido toma como de nacimiento (las mismas reglas de main.py)."""
    anio = herramientas.ahora().date().year
    return [m.group(0) for regex in (main._FECHA_NUMERICA, main._FECHA_EN_PALABRAS)
            for m in regex.finditer(mensaje) if int(m.group(3)) < anio]


def limpiar(datos, mensaje: str, secretos: set):
    """Sin keys ni org (controles de la E3), y sin el DNI ni la fecha de nacimiento del mensaje."""
    datos = limpiar_secretos(datos, secretos)
    dni = main.reglas.anonimizar_dni(mensaje).dni if mensaje else None
    fechas = fechas_de_nacimiento(mensaje) if mensaje else []

    def recorrer(x):
        if isinstance(x, str):
            x = main.ocultar_dni(x, dni) if dni else x
            for f in fechas:
                x = x.replace(f, main.MARCA_FECHA_NACIMIENTO)
            return x
        if isinstance(x, dict):
            return {k: recorrer(v) for k, v in x.items()}
        if isinstance(x, list):
            return [recorrer(v) for v in x]
        return x
    return recorrer(datos)


# ── HTTP ──────────────────────────────────────────────────────────────────────

def crear_manejador(recorrido: Recorrido):
    class Manejador(BaseHTTPRequestHandler):
        server_version = "PresentacionVisionSur"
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

        def _json(self, codigo: int, datos: dict, mensaje: str = "") -> None:
            cuerpo = json.dumps(limpiar(datos, mensaje, recorrido.secretos), ensure_ascii=False).encode("utf-8")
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
                return self._json(200, {"vivo": recorrido.atender is not None, "origen": recorrido.origen,
                                        "motivo": recorrido.motivo})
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
                mensaje = json.loads(self.rfile.read(largo).decode("utf-8")).get("consulta")
            except (ValueError, AttributeError):
                return self._json(400, {"error": "JSON inválido"})
            if not isinstance(mensaje, str) or not mensaje.strip():
                return self._json(400, {"error": "la consulta está vacía"})
            mensaje = mensaje.strip()
            if len(mensaje) > MAX_CARACTERES:
                return self._json(400, {"error": f"la consulta tiene más de {MAX_CARACTERES} caracteres"})
            if recorrido.atender is None:
                return self._json(503, {"error": recorrido.motivo})
            with recorrido.candado:   # una consulta por vez: no se disparan llamadas en paralelo contra el límite gratuito
                try:
                    resultado, entrada = recorrido.atender(mensaje)
                except Exception as e:   # main.atender ya convierte las fallas en REVISION_HUMANA; esto es por las dudas
                    return self._json(500, {"error": f"{type(e).__name__}: {e}"}, mensaje)
            self._json(200, caso_desde_resultado(resultado, entrada), mensaje)

    return Manejador


def crear_servidor(recorrido: Recorrido, puerto: int = PUERTO_POR_DEFECTO) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((HOST, puerto), crear_manejador(recorrido))


def main_servidor(argv: Optional[list[str]] = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Presentación de la defensa con la consulta en vivo (solo en tu compu)")
    parser.add_argument("--puerto", type=int, default=PUERTO_POR_DEFECTO)
    parser.add_argument("--pausa", type=float, default=main.PAUSA_POR_DEFECTO, help="segundos entre llamadas al LLM")
    args = parser.parse_args(argv)
    if not PAGINA.exists():
        print("Falta la página: corré primero python entrega_4/presentacion/generar.py")
        return 1
    inicio = time.perf_counter()
    recorrido = recorrido_real(args.pausa)
    servidor = crear_servidor(recorrido, args.puerto)
    print(f"Presentación de la defensa en  http://localhost:{args.puerto}  (solo en esta compu)")
    print(f"Consulta en vivo: {recorrido.origen}" if recorrido.atender else recorrido.motivo)
    print(f"Listo en {time.perf_counter() - inicio:.1f} s. Ctrl+C para cortar.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main_servidor())
