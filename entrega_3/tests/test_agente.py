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


def test_turno_mencionado_con_la_frase_entera():
    # El caso de la demo en vivo de la E3: "de mañana" se leía como la franja y el turno no se encontraba.
    texto = agente.consultar_agenda_impl(ctx(MARTA), turno_mencionado="el turno de mañana con el Dr. Ruiz",
                                         profesional="Dr. Ruiz")
    assert "Turno identificado: miércoles 25/11 09:00 con Dr. Ruiz" in texto
    assert "$12.000" in texto


def test_el_prefijo_no_cambia_un_turno_que_ya_se_identificaba():
    texto = agente.consultar_agenda_impl(ctx(JUAN), turno_mencionado="el turno del jueves a las 15",
                                         profesional="Dra. López")
    assert "Turno identificado: jueves 26/11 15:00 con Dra. López" in texto


def test_la_fecha_deseada_de_manana_sigue_siendo_la_franja():
    texto = agente.consultar_agenda_impl(ctx(), fecha_deseada="el viernes de mañana", profesional="Dra. López")
    assert "Turnos libres en lo pedido: viernes 27/11 09:00" in texto
    assert "14:00" not in texto and "16:00" not in texto


@pytest.mark.parametrize("texto, esperado", [
    ("el turno de mañana con el Dr. Ruiz", "mañana con el Dr. Ruiz"),
    ("Mi turno del jueves a las 15", "jueves a las 15"),
    ("turno para el viernes", "viernes"),
    ("el jueves a las 15", "el jueves a las 15"),
])
def test_sin_prefijo_del_turno(texto, esperado):
    assert agente.sin_prefijo_del_turno(texto) == esperado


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


# ── Ejecución completa: anonimización, guardrail, resultado y traza ────────────

def ejecutar(mensaje, respuestas):
    modelo = agente.ModeloGuionado(respuestas)
    return agente.ejecutar(mensaje, modelo, datos=DATOS, rag=RAG_FIJO), modelo


def test_ningun_mensaje_al_modelo_contiene_el_dni():
    r, modelo = ejecutar("Soy Juan, DNI 30.123.456. ¿Me cobran si paso mi turno del jueves a las 15?",
                         [agente.pide(("consultar_agenda", {"turno_mencionado": "el jueves a las 15"})),
                          agente.responde("No tiene cargo.")])
    vistos = " ".join(agente.texto_de(m) for llamada in modelo.recibidos for m in llamada)
    assert "30123456" not in vistos and "30.123.456" not in vistos and "[DNI]" in vistos
    assert "Turno identificado" in r.traza[1]["texto"]   # la herramienta sí identificó al paciente


def test_dos_dni_no_llaman_al_modelo():
    r, modelo = ejecutar("Mi DNI es 30.123.456 o 25.678.901, cambiá mi turno", [])
    assert (r.estado, r.motivo) == (agente.PENDIENTE, "dni_multiple") and modelo.recibidos == []
    assert "DNI" in r.respuesta


def test_cargo_inventado_se_descarta():
    r, _ = ejecutar("DNI 30123456. ¿Me cobran si paso mi turno del jueves a las 15?",
                    [agente.pide(("consultar_agenda", {"turno_mencionado": "el jueves a las 15"})),
                     agente.responde("Sí, tiene un cargo de $5.000.")])
    assert (r.estado, r.motivo) == (agente.REVISION_HUMANA, "respuesta_no_verificada")
    assert "$5.000" in r.detalle and r.respuesta == agente.ACUSE_REVISION and r.texto_modelo


def test_respuesta_respaldada_llega_al_paciente():
    final = "Tu turno es el jueves 26/11 a las 15:00 y no tiene cargo. Hay lugar el viernes 27/11 a las 09:00."
    r, _ = ejecutar("DNI 30123456. Quiero pasar mi turno del jueves a las 15 al viernes a la mañana, ¿me cobran?",
                    [agente.pide(("consultar_agenda", {"turno_mencionado": "el jueves a las 15",
                                                       "fecha_deseada": "viernes a la mañana"})),
                     agente.responde(final)])
    assert (r.estado, r.motivo) == (agente.COMPLETADO, "respondida") and r.respuesta == final


def test_horario_inventado_se_descarta():
    r, _ = ejecutar("¿Hay lugar el viernes a la mañana con la Dra. López?",
                    [agente.pide(("consultar_agenda", {"fecha_deseada": "viernes a la mañana", "profesional": "López"})),
                     agente.responde("Sí, el viernes 27/11 a las 11:45.")])
    assert r.motivo == "respuesta_no_verificada" and "11:45" in r.detalle


def test_el_dni_en_la_respuesta_se_descarta():
    r, _ = ejecutar("DNI 30123456, ¿qué llevo al turno?",
                    [agente.responde("Juan (DNI 30.123.456), llevá la orden.")])
    assert r.motivo == "respuesta_no_verificada" and "DNI" in r.detalle


def test_falta_dni_queda_pendiente_con_la_pregunta_del_modelo():
    r, _ = ejecutar("Quiero pasar mi turno del jueves con la Dra. López al viernes",
                    [agente.pide(("consultar_agenda", {"turno_mencionado": "el jueves", "profesional": "Dra. López"})),
                     agente.responde("Para buscar tu turno necesito tu número de DNI. ¿Me lo pasás?")])
    assert (r.estado, r.motivo) == (agente.PENDIENTE, "falta_dni") and "DNI" in r.respuesta


def test_fecha_del_turno_no_entendida_queda_pendiente_con_la_pregunta_del_modelo():
    r, _ = ejecutar("Soy Juan, DNI 30.123.456. ¿Me cobran si paso mi turno del 31/02 al viernes?",
                    [agente.pide(("consultar_agenda", {"turno_mencionado": "31/02"})),
                     agente.responde("No entendí la fecha de tu turno. ¿Qué día es?")])
    assert (r.estado, r.motivo) == (agente.PENDIENTE, "fecha_no_entendida")
    assert r.respuesta == "No entendí la fecha de tu turno. ¿Qué día es?"


def test_fecha_deseada_no_entendida_tambien_queda_pendiente():
    r, _ = ejecutar("¿Hay lugar con la Dra. López cuando puedan?",
                    [agente.pide(("consultar_agenda", {"fecha_deseada": "cuando puedan"})),
                     agente.responde("¿Qué día y en qué horario te queda bien?")])
    assert (r.estado, r.motivo) == (agente.PENDIENTE, "fecha_no_entendida")


def test_falta_dni_tiene_prioridad_sobre_la_fecha_no_entendida():
    r, _ = ejecutar("¿Hay lugar cuando puedan? Y quiero pasar mi turno del jueves",
                    [agente.pide(("consultar_agenda", {"fecha_deseada": "cuando puedan"}),
                                 ("consultar_agenda", {"turno_mencionado": "el jueves"})),
                     agente.responde("¿Me pasás tu DNI y qué día te queda bien?")])
    assert (r.estado, r.motivo) == (agente.PENDIENTE, "falta_dni")


def test_dni_no_registrado_va_a_revision_con_el_acuse():
    r, _ = ejecutar("DNI 40.111.222. ¿Me cobran si cancelo mi turno del jueves?",
                    [agente.pide(("consultar_agenda", {"turno_mencionado": "el jueves"})),
                     agente.responde("No pude encontrarte en el sistema.")])
    assert (r.estado, r.motivo) == (agente.REVISION_HUMANA, "dni_no_registrado")
    assert r.respuesta == agente.ACUSE_REVISION


def test_traza_en_orden_con_la_llamada_interceptada():
    r, _ = ejecutar("DNI 30123456. ¿Me cobran si paso mi turno del jueves a las 15 al viernes? Si no, pasámelo.",
                    [agente.pide(("buscar_informacion_clinica", {"consulta": "cargo por reprogramar"})),
                     agente.pide(("consultar_agenda", {"turno_mencionado": "el jueves a las 15",
                                                       "fecha_deseada": "viernes a la mañana"})),
                     agente.pide(("reprogramar_turno", {"turno_mencionado": "el jueves a las 15",
                                                        "nueva_fecha_hora": "viernes 27/11 09:00"}))])
    pasos = [(p["tipo"], p.get("herramienta")) for p in r.traza]
    assert pasos == [("pide", "buscar_informacion_clinica"), ("resultado", "buscar_informacion_clinica"),
                     ("pide", "consultar_agenda"), ("resultado", "consultar_agenda"),
                     ("interceptada", "reprogramar_turno")]
    assert (r.estado, r.motivo) == (agente.REVISION_HUMANA, "actuador_interceptado")
    assert r.respuesta == agente.RESPUESTA_INTERCEPTADA and r.iteraciones == 3
    assert r.propuesta["argumentos"]["nueva_fecha_hora"] == "viernes 27/11 09:00"


# ── Consola (design D10) ──────────────────────────────────────────────────────

def test_main_en_simulacion_corre_el_lote_e_imprime_la_traza(capsys):
    assert agente.main(["--simulacion", "--pausa", "0"]) == 0
    salida = capsys.readouterr().out
    assert "SIMULACIÓN" in salida
    assert salida.count("COINCIDE con lo esperado") == 6
    assert "✋ INTERCEPTADA reprogramar_turno" in salida
    assert "Resultado: 6/6 casos con lo esperado (simulación)." in salida
    assert "30.123.456" not in salida.split("Enviado al modelo:")[1].splitlines()[0]   # el modelo ve [DNI]


def test_consulta_suelta_sin_modelo_real_no_corre(capsys):
    assert agente.main(["--simulacion", "¿Hay lugar el viernes?"]) == 1
    assert "API key" in capsys.readouterr().out


def test_correr_lote_informa_los_desvios(capsys):
    siempre_responde = lambda caso: agente.ModeloGuionado([agente.responde("Hola, ¿en qué te ayudo?")])
    assert agente.correr_lote(siempre_responde, lambda caso: None, "prueba") == 0
    salida = capsys.readouterr().out
    assert "NO COINCIDE: estado COMPLETADO, se esperaba REVISION_HUMANA" in salida


def test_modelo_con_pausa_espera_antes_de_cada_llamada():
    esperas = []
    modelo = agente.ModeloConPausa(agente.ModeloGuionado([agente.responde("a"), agente.responde("b")]),
                                   lambda: esperas.append(1))
    con_herramientas = modelo.bind_tools([])
    con_herramientas.invoke([])
    con_herramientas.invoke([])
    assert len(esperas) == 2   # la espera decide si pausa (crear_espera no pausa la primera vez)
