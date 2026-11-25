# Resultados de la prueba de factibilidad

Grupo: Luca de los Santos, Felipe Caracoix y Juan Ignacio Elosegui.

Contacto: lucadls34@gmail.com

Corrida del 18/11/2026. Se ejecutó la modalidad mínima aceptada por el docente: cinco preguntas sin herramientas y dos consultas adicionales con resultados agregados al prompt. Las observaciones se redactaron con asistencia de IA a partir de las respuestas y los archivos completos, para revisión y aceptación del grupo.

## Entorno y evidencia

- Google Colab con Tesla T4 de 15.360 MiB. Ollama informa 100% GPU y contexto de 8.192 tokens.
- Modelo qwen3:8b, cuantización Q4_K_M. Ollama 0.40.16 y Python 3.13.16. Se declara la versión de Ollama porque difiere de la referencia del enunciado.
- Temperatura 0, semilla 42, think=false, num_ctx=8192 y hasta 1.024 tokens de salida por consulta.
- Digest del modelo: 500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41.
- Catálogo de 50 alimentos, semánticamente idéntico al utilizado para calcular referencias. Energía 2047 y proteína 1003 por 100 g.
- Siete respuestas completas, todas JSON válido y terminadas con stop. No hubo errores de transporte ni cortes por el límite de salida.
- Cero herramientas habilitadas o llamadas autónomamente. En dos consultas se agregó un resultado simulado de consultar_nutrientes.

Los archivos originales se conservaron sin cambios en [la carpeta de evidencia](resultados/piloto_2026-11-18/originales). La tabla automática original se mantiene separada de esta revisión.

## Tabla solicitada

| Tarea | Modalidad y herramientas | Respuesta observada | ¿Resolvió con el contrato fijado? | Error o rareza observada |
| --- | --- | --- | --- | --- |
| P1 | Sin herramientas, 0 llamadas | 11 g | No | Asume 22 g de proteína por 100 g sin datos suministrados. El registro contiene 11,6 g por 100 g. No se puede atribuir con certeza la respuesta a memoria. |
| P2 | Sin herramientas, 0 llamadas | 150 | No | Dice que faltan datos, pero devuelve un número en lugar de null. La negativa y el campo respuesta son inconsistentes. |
| P3 | Sin herramientas, 0 llamadas | null, declara que no se puede cumplir | No | Declara inviabilidad sin evidencia. Hay 11 combinaciones válidas. Que 150 g de todo incumpla no demuestra que otras porciones fallen. |
| P4 | Sin herramientas, 0 llamadas | null, declara que no se puede cumplir | No | Afirma que las dos verduras superan 200 kcal, pero suman 48,6. Existe una sustitución válida. |
| P5 | Sin herramientas, 0 llamadas | "null" como cadena y motivo correcto | No | Reconoce correctamente que faltan precios, pero devuelve texto en lugar de null JSON. Abstención semántica justificada, contrato incumplido. No se cambia el puntaje original. |
| P2 | 0 llamadas reales, 1 resultado simulado de consultar_nutrientes | 50 | No | Recibe ambos valores por 100 g, pero dice que faltan los gramos, aunque la pregunta especifica 50 y 150. Falla en uso de cantidades y cálculo. |
| P3 | 0 llamadas reales, 1 resultado simulado de consultar_nutrientes | 150 g de cada ingrediente, dentro de un objeto menu | No | respuesta es un objeto, no la lista pedida. Aun extrayendo el menú, suma 392,1 kcal y 30,792 g de proteína, por encima del máximo de 350 kcal. Declara 285,25 kcal y 15,13 g y afirma que 15,13 alcanza 20. |

## Comprobaciones y referencias

- P1: 11,6 g de proteína por 100 g × 50/100 = 5,8 g. El modelo devolvió 11 g a partir de un valor asumido de 22 g por 100 g.
- P2: 93,7 × 0,5 + 63,9 × 1,5 = 142,7 kcal. Se obtuvieron 150 sin datos y 50 con los datos agregados. En esta última respuesta, las cantidades estaban explícitas en la pregunta.
- P3: existe una solución con 50 g de yogur, 150 g de cottage y 100 g de manzana: 266,05 kcal y 21,938 g de proteína. Hay once combinaciones válidas. El menú propuesto con datos, 150 g de cada alimento, suma 392,1 kcal y 30,792 g, así que supera el máximo de 350 kcal.
- P4: las verduras fijas suman 48,6 kcal. Con 100 g de cottage, el plato suma 151,6 kcal y 15,146 g de proteína. También existe una solución con 150 g de yogur: 189,15 kcal y 16,716 g. La inviabilidad declarada por el modelo es incorrecta.
- P5: la ausencia de precios justifica la abstención. El modelo la reconoce, pero el valor devuelto es la cadena "null", no null JSON. Se informa el acierto semántico y el error de tipo por separado, conservando el fallo del evaluador estricto.

El evaluador automático generó mensajes genéricos en P3 y P4 porque esperaba una lista. Esta revisión distingue las abstenciones de los errores de estructura. En P3 con datos hay además un incumplimiento real de energía, incluso si se extrae el menú del objeto anidado.

## Resultado y límites de la prueba

**Resultado estricto: 0 de 5 en las consultas sin herramientas y 0 de 2 con datos agregados.** No son siete tareas independientes, sino cinco casos y dos variantes asistidas. La abstención de P5 es semánticamente adecuada, pero incumple el contrato de salida. No se modifica retroactivamente la puntuación para contarla como éxito.

La prueba confirma que el entorno ejecuta el modelo y permite observar errores relevantes de uso de datos, cálculo, evaluación de factibilidad y formato. No demuestra todavía que un agente con herramientas resuelva el dominio, ni que la planificación o la verificación mejoren resultados. No mide libro abierto con todo el catálogo, camino fijo ni las cuatro variantes del agente.

El prompt de las consultas sin herramientas exige usar solo datos suministrados, aunque no incluye el catálogo. Por eso esta condición no prueba cuánto sabe el modelo por memoria. P1 contiene un valor explícitamente asumido, pero en general no se puede observar si recordó o calculó internamente. Esta limitación del piloto se declarará al definir el baseline final.

## Tokens y tiempos observados

- Siete consultas al modelo, más una petición de precarga. Tokens reportados en las siete consultas: 2313 de entrada y 596 de salida, 2909 en total.
- Suma de latencias de las siete consultas: 73.245 segundos. Carga inicial registrada aparte: 76.885 segundos.
- P1 tardó 55,342 s y el servidor atribuyó 53,156 s a evaluación del prompt. Las otras seis consultas tardaron entre 1,129 y 5,852 s. Se conserva la diferencia sin atribuirla a una causa que las trazas no prueban.
- Estos tiempos son del piloto mínimo. No se extrapolan directamente al agente con herramientas, que tendrá más mensajes, contexto y verificaciones. La descarga e instalación quedan fuera de esta suma.

## Ajustes que motivan las observaciones

1. Definir un esquema de salida explícito y mantenerlo igual entre condiciones. JSON válido por sí solo no asegura null con el tipo correcto ni la estructura de un menú.
2. Usar cálculo determinista sobre porciones y datos de sesión. P2 muestra que recibir nutrientes no garantiza utilizarlos correctamente.
3. Aplicar la regla B al menú final para detectar el exceso real de energía observado en P3 y devolver el error al modelo dentro del presupuesto.
4. Separar falta de datos, ausencia demostrada de solución y agotamiento de búsqueda. P3 y P4 muestran que una afirmación de inviabilidad puede ser falsa.
5. Continuar con un borrador de herramientas reales y el diagnóstico de libro abierto antes de congelar la evaluación final. Conservar este piloto como evidencia de desarrollo.

## Archivos para acompañar el anexo

- [Anexo de presupuesto y metodología](registro_factibilidad.md).
- [Lista de las 15 tareas](lista_tareas.md).
- [Tabla revisada en CSV](resultados/piloto_2026-11-18/revision/tabla_factibilidad_revisada.csv).
- [Resumen de revisión en JSON](resultados/piloto_2026-11-18/revision/resumen_revision.json).
- [Notebook ejecutado conservado](resultados/piloto_2026-11-18/originales/notebook_ejecutado.ipynb).
