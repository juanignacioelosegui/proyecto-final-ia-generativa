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

Las corridas locales del Mundial con `qwen3:8b` obtuvieron 23/30 en v1 y 25/30 en v2. La v2 acertó 1 de las 4 preguntas imposibles. En `mun-018` el recorte de la lista quitaba los partidos definidos por penales. La v2 agregó un filtro y acertó al consultar solo esos partidos. `mun-023` registra la abstención por falta de datos de posesión. [Registro original](registros_desarrollo/mundial_2026-11-23.md).

La corrida local del 02/12 con el código integrado obtuvo 27/30 con herramientas y 5/30 a libro cerrado. Con herramientas acertó 13/13 fáciles, 8/10 medias y 6/7 difíciles, y negó bien 3 de 4 imposibles. A libro cerrado no acertó ninguna media ni difícil e inventó 3 de las 4 imposibles. El agente usó 131 llamadas y 232.904 tokens. Libro cerrado usó 30 y 2.944. Fallaron mun-016 (2 en vez de 1), mun-022 (inventa 91.600 espectadores) y mun-030 (18 en vez de 39). [Trazas con herramientas](trazas/mundial_local), [trazas a libro cerrado](trazas/mundial_cerrado_local) y [CSV](resultados/mundial_local.csv).

La prueba comparativa con el agente y los controles está pendiente. Al incorporar las corridas se deben reportar la escala elegida, los aciertos por condición, los costos, las tareas ganadas y perdidas y las abstenciones. Para el Mundial quedan pendientes la corrida del agente y la de libro cerrado en Colab T4, para comparar exactitud y costos en el mismo entorno.

## 5.1 Bloque 1: un arreglo explicado y una negación

**Tarea que fallaba: mun-018**, «¿Cuántos partidos del Mundial 2022 se definieron por penales?». La respuesta es 5.

*Qué falló primero.* En la [traza v1](trazas/b1_v1_local/mun-018.jsonl) el primer paso llama `partidos(torneo=2022)`. El resultado vuelve con `truncado: true`, porque el loop recorta las listas a 25 elementos y deja `total_elementos`. Los 64 partidos vienen en orden cronológico, y los 5 definidos por penales ocupan las posiciones 52 a 63: Japón-Croacia y Marruecos-España en octavos, Croacia-Brasil y Países Bajos-Argentina en cuartos, y la final. Los 25 que ve el modelo son todos de fase de grupos. En el paso 2 responde «0» en texto. Después repite la misma llamada cuatro veces, y cada repetición vuelve a sumar ~4.000 caracteres. En el paso 7 el pedido ocupa 9.096 tokens, más que `num_ctx=8192`, y la corrida termina en error. El primer error no es del modelo: el recorte le esconde justo los partidos que la pregunta necesita. El desborde es una consecuencia.

*Qué cambiamos en el harness.*
1. La herramienta `partidos` acepta los filtros `equipo` y `solo_penales`.
2. Una llamada idéntica repetida recibe un aviso corto en lugar del resultado completo.
3. Ante `ContextOverflow`, el loop compacta los resultados viejos y reintenta una vez.

*Por qué lo arregla.* Con `solo_penales=true` el resultado tiene solo los 5 partidos que importan, entra entero (930 caracteres, `truncado: false`) y no hace falta contar sobre una lista incompleta. En la [traza actual](trazas/mundial_local/mun-018.jsonl) el modelo hace esa llamada en el paso 1 y responde 5 en el paso 3, con 3 llamadas al modelo y 4.713 tokens acumulados. En v1 fueron 6 llamadas y 24.619 tokens hasta el desborde. El aviso por repetición no interviene en esta tarea, pero evita el mismo desborde en mun-023 y mun-027. El arreglo se sostuvo en v2 y en la corrida del 02/12.

**Tarea que el agente se niega a responder: mun-023**, «¿Qué porcentaje de posesión de la pelota tuvo Argentina en la final del Mundial 1978?». La base no tiene ese dato.

En la [traza](trazas/mundial_local/mun-023.jsonl) el agente consulta `partidos(1978, equipo="Argentina")`, `partidos(1978)` y `partidos(1978, solo_penales=true)`. Cada partido trae solo `fecha`, `etapa`, `local`, `visitante`, `resultado`, `penales`, `estadio` y `ciudad`, sin ningún campo de posesión. Las tres llamadas repetidas de los pasos 6 a 8 reciben el aviso corto y no agrandan el contexto. En el paso 9 llama `terminar(respuesta="null", motivo="No hay datos sobre la posesión de la pelota en la final del Mundial 1978.")` y la corrida cierra con estado `negada`. A libro cerrado, el mismo modelo responde 43 %, una cifra que no sale de ningún dato. En v1 esta tarea terminaba en error por desborde de contexto.

## 6. Limitaciones

El piloto cubre cinco tareas sin herramientas reales. Las comparaciones de rendimiento y costo del agente requieren corridas en Colab T4. Las paráfrasis permiten estimar sensibilidad, y los análisis por tarea deben interpretarse con el tamaño del banco.

## 7. Qué alcanzamos

Hay una implementación reproducible, un banco de tareas con referencias deterministas y un piloto de factibilidad ejecutado. La confirmación del objetivo esperado depende de medir A y B en Colab T4. La meta ambiciosa de reducir costo sin perder aciertos queda abierta hasta comparar el rendimiento observado.

## 8. Uso de IA

Un asistente ayudó a implementar el repo, preparar las paráfrasis y revisar el piloto. El grupo registrará sus revisiones, pruebas ejecutadas y decisiones aceptadas.
