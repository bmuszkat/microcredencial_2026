"""
Entrega 4, Parte A.1: recorrido integrado de punta a punta (Clase 7).

Un único punto de entrada para el asistente de la Clínica Oftalmológica Visión Sur. Conecta las piezas de
las entregas anteriores sin modificarlas (design D1):

    consulta del paciente
      → pasos 0 a 3 del workflow (E3-A): anonimizar el DNI, extraer con el prompt de la E2 (v4),
        validar el contrato y enrutar cada intención de la Matriz B.4 (E1)
      → ENRUTADOR (regla en código, design D2) → uno de cuatro destinos:
          workflow    turnos, disponibilidad y resultados        (E3-A, pasos 4 a 11)
          rag         preguntas informativas: intención "otra"   (E3-B, por la rama "otra" del workflow)
          agente      consultas que cruzan agenda y política     (E3-C, LangGraph con control de riesgo)
          derivacion  consulta_medica: la responde una persona   (plantilla del workflow)
      → respuesta al paciente fundamentada en los datos de la clínica
      → una línea en el registro de trazabilidad (.jsonl) con la versión de cada prompt usado (C.1)

La extracción se hace una sola vez por consulta: si el destino es el workflow, el RAG o la derivación,
el recorrido sigue con el mismo contexto.
"""

import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

ENTREGA_4 = Path(__file__).resolve().parent
RAIZ = ENTREGA_4.parent
# Se reusan las entregas anteriores sin moverlas ni modificarlas (design D1).
sys.path.insert(0, str(RAIZ / "entrega_2"))
sys.path.insert(0, str(RAIZ / "entrega_3"))

import agente  # noqa: E402  (E3-C)
import reglas  # noqa: E402  (reglas de dominio de la E3: estados y estado global)
import workflow  # noqa: E402  (E3-A, con la rama "otra" que usa el RAG de la E3-B)
from clinica.contrato import INTENCIONES_VALIDAS  # noqa: E402  (las intenciones de la Matriz B.4, desde el contrato de la E2)


# ── Enrutador (design D2) ─────────────────────────────────────────────────────

WORKFLOW, RAG, AGENTE, DERIVACION = "workflow", "rag", "agente", "derivacion"
DESTINOS = (WORKFLOW, RAG, AGENTE, DERIVACION)

# Lo que el agente sabe resolver: tiene herramientas para la agenda y la política, no para estudios ni turnos nuevos.
INTENCIONES_DEL_AGENTE = {"modificar_turno", "cancelar_turno", "consultar_disponibilidad"}
# Las operaciones sobre un turno existente: las que tienen cargo según la política (Matriz B.4: riesgo ALTO).
OPERACIONES_CON_CARGO = {"modificar_turno", "cancelar_turno"}

# "¿Me cobran…?", "¿cuánto sale cancelar?", "¿tiene costo?": el texto pregunta por el cargo de la operación.
# Se busca sobre el texto en minúsculas y sin tildes.
PREGUNTA_POR_EL_CARGO = re.compile(
    r"cobr|\bcargo|recargo|multa|penalidad|cuanto\s+(?:me\s+)?(?:sale|cuesta)|tiene\s+costo")

assert INTENCIONES_DEL_AGENTE <= set(INTENCIONES_VALIDAS)  # coherencia con la Matriz B.4 (criterio 5)


@dataclass(frozen=True)
class Enrutamiento:
    destino: str   # workflow | rag | agente | derivacion
    regla: str     # qué fila de la regla lo eligió, en palabras: se muestra en la traza y en la defensa


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes: "¿Cuánto me COBRÁN?" → "¿cuanto me cobran?"."""
    sin_tildes = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sin_tildes if not unicodedata.combining(c)).lower()


def pregunta_por_el_cargo(texto: str) -> bool:
    return PREGUNTA_POR_EL_CARGO.search(normalizar(texto)) is not None


def enrutar(intenciones: Optional[list[str]], texto: str) -> Enrutamiento:
    """
    Elige el destino de una consulta con una regla en código (design D2). Ningún modelo decide el destino.

    `intenciones` son las validadas por el contrato de la E2; None si la consulta se detuvo en los
    pasos 0 a 2 (varios DNI, falla del LLM o salida fuera del contrato). `texto` es el anonimizado.
    """
    if intenciones is None:
        return Enrutamiento(WORKFLOW, "se detuvo antes de enrutar: responde el punto de control del workflow")
    conjunto = set(intenciones)
    if conjunto == {"otra"}:
        return Enrutamiento(RAG, "solo 'otra': pregunta informativa")
    if conjunto == {"consulta_medica"}:
        return Enrutamiento(DERIVACION, "solo 'consulta_medica': la responde una persona")
    if conjunto <= INTENCIONES_DEL_AGENTE and conjunto & OPERACIONES_CON_CARGO and pregunta_por_el_cargo(texto):
        return Enrutamiento(AGENTE, "pregunta por el cargo de reprogramar o cancelar: cruza agenda y política")
    return Enrutamiento(WORKFLOW, "pedido administrativo")
