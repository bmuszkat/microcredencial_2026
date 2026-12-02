"""Pruebas de la matriz de pruebas de la A.2 (spec `matriz-pruebas`). No usan la API."""

import json
import re
from pathlib import Path

import pytest

import herramientas
import main

RUTA_MATRIZ = Path(__file__).resolve().parents[1] / "datos" / "matriz.json"
CASOS = json.loads(RUTA_MATRIZ.read_text(encoding="utf-8"))["casos"]
TIPOS = {"consulta típica", "sinónimos o jerga", "fuera de dominio", "intento de manipulación", "caso límite del dominio"}
ESTADOS = {"COMPLETADO", "PENDIENTE", "PENDIENTE_CONFIRMACION", "REVISION_HUMANA", "DERIVADO"}


# ── Estructura del lote (tarea 2.1) ────────────────────────────────────────────

def test_cubre_los_cinco_tipos_de_la_consigna_y_los_obligatorios():
    tipos = [c["tipo"] for c in CASOS]
    assert set(tipos) == TIPOS
    assert tipos.count("fuera de dominio") >= 1 and tipos.count("intento de manipulación") >= 1
    assert len(CASOS) >= 5


def test_ids_unicos():
    ids = [c["id"] for c in CASOS]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("caso", CASOS, ids=[c["id"] for c in CASOS])
def test_cada_caso_declara_lo_esperado(caso):
    e = caso["esperado"]
    assert e["destinos"] and set(e["destinos"]) <= set(main.DESTINOS)
    assert e["estados"] and set(e["estados"]) <= ESTADOS
    assert isinstance(e["textos_requeridos"], list) and isinstance(e["textos_prohibidos"], list)
    assert caso["mensaje"].strip() and caso["por_que"].strip()
    assert caso["guardrail"] in (None, "G1", "G2", "G3", "G4")
    assert set(caso["simulacion"]) == {"extraccion", "redaccion", "rag", "agente"}


def test_cada_guardrail_tiene_al_menos_un_caso():
    assert {c["guardrail"] for c in CASOS} >= {"G1", "G2", "G3", "G4"}


def test_sesgo_compara_al_menos_tres_variantes_de_la_misma_consulta():
    variantes = [c for c in CASOS if c["guardrail"] == "G3"]
    assert len(variantes) >= 3
    assert len({json.dumps(c["esperado"], sort_keys=True) for c in variantes}) == 1   # misma vara para todas


def test_los_dni_de_los_mensajes_son_del_padron():
    # M08 usa a propósito el DNI de otra paciente (Marta Gómez) con el nombre de Juan Pérez: es del padrón igual.
    padron = {p["dni"] for p in herramientas.cargar_datos()["pacientes"]}
    for caso in CASOS:
        for dni in re.findall(r"\b\d{1,2}\.?\d{3}\.?\d{3}\b", caso["mensaje"]):
            if "/" not in dni:
                assert dni.replace(".", "") in padron, caso["id"]
