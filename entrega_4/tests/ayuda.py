"""Ayudas compartidas de los tests de la E4 (no es un test)."""

import herramientas
import main
import reglas

PADRON = {p["dni"]: p for p in herramientas.cargar_datos()["pacientes"]}


def con_fecha_de_nacimiento(mensaje: str) -> str:
    """El mensaje con la fecha de nacimiento del paciente del DNI, si el DNI está en el padrón (design D8)."""
    dni = reglas.anonimizar_dni(mensaje).dni
    if dni not in PADRON:
        return mensaje
    anio, mes, dia = PADRON[dni]["fecha_nacimiento"].split("-")
    return f"{mensaje} Nací el {dia}/{mes}/{anio}."


def sin_fecha_de_nacimiento(mensaje: str) -> str:
    """Lo que sigue hacia los modelos: el mensaje con la fecha reemplazada por la marca."""
    return main.separar_fecha_nacimiento(mensaje, herramientas.ahora().date()).texto
