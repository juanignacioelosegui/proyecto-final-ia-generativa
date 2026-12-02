# Agente de composición de comidas

Luca de los Santos, Felipe Caracoix y Juan Ignacio Elosegui.

## 1. Problema y brecha

El agente propone porciones de los alimentos disponibles respetando límites de energía y proteína. El libro cerrado carece del catálogo. El libro abierto puede leerlo completo, pero depende de los cálculos del modelo. El camino fijo hace una búsqueda y selección predeterminadas. La brecha a medir es si las decisiones del agente producen menús válidos con un costo aceptable frente a esos controles.

## 2. Afirmación

Exigir la validación del menú reduce las infracciones de restricciones sin aumentar las abstenciones injustificadas. La prueba principal compara `base` con `verifica` sobre las mismas preguntas, herramientas, límites y versión del modelo. Se mide aparte si un plan inicial mejora las consultas encadenadas.

**Resultado: la afirmación no se pudo confirmar.** En las 90 corridas de `verifica` y `plan_verifica` la validación obligatoria no rechazó ningún menú. El agente casi no propone menús que incumplan restricciones: hubo una sola infracción en 180 corridas de agente. Cuando `validar_comida` le marca un menú inválido, se abstiene antes de proponerlo. B no tuvo nada que corregir (sección 5).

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

La evaluación usó quince tareas con tres redacciones cada una: 45 preguntas por condición. Hay 5 tareas fáciles, 7 medias y 3 difíciles. Tres no se pueden responder con los datos (com-004, 005 y 012) y una pide demostrar que no existe combinación (com-010). La comparación primaria usa la redacción original. Las otras dos miden la sensibilidad a la formulación, con temperatura 0 y semilla fija, y sirven de cota de ruido. Libro cerrado, libro abierto y camino fijo son los controles. Las comparaciones son pareadas por tarea, con test de signo exacto. El costo en llamadas, tokens y tiempo sale de las trazas.

El banco se congeló el 02/12 a las 16:42 UTC en `tareas/congelado.json`, con el catálogo de 50 alimentos y antes de cualquier corrida sobre esas preguntas. El piloto y el diagnóstico usaron otras tareas (P1-P5 y D1-D5). Las referencias se calcularon por código con `preparar_anexo.py`. `verificar_tareas_comidas.py` las recalcula de forma independiente, con restricciones transcriptas del texto de cada pregunta y enumeración completa. Las 15 coinciden, incluidas la cantidad de menús válidos y el óptimo de com-015 (254,55 kcal), y el evaluador acepta las 45 referencias.

El evaluador acepta cualquier menú válido y comprueba los óptimos por enumeración. Una abstención cuenta como correcta solo si la tarea no es respondible y el motivo nombra el dato faltante. Para eso busca palabras de carencia («falta», «sin», «no hay»…) junto al dato (precio, lote, aceite).

Todas las corridas se hicieron en local: RTX 3050 de 6 GB, Ollama 0.40.17 y `qwen3:8b`, con 8 llamadas y 20.000 tokens como tope por tarea.

## 5. Resultados observados

El piloto mínimo del 18/11 en Colab T4 obtuvo 0/5 sin herramientas y 0/2 con datos insertados. En P3, el menú propuesto suma 392,1 kcal frente a un máximo de 350. En P5 se detectó la falta de precios, pero se devolvió el texto «null». [Informe del piloto](factibilidad_resultados.md).

Las corridas locales del Mundial con `qwen3:8b` obtuvieron 23/30 en v1 y 25/30 en v2. La v2 acertó 1 de las 4 preguntas imposibles. En `mun-018` el recorte de la lista quitaba los partidos definidos por penales. La v2 agregó un filtro y acertó al consultar solo esos partidos. `mun-023` registra la abstención por falta de datos de posesión. [Registro original](registros_desarrollo/mundial_2026-11-23.md).

La corrida local del 02/12 con el código integrado obtuvo 27/30 con herramientas y 5/30 a libro cerrado. Con herramientas acertó 13/13 fáciles, 8/10 medias y 6/7 difíciles, y negó bien 3 de 4 imposibles. A libro cerrado no acertó ninguna media ni difícil e inventó 3 de las 4 imposibles. El agente usó 131 llamadas y 232.904 tokens. Libro cerrado usó 30 y 2.944. Fallaron mun-016 (2 en vez de 1), mun-022 (inventa 91.600 espectadores) y mun-030 (18 en vez de 39). [Trazas con herramientas](trazas/mundial_local), [trazas a libro cerrado](trazas/mundial_cerrado_local) y [CSV](resultados/mundial_local.csv).

### Bloque 2: desarrollo antes de congelar

El piloto de desarrollo (P1-P5, 4 variantes) mostró primero una falla del loop. 9 de las 11 corridas que llegaban al tope de pasos ya tenían la respuesta, pero la escribían en prosa o escribían «terminar» como texto. Se agregó el rescate de llamadas escritas como texto y, después de un turno sin llamada, se ofrece solo `terminar`. Los cortes por tope de pasos pasaron de 7 a 0. Después apareció una segunda falla: con solo `terminar` disponible, el modelo devolvía la lista de porciones en preguntas numéricas. Se aclaró el contrato de `terminar`. Los dos cambios rigen para todas las condiciones. [Registro](decision_log.md), [piloto v1](trazas/comidas_piloto_v1) y [v2](trazas/comidas_piloto).

El diagnóstico de escala dio base 1/5 y libro abierto 0/5 con el catálogo de 50. Como libro abierto no igualó a base, no se probó el de 100.

### Bloque 2: corrida final

[Trazas](trazas/comidas_final) y [CSV](resultados/comidas_final.csv). 7 condiciones × 45 preguntas, 3 h 24 min en local.

| Condición | Aciertos /45 | Fácil /15 | Media /21 | Difícil /9 | Por redacción (f0/f1/f2) | Llamadas | Tokens |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| base | **23** | 12 | 11 | 0 | 7 / 8 / 8 | 215 | 356.607 |
| verifica (B) | 22 | 11 | 11 | 0 | 7 / 8 / 7 | 214 | 350.558 |
| plan_verifica (A+B) | 22 | 10 | 12 | 0 | 9 / 8 / 5 | 262 | 438.098 |
| plan (A) | 21 | 10 | 11 | 0 | 9 / 7 / 5 | 264 | 442.926 |
| camino fijo | 14 | 5 | 9 | 0 | 5 / 4 / 5 | 90 | 59.986 |
| libro abierto | 11 | 5 | 6 | 0 | 4 / 4 / 3 | 45 | 141.084 |
| libro cerrado | 9 | 2 | 7 | 0 | 3 / 2 / 4 | 45 | 21.056 |

**El acceso a los datos es lo que suma.** En la redacción original, base le gana a libro cerrado 7 tareas y pierde 3 (p = 0,34). Contra libro abierto gana 6 y pierde 3 (p = 0,51), y contra camino fijo gana 5 y pierde 3. La dirección se repite en las tres redacciones. Con 15 pares, ninguna diferencia es significativa por sí sola.

**B no tuvo efecto medible.** verifica empata con base en las 15 tareas de las redacciones 0 y 1, y pierde com-003 en la 2. Hubo 0 rechazos de la validación final en las 315 corridas. La causa está en el diseño: `validar_comida` está disponible en todas las condiciones, como fijó la propuesta, y el agente la usa por su cuenta. Infracciones de restricciones en el menú final: base 0, verifica 0, plan 1 y plan_verifica 0. Abstenciones injustificadas: base 10, verifica 10, plan 9 y plan_verifica 10. En la [traza de com-013](trazas/comidas_final/verifica/com-013-f0.jsonl), el agente valida dos menús que no cumplen y se niega a responder. La validación final no llega a ver un menú.

**A no mejoró y es más sensible a la redacción.** plan contra base, en la redacción original: gana 3 y pierde 1 (com-005, 010 y 011 contra com-008; p = 0,63). En las otras dos redacciones pierde 1 y 3. plan va de 9/15 a 5/15 según cómo esté escrita la pregunta, mientras que base varía entre 7 y 8. Además gasta un 24 % más de tokens.

**Cota de ruido.** Entre redacciones, base cambia 3 de 15 tareas y plan 5. Una diferencia de 1 a 3 tareas entre condiciones está dentro de esa variación.

**Las difíciles fallan igual en todas las condiciones: 0 de 9.**
- En com-013 el agente busca con `orden="menos_kcal"`, elige leches de almendra para un menú que pide al menos 350 kcal y 25 g de proteína, y termina negando que exista una combinación. Hay 2.824 válidas.
- En com-014 pasa lo mismo, y en plan y plan_verifica se agota el presupuesto de tokens.
- En com-015 responde siempre un menú válido, pero no el de menor energía (`no_optimo`).

**El camino fijo pierde la respuesta en el último paso.** Su buscador determinista encontró un menú válido en las 15 preguntas de menú, incluidas las difíciles. La llamada final al modelo, que solo debía redactar ese menú, respondió «no_existe_combinacion» o lo escribió en prosa en los 15 casos (`estructura_menu`). Si se tomara directamente el menú del buscador, el camino fijo habría acertado 29 de 45. Es un contrafáctico calculado sobre las trazas, no una corrida: no se cambió el control después de medir.

**Abstenciones que el evaluador rechazó.** 6 abstenciones razonables quedaron como `motivo_insuficiente`. Decían «no se encontraron datos de precio» o «no se encontraron alimentos relacionados con aceite», y el evaluador no reconoce «no se encontró» como frase de carencia. Son 1 en camino fijo, 1 en plan, 1 en libro abierto y 3 en libro cerrado. No se cambió la puntuación. Si se aceptaran, plan pasaría a 22, camino fijo a 15, libro abierto a 12 y libro cerrado a 12. Base, verifica y plan_verifica no cambian.

**Presupuesto.** La corrida final usó 1.135 llamadas, frente a las 1.440 + 180 previstas como tope.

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

- **Tamaño del banco.** 15 tareas son pocas: ninguna comparación pareada llega a significancia. Las tres redacciones miden sensibilidad a la formulación, no son 45 tareas independientes.
- **Entorno.** Todo se midió en una RTX 3050 local, no en Colab T4 como preveía la propuesta. Los tiempos no son comparables con otros entornos. Los aciertos y tokens deberían serlo, con el mismo modelo y la misma configuración.
- **Diseño de B.** Mientras `validar_comida` esté disponible para todas las condiciones, la validación obligatoria solo puede actuar si el agente propone un menú sin validarlo. Con este modelo eso casi no pasa, así que el resultado nulo de B vale para este diseño y no para la validación en general. Para medirla habría que sacar `validar_comida` de `base`.
- **Cambios previos al congelamiento.** El arreglo del contrato de `terminar` se probó solo en 2 tareas antes de congelar.
- **Revisión de las tareas.** Las tareas y sus paráfrasis se redactaron con asistencia de IA. Las referencias las verificó un script independiente, y un integrante del grupo revisó y confirmó las tareas, pero lo hizo después del congelamiento y no antes, como pide el enunciado.
- **Evaluador de abstenciones.** Depende de palabras clave y rechazó 6 abstenciones razonables (sección 5).
- **Contexto.** Con `num_ctx=8192` y un tope de 20.000 tokens, las tareas difíciles que recorren todo el catálogo agotan el presupuesto.

## 7. Qué alcanzamos

- **Objetivo mínimo, alcanzado.** Hay un agente con herramientas sobre FoodData Central y los tres controles. El banco de 15 tareas tiene referencias verificadas por dos programas y se congeló antes de medir. Las 315 corridas tienen trazas válidas. En el Mundial, el loop acierta 27/30 contra 5/30 a libro cerrado.
- **Objetivo esperado, medido pero no confirmado.** A y B se midieron contra el agente sin ellos, con cota de ruido. Ninguno mejoró a base. Las trazas explican por qué: B nunca se activó y A cambia más con la redacción de lo que mejora.
- **Objetivo ambicioso, no alcanzado.** No se bajó el costo sin perder aciertos. El contrafáctico del camino fijo (29/45 con 60.000 tokens, contra 23/45 con 357.000 de base) sugiere que la mejora pasa por dejar el armado del menú en una búsqueda determinista, no por agregar pasos al loop.

## 8. Uso de IA

Usamos asistentes de código en todo el proyecto. La regla fue que el asistente propone e implementa, y el grupo decide. Cada cambio de diseño, de evaluación o de alcance pasó por una decisión explícita de un integrante, y quedó en el [registro de decisiones](decision_log.md) con su fecha y su motivo.

**Qué hizo el asistente**
- **Implementación.** Gran parte del código del harness, las herramientas de comidas, los controles, el evaluador y los scripts de corrida. La integración de los dos bloques se hizo en la rama `codex/integrar-bloques`.
- **Datos y tareas.** Preparó el catálogo desde FoodData Central, redactó las 15 tareas y sus dos paráfrasis, y calculó las referencias por código con `preparar_anexo.py`.
- **Corridas y diagnóstico.** Ejecutó las corridas locales del 02/12 y leyó las trazas para encontrar la primera falla de cada problema. De ahí salieron los dos arreglos del loop de comidas: el rescate de respuestas en texto y el contrato de `terminar`. También salieron los hallazgos de la sección 5: B nunca se activa, el camino fijo descarta el menú correcto y el evaluador es estricto con las abstenciones.
- **Verificación.** Escribió `verificar_tareas_comidas.py`, que recalcula las referencias de forma independiente, y contrastó cada afirmación de la sección 5.1 con la base del Mundial.
- **Redacción.** Hizo borradores del informe, del anexo del piloto y de las entradas del registro.

**Qué hizo el grupo**
- **El dominio y la afirmación.** Eligió el problema y las dos decisiones a medir, y presentó la propuesta, que el docente aprobó el 13/11 con cuatro ajustes metodológicos.
- **El loop del Mundial.** Juan Ignacio desarrolló el loop manual sobre el kit docente (v1 y v2), con las decisiones de diseño que figuran en el registro.
- **El piloto de factibilidad.** Corrió el notebook en Colab T4 el 18/11 y entregó las salidas originales. Se conservaron sin cambios.
- **Las decisiones.** Aprobó cada cambio al harness antes de aplicarlo. Eligió el catálogo de 50 a partir del diagnóstico. Decidió congelar el banco para medir durante la noche, sabiendo que la revisión humana iba a ser posterior.
- **La revisión de las tareas.** Un integrante revisó las tareas redactadas por el asistente y las confirmó sin cambios.
- **[Completar: otras tareas de cada integrante, por ejemplo revisión de trazas, del código o preparación de la defensa.]**

**Cómo controlamos al asistente**
- **Experimentos chicos antes de decidir.** Cada cambio al loop se probó primero en el piloto (5 tareas), no sobre el banco final.
- **Nada de corregir después de medir.** Cuando el asistente encontró problemas en el camino fijo y en el evaluador de abstenciones, no se modificaron: se reportan como contrafácticos, con su efecto calculado aparte.
- **Evidencia conservada.** Las corridas previas a cada arreglo se guardaron con sufijo `_v1`, para poder comparar antes y después.
- **Separar lo que se intentó de lo que se midió.** El informe distingue resultados medidos, contrafácticos y cambios probados en pocas tareas.

El asistente no tuvo la última palabra sobre ningún resultado. Cada número de este informe sale de las trazas y los CSV del repositorio, y se puede regenerar con los comandos del README.
