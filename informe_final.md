# Informe final · Agente de composición de comidas

**IA Generativa Avanzada y Sistemas Multi Agente · UTDT**

Luca de los Santos, Felipe Caracoix y Juan Ignacio Elosegui.

[Repositorio del proyecto en GitHub](https://github.com/juanignacioelosegui/proyecto-final-ia-generativa)

## 1. Problema y brecha

Una persona que cocina con lo que tiene en casa necesita saber qué porciones puede combinar para respetar su inventario y alcanzar metas de energía y proteína. Por ejemplo, armar una comida de tres ingredientes, entre 350 y 450 kcal y con al menos 25 g de proteína, exige elegir candidatos, calcular sus aportes y comprobar las cantidades disponibles. Una tabla nutricional permite consultar los valores por alimento, pero deja a cargo de la persona la búsqueda de una combinación y la comprobación de sus límites.

La [propuesta aprobada](propuesta.md) planteó que un agente podía decidir qué consultar para proponer porciones de los alimentos disponibles respetando límites de energía y proteína. Se probaron los siguientes casos: el libro cerrado depende de lo que sabe el modelo. El libro abierto le da el catálogo completo para que interprete los datos y haga las cuentas. El camino fijo consulta y busca porciones en una secuencia preestablecida. Medimos el aporte de la adaptación del agente frente a esos controles y su costo.

## 2. Afirmación

**Exigir una validación del menú antes de aceptar la respuesta reduce las infracciones de inventario y nutrientes sin aumentar las abstenciones injustificadas.** Esperábamos que esta regla, **B**, detectara menús que parecieran correctos al modelo y le diera una oportunidad de corregirlos. También probamos **A**, un plan inicial que debía ayudar al modelo a recordar las restricciones y orientar las consultas. Medimos ambas decisiones por separado y juntas.

## 3. Diseño

**Datos y contrato.** Usamos USDA FoodData Central, Foundation Foods de abril de 2026, licencia CC0. El archivo original es un JSON comprimido de 469.303 bytes. La corrida final usa un recorte reproducible de 50 alimentos. Energía significa Atwater general, nutriente 2047 en kcal por 100 g, y proteína significa nutriente 1003 en g por 100 g. Un faltante se representa con `null` e impide certificar una respuesta cuando ese dato es necesario. La sesión guarda inventario y restricciones. Las porciones se registran por identificador FDC en 50, 100 o 150 g. [Manifiesto de datos](datos/manifiesto.json) · [Licencias](LICENCIAS.md)

**Agente de comidas.** El loop usa LangChain con la API nativa de Ollama para consultar el modelo. Puede buscar alimentos, consultar nutrientes, calcular totales y validar porciones. Todas las variantes tienen esas herramientas. A pide un plan orientativo antes de la primera consulta. B vuelve a comprobar las porciones cuando el modelo propone un menú final y devuelve la infracción al loop si hace falta corregirlo. La herramienta voluntaria permite validar candidatos durante la búsqueda incluso con B desactivada. [Herramientas y contrato](comidas.py) · [Variantes](agente_comidas.py)

```mermaid
flowchart LR
    P[Pregunta y sesión] -->|Sin A| L[Loop]
    P -->|Con A| A[Plan previo]
    A --> L
    L <-->|Llamadas y resultados| H[Herramientas]
    L --> F[Propuesta de respuesta]
    F -->|Menú con B| V[Validación final]
    V -->|Incumple| L
    V -->|Cumple| C[Cierre y traza]
    F -->|Demás respuestas| C
```

**Agente del Mundial.** El loop manual consulta la base Fjelstul desde SQLite y usa la API nativa de Ollama. Registra cada llamada y su resultado, reintenta errores del servidor con límite y acota el tamaño de los resultados. El filtro por penales, los avisos ante llamadas repetidas y la compactación del contexto se introdujeron a partir de fallas observadas. Comidas reutiliza el rescate de llamadas que el modelo escribe como texto. [Loop del Mundial](harness/loop.py) · [Registro de decisiones](decision_log.md)

## 4. Evaluación

**Comidas.** El banco contiene 15 tareas: cinco fáciles, siete medias y tres difíciles. Tres carecen de un dato indispensable. En otra, la respuesta comprobable es que el inventario dado no admite ninguna combinación. Se congeló el 02/12 a las 16:42 UTC, antes de la corrida final, con la pregunta original y dos paráfrasis por tarea. Un integrante completó la revisión humana después de medir. El banco se conservó sin cambios. Un script independiente recalcula las 15 referencias. El evaluador acepta cualquier menú que cumpla y, cuando se pide minimizar la energía, verifica también la optimalidad. [Banco congelado](tareas/congelado.json) · [Lista de tareas](lista_tareas.md) · [Verificador independiente](verificar_tareas_comidas.py)

**Variantes y comparaciones.** Las cuatro variantes usan el mismo agente y tienen acceso a las mismas herramientas, incluida la validación voluntaria durante la búsqueda. Cambian dos decisiones del loop: pedir un plan antes de consultar (**A**) y exigir una validación antes de aceptar un menú final (**B**).

| Variante | Plan inicial (A) | Validación final obligatoria (B) |
| --- | --- | --- |
| `base` | No | No |
| `plan` | Sí | No |
| `verifica` | No | Sí |
| `plan_verifica` | Sí | Sí |

Cada comparación cambia una sola decisión. Para medir **A**, comparamos `base` con `plan` cuando la validación final es opcional, y `verifica` con `plan_verifica` cuando es obligatoria. Para medir **B**, comparamos `base` con `verifica` sin plan inicial, y `plan` con `plan_verifica` con plan inicial.

Los tres controles se probaron sobre las mismas preguntas. El análisis principal compara aciertos tarea por tarea en la redacción original. Las otras dos redacciones estiman sensibilidad a la formulación y comparten las mismas referencias. Para el Mundial se usaron las 30 tareas públicas en ambas condiciones. [Tareas del Mundial](tareas/mundial_publicas.json) · [Evaluador de comidas](evaluar_comidas.py)

**Escala y presupuesto.** En cinco casos de desarrollo con 50 alimentos, base obtuvo 1/5 y libro abierto 0/5. Según la regla de la propuesta, se conservó el catálogo de 50. Es una decisión operativa sobre cinco casos. Comidas usó 1.135 llamadas de las 1.620 presupuestadas para la matriz final. Las corridas finales se hicieron con `qwen3:8b` y Ollama 0.40.17 en una RTX 3050 de 6 GB, con temperatura 0, semilla fija por bloque y contexto de 8.192 tokens. La factibilidad se ejecutó en Colab T4. [Presupuesto de la propuesta](registro_factibilidad.md#8-colab-y-presupuesto) · [Entorno registrado](trazas/comidas_final/manifiesto.json)

## 5. Resultados

### Mundial

El agente acertó **27/30** y el libro cerrado **5/30**. En las cuatro preguntas imposibles se abstuvieron correctamente **3** y **1** veces, respectivamente. El agente usó 131 llamadas y 232.904 tokens. Libro cerrado usó 30 llamadas y 2.944 tokens. Ganar aciertos y abstenciones verificables tuvo un costo. [CSV con herramientas](resultados/mundial_local.csv) · [CSV a libro cerrado](resultados/mundial_cerrado_local.csv)

En **mun-018**, el recorte de la lista dejaba fuera los cinco partidos que se definieron por penales. Con el filtro `solo_penales=true`, la herramienta devolvió los cinco partidos completos y el agente respondió 5. En **mun-023**, la consulta de la final de 1978 devolvió el marcador y otros datos del partido. Como la posesión no figura en esos registros, el agente se abstuvo con un motivo explícito. A libro cerrado, el modelo respondió 43 %. El [apéndice A](#apéndice-a-evidencia-del-mundial) reconstruye ambas trazas.

### Comidas

| Condición | Aciertos /45 | Original /15 | Paráfrasis /15 | Llamadas | Tokens |
| --- | ---: | ---: | --- | ---: | ---: |
| Base | **23** | 7 | 8 / 8 | 215 | 356.607 |
| Verificación (B) | 22 | 7 | 8 / 7 | 214 | 350.558 |
| Plan (A) | 21 | 9 | 7 / 5 | 264 | 442.926 |
| Plan y verificación (A+B) | 22 | 9 | 8 / 5 | 262 | 438.098 |
| Camino fijo | 14 | 5 | 4 / 5 | 90 | 59.986 |
| Libro abierto | 11 | 4 | 4 / 3 | 45 | 141.084 |
| Libro cerrado | 9 | 3 | 2 / 4 | 45 | 21.056 |

Las 315 ejecuciones tienen trazas válidas. [CSV final](resultados/comidas_final.csv) · [Trazas](trazas/comidas_final)

**B comprobó menús, pero no encontró una infracción que corregir.** Base y B tuvieron 0 infracciones finales y 10 abstenciones injustificadas cada una. B ejecutó **16 comprobaciones y 0 rechazos**. En com-013, el modelo usó el validador voluntario, descartó dos propuestas y se abstuvo, aunque existen 2.824 combinaciones válidas. La abstención ocurre antes de que B tenga un menú que corregir. La única infracción final apareció con A. En el mismo caso, A+B se abstuvo antes de que B interviniera. [Abstención en com-013](trazas/comidas_final/verifica/com-013-f0.jsonl) · [Desglose](#apéndice-c-contrato-sensibilidad-y-reproducción)

**A obtuvo más aciertos en la redacción original y perdió esa ventaja en las paráfrasis.** En el original, el plan ganó tres tareas y perdió una frente a base (test de signo exacto, p = 0,625). En las paráfrasis, pasó de esa ventaja neta de dos a desventajas de uno y tres aciertos. El resultado por tarea cambió entre redacciones en 5 de 15 casos con A y en 3 de 15 con base. El plan usó **24 % más tokens** que base. En com-008, el plan asignó identificadores incorrectos a dos alimentos antes de consultar el catálogo. El agente terminó buscando sobre el candidato equivocado y se abstuvo. Base devolvió manzana y cottage, con 216,3 kcal y 17,588 g de proteína. Este caso muestra cómo un plan previo puede fijar una suposición que las consultas deberían comprobar. [Traza con A](trazas/comidas_final/plan/com-008-f0.jsonl) · [Traza de base](trazas/comidas_final/base/com-008-f0.jsonl)

**Encadenar herramientas no alcanzó para resolver las difíciles.** En la redacción original observamos dos o más etapas enlazadas por identificadores en **13 de 15** tareas con base. Las tres difíciles mostraron tres o más etapas y quedaron sin resolver. En com-013, la búsqueda priorizó alimentos con pocas calorías frente a un piso de energía y proteína. En com-015, las cuatro variantes del agente devolvieron menús válidos en las tres redacciones, con un costo energético mayor que el óptimo de 254,55 kcal. Una cadena puede funcionar técnicamente y explorar la región equivocada del inventario. [Traza de búsqueda](trazas/comidas_final/base/com-013-f0.jsonl) · [Traza de optimización](trazas/comidas_final/base/com-015-f0.jsonl)

**La última llamada debilitó al camino fijo.** Su buscador encontró un menú que el evaluador aceptaría en 15 casos. La llamada encargada de convertir ese resultado en una respuesta perdió las 15 soluciones. En com-013, el buscador registró **350 kcal y 27,125 g de proteína**, y la respuesta final afirmó que no existía combinación. Al puntuar directamente esas propuestas y conservar las demás respuestas, el control habría pasado de **14/45 a 29/45**. Es un contrafáctico sobre las trazas. La comparación observada conserva 14/45. Por eso, la ventaja de base frente a los controles ejecutados describe el rendimiento de esos flujos completos y deja abierta la comparación contra una salida determinista más sólida. [Traza de camino fijo](trazas/comidas_final/camino_fijo/com-013-f0.jsonl)

## 6. Limitaciones

- **Muestra y ruido.** Hay 15 casos independientes. Las paráfrasis estiman sensibilidad a cómo se pregunta. La diferencia entre libro abierto y base tampoco aísla el acceso a datos: ambos ven información del catálogo por rutas distintas y base usa más llamadas.
- **Qué valida B.** La regla comprueba restricciones de un menú propuesto. Quedan fuera la calidad de la búsqueda, la prueba de inviabilidad y la optimalidad. La escasez de propuestas finales inválidas limita cuánto dice este banco sobre el beneficio de B.
- **Criterio de abstención.** El evaluador combina un patrón de carencia con palabras del dato faltante. Exclusiones razonables como «no se encontraron datos de precio» pueden quedar fuera por la redacción. Conservamos el criterio congelado y detallamos la sensibilidad en el apéndice.
- **Entorno y tokens.** En comidas, 20.000 tokens funcionan como umbral de corte: el servidor devuelve el consumo del prompt completo al finalizar cada llamada y cinco ejecuciones lo excedieron antes de detenerse. El máximo observado fue 22.163. Todos esos tokens están contabilizados. [Configuración](config_comidas.toml) · [CSV de comidas](resultados/comidas_final.csv)

## 7. Qué alcanzamos y qué probaríamos después

- **Objetivo mínimo alcanzado.** Construimos y evaluamos los dos agentes. En el Mundial, el loop obtuvo **27/30 frente a 5/30** a libro cerrado. Las trazas permiten seguir el arreglo de una consulta truncada y comprobar por qué el agente se abstuvo ante una pregunta sin datos. En comidas, corrimos las cuatro variantes y los tres controles sobre las 15 tareas del banco congelado, con referencias verificadas y **315 trazas válidas**. Esto permite reproducir la evaluación y explicar errores concretos.
- **Objetivo esperado medido, sin confirmar.** Queríamos que la validación obligatoria redujera las infracciones sin aumentar las abstenciones injustificadas. Base y verificación tuvieron **0 infracciones finales y 10 abstenciones injustificadas cada una**. Las **16 comprobaciones finales** no produjeron rechazos. Las trazas muestran el alcance de la regla: si el agente descarta sus candidatos y se abstiene, B no recibe un menú final que pueda corregir. La planificación inicial mejoró el resultado en la redacción original (**9/15 frente a 7/15**), pero bajó el total de **23 a 21 aciertos sobre 45** y consumió **24 % más tokens**. La mejora esperada de A tampoco se sostuvo entre redacciones.
- **Objetivo ambicioso no alcanzado en las corridas.** La meta era reducir el costo en tokens manteniendo o superando los **23/45** de base. Verificación usó algo menos de tokens y obtuvo **22/45**. Camino fijo usó **59.986 tokens frente a 356.607** de base y obtuvo **14/45**. Ninguna condición medida cumplió las dos cosas a la vez. Quedó sin evaluar una variante de camino fijo que entregue directamente el menú del buscador. Puntuar esas propuestas sobre las trazas existentes da **29/45**, un cálculo retrospectivo. Los **59.986 tokens** corresponden a la versión que sí hizo la llamada final al modelo. Falta medir en una corrida nueva cuántos aciertos y tokens tendría la variante directa.

**Próxima prueba.** Comparar el camino fijo con salida directa y el agente base sobre un nuevo banco congelado, con el mismo modelo y criterio de corrección. Para investigar A y B por separado, probaríamos un plan que parta de identificadores ya consultados y un banco con más oportunidades de corrección de menús finales, con el validador voluntario disponible en todas las variantes.

## 8. Uso de IA

Los asistentes ayudaron a implementar los agentes, redactar las tareas y paráfrasis, preparar los evaluadores, ejecutar corridas locales y revisar trazas e informe. El grupo eligió el problema y las decisiones a medir y realizó el piloto de factibilidad. Los integrantes revisamos el banco de comidas después de congelarlo. [Registro de decisiones](decision_log.md) · [Registros de desarrollo](registros_desarrollo)

## Apéndice A. Evidencia del Mundial

- **Antes y después de mun-018.** La v1 llamó `partidos(2022)` y recibió un resultado truncado. El modelo dijo 0 y repitió cuatro veces la consulta. El séptimo pedido tenía 9.096 tokens y excedió la ventana de 8.192. Las seis llamadas con contadores sumaron 24.619 tokens. En v2 y en la corrida integrada, `partidos(2022, solo_penales=true)` devolvió los cinco resultados sin truncar, en 930 caracteres. En la corrida integrada, el agente cerró con 5 tras tres llamadas y 4.713 tokens. El filtro explica el arreglo de esta tarea. Los avisos ante repeticiones y la compactación son defensas para otras trayectorias. [V1](trazas/b1_v1_local/mun-018.jsonl) · [V2](trazas/b1_v2_local/mun-018.jsonl) · [Corrida integrada](trazas/mundial_local/mun-018.jsonl)
- **Abstención en mun-023.** `partidos(1978, equipo="Argentina")` devuelve la final Argentina–Países Bajos, con fecha, etapa, equipos, marcador, estadio y ciudad. No contiene la posesión. El agente cierra con `estado: negada` y `respuesta: null` y explica la carencia. Los avisos cortos en las llamadas repetidas evitan devolver la lista completa otra vez. [Con herramientas](trazas/mundial_local/mun-023.jsonl) · [Libro cerrado](trazas/mundial_cerrado_local/mun-023.jsonl)
- **Tres errores restantes.** En mun-016 interpretó mal los goles de Messi. En mun-022 inventó una cifra de espectadores. En mun-030 sumó los goles del torneo 2002 cuando se pedían los de toda la carrera. [CSV de la corrida integrada](resultados/mundial_local.csv)

## Apéndice B. Factibilidad y cambios antes de medir

El 18/11, en Colab T4, la factibilidad dio **0/5 sin herramientas** y **0/2 con datos insertados en el prompt**. No hubo llamadas reales a herramientas. En P3 el menú propuesto aportaba 392,1 kcal frente al máximo de 350. En P5 el modelo reconoció que no había precios, pero escribió la cadena `"null"` en lugar del valor JSON nulo. [Factibilidad y salidas originales](factibilidad_resultados.md)

En el piloto de desarrollo con herramientas, varias ejecuciones agotaban los pasos al escribir la respuesta o la llamada a `terminar` como texto. Se agregó el rescate de llamadas y se restringieron las herramientas ofrecidas en el recordatorio de cierre. Entre v1 y v2 los cortes por pasos pasaron de **7 a 0** en el piloto. Después se aclaró el tipo de respuesta esperado por `terminar`, porque el modelo devolvía porciones en preguntas numéricas. Esa segunda corrección se comprobó en dos preguntas de desarrollo antes de congelar el banco. [Piloto v1](resultados/comidas_piloto_v1.csv) · [Piloto v2](resultados/comidas_piloto.csv) · [Registro](decision_log.md)

## Apéndice C. Contrato, sensibilidad y reproducción

| Herramienta | Firma y resultado |
| --- | --- |
| Buscar alimentos | `buscar_alimentos(texto, limite=5, desde=0, orden="relevancia", solo_disponibles=False)` devuelve candidatos con FDC ID. |
| Consultar nutrientes | `consultar_nutrientes(ids)` devuelve valores, unidades y faltantes. |
| Calcular totales | `calcular_totales(porciones)` suma energía y proteína según los gramos. |
| Validar comida | `validar_comida(porciones)` comprueba las restricciones y el inventario de la sesión. |

Con B fija, agregar A mantuvo el total en **22/45**. En la redacción original ganó tres tareas y perdió una, igual que cuando se agrega A a base. En las paráfrasis, las ventajas se redujeron o revirtieron. Frente a camino fijo, base ganó cinco y perdió tres tareas en el original (p = 0,727). Frente a libro abierto, ganó seis y perdió tres (p = 0,508). Las diferencias son descriptivas y se comparan sobre los mismos casos.

B comprobó nueve propuestas con `verifica` y siete con `plan_verifica`. A obtuvo una infracción y nueve abstenciones injustificadas. A+B obtuvo cero infracciones y diez abstenciones injustificadas. En la infracción de com-008-f2, el menú con A aportaba 13,358 g de proteína frente al mínimo de 15 g. A+B se abstuvo en ese mismo caso, por lo que el cambio no demuestra que B haya corregido el menú. [Traza con A](trazas/comidas_final/plan/com-008-f2.jsonl) · [Traza con A+B](trazas/comidas_final/plan_verifica/com-008-f2.jsonl)

Al revisar los motivos de abstención encontramos siete casos etiquetados como `motivo_insuficiente`. Seis admiten una lectura más flexible, aunque reconocer una carencia genérica puede ocultar que el motivo preciso era otro. Si se aceptaran esos seis, subirían plan de 21 a 22, camino fijo de 14 a 15, libro abierto de 11 a 12 y libro cerrado de 9 a 12. Este análisis conserva la puntuación principal y muestra cuánto depende la comparación de ese criterio. [Regla del evaluador](tareas_comidas.py) · [CSV de clasificación y rutas](resultados/comidas_final.csv)

Para recalcular los puntajes desde las trazas guardadas, desde la raíz del repo:

```bash
uv run evaluar.py --corrida trazas/mundial_local --csv resultados/mundial_local_recalculado.csv
uv run evaluar.py --corrida trazas/mundial_cerrado_local --csv resultados/mundial_cerrado_local_recalculado.csv
uv run evaluar_comidas.py --corrida trazas/comidas_final
uv run verificar_tareas_comidas.py
```

El [manifiesto de la corrida](trazas/comidas_final/manifiesto.json) fija banco, modelo, configuración y huellas del código. La revisión equivalente a la que produjo la corrida de comidas es `da885d1`. El [archivo de versión](trazas/comidas_final/version_codigo.txt) conserva el commit base y la referencia al diff guardado al iniciar la corrida. La [guía del repositorio](README.md) describe instalación, descarga de datos y ejecución en Colab.
