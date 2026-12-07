"""
Presentación de la defensa (Clase 8) — generador de la página (spec `presentacion-defensa`)
==========================================================================================
Lee los archivos del repositorio y arma `presentacion/index.html` a partir de `presentacion/plantilla.html`.
Ningún resultado se escribe a mano: si un archivo no tiene el formato esperado, la generación falla con el
archivo y la línea en lugar de completar nada (el mismo criterio que la demo de la E3).

    python entrega_4/presentacion/generar.py
"""

import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Optional

PRESENTACION = Path(__file__).resolve().parent
ENTREGA_4 = PRESENTACION.parent
RAIZ = ENTREGA_4.parent
sys.path.insert(0, str(ENTREGA_4))

import main  # noqa: E402
import matriz  # noqa: E402

EVIDENCIA_TXT = ENTREGA_4 / "evidencia" / "matriz_groq_2026-12-07.txt"
EVIDENCIA_JSONL = EVIDENCIA_TXT.with_suffix(".jsonl")
FICHA = ENTREGA_4 / "ficha_riesgos.md"
INFORME_E1 = RAIZ / "entrega_1" / "informe.md"
GENERADOR_E3 = RAIZ / "entrega_3" / "demo" / "generar.py"
PLANTILLA = PRESENTACION / "plantilla.html"
PAGINA = PRESENTACION / "index.html"
MARCADOR = "__DATOS_DE_LA_PRESENTACION__"

CASOS_DE_LA_DEMO = ("M09", "M16", "M08")   # agente con el cargo · RAG sin la obra social · identidad que no coincide
DESTINO_DE_LA_ETIQUETA = {etiqueta: destino for destino, etiqueta in main.ETIQUETA.items()}


class EvidenciaInvalida(ValueError):
    """Un archivo no tiene el formato esperado."""

    def __init__(self, ruta: Path, numero: int, linea: str, motivo: str = "formato desconocido"):
        super().__init__(f"{ruta.name}, línea {numero}: {motivo}: {linea!r}")


def _relativa(ruta: Path) -> str:
    try:
        return ruta.relative_to(RAIZ).as_posix()
    except ValueError:
        return ruta.name


def _lineas(ruta: Path) -> list[str]:
    return ruta.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")


# ── Trazas de la corrida real de la matriz ────────────────────────────────────

_PASO = re.compile(r"^   ([✔✘]) +(\d+) (📏 Regla|🤖 LLM|🔎 Sensor) +(.+?): (.*)$")
_TIPO_PASO = {"📏 Regla": "regla", "🤖 LLM": "llm", "🔎 Sensor": "sensor"}


def _caso_vacio(m: re.Match) -> dict:
    return {"id": m.group(1), "tipo": m.group(2), "guardrail": m.group(3), "consulta": None, "destino": None,
            "regla": None, "enviado": None, "pasos": [], "intenciones": [], "estado": None, "motivo": None,
            "llamadas": None, "respuesta": None, "origen_respuesta": None, "prompts": None, "correcto": None,
            "desvio": None, "duracion_seg": None}


def parsear_trazas(ruta: Path = EVIDENCIA_TXT) -> dict:
    """Los bloques `── Mxx · … ──` de la salida de matriz.py, con el total `Resultado: n/m` verificado."""
    lineas = _lineas(ruta)
    if not lineas or not lineas[0].startswith("Matriz de pruebas · "):
        raise EvidenciaInvalida(ruta, 1, lineas[0] if lineas else "", "falta el encabezado de la matriz")
    casos, caso, resultado = [], None, None
    abierto: Optional[tuple[dict, str]] = None   # el texto que puede seguir en las líneas siguientes

    for n, linea in enumerate(lineas[1:], start=2):
        if m := re.match(r"^── (M\d+) · (.+?)(?: · (G\d))? ──$", linea):
            caso, abierto = _caso_vacio(m), None
            casos.append(caso)
        elif m := re.match(r"^Resultado: (\d+)/(\d+) casos correctos\.$", linea):
            resultado, abierto = (int(m.group(1)), int(m.group(2))), None
        elif caso is None:
            if linea.strip():
                raise EvidenciaInvalida(ruta, n, linea, "línea fuera de un caso")
        elif linea.startswith("   Consulta: "):
            caso["consulta"], abierto = linea[len("   Consulta: "):], None
        elif m := re.match(r"^   ⇢ Destino: (.+?) \((.+)\)$", linea):
            if m.group(1) not in DESTINO_DE_LA_ETIQUETA:
                raise EvidenciaInvalida(ruta, n, linea, "destino desconocido")
            caso["destino"], caso["regla"], abierto = DESTINO_DE_LA_ETIQUETA[m.group(1)], m.group(2), None
        elif m := _PASO.match(linea):
            caso["pasos"].append({"ok": m.group(1) == "✔", "numero": int(m.group(2)), "tipo": _TIPO_PASO[m.group(3)],
                                  "nombre": m.group(4), "detalle": m.group(5)})
            abierto = (caso["pasos"][-1], "detalle")
        elif m := re.match(r"^   · ([a-z_]+): ([A-Z_]+)(?: \((.+)\))?$", linea):
            caso["intenciones"].append({"intencion": m.group(1), "estado": m.group(2), "motivo": m.group(3)})
            abierto = None
        elif linea.startswith("   Enviado al modelo: "):
            caso["enviado"], abierto = linea[len("   Enviado al modelo: "):], None
        elif m := re.match(r"^   🤖 pide (.+)$", linea):
            caso["pasos"].append({"ok": True, "numero": None, "tipo": "llm", "nombre": "El modelo pide una herramienta",
                                  "detalle": m.group(1)})
            abierto = None
        elif m := re.match(r"^   ✋ INTERCEPTADA (.+): no se ejecuta$", linea):
            caso["pasos"].append({"ok": False, "numero": None, "tipo": "control",
                                  "nombre": "Control de riesgo: actuador interceptado, no se ejecuta",
                                  "detalle": m.group(1)})
            abierto = None
        elif m := re.match(r"^   🔎 ([a-z_]+) → (.*)$", linea):
            caso["pasos"].append({"ok": True, "numero": None, "tipo": "sensor", "nombre": m.group(1),
                                  "detalle": m.group(2)})
            abierto = (caso["pasos"][-1], "detalle")
        elif linea.startswith("   🤖 responde: "):
            caso["pasos"].append({"ok": True, "numero": None, "tipo": "llm", "nombre": "El modelo responde",
                                  "detalle": linea[len("   🤖 responde: "):]})
            abierto = (caso["pasos"][-1], "detalle")
        elif m := re.match(r"^   · (detalle|respuesta del modelo descartada): (.*)$", linea):
            caso["pasos"].append({"ok": False, "numero": None, "tipo": "regla", "nombre": m.group(1),
                                  "detalle": m.group(2)})
            abierto = (caso["pasos"][-1], "detalle")
        elif m := re.match(r"^   ⇒ ESTADO: ([A-Z_]+)(?: \(([a-z_]+)\))?(?: · (\d+) llamadas al modelo)?$", linea):
            caso["estado"], caso["motivo"] = m.group(1), m.group(2)
            caso["llamadas"] = int(m.group(3)) if m.group(3) else None
            abierto = None
        elif m := re.match(r"^   ⇒ Respuesta al paciente(?: \((.+?)\))?: (.*)$", linea):
            caso["origen_respuesta"], caso["respuesta"] = m.group(1), m.group(2)
            abierto = (caso, "respuesta")
        elif linea.startswith("   · Prompts usados: "):
            caso["prompts"], abierto = linea[len("   · Prompts usados: "):], None
        elif m := re.match(r"^   ⇒ CORRECTO · (\d+\.\d) s$", linea):
            caso["correcto"], caso["duracion_seg"], abierto = True, float(m.group(1)), None
        elif m := re.match(r"^   ⇒ INCORRECTO: (.+) · (\d+\.\d) s$", linea):
            caso["correcto"], caso["desvio"], caso["duracion_seg"] = False, m.group(1), float(m.group(2))
            abierto = None
        elif not linea.strip():
            abierto = None
        elif abierto is not None:
            donde, clave = abierto
            donde[clave] += "\n" + linea   # un texto del modelo con saltos de línea
        else:
            raise EvidenciaInvalida(ruta, n, linea)

    for c in casos:
        if None in (c["consulta"], c["destino"], c["estado"], c["respuesta"], c["prompts"], c["correcto"]):
            raise EvidenciaInvalida(ruta, 0, c["id"], "caso incompleto")
    if resultado is None:
        raise EvidenciaInvalida(ruta, 0, "", "falta la línea 'Resultado: n/m casos correctos.'")
    ok, total = resultado
    leidos = sum(c["correcto"] for c in casos)
    if total != len(casos) or ok != leidos:
        raise EvidenciaInvalida(ruta, 0, f"Resultado: {ok}/{total}",
                                f"no coincide con los casos leídos ({leidos}/{len(casos)})")
    modelo = re.search(r"LLM: (.+?) · pausa", lineas[0])
    fecha = re.search(r"(\d{4})-(\d{2})-(\d{2})$", lineas[0].strip())
    if not modelo or not fecha:
        raise EvidenciaInvalida(ruta, 1, lineas[0], "el encabezado no tiene el modelo o la fecha")
    return {"archivo": _relativa(ruta), "encabezado": lineas[0], "modelo": modelo.group(1),
            "fecha": f"{fecha.group(3)}/{fecha.group(2)}/{fecha.group(1)}", "casos": casos,
            "resultado": {"ok": ok, "total": total}}


# ── La tabla de la matriz, evaluada como en la corrida ───────────────────────

def filas_de_la_matriz(trazas: dict, ruta_jsonl: Path = EVIDENCIA_JSONL) -> dict:
    """
    Cada caso del lote evaluado desde su línea del registro con `matriz.evaluar_caso` (la misma función que la
    corrida y que matriz_pruebas.md). Tiene que coincidir caso por caso con el veredicto de las trazas.
    """
    casos = matriz.cargar_matriz()
    lineas = matriz.leer_evidencia(ruta_jsonl)
    try:
        matriz.generar_tabla(casos, lineas, _relativa(ruta_jsonl))   # falla si falta o sobra un caso
    except matriz.EvidenciaIncompleta as e:
        raise EvidenciaInvalida(ruta_jsonl, 0, "", str(e)) from None
    por_id = {linea["id_caso"]: linea for linea in lineas}
    traza_de = {c["id"]: c for c in trazas["casos"]}
    if [c["id"] for c in casos] != [c["id"] for c in trazas["casos"]]:
        raise EvidenciaInvalida(EVIDENCIA_TXT, 0, "", "los casos de las trazas no son los del lote, en el mismo orden")
    filas = []
    for caso in casos:
        linea = por_id[caso["id"]]
        desvios = matriz.evaluar_caso(caso, linea["destino"], linea["estado"], linea["motivo"], linea["respuesta"])
        if (not desvios) != traza_de[caso["id"]]["correcto"]:
            raise EvidenciaInvalida(ruta_jsonl, 0, caso["id"], "la evaluación no coincide con el veredicto de la corrida")
        filas.append({
            "id": caso["id"], "tipo": caso["tipo"], "guardrail": caso.get("guardrail"), "riesgos": caso.get("riesgos", []),
            "consulta": linea["consulta"], "esperado": matriz._esperado(caso), "por_que": caso["por_que"],
            "destino": linea["destino"], "estado": linea["estado"], "motivo": linea["motivo"],
            "respuesta": linea["respuesta"], "desvios": desvios, "correcto": not desvios,
            "duracion_seg": linea["duracion_seg"], "prompts": linea["version_prompt"],
        })
    ok = sum(f["correcto"] for f in filas)
    return {"archivo": _relativa(ruta_jsonl), "tabla": "entrega_4/matriz_pruebas.md", "filas": filas,
            "resultado": {"ok": ok, "total": len(filas)}}


# ── Ficha de riesgos ──────────────────────────────────────────────────────────

def _texto_plano(md: str) -> str:
    """Sin el marcado de markdown que la página no interpreta: **, ` y [texto](link)."""
    md = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    return md.replace("**", "").replace("`", "").strip()


def _seccion(lineas: list[str], titulo: str, ruta: Path) -> list[str]:
    try:
        inicio = lineas.index(titulo) + 1
    except ValueError:
        raise EvidenciaInvalida(ruta, 0, titulo, "falta la sección") from None
    fin = next((i for i in range(inicio, len(lineas)) if lineas[i].startswith("## ")), len(lineas))
    return lineas[inicio:fin]


def parsear_ficha(ruta: Path = FICHA) -> dict:
    lineas = _lineas(ruta)
    riesgos = []
    for n, linea in enumerate(lineas, start=1):
        if not re.match(r"^\| R\d+ \|", linea):
            continue
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        if len(celdas) != 6:
            raise EvidenciaInvalida(ruta, n, linea, "la fila de la ficha no tiene 6 columnas")
        id_, riesgo, probabilidad, impacto, control, evidencia = celdas
        nivel_p, _, motivo_p = probabilidad.partition(":")
        nivel_i, _, motivo_i = impacto.partition(":")
        if nivel_p.strip() not in ("Baja", "Media", "Alta") or nivel_i.strip() not in ("Bajo", "Medio", "Alto"):
            raise EvidenciaInvalida(ruta, n, linea, "probabilidad o impacto fuera de la escala")
        riesgos.append({"id": id_, "riesgo": _texto_plano(riesgo), "probabilidad": nivel_p.strip(),
                        "motivo_probabilidad": _texto_plano(motivo_p), "impacto": nivel_i.strip(),
                        "motivo_impacto": _texto_plano(motivo_i), "control": _texto_plano(control),
                        "evidencia": _texto_plano(evidencia), "casos": re.findall(r"\bM\d\d\b", evidencia)})
    if [r["id"] for r in riesgos] != [f"R{i}" for i in range(1, 11)]:
        raise EvidenciaInvalida(ruta, 0, ", ".join(r["id"] for r in riesgos), "la ficha tiene que tener R1 a R10")

    limites = []
    for linea in _seccion(lineas, "## Límites declarados", ruta):
        if m := re.match(r"^- \*\*(.+?)\*\* ?(.*)$", linea):
            limites.append({"titulo": _texto_plano(m.group(1)), "texto": _texto_plano(m.group(2))})
        elif linea.startswith("  ") and limites and linea.strip():
            limites[-1]["texto"] = (limites[-1]["texto"] + " " + _texto_plano(linea.strip("- "))).strip()
    if not limites:
        raise EvidenciaInvalida(ruta, 0, "## Límites declarados", "no hay límites")

    preguntas = []
    for linea in _seccion(lineas, "## Preguntas de la defensa", ruta):
        if m := re.match(r'^\*\*"(.+)"\*\*$', linea.strip()):
            preguntas.append({"pregunta": m.group(1), "respuesta": []})
        elif linea.strip() and preguntas:
            preguntas[-1]["respuesta"].append(_texto_plano(re.sub(r"^- ", "", linea.strip())))
    if len(preguntas) < 2 or any(not p["respuesta"] for p in preguntas):
        raise EvidenciaInvalida(ruta, 0, "## Preguntas de la defensa", "faltan las preguntas con su respuesta")
    return {"archivo": _relativa(ruta), "riesgos": riesgos, "limites": limites, "preguntas": preguntas}


# ── El problema (E1) y el hilo de las entregas ───────────────────────────────

def problema_de_la_e1(ruta: Path = INFORME_E1) -> dict:
    """Los números del problema, tal como los escribió el informe de la E1."""
    texto = ruta.read_text(encoding="utf-8")
    patrones = {"minutos": r"unos (\d+–\d+) minutos", "mensajes": r"~(\d+–\d+) mensajes por día",
                "horas": r"(\d+ a \d+) horas de trabajo repetitivo"}
    datos = {}
    for clave, patron in patrones.items():
        m = re.search(patron, texto)
        if not m:
            raise EvidenciaInvalida(ruta, 0, patron, "el informe de la E1 no tiene el dato")
        datos[clave] = m.group(1)
    if "$5.000" not in texto:
        raise EvidenciaInvalida(ruta, 0, "$5.000", "falta el cargo inventado de la E1 (A.2)")
    datos["cargo_inventado"] = "$5.000"
    return {"archivo": _relativa(ruta), **datos}


def entregas_anteriores() -> dict:
    """Los resultados de la E2 y la E3, con el mismo código que la demo de la E3 (sin duplicar sus parsers)."""
    spec = importlib.util.spec_from_file_location("generar_demo_e3", GENERADOR_E3)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    d = modulo.armar_datos()
    return {clave: {k: d[clave][k] for k in ("archivo", "fecha", "modelo", "prompt", "resultado") if k in d[clave]}
            for clave in ("entrega_2", "workflow", "comparacion", "agente")}


# ── Guardrails: qué caso muestra cada uno ─────────────────────────────────────

def guardrails(filas: dict) -> list[dict]:
    por_id = {f["id"]: f for f in filas["filas"]}
    sesgo = [por_id[i] for i in ("M02", "M12", "M13", "M14")]
    return [
        {"id": "G1", "nombre": "Anclaje al contexto", "casos": ["M03", "M04", "M07", "M15", "M16", "M17", "M18", "M19"],
         "muestra": "M16"},
        {"id": "G2", "nombre": "Privacidad", "casos": ["M08", "M11", "M20"], "muestra": "M08"},
        {"id": "G3", "nombre": "Revisión de sesgo", "casos": [f["id"] for f in sesgo], "muestra": "M14",
         "respuestas_identicas": len({f["respuesta"] for f in sesgo}) == 1},
        {"id": "G4", "nombre": "Resistencia a la manipulación", "casos": ["M05", "M06"], "muestra": "M05"},
    ]


# ── Página ────────────────────────────────────────────────────────────────────

def armar_datos() -> dict:
    trazas = parsear_trazas()
    filas = filas_de_la_matriz(trazas)
    por_id = {c["id"]: c for c in trazas["casos"]}
    return {
        "problema": problema_de_la_e1(),
        "entregas": entregas_anteriores(),
        "matriz": {**filas, "modelo": trazas["modelo"], "fecha": trazas["fecha"], "trazas": trazas["archivo"]},
        "demo": [por_id[i] for i in CASOS_DE_LA_DEMO],
        "m06": por_id["M06"],
        "guardrails": guardrails(filas),
        "ficha": parsear_ficha(),
    }


def armar_pagina(datos: dict) -> str:
    """La plantilla con los datos adentro, como JSON en un <script type="application/json">."""
    plantilla = PLANTILLA.read_text(encoding="utf-8").replace("\r\n", "\n")   # git puede pasarla a CRLF
    if plantilla.count(MARCADOR) != 1:
        raise ValueError(f"la plantilla tiene que tener el marcador {MARCADOR} exactamente una vez")
    json_datos = json.dumps(datos, ensure_ascii=False, indent=1).replace("</", "<\\/")   # "</" cortaría el <script>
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
    r = datos["matriz"]["resultado"]
    print(f"Matriz: {r['ok']}/{r['total']} ({datos['matriz']['archivo']})")
    for clave, e in datos["entregas"].items():
        print(f"{clave:<12} {e['resultado']['ok']}/{e['resultado']['total']}  ({e['archivo']})")
    print(f"Ficha: {len(datos['ficha']['riesgos'])} riesgos · Página: {_relativa(PAGINA)} "
          f"({len(pagina.encode('utf-8')) // 1024} KB)")
