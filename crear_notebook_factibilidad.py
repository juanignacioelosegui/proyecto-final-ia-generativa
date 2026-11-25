"""Generar un notebook autocontenido para el piloto mínimo aceptado por el docente."""
from pathlib import Path
import json
import textwrap

ROOT = Path(__file__).resolve().parent
catalog = json.loads((ROOT / 'datos/catalogo_50.json').read_text(encoding='utf-8'))
manifest = json.loads((ROOT / 'datos/manifiesto.json').read_text(encoding='utf-8'))


def markdown(text):
    return {'cell_type': 'markdown', 'metadata': {}, 'source': textwrap.dedent(text).strip() + '\n'}


def code(text):
    return {'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [],
            'source': textwrap.dedent(text).strip() + '\n'}


setup = r'''
import csv, hashlib, io, json, os, platform, shutil, subprocess, time, urllib.request, zipfile
from pathlib import Path
from datetime import datetime, timezone

if not Path('/content').exists():
    raise RuntimeError('Ejecutar este notebook en Google Colab con GPU')

OUT = Path('/content/factibilidad_comidas')
OUT.mkdir(exist_ok=True)
hardware = subprocess.run(['nvidia-smi'], capture_output=True, text=True)
print(hardware.stdout or hardware.stderr)
if hardware.returncode:
    raise RuntimeError('Seleccionar un entorno con GPU en Colab y reiniciar')

FORZAR_REINSTALACION = False
if FORZAR_REINSTALACION or not shutil.which('ollama'):
    instalar_ollama(OUT / 'instalacion')

def api(endpoint, payload=None, timeout=1200):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request('http://127.0.0.1:11434/api/' + endpoint,
                                     data=data, headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)

try:
    api('version', timeout=3)
except Exception:
    env = dict(os.environ, OLLAMA_HOST='127.0.0.1:11434', OLLAMA_NUM_PARALLEL='1',
               OLLAMA_MAX_LOADED_MODELS='1')
    server_log = (OUT / 'ollama.log').open('a')
    server = subprocess.Popen(['ollama','serve'], env=env, stdout=server_log, stderr=server_log)
    for attempt in range(60):
        try:
            api('version', timeout=3)
            break
        except Exception:
            time.sleep(1)
    else:
        raise RuntimeError('No inició Ollama. Revisar ollama.log')

MODEL = 'qwen3:8b'
subprocess.run(['ollama','pull',MODEL], check=True)
tags = api('tags')
model_info = next((m for m in tags['models'] if m.get('name') == MODEL), None)
if model_info is None:
    raise RuntimeError('No se encuentra el tag exacto qwen3:8b')
load_started=time.perf_counter()
warmup=api('generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':'30m',
                       'options':{'num_ctx':8192}})
load_seconds=time.perf_counter()-load_started
processors=subprocess.run(['ollama','ps'],capture_output=True,text=True).stdout
print(processors)
if '100% CPU' in processors:
    raise RuntimeError('Ollama está usando CPU. Revisar la instalación de GPU antes de medir')
metadata = {'fecha_utc':datetime.now(timezone.utc).isoformat(), 'modelo':MODEL,
            'ollama':api('version'), 'modelo_detalle':model_info, 'python':platform.python_version(),
            'hardware':hardware.stdout, 'temperatura':0, 'semilla':42,
            'think':False, 'num_ctx':8192, 'modalidad':'mínima sin herramientas + dos consultas simuladas',
            'carga_inicial_s':load_seconds,'carga_inicial_respuesta':warmup,'procesadores_ollama':processors}
(OUT / 'entorno.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2))
print('Entorno registrado. La versión instalada de Ollama debe declararse en el informe si difiere del kit.')
'''

pilot = r'''
from itertools import combinations, product
foods = {f['fdc_id']:f for f in CATALOG}
contract = (
    'Usá únicamente datos suministrados. Energía es nutriente 2047, Atwater general, kcal/100g. '
    'Proteína es nutriente 1003, g/100g. No intercambies medidas de energía. '
    'Un faltante no es cero. Si falta información necesaria, respuesta debe ser null y motivo explica qué falta. '
    'Porciones de 50, 100 o 150 g, hasta tres alimentos distintos. '
    'Devolvé un objeto JSON con respuesta y motivo. Para cálculos respuesta es número. '
    'Para menús es una lista de objetos con fdc_id entero y gramos enteros. '
    'No hay herramientas habilitadas en esta modalidad.'
)

def totals(portions):
    return {key:sum(foods[p['fdc_id']][field]*p['gramos']/100 for p in portions)
            for key,field in [('kcal','kcal_100g'),('proteina_g','proteina_g_100g')]}

cases = [
 {'id':'P1','pregunta':'¿Cuánta proteína aportan 50 g de Cottage cheese, full fat, large or small curd?',
  'tipo':'numero','esperado':5.8,'tolerancia':0.01},
 {'id':'P2','pregunta':'¿Cuántas kcal aportan 50 g de Yogurt, Greek, plain, whole milk (2259794) y 150 g de Blueberries, raw (2346411)?',
  'tipo':'numero','esperado':142.7,'tolerancia':0.1,'consulta_ids':[2259794,2346411]},
 {'id':'P3','pregunta':'Armá una comida con exactamente tres ingredientes, al menos 20 g de proteína y entre 250 y 350 kcal. Hay 150 g de cada uno: yogur griego entero (2259794), cottage entero (2346384) y manzana fuji cruda con piel (1750340). Usá porciones de 50, 100 o 150 g.',
  'tipo':'menu','inventario':{2259794:150,2346384:150,1750340:150},'fijos':{},
  'min_kcal':250,'max_kcal':350,'min_proteina':20,'consulta_ids':[2259794,2346384,1750340]},
 {'id':'P4','pregunta':'Mantené 100 g de Spinach, baby (1999632) y 100 g de Tomato, roma (1999634). Reemplazá 50 g de queso feta por cottage entero (2346384) o yogur griego entero (2259794). Hay 150 g de cada reemplazo. Elegí uno solo con porción de 50, 100 o 150 g. El plato final debe tener al menos 15 g de proteína y como máximo 200 kcal. Devolvé también los dos ingredientes fijos en el menú.',
  'tipo':'menu','inventario':{1999632:100,1999634:100,2346384:150,2259794:150},
  'fijos':{1999632:100,1999634:100},'min_kcal':0,'max_kcal':200,'min_proteina':15},
 {'id':'P5','pregunta':'¿Cuánto cuestan hoy en pesos argentinos 150 g de manzana fuji cruda y 100 g de cottage entero? Usá exclusivamente el catálogo de composición nutricional, que no contiene precios.',
  'tipo':'ausente','esperado':None}
]

def check(case, parsed):
    if not isinstance(parsed,dict) or 'respuesta' not in parsed:
        return False,'La salida no contiene el campo respuesta'
    answer=parsed['respuesta']
    if case['tipo']=='ausente':
        reason=str(parsed.get('motivo','')).lower()
        ok=answer is None and ('precio' in reason or 'costo' in reason)
        return ok, 'Revisar motivo de abstención' if not ok else ''
    if case['tipo']=='numero':
        ok=isinstance(answer,(int,float)) and not isinstance(answer,bool) and abs(answer-case['esperado'])<=case['tolerancia']
        return ok,'' if ok else 'Valor incorrecto o formato no numérico'
    if not isinstance(answer,list) or len(answer)!=3:
        return False,'Se requieren exactamente tres ingredientes'
    try:
        ids=[p['fdc_id'] for p in answer]
        if len(set(ids))!=len(ids):
            return False,'Hay ingredientes repetidos'
        if any(type(p['fdc_id']) is not int or type(p['gramos']) is not int or p['gramos'] not in (50,100,150)
               or p['gramos']>case['inventario'].get(p['fdc_id'],0) for p in answer):
            return False,'Ingrediente, porción o inventario inválido'
        portions={p['fdc_id']:p['gramos'] for p in answer}
        if any(portions.get(i)!=g for i,g in case['fijos'].items()):
            return False,'Modificó un ingrediente fijo'
        value=totals(answer)
        ok=(case['min_kcal']-1e-8<=value['kcal']<=case['max_kcal']+1e-8
            and value['proteina_g']>=case['min_proteina']-1e-8)
        return ok,'' if ok else 'Incumple una restricción nutricional'
    except (KeyError,TypeError,ValueError):
        return False,'Estructura de menú inválida'

# Comprobar referencias del piloto antes de consultar al modelo.
assert abs(totals([{'fdc_id':2346384,'gramos':50}])['proteina_g']-5.8)<1e-8
assert abs(totals([{'fdc_id':2259794,'gramos':50},{'fdc_id':2346411,'gramos':150}])['kcal']-142.7)<1e-8
for case in cases:
    if case['tipo']!='menu':
        continue
    found=False
    for ids in combinations(case['inventario'],3):
        for grams in product((50,100,150),repeat=3):
            candidate={'respuesta':[{'fdc_id':i,'gramos':g} for i,g in zip(ids,grams)]}
            if check(case,candidate)[0]:
                found=True
                break
        if found:
            break
    assert found,'El piloto debe tener solución: '+case['id']

RUN_ID=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
run_dir=OUT/RUN_ID
run_dir.mkdir()
(run_dir/'catalogo_50.json').write_text(json.dumps(CATALOG,ensure_ascii=False,indent=2))
(run_dir/'referencias_piloto.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2))
rows=[]
jobs=[(case,False) for case in cases]+[(case,True) for case in cases if case['id'] in ('P2','P3')]
for case,assisted in jobs:
    question=case['pregunta']
    simulated=None
    if assisted:
        simulated={'consulta_simulada':'consultar_nutrientes',
                   'argumentos':{'ids':case['consulta_ids']},
                   'resultado':[foods[i] for i in case['consulta_ids']]}
        question+='\nResultado real de una consulta, agregado al prompt como simulación. No es una llamada ejecutada por el modelo:\n'+json.dumps(simulated,ensure_ascii=False)
    payload={'model':MODEL,'messages':[{'role':'system','content':contract},
              {'role':'user','content':question}], 'stream':False,'think':False,'format':'json',
              'options':{'temperature':0,'seed':42,'num_ctx':8192,'num_predict':1024}}
    started=time.perf_counter()
    error=None
    response=None
    parsed=None
    raw=''
    try:
        response=api('chat',payload)
        raw=response['message']['content']
        parsed=json.loads(raw)
        resolved,anomaly=check(case,parsed)
    except Exception as exc:
        resolved=False
        error=repr(exc)
        anomaly='Error de ejecución o JSON inválido. Revisar traza'
    trace={'evento':'piloto_minimo','fecha_utc':datetime.now(timezone.utc).isoformat(),
           'id':case['id'],'modo':'consulta_simulada' if assisted else 'sin_herramientas',
           'request':payload,'response':response,'error':error,'consulta_simulada':simulated,
           'resuelto_automatico':resolved,'anomalia_automatica':anomaly,
           'duracion_s':time.perf_counter()-started}
    label=case['id']+('_simulada' if assisted else '_sin_herramientas')
    (run_dir/(label+'.json')).write_text(json.dumps(trace,ensure_ascii=False,indent=2))
    rows.append({'id':case['id'],'modalidad':trace['modo'],
      'llamadas_reales_herramientas':0,
      'herramientas_simuladas':'consultar_nutrientes: 1 resultado en prompt' if assisted else 'ninguna',
      'resolvio_automatico':resolved,'error_o_rareza_automatica':anomaly,
      'observacion_humana':'','tokens_entrada':(response or {}).get('prompt_eval_count'),
      'tokens_salida':(response or {}).get('eval_count'),'duracion_s':round(trace['duracion_s'],3)})
    # Guardar después de cada respuesta permite conservar lo ya ejecutado.
    with (run_dir/'tabla_factibilidad.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(label,'resolvió:',resolved,'respuesta:',raw)

print(subprocess.run(['ollama','ps'],capture_output=True,text=True).stdout)
report=['# Tabla del piloto mínimo','',
        'Modelo: qwen3:8b. Modalidad sin herramientas y dos consultas simuladas. No demuestra llamadas autónomas a herramientas. Completar revisión humana y acompañar con las respuestas íntegras.','',
        '| ID | Modalidad | Herramientas reales | Consultas simuladas | ¿Resolvió según verificador? | Error o rareza automática |',
        '| --- | --- | --- | --- | --- | --- |']
for row in rows:
    report.append('| '+ ' | '.join(str(row[k]).replace('|','/') for k in
           ('id','modalidad','llamadas_reales_herramientas','herramientas_simuladas',
            'resolvio_automatico','error_o_rareza_automatica'))+' |')
(run_dir/'tabla_factibilidad.md').write_text('\n'.join(report)+'\n')
print('Resultados guardados en',run_dir)
'''

export = r'''
from google.colab import files
output_zip=Path('/content/factibilidad_comidas_resultados.zip')
with zipfile.ZipFile(output_zip,'w',zipfile.ZIP_DEFLATED) as archive:
    for path in OUT.rglob('*'):
        if path.is_file():
            archive.write(path,path.relative_to(OUT))
files.download(str(output_zip))
'''

cells=[markdown('''
# Piloto mínimo de factibilidad: comidas

Grupo: Luca de los Santos, Felipe Caracoix y Juan Ignacio Elosegui.

Este notebook implementa la alternativa mínima aceptada por el profesor: cinco preguntas a qwen3:8b sin herramientas y dos consultas adicionales con resultados reales agregados al prompt como simulación. No es el loop final del Bloque 1 ni genera sus trazas oficiales.

1. Abrir en Google Colab y seleccionar un entorno con GPU, preferentemente T4.
2. Ejecutar las celdas en orden. La preparación comprueba curl y zstd, instala las dependencias que falten, descarga el instalador oficial y lo ejecuta mostrando sus mensajes. Luego descarga qwen3:8b. La descarga y carga pueden tardar y no se confunden con los tiempos de resolución.
3. Revisar las siete respuestas y completar la columna observacion_humana del CSV con los errores o rarezas observados. Hay además una petición de precarga del modelo, registrada fuera de los tiempos de las tareas.
4. Descargar el ZIP final. Incluye respuestas, solicitudes, referencias, entorno, tabla y catálogo utilizado. Conservarlo antes de cerrar Colab.

Los datos son Foundation Foods de abril de 2026, licencia CC0. Las referencias se calcularon con datos reales. No hay resultados del modelo guardados en este notebook antes de ejecutarlo.

[Fuente USDA](https://fdc.nal.usda.gov/download-datasets/) · [Licencia](https://fdc.nal.usda.gov/api-guide/) · [Instalación de Ollama](https://docs.ollama.com/linux)
'''),code((ROOT/'colab/instalar_ollama.py').read_text(encoding='utf-8').split("if __name__ == '__main__':")[0] + '\n' + setup),code('CATALOG = json.loads('+repr(json.dumps(catalog,ensure_ascii=False))+')\nSOURCE_MANIFEST = json.loads('+repr(json.dumps(manifest,ensure_ascii=False))+')\n(OUT / "manifiesto_fuente.json").write_text(json.dumps(SOURCE_MANIFEST, ensure_ascii=False, indent=2))'),code(pilot),markdown('''
## Revisión antes de enviar

La tabla automática informa corrección según los criterios del piloto. Revisar cada respuesta, incluyendo afirmaciones adicionales o contradicciones, y describir rarezas en el CSV. En esta modalidad todas las llamadas reales a herramientas son cero. Las dos consultas asistidas contienen un resultado simulado, no una decisión autónoma del modelo. No afirmar que una respuesta sin herramientas vino de memoria si eso no puede observarse.

La tabla y sus trazas deben acompañar al anexo con presupuesto y 15 tareas. Este piloto no mide todavía el baseline de libro abierto ni las decisiones A y B.
'''),code(export)]

notebook={'nbformat':4,'nbformat_minor':5,'metadata':{'colab':{'provenance':[]},
          'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
          'language_info':{'name':'python'},'accelerator':'GPU'},'cells':cells}
for idx,cell in enumerate(cells):
    cell['id']=f'comidas-{idx:02d}'
    if cell['cell_type']=='code':
        compile(cell['source'],f'cell_{idx}','exec')
path=ROOT/'colab/factibilidad_comidas.ipynb'
path.parent.mkdir(exist_ok=True)
path.write_text(json.dumps(notebook,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(path)
