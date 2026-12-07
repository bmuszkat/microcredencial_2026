# Spec Delta

## ADDED Requirements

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
