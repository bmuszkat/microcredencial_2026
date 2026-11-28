# Proposal

## Why

El workflow de la Parte A sigue un recorrido fijo: las flechas las decidimos nosotros. Sirve para los pedidos predecibles, pero una consulta abierta ("¿me cobran si paso mi turno del jueves al viernes? Si no, pasámelo") mezcla una pregunta informativa, una consulta de la agenda y un pedido que escribe. La Parte C de la Entrega 3 (Clase 6, Hito 2) pide un **agente con LangGraph** que elija dinámicamente qué herramientas usar, con un estado explícito, una condición de fin y un **control de riesgo** que lo frene antes de ejecutar una acción con efecto real.

Una prueba técnica con `openai/gpt-oss-20b` en Groq confirmó que el modelo hace tool calling (usó dos herramientas en un orden razonable y terminó solo), pero también mostró tres riesgos: calculó el cargo por su cuenta, recibió el DNI en claro y lo pasó como argumento, y ofreció ejecutar el cambio. El diseño responde a esos tres puntos.

## What Changes

- **Agente ReAct con LangGraph** en `entrega_3/agente.py`: un `StateGraph` con nodo del modelo, nodo de herramientas, nodo de control de riesgo y aristas condicionales. El estado tiene `messages` (con `operator.add`) e `iteraciones`, más el DNI guardado por el código y el resultado. *(Consigna C.2.)*
- **Tres herramientas `@tool` con docstrings precisos**, dos sensores y un actuador. *(C.1.)*
  - `buscar_informacion_clinica(consulta)` — **sensor**: el RAG de la Parte B, con su umbral, su filtro de vigencia y su guardrail.
  - `consultar_agenda(...)` — **sensor**: turnos libres y, si el paciente menciona su turno, lo identifica en la agenda y devuelve el cargo **calculado por código**.
  - `reprogramar_turno(...)` — **actuador**: nunca se ejecuta.
- **Control de riesgo antes de ejecutar:** un nodo revisa cada llamada a herramienta que pide el modelo. Si es el actuador, no la ejecuta, termina en `REVISION_HUMANA` y registra la operación propuesta. *(C.2: "debe detenerse y marcar el caso para revisión humana".)*
- **Condición de fin explícita:** termina cuando el modelo responde sin pedir herramientas, cuando el control de riesgo intercepta el actuador o cuando se alcanza el máximo de iteraciones (en ese caso, `REVISION_HUMANA`). *(C.2: "no loop infinito".)*
- **Las decisiones las toma el código:** las herramientas devuelven resultados ya calculados (fechas convertidas, turno identificado, cargo según la política, turnos libres reales), reutilizando las reglas y los sensores de la Parte A. El modelo solo elige qué consultar y redacta.
- **El DNI no sale hacia la API:** el mensaje se anonimiza antes de entrar al grafo (la misma regla de la Parte A) y las herramientas toman el DNI del estado, nunca de un argumento del modelo.
- **Guardrail de la respuesta final:** cada monto, fecha y hora que el agente le escribe al paciente tiene que aparecer en lo que devolvieron las herramientas en esa conversación; si no, se descarta el texto. Es el mismo criterio del paso 11 de la Parte A.
- **Lote de casos del agente** con el resultado esperado fijado antes de correr, incluido el test C.4 (una consulta que necesita dos herramientas y termina frenada ante el actuador), corrida real contra Groq con la traza de mensajes, diagrama Mermaid del agente e informe. *(C.3, C.4, Hito 2.)*

### Fuera de alcance

- **Reemplazar el workflow.** Coexisten, como permite la consigna: el workflow para los pedidos predecibles y el agente para las consultas abiertas. El workflow, el RAG y sus lotes no cambian.
- **Ejecutar operaciones o pedir el "SÍ" del paciente.** El actuador nunca escribe en la agenda → **Entrega 4** (integración punta a punta).
- **Memoria entre mensajes.** Cada consulta se procesa sola → **Entrega 4**.
- **Consultas médicas por el agente.** No tiene una herramienta para eso: el prompt le indica no opinar y derivar; la clasificación formal sigue en el workflow.
- **Evaluación cuantitativa del agente sobre un set grande** → **Entrega 4** (matriz de pruebas).

## Capabilities

### New Capabilities

- `agente-clinica`: un agente ReAct que responde consultas abiertas de pacientes eligiendo entre herramientas de solo lectura, con estado explícito, condición de fin, control de riesgo ante el actuador, DNI fuera del modelo y guardrail de la respuesta final. *(C.1, C.2, C.4)*

### Modified Capabilities

(ninguna: el agente reutiliza las capacidades existentes sin cambiar sus requisitos)

## Impact

- **Código nuevo en `entrega_3/`:** `agente.py`, `prompts/agente_v1.txt`, `datos/lote_agente.json`, `evidencia/` (corrida del agente) y `tests/test_agente.py`.
- **Se reutilizan sin modificar:** `reglas.py` (anonimizar el DNI, convertir fechas, cargo), `herramientas.py` (padrón, turnos, turnos libres, política), `rag.py` (respondedor del RAG y modelo de chat), `redactor.py` (extracción de montos, fechas y horas para el guardrail) y `entrega_2/clinica/`.
- **Dependencia nueva:** `langgraph` en `entrega_3/requirements.txt` (probado con la versión 1.2).
- **`informe.md`:** sección C (herramientas, grafo, diagrama, test de validación). **`README.md`:** comando del agente.
- **Costo de API:** cada consulta hace entre 2 y 4 llamadas al modelo (más la del RAG si la usa). Con 20 s de pausa, el lote tarda unos 8 minutos.
