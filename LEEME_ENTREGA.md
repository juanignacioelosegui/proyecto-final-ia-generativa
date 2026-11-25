# Material de factibilidad y anexo para revisión docente

Grupo: Luca de los Santos, Felipe Caracoix y Juan Ignacio Elosegui.

Contacto: lucadls34@gmail.com. Fecha: 18/11/2026.

## Orden de lectura

1. [Resultados de factibilidad](factibilidad_resultados.md): las cinco tareas corridas con qwen3:8b, más dos consultas con datos agregados al prompt, con uso de herramientas, errores y rarezas.
2. [Anexo metodológico y presupuesto](registro_factibilidad.md): libro abierto, paráfrasis, definición de B, contrato nutricional y desglose de llamadas.
3. [Lista de las quince tareas](lista_tareas.md): identificadores, niveles, respuestas de referencia y cadenas previstas.
4. [Propuesta actualizada](propuesta.md): síntesis del diseño aprobado y los ajustes incorporados.

## Evidencia y reproducción

La carpeta resultados/piloto_2026-11-18/originales contiene copias sin cambios del notebook ejecutado y de la exportación de Colab. Los CSV automáticos originales no se reemplazaron. La revisión está en una carpeta separada y se basa en esas respuestas.

El piloto tuvo siete consultas al modelo, cero llamadas reales a herramientas y dos resultados simulados agregados al prompt. Su resultado estricto fue 0 de 5 sin herramientas y 0 de 2 con datos agregados. Se informa por separado que P5 reconoce correctamente la falta de precios, pero devuelve un tipo de salida incorrecto.

Los datos originales de USDA y los scripts de preparación y revisión se incluyen para reproducir las referencias y la auditoría sin llamadas a un modelo. Con Python y biblioteca estándar:

```text
python preparar_anexo.py
python revisar_piloto.py
```

Las quince tareas finales son un borrador que el grupo debe revisar y congelar antes de medir. Todavía no se compararon las cuatro variantes del agente, el camino fijo ni el libro abierto con catálogo completo.

Las observaciones fueron redactadas con asistencia de IA. El grupo debe validar la revisión y completar su lectura de las respuestas antes de enviar el material al docente.
