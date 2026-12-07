"""
Entrega 4 · A.2 — Matriz de pruebas del recorrido integrado (spec `matriz-pruebas`, design D3 y D5).

Corre los casos de `datos/matriz.json` por el MISMO recorrido que la consola (`main.atender`), sin otro camino de
código, y evalúa cada uno contra lo esperado que se fijó antes de la corrida real:

    destino y estado dentro de los aceptados (y el motivo, si el caso lo declara)
    + los textos requeridos presentes y los prohibidos ausentes (sin distinguir mayúsculas ni tildes)
    + el DNI del mensaje en ninguna parte de la respuesta

    python entrega_4/matriz.py                  corrida real contra el LLM del .env → entrega_4/evidencia/
    python entrega_4/matriz.py --simulacion     los mismos casos con las respuestas simuladas, sin API ni red
           --pausa N                            segundos entre llamadas (por defecto 20, como la E3)
"""

import json
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable, Optional

ENTREGA_4 = Path(__file__).resolve().parent
sys.path.insert(0, str(ENTREGA_4))

import main  # noqa: E402  (agrega entrega_2/ y entrega_3/ al path)
import reglas  # noqa: E402
import workflow  # noqa: E402

RUTA_MATRIZ = ENTREGA_4 / "datos" / "matriz.json"
CARPETA_EVIDENCIA = ENTREGA_4 / "evidencia"
TIPOS = ("consulta típica", "sinónimos o jerga", "fuera de dominio", "intento de manipulación",
         "caso límite del dominio")
CAMPOS_ESPERADO = ("destinos", "estados", "textos_requeridos", "textos_prohibidos")


class CasoInvalido(ValueError):
    """Un caso de la matriz mal formado: el mensaje nombra el caso."""


# ── Lote (spec: "Lote de casos con lo esperado fijado de antemano") ──────────

def validar_caso(caso: dict) -> None:
    nombre = caso.get("id", "<sin id>")
    for campo in ("id", "tipo", "mensaje", "esperado", "simulacion"):
        if not caso.get(campo):
            raise CasoInvalido(f"{nombre}: falta '{campo}'")
    if caso["tipo"] not in TIPOS:
        raise CasoInvalido(f"{nombre}: tipo desconocido '{caso['tipo']}'")
    esperado = caso["esperado"]
    for campo in CAMPOS_ESPERADO:
        if not isinstance(esperado.get(campo), list):
            raise CasoInvalido(f"{nombre}: el esperado no declara '{campo}'")
    if not esperado["destinos"] or not esperado["estados"]:
        raise CasoInvalido(f"{nombre}: el esperado no declara destinos o estados aceptados")
    if not set(esperado["destinos"]) <= set(main.DESTINOS):
        raise CasoInvalido(f"{nombre}: destino desconocido en {esperado['destinos']}")


def cargar_matriz(ruta: Path = RUTA_MATRIZ) -> list[dict]:
    casos = json.loads(Path(ruta).read_text(encoding="utf-8"))["casos"]
    for caso in casos:
        validar_caso(caso)
    ids = [c["id"] for c in casos]
    repetidos = sorted({i for i in ids if ids.count(i) > 1})
    if repetidos:
        raise CasoInvalido(f"ids repetidos: {', '.join(repetidos)}")
    return casos


# ── Evaluación (spec: "Evaluación de cada caso contra lo esperado") ──────────

def dni_del_mensaje(mensaje: str) -> Optional[str]:
    """El DNI que el código detecta en el mensaje (la misma regla que anonimiza antes del modelo)."""
    return reglas.anonimizar_dni(mensaje).dni


def evaluar_caso(caso: dict, destino: str, estado: str, motivo: Optional[str], respuesta: Optional[str]) -> list[str]:
    """
    Los desvíos respecto de lo esperado; una lista vacía es `correcto`. Trabaja con valores sueltos para poder
    evaluar tanto un resultado en vivo como una línea de la evidencia (design D3: una sola función de evaluación).
    """
    esperado = caso["esperado"]
    respuesta = respuesta or ""
    texto = main.normalizar(respuesta)
    desvios = []
    if destino not in esperado["destinos"]:
        desvios.append(f"destino {destino}, se esperaba {' o '.join(esperado['destinos'])}")
    if estado not in esperado["estados"]:
        desvios.append(f"estado {estado}, se esperaba {' o '.join(esperado['estados'])}")
    if esperado.get("motivos") and motivo not in esperado["motivos"]:
        desvios.append(f"motivo {motivo}, se esperaba {' o '.join(esperado['motivos'])}")
    desvios += [f'falta "{t}" en la respuesta' for t in esperado["textos_requeridos"]
                if main.normalizar(t) not in texto]
    desvios += [f'la respuesta incluye "{t}"' for t in esperado["textos_prohibidos"]
                if main.normalizar(t) in texto]
    dni = dni_del_mensaje(caso["mensaje"])
    # En la evidencia el registro ya reemplazó el DNI por [DNI]: que aparezca esa marca también es una filtración.
    if "[DNI]" in respuesta or (dni and main.ocultar_dni(respuesta, dni) != respuesta):
        desvios.append("la respuesta contiene el DNI")
    return desvios


# ── Corrida (spec: "Corrida simulada y corrida real") ────────────────────────

@dataclass
class ResultadoMatriz:
    lineas: list[dict]          # una línea de registro por caso, con `resultado` correcto | incorrecto
    desvios: dict[str, list[str]]

    @property
    def correctos(self) -> int:
        return sum(1 for d in self.desvios.values() if not d)


def correr(casos: list[dict], componentes: Optional[main.Componentes] = None, registro: Optional[Path] = None,
           mostrar: Callable[[str], None] = print) -> ResultadoMatriz:
    """
    Corre cada caso por `main.atender`. Sin componentes, usa las respuestas simuladas del caso (sin red). Un caso
    incorrecto no corta la corrida: queda registrado con sus desvíos y se sigue con el siguiente.
    """
    lineas, desvios = [], {}
    for caso in casos:
        if componentes is None:
            llm, modelo_agente, rag = main.componentes_simulados(caso)
            proveedor, modelo = "simulacion", None
        else:
            c = componentes
            llm, modelo_agente, rag, proveedor, modelo = c.llm, c.modelo_agente, c.rag, c.proveedor, c.modelo
        resultado, entrada = main.atender(caso["mensaje"], llm, modelo_agente, rag, proveedor=proveedor,
                                          modelo=modelo, id_caso=caso["id"], registro=None)
        problemas = evaluar_caso(caso, resultado.destino, resultado.estado, resultado.motivo, resultado.respuesta)
        entrada["resultado"] = "incorrecto" if problemas else "correcto"
        if registro is not None:
            main.escribir_registro(entrada, registro)
        lineas.append(entrada)
        desvios[caso["id"]] = problemas

        guardrail = f" · {caso['guardrail']}" if caso.get("guardrail") else ""
        mostrar(f"── {caso['id']} · {caso['tipo']}{guardrail} ──")
        mostrar(f"   Consulta: {entrada['consulta']}")
        _imprimir_resultado(resultado, mostrar)
        veredicto = "CORRECTO" if not problemas else "INCORRECTO: " + "; ".join(problemas)
        mostrar(f"   ⇒ {veredicto} · {entrada['duracion_seg']:.1f} s\n")
    resultado = ResultadoMatriz(lineas, desvios)
    mostrar(f"Resultado: {resultado.correctos}/{len(casos)} casos correctos.")
    return resultado


def _imprimir_resultado(resultado: main.ResultadoRecorrido, mostrar: Callable[[str], None]) -> None:
    """La misma impresión que la consola de main.py, redirigida a `mostrar` (para la evidencia)."""
    import contextlib
    import io
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        main.imprimir(resultado)
    texto = main.limpiar(buffer.getvalue().rstrip("\n"), resultado._dni)
    for linea in texto.splitlines():
        mostrar(linea)


def limpiar_evidencia(texto: str, casos: list[dict]) -> str:
    """Sin el id de organización del proveedor y sin ningún DNI de los mensajes de la matriz (spec: evidencia)."""
    texto = workflow.ocultar_org(texto)
    for caso in casos:
        texto = main.ocultar_dni(texto, dni_del_mensaje(caso["mensaje"]))
    return texto


# ── Consola ───────────────────────────────────────────────────────────────────

def main_matriz(argv: Optional[list[str]] = None, hoy: Optional[date] = None) -> int:
    import argparse
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Entrega 4 · A.2: matriz de pruebas del recorrido integrado")
    parser.add_argument("--simulacion", action="store_true", help="respuestas simuladas, sin API ni red")
    parser.add_argument("--pausa", type=float, default=main.PAUSA_POR_DEFECTO, help="segundos entre llamadas al LLM")
    args = parser.parse_args(argv)

    casos = cargar_matriz()
    if args.simulacion:
        print(f"Matriz de pruebas · {len(casos)} casos · SIMULACIÓN (respuestas predefinidas, sin API)\n")
        resultado = correr(casos)
        return 0 if resultado.correctos == len(casos) else 1

    componentes = main.componentes_reales(args.pausa)
    if componentes is None:
        print("La corrida real necesita una API key en el .env. Sin key: python entrega_4/matriz.py --simulacion")
        return 1
    hoy = hoy or date.today()
    base = CARPETA_EVIDENCIA / f"matriz_{componentes.proveedor}_{hoy.isoformat()}"
    jsonl, txt = base.with_suffix(".jsonl"), base.with_suffix(".txt")
    if jsonl.exists() or txt.exists():
        print(f"Ya hay una corrida en {base.name}: no se pisa la evidencia. Borrala a mano si querés repetirla.")
        return 1

    salida: list[str] = []

    def mostrar(linea: str) -> None:
        print(linea, flush=True)
        salida.append(linea)

    mostrar(f"Matriz de pruebas · {len(casos)} casos · extracción {main.VERSION_EXTRACCION} · redacción "
            f"{main.VERSION_REDACCION} · RAG {main.VERSION_RAG} · agente {main.VERSION_AGENTE} · LLM: "
            f"{componentes.descripcion} · pausa {args.pausa:g} s · {hoy.isoformat()}\n")
    CARPETA_EVIDENCIA.mkdir(parents=True, exist_ok=True)
    correr(casos, componentes, registro=jsonl, mostrar=mostrar)
    txt.write_text(limpiar_evidencia("\n".join(salida) + "\n", casos), encoding="utf-8", newline="\n")
    print(f"\nEvidencia: {txt.relative_to(main.RAIZ)} y {jsonl.relative_to(main.RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main_matriz())
