# Proyecto final · Mundial y composición de comidas

IA Generativa Avanzada y Sistemas Multi Agente, UTDT. Luca de los Santos, Felipe Caracoix y Juan Ignacio Elosegui.

El Bloque 1 usa el loop manual del Mundial desarrollado por Juan Ignacio sobre el kit docente. El Bloque 2 usa `ChatOllama` de LangChain y un loop instrumentado sobre FoodData Central. Como en los TPs anteriores, el código de evaluación se ejecuta desde Python y el notebook organiza las corridas de Colab.

- [Enunciado](ENUNCIADO.md) y [propuesta revisada](propuesta.md).
- [Piloto T4 y tabla revisada](factibilidad_resultados.md), [anexo metodológico](registro_factibilidad.md) y [15 tareas](lista_tareas.md).
- [Registro de decisiones](decision_log.md) y [borrador del informe](informe_final.md).
- [Guía original del kit](README_KIT.md) y [atribuciones](LICENCIAS.md).

## Ejecutar en Colab T4

Generá el ZIP con `uv run python empaquetar_colab.py`. Abrí [proyecto_final.ipynb](colab/proyecto_final.ipynb), activá GPU T4 y cargá `proyecto_final_colab.zip` cuando lo solicite. El cuaderno verifica la GPU, prepara ensayos y deja las celdas de medición completa para después del diagnóstico. Si usás Drive, las trazas permanecen entre sesiones con el mismo identificador de corrida. La última celda exporta las carpetas `trazas/`, `resultados/` y `tareas/` para incorporarlas al repo.

El [notebook del piloto mínimo](colab/factibilidad_comidas.ipynb) se conserva aparte. Sus salidas originales están en `resultados/piloto_2026-11-18/originales`.

## Ejecutar localmente

Necesitás Python 3.11+, [uv](https://docs.astral.sh/uv/) y [Ollama](https://ollama.com/download). El kit toma 0.40.10 como referencia y el piloto usó 0.40.16. Cada corrida registra versión y digest reales. Dejá Ollama sirviendo en el puerto local habitual o definí `OLLAMA_HOST`.

```bash
uv sync --locked --extra comidas
uv run python datos/descargar.py
uv run python tareas/verificadores.py
uv run pytest -q
ollama pull qwen3:8b
```

La descarga de datos prepara SQLite del Mundial. Los catálogos de comidas y sus manifiestos vienen incluidos. `uv run preparar_anexo.py` reconstruye esos archivos y las referencias originales.

### Bloque 1 · Mundial

```bash
uv run agente.py -p "¿Qué edad tenía el goleador del Mundial 1978 el día de la final?" --log trazas/ensayo_mundial
uv run correr_todas.py --corrida trazas/mundial --reanudar
uv run libro_cerrado.py --corrida trazas/mundial_cerrado --reanudar
uv run evaluar.py --corrida trazas/mundial
uv run evaluar.py --corrida trazas/mundial_cerrado
```

El loop registra argumentos, resultados y motivos. La herramienta `partidos` puede filtrar por equipo y por definición por penales para acotar el resultado.

Las corridas locales de desarrollo con `qwen3:8b` se conservan en `trazas/b1_v1_local` y `trazas/b1_v2_local`. La v1 obtuvo 23/30 y la v2 25/30. Se ejecutaron en una RTX 3050. Para repetir el código exacto de la v2, usá el commit `06325837413644381b0a7e148352e9c6b7cb64a4`. El [registro original](registros_desarrollo/mundial_2026-11-23.md) describe también los cambios entre v1 y v2. Las corridas de comparación en Colab T4 se guardan aparte en `trazas/mundial` y `trazas/mundial_cerrado`.

### Bloque 2 · Comidas

```bash
uv run experimentar_comidas.py correr --fase piloto --condiciones base,plan,verifica,plan_verifica --salida trazas/comidas_piloto
uv run evaluar_comidas.py --corrida trazas/comidas_piloto --csv resultados/comidas_piloto.csv
uv run experimentar_comidas.py correr --fase diagnostico --catalogo 50 --condiciones base,libro_abierto --salida trazas/escala50
uv run evaluar_comidas.py --corrida trazas/escala50 --csv resultados/escala50.csv
```

Si libro abierto iguala o supera a base, repetí el diagnóstico con `--catalogo 100 --salida trazas/escala100`. Si el catálogo completo excede la ventana, fijá una ventana común para la comparación y registrá el cambio antes de medir. Revisen las referencias, las [dos paráfrasis por cada tarea](tareas/parafrasis_comidas.json) y la decisión sobre la escala antes del congelamiento.

```bash
uv run experimentar_comidas.py congelar --catalogo 50 --salida tareas/congelado.json
uv run experimentar_comidas.py correr --fase prueba --catalogo 50 --salida trazas/comidas_final
uv run evaluar_comidas.py --corrida trazas/comidas_final --csv resultados/comidas_final.csv
```

Usá 100 en ambos comandos si esa fue la escala elegida. Las tareas completas se reanudan desde las trazas. Usá la misma versión del código, configuración, modelo y catálogo. `--solo com-001,com-013` o `--formulacion 0` sirven para dividir la corrida. Para preservar una corrida previa al probar un arreglo, elegí una carpeta nueva.

### Evaluación según el notebook B

| Comparación | Qué pone a prueba |
| --- | --- |
| Base, libro cerrado, libro abierto y camino fijo | Aporte del acceso a datos y de decidir el flujo |
| Base vs. plan y verifica vs. plan + verifica | Efecto de una llamada inicial de planificación |
| Base vs. verifica y plan vs. plan + verifica | Efecto de exigir validación del menú final con las herramientas y el contrato compartidos |
| Tres redacciones por tarea | Sensibilidad a la formulación con temperatura 0 |
| Control opcional de voto | Aciertos y gasto observado con un mismo tope de llamadas y tokens |

El control `voto` reparte los topes entre tres intentos de base a temperatura 0,7, con semillas registradas. Ejecutalo agregando `--condiciones voto` en la misma carpeta. Cuesta hasta 360 llamadas adicionales si se corre sobre las 45 preguntas. El presupuesto principal del anexo se mantiene en 1.750. La comparación informa el costo observado de cada condición porque compartir tope permite gastos reales distintos. Para las tareas con tres intentos reporta también cuántas acertaron al menos una vez y cuántas acertaron las tres.

El evaluador reporta acierto, costo, abstenciones, infracciones, victorias y derrotas de a pares, test de signo por redacción y frontera acierto/tokens. La redacción original es la comparación principal. Las paráfrasis comparten caso y referencia. El CSV mide reutilización de identificadores entre herramientas en pasos distintos y marca posibles eventos para revisar. Como en el notebook B, leé las trazas de desarrollo desde el inicio y anotá la primera falla confirmada, la evidencia y el cambio que decidiste probar.

## Revisar la entrega y ensayar la defensa

Después de incorporar las salidas de Colab, ejecutá `uv run auditar_entrega.py`. El comando cuenta tareas con evidencia del servidor y muestra qué corridas faltan. Los evaluadores de cada bloque calculan aciertos y costos. Elegí una traza fallida del Mundial, registrá el primer fallo verificable y conservá la traza de la misma tarea después del arreglo. Agregá el ejemplo de una abstención correcta junto con el dato que faltaba.

Para una pregunta nueva, `consultar_comidas.py` usa el mismo agente, catálogo y harness que el experimento, sin reiniciar una corrida de evaluación. Para un menú nuevo, pasá los límites numéricos y el inventario en `--sesion`. El verificador aplica los campos estructurados de esa sesión.

```bash
uv run consultar_comidas.py -p "¿Cuánta proteína aporta una porción de 50 g de queso cottage entero?" --log trazas/demo_calculo
uv run consultar_comidas.py -p "Armá un menú de tres ingredientes con este inventario." --sesion colab/sesion_demo_comidas.json --log trazas/demo_menu
uv run ver_traza.py trazas/demo_menu/libre.jsonl
```

Para la defensa de 12 minutos, reservá 2 minutos para el problema y la afirmación, 4 para la demo con la traza abierta, 4 para la comparación central y 2 para las limitaciones y el cierre. Prepará el entorno y el modelo antes de iniciar. Los integrantes deben poder explicar cuándo termina el loop, qué cambia en A y B y cómo se calculan los aciertos.

Se adaptó el [kit docente, commit 8c1f96d](https://github.com/solidgoldmagickarp/proyecto-final-ditella/tree/8c1f96deab85d8313ea34d3e7d6bd8711026689e). El diseño toma de los notebooks A y B la planificación estructurada y las comparaciones por tarea, y de las diapositivas el contrato del loop y sus límites. La organización se contrastó con el [TP de RAG](https://github.com/juanignacioelosegui/projecto_rag/tree/main) y el [TP 1](https://github.com/juanignacioelosegui/ia-generativa-sistemas-multiagente/tree/main/tp/1). Para el Bloque 2 se usa la integración oficial. [ChatOllama](https://docs.langchain.com/oss/python/integrations/chat/ollama).
