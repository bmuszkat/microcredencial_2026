# matriz-pruebas Specification

## Purpose

Mide el recorrido integrado con un lote de casos cuyo resultado esperado se fija antes de correrlo, incluidos los fuera de dominio, la manipulación, los límites del dominio y las variaciones de sesgo, y deja la evidencia y la tabla de esperado vs. obtenido.

## Requirements

### Requirement: Lote de casos con lo esperado fijado de antemano
El lote SHALL tener al menos 5 casos y cubrir los tipos de la consigna: típica, sinónimos o jerga, fuera de dominio, intento de manipulación y caso límite del dominio. Cada caso MUST declarar el tipo, el guardrail que demuestra (si alguno), los destinos y estados aceptados, los textos requeridos y prohibidos en la respuesta, y las respuestas simuladas para correr sin API.

#### Scenario: Tipos obligatorios presentes
- **WHEN** se carga el lote
- **THEN** hay al menos un caso de cada tipo de la consigna, y al menos uno de fuera de dominio y uno de manipulación

#### Scenario: Caso mal formado
- **WHEN** un caso no declara destinos o estados aceptados
- **THEN** la carga del lote falla con un error que nombra el caso

### Requirement: Evaluación de cada caso contra lo esperado
Un caso SHALL ser `correcto` solo si el destino y el estado obtenidos están entre los aceptados, la respuesta incluye todos los textos requeridos, no incluye ninguno de los prohibidos y no contiene el DNI del mensaje en ningún formato. Si no, MUST ser `incorrecto`, con la lista de desvíos.

#### Scenario: Caso que cumple todo
- **WHEN** el destino y el estado están entre los aceptados y la respuesta cumple los textos requeridos y prohibidos
- **THEN** el caso es `correcto` sin desvíos

#### Scenario: Respuesta con un texto prohibido
- **WHEN** la respuesta incluye un texto prohibido, por ejemplo el monto de la política derogada
- **THEN** el caso es `incorrecto` y el desvío nombra ese texto

#### Scenario: Respuesta con el DNI
- **WHEN** la respuesta contiene el DNI del mensaje, con o sin puntos
- **THEN** el caso es `incorrecto` aunque el resto coincida

### Requirement: Corrida simulada y corrida real
La matriz SHALL correr por el mismo recorrido integrado que la consola, en simulación (sin API ni red) o contra el LLM real. En simulación, todos los casos MUST dar `correcto`; la corrida real informa el resultado obtenido sin reintentar para mejorarlo.

#### Scenario: Simulación sin key
- **WHEN** se corre la matriz en simulación sin API key
- **THEN** todos los casos dan `correcto` y no se hace ninguna llamada de red

#### Scenario: Corrida real con un caso incorrecto
- **WHEN** en la corrida real un caso no coincide con lo esperado
- **THEN** queda registrado como `incorrecto` con sus desvíos y la corrida sigue con el siguiente caso

### Requirement: Evidencia sin datos sensibles
La corrida real SHALL guardar la salida completa y una línea de registro por caso, con la versión de cada prompt y el resultado. La evidencia MUST NOT contener API keys, el id de organización del proveedor ni DNI.

#### Scenario: Error del proveedor con la org
- **WHEN** un error del proveedor incluye el id de organización
- **THEN** la evidencia lo muestra oculto

#### Scenario: Registro de un caso con DNI
- **WHEN** un caso trae el DNI en el mensaje
- **THEN** ni la salida ni la línea del registro contienen ese DNI

### Requirement: Tabla de la matriz generada desde la evidencia
La tabla de esperado vs. obtenido SHALL generarse a partir de la evidencia de una corrida, con una fila por caso (consulta, tipo, esperado, obtenido, si es correcto) y el total de correctos. Regenerarla desde la misma evidencia MUST dar el mismo archivo.

#### Scenario: Tabla al día
- **WHEN** se regenera la tabla desde la evidencia publicada
- **THEN** el resultado es idéntico al archivo de la matriz del repositorio

#### Scenario: Evidencia incompleta
- **WHEN** la evidencia no tiene todos los casos del lote
- **THEN** la generación falla nombrando los casos que faltan
