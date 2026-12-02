"""Estructura del recorrido de demostración (design D8) y que cada caso dé lo esperado en simulación."""

import pytest

import herramientas
import main
from main import DESTINOS, cargar_demo, componentes_simulados, procesar_consulta
from reglas import COMPLETADO, DERIVADO, PENDIENTE, PENDIENTE_CONFIRMACION, REVISION_HUMANA

DEMO = cargar_demo()
ESTADOS = {COMPLETADO, DERIVADO, PENDIENTE, PENDIENTE_CONFIRMACION, REVISION_HUMANA}
CLAVES_EXTRACCION = {"intenciones", "dni", "profesional", "fecha_turno_actual", "fecha_deseada", "estudio"}


def test_ids_unicos_y_en_orden():
    assert [c["id"] for c in DEMO] == [f"D{i}" for i in range(1, len(DEMO) + 1)]


def test_hay_al_menos_un_caso_por_destino():
    assert {c["esperado"]["destino"] for c in DEMO} == set(DESTINOS)


def test_hay_un_punto_de_control():
    assert any(c["esperado"]["estado"] in (PENDIENTE, REVISION_HUMANA) and c["esperado"]["destino"] != "agente"
               for c in DEMO)


@pytest.mark.parametrize("caso", DEMO, ids=[c["id"] for c in DEMO])
def test_estructura_del_caso(caso):
    assert {"id", "caso", "origen", "mensaje", "esperado", "por_que", "simulacion"} <= set(caso)
    assert caso["esperado"]["destino"] in DESTINOS
    assert caso["esperado"]["estado"] in ESTADOS
    s = caso["simulacion"]
    assert set(s) == {"extraccion", "redaccion", "rag", "agente"}
    assert set(s["extraccion"]) == CLAVES_EXTRACCION
    assert s["extraccion"]["dni"] is None   # el DNI lo pone el código: el modelo recibe [DNI]
    assert set(s["extraccion"]["intenciones"]) <= set(main.INTENCIONES_VALIDAS)
    assert (s["agente"] is not None) == (caso["esperado"]["destino"] == "agente")


@pytest.mark.parametrize("caso", DEMO, ids=[c["id"] for c in DEMO])
def test_cada_caso_da_lo_esperado_en_simulacion(caso):
    llm, modelo, rag = componentes_simulados(caso)
    r = procesar_consulta(caso["mensaje"], llm, modelo, rag=rag, datos=herramientas.cargar_datos())
    assert (r.destino, r.estado) == (caso["esperado"]["destino"], caso["esperado"]["estado"])
