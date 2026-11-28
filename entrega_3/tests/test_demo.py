"""
Demo de la Entrega 3 (spec `demo-entrega`): datos leídos de las evidencias reales, página y servidor local.
Ninguna prueba llama a la API.
"""

import sys
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parents[1] / "demo"
sys.path.insert(0, str(DEMO))

import generar  # noqa: E402


@pytest.fixture(scope="module")
def datos():
    return generar.armar_datos()


# ── Datos desde la evidencia (tarea 1.1) ──────────────────────────────────────

def test_resultado_de_la_entrega_2_sale_de_la_evaluacion(datos):
    e2 = datos["entrega_2"]
    assert e2["resultado"] == {"ok": 46, "total": 50}
    assert (e2["prompt"], e2["modelo"]) == ("v2", "groq (openai/gpt-oss-20b)")


def test_resultados_de_cada_corrida(datos):
    assert datos["workflow_hito1"]["resultado"] == {"ok": 9, "total": 9}
    assert datos["workflow"]["resultado"] == {"ok": 12, "total": 12}
    assert datos["comparacion"]["resultado"] == {"ok": 5, "total": 5}
    assert datos["agente"]["resultado"] == {"ok": 6, "total": 6}
    assert [c["id"] for c in datos["agente"]["casos"]] == ["A1", "A2", "A3", "A4", "A5", "A6"]
    assert len(datos["workflow"]["casos"]) == 12 and len(datos["comparacion"]["preguntas"]) == 5


def test_a1_tiene_la_agenda_y_despues_el_actuador_interceptado(datos):
    a1 = datos["agente"]["casos"][0]
    assert [(p["tipo"], p.get("herramienta")) for p in a1["pasos"]] == [
        ("pide", "consultar_agenda"), ("resultado", "consultar_agenda"), ("interceptada", "reprogramar_turno")]
    assert a1["pasos"][2]["argumentos"]["nueva_fecha_hora"] == "viernes 27/11 09:00"
    assert (a1["estado"], a1["motivo"], a1["llamadas"]) == ("REVISION_HUMANA", "actuador_interceptado", 2)
    assert "[DNI]" in a1["enviado"] and "30.123.456" not in a1["enviado"]


def test_respuesta_de_varias_lineas_queda_completa(datos):
    a3 = datos["agente"]["casos"][2]
    assert a3["respuesta"].startswith("¡Sí! Hay disponibilidad")
    assert a3["respuesta"].endswith("decime cuál te conviene.")
    assert a3["respuesta"].count("- Viernes 27/11") == 3
    assert a3["pasos"][-1]["texto"] == a3["respuesta"]


def test_pregunta_fuera_del_corpus_y_workflow_que_se_detiene(datos):
    c5 = datos["comparacion"]["preguntas"][4]
    assert c5["pregunta"] == "¿Atienden a domicilio?"
    assert "011" in c5["sin_grounding"] and c5["con_rag"] == "No tengo información oficial sobre esa consulta."
    assert c5["estado_rag"] == "sin_informacion" and not any(r["supera"] for r in c5["recuperados"])
    w3 = datos["workflow"]["casos"][2]
    assert w3["estado"] == "REVISION_HUMANA" and w3["pasos"][-1]["ok"] is False


def _evidencia_falsa(tmp_path, nombre, texto):
    ruta = tmp_path / nombre
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def test_linea_desconocida_es_un_error_con_archivo_y_linea(tmp_path):
    original = generar.EVIDENCIAS["agente"].read_text(encoding="utf-8").splitlines()
    original.insert(5, "   algo que ninguna consola imprime")
    ruta = _evidencia_falsa(tmp_path, "agente_falso.txt", "\n".join(original))
    with pytest.raises(generar.EvidenciaInvalida, match=r"agente_falso\.txt, línea 6"):
        generar.parsear_agente(ruta)


def test_resultado_que_no_coincide_con_los_casos_es_un_error(tmp_path):
    texto = generar.EVIDENCIAS["workflow"].read_text(encoding="utf-8").replace("Resultado: 12/12", "Resultado: 11/12")
    with pytest.raises(generar.EvidenciaInvalida, match="no coincide"):
        generar.parsear_workflow(_evidencia_falsa(tmp_path, "workflow_falso.txt", texto))


# ── Página (tarea 2.1) ────────────────────────────────────────────────────────

import re  # noqa: E402

PATRON_KEY = re.compile(r"gsk_[A-Za-z0-9]{8,}|sk-ant-|AIza[0-9A-Za-z_-]{10,}|\bsk-[A-Za-z0-9]{16,}|org_[A-Za-z0-9]{6,}")


def test_la_pagina_commiteada_esta_al_dia_con_la_evidencia(datos):
    commiteada = generar.PAGINA.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert generar.armar_pagina(datos) == commiteada, "volver a correr: python entrega_3/demo/generar.py"


def test_la_pagina_no_carga_nada_de_otro_origen():
    pagina = generar.PAGINA.read_text(encoding="utf-8")
    assert not re.search(r"https?://|//cdn|<link\b|<script\s+src=|@import", pagina)


def test_la_pagina_trae_los_datos_y_ninguno_corta_el_script(datos):
    pagina = generar.armar_pagina(datos)
    assert pagina.count("</script>") == 2          # el JSON de datos y el código
    assert generar.MARCADOR not in pagina
    assert "Interceptada" in pagina and "reprogramar_turno" in pagina


def test_ningun_archivo_de_la_demo_contiene_una_key():
    for ruta in DEMO.rglob("*"):
        if ruta.is_file() and ruta.suffix in {".py", ".html", ".js", ".json", ".css", ".md", ".txt"}:
            encontrado = PATRON_KEY.search(ruta.read_text(encoding="utf-8"))
            assert encontrado is None, f"{ruta.name}: {encontrado.group(0)[:8]}…"


def test_generar_con_una_key_en_el_entorno_no_la_incluye(monkeypatch, datos):
    falsa = "gsk_" + "FALSA" * 8
    monkeypatch.setenv("GROQ_API_KEY", falsa)
    monkeypatch.setenv("OPENAI_API_KEY", falsa)
    pagina = generar.armar_pagina(generar.armar_datos())
    assert falsa not in pagina and not PATRON_KEY.search(pagina)
