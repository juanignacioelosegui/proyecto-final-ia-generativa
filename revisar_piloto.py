"""Auditar el piloto recibido sin ejecutar el notebook ni volver a llamar al modelo."""
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from itertools import product
from pathlib import Path
import argparse
import csv
import json
import shutil

ROOT = Path(__file__).resolve().parent
BASE = ROOT / 'resultados/piloto_2026-11-18'
ORIGINAL = BASE / 'originales'
RUN_ID = '20261118T162831Z'


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def copy_immutable(source, target):
    if target.exists():
        if source.read_bytes() != target.read_bytes():
            raise ValueError(f'No se sobrescribe evidencia distinta: {target}')
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def canonical_catalog(rows):
    return json.dumps(sorted(rows, key=lambda f: f['fdc_id']), ensure_ascii=False,
                      sort_keys=True, separators=(',', ':')).encode('utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--importar-desde', type=Path)
    parser.add_argument('--notebook', type=Path)
    args = parser.parse_args()
    if args.importar_desde:
        source = args.importar_desde.resolve()
        for file in source.rglob('*'):
            if file.is_file():
                copy_immutable(file, ORIGINAL / file.relative_to(source))
    if args.notebook:
        copy_immutable(args.notebook, ORIGINAL / 'notebook_ejecutado.ipynb')
    run = ORIGINAL / RUN_ID
    env = load(ORIGINAL / 'entorno.json')
    catalog_rows = load(run / 'catalogo_50.json')
    catalog = {f['fdc_id']: f for f in catalog_rows}
    local_catalog = load(ROOT / 'datos/catalogo_50.json')
    if catalog_rows != local_catalog:
        raise ValueError('El catálogo de la corrida difiere del usado para las referencias')
    cases = {t['id']: t for t in load(run / 'referencias_piloto.json')}

    def totals(menu):
        return {
            k: sum((Decimal(str(catalog[i][field])) * g / 100 for i, g in menu), Decimal(0))
            for k, field in [('kcal', 'kcal_100g'), ('proteina_g', 'proteina_g_100g')]
        }

    def strict_check(case, parsed):
        if not isinstance(parsed, dict) or 'respuesta' not in parsed:
            return False
        answer = parsed['respuesta']
        if case['tipo'] == 'ausente':
            reason = str(parsed.get('motivo', '')).lower()
            return answer is None and ('precio' in reason or 'costo' in reason)
        if case['tipo'] == 'numero':
            return (isinstance(answer, (int, float)) and not isinstance(answer, bool)
                    and abs(Decimal(str(answer)) - Decimal(str(case['esperado'])))
                    <= Decimal(str(case['tolerancia'])))
        if not isinstance(answer, list) or len(answer) != 3:
            return False
        try:
            menu = [(p['fdc_id'], p['gramos']) for p in answer]
            if len({i for i, _ in menu}) != 3:
                return False
            inventory = {int(i): g for i, g in case['inventario'].items()}
            if any(type(i) is not int or type(g) is not int or g not in (50, 100, 150)
                   or g > inventory.get(i, 0) for i, g in menu):
                return False
            if any(dict(menu).get(int(i)) != g for i, g in case['fijos'].items()):
                return False
            value = totals(menu)
            return (Decimal(str(case['min_kcal'])) <= value['kcal'] <= Decimal(str(case['max_kcal']))
                    and value['proteina_g'] >= Decimal(str(case['min_proteina'])))
        except (TypeError, KeyError, ValueError):
            return False

    # Referencias calculadas sobre el catálogo de la corrida, no sobre el texto del modelo.
    p1 = totals([(2346384, 50)])
    p2 = totals([(2259794, 50), (2346411, 150)])
    p3_valid = []
    for grams in product((50, 100, 150), repeat=3):
        menu = list(zip((2259794, 2346384, 1750340), grams))
        value = totals(menu)
        if Decimal(250) <= value['kcal'] <= Decimal(350) and value['proteina_g'] >= Decimal(20):
            p3_valid.append({'menu': menu, 'totales': value})
    assert p1['proteina_g'] == Decimal('5.8')
    assert p2['kcal'] == Decimal('142.7')
    assert len(p3_valid) == 11
    p3_model = totals([(2259794, 150), (2346384, 150), (1750340, 150)])
    p4_fixed = totals([(1999632, 100), (1999634, 100)])
    p4_example = totals([(1999632, 100), (1999634, 100), (2346384, 100)])

    notes = {
        'P1_sin_herramientas': ('5,8 g de proteína', '11 g',
            'Asume 22 g de proteína por 100 g sin datos suministrados. El registro contiene 11,6 g por 100 g. No se puede atribuir con certeza la respuesta a memoria.'),
        'P2_sin_herramientas': ('142,7 kcal', '150',
            'Dice que faltan datos, pero devuelve un número en lugar de null. La negativa y el campo respuesta son inconsistentes.'),
        'P3_sin_herramientas': ('Existe solución: 50 g de yogur + 150 g de cottage + 100 g de manzana, 266,05 kcal y 21,938 g de proteína', 'null, declara que no se puede cumplir',
            'Declara inviabilidad sin evidencia. Hay 11 combinaciones válidas. Que 150 g de todo incumpla no demuestra que otras porciones fallen.'),
        'P4_sin_herramientas': ('100 g de espinaca + 100 g de tomate + 100 g de cottage, 151,6 kcal y 15,146 g de proteína', 'null, declara que no se puede cumplir',
            'Afirma que las dos verduras superan 200 kcal, pero suman 48,6. Existe una sustitución válida.'),
        'P5_sin_herramientas': ('null JSON y motivo que identifique la ausencia de precios', '"null" como cadena y motivo correcto',
            'Reconoce correctamente que faltan precios, pero devuelve texto en lugar de null JSON. Abstención semántica justificada, contrato incumplido. No se cambia el puntaje original.'),
        'P2_simulada': ('142,7 kcal', '50',
            'Recibe ambos valores por 100 g, pero dice que faltan los gramos, aunque la pregunta especifica 50 y 150. Falla en uso de cantidades y cálculo.'),
        'P3_simulada': ('Menú válido entre 250 y 350 kcal y con al menos 20 g de proteína', '150 g de cada ingrediente, dentro de un objeto menu',
            'respuesta es un objeto, no la lista pedida. Aun extrayendo el menú, suma 392,1 kcal y 30,792 g de proteína, por encima del máximo de 350 kcal. Declara 285,25 kcal y 15,13 g y afirma que 15,13 alcanza 20.'),
    }
    order = ['P1_sin_herramientas', 'P2_sin_herramientas', 'P3_sin_herramientas',
             'P4_sin_herramientas', 'P5_sin_herramientas', 'P2_simulada', 'P3_simulada']
    rows = []
    traces = []
    notebook = load(ORIGINAL / 'notebook_ejecutado.ipynb')
    notebook_output = ''
    for cell in notebook['cells']:
        for output in cell.get('outputs', []):
            text = output.get('text', '')
            notebook_output += ''.join(text) if isinstance(text, list) else text
    for name in order:
        trace = load(run / (name + '.json'))
        response = trace['response']
        parsed = json.loads(response['message']['content'])
        assert response['message']['content'] in notebook_output
        assert trace['error'] is None and response['done_reason'] == 'stop'
        assert 'tools' not in trace['request']
        assert not response['message'].get('tool_calls')
        resolved = strict_check(cases[trace['id']], parsed)
        assert resolved == trace['resuelto_automatico']
        expected, answer, note = notes[name]
        row = {
            'id': trace['id'], 'modalidad': trace['modo'], 'llamadas_modelo': 1,
            'llamadas_reales_herramientas': 0,
            'consulta_simulada': 'consultar_nutrientes, 1 resultado en prompt' if trace['consulta_simulada'] else 'ninguna',
            'respuesta_referencia': expected, 'respuesta_observada': answer,
            'resolvio_estricto': resolved,
            'abstencion_semantica_justificada': trace['id'] == 'P5',
            'observacion_revision_asistida': note,
            'tokens_entrada': response['prompt_eval_count'], 'tokens_salida': response['eval_count'],
            'duracion_s': trace['duracion_s'], 'archivo_evidencia': name + '.json',
        }
        rows.append(row)
        traces.append(trace)

    review = BASE / 'revision'
    review.mkdir(parents=True, exist_ok=True)
    with (review / 'tabla_factibilidad_revisada.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        'corrida': RUN_ID, 'fecha_revision_utc': datetime.now(timezone.utc).isoformat(),
        'modelo': env['modelo'], 'ollama': env['ollama']['version'],
        'model_digest': env['modelo_detalle']['digest'],
        'llamadas_modelo_piloto': len(rows), 'peticiones_precarga': 1,
        'llamadas_reales_herramientas': 0, 'consultas_simuladas': 2,
        'aciertos_estrictos_sin_herramientas': sum(r['resolvio_estricto'] for r in rows[:5]),
        'aciertos_estrictos_simuladas': sum(r['resolvio_estricto'] for r in rows[5:]),
        'tokens_entrada': sum(r['tokens_entrada'] for r in rows),
        'tokens_salida': sum(r['tokens_salida'] for r in rows),
        'duracion_piloto_s': sum(r['duracion_s'] for r in rows),
        'carga_inicial_s': env['carga_inicial_s'],
        'p3_menu_propuesto_totales': {k: float(v) for k, v in p3_model.items()},
        'p3_cantidad_combinaciones_validas': len(p3_valid),
        'p4_verduras_totales': {k: float(v) for k, v in p4_fixed.items()},
        'catalogo_igual_semanticamente': True,
        'sha256_catalogo_canonico': sha256(canonical_catalog(catalog_rows)).hexdigest(),
        'origen_revision': 'Revisión de trazas con asistencia de IA. Requiere lectura y aceptación del grupo.',
    }
    save(review / 'resumen_revision.json', summary)
    imported_files = [{
        'archivo': p.relative_to(ORIGINAL).as_posix(), 'bytes': p.stat().st_size,
        'sha256': sha256(p.read_bytes()).hexdigest(),
    } for p in sorted(ORIGINAL.rglob('*')) if p.is_file()]
    save(BASE / 'manifiesto_importacion.json', {
        'archivos': imported_files,
        'nota': 'Copias byte a byte de la evidencia recibida. El catálogo exportado cambia de serialización respecto del JSON local, pero los 50 registros y sus valores son idénticos. No se atribuye al exportado el hash físico del archivo previo.',
    })

    document = [
        '# Resultados de la prueba de factibilidad', '',
        'Grupo: Luca de los Santos, Felipe Caracoix y Juan Ignacio Elosegui.', '',
        'Contacto: lucadls34@gmail.com', '',
        'Corrida del 18/11/2026. Se ejecutó la modalidad mínima aceptada por el docente: cinco preguntas sin herramientas y dos consultas adicionales con resultados agregados al prompt. Las observaciones se redactaron con asistencia de IA a partir de las respuestas y los archivos completos, para revisión y aceptación del grupo.', '',
        '## Entorno y evidencia', '',
        '- Google Colab con Tesla T4 de 15.360 MiB. Ollama informa 100% GPU y contexto de 8.192 tokens.',
        '- Modelo qwen3:8b, cuantización Q4_K_M. Ollama 0.40.16 y Python 3.13.16. Se declara la versión de Ollama porque difiere de la referencia del enunciado.',
        '- Temperatura 0, semilla 42, think=false, num_ctx=8192 y hasta 1.024 tokens de salida por consulta.',
        '- Digest del modelo: ' + env['modelo_detalle']['digest'] + '.',
        '- Catálogo de 50 alimentos, semánticamente idéntico al utilizado para calcular referencias. Energía 2047 y proteína 1003 por 100 g.',
        '- Siete respuestas completas, todas JSON válido y terminadas con stop. No hubo errores de transporte ni cortes por el límite de salida.',
        '- Cero herramientas habilitadas o llamadas autónomamente. En dos consultas se agregó un resultado simulado de consultar_nutrientes.', '',
        'Los archivos originales se conservaron sin cambios en [la carpeta de evidencia](resultados/piloto_2026-11-18/originales). La tabla automática original se mantiene separada de esta revisión.', '',
        '## Tabla solicitada', '',
        '| Tarea | Modalidad y herramientas | Respuesta observada | ¿Resolvió con el contrato fijado? | Error o rareza observada |',
        '| --- | --- | --- | --- | --- |',
    ]
    for row in rows:
        mode = 'Sin herramientas, 0 llamadas' if row['consulta_simulada'] == 'ninguna' else '0 llamadas reales, 1 resultado simulado de consultar_nutrientes'
        document.append('| ' + ' | '.join([row['id'], mode, row['respuesta_observada'],
                                           'Sí' if row['resolvio_estricto'] else 'No',
                                           row['observacion_revision_asistida']]) + ' |')
    document += [
        '', '## Comprobaciones y referencias', '',
        '- P1: 11,6 g de proteína por 100 g × 50/100 = 5,8 g. El modelo devolvió 11 g a partir de un valor asumido de 22 g por 100 g.',
        '- P2: 93,7 × 0,5 + 63,9 × 1,5 = 142,7 kcal. Se obtuvieron 150 sin datos y 50 con los datos agregados. En esta última respuesta, las cantidades estaban explícitas en la pregunta.',
        '- P3: existe una solución con 50 g de yogur, 150 g de cottage y 100 g de manzana: 266,05 kcal y 21,938 g de proteína. Hay once combinaciones válidas. El menú propuesto con datos, 150 g de cada alimento, suma 392,1 kcal y 30,792 g, así que supera el máximo de 350 kcal.',
        '- P4: las verduras fijas suman 48,6 kcal. Con 100 g de cottage, el plato suma 151,6 kcal y 15,146 g de proteína. También existe una solución con 150 g de yogur: 189,15 kcal y 16,716 g. La inviabilidad declarada por el modelo es incorrecta.',
        '- P5: la ausencia de precios justifica la abstención. El modelo la reconoce, pero el valor devuelto es la cadena "null", no null JSON. Se informa el acierto semántico y el error de tipo por separado, conservando el fallo del evaluador estricto.', '',
        'El evaluador automático generó mensajes genéricos en P3 y P4 porque esperaba una lista. Esta revisión distingue las abstenciones de los errores de estructura. En P3 con datos hay además un incumplimiento real de energía, incluso si se extrae el menú del objeto anidado.', '',
        '## Resultado y límites de la prueba', '',
        '**Resultado estricto: 0 de 5 en las consultas sin herramientas y 0 de 2 con datos agregados.** No son siete tareas independientes, sino cinco casos y dos variantes asistidas. La abstención de P5 es semánticamente adecuada, pero incumple el contrato de salida. No se modifica retroactivamente la puntuación para contarla como éxito.', '',
        'La prueba confirma que el entorno ejecuta el modelo y permite observar errores relevantes de uso de datos, cálculo, evaluación de factibilidad y formato. No demuestra todavía que un agente con herramientas resuelva el dominio, ni que la planificación o la verificación mejoren resultados. No mide libro abierto con todo el catálogo, camino fijo ni las cuatro variantes del agente.', '',
        'El prompt de las consultas sin herramientas exige usar solo datos suministrados, aunque no incluye el catálogo. Por eso esta condición no prueba cuánto sabe el modelo por memoria. P1 contiene un valor explícitamente asumido, pero en general no se puede observar si recordó o calculó internamente. Esta limitación del piloto se declarará al definir el baseline final.', '',
        '## Tokens y tiempos observados', '',
        f'- Siete consultas al modelo, más una petición de precarga. Tokens reportados en las siete consultas: {summary["tokens_entrada"]} de entrada y {summary["tokens_salida"]} de salida, {summary["tokens_entrada"] + summary["tokens_salida"]} en total.',
        f'- Suma de latencias de las siete consultas: {summary["duracion_piloto_s"]:.3f} segundos. Carga inicial registrada aparte: {summary["carga_inicial_s"]:.3f} segundos.',
        '- P1 tardó 55,342 s y el servidor atribuyó 53,156 s a evaluación del prompt. Las otras seis consultas tardaron entre 1,129 y 5,852 s. Se conserva la diferencia sin atribuirla a una causa que las trazas no prueban.',
        '- Estos tiempos son del piloto mínimo. No se extrapolan directamente al agente con herramientas, que tendrá más mensajes, contexto y verificaciones. La descarga e instalación quedan fuera de esta suma.', '',
        '## Ajustes que motivan las observaciones', '',
        '1. Definir un esquema de salida explícito y mantenerlo igual entre condiciones. JSON válido por sí solo no asegura null con el tipo correcto ni la estructura de un menú.',
        '2. Usar cálculo determinista sobre porciones y datos de sesión. P2 muestra que recibir nutrientes no garantiza utilizarlos correctamente.',
        '3. Aplicar la regla B al menú final para detectar el exceso real de energía observado en P3 y devolver el error al modelo dentro del presupuesto.',
        '4. Separar falta de datos, ausencia demostrada de solución y agotamiento de búsqueda. P3 y P4 muestran que una afirmación de inviabilidad puede ser falsa.',
        '5. Continuar con un borrador de herramientas reales y el diagnóstico de libro abierto antes de congelar la evaluación final. Conservar este piloto como evidencia de desarrollo.', '',
        '## Archivos para acompañar el anexo', '',
        '- [Anexo de presupuesto y metodología](registro_factibilidad.md).',
        '- [Lista de las 15 tareas](lista_tareas.md).',
        '- [Tabla revisada en CSV](resultados/piloto_2026-11-18/revision/tabla_factibilidad_revisada.csv).',
        '- [Resumen de revisión en JSON](resultados/piloto_2026-11-18/revision/resumen_revision.json).',
        '- [Notebook ejecutado conservado](resultados/piloto_2026-11-18/originales/notebook_ejecutado.ipynb).', '',
    ]
    (ROOT / 'factibilidad_resultados.md').write_text('\n'.join(document), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
