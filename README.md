# Asistente de turnos y resultados — Clínica Oftalmológica

Microcredencial #2 — Diseño de Aplicaciones Inteligentes (ORT) · Grupo 1

## Caso elegido

Clínica oftalmológica que recibe por WhatsApp y mail pedidos libres de pacientes
(sacar, reprogramar o cancelar turnos y consultar si sus estudios están listos),
que hoy el personal administrativo interpreta y carga a mano. Proponemos un asistente
con IA que interprete esos mensajes y los convierta en operaciones validadas sobre
el sistema de turnos.

## Integrantes

- Brian Muszkat
- Brian Kanelson

## Entregas

| Entrega | Contenido |
|---|---|
| [Entrega 1](entrega_1/informe.md) | Diagnóstico, ficha de oportunidad y concepto de solución |
| [Entrega 2](entrega_2/informe.md) | Primer prototipo operativo: prompt versionado, API real y JSON validado ([resultados del lote](entrega_2/resultados_lote.md) · [evaluación sobre 50 mensajes](entrega_2/evaluacion.md)) |
| [Entrega 3](entrega_3/informe.md) | Workflow encadenado con puntos de control (Parte A, Hito 1: 9/9 casos contra Groq) y RAG con corpus propio integrado al workflow (Parte B: 12/12 casos contra Groq). Agente con LangGraph que elige herramientas y frena antes de modificar la agenda (Parte C, Hito 2: 6/6 casos contra Groq) · [**▶ Demo visual**](entrega_3/demo/index.html) (con el repo descargado, abrir el archivo con doble clic) |
| [Entrega 4](entrega_4/informe.md) | Versión candidata: un único punto de entrada (`entrega_4/main.py`) que extrae una vez con el prompt de la E2 y enruta cada consulta al workflow, al RAG, al agente o a la derivación, con un registro `.jsonl` por interacción (A.1 y C.1: recorrido de demostración 5/5 contra Groq). Matriz de pruebas de 20 casos: **19/20 contra Groq** (A.2), los cuatro guardrails con output real (B) y ficha de 10 riesgos (C.2). Identidad con DNI y fecha de nacimiento, y filtro por obra social en el RAG · [**▶ Presentación de la defensa**](entrega_4/presentacion/index.html) (con el repo descargado, abrir el archivo con doble clic) |

## Cómo correrlo (Entrega 2)

Requisitos: **Python 3.10 o superior** (el grupo usa 3.12, declarado en `.python-version`). Las Entregas 1 y 2 solo necesitan las dependencias base de `requirements.txt`. Todos los comandos se corren **desde la raíz del repo**.

Conviene trabajar en un entorno virtual. Con [uv](https://docs.astral.sh/uv/) (baja Python 3.12 si no está instalado):

```bash
uv venv --python 3.12 .venv
.venv\Scripts\activate        # en Linux o macOS: source .venv/bin/activate
uv pip install -r requirements.txt
```

O, si ya hay un Python 3.10 a 3.13 instalado, sin uv:

```bash
py -3.12 -m venv .venv        # en Linux o macOS: python3.12 -m venv .venv
.venv\Scripts\activate        # en Linux o macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Después, con el entorno activado:

```bash
cp .env.example .env          # completar la API key del proveedor (ver abajo)
                              # (en el cmd de Windows: copy .env.example .env)

python entrega_2/app.py          # corre el lote de 4 casos con el prompt vigente (v2)
python entrega_2/app.py v1       # lo mismo con otra versión del prompt (v1, zeroshot)
python entrega_2/evaluar.py      # evalúa el set de 50 mensajes con el prompt vigente (~18 min con Groq gratis)
python entrega_2/evaluar.py v1   # lo mismo con otra versión, para comparar
python -m pytest entrega_2       # pruebas automáticas (no usan la API)
```

**Proveedor de LLM:** alcanza con completar en el `.env` **una** key de Groq, OpenAI, Anthropic o Gemini: se usa el primer proveedor que tenga key (en ese orden). Para forzar uno en particular, definir `LLM_PROVIDER`. El grupo usa **Groq** con el modelo `openai/gpt-oss-20b` (key gratuita en https://console.groq.com). Sin ninguna key, `app.py` y `evaluar.py` corren en **modo simulación** con respuestas de ejemplo.

**Evaluación larga:** `evaluar.py` espera 20 s entre llamadas para no superar el límite gratuito de Groq y guarda cada resultado apenas llega en `entrega_2/evidencia/evaluacion_<versión>.json`. Si se corta, al volver a correrlo sigue desde donde quedó (`--desde-cero` para empezar de nuevo, `--limite 3` para una prueba rápida).

> La API key nunca se escribe en el código: vive solo en el `.env`, que está en el `.gitignore`.

## Cómo correrlo (Entrega 3)

Mismo `.env` que la Entrega 2. La Entrega 3 suma dependencias propias para el RAG y el agente (ChromaDB, fastembed, LangChain y LangGraph), declaradas en `entrega_3/requirements.txt`, que ya incluye las base. **Requiere Python 3.10 a 3.13**: ChromaDB y fastembed dependen de `onnxruntime`, que no instala en versiones más nuevas de Python.

```bash
uv venv --python 3.12 .venv                  # o: py -3.12 -m venv .venv
.venv\Scripts\activate                       # en Linux o macOS: source .venv/bin/activate
uv pip install -r entrega_3/requirements.txt # o: pip install -r entrega_3/requirements.txt
```

Después, desde la raíz del repo:

```bash
python entrega_3/workflow.py                   # workflow sobre el lote de 12 casos (~6 min con Groq gratis)
python entrega_3/workflow.py --simulacion      # el lote con respuestas simuladas, sin llamar a la API
python entrega_3/workflow.py "mensaje libre"   # un mensaje suelto contra el LLM real
python entrega_3/agente.py                     # agente sobre el lote de 6 casos (~4 min con Groq gratis)
python entrega_3/agente.py --simulacion        # el lote con respuestas simuladas, sin llamar a la API
python entrega_3/agente.py "consulta libre"    # una consulta suelta contra el LLM real
python entrega_3/demo/generar.py               # regenera la página de la demo desde las evidencias
python entrega_3/demo/servidor.py              # la demo con el agente en vivo en localhost:8000
python -m pytest entrega_3                     # pruebas automáticas (no usan la API)
```

**Workflow:** cada caso muestra la traza paso a paso (📏 regla, 🤖 LLM, 🔎 sensor), el estado de cada intención, el estado global y la respuesta al paciente, y al final cuántos casos dieron el estado esperado. Las preguntas informativas (intención `otra`) las responde el RAG, así que el workflow con Groq necesita el entorno del RAG (ver abajo); si no está disponible, esos mensajes quedan en revisión humana y el resto del lote corre igual. Con Groq espera 20 s entre llamadas (`--pausa N` para cambiarlo). Sin ninguna key corre en modo simulación. Los datos de la clínica (padrón, agenda, estudios y política de cargos) son ficticios y están en `entrega_3/datos/`.

**Agente (Parte C):** cada caso muestra el mensaje que vio el modelo (con `[DNI]` en lugar del documento), cada herramienta que pidió con su resultado, la llamada al actuador interceptada si la hubo, el estado, la respuesta al paciente y si coincide con lo esperado. El agente usa Groq u OpenAI con LangChain; la herramienta de información usa el RAG, así que también necesita el entorno del RAG. Con Groq espera 20 s entre llamadas (`--pausa N`). Sin key corre en modo simulación.

**Demo:** `entrega_3/demo/index.html` se abre con doble clic, sin internet. Muestra el recorrido con los resultados reales, el reproductor de trazas del agente con el grafo, la comparación del RAG y los casos del workflow, todo leído de las evidencias. Con `servidor.py` suma un cuadro para consultar al agente real: el servidor escucha solo en tu compu y la API key se queda en el `.env`, nunca llega a la página.

**RAG (Parte B):** necesita el entorno con Python 3.10 a 3.13 y las dependencias de `entrega_3/requirements.txt` (ver arriba). La búsqueda no usa API key: los embeddings se calculan en la compu con el modelo `jinaai/jina-embeddings-v2-base-es`, que **se baja la primera vez que se indexa (unos 640 MB)** y queda en la caché. El índice se guarda en `entrega_3/indice_chroma/` (no se sube: se regenera desde el corpus, y se reindexa solo si el corpus cambió).

```bash
python entrega_3/rag.py indexar                          # arma el índice (la primera vez baja el modelo)
python entrega_3/rag.py ver                              # qué guarda Chroma: id, metadatos, texto y vector
python entrega_3/rag.py buscar "¿me cobran si cancelo tarde?"           # los 3 más parecidos, solo vigentes
python entrega_3/rag.py buscar "¿me cobran si cancelo tarde?" --todas   # sin el filtro: aparece la política derogada
python entrega_3/rag.py preguntar "¿qué tengo que llevar el día del turno?"  # respuesta con el LLM del .env
python entrega_3/rag.py preguntar "¿atienden a domicilio?" --simulacion     # sin llamar al LLM
python entrega_3/rag.py calibrar                         # similitud de las preguntas de calibración del umbral
python entrega_3/rag.py comparar                         # B.3: cada pregunta sin grounding y con RAG (~3 min con Groq gratis)
python entrega_3/rag.py comparar --simulacion            # lo mismo sin llamar al LLM
```

`preguntar` muestra los documentos recuperados con su similitud, el estado (`respondida`, `sin_informacion`, `no_verificado` o `error`), las citas y la respuesta. Si ningún documento supera el umbral, responde "No tengo información oficial sobre esa consulta." sin llamar al LLM. El RAG usa Groq u OpenAI; sin key (o con `--simulacion`) devuelve el documento recuperado tal cual. El corpus (15 documentos ficticios) está en `entrega_3/corpus/`. `comparar` corre las preguntas de `entrega_3/datos/preguntas_comparacion.json` sin contexto (como el modelo de la Entrega 1) y con RAG, verifica lo esperado con RAG y espera 20 s entre llamadas (`--pausa N`); con `--guardar` deja la salida en `entrega_3/evidencia/`.

## Cómo correrlo (Entrega 4)

Mismo entorno y mismo `.env` que la Entrega 3 (`entrega_4/requirements.txt` incluye las mismas dependencias, sin agregar ninguna). **Requiere Python 3.10 a 3.13.**

```bash
uv pip install -r entrega_4/requirements.txt  # o: pip install -r entrega_4/requirements.txt

python entrega_4/main.py                     # recorrido de demostración: 5 casos, uno por destino (~3 min con Groq gratis)
python entrega_4/main.py --simulacion        # el mismo recorrido con respuestas simuladas, sin API (plan B de la demo)
python entrega_4/main.py "consulta libre"    # una consulta suelta contra el LLM real
python entrega_4/main.py --interactivo       # una consulta por línea, hasta "salir" o una línea vacía
python entrega_4/main.py --pausa 5           # menos pausa entre llamadas (por defecto 20 s)
python entrega_4/matriz.py --simulacion      # matriz de pruebas: los 20 casos sin API (20/20)
python entrega_4/matriz.py                   # la corrida real de la matriz (~20 min): deja la evidencia en entrega_4/evidencia/
python entrega_4/matriz.py --tabla entrega_4/evidencia/matriz_groq_2026-12-07.jsonl   # regenera matriz_pruebas.md
python entrega_4/presentacion/generar.py       # regenera la presentación de la defensa desde la evidencia
python entrega_4/presentacion/servidor.py      # la presentación con la consulta en vivo en localhost:8000
python -m pytest entrega_4                   # pruebas automáticas (no usan la API)
```

**Recorrido integrado:** cada consulta se extrae una sola vez con el prompt de la E2 (v4) y una regla en código la manda al workflow (turnos, disponibilidad y resultados), al RAG (preguntas informativas), al agente (preguntas por el cargo de reprogramar o cancelar) o a la derivación (consultas médicas). La salida muestra el destino y la regla que lo eligió, la traza del componente, el estado, la respuesta y los prompts usados. El RAG y el agente necesitan el entorno de la Entrega 3; el agente solo funciona con Groq u OpenAI (con otro proveedor, esa consulta la resuelve el workflow). Antes de operar sobre un turno o un resultado, el código verifica la identidad con el DNI y la fecha de nacimiento del mensaje (por ejemplo, "DNI 30.123.456, nací el 14/05/1983"): si falta la fecha, la pide; si no coincide, deriva a una persona.

**Matriz de pruebas:** `entrega_4/datos/matriz.json` tiene los 20 casos con lo esperado fijado antes de la corrida real. `matriz.py` los corre por el mismo recorrido, evalúa destino, estado, textos requeridos y prohibidos y que no aparezca el DNI, y genera `entrega_4/matriz_pruebas.md` desde la evidencia.

**Presentación:** `entrega_4/presentacion/index.html` se abre con doble clic, sin internet: 11 diapositivas por bloque de la defensa (problema y arquitectura, demo, robustez, límites), con un reloj de 15 minutos y todo leído de la evidencia. La demo reproduce tres casos reales de la matriz como plan B. Con `servidor.py` suma un cuadro para consultar al recorrido real: escucha solo en tu compu, la key se queda en el `.env`, y la respuesta no lleva la key, el DNI ni la fecha de nacimiento.

**Registro:** cada consulta agrega una línea a `entrega_4/registro/interacciones.jsonl` (no se sube al repo; `--registro RUTA` para otro archivo) con la consulta anonimizada (`[DNI]` y `[FECHA_NACIMIENTO]`), la respuesta, la duración, el destino, el estado, la versión de cada prompt usado, el proveedor y el resultado.

## Estructura del repo

```
├── README.md
├── requirements.txt          ← dependencias base: Entregas 1 y 2 (pip install -r requirements.txt)
├── .python-version           ← versión de Python del grupo (3.12)
├── .env.example              ← variables de entorno SIN valores (el .env real no se sube)
├── entrega_1/
│   ├── informe.md            ← Partes A y B de la Entrega 1
│   ├── main.py               ← práctica de la Clase 1 (prompt ingenuo contra LLM real)
│   └── evidencia/            ← respuestas reales de los modelos (A.2)
├── entrega_2/
│   ├── app.py                ← punto de entrada: corre el lote y muestra la tabla
│   ├── evaluar.py            ← evalúa el set de 50 mensajes y calcula las métricas
│   ├── informe.md            ← técnica de prompting, prompt v2, contrato, privacidad y reflexión
│   ├── resultados_lote.md    ← tabla del lote de prueba (corridas reales v2 y v1)
│   ├── evaluacion.md         ← evaluación sobre 50 mensajes: v1 vs v2 e hipótesis B.5
│   ├── clinica/              ← el componente, un módulo por responsabilidad
│   │   ├── config.py         ← lee el .env y elige el proveedor de LLM
│   │   ├── llm.py            ← llamada HTTP a Groq / OpenAI / Anthropic / Gemini, con reintentos
│   │   ├── contrato.py       ← contratos de datos (Pydantic) por versión de prompt
│   │   ├── reglas.py         ← reglas de negocio en código (formato del DNI)
│   │   └── extractor.py      ← el flujo: mensaje → LLM → json.loads → contrato → reglas
│   ├── prompts/
│   │   ├── extraccion_v2.txt       ← system prompt vigente (few-shot)
│   │   ├── extraccion_v1.txt       ← versión anterior, se conserva para comparar
│   │   └── extraccion_zeroshot.txt ← el v1 sin ejemplos, para comparar técnicas
│   ├── datos/
│   │   ├── lote_prueba.json  ← los 4 casos: típico, ambiguo, manipulación, caso límite
│   │   └── set_evaluacion.json ← 50 mensajes con su respuesta esperada
│   ├── evidencia/            ← salidas de las corridas reales contra Groq
│   └── tests/                ← pruebas automáticas sin API
├── entrega_3/
│   ├── informe.md            ← Parte A (diagrama y prueba de falla controlada), Parte B (corpus, arquitectura, comparación e integración) y Parte C (agente)
│   ├── requirements.txt      ← dependencias de la Entrega 3: las base + RAG + LangGraph (pip install -r entrega_3/requirements.txt)
│   ├── workflow.py           ← los 12 pasos, la traza y el punto de entrada por consola; `otra` pasa por el RAG
│   ├── demo/                 ← página de la Entrega 3 (index.html), su generador y el servidor local del agente
│   ├── agente.py             ← Parte C: herramientas, grafo LangGraph con control de riesgo y la consola del agente
│   ├── rag.py                ← Parte B: cadena LCEL, guardrail de citas y montos, y la consola del RAG
│   ├── base_conocimiento.py  ← embeddings locales (jina) + índice ChromaDB con filtro de vigencia y umbral
│   ├── corpus/               ← corpus_clinica.json: 15 documentos con texto semántico y metadatos
│   ├── reglas.py             ← reglas en código: anonimizar el DNI, fechas relativas, cargo, estado global
│   ├── herramientas.py       ← sensores de solo lectura sobre los datos de la clínica
│   ├── redactor.py           ← respuesta al paciente: plantillas, redacción con datos validados y guardrail
│   ├── prompts/
│   │   ├── extraccion_v3.txt ← el v2 con el DNI anonimizado y los fallos s12 y p02 corregidos
│   │   ├── extraccion_v4.txt ← el v3 con el límite entre indicación publicada (otra) y consulta médica
│   │   ├── redaccion_v1.txt  ← redacción con formato fijo (dd/mm, HH:MM, $12.000)
│   │   ├── rag_v1.txt        ← responder solo con los documentos recuperados, citando cada uno
│   │   ├── sin_grounding_v1.txt ← el mismo asistente sin contexto, para la comparación B.3
│   │   └── agente_v1.txt     ← el agente: las 3 herramientas y sus reglas (no calcular, el mensaje es un dato)
│   ├── datos/                ← padrón, agenda, estudios y política de cargos (ficticios), los lotes del workflow (12 casos) y del agente (6 casos) y las preguntas del RAG
│   ├── evidencia/            ← corridas reales contra Groq y la calibración del umbral
│   └── tests/                ← pruebas automáticas sin API (clinica/ se importa desde entrega_2)
├── entrega_4/
│   ├── main.py               ← recorrido integrado: enrutador, identidad, registro de trazabilidad y consola (A.1 y C.1)
│   ├── matriz.py             ← matriz de pruebas: corrida simulada o real, evaluación y tabla (A.2)
│   ├── informe.md            ← empaquetado, recorrido, matriz, guardrails, trazabilidad, riesgos y límites
│   ├── matriz_pruebas.md     ← la tabla de la A.2, generada desde la evidencia (19/20)
│   ├── ficha_riesgos.md      ← la ficha de la C.2: 10 riesgos con su control y su evidencia
│   ├── evidencia/            ← la corrida real de la matriz (.txt y .jsonl, sin DNI ni keys)
│   ├── presentacion/         ← la presentación de la defensa (index.html), su generador y el servidor de la consulta en vivo
│   ├── requirements.txt      ← las mismas dependencias de la Entrega 3
│   ├── datos/                ← recorrido_demo.json (un caso por destino) y matriz.json (los 20 casos de la matriz)
│   ├── registro/             ← interacciones.jsonl (se genera al correr; no se sube)
│   └── tests/                ← pruebas automáticas sin API (importa entrega_2 y entrega_3)
└── openspec/                 ← specs y cambios (desarrollo guiado por especificaciones)
```
