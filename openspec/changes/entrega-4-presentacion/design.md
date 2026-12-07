# Design

## Context

- **La demo de la E3** (`entrega_3/demo/`) ya resolvió el patrón:
  - una plantilla con un marcador donde va el JSON de datos (`<script type="application/json">`, con `</` escapado);
  - un generador con parsers estrictos que fallan con el archivo y la línea;
  - una página construida con `textContent` (sin `innerHTML`);
  - un servidor stdlib en `127.0.0.1` con controles de host, tipo de contenido y tamaño, y con la limpieza de keys y org.
- **La evidencia de la E4:**
  - `entrega_4/evidencia/matriz_groq_2026-12-07.jsonl`: 20 líneas de registro;
  - `entrega_4/evidencia/matriz_groq_2026-12-07.txt`: bloques `── Mxx · tipo · G ──` con la consulta, el destino, los pasos `✔/✘ n 📏|🤖|🔎`, el estado, la respuesta, los prompts y el veredicto, más el total;
  - `entrega_4/ficha_riesgos.md`: la tabla de 10 riesgos;
  - `entrega_4/datos/matriz.json`.
- **Los resultados de las entregas anteriores** ya los calcula `entrega_3/demo/generar.armar_datos()` (E2 46/50, workflow 12/12, comparación 5/5, agente 6/6).

## Goals / Non-Goals

**Goals:**
- Que la presentación siga los bloques y tiempos de la defensa, y que cada número salga de un archivo del repo.
- Que la demo tenga dos caminos con la misma vista: el grabado (sin API) y el vivo (servidor local).
- Que no salga ningún dato sensible: ni la key, ni la org, ni el DNI, ni la fecha de nacimiento.

**Non-Goals:**
- Modo presentador con notas, sincronización entre pantallas o exportar a PDF. Si hace falta, se imprime desde el navegador.
- Animaciones complejas o librerías de diapositivas.

## Decisions

### D1 — Estructura de archivos igual a la demo de la E3

`entrega_4/presentacion/` tiene cuatro archivos:
- `plantilla.html`: el CSS, el esqueleto de las diapositivas y el JS;
- `generar.py`: arma los datos y escribe `index.html`, con newline `\n`, idempotente;
- `index.html`: el generado, que se commitea;
- `servidor.py`: el modo en vivo.

Un test exige que `index.html` coincida con lo que genera el código.

*Alternativa descartada:* extender la demo de la E3 con diapositivas de la E4. Mezcla dos entregas en un archivo y cambia una evidencia ya entregada.

### D2 — Las diapositivas, por bloque de la defensa

| Bloque (min) | Diapositivas | Fuente de los datos |
|---|---|---|
| 0–3 Problema y arquitectura | 1 Portada (caso, grupo y el principio "la IA interpreta, la base de datos es la autoridad") · 2 El problema (80–120 mensajes por día, 3–5 min cada uno, y el cargo que inventó un modelo en la E1) · 3 La arquitectura (diagrama SVG del recorrido: identidad → extracción → enrutador → 4 destinos → registro) · 4 El hilo de las entregas con su resultado real | Textos fijos de la plantilla, tomados del informe de la E1 (2); `armar_datos()` de la E3 y el total de la matriz (4) |
| 3–9 Demo | 5 Demo: casos grabados M09, M16 y M08 con un reproductor paso a paso, y el cuadro en vivo cuando hay servidor | Bloques del `.txt` de la matriz; `/api/consulta` |
| 9–12 Robustez | 6 La matriz: los 20 casos, filtrables por tipo, con el total · 7 Los guardrails: G1 a G4, cada uno con su caso y la respuesta real · 8 El caso M06, contado sin esconderlo · 9 La ficha de riesgos: los 10 riesgos con probabilidad, impacto, control y evidencia | `matriz.json` + `.jsonl` evaluados con `matriz.evaluar_caso`; `ficha_riesgos.md` |
| 12–15 Límites y preguntas | 10 Límites y próximos pasos · 11 Gracias y preguntas, con las respuestas preparadas de la ficha | La sección "Límites declarados" y las preguntas de la ficha |

Cada diapositiva lleva su bloque y su franja de tiempo. Un reloj opcional (botón ▶) cuenta los 15 minutos y marca en qué bloque se debería estar.

### D3 — Parsers estrictos

- `parsear_trazas(txt)`: separa los bloques por su encabezado `── Mxx · …`. De cada bloque toma la consulta, el destino, los pasos (con la misma regex `_PASO` de la demo de la E3, más las líneas del agente), el estado, la respuesta y el veredicto. Exige 20 bloques, en el orden del lote, y que el total `Resultado: n/20` coincida con la cuenta de los veredictos. Si algo falla, lanza `EvidenciaInvalida(archivo, línea, problema)`.
- `filas_de_la_matriz()`: vuelve a evaluar cada caso con `matriz.evaluar_caso` desde su línea del `.jsonl`, igual que `generar_tabla`. Así la diapositiva no puede contradecir a `matriz_pruebas.md`; un test compara los dos totales.
- `parsear_ficha(md)`: toma la tabla que empieza con `| # | Riesgo |`, exige las filas R1 a R10 con 6 columnas, y toma las listas de "Límites declarados" y "Preguntas de la defensa".

### D4 — El reproductor y la vista en vivo comparten el formato

Un caso, grabado o en vivo, tiene esta forma: `{consulta, destino, regla, pasos: [{ok, numero, tipo, nombre, detalle}], estado, motivo, respuesta, prompts}`.

- **Grabado:** sale del parser.
- **En vivo:** el servidor arma lo mismo con `main.atender`. Los pasos salen de la traza del workflow (`resultado.detalle["traza"].pasos`) o de la del agente (`ResultadoAgente.traza`). Si el recorrido terminó antes (por ejemplo, en la verificación de identidad), la lista de pasos queda vacía y se ve la regla.

Una sola función de JS dibuja los dos.

### D5 — El servidor: los controles de la E3, más los datos personales

- Escucha en `127.0.0.1:8000` (`--puerto N`).
- `GET /` sirve `index.html`.
- `GET /api/estado` devuelve `{vivo, origen, motivo}`.
- `POST /api/consulta` recibe `{"consulta": "…"}`.
- **Controles de la E3:**
  - 403 si el host no es `localhost` ni `127.0.0.1`;
  - 415 si no es `application/json`;
  - 413 si el pedido supera los 16 KB;
  - 400 si la consulta está vacía, supera los 1000 caracteres o el JSON es inválido;
  - 503 si no hay key;
  - un candado, para una consulta a la vez, por la pausa de Groq.
- **Limpieza de la respuesta:** antes de responder, todo el JSON pasa por:
  - el `limpiar` de la E3: patrones de key, el valor exacto de las `*_API_KEY` del entorno y `org_`;
  - `main.ocultar_dni` con el DNI del mensaje;
  - el reemplazo de la fecha de nacimiento con `main.separar_fecha_nacimiento`.

  El recorrido ya anonimiza; esto es una segunda barrera.
- Los componentes reales se arman una sola vez al arrancar (`main.componentes_reales(pausa)`), con la pausa por defecto de 20 s.
- El registro va al `.jsonl` de siempre (en el `.gitignore`).

*Alternativa descartada:* importar el manejador de la demo de la E3. Está atado al agente solo y a su formato de respuesta. Se reusa la función `limpiar` y se escribe un manejador chico para el recorrido.

### D6 — Visual

- Diapositivas de 16:9 que escalan al ancho de la ventana, con una barra inferior: bloque, minutos, número de diapositiva y botones.
- Los mismos tokens de color que la demo de la E3, con tema claro y oscuro (`prefers-color-scheme` y un botón).
- Los estados usan siempre el mismo código de color: `COMPLETADO` verde, `PENDIENTE…` ámbar, `REVISION_HUMANA` y `DERIVADO` azul (falla segura, no error), `❌` rojo.
- Todo el texto dinámico se arma con `textContent`. Ningún dato entra como HTML.

## Risks / Trade-offs

- **[El proyector de la clase tiene otra resolución]** **Mitigación:** las diapositivas escalan con la ventana. Se prueba con capturas en 1280×720 y 1920×1080 antes de cerrar.
- **[La API falla en vivo]** **Mitigación:** la demo grabada es la misma vista con la corrida real del 07/12. Además, `main.py --simulacion` en la consola es un tercer plan.
- **[El formato del `.txt` cambia en una corrida futura]** **Mitigación:** la generación falla en vez de mostrar datos incompletos. La evidencia publicada no se edita.
- **[Se muestra una consulta en vivo con datos reales de alguien]** **Mitigación:** en la defensa se usan los pacientes ficticios del padrón. El servidor anonimiza el DNI y la fecha en la respuesta, y el registro no se sube.
