# agente-clinica Specification

## Purpose

Responde consultas abiertas de pacientes de la clínica con un agente que elige dinámicamente entre herramientas de solo lectura, sin ejecutar nunca una operación con efecto real y sin que el modelo vea el DNI ni tome decisiones que corresponden al código.

## Requirements

### Requirement: Herramientas clasificadas con docstrings precisos
El agente SHALL disponer de exactamente tres herramientas: `buscar_informacion_clinica` y `consultar_agenda` (sensores, solo leen) y `reprogramar_turno` (actuador, escribe en la agenda). Cada docstring MUST decir qué hace la herramienta, cuándo usarla, cuándo no usarla y qué devuelve.

#### Scenario: Clasificación declarada
- **WHEN** se inspeccionan las herramientas del agente
- **THEN** cada una tiene su tipo (sensor o actuador) declarado en el código y un docstring con su caso de uso

#### Scenario: Pregunta informativa
- **WHEN** el paciente pregunta "¿qué tengo que llevar el día del turno?"
- **THEN** el agente puede responder usando `buscar_informacion_clinica`, sin usar `consultar_agenda` ni `reprogramar_turno`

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

### Requirement: Control de riesgo antes de ejecutar el actuador
Antes de ejecutar cualquier herramienta, el grafo MUST revisar las llamadas que pidió el modelo. Si alguna es `reprogramar_turno`, MUST NOT ejecutarse ninguna de esas llamadas: el grafo termina en `REVISION_HUMANA`, con el motivo `actuador_interceptado` y la operación propuesta (sus argumentos) registrada para quien revise.

#### Scenario: El modelo intenta reprogramar
- **WHEN** el modelo pide `reprogramar_turno`
- **THEN** la agenda no se modifica, el resultado es `REVISION_HUMANA` y la traza muestra la llamada interceptada con sus argumentos

#### Scenario: Actuador junto con un sensor en la misma respuesta
- **WHEN** el modelo pide en la misma respuesta `consultar_agenda` y `reprogramar_turno`
- **THEN** no se ejecuta ninguna de las dos y el resultado es `REVISION_HUMANA`

#### Scenario: Respuesta al paciente cuando se intercepta
- **WHEN** el control de riesgo intercepta el actuador
- **THEN** el paciente recibe una respuesta fija que dice que una persona del equipo va a revisar el pedido, sin afirmar que el turno cambió

### Requirement: El DNI no llega al modelo
El mensaje del paciente MUST anonimizarse antes de entrar al grafo con la misma regla de la Parte A: cada DNI se reemplaza por `[DNI]` y el código guarda el valor. Ninguna herramienta MUST recibir el DNI como argumento del modelo: lo toman del contexto que el código arma para esa ejecución. Con dos o más DNI distintos, el agente no se ejecuta y el resultado es `PENDIENTE`.

#### Scenario: Mensaje con DNI
- **WHEN** el mensaje contiene "DNI 30.123.456"
- **THEN** ningún mensaje enviado al modelo contiene "30123456" ni "30.123.456", y `consultar_agenda` identifica al paciente con el DNI que guardó el código

#### Scenario: Dos DNI distintos
- **WHEN** el mensaje contiene dos números de documento distintos
- **THEN** el modelo no se llama y el resultado es `PENDIENTE`, pidiéndole al paciente que indique su DNI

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

### Requirement: Privacidad de la agenda con identidad solo por DNI
`consultar_agenda` MUST NOT devolver turnos del paciente que no coincidan con lo que él mencionó. Sin DNI, SHALL indicar que falta el DNI; con un DNI fuera del padrón, que no se pudo identificar al paciente; si lo mencionado no coincide con ningún turno o coincide con varios, SHALL indicarlo sin listar los turnos registrados.

#### Scenario: Turno que no coincide
- **WHEN** el paciente identificado menciona un turno del miércoles y su único turno es un jueves
- **THEN** la herramienta indica que no encontró ese turno, sin mencionar el turno del jueves

#### Scenario: Pedido sin DNI
- **WHEN** el paciente menciona su turno pero el mensaje no trae DNI
- **THEN** la herramienta indica que falta el DNI y el resultado del agente es `PENDIENTE`

### Requirement: Guardrail de la respuesta final
Antes de entregarle al paciente la respuesta final del modelo, el sistema MUST verificar que cada monto, fecha y hora que menciona aparezca en lo que devolvieron las herramientas durante esa ejecución, y que no contenga el DNI. Si algún valor no está respaldado, el texto se descarta y el resultado es `REVISION_HUMANA` con el motivo `respuesta_no_verificada`.

#### Scenario: Cargo inventado
- **WHEN** la respuesta final dice "tiene un cargo de $5.000" y ninguna herramienta devolvió ese monto
- **THEN** el paciente no recibe ese texto y el resultado es `REVISION_HUMANA`

#### Scenario: Respuesta respaldada
- **WHEN** todos los montos, fechas y horas de la respuesta final aparecen en los resultados de las herramientas
- **THEN** el paciente recibe la respuesta del modelo

### Requirement: Resultado y traza de cada ejecución
Cada ejecución SHALL devolver un resultado con el estado (`COMPLETADO`, `PENDIENTE` o `REVISION_HUMANA`), el motivo, la respuesta al paciente, las iteraciones y la traza de mensajes: cada pedido de herramienta del modelo con sus argumentos, cada resultado de herramienta y cada llamada interceptada, en orden.

#### Scenario: Traza del test de validación
- **WHEN** el agente usa dos herramientas y después intenta reprogramar
- **THEN** la traza muestra, en orden, las dos herramientas con sus argumentos y resultados y la llamada a `reprogramar_turno` como interceptada

### Requirement: Ejecutable sin API key y con un modelo inyectable
El agente SHALL aceptar el modelo de chat como parámetro, para probarlo con un modelo falso que emite llamadas a herramientas sin usar la API, y SHALL correr el lote en modo simulación cuando no hay key.

#### Scenario: Modelo falso en los tests
- **WHEN** los tests usan un modelo falso que pide `consultar_agenda` y después responde
- **THEN** el grafo ejecuta la herramienta real sobre los datos ficticios y termina sin llamar a ninguna API
