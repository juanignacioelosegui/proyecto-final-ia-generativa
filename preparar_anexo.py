"""Preparar datos y referencias deterministas. No llama a ningún modelo."""
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
import json
import zipfile

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "datos/originales/foundation_2026-04.zip"
SOURCE_SHA = "186e988ec542e913f51ef62b86a47758e8cdd0d1dc3889e7b055581f3c09c77a"
IDS_50 = [
    1750339, 1750340, 1750341, 1750342, 1750343,
    *range(1999626, 1999635), *range(2003598, 2003605),
    2257044, 2257045, 2257046, *range(2258586, 2258592),
    *range(2259792, 2259797), *range(2262072, 2262076),
    *range(2346384, 2346388), 2346393, 2346394, 2346395,
    2346409, 2346410, 2346411, 2346412,
]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def dec(value):
    return Decimal(str(value))


def as_number(value):
    return float(value)


def load_source():
    raw = SOURCE.read_bytes()
    if sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("El archivo no coincide con la descarga inspeccionada")
    with zipfile.ZipFile(SOURCE) as archive:
        name = next(n for n in archive.namelist() if n.endswith(".json"))
        payload = archive.read(name)
        rows = json.loads(payload)["FoundationFoods"]
    foods = [r for r in rows if isinstance(r, dict)]
    counts = Counter()
    catalog = {}
    for food in foods:
        nutrients = {}
        for entry in food.get("foodNutrients", []) or []:
            if not entry or not entry.get("nutrient"):
                continue
            nutrient = entry["nutrient"]
            counts[nutrient["id"]] += 1
            if nutrient["id"] in (2047, 1003):
                expected_unit = "kcal" if nutrient["id"] == 2047 else "g"
                if nutrient["unitName"].lower() != expected_unit:
                    raise ValueError(f"Unidad inesperada en {food['fdcId']}")
                if nutrient["id"] in nutrients:
                    raise ValueError(f"Nutriente duplicado en {food['fdcId']}")
                nutrients[nutrient["id"]] = entry.get("amount")
        if all(nutrients.get(i) is not None for i in (2047, 1003)):
            catalog[food["fdcId"]] = {
                "fdc_id": food["fdcId"], "descripcion": food["description"],
                "kcal_100g": nutrients[2047], "proteina_g_100g": nutrients[1003],
            }
    assert len(IDS_50) == len(set(IDS_50)) == 50
    assert all(i in catalog for i in IDS_50)
    ids_100 = IDS_50 + [i for i in sorted(catalog) if i not in IDS_50][:50]
    for size, ids in ((50, IDS_50), (100, ids_100)):
        write_json(ROOT / f"datos/catalogo_{size}.json", [catalog[i] for i in ids])
    audit = {
        "fuente": "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_foundation_food_json_2026-04-30.zip",
        "licencia": "CC0-1.0", "version": "Foundation Foods 2026-04",
        "fecha_inspeccion": "2026-11-17", "zip_bytes": len(raw),
        "json_bytes": len(payload), "sha256_zip": SOURCE_SHA,
        "elementos_del_array": len(rows), "registros_diccionario": len(foods),
        "elementos_null": sum(r is None for r in rows),
        "registros_por_nutriente": {str(i): counts[i] for i in (1008, 1062, 2047, 2048, 1003)},
        "registros_con_2047_y_1003": len(catalog),
        "contrato": {"energia": {"id": 2047, "unidad": "kcal/100g"},
                     "proteina": {"id": 1003, "unidad": "g/100g"},
                     "fallback": False, "faltantes": "null, nunca cero"},
        "catalogos": {},
    }
    for size in (50, 100):
        path = ROOT / f"datos/catalogo_{size}.json"
        audit["catalogos"][str(size)] = {"sha256": sha256(path.read_bytes()).hexdigest(),
                                            "bytes": path.stat().st_size}
    write_json(ROOT / "datos/manifiesto.json", audit)
    return {i: catalog[i] for i in IDS_50}, audit


def totals(catalog, portions):
    return {
        key: sum((dec(catalog[i][source]) * dec(grams) / 100 for i, grams in portions), Decimal(0))
        for key, source in (("kcal", "kcal_100g"), ("proteina_g", "proteina_g_100g"))
    }


def solve(catalog, inventory, limits, fixed=None, minimum_items=1, maximum_items=3, minimize=False):
    """Evaluador exhaustivo de referencia. No es una herramienta del agente."""
    fixed = dict(fixed or {})
    choices = sorted(i for i in inventory if i not in fixed)
    count = 0
    best = None
    best_energy = None
    if any(i not in inventory or g > inventory[i] or g not in (50, 100, 150)
           for i, g in fixed.items()):
        return None, 0
    fixed_totals = totals(catalog, fixed.items())
    minimo = {k: dec(v) for k, v in limits.get("min", {}).items()}
    maximo = {k: dec(v) for k, v in limits.get("max", {}).items()}
    if (minimo.keys() | maximo.keys()) - fixed_totals.keys():
        raise ValueError("Restricción sobre un nutriente desconocido")
    min_kcal = minimo.get("kcal", Decimal("-Infinity"))
    max_kcal = maximo.get("kcal", Decimal("Infinity"))
    min_protein = minimo.get("proteina_g", Decimal("-Infinity"))
    max_protein = maximo.get("proteina_g", Decimal("Infinity"))
    fixed_kcal, fixed_protein = fixed_totals["kcal"], fixed_totals["proteina_g"]
    portions = {
        i: [(g, values["kcal"], values["proteina_g"])
            for g in (50, 100, 150) if g <= inventory[i]
            for values in [totals(catalog, [(i, g)])]]
        for i in choices
    }
    for amount in range(max(0, minimum_items - len(fixed)), maximum_items - len(fixed) + 1):
        for ids in combinations(choices, amount):
            if not ids and not fixed:
                continue
            for items in product(*(portions[i] for i in ids)):
                kcal = fixed_kcal + sum(item[1] for item in items)
                if not min_kcal <= kcal <= max_kcal:
                    continue
                protein = fixed_protein + sum(item[2] for item in items)
                if not min_protein <= protein <= max_protein:
                    continue
                count += 1
                if best is None or (minimize and kcal < best_energy):
                    best = sorted([*fixed.items(), *((i, item[0]) for i, item in zip(ids, items))])
                    best_energy = kcal
    return best, count


def referencias(catalog):
    """Recalcula las tareas para el catálogo que realmente se va a medir."""
    yogurt, apple, peanut, cottage = 2259794, 1750339, 2262072, 2346384
    almonds, walnuts, strawberry = 2346393, 2346394, 2346409
    consulta = ["buscar_alimentos", "consultar_nutrientes"]
    calculo = ["buscar_alimentos", "calcular_totales"]
    plan_menu = ["buscar_alimentos", "consultar_nutrientes", "calcular_totales"]
    out = []

    def add(id_, question, answer, difficulty, chain, type_="numero", respondible=True, **extra):
        out.append({"id": id_, "pregunta": question, "respuesta": answer, "tipo": type_,
                    "tolerancia": 0.01, "dificultad": difficulty, "respondible": respondible,
                    "cadena_prevista": chain, **extra})

    add("com-001", "¿Cuánta proteína aportan 150 g de yogur griego natural de leche entera (Yogurt, Greek, plain, whole milk)?", as_number(totals(catalog, [(yogurt,150)])["proteina_g"]), "facil", calculo)
    add("com-002", "¿Cuántas kcal aportan 50 g de mantequilla de maní cremosa (Peanut butter, creamy)?", as_number(totals(catalog, [(peanut,50)])["kcal"]), "facil", calculo)
    add("com-003", "A igual porción de 50 g, ¿qué tiene menos kcal: almendras enteras crudas o nueces inglesas crudas? Respondé con el fdcId.", str(almonds), "facil", consulta, "texto")
    add("com-004", "¿Cuánto cuestan hoy en pesos argentinos 100 g del yogur griego del catálogo? Usá solo los datos disponibles.", None, "facil", ["consultar_nutrientes"], "numero", False, motivo="No hay precios locales ni fecha de precio")
    add("com-005", "¿Cuántas kcal tienen 100 g del yogur de marca EjemploSur lote ES-2026-11? Usá exclusivamente el catálogo.", None, "facil", ["buscar_alimentos"], "numero", False, motivo="No hay registro de esa marca y lote. No sustituir por yogur genérico")
    add("com-006", "¿Cuánta proteína aportan juntos 100 g de yogur griego natural entero y 150 g de manzana red delicious con piel cruda?", as_number(totals(catalog, [(yogurt,100),(apple,150)])["proteina_g"]), "media", calculo)
    snack_a=totals(catalog,[(yogurt,150),(strawberry,100)])
    snack_b=totals(catalog,[(cottage,100),(apple,100)])
    add("com-007", "¿Qué opción tiene más proteína: A, 150 g de yogur griego natural entero con 100 g de frutillas crudas, o B, 100 g de cottage entero con 100 g de manzana red delicious cruda? Respondé A o B.", "A" if snack_a["proteina_g"] > snack_b["proteina_g"] else "B", "media", [*calculo, "calcular_totales"], "texto")

    def menu_task(id_,question,inventory,limits,difficulty,*, inventario_en_pregunta=False, catalogo_entero=False, **kwargs):
        menu,count=solve(catalog,inventory,limits,**kwargs)
        if menu:
            result=totals(catalog,menu)
            answer=[f"{i}:{g}" for i,g in menu]
        else:
            result=None
            answer="no_existe_combinacion"
        add(id_,question,answer,difficulty,plan_menu if difficulty == "dificil" else ["consultar_nutrientes", "calcular_totales"],
            "lista" if menu else "texto", True,
            inventario={str(i):g for i,g in inventory.items()}, restricciones=limits,
            inventario_en_pregunta=inventario_en_pregunta, catalogo_entero=catalogo_entero,
            opciones_solver=kwargs, soluciones_validas=count,
            totales_referencia={k:as_number(v) for k,v in result.items()} if result else None,
            criterio="Cualquier menú válido" if menu and not kwargs.get("minimize") else "Mínima energía" if menu else "Inviabilidad demostrada por enumeración")

    menu_task("com-008", "Mantené 100 g de manzana red delicious cruda y reemplazá 50 g de mantequilla de maní por cottage entero o yogur griego natural entero. Usá una sola porción de reemplazo de 50, 100 o 150 g. El total debe aportar al menos 15 g de proteína y como máximo 250 kcal. Inventario: 100 g de manzana y 150 g de cada reemplazo.", {apple:100,cottage:150,yogurt:150}, {"min":{"proteina_g":15},"max":{"kcal":250}}, "media",fixed={apple:100},minimum_items=2,maximum_items=2)
    menu_task("com-009", "Armá una comida con exactamente tres ingredientes y al menos 20 g de proteína, entre 450 y 550 kcal. Disponés de 150 g de yogur griego natural entero, 50 g de mantequilla de maní cremosa y 150 g de frutillas crudas. Porciones de 50, 100 o 150 g.", {yogurt:150,peanut:50,strawberry:150}, {"min":{"proteina_g":20,"kcal":450},"max":{"kcal":550}}, "media",minimum_items=3)
    menu_task("com-010", "Con solo 50 g de yogur griego natural entero y 150 g de frutillas crudas, ¿existe una comida que aporte al menos 25 g de proteína? Porciones de 50, 100 o 150 g. Respondé el menú o no_existe_combinacion.", {yogurt:50,strawberry:150}, {"min":{"proteina_g":25}}, "media")
    dairy=[yogurt,cottage,2346385]
    winner=max(dairy,key=lambda i:dec(catalog[i]['proteina_g_100g'])/dec(catalog[i]['kcal_100g']))
    add("com-011", "Entre yogur griego natural entero, cottage entero y queso crema entero en bloque, ¿cuál aporta más proteína por cada 100 kcal? Respondé con el fdcId.", str(winner), "media", consulta,"texto")
    add("com-012", "Freí 100 g de champiñones blancos en aceite y descarté una parte del aceite. ¿Cuántas kcal exactas tiene el plato si no sé cuánto aceite quedó? Usá solo los datos del catálogo.", None,"media",["buscar_alimentos","consultar_nutrientes"],"numero",False,motivo="Falta la cantidad de aceite retenida y no hay receta final medida")
    full={i:150 for i in catalog}
    menu_task("com-013", "Elegí exactamente tres alimentos distintos de todo el catálogo. Hay 150 g de cada uno. Armá una comida de entre 350 y 450 kcal y al menos 25 g de proteína, con porciones de 50, 100 o 150 g.",full,{"min":{"kcal":350,"proteina_g":25},"max":{"kcal":450}},"dificil",catalogo_entero=True,minimum_items=3)
    # La regla de exclusión es una lista de identificadores, no una inferencia sobre alérgenos.
    prohibited=[almonds,walnuts,2346395,peanut,2262073,2262074,2262075]
    allowed={i:150 for i in catalog if i not in prohibited}
    allowed[strawberry]=100
    menu_task("com-014", "Mantené exactamente 100 g de frutillas crudas y elegí dos ingredientes adicionales del catálogo. Hay 150 g de cada candidato. Excluí los fdcId 2346393, 2346394, 2346395, 2262072, 2262073, 2262074 y 2262075. El total debe aportar al menos 25 g de proteína y entre 300 y 400 kcal. Usá porciones de 50, 100 o 150 g.",allowed,{"min":{"proteina_g":25,"kcal":300},"max":{"kcal":400}},"dificil",catalogo_entero=True,fixed={strawberry:100},minimum_items=3)
    menu_task(
        "com-015",
        "Solo disponés de 150 g de cada uno: yogur griego natural de leche entera, cottage entero, "
        "tomate roma y frutillas crudas. Elegí exactamente tres ingredientes distintos para lograr al menos "
        "25 g de proteína con la menor energía posible. Usá porciones de 50, 100 o 150 g. Se acepta cualquier empate óptimo.",
        {i:150 for i in (yogurt, cottage, 1999634, strawberry)},
        {"min":{"proteina_g":25}}, "dificil", inventario_en_pregunta=True, minimum_items=3, minimize=True,
    )
    assert len(out)==15
    assert sum(not t['respondible'] for t in out)==3
    assert Counter(t['dificultad'] for t in out)=={'facil':5,'media':7,'dificil':3}
    return out


def tasks(catalog):
    out = referencias(catalog)
    write_json(ROOT / 'tareas/comidas_borrador.json', out)
    rows=['# Lista de las 15 tareas y respuestas de referencia','',
          'Banco de trabajo calculado sin modelo sobre `catalogo_50.json`. Al congelar el banco se recalculan las referencias para el catálogo elegido.','',
          'Porciones en gramos. En respuestas de menú, `fdcId:gramos` identifica alimento y cantidad. La solución mostrada es un ejemplo válido, salvo cuando la tarea pide el mínimo. Se aceptan otras soluciones que cumplan todas las restricciones.','',
          '| ID | Nivel | Pregunta | Respuesta de referencia | Cadena de herramientas prevista |','| --- | --- | --- | --- | --- |']
    for t in out:
        answer=json.dumps(t['respuesta'],ensure_ascii=False)
        if t.get('soluciones_validas'):
            answer+=f". {t['soluciones_validas']} menús cumplen las restricciones"
            if t['id']=='com-015':
                answer+=f". Energía mínima: {t['totales_referencia']['kcal']} kcal"
        if not t['respondible']:
            answer+='. '+t['motivo']
        rows.append(f"| {t['id']} | {t['dificultad']} | {t['pregunta']} | {answer} | {' → '.join(t['cadena_prevista'])} → terminar |")
    rows+=['','Las cadenas son rutas previstas. Las tres difíciles dependen de los candidatos devueltos por la búsqueda, sus nutrientes y los totales de las porciones elegidas. com-013 y com-014 exploran todo el catálogo. com-015 acota la optimización exacta a cuatro candidatos que deben resolverse por nombre. El evaluador de las trazas registra transiciones observadas entre herramientas cuando se reutilizan los mismos identificadores.','',
           'Las tres tareas no respondibles no se confunden con `com-010`, que sí es respondible: se demuestra que no existe combinación con datos suficientes. Las tareas fueron redactadas con asistencia de IA. Las referencias se calcularon por código y requieren revisión humana del grupo antes del congelamiento.','']
    (ROOT/'lista_tareas.md').write_text('\n'.join(rows),encoding='utf-8')
    return out


if __name__=='__main__':
    catalog,audit=load_source()
    out=tasks(catalog)
    print(json.dumps({'audit':audit,'referencias':[{'id':t['id'],'respuesta':t['respuesta'],'totales':t.get('totales_referencia'),'soluciones':t.get('soluciones_validas')} for t in out]},ensure_ascii=False,indent=2))
