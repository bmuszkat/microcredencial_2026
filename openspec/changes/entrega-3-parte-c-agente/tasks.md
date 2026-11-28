# Tasks

## 1. Dependencia

- [x] 1.1 Sumar `langgraph>=1.0` a `entrega_3/requirements.txt` (con un comentario de para qué se usa) y verificar con `pip install -r entrega_3/requirements.txt` en el `.venv` y `python -c "import langgraph"`

## 2. Herramientas

- [x] 2.1 En `entrega_3/agente.py`, implementar `crear_herramientas(dni, datos, rag)` con `consultar_agenda` (sensor, design D3 y D4): conversión de fechas, turnos libres (hasta 3), identificación del turno mencionado (exactamente uno), cargo con `reglas.calcular_cargo` y los motivos falta de DNI, DNI no registrado, no coincide y varios posibles, sin listar turnos no mencionados. Agregar `entrega_3/tests/test_agente.py` con un test por escenario de la spec (turno identificado con cargo, turno a menos de 24 h, disponibilidad sin DNI, falta de DNI, DNI fuera del padrón, turno que no coincide sin revelar el registrado, varios turnos) y uno que confirme que ninguna herramienta recibe un parámetro `dni`. Verificar con `pytest entrega_3`
- [x] 2.2 Agregar `buscar_informacion_clinica` (sensor, sobre un respondedor del RAG inyectable) y `reprogramar_turno` (actuador que lanza un error si se ejecuta), con sus docstrings y su tipo declarado. Tests: respuesta del RAG respondida, sin información y no verificada (con un RAG falso), docstrings no vacíos con el caso de uso, y que llamar al actuador directamente lanza el error. Verificar con `pytest`

## 3. Grafo

- [x] 3.1 Escribir `prompts/agente_v1.txt` (design D5) e implementar el grafo (design D1, D2 y D6): estado, nodo `modelo` con pausa y contador, arista condicional `control_de_riesgo`, `ToolNode` solo con los sensores, `interceptar`, `limite` y manejo de error del modelo. Tests con un modelo falso: respuesta sin herramientas, un sensor y después respuesta, actuador interceptado sin ejecutarse, actuador junto con un sensor (no se ejecuta ninguno), modelo que pide herramientas siempre → `limite_iteraciones`, error del modelo → `error_llm`. Verificar con `pytest`
- [x] 3.2 Implementar la anonimización antes del grafo, el guardrail de la respuesta final y el resultado con su traza (design D3, D7 y D8). Tests: ningún mensaje al modelo contiene el DNI, dos DNI → `PENDIENTE` sin llamar al modelo, cargo inventado → `respuesta_no_verificada`, respuesta respaldada → `COMPLETADO`, falta de DNI → `PENDIENTE`, DNI no registrado → `REVISION_HUMANA`, y la traza en orden con la llamada interceptada. Verificar con `pytest`

## 4. Lote de casos (antes de cualquier corrida real)

- [ ] 4.1 Escribir `datos/lote_agente.json` con los 6 casos de design D9 (mensaje, estados aceptables, motivo, herramientas requeridas, herramientas que no pueden ejecutarse, textos requeridos y respuestas simuladas) y un test de estructura y de que cada caso pase en simulación. Verificar con `pytest` y **con tu revisión antes del commit**. Este commit tiene que quedar antes de la primera corrida real

## 5. Consola y corrida real

- [ ] 5.1 Agregar el punto de entrada por consola (design D10): lote completo, consulta suelta, `--simulacion`, pausa configurable, impresión de la traza y verificación de lo esperado. Verificar con `python entrega_3/agente.py --simulacion` y un test de la consola
- [ ] 5.2 Correr `python entrega_3/agente.py` contra Groq y guardar la salida en `entrega_3/evidencia/agente_groq_<fecha>.txt`. Verificar que estén los 6 casos con su traza y registrar cuáles dieron lo esperado y cuáles no, sin modificar el lote

## 6. Documentación

- [ ] 6.1 Escribir en `entrega_3/informe.md` la Parte C: C.1 (tabla de herramientas con tipo, argumentos y docstring), C.2 (estado, nodos, condición de fin y control de riesgo), C.3 (diagrama Mermaid del agente, artefacto del Hito 2) y C.4 (traza real del test de validación y resultados del lote, con desvíos si los hubo), más la relación con el workflow y las limitaciones. Verificar que cada traza y estado coincida con la evidencia
- [ ] 6.2 Actualizar el `README.md`: fila de la Entrega 3 y comandos del agente. Verificar que los comandos corren tal cual desde la raíz

## 7. Verificación final

- [ ] 7.1 Correr la suite completa (`python -m pytest` en el `.venv`), `python entrega_3/agente.py --simulacion`, buscar keys en el historial (`gsk_`, `sk-`, `AIza`, `sk-ant-`, `org_`) y `openspec validate entrega-3-parte-c-agente --strict`

## Workflow follow-up

- Revisión del usuario y push.
- Archivar el cambio con `/opsx:archive` para sumar la spec `agente-clinica` a las vigentes.
