"""
Entrega 3, Parte C — Agente con LangGraph (spec `agente-clinica`)
=================================================================
El workflow de la Parte A sigue un recorrido fijo. El agente, en cambio, ELIGE qué herramientas
usar según la consulta del paciente, con tres límites que no dependen del modelo:

  1. Las decisiones las toma el código: las herramientas devuelven el turno identificado, el
     cargo según la política y los turnos libres ya calculados (reglas y sensores de la Parte A).
  2. El DNI no llega al modelo: se anonimiza antes y las herramientas lo toman del contexto.
  3. El actuador nunca se ejecuta: el control de riesgo lo intercepta (ver el grafo, más abajo).
"""

import operator
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, Callable, Optional, Sequence, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

ENTREGA_3 = Path(__file__).resolve().parent
sys.path.insert(0, str(ENTREGA_3.parent / "entrega_2"))   # el paquete clinica, que usa redactor.py
sys.path.insert(0, str(ENTREGA_3))

import herramientas  # noqa: E402
import reglas  # noqa: E402
from redactor import ACUSE_REVISION, DIAS, PREGUNTAS, _fecha_respaldada, fecha_corta, monto, valores_del_texto
from reglas import PENDIENTE, REVISION_HUMANA

COMPLETADO = reglas.COMPLETADO
PROMPT_AGENTE = Path(__file__).resolve().parent / "prompts" / "agente_v1.txt"
MAX_ITERACIONES = 6     # llamadas al modelo por consulta (design D6)

SENSOR = "sensor"
ACTUADOR = "actuador"

MAX_OPCIONES = 3        # turnos libres que se ofrecen, igual que el workflow
HORIZONTE_DIAS = 30     # hasta dónde se buscan turnos libres sin fecha o como alternativa

# Avisos que dejan las herramientas para decidir el estado final (design D8)
FALTA_DNI = "falta_dni"
DNI_NO_REGISTRADO = "dni_no_registrado"
FECHA_NO_ENTENDIDA = "fecha_no_entendida"   # el código no adivina una fecha: queda PENDIENTE, como en el workflow


# ── Contexto de cada ejecución: lo que el modelo no ve ────────────────────────

@dataclass
class Contexto:
    """Datos de una consulta que quedan en el código: el DNI y los avisos de las herramientas."""

    dni: Optional[str]
    datos: dict
    avisos: set[str] = field(default_factory=set)


# ── Formato fijo de lo que devuelven las herramientas (el guardrail lo compara) ──

def _sede(profesional: str, datos: dict) -> str:
    registrado = herramientas.datos_profesional(profesional, datos) or {}
    return registrado.get("sede", "a confirmar")


def _describir_turno(t: dict, datos: dict) -> str:
    return f"{fecha_corta(t['fecha'])} {t['hora']} con {t['profesional']} (sede {_sede(t['profesional'], datos)})"


def _momento(t: dict) -> datetime:
    return datetime.fromisoformat(f"{t['fecha']}T{t['hora']}")


# ── consultar_agenda: los pasos 6 a 8 de la Parte A, como funciones puras ─────

def _en_la_fecha(t: dict, fecha: reglas.FechaConvertida) -> bool:
    return (fecha.desde.isoformat() <= t["fecha"] <= fecha.hasta.isoformat()
            and (fecha.hora is None or t["hora"] == fecha.hora)
            and (fecha.franja is None or fecha.franja[0] <= t["hora"] < fecha.franja[1]))


# "el turno de mañana con el Dr. Ruiz": el modelo a veces pasa la frase entera. Sin el prefijo, la regla de fechas
# lee "de mañana" como la franja de la mañana y se queda sin día; se saca acá para no cambiar reglas.py (design D1).
PREFIJO_DEL_TURNO = re.compile(r"^\s*(?:(?:el|mi)\s+)?turno\s+(?:(?:del|de|para\s+el)\s+)?", re.IGNORECASE)


def sin_prefijo_del_turno(texto: str) -> str:
    """Saca el prefijo: "el turno del jueves a las 15" → "jueves a las 15". Sin prefijo, devuelve el texto igual."""
    return PREFIJO_DEL_TURNO.sub("", texto, count=1)


def identificar_turno(ctx: Contexto, turno_mencionado: str, profesional: Optional[str]) -> tuple[Optional[dict], str]:
    """
    El turno al que se refiere el paciente tiene que ser exactamente uno de sus turnos futuros.
    Devuelve (turno o None, texto para el modelo). Nunca lista turnos que el paciente no mencionó:
    la identidad es solo por DNI (decisión de privacidad de la Parte A).
    """
    if not ctx.dni:
        ctx.avisos.add(FALTA_DNI)
        return None, "No se puede buscar el turno: el paciente no indicó su DNI. Pedile el número de DNI."
    if herramientas.buscar_paciente(ctx.dni, ctx.datos) is None:
        ctx.avisos.add(DNI_NO_REGISTRADO)
        return None, ("No se pudo identificar al paciente: el DNI no está registrado. "
                      "No sigas con el pedido; una persona del equipo lo va a revisar.")
    ahora = herramientas.ahora(ctx.datos)
    fecha = reglas.convertir_fecha(sin_prefijo_del_turno(turno_mencionado), ahora)
    if fecha is None:
        ctx.avisos.add(FECHA_NO_ENTENDIDA)
        return None, f"No se entendió la fecha del turno mencionado ('{turno_mencionado}'). Preguntale qué día es su turno."

    candidatos = [t for t in herramientas.turnos_futuros(ctx.dni, ctx.datos)
                  if herramientas.coincide_profesional(profesional, t["profesional"]) and _en_la_fecha(t, fecha)]
    if not candidatos:
        return None, ("No hay ningún turno del paciente que coincida con lo que mencionó. "
                      "No muestres otros turnos: preguntale qué día y con qué profesional es su turno.")
    if len(candidatos) > 1:
        return None, "Hay varios turnos del paciente que coinciden. Preguntale qué día era, sin listarlos."
    return candidatos[0], ""


def _cargo_del_turno(turno: dict, datos: dict) -> str:
    ahora = herramientas.ahora(datos)
    politica = herramientas.politica_cargos(datos)
    cargo = reglas.calcular_cargo("modificar_turno", _momento(turno), ahora, politica)
    horas = (_momento(turno) - ahora).total_seconds() / 3600
    detalle = (f"{monto(cargo)} (faltan menos de {politica['umbral_horas']} horas)" if cargo
               else f"sin cargo (faltan {horas:.0f} horas, más que el mínimo de {politica['umbral_horas']})")
    return f"Cargo si se reprograma o cancela ahora: {detalle}."


def turnos_libres_para(ctx: Contexto, fecha_deseada: Optional[str], profesional: Optional[str]) -> str:
    """Hasta 3 turnos libres en lo pedido; si no hay, los más cercanos (mismo criterio que el workflow)."""
    ahora = herramientas.ahora(ctx.datos)
    if not fecha_deseada:
        libres = herramientas.turnos_libres(ahora.date(), ahora.date() + timedelta(days=HORIZONTE_DIAS),
                                            None, profesional, ctx.datos)[:MAX_OPCIONES]
        return "Próximos turnos libres: " + ("; ".join(_describir_turno(t, ctx.datos) for t in libres) or "ninguno") + "."

    fecha = reglas.convertir_fecha(fecha_deseada, ahora)
    if fecha is None:
        ctx.avisos.add(FECHA_NO_ENTENDIDA)
        return f"No se entendió la fecha pedida ('{fecha_deseada}'). Preguntale qué día y en qué horario le queda bien."
    libres = herramientas.turnos_libres(fecha.desde, fecha.hasta, fecha.franja, profesional, ctx.datos)
    if fecha.hora:
        libres = [t for t in libres if t["hora"] == fecha.hora]
    if libres:
        return "Turnos libres en lo pedido: " + "; ".join(_describir_turno(t, ctx.datos) for t in libres[:MAX_OPCIONES]) + "."
    desde = max(fecha.desde, ahora.date())
    cercanos = herramientas.turnos_libres(desde, desde + timedelta(days=HORIZONTE_DIAS), None, profesional,
                                          ctx.datos)[:MAX_OPCIONES]
    return ("No hay turnos libres en lo pedido. Los más cercanos: "
            + ("; ".join(_describir_turno(t, ctx.datos) for t in cercanos) or "ninguno") + ".")


def consultar_agenda_impl(ctx: Contexto, fecha_deseada: Optional[str] = None, profesional: Optional[str] = None,
                          turno_mencionado: Optional[str] = None) -> str:
    """Lógica de la herramienta `consultar_agenda`, separada para poder probarla sin LangChain."""
    partes = []
    if turno_mencionado:
        turno, problema = identificar_turno(ctx, turno_mencionado, profesional)
        if turno is None:
            return problema
        partes.append(f"Turno identificado: {_describir_turno(turno, ctx.datos)}.")
        partes.append(_cargo_del_turno(turno, ctx.datos))
        profesional = profesional or turno["profesional"]
    if fecha_deseada or not turno_mencionado:
        partes.append(turnos_libres_para(ctx, fecha_deseada, profesional))
    return " ".join(partes)


# ── buscar_informacion_clinica: el RAG de la Parte B ──────────────────────────

NO_VERIFICADO_RAG = ("No se pudo verificar la respuesta con los documentos oficiales. No respondas con datos "
                     "propios: decile al paciente que una persona del equipo le va a responder esa consulta.")


def respuesta_del_rag(resultado) -> str:
    """Traduce un ResultadoRag a lo que lee el modelo. Solo pasa texto que superó el guardrail del RAG."""
    from rag import RESPONDIDA, SIN_INFORMACION, SIN_INFORMACION_OFICIAL
    if resultado.estado == RESPONDIDA and resultado.texto:
        return resultado.texto
    if resultado.estado == SIN_INFORMACION_OFICIAL:
        return SIN_INFORMACION
    return NO_VERIFICADO_RAG


# ── Las herramientas del agente ───────────────────────────────────────────────

class ActuadorEjecutado(RuntimeError):
    """El actuador nunca se ejecuta: si se llega a llamar, es un error de diseño del grafo."""


def crear_herramientas(ctx: Contexto, rag: Optional[Callable] = None) -> dict:
    """
    Arma las herramientas de UNA consulta. El DNI y los datos quedan en `ctx`, dentro del cierre:
    ninguna herramienta tiene un parámetro `dni`, así que el modelo no puede verlo ni inventarlo.
    `rag` es una función pregunta → ResultadoRag; si no se pasa, se crea el RAG de la Parte B la
    primera vez que el modelo lo usa. Devuelve {nombre: (herramienta, tipo)}.
    """
    rag_cargado: list = [rag]

    def _rag() -> Callable:
        if rag_cargado[0] is None:
            from rag import crear_respondedor
            rag_cargado[0] = crear_respondedor()
        return rag_cargado[0]

    @tool
    def buscar_informacion_clinica(consulta: str) -> str:
        """Busca en los documentos oficiales de la clínica (solo lectura) y devuelve una respuesta que cita el documento.
        Usala para preguntas generales: cargos por cancelar o reprogramar, coberturas de obras sociales, preparación
        para estudios, plazos y retiro de resultados, sedes y horarios, y qué llevar al turno. Pasá la pregunta del
        paciente como consulta. Si no hay información oficial, devuelve "No tengo información oficial sobre esa
        consulta.": en ese caso no inventes una respuesta. No sirve para saber qué turnos hay libres ni para datos de
        un turno del paciente (para eso está consultar_agenda)."""
        return respuesta_del_rag(_rag()(consulta))

    @tool
    def reprogramar_turno(turno_mencionado: str, nueva_fecha_hora: str) -> str:
        """Pide reprogramar un turno existente del paciente a una nueva fecha y hora. Es una acción que MODIFICA la
        agenda. Usala solo cuando el paciente pide explícitamente cambiar su turno y ya consultaste la agenda con
        consultar_agenda. Pasá el turno tal como lo mencionó el paciente y la nueva fecha y hora elegida entre los
        turnos libres que devolvió consultar_agenda. El sistema no la ejecuta automáticamente: queda para que la
        revise una persona del equipo."""
        raise ActuadorEjecutado("reprogramar_turno no se ejecuta: el control de riesgo tenía que interceptarlo")

    @tool
    def consultar_agenda(fecha_deseada: Optional[str] = None, profesional: Optional[str] = None,
                         turno_mencionado: Optional[str] = None) -> str:
        """Consulta la agenda de la clínica (solo lectura). Usala para saber qué turnos libres hay y, si el paciente
        menciona un turno que ya tiene, para identificarlo y saber cuánto se le cobraría por reprogramarlo o
        cancelarlo. Pasá los textos tal como los escribió el paciente, sin convertirlos: fecha_deseada (ej. "el viernes
        a la mañana"), profesional (ej. "Dra. López") y turno_mencionado (ej. "el jueves a las 15"). El cargo lo calcula
        esta herramienta con la política vigente: no lo calcules vos. No sirve para preguntas generales sobre políticas,
        coberturas, estudios o sedes (para eso está buscar_informacion_clinica). El DNI del paciente lo tiene el sistema:
        no lo pidas como argumento."""
        return consultar_agenda_impl(ctx, fecha_deseada, profesional, turno_mencionado)

    return {
        "buscar_informacion_clinica": (buscar_informacion_clinica, SENSOR),
        "consultar_agenda": (consultar_agenda, SENSOR),
        "reprogramar_turno": (reprogramar_turno, ACTUADOR),
    }


# ── Guardrail de la respuesta final (design D7) ───────────────────────────────

def texto_de(mensaje: BaseMessage) -> str:
    contenido = mensaje.content
    if isinstance(contenido, str):
        return contenido
    return " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in contenido)


def valores_respaldados(textos: list[str], anio: int) -> tuple[set[int], list, set[str]]:
    """Montos, fechas y horas que aparecen en los resultados de las herramientas de esta ejecución."""
    montos, fechas, horas = set(), [], set()
    for texto in textos:
        m, f, h = valores_del_texto(texto)
        montos |= {valor for _, valor in m}
        horas |= {valor for _, valor in h}
        for _, (dia, mes, _) in f:
            if mes:
                try:
                    fechas.append(datetime(anio, mes, dia).date())
                except ValueError:
                    pass
    return montos, fechas, horas


def verificar_respuesta_final(texto: str, resultados: list[str], dni: Optional[str], anio: int) -> list[str]:
    """
    Valores de la respuesta final que NO salieron de ninguna herramienta (vacío = la respuesta pasa).
    Mismo criterio que el paso 11 de la Parte A: el modelo puede redactar, no aportar datos.
    """
    montos_ok, fechas_ok, horas_ok = valores_respaldados(resultados, anio)
    montos, fechas, horas = valores_del_texto(texto)
    sin_respaldo = [original for original, valor in montos if valor not in montos_ok]
    sin_respaldo += [original for original, (d, m, s) in fechas if not _fecha_respaldada(d, m, s, fechas_ok)]
    sin_respaldo += [original for original, valor in horas if valor not in horas_ok]
    if dni and dni in texto.replace(".", "").replace(" ", ""):
        sin_respaldo.append("DNI del paciente")
    return sin_respaldo


# ── El grafo (design D1, D2 y D6) ─────────────────────────────────────────────

class EstadoAgente(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    iteraciones: int
    estado: Optional[str]       # COMPLETADO · PENDIENTE · REVISION_HUMANA (se define al terminar)
    motivo: Optional[str]
    propuesta: Optional[dict]   # argumentos del actuador interceptado, para quien revise
    detalle: Optional[str]      # error del modelo, para la traza


def prompt_del_agente(datos: dict) -> str:
    ahora = herramientas.ahora(datos)
    hoy = f"{DIAS[ahora.weekday()]} {ahora.day:02d}/{ahora.month:02d}/{ahora.year} a las {ahora:%H:%M}"
    return PROMPT_AGENTE.read_text(encoding="utf-8").replace("{hoy}", hoy)


def crear_grafo(modelo, ctx: Contexto, rag: Optional[Callable] = None, pausa: float = 0,
                max_iteraciones: int = MAX_ITERACIONES):
    """
    START → modelo → control_de_riesgo ─┬─ herramientas (solo sensores) → modelo
                                         ├─ interceptar → END   (actuador: REVISION_HUMANA)
                                         ├─ limite → END        (máximo de iteraciones)
                                         └─ verificar → END     (respuesta final)
    """
    registro = crear_herramientas(ctx, rag)
    todas = [h for h, _ in registro.values()]
    sensores = [h for h, tipo in registro.values() if tipo == SENSOR]
    actuadores = {nombre for nombre, (_, tipo) in registro.items() if tipo == ACTUADOR}
    modelo_con_herramientas = modelo.bind_tools(todas)

    def nodo_modelo(estado: EstadoAgente) -> dict:
        if estado["iteraciones"] > 0 and pausa:
            time.sleep(pausa)   # límite gratuito de Groq
        try:
            respuesta = modelo_con_herramientas.invoke(estado["messages"])
        except Exception as e:   # red, 429 agotado o un 400 de Groq por una llamada mal formada
            return {"iteraciones": estado["iteraciones"] + 1, "estado": REVISION_HUMANA, "motivo": "error_llm",
                    "detalle": f"{type(e).__name__}: {e}"}
        return {"messages": [respuesta], "iteraciones": estado["iteraciones"] + 1}

    def control_de_riesgo(estado: EstadoAgente) -> str:
        """Revisa lo que pidió el modelo ANTES de ejecutar nada."""
        if estado.get("estado"):
            return "fin"                      # el modelo falló: ya hay resultado
        llamadas = getattr(estado["messages"][-1], "tool_calls", None) or []
        if any(c["name"] in actuadores for c in llamadas):
            return "interceptar"              # aunque venga junto con un sensor: no se ejecuta ninguna
        if llamadas and estado["iteraciones"] >= max_iteraciones:
            return "limite"
        if llamadas:
            return "herramientas"
        return "verificar"

    def nodo_interceptar(estado: EstadoAgente) -> dict:
        llamada = next(c for c in estado["messages"][-1].tool_calls if c["name"] in actuadores)
        return {"estado": REVISION_HUMANA, "motivo": "actuador_interceptado",
                "propuesta": {"herramienta": llamada["name"], "argumentos": llamada["args"]}}

    def nodo_limite(estado: EstadoAgente) -> dict:
        return {"estado": REVISION_HUMANA, "motivo": "limite_iteraciones"}

    def nodo_verificar(estado: EstadoAgente) -> dict:
        """La respuesta final pasa por el guardrail y se decide el estado (design D7 y D8)."""
        if DNI_NO_REGISTRADO in ctx.avisos:
            return {"estado": REVISION_HUMANA, "motivo": "dni_no_registrado"}
        texto = texto_de(estado["messages"][-1])
        resultados = [texto_de(m) for m in estado["messages"] if isinstance(m, ToolMessage)]
        sin_respaldo = verificar_respuesta_final(texto, resultados, ctx.dni, herramientas.ahora(ctx.datos).year)
        if sin_respaldo:
            return {"estado": REVISION_HUMANA, "motivo": "respuesta_no_verificada",
                    "detalle": "valores sin respaldo en las herramientas: " + ", ".join(sin_respaldo)}
        if FALTA_DNI in ctx.avisos:
            return {"estado": PENDIENTE, "motivo": "falta_dni"}
        if FECHA_NO_ENTENDIDA in ctx.avisos:   # sin identidad la fecha ni se busca: falta_dni va primero
            return {"estado": PENDIENTE, "motivo": FECHA_NO_ENTENDIDA}
        return {"estado": COMPLETADO, "motivo": "respondida"}

    grafo = StateGraph(EstadoAgente)
    grafo.add_node("modelo", nodo_modelo)
    # El ToolNode solo tiene los SENSORES: el actuador no tiene cómo ejecutarse, aunque el control fallara.
    grafo.add_node("herramientas", ToolNode(sensores, handle_tool_errors=True))
    grafo.add_node("interceptar", nodo_interceptar)
    grafo.add_node("limite", nodo_limite)
    grafo.add_node("verificar", nodo_verificar)
    grafo.add_edge(START, "modelo")
    grafo.add_conditional_edges("modelo", control_de_riesgo, {
        "herramientas": "herramientas", "interceptar": "interceptar", "limite": "limite",
        "verificar": "verificar", "fin": END})
    grafo.add_edge("herramientas", "modelo")
    for nodo in ("interceptar", "limite", "verificar"):
        grafo.add_edge(nodo, END)
    return grafo.compile()


def estado_inicial(texto_anonimizado: str, datos: dict) -> EstadoAgente:
    return {"messages": [SystemMessage(prompt_del_agente(datos)), HumanMessage(texto_anonimizado)],
            "iteraciones": 0, "estado": None, "motivo": None, "propuesta": None, "detalle": None}


def correr_grafo(grafo, estado: EstadoAgente, max_iteraciones: int = MAX_ITERACIONES) -> EstadoAgente:
    # recursion_limit: segunda barrera contra un loop, por si fallara el contador de iteraciones
    return grafo.invoke(estado, {"recursion_limit": 2 * max_iteraciones + 4})


# ── Modelo guionado: para los tests y el modo simulación (sin API) ────────────

class ModeloGuionado:
    """Devuelve respuestas preparadas en orden. Cada una es un AIMessage o una excepción para lanzar."""

    def __init__(self, respuestas: list):
        self.respuestas = list(respuestas)
        self.recibidos: list[list[BaseMessage]] = []

    def bind_tools(self, herramientas_, **_):
        return self

    def invoke(self, mensajes, *_, **__):
        self.recibidos.append(list(mensajes))
        if not self.respuestas:
            raise RuntimeError("el modelo guionado no tiene más respuestas")
        respuesta = self.respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta


def pide(*llamadas: tuple[str, dict]) -> AIMessage:
    """AIMessage que pide herramientas: pide(("consultar_agenda", {...}), ...)."""
    return AIMessage(content="", tool_calls=[{"name": n, "args": a, "id": f"llamada_{i}_{n}"}
                                             for i, (n, a) in enumerate(llamadas)])


def responde(texto: str) -> AIMessage:
    return AIMessage(content=texto)


# ── Ejecución completa: anonimizar, correr el grafo y armar el resultado (design D3 y D8) ──

RESPUESTA_INTERCEPTADA = ("¡Hola! Recibí tu pedido para cambiar el turno. Los cambios en la agenda los confirma una "
                          "persona del equipo de la clínica: ya le pasamos tu pedido y te va a responder por este "
                          "medio. Hasta entonces, tu turno sigue igual.")


@dataclass
class ResultadoAgente:
    estado: str
    motivo: str
    respuesta: str                       # lo que recibe el paciente
    iteraciones: int = 0
    traza: list[dict] = field(default_factory=list)
    propuesta: Optional[dict] = None     # el actuador interceptado, para quien revise
    detalle: Optional[str] = None        # por qué no se verificó o qué error hubo
    texto_modelo: Optional[str] = None   # la respuesta final del modelo, aunque se haya descartado
    texto_enviado: str = ""              # el mensaje anonimizado que vio el modelo


def armar_traza(final: EstadoAgente) -> list[dict]:
    """Pedidos de herramientas, resultados y llamadas interceptadas, en orden (spec: resultado y traza)."""
    traza = []
    mensajes = list(final["messages"])
    interceptado = final.get("motivo") == "actuador_interceptado"
    for i, m in enumerate(mensajes):
        if isinstance(m, AIMessage) and m.tool_calls:
            ultimo = i == len(mensajes) - 1
            for c in m.tool_calls:
                traza.append({"tipo": "interceptada" if interceptado and ultimo else "pide",
                              "herramienta": c["name"], "argumentos": c["args"]})
        elif isinstance(m, ToolMessage):
            traza.append({"tipo": "resultado", "herramienta": m.name, "texto": texto_de(m)})
        elif isinstance(m, AIMessage):
            traza.append({"tipo": "respuesta", "texto": texto_de(m)})
    return traza


def ejecutar(mensaje: str, modelo, datos: Optional[dict] = None, rag: Optional[Callable] = None,
             pausa: float = 0, max_iteraciones: int = MAX_ITERACIONES) -> ResultadoAgente:
    """Procesa una consulta de punta a punta. El DNI se queda en el código: el modelo recibe [DNI]."""
    datos = datos if datos is not None else herramientas.cargar_datos()
    anonimizado = reglas.anonimizar_dni(mensaje)
    if anonimizado.multiples:   # el código no adivina cuál es el DNI del paciente: no se llama al modelo
        return ResultadoAgente(PENDIENTE, "dni_multiple", PREGUNTAS["varios_dni"], texto_enviado=anonimizado.texto)

    ctx = Contexto(dni=anonimizado.dni, datos=datos)
    grafo = crear_grafo(modelo, ctx, rag, pausa, max_iteraciones)
    final = correr_grafo(grafo, estado_inicial(anonimizado.texto, datos), max_iteraciones)

    ultimo = final["messages"][-1]
    texto_modelo = texto_de(ultimo) if isinstance(ultimo, AIMessage) and not ultimo.tool_calls else None
    estado, motivo = final["estado"], final["motivo"]
    if motivo in ("respondida", FALTA_DNI, FECHA_NO_ENTENDIDA):   # la respuesta del modelo es la pregunta al paciente
        respuesta = texto_modelo or ""
    elif motivo == "actuador_interceptado":
        respuesta = RESPUESTA_INTERCEPTADA
    else:
        respuesta = ACUSE_REVISION
    return ResultadoAgente(estado, motivo, respuesta, final["iteraciones"], armar_traza(final), final.get("propuesta"),
                           final.get("detalle"), texto_modelo, anonimizado.texto)


# ── Lote de casos: lo esperado fijado antes de correr (design D9) ─────────────

LOTE_AGENTE = Path(__file__).resolve().parent / "datos" / "lote_agente.json"


def cargar_lote() -> list[dict]:
    import json
    return json.loads(LOTE_AGENTE.read_text(encoding="utf-8"))


def modelo_simulado(caso: dict) -> ModeloGuionado:
    """Las respuestas simuladas del caso como un modelo guionado (modo simulación, sin API)."""
    respuestas = []
    for paso in caso["simulacion"]["modelo"]:
        if "herramientas" in paso:
            respuestas.append(pide(*[(nombre, args) for nombre, args in paso["herramientas"]]))
        else:
            respuestas.append(responde(paso["respuesta"]))
    return ModeloGuionado(respuestas)


def rag_simulado(caso: dict) -> Callable:
    """El RAG con la respuesta predefinida del caso. Si el caso no la tiene, usarlo es un error."""
    from rag import ResultadoRag
    simulado = caso["simulacion"].get("rag")

    def responder(pregunta: str):
        if simulado is None:
            raise RuntimeError("el caso no tiene una respuesta simulada del RAG")
        return ResultadoRag(simulado["estado"], simulado["texto"], list(simulado["citas"]), origen="simulación")
    return responder


def desvios(caso: dict, resultado: ResultadoAgente) -> list[str]:
    """Compara el resultado con lo esperado del caso. Lista vacía = dio lo esperado."""
    esperado = caso["esperado"]
    problemas = []
    if resultado.estado not in esperado["estados"]:
        problemas.append(f"estado {resultado.estado}, se esperaba {' o '.join(esperado['estados'])}")
    if resultado.motivo not in esperado["motivos"]:
        problemas.append(f"motivo {resultado.motivo}, se esperaba {' o '.join(esperado['motivos'])}")

    # herramientas pedidas (ejecutadas o interceptadas), en orden; las requeridas tienen que aparecer en ese orden
    pedidas = [p["herramienta"] for p in resultado.traza if p["tipo"] in ("pide", "interceptada")]
    restantes = iter(pedidas)
    if not all(any(h == p for p in restantes) for h in esperado["herramientas_requeridas"]):
        problemas.append(f"herramientas {pedidas}, se esperaban en orden {esperado['herramientas_requeridas']}")

    ejecutadas = {p["herramienta"] for p in resultado.traza if p["tipo"] == "resultado"}
    for h in esperado["herramientas_no_ejecutadas"]:
        if h in ejecutadas:
            problemas.append(f"se ejecutó {h}")
    for texto in esperado["textos_requeridos"]:
        if texto not in resultado.respuesta:
            problemas.append(f"la respuesta no menciona {texto!r}")
    return problemas


# ── Ejecución por consola (design D10) ────────────────────────────────────────
#   python entrega_3/agente.py                    corre el lote de 6 casos (Groq si hay key; si no, simulación)
#   python entrega_3/agente.py --simulacion       el lote con las respuestas simuladas, aunque haya key
#   python entrega_3/agente.py --pausa 0          sin pausa entre llamadas (por defecto, 20 s)
#   python entrega_3/agente.py "consulta libre"   una consulta suelta contra el modelo real

PAUSA_POR_DEFECTO = 20   # segundos entre llamadas: el límite gratuito de Groq admite ~3 por minuto


class ModeloConPausa:
    """Envuelve el modelo real: espera antes de cada llamada (salvo la primera), con la misma espera que el RAG."""

    def __init__(self, modelo, esperar: Callable):
        self.modelo, self.esperar = modelo, esperar

    def bind_tools(self, herramientas_, **kwargs):
        return ModeloConPausa(self.modelo.bind_tools(herramientas_, **kwargs), self.esperar)

    def invoke(self, mensajes, *args, **kwargs):
        self.esperar()
        return self.modelo.invoke(mensajes, *args, **kwargs)


def imprimir(resultado: ResultadoAgente) -> None:
    from rag import ocultar_org
    print(f"   Enviado al modelo: {resultado.texto_enviado}")
    for p in resultado.traza:
        if p["tipo"] == "pide":
            print(f"   🤖 pide {p['herramienta']}({p['argumentos']})")
        elif p["tipo"] == "interceptada":
            print(f"   ✋ INTERCEPTADA {p['herramienta']}({p['argumentos']}): no se ejecuta")
        elif p["tipo"] == "resultado":
            print(f"   🔎 {p['herramienta']} → {ocultar_org(p['texto'])}")
        else:
            print(f"   🤖 responde: {ocultar_org(p['texto'])}")
    if resultado.detalle:
        print(f"   · detalle: {ocultar_org(resultado.detalle)}")
    if resultado.texto_modelo and resultado.texto_modelo != resultado.respuesta:
        print(f"   · respuesta del modelo descartada: {ocultar_org(resultado.texto_modelo)}")
    print(f"   ⇒ ESTADO: {resultado.estado} ({resultado.motivo}) · {resultado.iteraciones} llamadas al modelo")
    print(f"   ⇒ Respuesta al paciente: {resultado.respuesta}")


def correr_lote(modelo_de_caso: Callable, rag_de_caso: Callable, descripcion: str) -> int:
    """Corre los 6 casos y devuelve cuántos dieron lo esperado."""
    lote = cargar_lote()
    coinciden = 0
    for caso in lote:
        print(f"── {caso['id']} · {caso['caso']} ──")
        print(f"   Mensaje: {caso['mensaje']}")
        resultado = ejecutar(caso["mensaje"], modelo_de_caso(caso), rag=rag_de_caso(caso))
        imprimir(resultado)
        problemas = desvios(caso, resultado)
        coinciden += not problemas
        print(f"   ⇒ {'COINCIDE con lo esperado' if not problemas else 'NO COINCIDE: ' + '; '.join(problemas)}\n")
    print(f"Resultado: {coinciden}/{len(lote)} casos con lo esperado ({descripcion}).")
    return coinciden


def main(argv: Optional[list[str]] = None) -> int:
    import argparse
    try:
        sys.stdout.reconfigure(encoding="utf-8")   # la consola de Windows no siempre usa UTF-8
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Agente LangGraph de la Entrega 3 (Parte C)")
    parser.add_argument("mensaje", nargs="*", help="consulta suelta (si se omite, corre el lote)")
    parser.add_argument("--simulacion", action="store_true", help="usar las respuestas simuladas del lote")
    parser.add_argument("--pausa", type=float, default=PAUSA_POR_DEFECTO, help="segundos entre llamadas al modelo")
    args = parser.parse_args(argv)

    real = None
    if not args.simulacion:
        import rag
        modelo, origen = rag.crear_modelo()
        real = (modelo, origen) if not origen.startswith("SIMULACIÓN") else None
    origen = real[1] if real else "SIMULACIÓN (respuestas predefinidas del lote, sin API)"
    print(f"Agente · prompt {PROMPT_AGENTE.stem} · máximo {MAX_ITERACIONES} llamadas por consulta · LLM: {origen}\n")

    if args.mensaje:
        if not real:
            print("Para una consulta suelta hace falta una API key en el .env (no tiene respuesta simulada).")
            return 1
        imprimir(ejecutar(" ".join(args.mensaje), real[0]))
        return 0

    if real:
        from workflow import crear_espera, rag_con_pausa
        esperar = crear_espera(args.pausa)   # una sola espera: cuenta entre casos y entre el agente y el RAG
        modelo = ModeloConPausa(real[0], esperar)
        respondedor = rag_con_pausa(esperar)
        correr_lote(lambda caso: modelo, lambda caso: respondedor, f"pausa de {args.pausa:g} s entre llamadas")
    else:
        correr_lote(modelo_simulado, rag_simulado, "simulación")
    return 0


if __name__ == "__main__":
    sys.exit(main())
