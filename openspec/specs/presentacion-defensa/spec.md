# presentacion-defensa Specification

## Purpose

Presentar la defensa de la Clase 8 en sus bloques de tiempo, con los resultados reales del sistema generados desde la evidencia, una demo grabada como plan B y una consulta en vivo al recorrido integrado que no expone la key ni datos personales.

## Requirements

### Requirement: Presentación autocontenida por bloques de la defensa
La presentación SHALL abrirse directamente desde el archivo, sin servidor, sin internet y sin recursos externos, en modo claro y oscuro. Sus diapositivas SHALL seguir los cuatro bloques de la defensa, mostrar el tiempo de cada bloque y navegarse con el teclado y con botones.

#### Scenario: Abrir sin conexión
- **WHEN** se abre `index.html` con doble clic y sin internet
- **THEN** se ven todas las diapositivas con sus datos y la página no pide ningún recurso externo

#### Scenario: Navegación con el teclado
- **WHEN** se presiona la flecha derecha o la barra espaciadora
- **THEN** pasa a la diapositiva siguiente, y la indicación del bloque y el número de diapositiva se actualizan

### Requirement: Resultados literales desde la evidencia
Cada resultado, caso, traza, respuesta y riesgo que muestra la presentación SHALL salir de los archivos del repositorio, generado por código. Los casos de la matriz MUST evaluarse con la misma función que la corrida, y si un archivo no tiene el formato esperado la generación MUST fallar en lugar de completar datos.

#### Scenario: Página al día
- **WHEN** se regenera la página desde los archivos del repositorio
- **THEN** el resultado es idéntico al `index.html` publicado

#### Scenario: Evidencia con un formato inesperado
- **WHEN** la evidencia de la matriz no tiene un caso del lote o el total no coincide con la evaluación
- **THEN** la generación falla nombrando el archivo y el problema

#### Scenario: La matriz con su resultado real
- **WHEN** se muestra la diapositiva de la matriz
- **THEN** aparecen los 20 casos con lo esperado, lo obtenido y si es correcto, y el total coincide con el de `matriz_pruebas.md`

### Requirement: Demo grabada como plan B
La presentación SHALL reproducir paso a paso al menos tres casos reales de la matriz, cada uno de un destino o control distinto, mostrando la consulta tal como la vio el modelo, cada paso con su tipo (regla, LLM o sensor), el estado y la respuesta.

#### Scenario: Reproducir un caso
- **WHEN** se elige un caso grabado y se lo reproduce
- **THEN** los pasos aparecen en el orden de la evidencia y al final se ven el estado y la respuesta reales

### Requirement: Consulta en vivo desde un servidor local
El servidor SHALL escuchar solo en `127.0.0.1` y correr la consulta libre por el recorrido integrado con la key del `.env`. La respuesta MUST incluir el destino, la regla, el estado, la respuesta y los prompts usados, y MUST NOT contener la key, el id de organización, el DNI ni la fecha de nacimiento.

#### Scenario: Consulta en vivo
- **WHEN** con la key en el `.env` se envía una consulta desde la diapositiva de la demo
- **THEN** se muestran el destino, la regla, el estado, la respuesta y los prompts del recorrido real

#### Scenario: Datos sensibles en la respuesta
- **WHEN** el recorrido devuelve un texto con la key, el id de organización, el DNI o la fecha de nacimiento del mensaje
- **THEN** el servidor los reemplaza antes de responder

#### Scenario: Pedido no permitido
- **WHEN** llega un pedido con otro host, sin JSON, demasiado grande o con una consulta vacía o de más de 1000 caracteres
- **THEN** el servidor lo rechaza con el código de error que corresponde y no corre el recorrido

#### Scenario: Sin key
- **WHEN** se levanta el servidor sin key en el `.env`
- **THEN** la página informa que no hay modo en vivo y la demo grabada sigue disponible
