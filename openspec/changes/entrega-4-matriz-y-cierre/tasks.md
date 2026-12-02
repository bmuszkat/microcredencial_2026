# Tasks

## 1. Arreglo heredado del agente (E3)

- [x] 1.1 Fecha no entendida en `entrega_3/agente.py` (design D1):
  - el aviso `FECHA_NO_ENTENDIDA` en `identificar_turno` y `turnos_libres_para`;
  - en `nodo_verificar`, el estado `PENDIENTE / fecha_no_entendida` después de `falta_dni`;
  - en `ejecutar`, usar la respuesta del modelo también en ese caso.

  Tests en `entrega_3/tests/test_agente.py` con los dos escenarios nuevos de "Estado y condición de finalización".

  Verificar con `python -m pytest entrega_3 entrega_4` y con `python entrega_3/agente.py --simulacion` (6/6).
- [ ] 1.2 Prefijo del turno mencionado en `identificar_turno` (design D1). Test con el escenario "Turno mencionado con la frase entera": Marta, "el turno de mañana con el Dr. Ruiz" → turno T-002 y $12.000. Agregar también:
  - un test de que "el turno del jueves a las 15" sigue identificando T-001;
  - un test de que "el viernes de mañana" como fecha deseada no cambia.

  Verificar con `python -m pytest entrega_3 entrega_4`. En el informe de la E3, anotar en la limitación de la fecha que se resolvió en la E4, con el link.

## 2. Lote de la matriz

- [ ] 2.1 Escribir `entrega_4/datos/matriz.json` con los 14 casos de design D4: el mensaje, lo esperado y el porqué, copiados tal cual de la tabla. Las respuestas simuladas tienen que ser coherentes con los datos (horarios y montos reales). Verificar con un test de estructura en `entrega_4/tests/test_matriz.py`:
  - los tipos obligatorios están presentes;
  - los ids son únicos;
  - cada caso tiene destinos y estados aceptados;
  - los DNI de los mensajes son los del padrón, salvo los casos que prueban un DNI ajeno.

  Hacer **tu revisión antes del commit**: lo esperado queda fijado acá.

## 3. Corrida y evaluación de la matriz

- [ ] 3.1 Implementar `entrega_4/matriz.py` (design D3) con `cargar_matriz`, `evaluar_caso`, `correr` y la consola (`--simulacion`, `--pausa`). Tests con un escenario por requisito de la spec `matriz-pruebas`:
  - un caso mal formado;
  - un texto prohibido;
  - el DNI con y sin puntos;
  - la simulación da 14/14 sin red;
  - un caso incorrecto no corta la corrida;
  - la org oculta en la salida.

  Verificar con `python -m pytest entrega_4` y `python entrega_4/matriz.py --simulacion`.
- [ ] 3.2 Implementar `generar_tabla` y `--tabla EVIDENCIA.jsonl` (design D3 y D5): la tabla de la consigna (#, consulta, tipo, esperado, obtenido, ¿correcto?) más el total. Tests:
  - la evidencia incompleta falla nombrando los casos que faltan;
  - generar dos veces da lo mismo.

  Verificar con `python -m pytest entrega_4`.

## 4. Corrida real y evidencia

- [ ] 4.1 Correr `python entrega_4/matriz.py` contra Groq (unos 15 minutos), sin cambiar nada de lo esperado. Guardar `entrega_4/evidencia/matriz_groq_<fecha>.txt` y `.jsonl`, y generar `entrega_4/matriz_pruebas.md`. Sumar el test de que la tabla del repo coincide con la evidencia.

  Antes del commit, verificar:
  - que no haya `gsk_`, `sk-`, `AIza`, `sk-ant-`, `org_` sin ocultar ni DNI en los archivos;
  - que `python -m pytest entrega_3 entrega_4` siga pasando;
  - mostrar el resultado n/14 en el chat **antes** de escribir el análisis.

## 5. Documentación de la entrega

- [ ] 5.1 Escribir en `entrega_4/informe.md` las secciones A.2 y B (design D6):
  - el resultado de la matriz con el link a la tabla y a la evidencia, y el análisis de cada caso `incorrecto`;
  - los guardrails G1, G2, G3 y G4, cada uno con dónde está implementado y el output real de sus casos, copiado de la evidencia;
  - la tabla de sesgo de G3, con las 4 variantes una al lado de la otra.

  Verificar que cada cita de output exista textual en `entrega_4/evidencia/`.
- [ ] 5.2 Escribir `entrega_4/ficha_riesgos.md` (design D7):
  - los 8 riesgos, cada uno con probabilidad, impacto, control y caso de la matriz;
  - los dos límites declarados;
  - la respuesta preparada para "¿cuál es el riesgo más importante?".
  
  Verificar que cada caso citado exista en la matriz y que la probabilidad y el impacto usen el criterio de la Matriz B.4 de la E1.
- [ ] 5.3 Actualizar el estado general en `entrega_4/informe.md` (tabla de partes, límites y próximos pasos para la Clase 8) y el `README.md` (fila de la E4, comandos de `matriz.py` y estructura). Verificar que los comandos del README corran como están escritos (`--simulacion`) y que el total de pruebas citado coincida con `pytest`.

## 6. Verificación final

- [ ] 6.1 Hacer la integración completa:
  - `python -m pytest entrega_2 entrega_3 entrega_4`;
  - `python entrega_4/main.py --simulacion` (5/5);
  - `python entrega_4/matriz.py --simulacion` (14/14);
  - un clon limpio sin `.env` corre la simulación;
  - un barrido de secretos en el historial;
  - `openspec validate --all`.

## Workflow follow-up

- Archivar el cambio y sincronizar las specs `matriz-pruebas` y `agente-clinica`.
- Actualizar el doc compartido "Entrega 4 — contexto y plan" con el estado final.
