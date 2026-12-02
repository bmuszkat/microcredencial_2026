"""La consola de main.py (design D7, spec recorrido-integrado: consola del recorrido). Sin API."""

import json

import pytest

import main
import workflow as w


@pytest.fixture
def ruta(tmp_path):
    return tmp_path / "interacciones.jsonl"


@pytest.fixture
def sin_key(monkeypatch):
    monkeypatch.setattr(w, "llm_real", lambda: None)


def lineas(ruta) -> list[dict]:
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines()]


def componentes_de(caso_id: str) -> main.Componentes:
    caso = {c["id"]: c for c in main.cargar_demo()}[caso_id]
    llm, modelo, rag = main.componentes_simulados(caso)
    return main.Componentes(llm, modelo, rag, "simulacion", None, "simulación de prueba")


# ── Recorrido de demostración ─────────────────────────────────────────────────

def test_el_recorrido_de_demostracion_da_5_de_5_en_simulacion(ruta, capsys):
    assert main.correr_demo(None, ruta) == 5
    salida = capsys.readouterr().out
    assert "Resultado: 5/5" in salida
    for destino in ("Workflow E3-A", "RAG E3-B", "Agente E3-C", "Derivación a una persona"):
        assert f"Destino: {destino}" in salida
    assert [e["resultado"] for e in lineas(ruta)] == ["correcto"] * 5
    assert [e["id_caso"] for e in lineas(ruta)] == ["D1", "D2", "D3", "D4", "D5"]


def test_main_con_simulacion_corre_el_recorrido(ruta, capsys):
    assert main.main(["--simulacion", "--registro", str(ruta)]) == 0
    assert "SIMULACIÓN" in capsys.readouterr().out
    assert len(lineas(ruta)) == 5


def test_sin_key_el_recorrido_corre_en_simulacion(ruta, sin_key, capsys):
    assert main.main(["--registro", str(ruta)]) == 0
    assert "Resultado: 5/5" in capsys.readouterr().out


def test_la_salida_muestra_los_prompts_usados(ruta, capsys):
    main.correr_demo(None, ruta)
    salida = capsys.readouterr().out
    assert "Prompts usados: extraccion v4, agente agente_v1" in salida
    assert "Prompts usados: extraccion v4, rag rag_v1" in salida


# ── Consulta suelta y modo interactivo ────────────────────────────────────────

def test_consulta_suelta_sin_key_avisa_y_sale_con_codigo_1(ruta, sin_key, capsys):
    assert main.main(["¿atienden a domicilio?", "--registro", str(ruta)]) == 1
    assert "API key" in capsys.readouterr().out
    assert not ruta.exists()


def test_interactivo_sin_key_avisa_y_sale_con_codigo_1(ruta, sin_key, capsys):
    assert main.main(["--interactivo", "--registro", str(ruta)]) == 1
    assert "API key" in capsys.readouterr().out


def test_modo_interactivo_atiende_hasta_una_linea_vacia(ruta, capsys):
    caso = main.cargar_demo()[0]
    entradas = iter([caso["mensaje"], ""])
    assert main.modo_interactivo(componentes_de("D1"), ruta, leer=lambda _: next(entradas)) == 1
    [entrada] = lineas(ruta)
    assert (entrada["destino"], entrada["estado"], entrada["resultado"]) == ("workflow", "COMPLETADO", "sin_evaluar")
    assert "Fin: 1 consultas atendidas." in capsys.readouterr().out


@pytest.mark.parametrize("fin", ["salir", "SALIR"])
def test_modo_interactivo_termina_con_salir(fin, ruta):
    assert main.modo_interactivo(componentes_de("D1"), ruta, leer=lambda _: fin) == 0
    assert not ruta.exists()


def test_modo_interactivo_termina_con_fin_de_entrada(ruta):
    def leer(_):
        raise EOFError
    assert main.modo_interactivo(componentes_de("D1"), ruta, leer=leer) == 0


def test_consulta_suelta_con_componentes(ruta, capsys):
    caso = main.cargar_demo()[2]   # D3: va al agente
    r = main.atender_y_mostrar(caso["mensaje"], componentes_de("D3"), ruta)
    assert r.destino == "agente"
    salida = capsys.readouterr().out
    assert "INTERCEPTADA reprogramar_turno" in salida
    assert "registrado como sin_evaluar" in salida


# ── Componentes reales e impresión ────────────────────────────────────────────

def test_sin_key_no_hay_componentes_reales(sin_key):
    assert main.componentes_reales(0) is None


def test_imprimir_una_falla_inesperada(capsys):
    r = main._falla_inesperada("hola, DNI 30.123.456", RuntimeError("se rompió"))
    main.imprimir(r)
    salida = capsys.readouterr().out
    assert "REVISION_HUMANA" in salida
    assert "ninguno (no se llamó a un LLM)" in salida
