# Tasks

## 1. Datos desde la evidencia

- [x] 1.1 Implementar en `entrega_3/demo/generar.py` el resultado de la Entrega 2 desde `evaluacion_v2.json` y los parsers de las cuatro evidencias (design D2): workflow (9 y 12 casos), comparación (5 preguntas) y agente (6 casos), con respuestas de varias líneas y error con archivo y línea ante una línea desconocida. Tests en `entrega_3/tests/test_demo.py`: 46/50 de la Entrega 2, cantidad de casos, `Resultado` coincidente, A1 con la llamada interceptada, una respuesta de varias líneas completa y el error. Verificar con `pytest entrega_3`

## 2. Página

- [x] 2.1 Escribir `entrega_3/demo/plantilla.html` (design D3 y D4) con el hilo conductor, el reproductor del agente con el diagrama del grafo, la comparación del RAG y los casos del workflow; que `generar.py` escriba `entrega_3/demo/index.html`. Tests: regenerar da el `index.html` commiteado, la página no carga nada de otro origen, ningún archivo de `entrega_3/demo/` contiene `gsk_`, `sk-`, `AIza`, `sk-ant-` u `org_`, y generar con una key falsa en el entorno no la incluye en la página. Verificar con `python entrega_3/demo/generar.py`, abriendo la página con doble clic en claro, oscuro y ancho de celular, y con **tu revisión antes del commit**

## 3. Modo local

- [ ] 3.1 Implementar `entrega_3/demo/servidor.py` (design D5) y el cuadro de consulta libre en la plantilla. Tests con un modelo falso: la consulta devuelve la traza, la key falsa no aparece en ninguna respuesta, mensaje vacío o largo → 400, sin key → `/api/estado` lo informa y `/api/consulta` responde 503, escucha en `127.0.0.1`. Verificar con `pytest` y con `python entrega_3/demo/servidor.py` y una consulta real desde el navegador

## 4. Documentación

- [ ] 4.1 Actualizar el `README.md` (comandos de la demo y la carpeta en la estructura) y sumar una línea en la Parte C del informe que apunte a la demo. Verificar que los comandos corren tal cual desde la raíz

## 5. Verificación final

- [ ] 5.1 Correr la suite completa, `python entrega_3/demo/generar.py` sin cambios en `git status`, buscar keys en el historial (`gsk_`, `sk-`, `AIza`, `sk-ant-`, `org_`) y `openspec validate entrega-3-demo --strict`

## Workflow follow-up

- Revisión del usuario y push.
- Archivar el cambio con `/opsx:archive` para sumar la spec `demo-entrega` a las vigentes.
- Opcional: publicar la página (sin el modo local) como enlace privado para compartir, si el usuario lo pide.
