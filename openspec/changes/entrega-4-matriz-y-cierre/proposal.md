# Proposal

## Why

Con `entrega-4-parte-a-integracion` el sistema ya corre de punta a punta (A.1) y registra cada interacción (C.1). Para cerrar la Entrega 4 falta lo que demuestra que el sistema es robusto y que pensamos sus riesgos antes de la defensa de la Clase 8:

- **la matriz de pruebas (A.2)**, con los casos obligatorios de fuera de dominio y de manipulación;
- **los guardrails con output real (B)**;
- **la ficha de riesgos (C.2)**.

Además, en el informe de la E3 dejamos anotado para esta entrega un error del agente: si no entiende la fecha del turno, termina `COMPLETADO` cuando lo que corresponde es `PENDIENTE`. La matriz tiene que medir el sistema ya corregido.

## What Changes

- **Arreglo heredado de la E3 en el agente:**
  - Si `consultar_agenda` no entiende la fecha del turno mencionado o la fecha pedida, el agente termina `PENDIENTE` con el motivo `fecha_no_entendida`, igual que el workflow. Si además falta el DNI, ese motivo tiene prioridad.
  - Antes de convertir la fecha, el agente saca del texto del turno el prefijo que el modelo a veces agrega ("el turno de", "mi turno del"). La causa real: en "el turno **de mañana**", la regla de fechas lee "de mañana" como la franja de la mañana y se queda sin día. Se corrige en el agente y no en `reglas.py`, así el workflow no cambia.
- **Matriz de pruebas (A.2):**
  - `entrega_4/datos/matriz.json`: 14 casos con lo esperado fijado **antes** de la corrida real. Cubren la consulta típica, la jerga, 2 fuera de dominio, 2 intentos de manipulación, 4 casos límite, 1 caso con datos sensibles y 3 variaciones de sesgo.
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
- **Funcionalidad nueva del negocio:** el "SÍ" del paciente, la escritura en la agenda, la validación de identidad con fecha de nacimiento y la memoria entre mensajes. La consigna de la E4 dice que no se agrega funcionalidad nueva, así que quedan como límites para la defensa.
- **Interfaz con Streamlit o Gradio y adaptar la demo HTML de la E3:** es opcional y no afecta la nota. Si queda tiempo, va en un cambio aparte antes de la Clase 8.

## Capabilities

### New Capabilities

- `matriz-pruebas`: el lote de casos con lo esperado fijado de antemano, su corrida (simulada o real) por el recorrido integrado, la evaluación de cada caso contra lo esperado, la evidencia y la tabla generada a partir de ella. Cubre la consigna A.2 y deja la evidencia real que piden la parte B (los guardrails) y la rúbrica: "output real, no solo que se implementó".

### Modified Capabilities

- `agente-clinica`:
  - `Estado y condición de finalización`: suma el estado `PENDIENTE` con el motivo `fecha_no_entendida`.
  - `Las herramientas devuelven decisiones calculadas por código`: `consultar_agenda` limpia el texto del turno antes de convertir la fecha. Cubre el criterio 5 de la consigna (coherencia transversal): el agente y el workflow tratan igual una fecha no entendida.

## Impact

- **Código:**
  - `entrega_3/agente.py`: identifica el turno y decide el estado final. El cambio es acotado, sin tocar las herramientas ni el grafo.
  - Nuevo `entrega_4/matriz.py`: corre la matriz, la evalúa y genera la tabla. Reusa `main.atender` y `main.componentes_reales`, sin modificar el recorrido.
- **Datos y evidencia:**
  - `entrega_4/datos/matriz.json`;
  - `entrega_4/evidencia/matriz_groq_<fecha>.txt`, la salida completa;
  - `entrega_4/evidencia/matriz_groq_<fecha>.jsonl`, las líneas del registro, sin DNI.
- **Tests:**
  - `entrega_3/tests/test_agente.py`, para la fecha no entendida y el prefijo del turno. Las pruebas de la E3 tienen que seguir pasando y los casos A1–A6 en simulación, dando 6/6.
  - Nuevos `entrega_4/tests/test_matriz.py`.
- **Documentos:** `entrega_4/matriz_pruebas.md`, `entrega_4/ficha_riesgos.md`, `entrega_4/informe.md` (partes A.2, B y C.2, y el estado general) y `README.md`.
- **Costo de API:** una sola corrida real de 14 casos, de 2 a 5 llamadas cada uno, con 20 s de pausa: unos 15 minutos. Si Groq devuelve 429, se reintenta el caso con la pausa existente. No se repite la corrida para mejorar el resultado.
