# Agente de composición de comidas

Luca de los Santos, Felipe Caracoix y Juan Ignacio Elosegui.

## 1. Problema y brecha

El agente propone porciones de los alimentos disponibles respetando límites de energía y proteína. El libro cerrado carece del catálogo. El libro abierto puede leerlo completo, pero depende de los cálculos del modelo. El camino fijo hace una búsqueda y selección predeterminadas. La brecha a medir es si las decisiones del agente producen menús válidos con un costo aceptable frente a esos controles.

## 2. Afirmación

Exigir la validación del menú reduce las infracciones de restricciones sin aumentar las abstenciones injustificadas. La prueba principal compara `base` con `verifica` sobre las mismas preguntas, herramientas, límites y versión del modelo. Se mide aparte si un plan inicial mejora las consultas encadenadas.

## 3. Diseño

El loop consulta el catálogo, calcula totales y valida porciones. El harness conserva inventario y restricciones, impone límites y registra cada decisión. A agrega la planificación previa. B verifica el menú final y devuelve al modelo los incumplimientos. Todas las variantes comparten contrato y herramientas.

```mermaid
flowchart LR
    P[Pregunta e inventario] --> L[Loop]
    P --> A[Plan opcional] --> L
    L --> H[Herramientas] --> L
    L --> V[Validación final opcional]
    V -->|Incumplimiento| L
    V --> R[Respuesta]
```

## 4. Evaluación

La evaluación usa quince tareas y dos paráfrasis por tarea. La comparación primaria usa la redacción original. Las paráfrasis miden sensibilidad a la formulación manteniendo temperatura 0 y semilla fija. Libro cerrado, libro abierto y camino fijo son los controles principales. Un programa independiente comprueba las respuestas y acepta menús alternativos válidos. La evaluación pareada y el costo se calculan desde las trazas.

## 5. Resultados observados

El piloto mínimo del 18/11 en Colab T4 obtuvo 0/5 sin herramientas y 0/2 con datos insertados. En P3, el menú propuesto suma 392,1 kcal frente a un máximo de 350. En P5 se detectó la falta de precios, pero se devolvió el texto «null». [Informe del piloto](factibilidad_resultados.md).

En las pruebas de software del Mundial se reprodujeron dos fallas sobre la base SQLite real. Compartir la conexión entre los hilos de ejecución de herramientas podía impedir que el agente completara la consulta por la edad de Kempes. Abrir la conexión por consulta permitió encadenar goleador, ficha de jugador, fecha de la final y cálculo de edad. En otra prueba, el detalle de partidos de 1986 se recortaba y el resumen devolvía el total de 52. Para el Mundial femenino de 2023, la herramienta deja registrada la cobertura hasta 2019, con la que se puede justificar la abstención. Estas pruebas programan las llamadas del modelo para aislar el comportamiento del harness. [Pruebas de regresión](tests/test_mundial_loop.py).

La prueba comparativa con el agente y los controles está pendiente. Al incorporar las corridas se deben reportar la escala elegida, los aciertos por condición, los costos, las tareas ganadas y perdidas y las abstenciones. Para el Mundial se necesitan los resultados de las 30 tareas y del libro cerrado, así como las trazas de una falla observada, la misma tarea después del arreglo y un caso de abstención justificada.

## 6. Limitaciones

El piloto cubre cinco tareas sin herramientas reales. Las comparaciones de rendimiento y costo del agente requieren corridas en Colab T4. Las paráfrasis permiten estimar sensibilidad, y los análisis por tarea deben interpretarse con el tamaño del banco.

## 7. Qué alcanzamos

Hay una implementación reproducible, un banco de tareas con referencias deterministas y un piloto de factibilidad ejecutado. La confirmación del objetivo esperado depende de medir A y B en Colab T4. La meta ambiciosa de reducir costo sin perder aciertos queda abierta hasta comparar el rendimiento observado.

## 8. Uso de IA

Un asistente ayudó a implementar el repo, preparar las paráfrasis y revisar el piloto. El grupo registrará sus revisiones, pruebas ejecutadas y decisiones aceptadas.
