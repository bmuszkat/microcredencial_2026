# Design

## Context

Ver proposal.md (Why). Las corridas reales están en `entrega_3/evidencia/` como texto: `workflow_groq_2026-11-24.txt` (9 casos, Hito 1), `workflow_groq_2026-11-27.txt` (12 casos), `comparacion_groq_2026-11-27.txt` (5 preguntas de B.3) y `agente_groq_2026-11-28.txt` (6 casos). Cada consola imprime con un formato fijo: encabezado de caso (`── A1 · … ──`), líneas con prefijo (`🤖 pide`, `🔎`, `✋ INTERCEPTADA`, `✔  5 🔎 Sensor …`, `⇒ ESTADO: …`) y una línea final `Resultado: n/m …`. Algunas respuestas del modelo ocupan varias líneas. Volver a correr contra Groq para tener JSON cuesta API y daría otra corrida distinta a la documentada en el informe.

## Goals / Non-Goals

**Goals:**
- Que lo que muestra la página sea literal de la evidencia que cita el informe.
- Que la página funcione sin nada instalado, y que el modo local no exponga la key.

**Non-Goals:**
- No cambiar el formato de salida de las consolas ni el código del workflow, el RAG o el agente.
- No es una app para pacientes: es una vitrina técnica del sistema.

## Decisions

### D1. Plantilla + generador → un solo `index.html`
`demo/plantilla.html` tiene el HTML, CSS y JS escritos a mano con un marcador donde va el JSON de datos. `demo/generar.py` parsea las evidencias, arma ese JSON y escribe `demo/index.html`, que se commitea. **Por qué:** un solo archivo se abre con doble clic (`fetch` de un JSON aparte falla con `file://`) y se puede compartir tal cual. **Alternativa descartada:** un `datos.json` aparte (no funciona sin servidor) o escribir los datos a mano en el HTML (se desincroniza y podría no coincidir con la evidencia, justo lo que la Entrega 1 mostró que no hay que hacer: datos sin fuente).

### D2. Parser estricto de las evidencias
El resultado de la Entrega 2 (46/50 mensajes correctos con el prompt v2) se calcula desde `entrega_2/evidencia/evaluacion_v2.json`. Un parser por tipo de evidencia, que reconoce cada línea por su prefijo y trata como continuación solo las líneas que siguen a una respuesta del modelo. Cualquier otra línea desconocida es un error con archivo y número de línea. Al terminar, verifica que la cantidad de casos que coinciden sea la de la línea `Resultado:`. **Por qué:** si mañana cambia una consola, la demo falla en lugar de mostrar algo a medias.

### D3. Qué muestra cada sección
- **Hilo conductor:** cuatro tarjetas (Entrega 2 extracción → workflow → RAG → agente) con el resultado, el modelo y la fecha de cada evidencia.
- **Agente:** selector de casos A1–A6; a la izquierda la traza que avanza paso a paso (reproducir, pausa, siguiente, reiniciar); a la derecha el diagrama del grafo en SVG inline (los nodos de C.3: modelo, control_de_riesgo, herramientas, interceptar, verificar) con el nodo activo resaltado. El reemplazo del DNI se muestra con el mensaje original y el que vio el modelo. La interceptación tiene un estilo propio (rojo, ✋, "no se ejecutó") y muestra la propuesta guardada.
- **RAG:** una tarjeta por pregunta con dos columnas (sin grounding / con RAG), los documentos recuperados con su similitud y una marca de umbral, y las respuestas de Gemini de la Entrega 1 cuando la evidencia las trae.
- **Workflow:** tabla de los 12 casos con chips de estado; al elegir uno, su traza de pasos con el ícono de cada tipo (📏 regla, 🤖 LLM, 🔎 sensor) y el paso donde se detuvo marcado.

### D4. Estilo
CSS propio sin bibliotecas ni fuentes externas (la página tiene que andar sin internet): variables de color en `:root` con su versión oscura en `prefers-color-scheme: dark` y un botón para forzar claro u oscuro. Colores del diagrama del informe. Diseño de una columna en el celular y dos en pantallas anchas. Animaciones cortas que se desactivan con `prefers-reduced-motion`.

### D5. Servidor local con `http.server`
`demo/servidor.py` (stdlib) escucha en `127.0.0.1` (puerto 8000 por defecto, `--puerto`):
- `GET /` sirve `index.html`.
- `GET /api/estado` devuelve si hay modelo real y cuál (`groq (openai/gpt-oss-20b)`), o que no hay key.
- `POST /api/consulta` con `{"mensaje": "..."}` corre `agente.ejecutar` con el modelo de `rag.crear_modelo()` y el RAG real, y devuelve estado, motivo, respuesta, iteraciones, mensaje enviado al modelo y traza, pasados por `rag.ocultar_org`. Rechaza mensajes vacíos o de más de 1000 caracteres (400) y atiende una consulta por vez (un candado), así no se disparan llamadas en paralelo contra el límite gratuito.

La página detecta el modo con `GET /api/estado`: si responde, muestra el cuadro de consulta libre; si no (archivo abierto con doble clic o sin key), lo oculta y explica cómo activarlo. La traza en vivo se reproduce con el mismo componente que las grabadas. **Por qué:** misma idea que la Entrega 2 y la Parte C: la key vive solo en el `.env`. **Alternativa descartada:** llamar a Groq desde el navegador (la key quedaría en el HTML de un repo público).

### D6. Pruebas sin API
- Parser: cantidad de casos por evidencia, `Resultado` coincidente, A1 con la interceptación, respuestas de varias líneas, error ante una línea desconocida.
- Página: regenerar da exactamente el `index.html` commiteado; no hay `http://` ni `https://` hacia otros orígenes en la página.
- Key: ningún archivo de `demo/` contiene patrones de key (`gsk_`, `sk-`, `AIza`, `sk-ant-`, `org_`), y generar la página con una key falsa en el entorno no la incluye.
- Servidor: con un modelo falso inyectado, `/api/consulta` devuelve la traza; una key falsa del entorno no aparece en ninguna respuesta; mensaje vacío o largo → 400; sin key, `/api/estado` lo informa y `/api/consulta` responde 503; escucha en `127.0.0.1`.

## Risks / Trade-offs

- **[Cambia el formato de una consola]** → El parser falla con archivo y línea, y el test de "página al día" avisa.
- **[La página pesa mucho por las trazas]** → Son 4 evidencias de menos de 200 líneas: el JSON queda en decenas de KB.
- **[Una consulta en vivo tarda o pega en el límite de Groq]** → `max_retries` de `ChatOpenAI` respeta el Retry-After; la página muestra "pensando…" y, si falla, el estado `error_llm` con el acuse, igual que el agente.
- **[Alguien expone el servidor a la red]** → Escucha solo en `127.0.0.1`; no hay opción para cambiar la dirección.
- **[La demo sugiere que el agente reserva turnos]** → La interceptación se muestra como lo que es: el pedido queda para revisión humana.

## Migration Plan

No aplica: archivos nuevos en `entrega_3/demo/`. Para quitarla alcanza con borrar la carpeta.
