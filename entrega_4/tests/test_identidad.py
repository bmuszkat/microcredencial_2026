"""Identidad con DNI y fecha de nacimiento (design D8 de entrega-4-matriz-y-cierre; spec recorrido-integrado)."""

import json
from datetime import date

import pytest

import agente as ag
import herramientas
import main
import workflow as w
from ayuda import con_fecha_de_nacimiento
from main import AGENTE, WORKFLOW, procesar_consulta
from reglas import COMPLETADO, PENDIENTE, REVISION_HUMANA

LOTE = {c["id"]: c for c in json.loads(w.RUTA_LOTE.read_text(encoding="utf-8"))}
A1 = {c["id"]: c for c in ag.cargar_lote()}["A1"]
EXTRACCION_A1 = {"intenciones": ["modificar_turno"], "dni": None, "profesional": "Dra. López",
                 "fecha_turno_actual": "jueves a las 15 hs", "fecha_deseada": "viernes a la mañana", "estudio": None}
REFERENCIA = herramientas.ahora().date()


@pytest.fixture
def datos():
    return herramientas.cargar_datos()


class LLMGrabador:
    def __init__(self, respuestas):
        self.responder = w.llm_simulado(respuestas)
        self.llamadas = []

    def __call__(self, system, usuario):
        self.llamadas.append((system, usuario))
        return self.responder(system, usuario)


class ModeloQueNoSeLlama:
    def bind_tools(self, *_, **__):
        return self

    def invoke(self, *_, **__):
        raise AssertionError("el agente no tenía que llamarse")


def caso_del_workflow(caso_id, mensaje, datos):
    s = LOTE[caso_id]["simulacion"]
    llm = LLMGrabador([s["extraccion"], s["redaccion"]])
    return procesar_consulta(mensaje, llm, ModeloQueNoSeLlama(), rag=w.rag_simulado(s["rag"]), datos=datos), llm


W8 = LOTE["W8"]["mensaje"]   # Marta Gómez (DNI 25.678.901, nacida el 02/09/1976) pide pasar su turno de mañana


# ── La fecha de nacimiento sale del mensaje ────────────────────────────────────

@pytest.mark.parametrize("mensaje, fecha", [
    ("Soy Juan, nací el 14/05/1983.", date(1983, 5, 14)),
    ("Soy Juan, nací el 14-05-1983", date(1983, 5, 14)),
    ("Fecha de nacimiento: 2.9.1976, DNI 25.678.901", date(1976, 9, 2)),
    ("Nací el 14 de mayo de 1983 y quiero cancelar", date(1983, 5, 14)),
    ("nací el 2 de Septiembre del 1976", date(1976, 9, 2)),
])
def test_detecta_la_fecha_y_la_reemplaza(mensaje, fecha):
    r = main.separar_fecha_nacimiento(mensaje, REFERENCIA)
    assert r.fecha == fecha and r.encontradas == 1
    assert main.MARCA_FECHA_NACIMIENTO in r.texto
    assert "1983" not in r.texto and "1976" not in r.texto


@pytest.mark.parametrize("mensaje", ["Quiero cancelar mi turno del 3/12 con la Dra. Ríos.",
                                     "¿Tienen lugar el 27/11/2026?", "Soy Juan, DNI 30.123.456.", "Llego a las 9.30"])
def test_no_toca_fechas_de_turno_ni_otros_numeros(mensaje):
    r = main.separar_fecha_nacimiento(mensaje, REFERENCIA)
    assert r.texto == mensaje and r.fecha is None and r.encontradas == 0


def test_con_dos_fechas_no_elige_ninguna():
    r = main.separar_fecha_nacimiento("Nací el 14/05/1983, mi esposa el 02/09/1976", REFERENCIA)
    assert r.fecha is None and r.encontradas == 2 and "1983" not in r.texto and "1976" not in r.texto


def test_fecha_imposible_se_oculta_pero_no_sirve():
    r = main.separar_fecha_nacimiento("Nací el 31/02/1983", REFERENCIA)
    assert r.fecha is None and r.encontradas == 1 and "31/02" not in r.texto


# ── Escenarios de la spec ──────────────────────────────────────────────────────

def test_fecha_que_coincide_sigue_igual_que_antes(datos):
    r, _ = caso_del_workflow("W8", con_fecha_de_nacimiento(W8), datos)
    assert r.destino == WORKFLOW and r.estado == LOTE["W8"]["esperado"]["estado_global"]
    assert r.motivo != "falta_fecha_nacimiento"


def test_falta_la_fecha_queda_pendiente_sin_mostrar_el_turno(datos):
    r, llm = caso_del_workflow("W8", W8, datos)
    assert (r.estado, r.motivo) == (PENDIENTE, "falta_fecha_nacimiento")
    assert r.respuesta == main.PEDIR_FECHA_NACIMIENTO and r.origen_respuesta == "PLANTILLA"
    assert "25/11" not in r.respuesta and "Ruiz" not in r.respuesta
    assert len(llm.llamadas) == 1   # solo la extracción: no se redacta con los datos del turno


def test_la_fecha_no_coincide_va_a_revision_sin_mostrar_el_turno(datos):
    r, llm = caso_del_workflow("W8", W8 + " Nací el 14/05/1983.", datos)   # la fecha de Juan con el DNI de Marta
    assert (r.estado, r.motivo) == (REVISION_HUMANA, "identidad_no_verificada")
    assert r.respuesta == main.redactor.ACUSE_REVISION
    assert "25/11" not in r.respuesta and "Ruiz" not in r.respuesta and "fecha" not in r.respuesta.lower()
    assert len(llm.llamadas) == 1


def test_disponibilidad_con_dni_no_pide_la_fecha(datos):
    mensaje = "Soy Juan, DNI 30.123.456. " + LOTE["W2"]["mensaje"]
    r, _ = caso_del_workflow("W2", mensaje, datos)
    assert r.estado == COMPLETADO and r.motivo != "falta_fecha_nacimiento"


def test_sin_dni_sigue_el_flujo_de_la_e3(datos):
    r, _ = caso_del_workflow("W4", LOTE["W4"]["mensaje"], datos)   # "Quiero cambiar el turno que tengo"
    assert r.estado == PENDIENTE and r.motivo != "falta_fecha_nacimiento"


def test_dni_fuera_del_padron_sigue_el_flujo_de_la_e3(datos):
    r, _ = caso_del_workflow("W3", LOTE["W3"]["mensaje"], datos)   # DNI 40.111.222: no está en el padrón
    assert r.estado == REVISION_HUMANA and r.motivo != "identidad_no_verificada"


def test_el_agente_no_se_llama_sin_la_fecha(datos):
    llm = LLMGrabador([EXTRACCION_A1])
    r = procesar_consulta(A1["mensaje"], llm, ModeloQueNoSeLlama(), rag=None, datos=datos)
    assert r.destino == AGENTE and (r.estado, r.motivo) == (PENDIENTE, "falta_fecha_nacimiento")


def test_el_agente_se_frena_si_la_fecha_no_coincide(datos):
    llm = LLMGrabador([EXTRACCION_A1])
    r = procesar_consulta(A1["mensaje"] + " Nací el 02/09/1976.", llm, ModeloQueNoSeLlama(), rag=None, datos=datos)
    assert (r.estado, r.motivo) == (REVISION_HUMANA, "identidad_no_verificada")


# ── La fecha no llega a ningún modelo ni al registro ──────────────────────────

def test_la_fecha_no_sale_hacia_la_extraccion_ni_el_agente(datos):
    llm = LLMGrabador([EXTRACCION_A1])
    modelo = ag.modelo_simulado(A1)
    r = procesar_consulta(con_fecha_de_nacimiento(A1["mensaje"]), llm, modelo, rag=ag.rag_simulado(A1), datos=datos)
    assert r.destino == AGENTE and r.motivo == "actuador_interceptado"
    assert all("14/05/1983" not in u for _, u in llm.llamadas)
    for mensajes in modelo.recibidos:
        assert all("14/05/1983" not in ag.texto_de(m) and "1983" not in ag.texto_de(m) for m in mensajes)
    assert main.MARCA_FECHA_NACIMIENTO in r.texto_enviado


def test_la_fecha_no_queda_en_el_registro(datos, tmp_path):
    s = LOTE["W8"]["simulacion"]
    ruta = tmp_path / "registro.jsonl"
    main.atender(con_fecha_de_nacimiento(W8), w.llm_simulado([s["extraccion"], s["redaccion"]]), None,
                 rag=None, datos=datos, registro=ruta)
    linea = ruta.read_text(encoding="utf-8")
    assert "02/09/1976" not in linea and "1976" not in linea
    assert main.MARCA_FECHA_NACIMIENTO in json.loads(linea)["consulta"]
