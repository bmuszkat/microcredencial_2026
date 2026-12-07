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
