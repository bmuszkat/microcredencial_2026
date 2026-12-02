# trazabilidad-interacciones Specification

## Purpose

Deja un registro persistente y auditable de cada consulta que procesa el asistente (qué entró, qué se respondió, cuánto tardó, por qué componente pasó y con qué versiones de prompt), sin guardar datos personales en claro.

## Requirements

### Requirement: Un registro por interacción
Cada consulta procesada por el punto de entrada SHALL agregar exactamente una línea JSON a un archivo de registro, aunque la consulta termine en un punto de control o con un error de la API.

#### Scenario: Consulta completada
- **WHEN** se procesa una consulta que termina en `COMPLETADO`
- **THEN** el archivo de registro tiene una línea más, que es un JSON válido

#### Scenario: Consulta que falla en la API
- **WHEN** el LLM no responde y la consulta termina en `REVISION_HUMANA`
- **THEN** igual se agrega la línea, con el estado y el motivo de la falla

### Requirement: Campos del registro
Cada línea SHALL incluir:
- la fecha y hora;
- la consulta;
- la respuesta al paciente;
- la duración en segundos;
- el destino, el estado y el motivo;
- las versiones de los prompts que se usaron;
- el proveedor y el modelo;
- el resultado: `correcto`, `parcial`, `incorrecto` o `sin_evaluar`.

#### Scenario: Versiones del prompt según el destino
- **WHEN** una consulta va al agente
- **THEN** el registro lista la versión del prompt de extracción y la del prompt del agente

#### Scenario: Versiones de una pregunta informativa
- **WHEN** una consulta va al RAG
- **THEN** el registro lista la versión del prompt de extracción y la del prompt del RAG

#### Scenario: Consulta sin evaluar
- **WHEN** se procesa una consulta suelta o del modo interactivo
- **THEN** el resultado es `sin_evaluar`

#### Scenario: Consulta comparada con lo esperado
- **WHEN** se procesa un caso que define el destino y el estado esperados
- **THEN** el resultado es `correcto` si coinciden los dos e `incorrecto` si no

### Requirement: Sin datos personales en claro
El registro MUST NOT contener el DNI del paciente ni el identificador de organización del proveedor. La consulta se guarda tal como se le envió al modelo, con `[DNI]`.

#### Scenario: Consulta con DNI
- **WHEN** se procesa "Hola, soy Juan Pérez, DNI 30.123.456. ¿Me cobran si paso mi turno del jueves?"
- **THEN** ninguna línea del registro contiene "30123456" ni "30.123.456"

#### Scenario: Error 429 con el id de organización
- **WHEN** un error de la API trae un `org_…`
- **THEN** el registro lo guarda como `org_[OCULTO]`

### Requirement: Ubicación del registro
El registro SHALL guardarse por defecto en una carpeta de la Entrega 4 que no se sube al repositorio, y MUST poder dirigirse a otro archivo desde la consola.

#### Scenario: Archivo elegido
- **WHEN** se corre el recorrido de demostración indicando otro archivo de registro
- **THEN** las líneas se agregan a ese archivo y no al de por defecto
