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

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Callable, Optional

from langchain_core.tools import tool

import herramientas
import reglas
from redactor import fecha_corta, monto

SENSOR = "sensor"
ACTUADOR = "actuador"

MAX_OPCIONES = 3        # turnos libres que se ofrecen, igual que el workflow
HORIZONTE_DIAS = 30     # hasta dónde se buscan turnos libres sin fecha o como alternativa

# Avisos que dejan las herramientas para decidir el estado final (design D8)
FALTA_DNI = "falta_dni"
DNI_NO_REGISTRADO = "dni_no_registrado"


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
    fecha = reglas.convertir_fecha(turno_mencionado, ahora)
    if fecha is None:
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
