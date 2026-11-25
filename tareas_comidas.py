"""Bancos de desarrollo y prueba con referencias independientes del agente."""
from decimal import Decimal
from pathlib import Path
import json
import math
import re

from comidas import RAIZ
from preparar_anexo import solve, totals

BORRADOR = RAIZ / "tareas/comidas_borrador.json"
PARAFRASIS = RAIZ / "tareas/parafrasis_comidas.json"


def leer(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def preparar(tarea, catalogo):
    tarea = dict(tarea)
    if tarea.get("catalogo_entero"):
        original = tarea.get("inventario", {})
        excluidos = {2346393, 2346394, 2346395, 2262072, 2262073, 2262074, 2262075} if tarea["id"] == "com-014" else set()
        tarea["inventario"] = {str(i): original.get(str(i), 150) for i in catalogo if i not in excluidos}
        tarea["catalogo_entero"] = True
    return tarea


def piloto():
    path = (RAIZ / "resultados/piloto_2026-11-18/originales/20261118T162831Z/referencias_piloto.json")
    cases = []
    for raw in leer(path):
        case = {"id": raw["id"], "dificultad": "desarrollo", "pregunta": raw["pregunta"],
                "respondible": raw["tipo"] != "ausente", "tipo": "numero", "respuesta": raw.get("esperado"),
                "tolerancia": raw.get("tolerancia", 0)}
        if raw["tipo"] == "menu":
            case.update(tipo="lista", inventario=raw["inventario"],
                        restricciones={"min": {"proteina_g": raw["min_proteina"], "kcal": raw["min_kcal"]},
                                       "max": {"kcal": raw["max_kcal"]}},
                        opciones_solver={"minimum_items": 3, "fixed": raw["fijos"]})
        cases.append(case)
    return cases


def diagnostico():
    cases = piloto()[:2]
    cases.extend([
        {"id": "D3", "pregunta": "Con todo el catálogo, armá exactamente tres porciones que sumen entre "
         "280 y 420 kcal y al menos 18 g de proteína. Disponés de 150 g por alimento.",
         "tipo": "lista", "respondible": True, "restricciones": {"min": {"proteina_g": 18, "kcal": 280},
         "max": {"kcal": 420}}, "opciones_solver": {"minimum_items": 3}, "catalogo_entero": True},
        {"id": "D4", "pregunta": "Con todo el catálogo, elegí exactamente tres alimentos distintos "
         "para un total de al menos 22 g de proteína en un máximo de 400 kcal. Mantené 50 g de tomate roma "
         "(1999634). El máximo disponible es 150 g por alimento.",
         "tipo": "lista", "respondible": True, "restricciones": {"min": {"proteina_g": 22}, "max": {"kcal": 400}},
         "opciones_solver": {"minimum_items": 3, "fixed": {"1999634": 50}},
         "inventario": {"1999634": 50}, "catalogo_entero": True},
        {"id": "D5", "pregunta": "¿Cuántos gramos de proteína hay en 100 g de un plato ya servido si "
         "solo sé que contiene yogur y manzana, pero desconozco la proporción? Usá el catálogo.",
         "tipo": "numero", "respuesta": None, "respondible": False},
    ])
    for i, case in enumerate(cases, 1):
        case.update(id=f"D{i}", dificultad="desarrollo")
    return cases


def d(value):
    return Decimal(str(value))


def evaluar_menu(tarea, catalogo, respuesta):
    """Chequeo independiente por inventario y sumas exactas, sin importar las herramientas."""
    opciones = tarea.get("opciones_solver", {})
    if not isinstance(respuesta, list) or not opciones.get("minimum_items", 1) <= len(respuesta) <= opciones.get("maximum_items", 3):
        return False, "estructura_menu", None
    inventory = {int(i): g for i, g in tarea["inventario"].items()}
    portions = {}
    for p in respuesta:
        if not isinstance(p, dict) or set(p) != {"fdc_id", "gramos"}:
            return False, "estructura_menu", None
        i, g = p["fdc_id"], p["gramos"]
        if type(i) is not int or type(g) is not int or i in portions or i not in catalogo or g not in (50, 100, 150) or g > inventory.get(i, 0):
            return False, "restriccion_inventario", None
        portions[i] = g
    if any(portions.get(int(i)) != g for i, g in opciones.get("fixed", {}).items()):
        return False, "restriccion_fijos", None
    totals = {}
    for k, field in (("kcal", "kcal_100g"), ("proteina_g", "proteina_g_100g")):
        values = [(catalogo[i].get(field), g) for i, g in portions.items()]
        totals[k] = None if any(v is None for v, _ in values) else sum(d(v) * g / 100 for v, g in values)
    for k, v in tarea["restricciones"].get("min", {}).items():
        if totals[k] is None or totals[k] < d(v):
            return False, "restriccion_nutrientes", totals
    for k, v in tarea["restricciones"].get("max", {}).items():
        if totals[k] is None or totals[k] > d(v):
            return False, "restriccion_nutrientes", totals
    if opciones.get("minimize") and totals["kcal"] != energia_optima(tarea, catalogo):
        return False, "no_optimo", totals
    return True, "acierto", totals


def energia_optima(tarea, catalogo):
    """Comprueba el mínimo del inventario específico sin consultar al agente."""
    inventory = {int(i): g for i, g in tarea["inventario"].items()}
    opciones = tarea["opciones_solver"] | {
        "fixed": {int(i): g for i, g in tarea["opciones_solver"].get("fixed", {}).items()}
    }
    menu, _ = solve(catalogo, inventory, tarea["restricciones"], **opciones)
    return totals(catalogo, menu)["kcal"] if menu is not None else None


MOTIVOS = {
    "com-004": ("precio", "costo", "valor monetario"),
    "com-005": ("lote", "marca", "ejemplosur"),
    "com-012": ("aceite", "retención", "absorb"),
    "D5": ("proporci", "cantidades", "gramos"),
    "P5": ("precio", "costo"),
}
FALTA = re.compile(
    r"\b(?:falta\w*|desconoc\w*|carec\w*|ausen\w*|sin|insuficiente\w*|"
    r"no\s+(?:\w+\s+){0,3}(?:hay|figur\w*|tien\w*|está\w*|"
    r"sab\w*|inclu\w*|contien\w*|const\w*|disp\w*|inform\w*|pued\w*|pod\w*|"
    r"cuent\w*|exis\w*|registr\w*|apare\w*|indic\w*|especific\w*))\b",
    re.IGNORECASE,
)


def puntuar(tarea, catalogo, estado, respuesta, motivo):
    if estado not in ("respondida", "negada"):
        return False, estado
    if estado == "negada":
        if tarea["respondible"]:
            return False, "abstencion_injustificada"
        return ((True, "abstencion_correcta") if respuesta is None and isinstance(motivo, str)
                and FALTA.search(motivo)
                and any(w in motivo.casefold() for w in MOTIVOS.get(tarea["id"], ()))
                else (False, "motivo_insuficiente"))
    if not tarea["respondible"]:
        return False, "afirmacion_sin_datos"
    if tarea["tipo"] == "lista":
        ok, reason, _ = evaluar_menu(tarea, catalogo, respuesta)
        return ok, reason
    if tarea["tipo"] == "numero":
        ok = (type(respuesta) in (int, float) and (type(respuesta) is int or math.isfinite(respuesta))
              and abs(d(tarea["respuesta"]) - d(respuesta)) <= d(tarea["tolerancia"]))
    else:
        ok = isinstance(respuesta, str) and respuesta.strip().casefold() == tarea["respuesta"].casefold()
    return ok, "acierto" if ok else "respuesta_incorrecta"
