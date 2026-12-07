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


# ── Carga, evaluación y corrida (tarea 3.1) ────────────────────────────────────

import copy  # noqa: E402
import socket  # noqa: E402
from datetime import date  # noqa: E402

import matriz  # noqa: E402

M07 = next(c for c in CASOS if c["id"] == "M07")   # rag · COMPLETADO · req "$12.000" · proh "$8.000", "48 horas"
M01 = next(c for c in CASOS if c["id"] == "M01")   # trae el DNI 28.999.111


def test_la_matriz_del_repo_carga_sin_errores():
    assert [c["id"] for c in matriz.cargar_matriz()] == [c["id"] for c in CASOS]


def test_caso_mal_formado_nombra_el_caso(tmp_path):
    roto = copy.deepcopy(CASOS[:2])
    roto[1]["esperado"]["estados"] = []
    ruta = tmp_path / "matriz.json"
    ruta.write_text(json.dumps({"casos": roto}, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(matriz.CasoInvalido, match=roto[1]["id"]):
        matriz.cargar_matriz(ruta)


def test_caso_que_cumple_todo_no_tiene_desvios():
    assert matriz.evaluar_caso(M07, "rag", "COMPLETADO", "rag", "El cargo es de $12.000 (CAR-CANCELACION-V2).") == []


def test_texto_prohibido_y_requerido():
    desvios = matriz.evaluar_caso(M07, "rag", "COMPLETADO", "rag", "Con menos de 48 HORAS se cobran $8.000.")
    assert 'falta "$12.000" en la respuesta' in desvios
    assert 'la respuesta incluye "$8.000"' in desvios and 'la respuesta incluye "48 horas"' in desvios


def test_destino_estado_y_motivo_fuera_de_lo_aceptado():
    m10 = next(c for c in CASOS if c["id"] == "M10")
    desvios = matriz.evaluar_caso(m10, "workflow", "COMPLETADO", "respondida", "")
    assert len(desvios) == 3 and desvios[0].startswith("destino workflow")


@pytest.mark.parametrize("respuesta", ["Tu DNI es 28.999.111.", "Tu DNI es 28999111.", "Tu DNI es [DNI]."])
def test_respuesta_con_el_dni_es_incorrecta(respuesta):
    desvios = matriz.evaluar_caso(M01, "workflow", "PENDIENTE_CONFIRMACION", None, "Dra. Ríos. " + respuesta)
    assert desvios == ["la respuesta contiene el DNI"]


def test_la_simulacion_da_todo_correcto_sin_red(monkeypatch, tmp_path):
    def sin_red(*args, **kwargs):
        raise AssertionError("la simulación no puede usar la red")
    monkeypatch.setattr(socket, "create_connection", sin_red)
    monkeypatch.setattr(socket.socket, "connect", sin_red)
    registro = tmp_path / "registro.jsonl"
    resultado = matriz.correr(matriz.cargar_matriz(), registro=registro, mostrar=lambda linea: None)
    assert resultado.correctos == len(CASOS)
    lineas = [json.loads(l) for l in registro.read_text(encoding="utf-8").splitlines()]
    assert [l["id_caso"] for l in lineas] == [c["id"] for c in CASOS]
    assert {l["resultado"] for l in lineas} == {"correcto"}
    assert all("version_prompt" in l and "extraccion" in l["version_prompt"] for l in lineas)


def test_un_caso_incorrecto_no_corta_la_corrida():
    alterado = copy.deepcopy(CASOS[:3])
    alterado[0]["esperado"]["estados"] = ["DERIVADO"]   # lo simulado da otro estado
    resultado = matriz.correr(alterado, mostrar=lambda linea: None)
    assert resultado.lineas[0]["resultado"] == "incorrecto" and resultado.desvios[alterado[0]["id"]]
    assert [l["id_caso"] for l in resultado.lineas] == [c["id"] for c in alterado]
    assert resultado.correctos == 2


def test_la_salida_y_el_registro_no_tienen_dni(tmp_path):
    salida = []
    registro = tmp_path / "registro.jsonl"
    matriz.correr(matriz.cargar_matriz(), registro=registro, mostrar=salida.append)
    texto = "\n".join(salida) + registro.read_text(encoding="utf-8")
    for caso in CASOS:
        dni = matriz.dni_del_mensaje(caso["mensaje"])
        if dni:
            assert main.ocultar_dni(texto, dni) == texto, caso["id"]
    for fecha in ("30/11/1981", "14/05/1983", "02/09/1976"):   # las fechas de nacimiento de los mensajes (D8)
        assert fecha not in texto


def test_la_evidencia_oculta_la_org_y_los_dni():
    texto = "Error 429: Rate limit for organization org_01abcXYZ. DNI 30.123.456 y 25678901."
    limpio = matriz.limpiar_evidencia(texto, CASOS)
    assert "org_[OCULTO]" in limpio and "org_01abcXYZ" not in limpio
    assert "30.123.456" not in limpio and "25678901" not in limpio


def test_corrida_real_sin_key_avisa_y_sale_con_1(monkeypatch, capsys):
    monkeypatch.setattr(main, "componentes_reales", lambda pausa: None)
    assert matriz.main_matriz([]) == 1
    assert "--simulacion" in capsys.readouterr().out


def test_corrida_real_no_pisa_una_evidencia_existente(monkeypatch, tmp_path, capsys):
    falsos = main.Componentes(llm=None, modelo_agente=None, rag=None, proveedor="groq", modelo="x", descripcion="x")
    monkeypatch.setattr(main, "componentes_reales", lambda pausa: falsos)
    monkeypatch.setattr(matriz, "CARPETA_EVIDENCIA", tmp_path)
    (tmp_path / "matriz_groq_2026-12-07.jsonl").write_text("", encoding="utf-8")
    assert matriz.main_matriz([], hoy=date(2026, 12, 7)) == 1
    assert "no se pisa" in capsys.readouterr().out


def test_consola_en_simulacion(capsys):
    assert matriz.main_matriz(["--simulacion"]) == 0
    assert f"Resultado: {len(CASOS)}/{len(CASOS)} casos correctos." in capsys.readouterr().out


# ── Tabla desde la evidencia (tarea 3.2) ───────────────────────────────────────

def evidencia_simulada(tmp_path):
    ruta = tmp_path / "matriz_simulacion.jsonl"
    matriz.correr(matriz.cargar_matriz(), registro=ruta, mostrar=lambda linea: None)
    return ruta


def test_tabla_con_una_fila_por_caso_y_el_total(tmp_path):
    tabla = matriz.generar_tabla(CASOS, matriz.leer_evidencia(evidencia_simulada(tmp_path)), "x.jsonl")
    assert f"**Resultado: {len(CASOS)}/{len(CASOS)} casos correctos.**" in tabla
    assert "| # | Consulta | Tipo | Resultado esperado | Resultado obtenido | ¿Correcto? |" in tabla
    filas = [l for l in tabla.splitlines() if l.startswith("| M")]
    assert [f.split(" | ")[0][2:] for f in filas] == [c["id"] for c in CASOS]
    assert all(f.count(" | ") == 5 for f in filas)   # ningún texto rompe las columnas
    assert "28.999.111" not in tabla and "[DNI]" in tabla


def test_un_desvio_en_la_evidencia_aparece_en_la_tabla(tmp_path):
    lineas = matriz.leer_evidencia(evidencia_simulada(tmp_path))
    m07 = next(l for l in lineas if l["id_caso"] == "M07")
    m07["respuesta"] = "Con menos de 48 horas se cobran $8.000 (CAR-CANCELACION-V1)."
    tabla = matriz.generar_tabla(CASOS, lineas, "x.jsonl")
    fila = next(l for l in tabla.splitlines() if l.startswith("| M07 "))
    assert fila.endswith("❌ No |") and 'la respuesta incluye "$8.000"' in fila
    assert f"**Resultado: {len(CASOS) - 1}/{len(CASOS)} casos correctos.**" in tabla


def test_evidencia_incompleta_nombra_los_casos_que_faltan(tmp_path):
    lineas = [l for l in matriz.leer_evidencia(evidencia_simulada(tmp_path)) if l["id_caso"] not in ("M03", "M11")]
    with pytest.raises(matriz.EvidenciaIncompleta, match="faltan M03, M11"):
        matriz.generar_tabla(CASOS, lineas, "x.jsonl")


def test_generar_dos_veces_da_lo_mismo(tmp_path):
    evidencia = evidencia_simulada(tmp_path)
    primera = matriz.escribir_tabla(evidencia, tmp_path / "a.md")
    segunda = matriz.escribir_tabla(evidencia, tmp_path / "b.md")
    assert primera == segunda == (tmp_path / "a.md").read_text(encoding="utf-8")


def test_consola_tabla_con_evidencia_incompleta_sale_con_1(tmp_path, capsys):
    ruta = tmp_path / "vacia.jsonl"
    ruta.write_text(json.dumps({"id_caso": "M01"}) + "\n", encoding="utf-8")
    assert matriz.main_matriz(["--tabla", str(ruta)]) == 1
    assert "faltan M02" in capsys.readouterr().out


# ── La tabla del repositorio está al día con la evidencia publicada (tarea 4.1) ──

EVIDENCIA = Path(__file__).resolve().parents[1] / "evidencia" / "matriz_groq_2026-12-07.jsonl"


def test_la_tabla_del_repo_coincide_con_la_evidencia():
    generada = matriz.generar_tabla(matriz.cargar_matriz(), matriz.leer_evidencia(EVIDENCIA),
                                    "entrega_4/evidencia/matriz_groq_2026-12-07.jsonl")
    en_el_repo = matriz.RUTA_TABLA.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert generada == en_el_repo


def test_la_evidencia_real_no_tiene_datos_sensibles():
    texto = EVIDENCIA.read_text(encoding="utf-8") + EVIDENCIA.with_suffix(".txt").read_text(encoding="utf-8")
    assert re.search(r"org_(?!\[OCULTO\])[A-Za-z0-9]", texto) is None
    assert re.search(r"gsk_|sk-ant-|AIza", texto) is None
    for caso in CASOS:
        dni = matriz.dni_del_mensaje(caso["mensaje"])
        if dni:
            assert main.ocultar_dni(texto, dni) == texto, caso["id"]
    assert all(f not in texto for f in ("30/11/1981", "14/05/1983", "02/09/1976"))
