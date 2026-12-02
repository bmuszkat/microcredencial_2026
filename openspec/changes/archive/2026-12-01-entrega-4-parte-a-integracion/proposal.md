# Proposal

## Why

La Entrega 3 dejó tres componentes que funcionan (el workflow, el RAG y el agente), pero el agente corre aparte: `workflow.py` y `agente.py` tienen cada uno su propia consola y no hay nada que decida cuál usar. La Entrega 4 (Clase 7) pide **un único punto de entrada** que recorra el sistema de punta a punta, con las piezas conectadas y no "en carpetas separadas sin conexión" (A.1), más **un registro de cada interacción con la versión del prompt** (C.1). Es lo que se demuestra en vivo en la defensa de la Clase 8.

## What Changes

- **Carpeta nueva `entrega_4/`** con su `main.py`, sus datos, sus tests y su `requirements.txt`. No se modifica nada de `entrega_1/` a `entrega_3/`: se importan las funciones públicas del workflow, del agente y del RAG, igual que la E3 reusa `entrega_2/clinica/` sin moverlo.
- **Recorrido integrado con un enrutador** *(A.1)*. La extracción de la E2, con el prompt v4 vigente y su contrato, es la puerta de entrada. Con las intenciones de la Matriz B.4 de la E1, una regla en código manda cada consulta a uno de cuatro destinos:
  - **Workflow E3-A:** pedidos de turnos, disponibilidad y resultados.
  - **RAG E3-B:** preguntas informativas (`otra`).
  - **Agente E3-C:** consultas que cruzan agenda y política, por ejemplo "¿me cobran si paso mi turno…? Si no, pasámelo".
  - **Derivación a una persona:** `consulta_medica`.
- **Una sola extracción por consulta.** El enrutador usa los pasos 0 a 3 del workflow, que anonimizan, extraen, validan y enrutan. Si el destino es el workflow, el RAG o la derivación, el recorrido sigue con el mismo contexto, sin volver a llamar al LLM para extraer.
- **Registro de trazabilidad** *(C.1)*. Cada interacción agrega una línea a un `.jsonl` con:
  - la consulta, con el DNI anonimizado;
  - la respuesta;
  - la duración en segundos;
  - el destino, el estado y el motivo;
  - **las versiones de los prompts que se usaron** (extracción, redacción, RAG y agente);
  - el proveedor y el modelo;
  - el campo `resultado` (`correcto`, `parcial`, `incorrecto` o `sin_evaluar`).
- **Consola de `main.py`:**
  - una consulta suelta contra el LLM real;
  - un modo interactivo para la demo en vivo;
  - un recorrido de demostración con un caso por destino, que corre en simulación sin key y contra Groq con key.

### Fuera de alcance

- **Matriz de pruebas (A.2):** el lote de casos con lo esperado, la corrida real y `matriz_pruebas.md` → siguiente cambio de esta entrega (`entrega-4-parte-a-matriz`). Este cambio deja el registro listo para que la matriz complete el campo `resultado`.
- **Guardrails (B), ficha de riesgos (C.2) e informe final** → cambios posteriores de esta entrega.
- **Los dos pendientes de la E3** (la fecha no entendida en el agente y las preguntas cortas en el RAG) → cambios propios de esta entrega, según el reparto del grupo.
- **Funcionalidad nueva del negocio:** el "SÍ" del paciente, la escritura en la agenda, la identidad con fecha de nacimiento y la memoria entre mensajes. La consigna de la E4 dice que no se agrega funcionalidad nueva, así que quedan como límites declarados para la defensa (Clase 8) y para la ficha de riesgos.
- **Interfaz con Streamlit o Gradio y adaptar la demo HTML de la E3:** opcional, para el cierre de la entrega.

## Capabilities

### New Capabilities

- `recorrido-integrado`: el punto de entrada único del sistema. Recibe la consulta del paciente, la extrae una sola vez con el contrato de la E2, la enruta a uno de los cuatro destinos según las intenciones de la Matriz B.4 y devuelve la respuesta, el estado y la traza. Cubre la consigna A.1 y el criterio 5 de coherencia transversal.
- `trazabilidad-interacciones`: el registro persistente de cada interacción, con las versiones de los prompts, la duración, el destino y el resultado, sin datos personales en claro. Cubre la consigna C.1.

### Modified Capabilities

(ninguna: el workflow, el RAG y el agente se usan tal cual, sin cambiar sus requisitos)

## Impact

- **Código nuevo:**
  - `entrega_4/main.py`, que contiene el enrutador, el recorrido, el registro y la consola;
  - `entrega_4/datos/recorrido_demo.json`, con un caso por destino y sus respuestas simuladas;
  - `entrega_4/tests/` y su `conftest.py`;
  - `entrega_4/requirements.txt`, que incluye el de la E3 sin dependencias nuevas.
- **Se reutilizan sin modificar:**
  - `entrega_3/workflow.py`: los pasos 0 a 5, `resolver_intencion`, `resolver_otra`, `pasos_de_respuesta`, las pausas y `imprimir`;
  - `entrega_3/agente.py`: `ejecutar`, `ModeloConPausa` e `imprimir`;
  - `entrega_3/rag.py`: `crear_modelo` y `ocultar_org`;
  - `entrega_2/clinica/`.
- **`.gitignore`:** el registro vivo (`entrega_4/registro/`) no se sube. Las corridas que sirvan de evidencia se copian a `entrega_4/evidencia/` en el cambio de la matriz.
- **`README.md`:** fila de la Entrega 4 y comandos de `main.py`.
- **Costo de API:** una consulta al workflow hace 2 llamadas, una al RAG 2 y una al agente entre 3 y 5 (la extracción más las del agente). Con 20 s de pausa, el recorrido de demostración tarda unos 4 minutos.
