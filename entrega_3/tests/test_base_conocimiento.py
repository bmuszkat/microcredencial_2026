"""
Base de conocimiento (spec `base-conocimiento`, design D2, D4 y D5).

Usa el modelo de embeddings REAL (local, sin API key) sobre índices en carpetas temporales:
nunca toca entrega_3/indice_chroma/. El modelo se carga una vez por sesión de pytest.
La primera corrida en una máquina nueva baja el modelo (unos 640 MB).
"""

import json
import shutil

import pytest

# Sin las dependencias del RAG (por ejemplo en Python 3.14 o más nuevo, donde no instala ChromaDB)
# se saltean estos tests en lugar de romper toda la suite: la Entrega 2 y la Parte A no las necesitan.
pytest.importorskip("chromadb", reason="falta ChromaDB: usar el .venv con Python 3.12 (ver README)")
pytest.importorskip("fastembed", reason="falta fastembed: usar el .venv con Python 3.12 (ver README)")

from langchain_core.embeddings import Embeddings  # noqa: E402

import base_conocimiento as bc  # noqa: E402


class EmbeddingsContados(Embeddings):
    """Envuelve los embeddings reales y cuenta cuántos documentos se vectorizan."""

    def __init__(self, reales):
        self.reales = reales
        self.modelo = reales.modelo
        self.documentos = 0

    def embed_documents(self, textos):
        self.documentos += len(textos)
        return self.reales.embed_documents(textos)

    def embed_query(self, texto):
        return self.reales.embed_query(texto)


@pytest.fixture(scope="session")
def embeddings():
    return bc.obtener_embeddings()


@pytest.fixture(scope="module")
def base(embeddings, tmp_path_factory):
    return bc.abrir(carpeta=tmp_path_factory.mktemp("indice"), embeddings=embeddings, avisar=None)


@pytest.fixture
def corpus_copia(tmp_path):
    ruta = tmp_path / "corpus.json"
    shutil.copy(bc.RUTA_CORPUS, ruta)
    return ruta


# ── Del corpus al índice ──────────────────────────────────────────────────────

def test_cada_documento_lleva_titulo_texto_e_id_en_los_metadatos():
    documentos = bc.cargar_corpus()
    crudo = json.loads(bc.RUTA_CORPUS.read_text(encoding="utf-8"))
    assert len(documentos) == len(crudo)
    for doc, original in zip(documentos, crudo):
        assert doc.page_content.startswith(original["titulo"])
        assert original["descripcion_semantica"] in doc.page_content
        assert doc.metadata["id"] == original["id"]
        assert doc.metadata["vigente"] == original["metadatos"]["vigente"]


def test_la_huella_cambia_con_el_corpus_y_con_el_modelo(corpus_copia):
    antes = bc.huella(corpus_copia)
    assert bc.huella(corpus_copia, "otro/modelo") != antes
    corpus_copia.write_text(corpus_copia.read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert bc.huella(corpus_copia) != antes


def test_primera_indexacion_guarda_todo_el_corpus(embeddings, corpus_copia, tmp_path):
    contados = EmbeddingsContados(embeddings)
    base = bc.abrir(corpus_copia, tmp_path / "indice", contados, avisar=None)
    total = len(bc.cargar_corpus(corpus_copia))
    assert contados.documentos == total
    guardado = base.get(include=["embeddings", "documents", "metadatas"])
    assert len(guardado["ids"]) == total
    # Chroma guarda las dos cosas: el vector (para buscar) y el texto (para el LLM)
    assert len(guardado["embeddings"][0]) == 768
    assert all(guardado["documents"])


def test_sin_cambios_reutiliza_el_indice(embeddings, corpus_copia, tmp_path):
    bc.abrir(corpus_copia, tmp_path / "indice", embeddings, avisar=None)
    contados = EmbeddingsContados(embeddings)
    bc.abrir(corpus_copia, tmp_path / "indice", contados, avisar=None)
    assert contados.documentos == 0


def test_corpus_modificado_reconstruye_el_indice(embeddings, corpus_copia, tmp_path):
    bc.abrir(corpus_copia, tmp_path / "indice", embeddings, avisar=None)
    corpus = json.loads(corpus_copia.read_text(encoding="utf-8"))
    doc = next(d for d in corpus if d["id"] == "DOC-TURNO")
    doc["descripcion_semantica"] += " La clínica tiene estacionamiento gratuito para pacientes en el subsuelo."
    corpus_copia.write_text(json.dumps(corpus, ensure_ascii=False), encoding="utf-8")

    contados = EmbeddingsContados(embeddings)
    base = bc.abrir(corpus_copia, tmp_path / "indice", contados, avisar=None)
    assert contados.documentos == len(corpus)
    primero = bc.buscar(base, "¿tienen estacionamiento para dejar el auto?")[0]
    assert primero.id == "DOC-TURNO" and "estacionamiento" in primero.texto


# ── Recuperación ──────────────────────────────────────────────────────────────

def test_la_politica_de_cargos_vigente_sale_primera(base):
    recuperados = bc.buscar(base, "¿me cobran si cancelo el turno a último momento?")
    assert recuperados[0].id == "CAR-CANCELACION-V2"


@pytest.mark.parametrize("pregunta, esperado", [
    ("¿OSDE 210 cubre el campo visual?", "COB-OSDE"),
    ("¿qué tengo que llevar el día del turno?", "DOC-TURNO"),
    ("¿puedo ir manejando al fondo de ojo?", "PREP-FONDO-DE-OJO"),
    ("¿hasta qué hora atienden los sábados en la sede Centro?", "SEDE-CENTRO"),
])
def test_cada_pregunta_recupera_su_documento_primero(base, pregunta, esperado):
    assert bc.buscar(base, pregunta)[0].id == esperado


def test_k_documentos_ordenados_por_similitud(base):
    for k in (1, 3, 5):
        recuperados = bc.buscar(base, "¿cuándo está listo mi estudio?", k=k)
        assert len(recuperados) == k
        similitudes = [r.similitud for r in recuperados]
        assert similitudes == sorted(similitudes, reverse=True)
        assert all(0 <= s <= 1 for s in similitudes)


def test_por_defecto_trae_k_igual_a_3(base):
    assert len(bc.buscar(base, "¿qué cubre IOMA?")) == bc.K == 3


# ── Filtrado híbrido ──────────────────────────────────────────────────────────

def test_la_version_derogada_no_se_recupera_con_el_filtro(base):
    recuperados = bc.buscar(base, "¿me cobran si cancelo el turno a último momento?", k=15)
    assert all(r.metadatos["vigente"] for r in recuperados)
    assert "CAR-CANCELACION-V1" not in {r.id for r in recuperados}


def test_sin_filtro_la_derogada_aparece(base):
    ids = [r.id for r in bc.buscar(base, "¿me cobran si cancelo el turno a último momento?", filtro=None)]
    assert "CAR-CANCELACION-V1" in ids   # es el filtro lo que la excluye, no la similitud


def test_filtro_por_categoria(base):
    filtro = {"vigente": True, "categoria": "preparacion_estudio"}
    recuperados = bc.buscar(base, "¿cómo me preparo?", k=5, filtro=filtro)
    assert recuperados
    assert all(r.metadatos["categoria"] == "preparacion_estudio" for r in recuperados)


def test_filtro_por_obra_social(base):
    recuperados = bc.buscar(base, "¿cubren los estudios?", filtro={"obra_social": "PAMI"})
    assert [r.id for r in recuperados] == ["COB-PAMI"]


def test_armar_filtro_combina_con_and():
    assert bc.armar_filtro(None) is None
    assert bc.armar_filtro({}) is None
    assert bc.armar_filtro({"vigente": True}) == {"vigente": True}
    assert bc.armar_filtro({"vigente": True, "sede": "Centro"}) == {"$and": [{"vigente": True}, {"sede": "Centro"}]}


def test_supera_umbral_segun_el_valor_pedido(base):
    recuperados = bc.buscar(base, "¿qué tengo que llevar el día del turno?", umbral=0.0)
    assert all(r.supera_umbral for r in recuperados)
    recuperados = bc.buscar(base, "¿qué tengo que llevar el día del turno?", umbral=1.01)
    assert not any(r.supera_umbral for r in recuperados)


# ── Umbral calibrado (tarea 4.2, design D6) ───────────────────────────────────

def test_pregunta_fuera_del_corpus_no_supera_el_umbral(base):
    recuperados = bc.buscar(base, "¿atienden a domicilio?")
    assert not any(r.supera_umbral for r in recuperados)


def test_pregunta_dentro_del_corpus_supera_el_umbral(base):
    recuperados = bc.buscar(base, "¿qué tengo que llevar el día del turno?")
    assert recuperados[0].supera_umbral and recuperados[0].id == "DOC-TURNO"


def test_la_calibracion_reproduce_la_evidencia(base):
    """Con el umbral vigente, las 27 preguntas dan los 3 errores documentados en la evidencia."""
    import rag
    preguntas = json.loads(rag.RUTA_CALIBRACION.read_text(encoding="utf-8"))["preguntas"]
    filas = rag.medir_calibracion(base, preguntas)
    assert all(f["posicion_esperado"] == 1 for f in filas if f["tipo"] == "dentro")
    errores = rag.errores_por_umbral(filas, bc.UMBRAL_SIMILITUD)
    assert errores["dentro_rechazadas"] == ["D12", "D14"]
    assert errores["fuera_aceptadas"] == ["F03"]


def test_errores_por_umbral_cuenta_los_dos_tipos_de_error():
    import rag
    filas = [
        {"id": "D1", "tipo": "dentro", "similitud": 0.70},
        {"id": "D2", "tipo": "dentro", "similitud": 0.40},
        {"id": "F1", "tipo": "fuera", "similitud": 0.50},
        {"id": "F2", "tipo": "fuera", "similitud": 0.20},
    ]
    e = rag.errores_por_umbral(filas, 0.45)
    assert (e["dentro_rechazadas"], e["fuera_aceptadas"], e["errores"]) == (["D2"], ["F1"], 2)
    assert rag.errores_por_umbral(filas, 0.45)["umbral"] == 0.45


# ── Comparación B.3 en simulación, con la recuperación real (tarea 6.2) ──────

def test_comparar_en_simulacion_cumple_lo_esperado(base, monkeypatch, capsys, tmp_path):
    import rag
    monkeypatch.setattr(rag.bc, "abrir", lambda *a, **k: base)
    monkeypatch.setattr(rag, "CARPETA_EVIDENCIA", tmp_path)
    assert rag.main(["comparar", "--simulacion", "--guardar"]) == 0
    salida = capsys.readouterr().out
    total = len(json.loads(rag.RUTA_COMPARACION.read_text(encoding="utf-8"))["preguntas"])
    assert f"Resultado: {total}/{total} preguntas con lo esperado con RAG" in salida
    assert "pausa 0 s" in salida
    [guardado] = list(tmp_path.glob("comparacion_simulacion_*.txt"))
    assert "Resultado:" in guardado.read_text(encoding="utf-8")


# ── Filtro por la obra social que nombra la pregunta (E4, design D9 de entrega-4-matriz-y-cierre) ──────────

@pytest.mark.parametrize("pregunta, del_corpus, otras", [
    ("Tengo OSDE, ¿me cubren la OCT?", ["OSDE"], False),
    ("tengo swiss, me atienden?", ["Swiss Medical"], False),
    ("Soy de Swiss Medical y de IOMA", ["Swiss Medical", "IOMA"], False),
    ("Tengo Medifé, ¿me atienden?", [], True),
    ("tengo medife", [], True),
    ("¿Atienden en forma particular?", ["Particular"], False),
    ("No tengo obra social, ¿cuánto sale?", ["Particular"], False),
    ("Estoy sin obra social, ¿cuánto sale?", ["Particular"], False),
    ("En particular quería saber el horario", [], False),
    ("¿Qué tengo que llevar el día del turno?", [], False),
])
def test_obras_sociales_nombradas(pregunta, del_corpus, otras):
    assert bc.obras_sociales_nombradas(pregunta) == (del_corpus, otras)


def test_filtro_de_la_pregunta():
    assert bc.filtro_con_obra_social("¿Qué llevo al turno?") == bc.SOLO_VIGENTES
    assert bc.filtro_con_obra_social("Tengo Medifé") == {"vigente": True, "categoria": {"$ne": "cobertura"}}
    assert bc.filtro_con_obra_social("Tengo OSDE") == {
        "vigente": True, "$or": [{"categoria": {"$ne": "cobertura"}}, {"obra_social": {"$in": ["OSDE"]}}]}
    assert bc.SOLO_VIGENTES == {"vigente": True}   # no se modifica el filtro por defecto


def coberturas(recuperados):
    return {r.id for r in recuperados if r.metadatos["categoria"] == "cobertura"}


def test_obra_social_del_corpus_solo_trae_su_cobertura(base):
    pregunta = "Tengo OSDE, ¿me cubren la OCT?"
    assert "COB-SWISS-MEDICAL" in coberturas(bc.buscar(base, pregunta, k=5))   # sin el filtro se cuela otra
    recuperados = bc.buscar(base, pregunta, k=5, filtro=bc.filtro_con_obra_social(pregunta))
    assert recuperados[0].id == "COB-OSDE" and coberturas(recuperados) == {"COB-OSDE"}


def test_obra_social_que_no_esta_en_el_corpus_no_trae_coberturas(base):
    pregunta = "Tengo Medifé, ¿me atienden?"
    assert bc.buscar(base, pregunta)[0].id == "COB-PAMI"   # sin el filtro, PAMI supera el umbral
    recuperados = bc.buscar(base, pregunta, k=15, filtro=bc.filtro_con_obra_social(pregunta))
    assert coberturas(recuperados) == set()
    assert not any(r.supera_umbral for r in recuperados)   # → el RAG responde el fallback


def test_pregunta_sin_obra_social_recupera_lo_mismo_que_antes(base):
    pregunta = "¿Puedo ir manejando a hacerme un fondo de ojo?"
    antes = [(r.id, r.similitud) for r in bc.buscar(base, pregunta)]
    ahora = [(r.id, r.similitud) for r in bc.buscar(base, pregunta, filtro=bc.filtro_con_obra_social(pregunta))]
    assert antes == ahora


def test_la_comparacion_de_la_e3_recupera_el_mismo_documento_principal(base):
    import rag
    buscador = rag.buscador_de(base)
    for p in json.loads(bc.ENTREGA_3.joinpath("datos", "preguntas_comparacion.json").read_text(encoding="utf-8"))["preguntas"]:
        assert buscador(p["pregunta"])[0].id == bc.buscar(base, p["pregunta"])[0].id, p["pregunta"]


def test_el_buscador_sin_filtro_no_aplica_la_obra_social(base):
    import rag
    recuperados = rag.buscador_de(base, filtro=None)("Tengo Medifé, ¿me atienden?")
    assert recuperados[0].id == "COB-PAMI"
