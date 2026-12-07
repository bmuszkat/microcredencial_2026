# Tasks

## 1. Datos de la presentación

- [x] 1.1 Crear `entrega_4/presentacion/generar.py` con los parsers de design D3:
  - `parsear_trazas` del `.txt` de la matriz;
  - `filas_de_la_matriz`, con `matriz.evaluar_caso`;
  - `parsear_ficha`;
  - `armar_datos`, que incluye los resultados de las entregas anteriores con `armar_datos()` de la demo de la E3.

  Tests en `entrega_4/tests/test_presentacion.py`:
  - las trazas reales dan 20 casos y 19/20;
  - el total coincide con `matriz_pruebas.md`;
  - un bloque faltante, un total que no coincide y una ficha sin R10 fallan nombrando el archivo;
  - los tres casos de la demo (M09, M16, M08) tienen pasos, estado y respuesta.

  Verificar con `python -m pytest entrega_4`.

## 2. La página

- [x] 2.1 Escribir `entrega_4/presentacion/plantilla.html` (design D2, D4 y D6):
  - las 11 diapositivas por bloque;
  - la navegación con teclado y botones;
  - el reloj de 15 minutos;
  - el reproductor de casos grabados;
  - la matriz filtrable;
  - la ficha;
  - el tema claro y oscuro;
  - todo con `textContent`.

  Escribir también `armar_pagina` y `escribir_pagina`, y generar `index.html`.

  Tests:
  - la página está al día;
  - no tiene orígenes externos (`http`, `//`, fuentes o scripts de afuera);
  - no tiene keys, DNI ni fechas de nacimiento;
  - el JSON embebido no rompe el `<script>`.

  Verificar con capturas de Edge headless en 1280×720 y 1920×1080, en claro y oscuro, y **revisión del grupo** antes del commit.

## 3. Modo en vivo

- [x] 3.1 Escribir `entrega_4/presentacion/servidor.py` (design D5) y conectar el cuadro en vivo de la diapositiva 5 con `/api/estado` y `/api/consulta`. Tests con un `atender` simulado:
  - la respuesta tiene destino, regla, estado, respuesta, prompts y pasos;
  - se ocultan una key falsa, el id de organización, el DNI y la fecha de nacimiento;
  - los rechazos 403, 415, 413, 400 y 503;
  - el servidor escucha en `127.0.0.1`.

  Verificar con `python -m pytest entrega_4` y levantando el servidor con la key para una consulta real con un paciente ficticio, mirada en la página.

## 4. Documentación

- [x] 4.1 Sumar al `README.md` (fila de la E4, comandos y estructura) y a `entrega_4/informe.md` (el recuadro "Para la defensa") cómo abrir la presentación con doble clic y cómo levantar el modo en vivo. Verificar que los comandos corran como están escritos.

## 5. Verificación final

- [ ] 5.1 Hacer la integración completa:
  - `python -m pytest entrega_2 entrega_3 entrega_4`;
  - `python entrega_4/presentacion/generar.py` no cambia `index.html`;
  - un clon limpio sin `.env` abre la página y el servidor avisa que no hay modo en vivo;
  - un barrido de secretos;
  - `openspec validate --all`.

## Workflow follow-up

- Archivar el cambio y sincronizar la spec `presentacion-defensa`.
