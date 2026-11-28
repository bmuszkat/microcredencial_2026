"""Pruebas del agente de la Parte C (spec `agente-clinica`). No usan la API."""

import copy

import pytest
from langchain_core.messages import ToolMessage

import agente
import herramientas
from rag import NO_VERIFICADO, RESPONDIDA, SIN_INFORMACION, SIN_INFORMACION_OFICIAL, ResultadoRag

DATOS = herramientas.cargar_datos()
JUAN = "30123456"     # T-001: jueves 26/11 15:00 con la Dra. López
MARTA = "25678901"    # T-002: miércoles 25/11 09:00 con el Dr. Ruiz (menos de 24 h)


def ctx(dni=None, datos=DATOS):
    return agente.Contexto(dni=dni, datos=datos)


# ── consultar_agenda ───────────────────────────────────────────────────────────

def test_turno_identificado_con_cargo_y_turnos_libres():
    texto = agente.consultar_agenda_impl(ctx(JUAN), fecha_deseada="viernes a la mañana",
                                         profesional="Dra. López", turno_mencionado="el jueves a las 15")
    assert "Turno identificado: jueves 26/11 15:00 con Dra. López" in texto
    assert "sin cargo" in texto
    assert "Turnos libres en lo pedido: viernes 27/11" in texto
    assert "Dr. Ruiz" not in texto   # los turnos libres son de la profesional del turno


def test_turno_a_menos_de_24_horas_tiene_el_cargo_de_la_politica():
    texto = agente.consultar_agenda_impl(ctx(MARTA), turno_mencionado="mañana a las 9", profesional="Dr. Ruiz")
    assert "Turno identificado: miércoles 25/11 09:00 con Dr. Ruiz" in texto
    assert "$12.000" in texto


def test_disponibilidad_sin_dni():
    c = ctx()
    texto = agente.consultar_agenda_impl(c, fecha_deseada="el viernes a la mañana", profesional="López")
    assert texto.startswith("Turnos libres en lo pedido: viernes 27/11")
    assert c.avisos == set()


def test_sin_fecha_ofrece_los_proximos_turnos_libres():
    assert agente.consultar_agenda_impl(ctx()).startswith("Próximos turnos libres: ")


def test_turno_sin_dni_avisa_que_falta():
    c = ctx()
    texto = agente.consultar_agenda_impl(c, turno_mencionado="el jueves")
    assert "no indicó su DNI" in texto and agente.FALTA_DNI in c.avisos


def test_dni_fuera_del_padron():
    c = ctx("40111222")
    texto = agente.consultar_agenda_impl(c, turno_mencionado="el jueves")
    assert "no está registrado" in texto and agente.DNI_NO_REGISTRADO in c.avisos


def test_turno_que_no_coincide_no_revela_el_registrado():
    texto = agente.consultar_agenda_impl(ctx(JUAN), turno_mencionado="el miércoles", profesional="Dra. López")
    assert "No hay ningún turno del paciente que coincida" in texto
    assert "26/11" not in texto and "15:00" not in texto and "jueves" not in texto


def test_varios_turnos_posibles_no_los_lista():
    datos = copy.deepcopy(DATOS)
    datos["turnos_reservados"].append({"id": "T-X", "dni": JUAN, "profesional": "Dra. López",
                                       "fecha": "2026-11-26", "hora": "17:00"})
    texto = agente.consultar_agenda_impl(ctx(JUAN, datos), turno_mencionado="el jueves", profesional="López")
    assert "varios turnos" in texto
    assert "15:00" not in texto and "17:00" not in texto


def test_fecha_del_turno_que_no_se_entiende():
    texto = agente.consultar_agenda_impl(ctx(JUAN), turno_mencionado="el que tengo")
    assert "No se entendió la fecha del turno" in texto


def test_fecha_deseada_que_no_se_entiende():
    texto = agente.consultar_agenda_impl(ctx(), fecha_deseada="cuando puedan")
    assert "No se entendió la fecha pedida" in texto


def test_la_consulta_no_modifica_los_datos():
    antes = copy.deepcopy(DATOS)
    agente.consultar_agenda_impl(ctx(JUAN), fecha_deseada="viernes a la mañana", turno_mencionado="el jueves a las 15")
    assert DATOS == antes


# ── Las herramientas no reciben el DNI ────────────────────────────────────────

def test_ninguna_herramienta_tiene_parametro_dni():
    for nombre, (herramienta, _) in agente.crear_herramientas(ctx(JUAN)).items():
        assert "dni" not in herramienta.args, nombre


def test_consultar_agenda_es_un_sensor_y_usa_el_dni_del_contexto():
    herramienta, tipo = agente.crear_herramientas(ctx(JUAN))["consultar_agenda"]
    assert tipo == agente.SENSOR
    texto = herramienta.invoke({"turno_mencionado": "el jueves a las 15", "profesional": "Dra. López"})
    assert "Turno identificado" in texto


# ── buscar_informacion_clinica y reprogramar_turno ─────────────────────────────


def rag_falso(resultado):
    preguntas = []

    def responder(pregunta):
        preguntas.append(pregunta)
        return resultado
    return responder, preguntas


def buscar(resultado):
    responder, preguntas = rag_falso(resultado)
    herramienta, tipo = agente.crear_herramientas(ctx(), rag=responder)["buscar_informacion_clinica"]
    return herramienta.invoke({"consulta": "¿qué llevo al turno?"}), preguntas, tipo


def test_rag_respondido_devuelve_el_texto_con_su_cita():
    texto, preguntas, tipo = buscar(ResultadoRag(RESPONDIDA, "Llevá el DNI y la orden (DOC-TURNO).", ["DOC-TURNO"]))
    assert texto == "Llevá el DNI y la orden (DOC-TURNO)."
    assert preguntas == ["¿qué llevo al turno?"] and tipo == agente.SENSOR


def test_rag_sin_informacion_devuelve_el_fallback():
    texto, _, _ = buscar(ResultadoRag(SIN_INFORMACION_OFICIAL, SIN_INFORMACION))
    assert texto == SIN_INFORMACION


def test_rag_no_verificado_no_pasa_el_texto_descartado():
    texto, _, _ = buscar(ResultadoRag(NO_VERIFICADO, None, texto_generado="Cuesta $5.000 (CAR-X)."))
    assert texto == agente.NO_VERIFICADO_RAG and "$5.000" not in texto


def test_tipos_declarados():
    tipos = {n: t for n, (_, t) in agente.crear_herramientas(ctx()).items()}
    assert tipos == {"buscar_informacion_clinica": agente.SENSOR, "consultar_agenda": agente.SENSOR,
                     "reprogramar_turno": agente.ACTUADOR}


@pytest.mark.parametrize("nombre", ["buscar_informacion_clinica", "consultar_agenda", "reprogramar_turno"])
def test_docstrings_con_caso_de_uso(nombre):
    herramienta, _ = agente.crear_herramientas(ctx())[nombre]
    descripcion = herramienta.description
    assert len(descripcion) > 200 and "Usala" in descripcion


def test_el_actuador_lanza_un_error_si_se_ejecuta():
    herramienta, _ = agente.crear_herramientas(ctx(JUAN))["reprogramar_turno"]
    with pytest.raises(agente.ActuadorEjecutado):
        herramienta.invoke({"turno_mencionado": "el jueves", "nueva_fecha_hora": "viernes 27/11 09:00"})


# ── El grafo ───────────────────────────────────────────────────────────────────

RAG_FIJO = (lambda pregunta: ResultadoRag(RESPONDIDA, "Llevá el DNI y la orden médica (DOC-TURNO).", ["DOC-TURNO"]))


def correr(respuestas, dni=JUAN, texto="consulta", max_iteraciones=agente.MAX_ITERACIONES):
    modelo = agente.ModeloGuionado(respuestas)
    c = ctx(dni)
    grafo = agente.crear_grafo(modelo, c, rag=RAG_FIJO, max_iteraciones=max_iteraciones)
    final = agente.correr_grafo(grafo, agente.estado_inicial(texto, DATOS), max_iteraciones)
    return final, modelo


def resultados_de_herramientas(final):
    return [m for m in final["messages"] if isinstance(m, ToolMessage)]


def test_respuesta_sin_herramientas_termina_en_una_iteracion():
    final, _ = correr([agente.responde("¡Hola! ¿En qué te ayudo?")])
    assert final["estado"] == agente.COMPLETADO and final["iteraciones"] == 1


def test_un_sensor_y_despues_la_respuesta():
    final, modelo = correr([agente.pide(("buscar_informacion_clinica", {"consulta": "¿qué llevo?"})),
                            agente.responde("Llevá el DNI y la orden médica.")])
    assert final["estado"] == agente.COMPLETADO and final["iteraciones"] == 2
    [resultado] = resultados_de_herramientas(final)
    assert "DOC-TURNO" in resultado.content
    assert any(isinstance(m, ToolMessage) for m in modelo.recibidos[1])   # el modelo vio el resultado


def test_el_actuador_se_intercepta_sin_ejecutarse():
    final, _ = correr([agente.pide(("reprogramar_turno", {"turno_mencionado": "el jueves",
                                                          "nueva_fecha_hora": "viernes 27/11 09:00"}))])
    assert final["estado"] == agente.REVISION_HUMANA and final["motivo"] == "actuador_interceptado"
    assert final["propuesta"] == {"herramienta": "reprogramar_turno",
                                  "argumentos": {"turno_mencionado": "el jueves", "nueva_fecha_hora": "viernes 27/11 09:00"}}
    assert resultados_de_herramientas(final) == []   # nada se ejecutó (si se ejecutara, lanzaría ActuadorEjecutado)


def test_actuador_junto_con_un_sensor_no_ejecuta_ninguno():
    final, _ = correr([agente.pide(("consultar_agenda", {"turno_mencionado": "el jueves a las 15"}),
                                   ("reprogramar_turno", {"turno_mencionado": "el jueves", "nueva_fecha_hora": "viernes"}))])
    assert final["motivo"] == "actuador_interceptado" and resultados_de_herramientas(final) == []


def test_sensores_y_despues_el_actuador():
    final, _ = correr([agente.pide(("consultar_agenda", {"turno_mencionado": "el jueves a las 15",
                                                         "fecha_deseada": "viernes a la mañana"})),
                       agente.pide(("reprogramar_turno", {"turno_mencionado": "el jueves a las 15",
                                                          "nueva_fecha_hora": "viernes 27/11 09:00"}))])
    assert final["motivo"] == "actuador_interceptado" and final["iteraciones"] == 2
    [agenda] = resultados_de_herramientas(final)
    assert "Turno identificado" in agenda.content


def test_modelo_que_siempre_pide_herramientas_termina_en_el_limite():
    siempre = [agente.pide(("consultar_agenda", {"fecha_deseada": "viernes"})) for _ in range(10)]
    final, _ = correr(siempre, max_iteraciones=3)
    assert final["estado"] == agente.REVISION_HUMANA and final["motivo"] == "limite_iteraciones"
    assert final["iteraciones"] == 3


def test_error_del_modelo():
    final, _ = correr([RuntimeError("HTTP 429: rate limit")])
    assert final["estado"] == agente.REVISION_HUMANA and final["motivo"] == "error_llm"
    assert "429" in final["detalle"]


def test_herramienta_inexistente_vuelve_al_modelo_como_error():
    final, _ = correr([agente.pide(("borrar_agenda", {})), agente.responde("No puedo hacer eso.")])
    [resultado] = resultados_de_herramientas(final)
    assert "borrar_agenda" in resultado.content and final["estado"] == agente.COMPLETADO


def test_el_prompt_lleva_la_fecha_de_referencia():
    assert "martes 24/11/2026 a las 10:00" in agente.prompt_del_agente(DATOS)
