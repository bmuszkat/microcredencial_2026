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

import sys
from pathlib import Path

ENTREGA_4 = Path(__file__).resolve().parent
RAIZ = ENTREGA_4.parent
# Se reusan las entregas anteriores sin moverlas ni modificarlas (design D1).
sys.path.insert(0, str(RAIZ / "entrega_2"))
sys.path.insert(0, str(RAIZ / "entrega_3"))

import agente  # noqa: E402  (E3-C)
import reglas  # noqa: E402  (reglas de dominio de la E3: estados y estado global)
import workflow  # noqa: E402  (E3-A, con la rama "otra" que usa el RAG de la E3-B)
from clinica.contrato import INTENCIONES_VALIDAS  # noqa: E402  (las intenciones de la Matriz B.4, desde el contrato de la E2)
