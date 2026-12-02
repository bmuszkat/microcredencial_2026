"""La regla del enrutador (design D2, spec recorrido-integrado). Sin API: la regla es código puro."""

import pytest

import main
from main import AGENTE, DERIVACION, RAG, WORKFLOW, enrutar, pregunta_por_el_cargo


# ── Una prueba por fila de la regla (design D2) ───────────────────────────────

def test_fila_1_detenida_antes_de_enrutar_va_al_workflow():
    e = enrutar(None, "Hola, mi DNI es [DNI] o [DNI]")
    assert e.destino == WORKFLOW
    assert "punto de control" in e.regla


def test_fila_2_solo_otra_va_al_rag():
    assert enrutar(["otra"], "¿Hasta qué hora atienden los sábados en la sede Centro?").destino == RAG


def test_fila_3_solo_consulta_medica_va_a_derivacion():
    assert enrutar(["consulta_medica"], "Ayer me hicieron un fondo de ojo y sigo viendo borroso, ¿es normal?").destino \
        == DERIVACION


def test_fila_4_pregunta_por_el_cargo_va_al_agente():
    e = enrutar(["cancelar_turno"], "Soy Marta, DNI [DNI]. ¿Cuánto me cobran si cancelo mi turno de mañana?")
    assert e.destino == AGENTE
    assert "cargo" in e.regla


def test_fila_5_pedido_administrativo_va_al_workflow():
    assert enrutar(["crear_turno"], "Quiero sacar un turno con el Dr. Ruiz la semana que viene").destino == WORKFLOW


# ── Escenarios de la spec ─────────────────────────────────────────────────────

def test_escenario_pregunta_condicional_por_el_cargo():
    texto = ("¿Me cobran algo si paso mi turno del jueves a las 15 hs con la Dra. López al viernes a la mañana? "
             "Si no me cobran, pasámelo.")
    assert enrutar(["modificar_turno"], texto).destino == AGENTE


def test_escenario_cancelacion_sin_pregunta_por_el_cargo():
    assert enrutar(["cancelar_turno"], "Cancelá mi turno de mañana, DNI [DNI]").destino == WORKFLOW


def test_escenario_cargo_junto_con_un_estudio_va_al_workflow():
    texto = "¿Me cobran si paso el turno del jueves al viernes? ¿Y ya está mi campo visual?"
    assert enrutar(["modificar_turno", "consultar_resultado"], texto).destino == WORKFLOW


def test_escenario_mensaje_de_juan_va_al_workflow():
    texto = ("Tengo turno el jueves a las 15 hs con la Dra. López y necesito pasarlo al viernes a la mañana. "
             "Y el lunes me hice un campo visual, ¿ya están los resultados?")
    assert enrutar(["modificar_turno", "consultar_resultado"], texto).destino == WORKFLOW


def test_escenario_sintoma_con_pedido_de_turno_va_al_workflow():
    texto = "Veo puntitos negros, ¿es grave? Quiero un turno con el Dr. Ruiz la semana que viene"
    assert enrutar(["crear_turno", "consulta_medica"], texto).destino == WORKFLOW


# ── Bordes de la fila 4 ───────────────────────────────────────────────────────

def test_disponibilidad_sola_con_pregunta_por_el_cargo_no_va_al_agente():
    """Sin una operación sobre un turno existente no hay cargo que consultar en la agenda."""
    assert enrutar(["consultar_disponibilidad"], "¿Hay lugar el viernes? ¿Cuánto sale la consulta?").destino == WORKFLOW


def test_disponibilidad_y_reprogramar_con_cargo_va_al_agente():
    texto = "¿Qué turnos hay el viernes? Si no me cobran, paso el del jueves ahí"
    assert enrutar(["consultar_disponibilidad", "modificar_turno"], texto).destino == AGENTE


def test_crear_turno_con_pregunta_por_el_cargo_va_al_workflow():
    """El agente no tiene una herramienta para crear turnos."""
    assert enrutar(["crear_turno", "cancelar_turno"], "¿Me cobran si cancelo y saco otro?").destino == WORKFLOW


# ── La expresión regular del cargo ────────────────────────────────────────────

@pytest.mark.parametrize("texto", [
    "¿Me cobran algo si reprogramo?",
    "¿me cobran si cancelo?",
    "¿Cuánto me sale cancelar?",
    "cuanto sale cancelar el turno",
    "¿Cuánto cuesta pasar el turno?",
    "¿Tiene costo cancelar?",
    "¿hay algún cargo por cancelar tarde?",
    "¿Hay recargo si lo paso?",
    "¿Me ponen una multa?",
    "¿Hay penalidad por cancelar con poco tiempo?",
    "¿HAY COBRO POR REPROGRAMAR?",
    "¿Me cobrán algo?",
])
def test_reconoce_la_pregunta_por_el_cargo(texto):
    assert pregunta_por_el_cargo(texto)


@pytest.mark.parametrize("texto", [
    "Cancelá mi turno de mañana",
    "Quiero pasar mi turno del jueves al viernes",
    "¿Me cubre la cobertura de OSDE?",
    "Necesito encargar unos anteojos",
    "No puedo ir al turno, ¿lo pueden pasar?",
])
def test_no_reconoce_cargo_donde_no_lo_hay(texto):
    assert not pregunta_por_el_cargo(texto)


def test_normalizar_saca_tildes_y_mayusculas():
    assert main.normalizar("¿Cuánto me COBRÁN?") == "¿cuanto me cobran?"


def test_las_intenciones_del_agente_son_de_la_matriz():
    assert main.INTENCIONES_DEL_AGENTE <= set(main.INTENCIONES_VALIDAS)
    assert main.OPERACIONES_CON_CARGO <= main.INTENCIONES_DEL_AGENTE


def test_el_destino_siempre_es_uno_de_los_cuatro():
    casos = [None, ["otra"], ["consulta_medica"], ["cancelar_turno"], ["crear_turno", "consulta_medica"]]
    for intenciones in casos:
        assert enrutar(intenciones, "¿me cobran?").destino in main.DESTINOS
