# demo-entrega Specification

## Purpose

Mostrar de forma visual las corridas reales de la Entrega 3 (workflow, RAG y agente) y permitir correr el agente con una consulta libre en la compu del grupo, sin exponer la API key.

## Requirements

### Requirement: Página autocontenida
La página SHALL abrirse directamente desde el archivo, sin servidor, sin conexión a internet y sin cargar recursos externos, y SHALL verse correctamente en modo claro y oscuro y en el ancho de un celular.

#### Scenario: Abrir con doble clic
- **WHEN** se abre `index.html` desde el explorador de archivos sin conexión
- **THEN** se ven todas las secciones con sus datos y la página no intenta cargar nada de otro origen

### Requirement: Datos literales de las corridas reales
Cada caso, traza, respuesta y resultado que muestra la página SHALL salir de los archivos de evidencia y de los lotes del repositorio, generado por código. Si una evidencia no tiene el formato esperado, la generación SHALL fallar en lugar de completar datos.

#### Scenario: Página al día con la evidencia
- **WHEN** se vuelve a generar la página desde las evidencias commiteadas
- **THEN** el resultado es idéntico a la página commiteada

#### Scenario: La página no contiene la key
- **WHEN** se genera la página con una key en el entorno
- **THEN** ni la página ni ningún archivo de la demo contienen la key ni un patrón de key

#### Scenario: Evidencia con un formato desconocido
- **WHEN** una línea de una traza no tiene ningún formato conocido
- **THEN** la generación termina con un error que indica el archivo y la línea

#### Scenario: Resultados coinciden con la evidencia
- **WHEN** se genera la página
- **THEN** la cantidad de casos que coinciden con lo esperado es la misma que dice la línea de resultado de cada evidencia

### Requirement: Hilo conductor con los resultados reales
La página SHALL mostrar el recorrido Entrega 2 → workflow → RAG → agente con el resultado de la corrida real de cada parte y el modelo con el que se corrió.

#### Scenario: Resultados del hilo conductor
- **WHEN** se abre la página
- **THEN** se ven 46/50 de la extracción de la Entrega 2, 9/9 y 12/12 del workflow, 5/5 de la comparación del RAG y 6/6 del agente, cada uno con su fecha de corrida

### Requirement: Reproductor de trazas del agente
La página SHALL reproducir paso a paso la traza real de cada caso del lote del agente, mostrando el mensaje que vio el modelo, cada herramienta pedida con su resultado, la respuesta y el estado final, y SHALL resaltar en el diagrama del grafo el nodo de cada paso. Una llamada interceptada SHALL destacarse como no ejecutada.

#### Scenario: Caso del test C.4
- **WHEN** se reproduce el caso A1
- **THEN** se ve consultar_agenda con su resultado, después reprogramar_turno marcada como interceptada y no ejecutada, y el estado REVISION_HUMANA

#### Scenario: Movimiento reducido
- **WHEN** el sistema operativo pide reducir el movimiento
- **THEN** los pasos se muestran sin animaciones y se pueden avanzar a mano

### Requirement: Comparación del RAG y casos del workflow
La página SHALL mostrar cada pregunta de la comparación B.3 con la respuesta sin grounding y la respuesta con RAG (con sus citas), y los casos del lote del workflow con su estado y su traza paso a paso, marcando dónde se detuvo cada uno.

#### Scenario: Pregunta fuera del corpus
- **WHEN** se mira la pregunta fuera del corpus de la comparación
- **THEN** se ve la respuesta inventada sin grounding junto al texto de que no hay información oficial

#### Scenario: Caso del workflow que se detiene
- **WHEN** se abre la traza de un caso que termina en REVISION_HUMANA
- **THEN** el último paso ejecutado aparece marcado como el punto donde se detuvo

### Requirement: Modo local con el agente real
El servidor local SHALL servir la página solo en la propia compu y SHALL correr el agente real con una consulta libre, usando la key del `.env`. Las respuestas SHALL contener la traza y el estado, nunca la key ni el identificador de la organización. Sin key, SHALL informarlo y la página SHALL seguir con las trazas grabadas.

#### Scenario: Consulta libre con key
- **WHEN** con el servidor corriendo y una key en el `.env` se envía una consulta desde la página
- **THEN** la página muestra la traza del agente real, con el DNI reemplazado por `[DNI]`, y el estado final

#### Scenario: Sin key
- **WHEN** el servidor corre sin key
- **THEN** la página indica que el modo en vivo no está disponible y el resto funciona con las trazas grabadas

#### Scenario: La key no sale del servidor
- **WHEN** se responde una consulta
- **THEN** ninguna respuesta del servidor contiene la key ni un identificador de organización

#### Scenario: Solo desde la propia compu
- **WHEN** se inicia el servidor
- **THEN** escucha solo en la dirección local y rechaza consultas vacías o de más de 1000 caracteres
