# Registro de decisiones

## 17/11/2026 - Revisión tras aprobación del dominio

El docente aprobó el dominio de comidas el 13/11 y pidió evidencia del piloto, anexo y cuatro ajustes metodológicos. El grupo confirmó que todavía no había corrido las cinco tareas con qwen3:8b.

Presupuesto propuesto en la versión anterior: 24-32 horas-persona para el dominio de comidas y 1.615 llamadas más 200 de desarrollo. Es una estimación del diseño, no disponibilidad de trabajo o tiempo de T4 ya comprobados. El Bloque 1 del Mundial se presupuestará por separado.

Cambios adoptados en la revisión:

- Agregar libro abierto con el catálogo completo, para separar el valor de los datos del valor del loop.
- Preparar catálogos de 50 y 100 alimentos. Diagnosticar el empate con libro abierto antes de fijar la escala. No reducir primero el catálogo.
- Mantener temperatura 0 y cambiar repeticiones idénticas por tres redacciones equivalentes de cada tarea. La cota se interpretará como sensibilidad a la formulación.
- Definir B como validación obligatoria del menú en el harness. La herramienta estará disponible en todas las variantes y recibirá solo porciones. Inventario y restricciones quedan en la sesión.
- Fijar energía 2047 en kcal/100 g y proteína 1003 en g/100 g, sin sustituciones de energía ni imputación de faltantes.

Se descargó Foundation Foods de abril de 2026 y se generó datos/manifiesto.json con huellas y conteos de nutrientes. preparar_anexo.py calculó las referencias de quince tareas de trabajo sin usar un modelo. Estas preguntas y sus paráfrasis requieren revisión del grupo antes del congelamiento. No se midió rendimiento de qwen3:8b ni se eligieron tareas a partir de sus resultados.

Se preparó un notebook autocontenido de Colab con la modalidad mínima aceptada por el docente. Sus consultas simuladas se etiquetan como tales y no se cuentan como llamadas reales de herramientas. El siguiente paso es ejecutarlo y revisar la tabla junto con las respuestas completas.

Presupuesto revisado: 1.750 llamadas más 200 de desarrollo. Incluye libro abierto y diagnóstico de escala. El tiempo real se estimará con el piloto en T4. Esta revisión conserva las quince tareas y las cuatro variantes, y recorta primero funciones accesorias y objetivos ambiciosos.

La revisión documental, el código de preparación y el notebook se produjeron con asistencia de IA. El grupo revisará las referencias, las decisiones y la equivalencia de las paráfrasis antes de aceptarlas como definitivas.

## 18/11/2026 - Instalación de Ollama en Colab

La primera ejecución reconoció una Tesla T4 de 15.360 MiB, pero falló durante la instalación de Ollama. El traceback recibido no incluye la salida del instalador y no permite determinar por sí solo la causa exacta. No se cargó el modelo ni se ejecutaron las tareas del piloto.

La instalación inicial usaba una tubería curl hacia sh. Se reemplazó por una descarga y ejecución separadas, con comprobación previa de curl y zstd. El instalador oficial actual requiere zstd cuando descarga paquetes tar.zst. Se mostrarán y conservarán stdout y stderr de cada etapa, y la ejecución se detendrá en la etapa que falle. El servicio de Ollama seguirá iniciándose como proceso dentro de Colab.

Se regeneró el notebook autocontenido. La corrección se comprobó con pruebas locales de dependencias, errores y registros. La instalación real sobre la sesión de Colab requiere volver a ejecutar la celda.

## 18/11/2026 - Recepción y revisión del piloto real

El grupo entregó el notebook con salidas y la carpeta exportada de la corrida 20261118T162831Z. Se conservaron copias byte a byte en resultados/piloto_2026-11-18/originales y se creó un manifiesto de importación. El catálogo exportado tiene distinta serialización física del JSON local, pero sus cincuenta registros y valores son idénticos.

El entorno registró qwen3:8b Q4_K_M, Ollama 0.40.16, Python 3.13.16 y T4 con 100% GPU. Se declara la versión de Ollama por diferir de la referencia. Hubo siete respuestas completas, sin errores de transporte ni cortes por límite de salida. Se ejecutaron cinco preguntas sin herramientas y dos consultas con datos agregados al prompt, no llamadas autónomas a herramientas.

Resultado estricto conservado: cero aciertos sobre cinco consultas sin herramientas y cero sobre dos consultas asistidas. En P5 la abstención es semánticamente justificada, pero devuelve la cadena "null" en lugar de null JSON. No se flexibiliza retroactivamente el evaluador para convertirla en acierto.

En P3 con datos se observó un error de formato y un error real de restricciones. El menú suma 392,1 kcal y 30,792 g de proteína, frente a un máximo de 350 kcal. Los totales declarados por el modelo son distintos y su explicación contiene una contradicción sobre el mínimo de proteína. P2 con datos afirma que faltan cantidades que sí estaban en la pregunta. P3 y P4 sin datos declaran inviabilidad sin demostrarla y existen soluciones.

Estas observaciones motivan un esquema de salida explícito, cálculo determinista, validación del menú final y separación entre falta de datos e inviabilidad. Los cambios futuros se medirán en corridas separadas. El piloto solo confirma ejecución del modelo y evidencia de fallas, no funcionamiento del futuro agente ni ventaja frente a libro abierto.

Las siete consultas suman 2.313 tokens de entrada y 596 de salida y 73,245 s de latencia. La carga inicial fue de 76,885 s. La primera consulta es mucho más lenta que las demás y se reporta sin suponer una causa no demostrada por las trazas. No se extrapola ese tiempo al agente completo.

La revisión se realizó con asistencia de IA y requiere validación del grupo. No se modificaron las preguntas finales para favorecer respuestas observadas, ni se ejecutaron corridas adicionales del modelo durante esta revisión.

## 22/11/2026 - Implementación y banco de evaluación

Se incorporó el kit docente en el commit 8c1f96d al repositorio local. El Mundial usa un loop manual con el cliente nativo. Comidas usa ChatOllama de LangChain para los mensajes y las herramientas, con el mismo código de límites y trazas. Se preservaron el piloto del 18/11, sus salidas y su puntuación original.

Del notebook A se tomó la planificación estructurada previa al loop. Del B se incorporaron los controles sin el cambio, comparaciones pareadas, sensibilidad a paráfrasis, diagnóstico por primera falla y frontera de costos. El voto es un control adicional de presupuesto compartido y reporta sus costos efectivos. El informe principal usará la redacción original para el test pareado. Las otras dos redacciones describen sensibilidad del mismo banco.

B comprueba las porciones antes de aceptar el menú final. El cálculo determinista devuelve la infracción y deja una nueva decisión al modelo. Se probó con una respuesta de prueba que reproduce las 392,1 kcal de P3 contra el máximo de 350. Esta comprobación de software no se cuenta como acierto de qwen3:8b.

Se prepararon cinco casos de diagnóstico y dos paráfrasis por tarea. El catálogo final y las preguntas se congelarán después del diagnóstico y de la revisión del grupo. Queda por medir en Colab T4 la matriz de condiciones y la corrida del Mundial.

## Auditoría del repositorio antes de medir

Una conexión SQLite reutilizada entre hilos podía fallar al encadenar consultas. La comprobación reprodujo el error con la base real y permitió verificar que una conexión por consulta lo elimina. Además, el detalle de partidos de 1986 excedía el límite de resultado. Se agregó un resumen con total de partidos y penales, junto con filtros por selección y etapa. Las búsquedas de torneos vacías informan qué años cubren para sostener una abstención.

Para comidas, se reforzó el contrato de salida común, se amplió la búsqueda para filtrar por inventario y ordenar por nutrientes y se corrigió el camino fijo para distinguir búsquedas parciales de falta demostrada de soluciones. La comparación de B mide rechazos por restricciones del menú. Los errores de estructura se controlan por igual en todas las variantes.

Antes de congelar se acotó com-015 a cuatro alimentos que deben resolverse por nombre. Buscar el óptimo global entre hasta cien alimentos exigía demasiadas combinaciones para el presupuesto del agente. Se mantuvieron dos tareas difíciles sobre el catálogo entero, las quince tareas y sus tres formulaciones. El evaluador registra dependencias observables entre herramientas y el congelamiento recalcula las referencias para el catálogo elegido. La revisión no cambia el piloto del 18/11.

El notebook exporta las rutas del repo y verifica la ejecución en T4 antes de medir. Se agregaron una consulta libre para la defensa, un visor de trazas y una auditoría de cobertura. La suite verifica software y referencias. Las mediciones del Mundial, el diagnóstico de escala y las comparaciones finales requieren nuevas corridas con qwen3:8b. En el entorno local solo se encontró qwen3:0.6b.

## 25/11/2026 - Integración del Mundial y comidas

Se importó el Bloque 1 desde `0632583` y se conservó el [registro original](registros_desarrollo/mundial_2026-11-23.md) con las trazas y CSV locales. El Bloque 2 mantiene el loop instrumentado de LangChain en `harness_comidas.py`. El cambio de nombre evita que el paquete `harness/` del Mundial oculte el módulo de comidas. Para las corridas nuevas del Mundial se mantuvo la apertura de SQLite por consulta, segura para la ejecución de herramientas en distintos hilos.
Las trazas nuevas incluyen el contenido devuelto por cada herramienta y los errores del servidor. El loop ignora salidas parciales de Ollama y aplica el tope de tokens antes de aceptar una respuesta. Las trazas locales históricas se conservaron byte por byte.

## 02/12/2026 - Corrida local del Mundial con el código integrado

Se corrieron las 30 tareas con herramientas y a libro cerrado en la RTX 3050 local, con qwen3:8b y Ollama 0.40.17. Con herramientas: 27/30 y 3 de 4 imposibles negadas. A libro cerrado: 5/30. Las carpetas `trazas/mundial_local` y `trazas/mundial_cerrado_local` se separan de `trazas/mundial`, reservada para Colab T4. Siguen fallando mun-016, mun-022 y mun-030, igual que en v2. mun-012 y mun-013, que en v2 inventaban, ahora se niegan.

Para documentar el arreglo se eligió mun-018 y para la abstención, mun-023. [Evidencia del Mundial](informe_final.md#apéndice-a-evidencia-del-mundial) Se verificó contra la base que en 2022 los 5 partidos definidos por penales ocupan las posiciones 52 a 63 de 64, fuera del recorte a 25, y que ningún partido tiene un campo de posesión.

El test `test_correr_todas_y_evaluar_de_punta_a_punta_sin_servidor` dependía de que Ollama estuviera apagado. Ahora fija `OLLAMA_HOST` en una dirección inválida, como los demás tests del archivo.

## 02/12/2026 - Bloque 2: piloto, arreglos del loop y congelamiento

Piloto v1, con el código integrado (5 tareas × 4 condiciones, local): base 1/5, plan 2/5, verifica 1/5 y plan_verifica 3/5. Diagnóstico de escala con catálogo 50: base 1/5 y libro abierto 0/5. Entre el piloto v1 y el diagnóstico v1 hubo nueve cortes por pasos (siete y dos, respectivamente) y dos por tokens, ambos en el diagnóstico. En varias trazas el modelo ya escribía una respuesta o «terminar» como texto y el loop seguía pidiendo una llamada hasta agotar los pasos. Trazas en `trazas/comidas_piloto_v1` y `trazas/escala50_v1`.

Cambio 1 en `harness_comidas.py`, igual para todas las condiciones: se rescatan las llamadas escritas como texto, con la misma función del loop del Mundial. Después de un turno sin llamada, y en el último paso, solo se ofrece `terminar`. Piloto v2: plan_verifica pasó a 4/5, las demás no cambiaron y no hubo cortes por tope de pasos. Los tokens de base bajaron de 37.613 a 24.033.

Segunda falla: con solo `terminar` disponible, el modelo pasaba la lista de porciones como respuesta a preguntas numéricas (P1, P2, D1 y D2). La ficha decía «para menú, respuesta es la lista de porciones» y el modelo lo aplicaba a todo. Cambio 2: la ficha de `terminar` y el recordatorio aclaran qué va en `respuesta` según lo que pide la pregunta. Prueba corta en `trazas/comidas_humo_v3`: base resolvió P1 y P2 (2/2). Este cambio no se midió sobre el piloto completo.

Observación sobre B: en el piloto, verifica empata con base en las 5 tareas. En P3 y P4, base se niega a responder después de que `validar_comida` le marca el menú como inválido. Como no propone un menú final, la validación de B no llega a actuar.

Escala: se eligió el catálogo de 50, porque libro abierto no igualó a base en el diagnóstico. Se congeló en `tareas/congelado.json` (16:42 UTC, 45 preguntas). Lo decidió Juan Ignacio para correr la medición durante la noche. Las 15 referencias y las paráfrasis no tuvieron la revisión completa del grupo antes del congelamiento. La corrida final está en `trazas/comidas_final`. Los cambios 1 y 2 no estaban commiteados al lanzarla, así que el commit base y el diff quedaron en `version_codigo.txt` y `codigo_sin_commit.diff`.

## 02/12/2026 - Bloque 2: corrida final y revisión del banco

Corrida final: 7 condiciones × 45 preguntas, local, 3 h 24 min y 1.135 llamadas. Aciertos: base 23, verifica 22, plan_verifica 22, plan 21, camino fijo 14, libro abierto 11 y libro cerrado 9. Las 315 trazas son válidas. El análisis completo está en el informe, sección 5.

Lo que se aprendió de las trazas:
- B ejecutó 16 comprobaciones finales (9 con `verifica` y 7 con `plan_verifica`) y no rechazó propuestas. En com-013, el agente descartó dos candidatos con la validación voluntaria y se abstuvo antes de presentar un menú final. Para volver a medir B, proponemos incluir más casos con oportunidades de corrección y mantener el validador voluntario disponible en todas las variantes.
- Las difíciles dieron 0/9 en todas las condiciones. En com-013, buscar por menor energía dejó al agente con candidatos que incumplían los mínimos. En com-015, las cuatro variantes del agente devolvieron menús válidos que superaban la energía del óptimo.
- El buscador del camino fijo encontró un menú válido en las 15 preguntas de menú. La llamada final al modelo lo descartó o lo escribió en prosa. Tomando el menú del buscador, el camino fijo habría sacado 29/45. Se reporta como contrafáctico y el control no se modificó.
- El evaluador clasificó siete abstenciones como `motivo_insuficiente`. Seis admiten una lectura más flexible, incluidas respuestas que dicen «no se encontraron datos de precio». La puntuación publicada conserva el criterio original. En el análisis de sensibilidad, plan sube de 21 a 22, camino fijo de 14 a 15, libro abierto de 11 a 12 y libro cerrado de 9 a 12.

Revisión del banco congelado, hecha por el asistente a pedido de Juan Ignacio. `verificar_tareas_comidas.py` recalcula las 15 referencias sin usar `preparar_anexo.py`, con restricciones transcriptas a mano desde el texto de cada pregunta. Coinciden las 15, incluidas la cantidad de menús válidos (1, 4, 0, 2.824, 10 y 18) y el óptimo de com-015 (254,55 kcal). El verificador prueba con el evaluador las 36 redacciones de tareas respondibles. En los tres casos sin datos, comprueba la referencia nula y la marca de no respondible. Se leyeron las tres redacciones de cada tarea: piden lo mismo, con iguales cantidades, restricciones, inventario y formato de respuesta. Los nombres de alimentos de las preguntas corresponden a un único registro del catálogo. En com-012 falta la cantidad de aceite retenida durante la cocción, indispensable para calcular las kcal exactas. No se encontraron errores. Después, un integrante del grupo revisó las tareas redactadas y las confirmó sin cambios.

## 03/12/2026 - Revisión del informe y del registro

Se cotejaron los conteos del registro con los CSV y las trazas. La matriz final de comidas usó 1.135 llamadas de las 1.620 presupuestadas para las siete condiciones principales. El control de voto quedó como experimento opcional sin corrida final.

Las corridas finales de ambos bloques se hicieron en la RTX 3050 local. La factibilidad del 18/11 se hizo en Colab T4 y la comparación de tiempos en ese hardware queda pendiente. El banco congelado, los evaluadores y las mediciones originales se conservaron. El informe distingue las cifras observadas de los análisis retrospectivos.
