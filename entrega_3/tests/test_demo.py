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

PATRON_KEY = re.compile(r"gsk_[A-Za-z0-9]{8,}|sk-ant-[A-Za-z0-9]{8,}|AIza[0-9A-Za-z_-]{10,}|\bsk-[A-Za-z0-9]{16,}|org_[A-Za-z0-9]{6,}")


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


# ── Servidor local (tarea 3.1) ────────────────────────────────────────────────

import json  # noqa: E402
import threading  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402

import agente as modulo_agente  # noqa: E402
import servidor  # noqa: E402

KEY_FALSA = "gsk_" + "PRUEBA" * 7


def _rag_fijo(pregunta):
    from rag import RESPONDIDA, ResultadoRag
    return ResultadoRag(RESPONDIDA, "Llevá el DNI y la orden médica (DOC-TURNO).", ["DOC-TURNO"])


@pytest.fixture
def levantar():
    """Levanta un servidor en un puerto libre con el agente que se le pase y devuelve su dirección."""
    servidores = []

    def _levantar(agente):
        srv = servidor.crear_servidor(agente, puerto=0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servidores.append(srv)
        return srv
    yield _levantar
    for srv in servidores:
        srv.shutdown()
        srv.server_close()


def _pedir(srv, ruta, datos=None, host=None, tipo="application/json"):
    url = f"http://127.0.0.1:{srv.server_address[1]}{ruta}"
    cuerpo = json.dumps(datos).encode() if datos is not None else None
    pedido = urllib.request.Request(url, data=cuerpo, method="POST" if cuerpo is not None else "GET")
    if cuerpo is not None:
        pedido.add_header("Content-Type", tipo)
    if host:
        pedido.add_header("Host", host)
    try:
        with urllib.request.urlopen(pedido, timeout=10) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


def _agente_guionado(*respuestas, **extra):
    return servidor.Agente(crear_modelo=lambda: modulo_agente.ModeloGuionado(list(respuestas)),
                           origen="guionado (sin API)", rag=_rag_fijo, **extra)


def test_escucha_solo_en_la_propia_compu(levantar):
    srv = levantar(servidor.Agente(motivo="sin key"))
    assert srv.server_address[0] == "127.0.0.1"


def test_sirve_la_pagina_y_el_estado(levantar):
    srv = levantar(_agente_guionado())
    codigo, html = _pedir(srv, "/")
    assert codigo == 200 and "Visión Sur" in html
    codigo, estado = _pedir(srv, "/api/estado")
    assert codigo == 200 and json.loads(estado) == {"disponible": True, "modelo": "guionado (sin API)", "motivo": None}


def test_consulta_devuelve_la_traza_del_agente_con_el_dni_anonimizado(levantar):
    srv = levantar(_agente_guionado(
        modulo_agente.pide(("consultar_agenda", {"turno_mencionado": "jueves a las 15 hs", "profesional": "Dra. López"})),
        modulo_agente.pide(("reprogramar_turno", {"turno_mencionado": "jueves a las 15 hs", "nueva_fecha_hora": "viernes 27/11 09:00"}))))
    codigo, cuerpo = _pedir(srv, "/api/consulta", {"mensaje": "Soy Juan, DNI 30.123.456. Pasame el turno del jueves a las 15 hs."})
    caso = json.loads(cuerpo)["caso"]
    assert codigo == 200
    assert (caso["estado"], caso["motivo"]) == ("REVISION_HUMANA", "actuador_interceptado")
    assert "[DNI]" in caso["enviado"] and "30.123.456" not in caso["enviado"]
    assert [p["tipo"] for p in caso["pasos"]] == ["pide", "resultado", "interceptada"]
    assert "jueves 26/11 15:00" in caso["pasos"][1]["texto"]   # la herramienta real, con el DNI del contexto


def test_la_key_y_la_organizacion_no_salen_del_servidor(levantar, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", KEY_FALSA)
    error = RuntimeError(f"Error 401: key {KEY_FALSA} inválida para org_01abcXYZ")
    srv = levantar(_agente_guionado(error, secretos={KEY_FALSA}))
    codigo, cuerpo = _pedir(srv, "/api/consulta", {"mensaje": "¿Hay lugar el viernes?"})
    assert codigo == 200 and json.loads(cuerpo)["caso"]["motivo"] == "error_llm"
    assert KEY_FALSA not in cuerpo and "org_01abcXYZ" not in cuerpo and "[OCULTO]" in cuerpo
    for ruta in ("/", "/api/estado"):
        assert KEY_FALSA not in _pedir(srv, ruta)[1]


def test_rechaza_consultas_vacias_largas_o_mal_formadas(levantar):
    srv = levantar(_agente_guionado())
    assert _pedir(srv, "/api/consulta", {"mensaje": "   "})[0] == 400
    assert _pedir(srv, "/api/consulta", {"mensaje": "a" * 1001})[0] == 400
    assert _pedir(srv, "/api/consulta", {"otra": "cosa"})[0] == 400
    assert _pedir(srv, "/api/consulta", {"mensaje": "hola"}, tipo="text/plain")[0] == 415
    assert _pedir(srv, "/no-existe")[0] == 404


def test_rechaza_pedidos_que_no_vienen_de_localhost(levantar):
    srv = levantar(_agente_guionado())
    assert _pedir(srv, "/api/estado", host="sitio-malicioso.com")[0] == 403
    assert _pedir(srv, "/api/consulta", {"mensaje": "hola"}, host="sitio-malicioso.com:8000")[0] == 403
    assert _pedir(srv, "/api/estado", host="localhost:8000")[0] == 200


def test_sin_key_el_estado_lo_informa_y_la_consulta_responde_503(levantar):
    srv = levantar(servidor.Agente(motivo="El modo en vivo no está disponible: no hay una API key de Groq u OpenAI en el .env."))
    estado = json.loads(_pedir(srv, "/api/estado")[1])
    assert estado["disponible"] is False and "API key" in estado["motivo"]
    codigo, cuerpo = _pedir(srv, "/api/consulta", {"mensaje": "hola"})
    assert codigo == 503 and "API key" in json.loads(cuerpo)["error"]
