# Proposal

## Why

La Clase 8 es la defensa del trabajo final, en 15 minutos con cuatro bloques:

1. problema y arquitectura (0–3);
2. demo del recorrido con 2 o 3 consultas reales (3–9);
3. robustez: matriz, guardrail en vivo y ficha de riesgos (9–12);
4. límites, próximos pasos y preguntas (12–15).

Hoy el material está repartido entre el informe, la tabla de la matriz, la ficha y la consola de `main.py`. Hace falta una presentación que siga esos bloques, que muestre los resultados reales sin copiarlos a mano y que permita la demo en vivo. Además tiene que tener un plan B si la API falla, como recomienda la consigna de la E4.

## What Changes

- **Nueva presentación en `entrega_4/presentacion/`**, con el mismo patrón que la demo de la E3:
  - `index.html` autocontenido: se abre con doble clic, sin internet ni recursos externos, en claro u oscuro;
  - `generar.py` arma la página a partir de la evidencia;
  - `plantilla.html` define las diapositivas y el código de la página.
- **Diapositivas por bloque de la defensa**, con el tiempo de cada bloque y un reloj de 15 minutos:
  - portada y problema;
  - arquitectura (el recorrido con el enrutador, la identidad y el registro);
  - el hilo de las entregas con sus resultados reales (E2 46/50, E3 12/12, 5/5 y 6/6, E4 19/20);
  - la demo;
  - la matriz;
  - los guardrails;
  - el caso M06;
  - la ficha de riesgos;
  - los límites y las preguntas.

  Se navega con el teclado (flechas, espacio, inicio y fin) y con botones.
- **Datos literales de la evidencia.** La generación falla si un archivo no tiene el formato esperado, en lugar de completar datos. Salen de:
  - la tabla de la matriz: los 20 casos de `matriz.json` evaluados contra `evidencia/matriz_groq_2026-12-07.jsonl` con `matriz.evaluar_caso`;
  - las trazas de `evidencia/matriz_groq_2026-12-07.txt`;
  - la ficha, desde `ficha_riesgos.md`;
  - los resultados de las entregas anteriores, de sus evidencias.
- **Demo grabada (plan B).** Tres casos reales de la matriz se reproducen paso a paso:
  - el agente con el cargo (M09);
  - el RAG con una obra social que no está en el corpus (M16);
  - la identidad que no coincide (M08).
- **Modo en vivo con un servidor local** (`servidor.py`, solo en `127.0.0.1`):
  - la diapositiva de la demo suma un cuadro para hacerle una consulta libre al recorrido real (`main.atender`) con la key del `.env`;
  - muestra el destino, la regla, el estado, la respuesta y los prompts usados;
  - la respuesta nunca contiene la key, el id de organización, el DNI ni la fecha de nacimiento;
  - sin key, lo avisa y quedan las trazas grabadas.
- **README e informe:** cómo abrir la presentación y cómo levantar el modo en vivo.

### Fuera de alcance

- **Cambios en el recorrido, la matriz o la evidencia:** la presentación solo lee lo que ya está.
- **Un deck exportable a PPTX o PDF:** se eligió el HTML en el repo, como la demo de la E3.
- **Grabar una corrida nueva para la presentación:** se usa la corrida real de la matriz del 07/12/2026.

## Capabilities

### New Capabilities

- `presentacion-defensa`: la presentación de la defensa de la Clase 8. Organiza los bloques de la defensa, muestra los resultados reales generados desde la evidencia, reproduce casos grabados como plan B y ofrece una consulta en vivo al recorrido integrado desde un servidor local que no expone la key ni datos personales. Cubre la conexión con la Clase 8 que pide la consigna de la E4 (bloques 2, 3 y 4).

### Modified Capabilities

(ninguna: la presentación usa el recorrido y la matriz sin cambiar sus requisitos)

## Impact

- **Código nuevo:**
  - `entrega_4/presentacion/generar.py`, `plantilla.html`, `index.html` (generado) y `servidor.py`;
  - `entrega_4/tests/test_presentacion.py`.
- **Se reutilizan:**
  - `entrega_4/main.py`: `atender`, `componentes_reales`, `separar_fecha_nacimiento` y `ocultar_dni`;
  - `entrega_4/matriz.py`: `cargar_matriz`, `leer_evidencia` y `evaluar_caso`;
  - de la demo de la E3, el patrón de la plantilla y los controles del servidor (`limpiar` con los patrones de keys).
- **Sin dependencias nuevas:** biblioteca estándar de Python, y HTML, CSS y JS sin librerías.
- **Costo de API:** cero para generar y abrir la página. En vivo, cada consulta hace de 1 a 5 llamadas, con la pausa del recorrido.
