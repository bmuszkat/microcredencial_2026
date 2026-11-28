# Proposal

## Why

Las tres partes de la Entrega 3 están documentadas en `informe.md` y en archivos de evidencia de texto, pero para verlas hay que leer cientos de líneas de trazas. Una página visual muestra en un minuto lo que hace el sistema: el workflow que se detiene en un punto de control, el RAG que deja de inventar y el agente que elige herramientas y frena antes de modificar la agenda. También sirve para mostrarlo en vivo en la clase y en la defensa del TFA (Clase 8).

## What Changes

- **Página `entrega_3/demo/index.html`**, autocontenida (se abre con doble clic, sin internet ni dependencias), con modo claro y oscuro, adaptable al celular, y los colores del diagrama del informe (azul LLM, naranja control en código, verde sensores, rojo detenido). Secciones:
  - **Hilo conductor:** Entrega 2 → workflow → RAG → agente, con los resultados reales de cada corrida (9/9, 12/12, 5/5, 6/6).
  - **Agente:** reproductor animado de las trazas reales de los 6 casos del lote, con el DNI reemplazado por `[DNI]`, cada herramienta y su resultado, el actuador interceptado bien destacado y el diagrama del grafo resaltando el nodo activo.
  - **RAG:** las 5 preguntas de B.3 lado a lado, sin grounding y con RAG, incluida la que está fuera del corpus.
  - **Workflow:** los 12 casos con su estado y la traza paso a paso de cada uno.
- **Generador `entrega_3/demo/generar.py`:** lee las evidencias reales y arma `index.html` a partir de una plantilla. Ningún dato de las corridas se escribe a mano: si el formato de una evidencia no es el esperado, falla en lugar de inventar.
- **Modo local `entrega_3/demo/servidor.py`:** sirve la página en `localhost` y suma un cuadro de consulta libre que corre el agente real con la key del `.env`. La key nunca llega al navegador. Sin servidor o sin key, la página funciona igual con las trazas grabadas.
- **README:** comandos de la demo.

## Capabilities

### New Capabilities
- `demo-entrega`: la página que muestra las corridas reales de la Entrega 3 y el modo local que corre el agente con una consulta libre. Cubre la presentación de A.2/A.3 (workflow y su falla controlada), B.3 (comparación antes/después) y C.3/C.4 (agente, control de riesgo y traza) de la consigna, sin cambiar ninguna de esas partes.

### Modified Capabilities
<!-- Ninguna: el workflow, el RAG y el agente no cambian. -->

## Impact

- Código nuevo en `entrega_3/demo/` (plantilla, generador, página generada y servidor) y tests sin API en `entrega_3/tests/`.
- Sin dependencias nuevas: el servidor usa `http.server` de la biblioteca estándar y la página no carga nada de internet.
- No se modifican `workflow.py`, `rag.py` ni `agente.py`: la demo los usa tal como están.
- **Fuera de alcance:**
  - Publicar la página en internet con llamadas reales (expondría la key; el repo es público).
  - Correr el workflow o el RAG en vivo desde la página: el modo local solo corre el agente, que ya integra el RAG como herramienta.
  - Historial de conversación o confirmación del paciente: quedan para la Entrega 4.
