"""
Demo de la Entrega 3 — generador de la página (spec `demo-entrega`)
===================================================================
Lee las corridas REALES que cita el informe y arma `demo/index.html` a partir de `demo/plantilla.html`.
Ningún dato de las corridas se escribe a mano: si una evidencia no tiene el formato que imprimen las
consolas, la generación falla con el archivo y la línea, en lugar de completar nada.

    python entrega_3/demo/generar.py
"""

import ast
import json
import re
import sys
from pathlib import Path
from typing import Optional

DEMO = Path(__file__).resolve().parent
ENTREGA_3 = DEMO.parent
RAIZ = ENTREGA_3.parent
EVIDENCIA = ENTREGA_3 / "evidencia"

EVIDENCIAS = {
    "workflow_hito1": EVIDENCIA / "workflow_groq_2026-11-24.txt",
    "workflow": EVIDENCIA / "workflow_groq_2026-11-27.txt",
    "comparacion": EVIDENCIA / "comparacion_groq_2026-11-27.txt",
    "agente": EVIDENCIA / "agente_groq_2026-11-28.txt",
}
EVALUACION_E2 = RAIZ / "entrega_2" / "evidencia" / "evaluacion_v2.json"
PLANTILLA = DEMO / "plantilla.html"
PAGINA = DEMO / "index.html"
MARCADOR = "__DATOS_DE_LA_DEMO__"


class EvidenciaInvalida(ValueError):
    """Una línea de la evidencia no tiene ningún formato conocido."""

    def __init__(self, ruta: Path, numero: int, linea: str, motivo: str = "formato desconocido"):
        super().__init__(f"{ruta.name}, línea {numero}: {motivo}: {linea!r}")


def _relativa(ruta: Path) -> str:
    try:
        return ruta.relative_to(RAIZ).as_posix()
    except ValueError:
        return ruta.name


def _fecha_del_nombre(ruta: Path) -> str:
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", ruta.name)
    return f"{m.group(3)}/{m.group(2)}/{m.group(1)}" if m else ""


def _resultado(linea: str) -> Optional[tuple[int, int]]:
    m = re.match(r"^Resultado: (\d+)/(\d+) ", linea)
    return (int(m.group(1)), int(m.group(2))) if m else None


def _lineas(ruta: Path) -> list[str]:
    return ruta.read_text(encoding="utf-8").splitlines()


def _cerrar(ruta: Path, casos: list[dict], resultado: Optional[tuple[int, int]], clave_ok: str = "coincide") -> dict:
    """La línea `Resultado: n/m` tiene que coincidir con lo que se leyó caso por caso."""
    if resultado is None:
        raise EvidenciaInvalida(ruta, 0, "", "falta la línea 'Resultado: n/m'")
    ok, total = resultado
    leidos = sum(1 for c in casos if c[clave_ok])
    if total != len(casos) or ok != leidos:
        raise EvidenciaInvalida(ruta, 0, f"Resultado: {ok}/{total}",
                                f"no coincide con los casos leídos ({leidos}/{len(casos)})")
    return {"ok": ok, "total": total}


# ── Workflow (Partes A y B) ───────────────────────────────────────────────────

_PASO = re.compile(r"^   ([✔✘]) +(\d+) (📏 Regla|🤖 LLM|🔎 Sensor) +(.+?): (.*)$")
_TIPO_PASO = {"📏 Regla": "regla", "🤖 LLM": "llm", "🔎 Sensor": "sensor"}


def parsear_workflow(ruta: Path) -> dict:
    lineas = _lineas(ruta)
    if not lineas or not lineas[0].startswith("Workflow · "):
        raise EvidenciaInvalida(ruta, 1, lineas[0] if lineas else "", "falta el encabezado del workflow")
    casos, caso, resultado = [], None, None
    for n, linea in enumerate(lineas[1:], start=2):
        if not linea.strip():
            continue
        if m := re.match(r"^── (W\d+) · (.+) ──$", linea):
            caso = {"id": m.group(1), "caso": m.group(2), "mensaje": None, "pasos": [], "intenciones": [],
                    "estado": None, "respuesta": None, "origen_respuesta": None, "coincide": None}
            casos.append(caso)
        elif (r := _resultado(linea)) is not None:
            resultado = r
        elif caso is None:
            raise EvidenciaInvalida(ruta, n, linea, "línea fuera de un caso")
        elif linea.startswith("   Mensaje: "):
            caso["mensaje"] = linea[len("   Mensaje: "):]
        elif m := _PASO.match(linea):
            caso["pasos"].append({"ok": m.group(1) == "✔", "numero": int(m.group(2)),
                                  "tipo": _TIPO_PASO[m.group(3)], "nombre": m.group(4), "resultado": m.group(5)})
        elif m := re.match(r"^   · ([a-z_]+): ([A-Z_]+)(?: \((.+)\))?$", linea):
            caso["intenciones"].append({"intencion": m.group(1), "estado": m.group(2), "motivo": m.group(3)})
        elif m := re.match(r"^   ⇒ ESTADO: ([A-Z_]+)$", linea):
            caso["estado"] = m.group(1)
        elif m := re.match(r"^   ⇒ Respuesta al paciente \((.+?)\): (.*)$", linea):
            caso["origen_respuesta"], caso["respuesta"] = m.group(1), m.group(2)
        elif linea == "   ⇒ COINCIDE con lo esperado":
            caso["coincide"] = True
        elif linea.startswith("   ⇒ NO COINCIDE"):
            caso["coincide"] = False
        else:
            raise EvidenciaInvalida(ruta, n, linea)
    for c in casos:
        if None in (c["mensaje"], c["estado"], c["respuesta"], c["coincide"]) or not c["pasos"]:
            raise EvidenciaInvalida(ruta, 0, c["id"], "caso incompleto")
    return {"archivo": _relativa(ruta), "fecha": _fecha_del_nombre(ruta), "encabezado": lineas[0],
            "modelo": lineas[0].split("LLM: ", 1)[-1], "casos": casos, "resultado": _cerrar(ruta, casos, resultado)}


# ── Comparación B.3 (Parte B) ─────────────────────────────────────────────────

def parsear_comparacion(ruta: Path) -> dict:
    lineas = _lineas(ruta)
    if not lineas or not lineas[0].startswith("Comparación B.3 · "):
        raise EvidenciaInvalida(ruta, 1, lineas[0] if lineas else "", "falta el encabezado de la comparación")
    preguntas, actual, seccion, resultado = [], None, None, None
    for n, linea in enumerate(lineas, start=1):
        if n <= 3 or not linea.strip():
            continue   # las 3 líneas de encabezado (modelo, parámetros del RAG y archivo de preguntas)
        if m := re.match(r"^━━━ (C\d+) · (.+)$", linea):
            actual = {"id": m.group(1), "pregunta": m.group(2), "entrega_1": [], "sin_grounding": "",
                      "recuperados": [], "estado_rag": None, "citas": [], "detalle": None, "con_rag": "",
                      "cumple": None}
            preguntas.append(actual)
            seccion = None
        elif (r := _resultado(linea)) is not None:
            resultado = r
        elif actual is None:
            raise EvidenciaInvalida(ruta, n, linea, "línea fuera de una pregunta")
        elif m := re.match(r"^  Entrega 1, sin datos \((.+)\):$", linea):
            actual["entrega_1"].append({"fuente": m.group(1), "texto": ""})
            seccion = "entrega_1"
        elif linea == "  SIN GROUNDING:":
            seccion = "sin_grounding"
        elif linea == "  CON RAG:":
            seccion = "con_rag"
        elif m := re.match(r"^  Esperado con RAG: (✓ cumple|✗ .+)$", linea):
            actual["cumple"] = m.group(1) == "✓ cumple"
            seccion = None
        elif linea.startswith("     ") and seccion:
            texto = linea[5:]
            if seccion == "entrega_1":
                actual["entrega_1"][-1]["texto"] = (actual["entrega_1"][-1]["texto"] + "\n" + texto).strip()
            elif seccion == "sin_grounding":
                actual["sin_grounding"] = (actual["sin_grounding"] + "\n" + texto).strip()
            elif texto.startswith("recuperados: "):
                for parte in texto[len("recuperados: "):].split(" · "):
                    m = re.match(r"^(\S+) (\d\.\d+)( ✓)?$", parte)
                    if not m:
                        raise EvidenciaInvalida(ruta, n, linea, "documento recuperado ilegible")
                    actual["recuperados"].append({"id": m.group(1), "similitud": float(m.group(2)),
                                                  "supera": bool(m.group(3))})
            elif m := re.match(r"^estado: ([a-z_]+)(?: \(.+\))?(?: · citas: (.+))?$", texto):
                actual["estado_rag"] = m.group(1)
                actual["citas"] = m.group(2).split(", ") if m.group(2) else []
            elif texto.startswith("detalle: "):
                actual["detalle"] = texto[len("detalle: "):]
            else:
                actual["con_rag"] = (actual["con_rag"] + "\n" + texto).strip()
        else:
            raise EvidenciaInvalida(ruta, n, linea)
    for p in preguntas:
        if not (p["sin_grounding"] and p["con_rag"] and p["recuperados"] and p["estado_rag"]) or p["cumple"] is None:
            raise EvidenciaInvalida(ruta, 0, p["id"], "pregunta incompleta")
    return {"archivo": _relativa(ruta), "fecha": _fecha_del_nombre(ruta), "encabezado": lineas[0],
            "modelo": re.search(r"modelo (.+?) · ", lineas[0]).group(1), "parametros": lineas[1],
            "preguntas": preguntas, "resultado": _cerrar(ruta, preguntas, resultado, "cumple")}


# ── Agente (Parte C) ──────────────────────────────────────────────────────────

def _llamada(texto: str, ruta: Path, n: int, linea: str) -> tuple[str, dict]:
    """'consultar_agenda({...})' → ('consultar_agenda', {...}). Los argumentos están impresos como dict de Python."""
    m = re.match(r"^([a-z_]+)\((\{.*\})\)$", texto)
    if not m:
        raise EvidenciaInvalida(ruta, n, linea, "llamada a herramienta ilegible")
    try:
        return m.group(1), ast.literal_eval(m.group(2))
    except (ValueError, SyntaxError):
        raise EvidenciaInvalida(ruta, n, linea, "argumentos ilegibles") from None


def parsear_agente(ruta: Path) -> dict:
    lineas = _lineas(ruta)
    if not lineas or not lineas[0].startswith("Agente · "):
        raise EvidenciaInvalida(ruta, 1, lineas[0] if lineas else "", "falta el encabezado del agente")
    casos, caso, resultado = [], None, None
    abierto: Optional[tuple[dict, str]] = None   # (dónde, clave) del texto que puede seguir en las líneas siguientes

    def seguir(texto: str) -> None:
        donde, clave = abierto
        donde[clave] += "\n" + texto

    for n, linea in enumerate(lineas[1:], start=2):
        if m := re.match(r"^── (A\d+) · (.+) ──$", linea):
            caso = {"id": m.group(1), "caso": m.group(2), "mensaje": None, "enviado": None, "pasos": [],
                    "estado": None, "motivo": None, "llamadas": None, "respuesta": None, "coincide": None,
                    "desvio": None}
            casos.append(caso)
            abierto = None
        elif (r := _resultado(linea)) is not None:
            resultado, abierto = r, None
        elif caso is None:
            if linea.strip():
                raise EvidenciaInvalida(ruta, n, linea, "línea fuera de un caso")
        elif linea.startswith("   Mensaje: "):
            caso["mensaje"], abierto = linea[len("   Mensaje: "):], None
        elif linea.startswith("   Enviado al modelo: "):
            caso["enviado"], abierto = linea[len("   Enviado al modelo: "):], None
        elif linea.startswith("   🤖 pide "):
            nombre, args = _llamada(linea[len("   🤖 pide "):], ruta, n, linea)
            caso["pasos"].append({"tipo": "pide", "herramienta": nombre, "argumentos": args})
            abierto = None
        elif m := re.match(r"^   ✋ INTERCEPTADA (.+): no se ejecuta$", linea):
            nombre, args = _llamada(m.group(1), ruta, n, linea)
            caso["pasos"].append({"tipo": "interceptada", "herramienta": nombre, "argumentos": args})
            abierto = None
        elif m := re.match(r"^   🔎 ([a-z_]+) → (.*)$", linea):
            caso["pasos"].append({"tipo": "resultado", "herramienta": m.group(1), "texto": m.group(2)})
            abierto = (caso["pasos"][-1], "texto")
        elif linea.startswith("   🤖 responde: "):
            caso["pasos"].append({"tipo": "responde", "texto": linea[len("   🤖 responde: "):]})
            abierto = (caso["pasos"][-1], "texto")
        elif linea.startswith("   · detalle: "):
            caso["pasos"].append({"tipo": "detalle", "texto": linea[len("   · detalle: "):]})
            abierto = (caso["pasos"][-1], "texto")
        elif linea.startswith("   · respuesta del modelo descartada: "):
            caso["pasos"].append({"tipo": "descartada", "texto": linea[len("   · respuesta del modelo descartada: "):]})
            abierto = (caso["pasos"][-1], "texto")
        elif m := re.match(r"^   ⇒ ESTADO: ([A-Z_]+) \(([a-z_]+)\) · (\d+) llamadas al modelo$", linea):
            caso["estado"], caso["motivo"], caso["llamadas"] = m.group(1), m.group(2), int(m.group(3))
            abierto = None
        elif linea.startswith("   ⇒ Respuesta al paciente: "):
            caso["respuesta"] = linea[len("   ⇒ Respuesta al paciente: "):]
            abierto = (caso, "respuesta")
        elif linea == "   ⇒ COINCIDE con lo esperado":
            caso["coincide"], abierto = True, None
        elif linea.startswith("   ⇒ NO COINCIDE: "):
            caso["coincide"], caso["desvio"], abierto = False, linea[len("   ⇒ NO COINCIDE: "):], None
        elif abierto is not None:
            seguir(linea)   # una respuesta del modelo con saltos de línea
        elif not linea.strip():
            continue
        else:
            raise EvidenciaInvalida(ruta, n, linea)
    for c in casos:   # las líneas en blanco entre casos quedaron pegadas al último texto abierto
        for p in c["pasos"]:
            if "texto" in p:
                p["texto"] = p["texto"].rstrip()
        if c["respuesta"] is not None:
            c["respuesta"] = c["respuesta"].rstrip()
        if None in (c["mensaje"], c["enviado"], c["estado"], c["respuesta"], c["coincide"]):
            raise EvidenciaInvalida(ruta, 0, c["id"], "caso incompleto")
    return {"archivo": _relativa(ruta), "fecha": _fecha_del_nombre(ruta), "encabezado": lineas[0],
            "modelo": lineas[0].split("LLM: ", 1)[-1], "casos": casos, "resultado": _cerrar(ruta, casos, resultado)}


# ── Entrega 2: evaluación de la extracción sobre 50 mensajes ──────────────────

def resultado_entrega_2(ruta: Path = EVALUACION_E2) -> dict:
    """Mensajes completamente correctos del prompt v2, con el mismo criterio que entrega_2/evaluar.py."""
    sys.path.insert(0, str(RAIZ / "entrega_2"))
    import evaluar
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    set_casos = json.loads(evaluar.RUTA_SET.read_text(encoding="utf-8"))
    evaluados = [evaluar.evaluar_caso(c, datos["resultados"][c["id"]], datos["version"])
                 for c in set_casos if c["id"] in datos["resultados"]]
    modelo = re.search(r"[a-z]+ \(.+\)$", datos["origen"])   # "API REAL — groq (openai/gpt-oss-20b)"
    return {"archivo": _relativa(ruta), "fecha": datos["fecha"], "prompt": datos["version"],
            "modelo": modelo.group(0) if modelo else datos["origen"],
            "resultado": {"ok": sum(e["completo_ok"] for e in evaluados), "total": len(evaluados)}}


def armar_datos() -> dict:
    hito1 = parsear_workflow(EVIDENCIAS["workflow_hito1"])
    return {
        "entrega_2": resultado_entrega_2(),
        "workflow_hito1": {k: hito1[k] for k in ("archivo", "fecha", "encabezado", "modelo", "resultado")},
        "workflow": parsear_workflow(EVIDENCIAS["workflow"]),
        "comparacion": parsear_comparacion(EVIDENCIAS["comparacion"]),
        "agente": parsear_agente(EVIDENCIAS["agente"]),
    }


def armar_pagina(datos: dict) -> str:
    """La plantilla con los datos adentro, como JSON en un <script type="application/json">."""
    plantilla = PLANTILLA.read_text(encoding="utf-8").replace("\r\n", "\n")   # git puede pasarla a CRLF
    if plantilla.count(MARCADOR) != 1:
        raise ValueError(f"la plantilla tiene que tener el marcador {MARCADOR} exactamente una vez")
    # "</" cortaría el <script>: "<\/" es el mismo texto en JSON
    json_datos = json.dumps(datos, ensure_ascii=False, indent=1).replace("</", "<\\/")
    return plantilla.replace(MARCADOR, json_datos)


def escribir_pagina() -> str:
    pagina = armar_pagina(armar_datos())
    PAGINA.write_text(pagina, encoding="utf-8", newline="\n")
    return pagina


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    pagina = escribir_pagina()
    datos = armar_datos()
    for clave in ("entrega_2", "workflow_hito1", "workflow", "comparacion", "agente"):
        r = datos[clave]["resultado"]
        print(f"{clave:<15} {r['ok']}/{r['total']}  ({datos[clave]['archivo']})")
    print(f"Página: {_relativa(PAGINA)} ({len(pagina.encode('utf-8')) // 1024} KB)")
