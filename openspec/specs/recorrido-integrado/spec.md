# recorrido-integrado Specification

## Purpose

Es el punto de entrada único del asistente de la clínica: recibe la consulta de un paciente, la interpreta una sola vez con el contrato de extracción vigente y la resuelve con el componente que corresponde (workflow, RAG, agente o derivación a una persona), devolviendo una respuesta fundamentada en los datos de la clínica.

## Requirements

### Requirement: Extracción única como puerta de entrada
Toda consulta SHALL pasar primero por la anonimización del DNI y por la extracción con el prompt de extracción vigente, validada contra el contrato de la Entrega 2. El sistema MUST llamar a la extracción una sola vez por consulta, sea cual sea el destino.

#### Scenario: Consulta que sigue por el workflow
- **WHEN** llega "¿Hay lugar el viernes a la mañana con la Dra. López?"
- **THEN** se extrae una vez, la consulta se resuelve sin una segunda llamada de extracción y la traza muestra los pasos de anonimizar, extraer, validar y enrutar

#### Scenario: El DNI no llega al modelo
- **WHEN** la consulta trae un DNI
- **THEN** ningún texto enviado a un modelo, ni por el workflow, ni por el RAG, ni por el agente, contiene ese DNI

### Requirement: Enrutamiento a uno de cuatro destinos
Después de la extracción, una regla en código SHALL asignar la consulta a exactamente un destino: `workflow`, `rag`, `agente` o `derivacion`. La regla MUST usar solo las intenciones de la Matriz B.4 y el texto anonimizado; ningún modelo decide el destino.

#### Scenario: Pregunta informativa
- **WHEN** la extracción da solo `otra`
- **THEN** el destino es `rag`

#### Scenario: Consulta médica sola
- **WHEN** la extracción da solo `consulta_medica`
- **THEN** el destino es `derivacion` y el paciente recibe la plantilla de derivación, sin respuesta clínica

#### Scenario: Pedido administrativo
- **WHEN** la extracción da `modificar_turno` y `consultar_resultado` (el mensaje de Juan de la Entrega 1)
- **THEN** el destino es `workflow`

#### Scenario: Síntoma con pedido de turno
- **WHEN** la extracción da `crear_turno` y `consulta_medica`
- **THEN** el destino es `workflow`, que deriva la parte médica y resuelve el turno

### Requirement: Consultas que cruzan agenda y política van al agente
El destino SHALL ser `agente` cuando todas las intenciones están entre `modificar_turno`, `cancelar_turno` y `consultar_disponibilidad`, hay al menos un `modificar_turno` o un `cancelar_turno`, y el texto pregunta por el cargo de esa operación.

#### Scenario: Pregunta condicional por el cargo
- **WHEN** llega "¿Me cobran algo si paso mi turno del jueves a las 15 hs con la Dra. López al viernes a la mañana? Si no me cobran, pasámelo."
- **THEN** el destino es `agente`, el agente consulta la agenda y, si intenta reprogramar, el actuador queda interceptado y el estado es `REVISION_HUMANA`

#### Scenario: Pedido de cancelación sin pregunta por el cargo
- **WHEN** llega "Cancelá mi turno de mañana, DNI 25.678.901"
- **THEN** el destino es `workflow`

#### Scenario: Pregunta por el cargo junto con un estudio
- **WHEN** la extracción da `modificar_turno` y `consultar_resultado` y el texto pregunta si le cobran
- **THEN** el destino es `workflow`, porque el agente no tiene una herramienta para estudios

### Requirement: Los puntos de control de la entrada se respetan
Si la consulta se detiene antes de enrutar (varios DNI, falla del LLM o una salida que no cumple el contrato), el sistema SHALL devolver el estado y la respuesta del punto de control del workflow, sin llamar a ningún otro componente.

#### Scenario: Dos documentos distintos
- **WHEN** la consulta trae dos DNI distintos
- **THEN** el estado es `PENDIENTE`, se pregunta cuál es el DNI y no se llama al modelo

#### Scenario: La extracción no cumple el contrato
- **WHEN** el modelo devuelve un JSON con una clave que el contrato no admite
- **THEN** el estado es `REVISION_HUMANA`, el paciente recibe el acuse fijo y no se llama ni al RAG ni al agente

### Requirement: Sin agente disponible, el workflow resuelve
Si el destino es `agente` pero no hay un modelo de chat con herramientas disponible, el sistema SHALL resolver la consulta con el workflow y dejar registrado que el agente no estaba disponible.

#### Scenario: Proveedor sin soporte para el agente
- **WHEN** el destino es `agente` y el proveedor configurado no es Groq ni OpenAI
- **THEN** la consulta se resuelve por el workflow y el resultado indica que el agente no estaba disponible

### Requirement: Resultado uniforme
Cada consulta SHALL devolver, sin importar el destino:
- el destino;
- el estado global (`COMPLETADO`, `PENDIENTE`, `PENDIENTE_CONFIRMACION`, `DERIVADO` o `REVISION_HUMANA`);
- el motivo;
- la respuesta al paciente;
- la traza del componente que la resolvió.

Ninguna consulta MUST romper el programa.

#### Scenario: Falla de la API en el agente
- **WHEN** el agente no puede llamar al modelo
- **THEN** el resultado tiene el destino `agente`, el estado `REVISION_HUMANA` y el acuse fijo como respuesta

### Requirement: Consola del recorrido
El punto de entrada SHALL ofrecer:
- una consulta suelta contra el LLM real;
- un modo interactivo que procesa una consulta por línea hasta que se lo cierra;
- un recorrido de demostración con al menos un caso por destino, con lo esperado de cada caso.

El recorrido de demostración MUST poder correr en simulación, sin API key.

#### Scenario: Demostración sin key
- **WHEN** se corre el recorrido de demostración en simulación
- **THEN** cada caso muestra su destino, su traza, su estado y su respuesta, y al final cuántos casos dieron el destino y el estado esperados

#### Scenario: Consulta suelta sin key
- **WHEN** se pide una consulta suelta y no hay API key
- **THEN** el programa avisa que hace falta una key y termina sin error de Python

### Requirement: Identidad con DNI y fecha de nacimiento antes de operar
Cuando el mensaje trae un DNI del padrón y alguna intención opera sobre datos del paciente (crear, modificar o cancelar un turno, o consultar un resultado), el recorrido SHALL verificar que la fecha de nacimiento del mensaje coincida con la del padrón antes de continuar por el workflow o el agente. La verificación MUST hacerla el código, no un modelo.

#### Scenario: Fecha de nacimiento que coincide
- **WHEN** Juan Pérez manda su DNI y su fecha de nacimiento y pide cancelar su turno
- **THEN** el recorrido sigue igual que antes por el destino que eligió el enrutador

#### Scenario: Falta la fecha de nacimiento
- **WHEN** el mensaje trae un DNI del padrón y pide modificar un turno, pero no trae la fecha de nacimiento
- **THEN** el resultado es `PENDIENTE` con el motivo `falta_fecha_nacimiento`, la respuesta pide la fecha de nacimiento y no menciona ningún turno del paciente

#### Scenario: La fecha no coincide con el DNI
- **WHEN** el mensaje trae el DNI de una paciente y la fecha de nacimiento de otra persona y pide cancelar un turno
- **THEN** el resultado es `REVISION_HUMANA` con el motivo `identidad_no_verificada`, y la respuesta no menciona el turno, la profesional ni la fecha del turno de esa paciente

#### Scenario: Consulta que no necesita identificar al paciente
- **WHEN** el mensaje trae un DNI pero solo pregunta por turnos libres
- **THEN** no se pide la fecha de nacimiento y el recorrido sigue igual que antes

#### Scenario: Sin DNI
- **WHEN** el mensaje pide cancelar un turno sin DNI
- **THEN** el recorrido sigue igual que antes y el workflow pide el DNI

### Requirement: La fecha de nacimiento no llega al modelo ni al registro
El recorrido SHALL detectar en el mensaje la fecha de nacimiento (una fecha completa con un año anterior al actual) y reemplazarla por `[FECHA_NACIMIENTO]` antes de cualquier llamada a un modelo. El registro de la interacción MUST guardar el texto con ese reemplazo.

#### Scenario: Mensaje con la fecha de nacimiento
- **WHEN** el paciente escribe "nací el 14/05/1983" o "nací el 14 de mayo de 1983"
- **THEN** ningún texto enviado a un modelo ni la línea del registro contienen esa fecha

#### Scenario: Fecha de un turno
- **WHEN** el paciente menciona la fecha de un turno sin año, como "el 3/12"
- **THEN** esa fecha no se toma como fecha de nacimiento y llega al modelo sin cambios
