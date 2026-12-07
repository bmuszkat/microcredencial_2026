"""El registro de trazabilidad (design D6, spec trazabilidad-interacciones, consigna C.1). Sin API."""

import inspect
import json
from datetime import datetime

import pytest

import agente as ag
import herramientas
import main
import workflow as w
from ayuda import con_fecha_de_nacimiento
from main import AGENTE, RAG, WORKFLOW, atender

LOTE_WORKFLOW = {c["id"]: c for c in json.loads(w.RUTA_LOTE.read_text(encoding="utf-8"))}
CASO_A1 = {c["id"]: c for c in ag.cargar_lote()}["A1"]
EXTRACCION_A1 = {"intenciones": ["modificar_turno"], "dni": None, "profesional": "Dra. López",
                 "fecha_turno_actual": "jueves a las 15 hs", "fecha_deseada": "viernes a la mañana", "estudio": None}
CAMPOS = {"fecha_hora", "consulta", "respuesta", "duracion_seg", "destino", "estado", "motivo", "version_prompt",
          "proveedor", "modelo", "resultado"}


@pytest.fixture
def datos():
    return herramientas.cargar_datos()


@pytest.fixture
def ruta(tmp_path):
    return tmp_path / "registro" / "interacciones.jsonl"


def lineas(ruta) -> list[dict]:
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines()]


def atender_caso(caso_id: str, datos, ruta, **kwargs):
    caso = LOTE_WORKFLOW[caso_id]
    s = caso["simulacion"]
    return atender(con_fecha_de_nacimiento(caso["mensaje"]), w.llm_simulado([s["extraccion"], s["redaccion"]]), None,
                   rag=w.rag_simulado(s["rag"]), datos=datos, registro=ruta, **kwargs)


def atender_a1(datos, ruta, **kwargs):
    return atender(con_fecha_de_nacimiento(CASO_A1["mensaje"]), w.llm_simulado([EXTRACCION_A1]), ag.modelo_simulado(CASO_A1),
                   rag=ag.rag_simulado(CASO_A1), datos=datos, registro=ruta, **kwargs)


def llm_caido(mensaje_de_error: str):
    def llamar(system, usuario):
        raise ConnectionError(mensaje_de_error)
    return llamar


# ── Un registro por interacción ───────────────────────────────────────────────

def test_consulta_completada_agrega_una_linea_json(datos, ruta):
    resultado, entrada = atender_caso("W2", datos, ruta)
    assert resultado.estado == "COMPLETADO"
    assert lineas(ruta) == [entrada]


def test_cada_consulta_agrega_su_propia_linea(datos, ruta):
    atender_caso("W2", datos, ruta)
    atender_caso("W10", datos, ruta)
    atender_a1(datos, ruta)
    assert [e["destino"] for e in lineas(ruta)] == [WORKFLOW, RAG, AGENTE]


def test_consulta_que_falla_en_la_api_igual_se_registra(datos, ruta):
    resultado, _ = atender("¿Hay lugar el viernes?", llm_caido("sin red"), None, rag=None, datos=datos, registro=ruta)
    [entrada] = lineas(ruta)
    assert entrada["estado"] == "REVISION_HUMANA" == resultado.estado
    assert entrada["motivo"].startswith("COMUNICACION")


def test_una_falla_inesperada_del_recorrido_se_registra_sin_cortar(datos, ruta, monkeypatch):
    def rompe(*_, **__):
        raise KeyError("algo que no estaba previsto")
    monkeypatch.setattr(main, "procesar_consulta", rompe)
    resultado, _ = atender("Hola, DNI 30.123.456, ¿hay lugar?", llm_caido("no se llama"), datos=datos, registro=ruta)
    [entrada] = lineas(ruta)
    assert resultado.estado == entrada["estado"] == "REVISION_HUMANA"
    assert entrada["motivo"].startswith("error_inesperado")
    assert "30.123.456" not in json.dumps(entrada, ensure_ascii=False)


def test_sin_ruta_no_se_escribe_nada(datos, tmp_path):
    _, entrada = atender_caso("W2", datos, None)
    assert entrada["destino"] == WORKFLOW
    assert list(tmp_path.iterdir()) == []


# ── Campos del registro ───────────────────────────────────────────────────────

def test_la_linea_tiene_todos_los_campos(datos, ruta):
    _, entrada = atender_caso("W2", datos, ruta, proveedor="groq", modelo="openai/gpt-oss-20b")
    assert CAMPOS <= set(entrada)
    assert entrada["proveedor"] == "groq"
    assert entrada["modelo"] == "openai/gpt-oss-20b"
    assert isinstance(entrada["duracion_seg"], float) and entrada["duracion_seg"] >= 0
    datetime.fromisoformat(entrada["fecha_hora"])
    assert entrada["respuesta"]


def test_versiones_del_prompt_cuando_va_al_agente(datos, ruta):
    _, entrada = atender_a1(datos, ruta)
    assert entrada["destino"] == AGENTE
    assert entrada["version_prompt"] == {"extraccion": "v4", "agente": "agente_v1"}


def test_versiones_del_prompt_de_una_pregunta_informativa(datos, ruta):
    _, entrada = atender_caso("W10", datos, ruta)
    assert entrada["destino"] == RAG
    assert entrada["version_prompt"] == {"extraccion": "v4", "rag": "rag_v1"}


def test_consulta_suelta_queda_sin_evaluar(datos, ruta):
    _, entrada = atender_caso("W2", datos, ruta)
    assert entrada["resultado"] == "sin_evaluar"
    assert "id_caso" not in entrada


def test_consulta_comparada_con_lo_esperado(datos, ruta):
    _, bien = atender_caso("W2", datos, ruta, esperado={"destino": WORKFLOW, "estado": "COMPLETADO"}, id_caso="D1")
    _, mal = atender_caso("W2", datos, ruta, esperado={"destino": RAG, "estado": "COMPLETADO"}, id_caso="D9")
    assert (bien["resultado"], bien["id_caso"]) == ("correcto", "D1")
    assert mal["resultado"] == "incorrecto"


def test_agente_no_disponible_queda_registrado(datos, ruta):
    _, entrada = atender(con_fecha_de_nacimiento(CASO_A1["mensaje"]), w.llm_simulado([EXTRACCION_A1]), None, rag=None, datos=datos,
                         registro=ruta)
    assert entrada["destino"] == WORKFLOW
    assert entrada["agente_no_disponible"] is True


def test_resultado_desconocido_es_un_error():
    with pytest.raises(ValueError):
        main.armar_registro(None, 0, "simulacion", None, evaluacion="mas_o_menos")


# ── Sin datos personales en claro ─────────────────────────────────────────────

def test_consulta_con_dni_no_deja_el_dni_en_el_registro(datos, ruta):
    atender_a1(datos, ruta)
    atender_caso("W1", datos, ruta)
    texto = ruta.read_text(encoding="utf-8")
    assert "30123456" not in texto and "30.123.456" not in texto
    assert all("[DNI]" in e["consulta"] for e in lineas(ruta))


def test_el_dni_en_la_respuesta_se_reemplaza(datos, ruta):
    resultado, _ = atender_caso("W1", datos, None)
    resultado.respuesta = "Juan, tu DNI 30.123.456 (o 30123456) quedó registrado."
    entrada = main.armar_registro(resultado, 1.0, "simulacion", None)
    assert entrada["respuesta"] == "Juan, tu DNI [DNI] (o [DNI]) quedó registrado."


@pytest.mark.parametrize("texto,esperado", [
    ("DNI 30.123.456", "DNI [DNI]"),
    ("DNI 30123456.", "DNI [DNI]."),
    ("DNI 30 123 456", "DNI [DNI]"),
    ("el 130123456 es otro número", "el 130123456 es otro número"),
    ("sin documento", "sin documento"),
])
def test_ocultar_dni(texto, esperado):
    assert main.ocultar_dni(texto, "30123456") == esperado


def test_error_429_con_el_id_de_organizacion(datos, ruta):
    atender("¿Hay lugar el viernes?", llm_caido("429 Rate limit reached for org_01abcXYZ in model"), None,
            datos=datos, registro=ruta)
    texto = ruta.read_text(encoding="utf-8")
    assert "org_01abcXYZ" not in texto
    assert "org_[OCULTO]" in texto


# ── Ubicación del registro ────────────────────────────────────────────────────

def test_archivo_elegido(datos, ruta):
    atender_caso("W2", datos, ruta)
    assert ruta.exists()
    assert ruta != main.RUTA_REGISTRO


def test_por_defecto_va_a_una_carpeta_que_no_se_sube():
    assert inspect.signature(atender).parameters["registro"].default == main.RUTA_REGISTRO
    assert main.RUTA_REGISTRO.parent == main.ENTREGA_4 / "registro"
    ignorado = (main.RAIZ / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "entrega_4/registro/" in ignorado
