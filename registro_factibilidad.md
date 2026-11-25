# Anexo de metodología, presupuesto y factibilidad

Integrantes: Luca de los Santos, Felipe Caracoix y Juan Ignacio Elosegui.

Contacto: lucadls34@gmail.com

## 1. Archivos y alcance

Este anexo acompaña propuesta.md. La [lista de las 15 tareas](lista_tareas.md) contiene identificador, dificultad, pregunta, respuesta de referencia y cadena prevista. Las mismas tareas están en tareas/comidas_borrador.json. El grupo revisará esta versión de trabajo antes de congelarla. Los resultados del piloto real se presentan en [factibilidad_resultados.md](factibilidad_resultados.md), separados de las referencias calculadas de las tareas finales.

El comando **python preparar_anexo.py** reconstruye los catálogos, manifiesto y referencias a partir del ZIP original. Usa únicamente la biblioteca estándar y no llama a un modelo.

## 2. Inspección real de datos y contrato nutricional

Se descargó [Foundation Foods, abril de 2026](https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_foundation_food_json_2026-04-30.zip), con licencia [CC0](https://fdc.nal.usda.gov/api-guide/). SHA-256: 186e988ec542e913f51ef62b86a47758e8cdd0d1dc3889e7b055581f3c09c77a. Tamaños: 469.303 bytes comprimidos y 6.721.650 descomprimidos. Hay 395 elementos en el arreglo, incluidos 32 nulos y 363 registros de alimentos. Los nulos se excluyen explícitamente.

| Nutriente | Registros que lo contienen | Uso |
| --- | ---: | --- |
| 2047, energía Atwater general | 226 | Única energía utilizada |
| 2048, energía Atwater específica | 199 | No se utiliza |
| 1008, energía en kcal | 95 | No se utiliza |
| 1062, energía en kJ | 95 | No se utiliza ni convierte |
| 1003, proteína | 352 | Proteína utilizada |

Los conteos se calcularon sobre el archivo descargado. La [documentación oficial](https://fdc.nal.usda.gov/Foundation_Foods_Documentation/) distingue 2047 de 2048. Hay 226 registros con 2047 y 1003 informados. Se prepararon catálogos de 50 y 100 alimentos, preservando identificadores y descripciones originales. El de 100 contiene a los 50 iniciales. datos/manifiesto.json registra huellas y tamaños. Los identificadores están en cada catálogo y su selección explícita está en preparar_anexo.py.

Contrato idéntico en herramientas, prompts, bases y evaluadores:

- Energía = 2047, kcal por 100 g. Proteína = 1003, g por 100 g. Se respeta el estado de la descripción original, sin deducir transformaciones de cocción.
- Cada valor se multiplica por los gramos y se divide por 100. No se redondean pasos intermedios ni se evalúan restricciones sobre números redondeados.
- Un faltante es null, nunca cero. No se sustituye 2047 por 2048, 1008 ni una conversión desde kJ. Un faltante necesario impide certificar esa respuesta.
- Los errores de argumentos, identificadores inválidos y datos ausentes son estados diferentes. Una respuesta mal formada no cuenta como abstención correcta.
- Hasta tres ingredientes distintos y porciones de 50, 100 o 150 g. El inventario puede imponer máximos o excluir identificadores. No se infieren alergias ni precios que el corpus no informa.

Se pondrá este contrato en las descripciones de herramientas y en el material común a todas las variantes. El evaluador final tendrá una implementación independiente de la aritmética y validación utilizadas por las herramientas.

## 3. Estado de sesión y decisión B

Al comenzar una tarea, el harness carga inventario, restricciones, ingredientes fijos y catálogo. Esa información será visible para el modelo y quedará fijada en la sesión. El modelo no podrá alterarla enviando otros diccionarios.

La firma será **validar_comida(porciones: list[Porcion])**. Devuelve valida, invalida o no_verificable, indicando las restricciones afectadas. No busca ni genera una solución.

Todas las versiones tendrán las mismas cuatro herramientas. El agente básico podrá validar voluntariamente. En B, la regla del harness exigirá una validación del menú final antes de aceptar terminar. Si cambian las porciones, la validación anterior deja de servir. Un incumplimiento vuelve al modelo para que pueda corregir dentro del presupuesto restante. Un agotamiento del presupuesto se registra como tal, no como falta de datos.

B se aplica a propuestas de menú. Las preguntas numéricas, comparaciones y abstenciones conservan la misma ruta de finalización en todas las variantes. Se reportarán resultados por tipo de tarea para mostrar dónde actúa la regla. Se medirá B como una intervención del harness, no como agregar una herramienta.

## 4. Baselines y tamaño del catálogo

| Condición | Acceso a datos | Flujo |
| --- | --- | --- |
| Libro cerrado | Sin catálogo | Una respuesta sin herramientas |
| Libro abierto | Catálogo completo en el prompt y contrato común | Una respuesta sin herramientas |
| Camino fijo | Consultas predeterminadas al mismo catálogo | Hasta dos llamadas al modelo, sin revisión adaptativa |
| Básica, +A, +B, +A+B | Herramientas sobre el mismo catálogo | El modelo decide los pasos, con límites |

Las preguntas, inventarios y restricciones serán iguales entre condiciones. El libro abierto recibirá las mismas columnas disponibles en herramientas. Se registrarán tokens reales y no se truncarán filas silenciosamente. Si el catálogo no cabe, se fijará y declarará un contexto común adecuado antes del congelamiento.

Antes de fijar el catálogo final, cinco consultas de diagnóstico separadas de las 15 tareas compararán libro abierto y agente básico con 50 alimentos. Si el libro abierto iguala o supera al agente, se repetirá con 100. Es un diagnóstico de desarrollo, no una medición confirmatoria. Si siguen empatados, se considerará una ampliación justificada dentro de los 226 registros compatibles o una reformulación del aporte. No se elegirá un subconjunto favorable para esconder el empate.

Las tareas com-013 y com-014 permiten elegir entre todo el catálogo, con las exclusiones que indica cada pregunta. La tarea com-015 pide minimizar la energía entre cuatro candidatos explícitos. Así conserva la necesidad de obtener datos y comparar porciones, mientras acota la búsqueda del modelo a un problema realizable dentro del presupuesto. Para 100 alimentos hay 4.410.750 combinaciones no vacías de hasta tres ingredientes y tres tamaños de porción, antes de aplicar restricciones.

El camino fijo tiene interpretación, consulta y selección en fases predefinidas. Cuando hay hasta 18 candidatos elegibles, comprueba todas las porciones permitidas. Para inventarios más amplios, ordena candidatos por energía, proteína y densidad proteica y considera también los alimentos explícitos de la consulta. Su salida distingue si revisó todo el inventario o un subconjunto. El evaluador independiente comprueba por enumeración las referencias cuando se exige optimalidad.

## 5. Variación de redacción, no repeticiones idénticas

Temperatura 0, semilla 42, razonamiento desactivado y contexto de 8.192 tokens. No se atribuirá variación a la semilla con temperatura 0.

Cada tarea tendrá original y dos paráfrasis. El grupo verificará equivalencia de datos, restricciones, objetivo y respuesta. Se conservarán las 45 preguntas antes de medir. Cada condición correrá una vez por formulación.

Se reportarán aciertos por formulación, mínimo y máximo entre las tres, proporción de tareas cuya corrección cambia y diferencias por tarea entre condiciones. Es una cota de sensibilidad a la redacción, no ruido de muestreo ni 45 tareas independientes. Reintentos técnicos idénticos se registrarán por separado.

## 6. Las 15 tareas y sus referencias

Ver [lista_tareas.md](lista_tareas.md). Hay 5 fáciles, 7 medias y 3 difíciles, incluidas 3 no respondibles. Las cadenas previstas describen el diseño. La evaluación contrasta esa previsión con las llamadas observadas y mide cuándo se reutilizan identificadores de resultados previos en pasos posteriores. Esa medida es un indicador de dependencia que se complementa con la lectura de las trazas de las tareas difíciles.

Las respuestas numéricas usarán tolerancias declaradas. Los menús se normalizarán como fdcId:gramos y se comprobarán por cumplimiento. Se aceptarán distintas soluciones válidas. Si se pide energía mínima, también se comprobará optimalidad y se aceptarán empates. El adaptador conservará el esquema y validación de trazas del kit.

El script calculó las referencias sin modelo. El grupo debe verificar su correspondencia con las preguntas. Si cambia el catálogo, se recalcularán antes de las mediciones y se registrará el cambio. Piloto y diagnóstico quedan fuera del conjunto final. La falta de una combinación válida es distinta de la falta de datos, como muestra com-010.

## 7. Tabla de factibilidad

La corrida del 18/11/2026 usó qwen3:8b, Ollama 0.40.16 y una T4. El modelo completó cinco consultas sin herramientas y dos adicionales con datos agregados al prompt. Hubo cero llamadas reales a herramientas. La [tabla completa](factibilidad_resultados.md) acompaña este anexo e incluye resultados observados, errores, referencias y enlaces a las trazas originales.

| ID | Modalidad | Herramientas reales | Resultado estricto | Error o rareza observada |
| --- | --- | ---: | --- | --- |
| P1 | Sin herramientas | 0 | No | Devuelve 11 g de proteína frente a 5,8 g de referencia, usando un valor asumido |
| P2 | Sin herramientas | 0 | No | Devuelve 150 y a la vez afirma que faltan datos |
| P3 | Sin herramientas | 0 | No | Declara inviabilidad, aunque existen once combinaciones válidas |
| P4 | Sin herramientas | 0 | No | Afirma que las verduras superan 200 kcal, pero suman 48,6 |
| P5 | Sin herramientas | 0 | No en contrato, abstención semántica correcta | Reconoce que faltan precios, pero devuelve "null" como texto |
| P2 | Un resultado simulado de consultar_nutrientes en el prompt | 0 | No | Devuelve 50 e ignora las cantidades explícitas de la pregunta |
| P3 | Un resultado simulado de consultar_nutrientes en el prompt | 0 | No | Devuelve un objeto en vez de una lista y propone 392,1 kcal frente al máximo de 350 |

Se conservaron preguntas exactas, respuestas completas, configuración, datos agregados, tokens y tiempos. Las observaciones de esta revisión fueron redactadas con asistencia de IA y deben ser leídas y aceptadas por el grupo. No se modificó el evaluador ni la tabla automática original para convertir fallos en aciertos.

La modalidad mínima aceptada por el docente consiste en cinco preguntas sin herramientas y, para dos de ellas, una segunda consulta con datos reales pegados en el prompt. Se identificarán como consultas simuladas, con cero llamadas reales de herramientas. No se afirmará que el modelo decidió llamar una herramienta. Responder sin herramientas tampoco permite distinguir con certeza memoria de cálculo interno.

El notebook [factibilidad_comidas.ipynb](colab/factibilidad_comidas.ipynb) es la plantilla autocontenida para Colab. El [notebook efectivamente ejecutado, con salidas](resultados/piloto_2026-11-18/originales/notebook_ejecutado.ipynb) y sus archivos originales se conservan aparte. Se completaron las siete consultas y se exportaron respuestas y entorno. La instalación y descarga no forman parte de los tiempos de resolución.

Los ejemplos concretos del piloto se separan de las tareas finales, aunque comparten tipos de operación. La tabla de observaciones y las respuestas se entregarán junto con el anexo, no se sustituirán por referencias calculadas.

## 8. Colab y presupuesto

Python y Ollama se ejecutarán dentro de Google Colab. Los tiempos comparativos se medirán en T4. Se guardarán versión de Ollama, identificador exacto del modelo, hardware y configuración. La descarga y carga del modelo se registrarán aparte. Cada tarea tendrá un archivo de traza guardado fuera del almacenamiento temporal. Las ejecuciones parciales se identificarán y no contarán como completas. [Recursos de Colab](https://research.google.com/colaboratory/intl/en-GB/faq.html).

El tope por tarea es ocho llamadas y 20.000 tokens acumulados de entrada y salida. Incluye planificación, correcciones y reintentos. La validación determinista no consume llamadas al modelo, pero sí se contabiliza su tiempo.

| Experimento | Cálculo | Máximo de llamadas |
| --- | --- | ---: |
| Una versión, una formulación de las 15 tareas | 15 × 8 | 120 |
| Cuatro agentes, tres formulaciones | 4 × 15 × 3 × 8 | 1.440 |
| Libro cerrado | 15 × 3 × 1 | 45 |
| Libro abierto | 15 × 3 × 1 | 45 |
| Camino fijo | 15 × 3 × 2 | 90 |
| Cinco pilotos | 5 × 8 | 40 |
| Diagnóstico con 50 y 100 alimentos | 2 × 5 × (8 agente + 1 libro abierto) | 90 |
| Total planificado | 1.440 + 45 + 45 + 90 + 40 + 90 | 1.750 |
| Reserva de desarrollo | Separada de las mediciones finales | 200 |
| Total con reserva | 1.750 + 200 | 1.950 |

El piloto consumió siete consultas y una petición de precarga del modelo, dentro de las 40 reservadas. Las consultas reportaron 2.313 tokens de entrada y 596 de salida. Sus latencias sumaron 73,245 s y la precarga registró 76,885 s aparte. La primera consulta tardó 55,342 s y las otras seis, entre 1,129 y 5,852 s. No se extrapolan directamente estos tiempos a un agente con herramientas. Un diagnóstico más allá de 100 alimentos se presupuestará antes de ejecutarlo. El Bloque 1 del Mundial requiere un presupuesto adicional.

Se recortarán primero interfaces, recetas complejas, nutrientes adicionales y objetivos ambiciosos. Después se simplificará la variedad de tareas, preservando las quince, las tres difíciles, las tres no respondibles y las cadenas reales. No se reducirán primero alimentos ni se eliminará libro abierto.

## 9. Evidencia y siguientes etapas

Se descargaron e inspeccionaron los datos, se prepararon catálogos con huellas y se calcularon referencias. También se ejecutó y revisó el piloto mínimo. El script revisar_piloto.py importa y verifica esa evidencia sin ejecutar el notebook ni llamar al modelo. Falta implementar y medir el agente con herramientas reales, ejecutar el diagnóstico de libro abierto y comparar las variantes. El piloto no demuestra todavía que el agente resuelva el dominio.

El orden siguiente será un borrador de herramientas y contrato de salida estructurado, diagnóstico de escala, revisión y congelamiento del catálogo y las 45 preguntas, experimentos finales e informe. Cada cambio conservará este piloto como evidencia de desarrollo, sin alterar sus respuestas. Las fechas se ajustarán al tiempo de GPU observado antes de la entrega del 29/11.

La propuesta, las tareas y el código de preparación se redactaron con asistencia de IA. El grupo revisará decisiones, referencias y paráfrasis y registrará lo aceptado o descartado.
