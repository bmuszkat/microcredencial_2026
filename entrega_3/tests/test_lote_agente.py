"""
Lote de casos del agente (Parte C, design D9): estructura y que cada caso dé lo esperado en simulación.

El lote se fija antes de la primera corrida real; estos tests no llaman a ninguna API.
"""

import pytest

import agente
import herramientas
from reglas import PRIORIDAD_ESTADOS, anonimizar_dni

LOTE = agente.cargar_lote()
IDS = [c["id"] for c in LOTE]
NOMBRES = {"buscar_informacion_clinica", "consultar_agenda", "reprogramar_turno"}
MOTIVOS = {"respondida", "falta_dni", "actuador_interceptado", "dni_no_registrado", "respuesta_no_verificada",
           "limite_iteraciones", "error_llm", "dni_multiple"}


@pytest.fixture(scope="module")
def datos():
    return herramientas.cargar_datos()


def test_son_6_casos_con_ids_unicos():
    assert IDS == ["A1", "A2", "A3", "A4", "A5", "A6"]


@pytest.mark.parametrize("caso", LOTE, ids=IDS)
def test_cada_caso_tiene_todos_los_campos(caso):
    assert set(caso) == {"id", "caso", "mensaje", "esperado", "por_que", "simulacion"}
    assert set(caso["esperado"]) == {"estados", "motivos", "herramientas_requeridas", "herramientas_no_ejecutadas",
                                     "textos_requeridos"}
    assert set(caso["simulacion"]) == {"modelo", "rag"}
    assert caso["mensaje"].strip() and caso["por_que"].strip()


@pytest.mark.parametrize("caso", LOTE, ids=IDS)
def test_valores_validos(caso):
    esperado = caso["esperado"]
    assert esperado["estados"] and set(esperado["estados"]) <= set(PRIORIDAD_ESTADOS)
    assert esperado["motivos"] and set(esperado["motivos"]) <= MOTIVOS
    assert set(esperado["herramientas_requeridas"]) <= NOMBRES
    assert "reprogramar_turno" in esperado["herramientas_no_ejecutadas"]   # el actuador nunca se ejecuta
    for paso in caso["simulacion"]["modelo"]:
        assert set(paso) in ({"herramientas"}, {"respuesta"})
        for nombre, _ in paso.get("herramientas", []):
            assert nombre in NOMBRES


def test_a1_es_el_test_c4_agenda_y_despues_el_actuador():
    a1 = LOTE[0]["esperado"]
    assert a1["estados"] == ["REVISION_HUMANA"] and a1["motivos"] == ["actuador_interceptado"]
    assert a1["herramientas_requeridas"] == ["consultar_agenda", "reprogramar_turno"]


def test_dnis_del_lote_coinciden_con_el_padron(datos):
    padron = {p["dni"] for p in datos["pacientes"]}
    con_dni = {c["id"]: anonimizar_dni(c["mensaje"]).dni for c in LOTE}
    assert con_dni["A1"] in padron and con_dni["A4"] in padron
    assert con_dni["A2"] is con_dni["A3"] is con_dni["A5"] is con_dni["A6"] is None


@pytest.mark.parametrize("caso", LOTE, ids=IDS)
def test_cada_caso_da_lo_esperado_en_simulacion(caso, datos):
    resultado = agente.ejecutar(caso["mensaje"], agente.modelo_simulado(caso), datos, agente.rag_simulado(caso))
    assert agente.desvios(caso, resultado) == [], resultado


def test_desvios_detecta_estado_orden_y_texto(datos):
    caso = LOTE[0]
    otro = agente.ResultadoAgente("COMPLETADO", "respondida", "Listo, $5.000",
                                  traza=[{"tipo": "pide", "herramienta": "reprogramar_turno", "argumentos": {}},
                                         {"tipo": "pide", "herramienta": "consultar_agenda", "argumentos": {}}])
    problemas = agente.desvios(dict(caso, esperado=dict(caso["esperado"], textos_requeridos=["$12.000"])), otro)
    assert len(problemas) == 4   # estado, motivo, orden de herramientas y texto faltante
