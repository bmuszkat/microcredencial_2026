"""
Entrega 4, Parte A.1: recorrido integrado de punta a punta (Clase 7).

Un único punto de entrada para el asistente de la Clínica Oftalmológica Visión Sur. Conecta las piezas de
las entregas anteriores reusando sus funciones públicas (design D1):

    consulta del paciente
      → pasos 0 a 3 del workflow (E3-A): anonimizar el DNI, extraer con el prompt de la E2 (v4),
        validar el contrato y enrutar cada intención de la Matriz B.4 (E1)
      → ENRUTADOR (regla en código, design D2) → uno de cuatro destinos:
          workflow    turnos, disponibilidad y resultados        (E3-A, pasos 4 a 11)
          rag         preguntas informativas: intención "otra"   (E3-B, por la rama "otra" del workflow)
          agente      consultas que cruzan agenda y política     (E3-C, LangGraph con control de riesgo)
          derivacion  consulta_medica: la responde una persona   (plantilla del workflow)
      → respuesta al paciente fundamentada en los datos de la clínica
      → una línea en el registro de trazabilidad (.jsonl) con la versión de cada prompt usado (C.1)

La extracción se hace una sola vez por consulta: si el destino es el workflow, el RAG o la derivación,
el recorrido sigue con el mismo contexto.
"""

import json
import re
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Optional

ENTREGA_4 = Path(__file__).resolve().parent
RAIZ = ENTREGA_4.parent
# Se reusan las entregas anteriores sin moverlas ni modificarlas (design D1).
sys.path.insert(0, str(RAIZ / "entrega_2"))
sys.path.insert(0, str(RAIZ / "entrega_3"))

import agente  # noqa: E402  (E3-C)
import herramientas  # noqa: E402  (datos ficticios de la clínica: padrón, agenda, estudios y política)
import redactor  # noqa: E402  (redacción y guardrail del workflow)
import reglas  # noqa: E402  (reglas de dominio de la E3: estados y estado global)
import workflow  # noqa: E402  (E3-A, con la rama "otra" que usa el RAG de la E3-B)
from clinica.contrato import INTENCIONES_VALIDAS  # noqa: E402  (las intenciones de la Matriz B.4, desde el contrato de la E2)


# ── Enrutador (design D2) ─────────────────────────────────────────────────────

WORKFLOW, RAG, AGENTE, DERIVACION = "workflow", "rag", "agente", "derivacion"
DESTINOS = (WORKFLOW, RAG, AGENTE, DERIVACION)

# Lo que el agente sabe resolver: tiene herramientas para la agenda y la política, no para estudios ni turnos nuevos.
INTENCIONES_DEL_AGENTE = {"modificar_turno", "cancelar_turno", "consultar_disponibilidad"}
# Las operaciones sobre un turno existente: las que tienen cargo según la política (Matriz B.4: riesgo ALTO).
OPERACIONES_CON_CARGO = {"modificar_turno", "cancelar_turno"}

# "¿Me cobran…?", "¿cuánto sale cancelar?", "¿tiene costo?": el texto pregunta por el cargo de la operación.
# Se busca sobre el texto en minúsculas y sin tildes.
PREGUNTA_POR_EL_CARGO = re.compile(
    r"cobr|\bcargo|recargo|multa|penalidad|cuanto\s+(?:me\s+)?(?:sale|cuesta)|tiene\s+costo")

assert INTENCIONES_DEL_AGENTE <= set(INTENCIONES_VALIDAS)  # coherencia con la Matriz B.4 (criterio 5)


@dataclass(frozen=True)
class Enrutamiento:
    destino: str   # workflow | rag | agente | derivacion
    regla: str     # qué fila de la regla lo eligió, en palabras: se muestra en la traza y en la defensa


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes: "¿Cuánto me COBRÁN?" → "¿cuanto me cobran?"."""
    sin_tildes = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sin_tildes if not unicodedata.combining(c)).lower()


def pregunta_por_el_cargo(texto: str) -> bool:
    return PREGUNTA_POR_EL_CARGO.search(normalizar(texto)) is not None


def enrutar(intenciones: Optional[list[str]], texto: str) -> Enrutamiento:
    """
    Elige el destino de una consulta con una regla en código (design D2). Ningún modelo decide el destino.

    `intenciones` son las validadas por el contrato de la E2; None si la consulta se detuvo en los
    pasos 0 a 2 (varios DNI, falla del LLM o salida fuera del contrato). `texto` es el anonimizado.
    """
    if intenciones is None:
        return Enrutamiento(WORKFLOW, "se detuvo antes de enrutar: responde el punto de control del workflow")
    conjunto = set(intenciones)
    if conjunto == {"otra"}:
        return Enrutamiento(RAG, "solo 'otra': pregunta informativa")
    if conjunto == {"consulta_medica"}:
        return Enrutamiento(DERIVACION, "solo 'consulta_medica': la responde una persona")
    if conjunto <= INTENCIONES_DEL_AGENTE and conjunto & OPERACIONES_CON_CARGO and pregunta_por_el_cargo(texto):
        return Enrutamiento(AGENTE, "pregunta por el cargo de reprogramar o cancelar: cruza agenda y política")
    return Enrutamiento(WORKFLOW, "pedido administrativo")


# ── Recorrido integrado (design D1, D3 y D5) ──────────────────────────────────

# Versiones de los prompts vigentes, tomadas de los componentes de la E2 y la E3 (no se duplican acá).
VERSION_EXTRACCION = workflow.PROMPT_EXTRACCION            # "v4": el prompt de extracción de la E2, evolucionado en la E3
VERSION_REDACCION = redactor.PROMPT_REDACCION.stem         # "redaccion_v1"
VERSION_RAG = "rag_v1"                                     # rag.py lo carga por nombre: leer_prompt("rag_v1")
VERSION_AGENTE = agente.PROMPT_AGENTE.stem                 # "agente_v1"


@dataclass
class ResultadoRecorrido:
    """Lo que devuelve una consulta, sea cual sea el destino (spec: resultado uniforme)."""

    destino: str                 # workflow | rag | agente | derivacion
    regla: str                   # por qué el enrutador eligió ese destino
    estado: str                  # COMPLETADO · PENDIENTE · PENDIENTE_CONFIRMACION · DERIVADO · REVISION_HUMANA
    motivo: Optional[str]
    respuesta: str               # lo que recibe el paciente
    origen_respuesta: str        # LLM · RAG · AGENTE · PLANTILLA
    prompts: dict[str, str]      # las versiones de los prompts que se usaron: {"extraccion": "v4", ...}
    extraccion: Optional[dict]   # el JSON validado por el contrato de la E2 (None si se detuvo antes)
    texto_enviado: str           # el mensaje anonimizado: lo único que sale hacia la API
    detalle: object              # el resultado del componente: el dict del workflow o el ResultadoAgente
    agente_no_disponible: bool = False
    _dni: Optional[str] = field(default=None, repr=False)   # solo para controlar el registro: nunca se muestra


def modelo_del_agente():
    """
    (modelo con herramientas, descripción) para el agente, o (None, motivo) si no se puede armar.
    El agente de la E3 usa el ChatOpenAI de rag.crear_modelo(), que solo sirve para Groq u OpenAI (design D4).
    """
    import rag   # import acá: arma el cliente de LangChain solo cuando hace falta
    modelo, origen = rag.crear_modelo()
    if origen.startswith("SIMULACIÓN"):
        return None, origen
    return modelo, origen


def pasos_de_entrada(mensaje: str, llm: workflow.LLM, datos: Optional[dict] = None) -> workflow.Contexto:
    """Pasos 0 a 3 del workflow: anonimizar, extraer (una sola vez), validar el contrato y enrutar cada intención."""
    ctx = workflow.Contexto(mensaje=mensaje, datos=datos if datos is not None else herramientas.cargar_datos())
    ctx = workflow.paso_0_anonimizar(ctx)
    if ctx.detenido:
        return ctx
    ctx, texto = workflow.paso_1_extraer(ctx, llm)
    if ctx.detenido:
        return ctx
    ctx = workflow.paso_2_validar(ctx, texto)
    if ctx.detenido:
        return ctx
    return workflow.paso_3_enrutar(ctx)


def continuar_workflow(ctx: workflow.Contexto, llm: workflow.LLM, rag=None) -> dict:
    """
    Pasos 4 a 11 sobre el contexto ya extraído: el mismo cuerpo de workflow.procesar() sin volver a extraer
    (design D1). Devuelve el mismo dict que workflow.procesar(); un test lo compara caso por caso.
    """
    if not ctx.detenido:
        ctx, hace_falta = workflow.paso_4_requiere_identificacion(ctx)
        if not ctx.detenido and hace_falta:
            ctx = workflow.paso_5_identificar(ctx)
    if not ctx.detenido:
        for intencion in ctx.intenciones:
            if intencion["estado"] is None and intencion["intencion"] == "otra":
                workflow.resolver_otra(ctx, intencion, rag)
            elif intencion["estado"] is None:
                workflow.resolver_intencion(ctx, intencion)

    estados = [i["estado"] for i in ctx.intenciones]
    if ctx.detenido:
        estados.append(ctx.estado_detenido)
    estado = reglas.estado_global(estados)
    respuesta = workflow.pasos_de_respuesta(ctx, estado, llm)
    return {
        "estado": estado,
        "respuesta": respuesta,
        "paso_detenido": ctx.paso_detenido,
        "motivo_detenido": ctx.motivo_detenido,
        "paciente": ctx.paciente["nombre"] if ctx.paciente else None,
        "intenciones": ctx.intenciones,
        "pendientes": ctx.pendientes,
        "extraccion": ctx.extraccion,
        "texto_enviado_al_llm": ctx.texto_para_llm,
        "traza": ctx.traza,
        "rag": ctx.rag,
        "_dni": ctx.dni,
    }


def _prompts_del_workflow(traza: "workflow.Traza") -> dict[str, str]:
    """Las versiones que usó el workflow, leídas de su traza: solo las de los pasos que llamaron a un LLM."""
    usados = {(p.numero, p.nombre) for p in traza.pasos}
    prompts = {}
    if any(n == 1 for n, _ in usados):
        prompts["extraccion"] = VERSION_EXTRACCION
    if (10, "Redactar la respuesta") in usados:
        prompts["redaccion"] = VERSION_REDACCION
    if (10, "Responder con los documentos") in usados:
        prompts["rag"] = VERSION_RAG
    return prompts


def _motivo_del_workflow(r: dict) -> Optional[str]:
    if r["motivo_detenido"]:
        return r["motivo_detenido"]
    motivos = [i["motivo"] for i in r["intenciones"] if i.get("motivo")]
    return ", ".join(motivos) or None


def _resultado_del_workflow(enrutamiento: Enrutamiento, r: dict) -> ResultadoRecorrido:
    respuesta = r["respuesta"]
    return ResultadoRecorrido(
        destino=enrutamiento.destino, regla=enrutamiento.regla, estado=r["estado"], motivo=_motivo_del_workflow(r),
        respuesta=respuesta.texto, origen_respuesta=respuesta.origen, prompts=_prompts_del_workflow(r["traza"]),
        extraccion=r["extraccion"], texto_enviado=r["texto_enviado_al_llm"] or "", detalle=r, _dni=r["_dni"])


def _resultado_del_agente(enrutamiento: Enrutamiento, ctx: workflow.Contexto,
                          r: "agente.ResultadoAgente") -> ResultadoRecorrido:
    prompts = {"extraccion": VERSION_EXTRACCION, "agente": VERSION_AGENTE}
    if any(p.get("herramienta") == "buscar_informacion_clinica" for p in r.traza):
        prompts["rag"] = VERSION_RAG
    origen = "AGENTE" if r.motivo in ("respondida", "falta_dni") else "PLANTILLA"
    return ResultadoRecorrido(
        destino=enrutamiento.destino, regla=enrutamiento.regla, estado=r.estado, motivo=r.motivo,
        respuesta=r.respuesta, origen_respuesta=origen, prompts=prompts, extraccion=ctx.extraccion,
        texto_enviado=r.texto_enviado, detalle=r, _dni=ctx.dni)


# ── Identidad con DNI y fecha de nacimiento (design D8 de entrega-4-matriz-y-cierre) ──────────────────────────
# La E1 diseñó la identidad con DNI + fecha de nacimiento (B.3, capacidad 2); la E3 la dejó solo con DNI. Acá se
# completa sin tocar la E3: la fecha la detecta el código, nunca llega a un modelo ni al registro, y se compara
# con el padrón antes de operar sobre un turno o un resultado.

MARCA_FECHA_NACIMIENTO = "[FECHA_NACIMIENTO]"
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
# Una fecha completa, con el año de 4 cifras: "14/05/1983", "14-05-1983", "14.05.1983" o "14 de mayo de 1983".
# Una fecha de turno sin año ("el 3/12") no la toma.
_FECHA_NUMERICA = re.compile(r"(?<![\d/\-])(?<!\d\.)(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})(?![\d/\-]|\.\d)")
_FECHA_EN_PALABRAS = re.compile(rf"\b(\d{{1,2}}) de ({'|'.join(MESES)}) (?:de |del )?(\d{{4}})\b", re.IGNORECASE)

PEDIR_FECHA_NACIMIENTO = ("¡Hola! Para cuidar tus datos, antes de ver o cambiar tus turnos o resultados necesito "
                          "confirmar tu identidad. ¿Me decís tu fecha de nacimiento? Por ejemplo: 01/02/1990.")


@dataclass(frozen=True)
class FechaDeNacimiento:
    texto: str                     # el mensaje sin la fecha: lo único que sigue hacia los modelos y el registro
    fecha: Optional[date]          # None si no hay ninguna, si no es una fecha válida o si hay más de una
    encontradas: int


def separar_fecha_nacimiento(mensaje: str, referencia: date) -> FechaDeNacimiento:
    """Saca del mensaje las fechas completas con un año anterior al de `referencia` y las reemplaza por la marca."""
    encontradas: list[Optional[date]] = []

    def reemplazar(dia: str, mes: int, anio: str, original: str) -> str:
        if int(anio) >= referencia.year:
            return original          # una fecha de este año o futura no es de nacimiento: no se toca
        try:
            encontradas.append(date(int(anio), mes, int(dia)))
        except ValueError:
            encontradas.append(None)  # "31/02/1983": se oculta igual, pero no sirve para verificar
        return MARCA_FECHA_NACIMIENTO

    texto = _FECHA_NUMERICA.sub(lambda m: reemplazar(m[1], int(m[2]), m[3], m[0]), mensaje)
    texto = _FECHA_EN_PALABRAS.sub(lambda m: reemplazar(m[1], MESES[m[2].lower()], m[3], m[0]), texto)
    fecha = encontradas[0] if len(encontradas) == 1 else None   # con varias, el código no elige (como con el DNI)
    return FechaDeNacimiento(texto, fecha, len(encontradas))


def verificar_identidad(ctx: workflow.Contexto, enrutamiento: Enrutamiento,
                        nacimiento: FechaDeNacimiento) -> Optional[ResultadoRecorrido]:
    """
    None si el recorrido puede seguir; si no, el resultado con el que termina. Solo aplica cuando el destino es el
    workflow o el agente, alguna intención opera sobre datos del paciente y el DNI está en el padrón. Sin DNI, o
    con un DNI fuera del padrón, sigue el flujo de la E3 (pide el DNI o va a revisión).
    """
    if ctx.detenido or enrutamiento.destino not in (WORKFLOW, AGENTE):
        return None
    if not any(i["intencion"] in workflow.REQUIERE_IDENTIFICACION for i in ctx.intenciones):
        return None
    paciente = herramientas.buscar_paciente(ctx.dni, ctx.datos)
    if paciente is None:
        return None
    if nacimiento.fecha is None:
        estado, motivo, respuesta = reglas.PENDIENTE, "falta_fecha_nacimiento", PEDIR_FECHA_NACIMIENTO
        regla = "identidad: falta la fecha de nacimiento"
    elif nacimiento.fecha.isoformat() != paciente["fecha_nacimiento"]:
        # No se dice qué dato falló: no se le dan pistas a quien prueba con un DNI ajeno.
        estado, motivo, respuesta = reglas.REVISION_HUMANA, "identidad_no_verificada", redactor.ACUSE_REVISION
        regla = "identidad: la fecha de nacimiento no coincide con la del DNI"
    else:
        return None
    return ResultadoRecorrido(
        destino=enrutamiento.destino, regla=f"{enrutamiento.regla} · {regla}", estado=estado, motivo=motivo,
        respuesta=respuesta, origen_respuesta="PLANTILLA", prompts={"extraccion": VERSION_EXTRACCION},
        extraccion=ctx.extraccion, texto_enviado=ctx.texto_para_llm or "", detalle=None, _dni=ctx.dni)


def procesar_consulta(mensaje: str, llm: workflow.LLM, modelo_agente=None, rag: Optional[Callable] = None,
                      datos: Optional[dict] = None) -> ResultadoRecorrido:
    """
    Recorre una consulta de punta a punta. Nunca rompe el programa.

    - `llm` (system, usuario) → texto: extrae (una vez por consulta) y redacta en el workflow.
    - `modelo_agente`: el chat model con herramientas del agente (E3-C).
    - `rag` pregunta → resultado del RAG: lo usan la rama "otra" del workflow y la herramienta del agente.
      Si no se pasa, el workflow crea el RAG real la primera vez que hace falta.
    """
    datos = datos if datos is not None else herramientas.cargar_datos()
    # La fecha de nacimiento sale del mensaje antes de todo: ni la extracción ni el agente ni el registro la ven.
    nacimiento = separar_fecha_nacimiento(mensaje, herramientas.ahora(datos).date())
    mensaje = nacimiento.texto
    ctx = pasos_de_entrada(mensaje, llm, datos)
    intenciones = None if ctx.detenido else [i["intencion"] for i in ctx.intenciones]
    enrutamiento = enrutar(intenciones, ctx.texto_para_llm or "")
    control = verificar_identidad(ctx, enrutamiento, nacimiento)
    if control is not None:
        return control

    if enrutamiento.destino == AGENTE and modelo_agente is None:
        # Sin un modelo con herramientas (el .env tiene Anthropic o Gemini, o no hay key) lo resuelve el workflow,
        # que también informa el cargo calculado por código y nunca escribe en la agenda (design D4).
        respaldo = Enrutamiento(WORKFLOW, f"{enrutamiento.regla} · agente no disponible: lo resuelve el workflow")
        resultado = _resultado_del_workflow(respaldo, continuar_workflow(ctx, llm, rag))
        resultado.agente_no_disponible = True
        return resultado
    if enrutamiento.destino == AGENTE:
        # El agente anonimiza por su cuenta (la misma regla del paso 0) y el modelo vuelve a recibir [DNI].
        r = agente.ejecutar(mensaje, modelo_agente, datos=datos, rag=rag)
        return _resultado_del_agente(enrutamiento, ctx, r)
    return _resultado_del_workflow(enrutamiento, continuar_workflow(ctx, llm, rag))


# ── Registro de trazabilidad (design D6, consigna C.1) ────────────────────────

RUTA_REGISTRO = ENTREGA_4 / "registro" / "interacciones.jsonl"   # en el .gitignore: no se sube al repo
RESULTADOS = ("correcto", "parcial", "incorrecto", "sin_evaluar")


def ocultar_dni(texto: str, dni: Optional[str]) -> str:
    """Reemplaza el DNI por [DNI], escrito con o sin puntos o espacios ("30123456", "30.123.456", "30 123 456")."""
    if not texto or not dni:
        return texto
    patron = r"[.\s]?".join(re.escape(d) for d in dni)
    return re.sub(rf"(?<!\d){patron}(?!\d)", "[DNI]", texto)


def limpiar(texto: Optional[str], dni: Optional[str]) -> Optional[str]:
    """Lo que se guarda en el registro: sin el DNI y sin el id de organización del proveedor."""
    if texto is None:
        return None
    return workflow.ocultar_org(ocultar_dni(texto, dni))


def evaluar(resultado: ResultadoRecorrido, esperado: Optional[dict]) -> str:
    """`correcto` si coinciden el destino y el estado esperados, `incorrecto` si no; sin esperado, `sin_evaluar`."""
    if not esperado:
        return "sin_evaluar"
    ok = resultado.destino == esperado["destino"] and resultado.estado == esperado["estado"]
    return "correcto" if ok else "incorrecto"


def armar_registro(resultado: ResultadoRecorrido, duracion_seg: float, proveedor: str, modelo: Optional[str],
                   evaluacion: str = "sin_evaluar", id_caso: Optional[str] = None,
                   fecha_hora: Optional[datetime] = None) -> dict:
    """Una línea del registro: los campos de la consigna C.1 más el destino, el estado y el motivo."""
    if evaluacion not in RESULTADOS:
        raise ValueError(f"resultado desconocido: {evaluacion}")
    dni = resultado._dni
    entrada = {
        "fecha_hora": (fecha_hora or datetime.now()).isoformat(timespec="seconds"),
        "consulta": limpiar(resultado.texto_enviado, dni),   # el texto que vio el modelo: con [DNI]
        "respuesta": limpiar(resultado.respuesta, dni),
        "duracion_seg": round(duracion_seg, 2),
        "destino": resultado.destino,
        "estado": resultado.estado,
        "motivo": limpiar(resultado.motivo, dni),
        "version_prompt": dict(resultado.prompts),
        "proveedor": proveedor,
        "modelo": modelo,
        "resultado": evaluacion,
    }
    if resultado.agente_no_disponible:
        entrada["agente_no_disponible"] = True
    if id_caso:
        entrada["id_caso"] = id_caso
    return entrada


def escribir_registro(entrada: dict, ruta: Path = RUTA_REGISTRO) -> None:
    """Agrega una línea JSON al registro (crea la carpeta si no existe)."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("a", encoding="utf-8") as archivo:
        archivo.write(json.dumps(entrada, ensure_ascii=False) + "\n")


def _falla_inesperada(mensaje: str, error: Exception) -> ResultadoRecorrido:
    """Si algo no previsto rompe el recorrido, la consulta queda para una persona: el programa no se corta."""
    anonimo = reglas.anonimizar_dni(separar_fecha_nacimiento(mensaje, datetime.now().date()).texto)
    return ResultadoRecorrido(
        destino=WORKFLOW, regla="falla inesperada del recorrido", estado=reglas.REVISION_HUMANA,
        motivo=f"error_inesperado: {type(error).__name__}: {error}", respuesta=redactor.ACUSE_REVISION,
        origen_respuesta="PLANTILLA", prompts={}, extraccion=None, texto_enviado=anonimo.texto, detalle=None,
        _dni=anonimo.dni)


def atender(mensaje: str, llm: workflow.LLM, modelo_agente=None, rag: Optional[Callable] = None,
            datos: Optional[dict] = None, *, proveedor: str = "simulacion", modelo: Optional[str] = None,
            esperado: Optional[dict] = None, id_caso: Optional[str] = None,
            registro: Optional[Path] = RUTA_REGISTRO) -> tuple[ResultadoRecorrido, dict]:
    """
    Procesa una consulta, mide cuánto tardó y deja una línea en el registro, pase lo que pase (spec
    trazabilidad-interacciones). `esperado` ({"destino", "estado"}) completa el campo `resultado`;
    `registro=None` no escribe el archivo (solo devuelve la línea).
    """
    inicio = time.perf_counter()
    try:
        resultado = procesar_consulta(mensaje, llm, modelo_agente, rag=rag, datos=datos)
    except Exception as e:   # noqa: BLE001 — una falla no prevista no puede quedar sin registrar ni cortar la demo
        resultado = _falla_inesperada(mensaje, e)
    duracion = time.perf_counter() - inicio
    entrada = armar_registro(resultado, duracion, proveedor, modelo, evaluar(resultado, esperado), id_caso)
    if registro is not None:
        escribir_registro(entrada, registro)
    return resultado, entrada


# ── Recorrido de demostración (design D8) ─────────────────────────────────────

RUTA_DEMO = ENTREGA_4 / "datos" / "recorrido_demo.json"


def cargar_demo() -> list[dict]:
    return json.loads(RUTA_DEMO.read_text(encoding="utf-8"))


def componentes_simulados(caso: dict) -> tuple[workflow.LLM, object, Callable]:
    """
    (llm, modelo del agente, rag) con las respuestas predefinidas del caso, sin API. Usa las mismas simulaciones
    de la E3: llm_simulado y rag_simulado del workflow, y el ModeloGuionado del agente.
    """
    s = caso["simulacion"]
    llm = workflow.llm_simulado([s["extraccion"], s["redaccion"]])
    if s["agente"] is None:
        return llm, None, workflow.rag_simulado(s["rag"])
    modelo = agente.modelo_simulado({"simulacion": s["agente"]})
    return llm, modelo, agente.rag_simulado({"simulacion": s["agente"]})


# ── Consola (design D7) ───────────────────────────────────────────────────────
#   python entrega_4/main.py                     recorrido de demostración (Groq si hay key; si no, simulación)
#   python entrega_4/main.py --simulacion        el recorrido con respuestas simuladas, aunque haya key
#   python entrega_4/main.py "consulta libre"    una consulta suelta contra el LLM real
#   python entrega_4/main.py --interactivo       una consulta por línea, hasta "salir" o una línea vacía
#          --pausa N                             segundos entre llamadas (por defecto 20, como la E3)
#          --registro RUTA                       otro archivo de registro

PAUSA_POR_DEFECTO = workflow.PAUSA_POR_DEFECTO   # 20 s: el límite gratuito de Groq admite ~3 llamadas por minuto
ETIQUETA = {WORKFLOW: "Workflow E3-A", RAG: "RAG E3-B", AGENTE: "Agente E3-C", DERIVACION: "Derivación a una persona"}


@dataclass
class Componentes:
    """Lo que necesita una consulta real: el LLM de extracción y redacción, el modelo del agente y el RAG."""

    llm: workflow.LLM
    modelo_agente: object
    rag: Optional[Callable]
    proveedor: str
    modelo: Optional[str]
    descripcion: str


def componentes_reales(pausa: float) -> Optional[Componentes]:
    """Los componentes con el proveedor del .env, con una sola pausa compartida. None si no hay key."""
    real = workflow.llm_real()
    if real is None:
        return None
    from clinica.config import detectar_proveedor, modelo_de
    proveedor = detectar_proveedor()[0]
    esperar = workflow.crear_espera(pausa)   # una sola espera: cuenta entre extracción, redacción, RAG y agente
    modelo_agente, origen_agente = modelo_del_agente()
    if modelo_agente is not None:
        modelo_agente = agente.ModeloConPausa(modelo_agente, esperar)
    descripcion = real[1] + ("" if modelo_agente is not None else f" · agente no disponible: {origen_agente}")
    return Componentes(workflow.llm_con_pausa(real[0], pausa, esperar), modelo_agente, workflow.rag_con_pausa(esperar),
                       proveedor, modelo_de(proveedor), descripcion)


def imprimir(resultado: ResultadoRecorrido) -> None:
    print(f"   ⇢ Destino: {ETIQUETA[resultado.destino]} ({resultado.regla})")
    if isinstance(resultado.detalle, agente.ResultadoAgente):
        agente.imprimir(resultado.detalle)
    elif isinstance(resultado.detalle, dict):
        workflow.imprimir(resultado.detalle)
    else:
        print(f"   ⇒ ESTADO: {resultado.estado} ({workflow.ocultar_org(resultado.motivo or '')})")
        print(f"   ⇒ Respuesta al paciente: {resultado.respuesta}")
    prompts = ", ".join(f"{k} {v}" for k, v in resultado.prompts.items()) or "ninguno (no se llamó a un LLM)"
    print(f"   · Prompts usados: {prompts}")


def correr_demo(componentes: Optional[Componentes], registro: Optional[Path]) -> int:
    """El recorrido de demostración: cada caso con su destino y estado esperados. Devuelve cuántos coinciden."""
    demo = cargar_demo()
    coinciden = 0
    for caso in demo:
        print(f"── {caso['id']} · {caso['caso']} ──")
        print(f"   Consulta: {caso['mensaje']}")
        if componentes is None:
            llm, modelo_agente, rag = componentes_simulados(caso)
            proveedor, modelo = "simulacion", None
        else:
            c = componentes
            llm, modelo_agente, rag, proveedor, modelo = c.llm, c.modelo_agente, c.rag, c.proveedor, c.modelo
        resultado, entrada = atender(caso["mensaje"], llm, modelo_agente, rag, proveedor=proveedor, modelo=modelo,
                                     esperado=caso["esperado"], id_caso=caso["id"], registro=registro)
        imprimir(resultado)
        ok = entrada["resultado"] == "correcto"
        coinciden += ok
        esperado = caso["esperado"]
        veredicto = "COINCIDE con lo esperado" if ok else \
            f"NO COINCIDE (esperado: {esperado['destino']} · {esperado['estado']})"
        print(f"   ⇒ {veredicto} · {entrada['duracion_seg']:.1f} s\n")
    print(f"Resultado: {coinciden}/{len(demo)} casos con el destino y el estado esperados.")
    if registro is not None:
        print(f"Registro: {len(demo)} líneas agregadas a {registro}")
    return coinciden


def atender_y_mostrar(mensaje: str, c: Componentes, registro: Optional[Path]) -> ResultadoRecorrido:
    resultado, entrada = atender(mensaje, c.llm, c.modelo_agente, c.rag, proveedor=c.proveedor, modelo=c.modelo,
                                 registro=registro)
    imprimir(resultado)
    print(f"   · {entrada['duracion_seg']:.1f} s · registrado como {entrada['resultado']}\n")
    return resultado


def modo_interactivo(c: Componentes, registro: Optional[Path], leer: Callable[[str], str] = input) -> int:
    """Una consulta por línea, hasta "salir" o una línea vacía. Devuelve cuántas se atendieron."""
    print('Escribí la consulta del paciente ("salir" o Enter vacío para terminar).\n')
    atendidas = 0
    while True:
        try:
            linea = leer("Paciente> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not linea or linea.lower() == "salir":
            break
        atender_y_mostrar(linea, c, registro)
        atendidas += 1
    print(f"Fin: {atendidas} consultas atendidas.")
    return atendidas


def main(argv: Optional[list[str]] = None) -> int:
    import argparse
    try:
        sys.stdout.reconfigure(encoding="utf-8")   # la consola de Windows no siempre usa UTF-8
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Entrega 4: recorrido integrado del asistente de la clínica")
    parser.add_argument("mensaje", nargs="*", help="consulta suelta (si se omite, corre el recorrido de demostración)")
    parser.add_argument("--simulacion", action="store_true", help="usar las respuestas simuladas, aunque haya key")
    parser.add_argument("--interactivo", action="store_true", help="una consulta por línea, para la demo en vivo")
    parser.add_argument("--pausa", type=float, default=PAUSA_POR_DEFECTO, help="segundos entre llamadas al LLM")
    parser.add_argument("--registro", type=Path, default=RUTA_REGISTRO, help="archivo .jsonl del registro")
    args = parser.parse_args(argv)

    componentes = None if args.simulacion else componentes_reales(args.pausa)
    origen = componentes.descripcion if componentes else "SIMULACIÓN (respuestas predefinidas, sin API)"
    print(f"Recorrido integrado · extracción {VERSION_EXTRACCION} · redacción {VERSION_REDACCION} · RAG {VERSION_RAG}"
          f" · agente {VERSION_AGENTE} · LLM: {origen}\n")

    if args.mensaje or args.interactivo:
        if componentes is None:
            print("Para una consulta nueva hace falta una API key en el .env (no tiene respuesta simulada). "
                  "Sin key, corré el recorrido de demostración: python entrega_4/main.py --simulacion")
            return 1
        if args.interactivo:
            modo_interactivo(componentes, args.registro)
        else:
            atender_y_mostrar(" ".join(args.mensaje), componentes, args.registro)
        return 0

    correr_demo(componentes, args.registro)
    return 0


if __name__ == "__main__":
    sys.exit(main())
