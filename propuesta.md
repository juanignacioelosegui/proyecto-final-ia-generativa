# Propuesta de dominio: agente de composición de comidas

Proyecto final - IA Generativa Avanzada y Sistemas Multi Agente, UTDT. Revisión del 18/11/2026.

**Integrantes:** Luca de los Santos, Felipe Caracoix y Juan Ignacio Elosegui.

**Contacto:** lucadls34@gmail.com

**Estado:** dominio aprobado por el docente el 13/11. Esta revisión incorpora sus observaciones.

**1. Problema.** El usuario necesita armar o modificar una comida con alimentos disponibles, respetando cantidades y metas de energía y proteína. El agente buscará ingredientes, ajustará porciones y comprobará el resultado. Ejemplo: «Armá una comida de tres ingredientes, con al menos 25 g de proteína y como máximo 700 kcal». Evaluaremos si decidir los pasos aporta valor frente a alternativas que también conocen los datos.

**2. Datos.** USDA FoodData Central, Foundation Foods de abril de 2026, licencia CC0. Se descargó el JSON comprimido de 469.303 bytes y se conservaron el original, su SHA-256 y una extracción reproducible. Hay catálogos de 50 y 100 alimentos. Compararemos agente y libro abierto con 50. Si el libro abierto iguala o supera al agente, ampliaremos a 100 y repetiremos el diagnóstico antes de congelar el conjunto final. No reduciremos el catálogo para favorecer al agente. [Fuente](https://fdc.nal.usda.gov/download-datasets/), [licencia](https://fdc.nal.usda.gov/api-guide/).

**3. Herramientas y contrato.** Cada porción contiene fdc_id entero y gramos enteros. La sesión conserva inventario y restricciones.

| Herramienta | Resultado |
| --- | --- |
| buscar_alimentos(texto: str, limite: int = 5) | Identificadores y descripciones |
| consultar_nutrientes(ids: list[int]) | Valores, unidades y faltantes |
| calcular_totales(porciones: list[Porcion]) | Energía y proteína totales |
| validar_comida(porciones: list[Porcion]) | Cumplimiento del inventario y las restricciones de sesión |

Usaremos exclusivamente energía Atwater general, nutriente 2047, en kcal por 100 g, y proteína 1003, en g por 100 g. No se sustituirá una medida de energía por otra. Un dato necesario ausente impedirá certificar la respuesta, nunca se reemplazará por cero. Todas las variantes recibirán el mismo contrato. Las comidas tendrán hasta tres ingredientes, con porciones de 50, 100 o 150 g. Se finalizará con terminar(respuesta, motivo). El anexo contiene 15 tareas y sus referencias, incluidas tres no respondibles. Al menos ocho tendrán dos consultas encadenadas y las tres difíciles, tres o más.

**4. Decisiones de agente.** A: una llamada de planificación previa para reducir restricciones olvidadas. B: una regla del harness que obliga a validar el menú antes de aceptarlo y permite corregir errores. Todas las versiones dispondrán de validar_comida. Compararemos básica, +A, +B y +A+B con iguales herramientas y límites. Mediremos aciertos, violaciones, abstenciones, tokens, llamadas y tiempo. Mantendremos temperatura 0 y usaremos tres redacciones equivalentes de cada tarea para medir sensibilidad a la formulación.

**5. Líneas de base.** Libro cerrado: mismo modelo sin datos ni herramientas. Libro abierto: catálogo completo y contrato en el prompt, sin herramientas. Camino fijo: interpretación, consulta, selección y ajuste en fases predeterminadas, sin loop adaptativo. Libro abierto controla la ventaja de acceder a los datos. Un evaluador independiente aceptará cualquier menú válido y verificará los óptimos. «No existe combinación» será una respuesta demostrable, distinta de abstenerse por falta de información.

**6. Factibilidad.** El 18/11 ejecutamos en Colab T4 la modalidad mínima aceptada por el docente: cinco preguntas sin herramientas y dos consultas adicionales con datos agregados al prompt. Se obtuvieron siete respuestas completas, con cero aciertos estrictos en esta prueba. En el caso de precios, el modelo reconoce la falta de datos, pero devuelve la cadena "null" en lugar de null JSON. Se observaron también cálculos incorrectos y falsas declaraciones de inviabilidad. [La tabla y las trazas](factibilidad_resultados.md) documentan cada caso. Esta prueba identifica fallas de desarrollo, pero no mide todavía un agente con herramientas reales.

**7. Entorno y presupuesto.** Ejecutaremos qwen3:8b con Ollama en Google Colab T4, contexto de 8.192 tokens y razonamiento desactivado. Tope por tarea: ocho llamadas y 20.000 tokens acumulados, incluyendo planificación y reintentos. Cuatro agentes × 15 tareas × tres redacciones: hasta 1.440 llamadas. Tres bases: 180. Piloto: 40. Diagnóstico de escala: 90. Total: **1.750**, más 200 de desarrollo. Guardaremos trazas para reanudar sesiones. Recortaremos primero funciones accesorias y experimentos ambiciosos, conservando catálogo, bases y mínimos. El alcance se fijará después del diagnóstico y antes de medir.

**8. Afirmación tentativa.** «La validación obligatoria reduce respuestas que incumplen restricciones sin aumentar abstenciones injustificadas». También mediremos el efecto de planificar y si el agente aporta aciertos frente al libro abierto. Reportaremos costos y resultados negativos, incluido un empate con un método más simple.
