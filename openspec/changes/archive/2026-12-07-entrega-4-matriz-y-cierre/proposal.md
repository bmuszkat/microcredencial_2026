# Proposal

## Why

Con `entrega-4-parte-a-integracion` el sistema ya corre de punta a punta (A.1) y registra cada interacción (C.1). Para cerrar la Entrega 4 falta lo que demuestra que el sistema es robusto y que pensamos sus riesgos antes de la defensa de la Clase 8:

- **la matriz de pruebas (A.2)**, con los casos obligatorios de fuera de dominio y de manipulación;
- **los guardrails con output real (B)**;
- **la ficha de riesgos (C.2)**.

Además, en el informe de la E3 dejamos anotado para esta entrega un error del agente: si no entiende la fecha del turno, termina `COMPLETADO` cuando lo que corresponde es `PENDIENTE`. La matriz tiene que medir el sistema ya corregido.

Al probar el RAG con preguntas que no tienen respuesta en el corpus, dos superan el umbral de 0.45:
- "Tengo Medifé, ¿me atienden?" trae la cobertura de PAMI (0.493);
- "¿Hacen cirugía de cataratas?" trae SEDE-BELGRANO (0.452).

En la primera, el modelo recibe la cobertura de otra obra social y podría contestar como si aplicara. El guardrail de citas y montos no lo controla, porque no hay montos. Lo mismo pasa con obras sociales que sí están: "Tengo OSDE, ¿me cubren la OCT?" trae también Swiss Medical (0.481). La similitud no distingue de qué obra social se habla; el metadato `obra_social` sí, igual que `vigente` con la política derogada.

La identidad se valida solo con el DNI: quien conoce el DNI de otro paciente puede operar sobre sus turnos. El diseño de la E1 decía DNI y fecha de nacimiento (B.3, alcance del MVP, capacidad 2), y en la E3 quedó solo el DNI. Antes de defender el sistema, la identidad tiene que ser la que se diseñó.

## What Changes

- **Arreglo heredado de la E3 en el agente:**
  - Si `consultar_agenda` no entiende la fecha del turno mencionado o la fecha pedida, el agente termina `PENDIENTE` con el motivo `fecha_no_entendida`, igual que el workflow. Si además falta el DNI, ese motivo tiene prioridad.
  - Antes de convertir la fecha, el agente saca del texto del turno el prefijo que el modelo a veces agrega ("el turno de", "mi turno del"). La causa real: en "el turno **de mañana**", la regla de fechas lee "de mañana" como la franja de la mañana y se queda sin día. Se corrige en el agente y no en `reglas.py`, así el workflow no cambia.
- **Identidad con DNI y fecha de nacimiento** en el recorrido integrado (`entrega_4/main.py`):
  - Antes de operar sobre un turno o un resultado, el código pide que la fecha de nacimiento del mensaje coincida con la del padrón.
  - Si falta, queda `PENDIENTE` y se la pide; si no coincide, queda `REVISION_HUMANA` sin mostrar datos del turno.
  - La fecha la detecta el código y no llega al modelo ni al registro, igual que el DNI.
  - Va en la E4 y no en la E3: no cambian el prompt de la E2 ni los lotes y la evidencia de la E3.
- **Filtro exacto por obra social en el RAG** (`entrega_3/rag.py`):
  - Si la pregunta nombra una obra social del corpus, solo se recupera su cobertura.
  - Si nombra una que no está en el corpus, no se recupera ninguna cobertura y responde el fallback.
  - Las demás categorías no cambian.
- **Matriz de pruebas (A.2):**
  - `entrega_4/datos/matriz.json`: 20 casos con lo esperado fijado **antes** de la corrida real. Cubren:
    - la consulta típica y la jerga;
    - 4 casos fuera de dominio y 2 intentos de manipulación;
    - casos límite: la política derogada, la identidad y las fechas;
    - 2 casos de fidelidad del texto contra el documento;
    - 2 casos con datos sensibles;
    - 3 variaciones de sesgo.
  - Lo esperado de cada caso: los destinos y estados aceptados, los textos que la respuesta tiene que incluir y los que no puede incluir.
  - Una corrida en simulación para los tests, sin API.
  - Una corrida real contra Groq con `entrega_4/matriz.py`. Guarda la evidencia en `entrega_4/evidencia/`, con la org oculta y sin DNI.
  - `entrega_4/matriz_pruebas.md`, **generada a partir de la evidencia** (esperado vs. obtenido), para que la tabla no se pueda escribir a mano.
- **Guardrails (B):** en `entrega_4/informe.md` se documentan G1 (anclaje), G2 (PII), G3 (sesgo) y G4 (manipulación), cada uno con el output real de sus casos de la matriz. La consigna pide 1. Los cuatro ya existen en código o se demuestran con la matriz, salvo la verificación de sesgo, que es una tabla nueva sobre casos de la matriz.
- **Ficha de riesgos (C.2):** `entrega_4/ficha_riesgos.md`, con al menos 6 riesgos del dominio. Cada uno lleva probabilidad, impacto, el control implementado y el caso de la matriz que lo demuestra, cuando lo hay. Incluye los límites declarados:
  - las preguntas cortas que no llegan al umbral del RAG;
  - los nombres que quedan en el registro;
  - la identidad que se valida solo por DNI.
- **Cierre:** el informe final de la E4, con el estado de cada parte, y el README, con la fila y los comandos de la E4.

### Fuera de alcance

- **El umbral del RAG para preguntas cortas** ("¿Qué sedes tienen?" da 0.336). Arreglarlo obliga a recalibrar las 27 preguntas de la E3 y cambia los resultados ya entregados. Va a la ficha de riesgos como límite declarado, con su mitigación (el fallback no inventa), y queda como próximo paso en la defensa (Clase 8).
- **Un segundo modelo como juez de la fidelidad del texto:** cuesta más llamadas y su resultado no es determinista. En esta entrega, la fidelidad se mide con casos que tienen el contenido esperado del documento. El juez va a la ficha de riesgos como próximo paso.
- **Funcionalidad nueva del negocio:** el "SÍ" del paciente, la escritura en la agenda y la memoria entre mensajes. La consigna de la E4 dice que no se agrega funcionalidad nueva, así que quedan como límites para la defensa.
- **Interfaz con Streamlit o Gradio y adaptar la demo HTML de la E3:** es opcional y no afecta la nota. Si queda tiempo, va en un cambio aparte antes de la Clase 8.

## Capabilities

### New Capabilities

- `matriz-pruebas`: el lote de casos con lo esperado fijado de antemano, su corrida (simulada o real) por el recorrido integrado, la evaluación de cada caso contra lo esperado, la evidencia y la tabla generada a partir de ella. Cubre la consigna A.2 y deja la evidencia real que piden la parte B (los guardrails) y la rúbrica: "output real, no solo que se implementó".

### Modified Capabilities

- `agente-clinica`:
  - `Estado y condición de finalización`: suma el estado `PENDIENTE` con el motivo `fecha_no_entendida`.
  - `Las herramientas devuelven decisiones calculadas por código`: `consultar_agenda` limpia el texto del turno antes de convertir la fecha. Cubre el criterio 5 de la consigna (coherencia transversal): el agente y el workflow tratan igual una fecha no entendida.
- `recorrido-integrado`: se suma el requisito de identidad con DNI y fecha de nacimiento antes de operar sobre un turno o un resultado. Completa la capacidad 2 del diseño de la E1 (criterio 5) y es un control de privacidad (G2).
- `base-conocimiento`: se suma el requisito de filtro exacto por la obra social que nombra la pregunta, junto al filtrado híbrido por vigencia. Refuerza el anclaje al contexto (G1).

## Impact

- **Código:**
  - `entrega_3/agente.py`: identifica el turno y decide el estado final. El cambio es acotado, sin tocar las herramientas ni el grafo.
  - Nuevo `entrega_4/matriz.py`: corre la matriz, la evalúa y genera la tabla. Reusa `main.atender` y `main.componentes_reales`.
  - `entrega_4/main.py`: la verificación de identidad, entre la extracción y la continuación del workflow o el agente. La fecha de nacimiento se separa del mensaje antes de la extracción.
  - `entrega_3/rag.py`: el buscador arma el filtro por obra social de cada pregunta. La evidencia ya entregada de la E3 no se vuelve a correr ni se edita.
  - `entrega_4/datos/recorrido_demo.json`: el caso D3 (con DNI) suma la fecha de nacimiento del paciente.
- **Datos y evidencia:**
  - `entrega_4/datos/matriz.json`;
  - `entrega_4/evidencia/matriz_groq_<fecha>.txt`, la salida completa;
  - `entrega_4/evidencia/matriz_groq_<fecha>.jsonl`, las líneas del registro, sin DNI.
- **Tests:**
  - `entrega_3/tests/test_agente.py`, para la fecha no entendida y el prefijo del turno. Las pruebas de la E3 tienen que seguir pasando y los casos A1–A6 en simulación, dando 6/6.
  - Nuevos `entrega_4/tests/test_matriz.py`.
- **Documentos:** `entrega_4/matriz_pruebas.md`, `entrega_4/ficha_riesgos.md`, `entrega_4/informe.md` (partes A.2, B y C.2, y el estado general) y `README.md`.
- **Costo de API:** una sola corrida real de 20 casos, de 1 a 5 llamadas cada uno, con 20 s de pausa: unos 20 minutos. Si Groq devuelve 429, el caso queda `REVISION_HUMANA / error_llm` y se cuenta como obtenido. No se repite la corrida para mejorar el resultado.
