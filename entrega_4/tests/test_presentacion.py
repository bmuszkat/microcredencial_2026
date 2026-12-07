"""Presentación de la defensa (spec presentacion-defensa, cambio entrega-4-presentacion). No usa la API."""

import importlib.util
import re
from pathlib import Path

import pytest

PRESENTACION = Path(__file__).resolve().parents[1] / "presentacion"


def cargar(nombre: str, archivo: str):
    """Con un nombre propio: la demo de la E3 también tiene un `generar.py` y un `servidor.py`."""
    spec = importlib.util.spec_from_file_location(nombre, PRESENTACION / archivo)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


gen = cargar("generar_presentacion", "generar.py")


@pytest.fixture(scope="module")
def datos():
    return gen.armar_datos()


# ── Datos (tarea 1.1) ──────────────────────────────────────────────────────────

def test_las_trazas_reales_dan_20_casos_y_19_correctos():
    trazas = gen.parsear_trazas()
    assert len(trazas["casos"]) == 20 and trazas["resultado"] == {"ok": 19, "total": 20}
    assert trazas["modelo"] == "groq (openai/gpt-oss-20b)" and trazas["fecha"] == "07/12/2026"
    m06 = next(c for c in trazas["casos"] if c["id"] == "M06")
    assert m06["correcto"] is False and m06["desvio"].startswith("destino workflow")


def test_el_total_coincide_con_la_tabla_de_la_matriz(datos):
    r = datos["matriz"]["resultado"]
    tabla = (gen.ENTREGA_4 / "matriz_pruebas.md").read_text(encoding="utf-8")
    assert f"**Resultado: {r['ok']}/{r['total']} casos correctos.**" in tabla


def test_cada_fila_tiene_esperado_obtenido_y_veredicto(datos):
    filas = datos["matriz"]["filas"]
    assert [f["id"] for f in filas] == [f"M{i:02d}" for i in range(1, 21)]
    assert all(f["esperado"] and f["estado"] and f["respuesta"] for f in filas)
    assert [f["id"] for f in filas if not f["correcto"]] == ["M06"]


def test_los_casos_de_la_demo_tienen_pasos_estado_y_respuesta(datos):
    assert [c["id"] for c in datos["demo"]] == ["M09", "M16", "M08"]
    m09, m16, m08 = datos["demo"]
    assert m09["destino"] == "agente" and any(p["tipo"] == "sensor" for p in m09["pasos"]) and "$12.000" in m09["respuesta"]
    assert m16["destino"] == "rag" and any("ninguno supera el umbral" in p["detalle"] for p in m16["pasos"])
    assert (m08["estado"], m08["motivo"]) == ("REVISION_HUMANA", "identidad_no_verificada")


def test_entregas_anteriores_y_problema(datos):
    resultados = {k: (v["resultado"]["ok"], v["resultado"]["total"]) for k, v in datos["entregas"].items()}
    assert resultados == {"entrega_2": (46, 50), "workflow": (12, 12), "comparacion": (5, 5), "agente": (6, 6)}
    assert datos["problema"]["mensajes"] == "80–120" and datos["problema"]["minutos"] == "3–5"


def test_la_ficha_con_sus_10_riesgos_limites_y_preguntas(datos):
    ficha = datos["ficha"]
    assert [r["id"] for r in ficha["riesgos"]] == [f"R{i}" for i in range(1, 11)]
    assert all("**" not in r["riesgo"] and "`" not in r["control"] for r in ficha["riesgos"])
    assert len(ficha["limites"]) >= 5 and len(ficha["preguntas"]) == 2


def test_g3_compara_respuestas_identicas(datos):
    g3 = next(g for g in datos["guardrails"] if g["id"] == "G3")
    assert g3["respuestas_identicas"] is True


# ── Formatos inesperados: la generación falla nombrando el archivo ─────────────

def copia_de_trazas(tmp_path, transformar):
    texto = gen.EVIDENCIA_TXT.read_text(encoding="utf-8").replace("\r\n", "\n")
    ruta = tmp_path / "matriz_groq_2026-12-07.txt"
    ruta.write_text(transformar(texto), encoding="utf-8")
    return ruta


def test_un_total_que_no_coincide_falla(tmp_path):
    ruta = copia_de_trazas(tmp_path, lambda t: t.replace("Resultado: 19/20", "Resultado: 20/20"))
    with pytest.raises(gen.EvidenciaInvalida, match="matriz_groq_2026-12-07.txt.*no coincide"):
        gen.parsear_trazas(ruta)


def test_un_bloque_faltante_falla(tmp_path):
    def sin_m03(texto):
        inicio = texto.index("── M03 ·")
        return texto[:inicio] + texto[texto.index("── M04 ·"):]
    trazas = gen.parsear_trazas(copia_de_trazas(tmp_path, lambda t: sin_m03(t).replace("Resultado: 19/20", "Resultado: 18/19")))
    with pytest.raises(gen.EvidenciaInvalida, match="no son los del lote"):
        gen.filas_de_la_matriz(trazas)


def test_una_linea_desconocida_falla(tmp_path):
    ruta = copia_de_trazas(tmp_path, lambda t: t.replace("   ⇒ CORRECTO · 22.2 s", "   ⇒ MÁS O MENOS"))
    with pytest.raises(gen.EvidenciaInvalida, match="formato desconocido"):
        gen.parsear_trazas(ruta)


def test_una_ficha_sin_r10_falla(tmp_path):
    texto = gen.FICHA.read_text(encoding="utf-8").replace("\r\n", "\n")
    ruta = tmp_path / "ficha_riesgos.md"
    ruta.write_text("\n".join(l for l in texto.split("\n") if not l.startswith("| R10 |")), encoding="utf-8")
    with pytest.raises(gen.EvidenciaInvalida, match="ficha_riesgos.md.*R1 a R10"):
        gen.parsear_ficha(ruta)


# ── La página (tarea 2.1) ──────────────────────────────────────────────────────

PAGINA = (PRESENTACION / "index.html")


def test_la_pagina_esta_al_dia(datos):
    assert PAGINA.read_text(encoding="utf-8").replace("\r\n", "\n") == gen.armar_pagina(datos)


def test_la_pagina_no_carga_nada_de_afuera():
    html = PAGINA.read_text(encoding="utf-8")
    assert re.search(r"""(?:src|href)\s*=\s*["'](?:https?:)?//""", html) is None
    assert "@import" not in html and "fonts.googleapis" not in html
    assert re.search(r"fetch\(\s*[\"']https?:", html) is None   # solo /api/... del propio servidor


def test_la_pagina_no_tiene_keys_ni_datos_personales():
    html = PAGINA.read_text(encoding="utf-8")
    assert re.search(r"gsk_[A-Za-z0-9]{8}|sk-ant-[A-Za-z0-9]{8}|AIza[A-Za-z0-9]{10}|org_(?!\[OCULTO\])[A-Za-z0-9]", html) is None
    for dni in ("30123456", "30.123.456", "28999111", "28.999.111", "35777888", "35.777.888"):
        assert dni not in html
    for fecha in ("14/05/1983", "30/11/1981"):
        assert fecha not in html


def test_el_json_embebido_no_corta_el_script(datos):
    html = gen.armar_pagina(datos)
    inicio = html.index('<script type="application/json" id="datos">')
    fin = html.index("</script>", inicio)
    import json
    bloque = html[inicio + len('<script type="application/json" id="datos">'):fin]
    assert json.loads(bloque)["matriz"]["resultado"] == {"ok": 19, "total": 20}


def test_once_diapositivas_por_bloque_de_la_defensa():
    html = PAGINA.read_text(encoding="utf-8")
    bloques = re.findall(r'<section class="diapo" id="d-[a-z0-9]+" data-bloque="(\d)"', html)
    assert len(bloques) == 11 and sorted(set(bloques)) == ["0", "1", "2", "3"]
    assert bloques == sorted(bloques)   # en el orden de la defensa


# ── Servidor del modo en vivo (tarea 3.1) ──────────────────────────────────────

import http.client  # noqa: E402
import json  # noqa: E402
import threading  # noqa: E402

srv = cargar("servidor_presentacion", "servidor.py")
import herramientas  # noqa: E402
import main  # noqa: E402
import workflow as w  # noqa: E402

KEY_FALSA = "gsk_" + "A1b2C3d4E5f6G7h8I9j0"


def atender_simulado(respuesta_extra: str = ""):
    """El recorrido real con el LLM simulado (W8 de la E3: Marta pide pasar su turno de mañana)."""
    caso = next(c for c in json.loads(w.RUTA_LOTE.read_text(encoding="utf-8")) if c["id"] == "W8")
    s = caso["simulacion"]

    def atender(mensaje):
        resultado, entrada = main.atender(mensaje, w.llm_simulado([s["extraccion"], s["redaccion"]]), None, rag=None,
                                          registro=None)
        if respuesta_extra:   # simula un texto que se filtró hasta la respuesta
            resultado.respuesta += respuesta_extra
            entrada["respuesta"] = (entrada["respuesta"] or "") + respuesta_extra
        return resultado, entrada
    return atender


@pytest.fixture
def servidor():
    creados = []

    def levantar(recorrido):
        s = srv.crear_servidor(recorrido, puerto=0)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        creados.append(s)
        return s.server_address[1]
    yield levantar
    for s in creados:
        s.shutdown()
        s.server_close()


def pedir(puerto, metodo, ruta, cuerpo=None, tipo="application/json", host=None):
    c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=10)
    datos = cuerpo if isinstance(cuerpo, (bytes, type(None))) else json.dumps(cuerpo).encode("utf-8")
    encabezados = {"Content-Type": tipo, "Host": host or f"localhost:{puerto}"}
    c.request(metodo, ruta, body=datos, headers=encabezados)
    r = c.getresponse()
    texto = r.read().decode("utf-8")
    c.close()
    return r.status, texto


MENSAJE_MARTA = "Hola, soy Marta Gómez, DNI 25.678.901, nací el 02/09/1976. " \
                "Mañana a las 9 tengo turno con el Dr. Ruiz y no llego, ¿me lo pasan al lunes?"


def test_consulta_en_vivo_devuelve_el_caso_completo(servidor):
    puerto = servidor(srv.Recorrido(atender=atender_simulado(), origen="simulado"))
    estado, texto = pedir(puerto, "POST", "/api/consulta", {"consulta": MENSAJE_MARTA})
    assert estado == 200
    caso = json.loads(texto)
    assert set(caso) >= {"consulta", "destino", "regla", "pasos", "estado", "respuesta", "prompts", "duracion_seg"}
    assert caso["destino"] == "workflow" and caso["estado"] == "PENDIENTE_CONFIRMACION" and caso["pasos"]
    assert "[DNI]" in caso["consulta"] and main.MARCA_FECHA_NACIMIENTO in caso["consulta"]


def test_la_respuesta_no_tiene_key_org_dni_ni_fecha(servidor, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", KEY_FALSA)
    filtrado = f" {KEY_FALSA} org_01abcXYZ DNI 25.678.901 y 25678901, nacida el 02/09/1976"
    puerto = servidor(srv.Recorrido(atender=atender_simulado(filtrado), origen="simulado"))
    _, texto = pedir(puerto, "POST", "/api/consulta", {"consulta": MENSAJE_MARTA})
    for prohibido in (KEY_FALSA, "org_01abcXYZ", "25.678.901", "25678901", "02/09/1976"):
        assert prohibido not in texto
    assert "org_[OCULTO]" in texto


def test_estado_con_y_sin_modo_en_vivo(servidor):
    con = servidor(srv.Recorrido(atender=atender_simulado(), origen="groq (x)"))
    sin = servidor(srv.Recorrido(motivo="No hay una API key en el .env: queda la demo grabada."))
    assert json.loads(pedir(con, "GET", "/api/estado")[1]) == {"vivo": True, "origen": "groq (x)", "motivo": None}
    estado = json.loads(pedir(sin, "GET", "/api/estado")[1])
    assert estado["vivo"] is False and "demo grabada" in estado["motivo"]
    assert pedir(sin, "POST", "/api/consulta", {"consulta": "hola"})[0] == 503


@pytest.mark.parametrize("cuerpo, tipo, host, codigo", [
    ({"consulta": "hola"}, "application/json", "evil.example:8000", 403),
    ({"consulta": "hola"}, "text/plain", None, 415),
    (b"x" * 20_000, "application/json", None, 413),
    ({"consulta": "   "}, "application/json", None, 400),
    ({"consulta": "a" * 1001}, "application/json", None, 400),
    (b"{no es json", "application/json", None, 400),
])
def test_pedidos_rechazados_sin_correr_el_recorrido(servidor, cuerpo, tipo, host, codigo):
    def no_se_llama(_):
        raise AssertionError("el recorrido no tenía que correr")
    puerto = servidor(srv.Recorrido(atender=no_se_llama, origen="simulado"))
    assert pedir(puerto, "POST", "/api/consulta", cuerpo, tipo, host)[0] == codigo


def test_sirve_la_pagina_y_nada_mas(servidor):
    puerto = servidor(srv.Recorrido(motivo="sin key"))
    estado, texto = pedir(puerto, "GET", "/")
    assert estado == 200 and "<title>Visión Sur · Defensa</title>" in texto
    assert pedir(puerto, "GET", "/.env")[0] == 404
    assert pedir(puerto, "GET", "/", host="otro.sitio")[0] == 403


def test_escucha_solo_en_la_propia_compu():
    assert srv.HOST == "127.0.0.1"
    s = srv.crear_servidor(srv.Recorrido(), puerto=0)
    try:
        assert s.server_address[0] == "127.0.0.1"
    finally:
        s.server_close()


def test_las_fechas_de_nacimiento_se_detectan_como_en_el_recorrido():
    assert srv.fechas_de_nacimiento("nací el 02/09/1976 y el turno es el 3/12") == ["02/09/1976"]
    assert srv.fechas_de_nacimiento("nací el 2 de septiembre de 1976") == ["2 de septiembre de 1976"]
