# Spec Delta

## MODIFIED Requirements

### Requirement: Estado y condición de finalización
El grafo SHALL tener un estado con `messages` (acumulados con `operator.add`) e `iteraciones`. La ejecución MUST terminar cuando el modelo responde sin pedir herramientas, cuando el control de riesgo intercepta el actuador o cuando las iteraciones llegan al máximo configurado; en este último caso el resultado es `REVISION_HUMANA`. Si una herramienta no entendió una fecha del paciente y el modelo termina respondiendo, el resultado MUST ser `PENDIENTE` con el motivo `fecha_no_entendida`; si además falta el DNI, el motivo es `falta_dni`.

#### Scenario: Respuesta sin herramientas
- **WHEN** el modelo responde con texto y sin pedir herramientas
- **THEN** el grafo termina y el contador de iteraciones refleja cuántas veces se llamó al modelo

#### Scenario: Modelo que no deja de pedir herramientas
- **WHEN** un modelo pide una herramienta en cada iteración sin responder
- **THEN** el grafo termina al llegar al máximo de iteraciones, con el resultado `REVISION_HUMANA` y el motivo `limite_iteraciones`

#### Scenario: Fecha del turno no entendida
- **WHEN** `consultar_agenda` no entiende la fecha del turno mencionado y el modelo responde preguntándole al paciente qué día es
- **THEN** el resultado es `PENDIENTE` con el motivo `fecha_no_entendida`, no `COMPLETADO`

#### Scenario: Falta el DNI y la fecha no se entendió
- **WHEN** en la misma ejecución falta el DNI y una fecha no se entendió
- **THEN** el resultado es `PENDIENTE` con el motivo `falta_dni`

### Requirement: Las herramientas devuelven decisiones calculadas por código
`consultar_agenda` SHALL convertir las fechas con las reglas de la Parte A, identificar el turno del paciente (exactamente uno de sus turnos futuros), calcular el cargo con la política vigente y devolver turnos libres reales de la agenda. El resultado MUST incluir el cargo ya calculado, para que el modelo no lo deduzca. Antes de convertir la fecha del turno mencionado, la herramienta MUST quitar el prefijo con que el modelo nombra el turno ("el turno de", "mi turno del") para que no cambie cómo se lee la fecha.

#### Scenario: Turno identificado con cargo calculado
- **WHEN** el paciente identificado menciona su turno del jueves a las 15 con la Dra. López y pide el viernes a la mañana
- **THEN** la herramienta devuelve ese turno, el cargo que corresponde según la política y hasta 3 turnos libres del viernes a la mañana con esa profesional

#### Scenario: Consulta de disponibilidad sin turno
- **WHEN** el modelo pide solo turnos libres de una fecha
- **THEN** la herramienta responde sin necesitar el DNI

#### Scenario: Turno mencionado con la frase entera
- **WHEN** la paciente identificada tiene un turno mañana con el Dr. Ruiz y el modelo pasa como turno mencionado "el turno de mañana con el Dr. Ruiz"
- **THEN** la herramienta identifica ese turno y devuelve su cargo, igual que si hubiera recibido "mañana"
