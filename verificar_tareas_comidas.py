"""Verificación independiente de las 15 tareas congeladas de comidas.

Recalcula cada referencia desde `datos/catalogo_50.json`, sin usar `preparar_anexo.py` ni el código del
agente. Las restricciones de cada tarea se transcriben a mano desde el texto de la pregunta, así que el
script también comprueba que la pregunta y los campos estructurados del congelado digan lo mismo.
Al final confirma que el evaluador acepta cada referencia.

    uv run verificar_tareas_comidas.py
"""
import json
from decimal import Decimal
from itertools import combinations, product
from pathlib import Path

from tareas_comidas import puntuar

RAIZ = Path(__file__).resolve().parent
CATALOGO = {a["fdc_id"]: a for a in json.loads((RAIZ / "datos/catalogo_50.json").read_text(encoding="utf-8"))}
CONGELADO = json.loads((RAIZ / "tareas/congelado.json").read_text(encoding="utf-8"))

YOGUR, MANZANA, COTTAGE, QUESO_CREMA = 2259794, 1750339, 2346384, 2346385
MANI, ALMENDRAS, NUECES, FRUTILLAS, TOMATE = 2262072, 2346393, 2346394, 2346409, 1999634
PORCIONES = (50, 100, 150)


def d(valor):
    return Decimal(str(valor))


def total(porciones, campo):
    return sum(d(CATALOGO[i][campo]) * g / 100 for i, g in porciones.items())


def kcal(porciones):
    return total(porciones, "kcal_100g")


def proteina(porciones):
    return total(porciones, "proteina_g_100g")


def menus(inventario, cantidad, fijos=None):
    """Todos los menús de `cantidad` alimentos distintos, con porciones permitidas por el inventario."""
    fijos = fijos or {}
    libres = [i for i in inventario if i not in fijos]
    for ids in combinations(libres, cantidad - len(fijos)):
        opciones = [[g for g in PORCIONES if g <= inventario[i]] for i in ids]
        for gramos in product(*opciones):
            yield fijos | dict(zip(ids, gramos))


def cumple(m, kcal_min=None, kcal_max=None, prot_min=None):
    return ((kcal_min is None or kcal(m) >= kcal_min) and (kcal_max is None or kcal(m) <= kcal_max)
            and (prot_min is None or proteina(m) >= prot_min))


def menu_de(referencia):
    return {int(x.split(":")[0]): int(x.split(":")[1]) for x in referencia}


# Restricciones transcriptas del texto de cada pregunta (redacción 0; las otras dos dicen lo mismo).
MENUS = {
    "com-008": dict(inventario={MANZANA: 100, COTTAGE: 150, YOGUR: 150}, cantidad=2,
                    fijos={MANZANA: 100}, prot_min=15, kcal_max=250),
    "com-009": dict(inventario={YOGUR: 150, MANI: 50, FRUTILLAS: 150}, cantidad=3,
                    prot_min=20, kcal_min=450, kcal_max=550),
    "com-010": dict(inventario={YOGUR: 50, FRUTILLAS: 150}, cantidad=None, prot_min=25),
    "com-013": dict(inventario={i: 150 for i in CATALOGO}, cantidad=3,
                    kcal_min=350, kcal_max=450, prot_min=25),
    "com-014": dict(inventario={i: 150 for i in CATALOGO
                                if i not in {2346393, 2346394, 2346395, 2262072, 2262073, 2262074, 2262075}},
                    cantidad=3, fijos={FRUTILLAS: 100}, prot_min=25, kcal_min=300, kcal_max=400),
    "com-015": dict(inventario={YOGUR: 150, COTTAGE: 150, TOMATE: 150, FRUTILLAS: 150}, cantidad=3,
                    prot_min=25, minimizar=True),
}


def numericas():
    """Valor esperado de las tareas de número y de texto, calculado desde el catálogo."""
    def por100kcal(i):
        return d(CATALOGO[i]["proteina_g_100g"]) / d(CATALOGO[i]["kcal_100g"]) * 100
    a = {YOGUR: 150, FRUTILLAS: 100}
    b = {COTTAGE: 100, MANZANA: 100}
    return {
        "com-001": proteina({YOGUR: 150}),
        "com-002": kcal({MANI: 50}),
        "com-003": str(min((ALMENDRAS, NUECES), key=lambda i: kcal({i: 50}))),
        "com-006": proteina({YOGUR: 100, MANZANA: 150}),
        "com-007": "A" if proteina(a) > proteina(b) else "B",
        "com-011": str(max((YOGUR, COTTAGE, QUESO_CREMA), key=por100kcal)),
    }


def revisar():
    tareas = {t["id"]: t for t in CONGELADO["tareas"] if t["formulacion"] == 0}
    problemas, filas = [], []
    esperadas = numericas()
    for tid, valor in esperadas.items():
        ref = tareas[tid]["respuesta"]
        ok = (abs(d(ref) - valor) <= d(tareas[tid]["tolerancia"])) if isinstance(valor, Decimal) else ref == valor
        filas.append((tid, f"recalculado {valor:.4f}" if isinstance(valor, Decimal) else f"recalculado {valor}",
                      f"congelado {ref}", ok))
    for tid in ("com-004", "com-005", "com-012"):
        ok = tareas[tid]["respuesta"] is None and not tareas[tid]["respondible"]
        filas.append((tid, "no respondible", f"congelado {tareas[tid]['respuesta']}", ok))
    for tid, r in MENUS.items():
        t = tareas[tid]
        cantidades = [r["cantidad"]] if r["cantidad"] else range(1, len(r["inventario"]) + 1)
        validos = [m for c in cantidades for m in menus(r["inventario"], c, r.get("fijos"))
                   if cumple(m, r.get("kcal_min"), r.get("kcal_max"), r.get("prot_min"))]
        if tid == "com-010":
            ok = not validos and t["respuesta"] == "no_existe_combinacion"
            filas.append((tid, f"{len(validos)} menús válidos", "congelado no_existe_combinacion", ok))
            continue
        ref = menu_de(t["respuesta"])
        ref_valido = any(m == ref for m in validos)
        detalle = f"{len(validos)} menús válidos, referencia {'válida' if ref_valido else 'INVÁLIDA'}"
        ok = ref_valido and len(validos) == t["soluciones_validas"]
        if r.get("minimizar"):
            minimo = min(kcal(m) for m in validos)
            ok = ok and kcal(ref) == minimo
            detalle += f", mínimo {minimo} kcal, referencia {kcal(ref)} kcal"
        filas.append((tid, detalle, f"congelado {t['soluciones_validas']} soluciones", ok))
        if set(map(str, r["inventario"])) != set(t["inventario"]):
            problemas.append(f"{tid}: el inventario del congelado no coincide con el de la pregunta")
    # El evaluador tiene que aceptar cada referencia de cada redacción.
    for t in CONGELADO["tareas"]:
        if t["tipo"] == "lista":
            respuesta = [{"fdc_id": i, "gramos": g} for i, g in menu_de(t["respuesta"]).items()]
        else:
            respuesta = t["respuesta"]
        if t["respondible"]:
            ok, motivo = puntuar(t, CATALOGO, "respondida", respuesta, "referencia")
        else:
            ok, motivo = True, "no respondible"
        if not ok:
            problemas.append(f"{t['id']}-f{t['formulacion']}: el evaluador rechaza la referencia ({motivo})")
    return filas, problemas


def main():
    filas, problemas = revisar()
    for tid, calculo, congelado, ok in sorted(filas):
        print(f"{tid}  {'OK   ' if ok else 'FALLA'}  {calculo} | {congelado}")
    malas = [f for f in filas if not f[3]]
    print(f"\n{len(filas) - len(malas)} de {len(filas)} referencias coinciden con el recálculo independiente.")
    print("El evaluador acepta las 45 referencias." if not problemas else "\n".join(problemas))
    raise SystemExit(1 if malas or problemas else 0)


if __name__ == "__main__":
    main()
