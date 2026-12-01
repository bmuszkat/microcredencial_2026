# Tasks

## 1. Carpeta de la Entrega 4

- [ ] 1.1 Crear la base de `entrega_4/`:
  - `requirements.txt` con `-r ../entrega_3/requirements.txt`, sin dependencias nuevas;
  - `tests/conftest.py`, que agrega `entrega_2/`, `entrega_3/` y `entrega_4/` al path;
  - `main.py` con el docstring del recorrido y los imports de la E2 y la E3;
  - la línea de `entrega_4/registro/` en el `.gitignore`.

  Verificar con `python -c "import sys; sys.path[:0]=['entrega_4']; import main"` en el `.venv` y con `python -m pytest entrega_4` (0 tests, sin errores de import).

## 2. Enrutador

- [ ] 2.1 Implementar en `entrega_4/main.py` la regla del enrutador (design D2): la función que recibe las intenciones validadas y el texto anonimizado y devuelve el destino y la regla aplicada, con la expresión regular del cargo. Agregar `entrega_4/tests/test_enrutador.py` con:
  - un test por fila de D2;
  - los tres escenarios del agente de la spec `recorrido-integrado`;
  - los bordes de la regex: con y sin tildes, "cuánto sale", "tiene costo" y un mensaje sin pregunta por el cargo.

  Verificar con `python -m pytest entrega_4`.

## 3. Recorrido integrado

- [ ] 3.1 Implementar el recorrido (design D1, D3 y D5) con los pasos públicos de `entrega_3/workflow.py` y `agente.ejecutar`, sin modificar `entrega_3/`:
  - `procesar_consulta(...)` devuelve un `ResultadoRecorrido`;
  - los pasos 0 a 3 una sola vez, el enrutador, y la continuación del workflow o el agente;
  - las versiones de los prompts según el destino.

  Tests:
  - la equivalencia con `workflow.procesar()` en los 12 casos de `lote_workflow.json` en simulación;
  - una sola llamada de extracción por consulta;
  - ningún texto enviado a un modelo contiene el DNI;
  - los puntos de control de los pasos 0 a 2 no llaman al RAG ni al agente;
  - la falla de la API en el agente da `REVISION_HUMANA`.

  Verificar con `python -m pytest entrega_4` y con que `python -m pytest entrega_3` siga en verde.
- [ ] 3.2 Implementar el agente no disponible (design D4): con un proveedor que no es Groq ni OpenAI, el destino `agente` se resuelve por el workflow con `agente_no_disponible`. Test con el proveedor simulado. Verificar con `python -m pytest entrega_4`.

## 4. Trazabilidad

- [ ] 4.1 Implementar el registro `.jsonl` (design D6 y spec `trazabilidad-interacciones`): una línea por consulta con todos los campos, la consulta anonimizada, el DNI reemplazado si aparece en la respuesta, `ocultar_org`, el archivo configurable y la línea escrita también ante una falla. Agregar `entrega_4/tests/test_registro.py` con un test por escenario de la spec. Verificar con `python -m pytest entrega_4`.

## 5. Consola y recorrido de demostración

- [ ] 5.1 Escribir `entrega_4/datos/recorrido_demo.json` con los 5 casos de design D8. Cada caso lleva el mensaje, el destino y el estado esperados y las respuestas simuladas, tomadas de las evidencias y lotes de la E3. Agregar un test de estructura. Verificar con `python -m pytest entrega_4` y **con tu revisión antes del commit**.
- [ ] 5.2 Implementar la consola (design D7):
  - el recorrido de demostración, que compara cada caso con lo esperado y registra `correcto` o `incorrecto`;
  - la consulta suelta;
  - `--interactivo`, `--simulacion`, `--pausa` y `--registro`;
  - la impresión del destino, la traza, el estado y la respuesta;
  - sin key, el aviso para la consulta suelta.

  Tests:
  - el recorrido de demostración en simulación da 5/5;
  - el modo interactivo con una entrada simulada;
  - la consulta suelta sin key sale con código 1 y sin traceback.

  Verificar con `python entrega_4/main.py --simulacion`.
- [ ] 5.3 Correr `python entrega_4/main.py` contra Groq (≈4 min) y revisar que los 5 casos den el destino y el estado esperados y que el registro tenga 5 líneas sin DNI. Esta corrida es de verificación, no de evidencia: la salida no se commitea, porque la evidencia de la entrega es la corrida de la matriz del siguiente cambio. Anotar en el PR o en el chat los desvíos que haya, sin tocar el recorrido de demostración.

## 6. Documentación

- [ ] 6.1 Escribir el esqueleto de `entrega_4/informe.md`:
  - el empaquetado elegido (un script por consola) y por qué;
  - el diagrama Mermaid del recorrido con los 4 destinos y el registro;
  - la tabla de la regla del enrutador;
  - la sección C.1, con el formato del registro y un ejemplo de línea con `[DNI]`;
  - las secciones A.2, B y C.2 marcadas como pendientes.

  Verificar que el diagrama y la tabla coincidan con el código.
- [ ] 6.2 Actualizar el `README.md`: la fila de la Entrega 4, la sección "Cómo correrlo (Entrega 4)" con los comandos de D7 y la estructura del repo con `entrega_4/`. Verificar que los comandos corren tal cual desde la raíz.

## 7. Verificación final

- [ ] 7.1 Correr la suite completa (`python -m pytest` en el `.venv`) y `python entrega_4/main.py --simulacion`. Confirmar con `git diff --stat 4de88e6 -- entrega_1 entrega_2 entrega_3` (el último commit antes de este cambio) que no cambió nada de las entregas anteriores. Buscar keys en el historial (`gsk_`, `sk-`, `AIza`, `sk-ant-`, `org_`) y correr `openspec validate entrega-4-parte-a-integracion --strict`.

## Workflow follow-up

- Revisión del usuario y push. Avisarle a Brian M. que `main.py` ya está, porque en el reparto era su tarea.
- Archivar el cambio con `/opsx:archive` para sumar las specs `recorrido-integrado` y `trazabilidad-interacciones` a las vigentes.
- Siguiente cambio: `entrega-4-parte-a-matriz` (A.2: los casos con lo esperado antes de correr, la corrida real, `matriz_pruebas.md` y la evidencia de los guardrails).
