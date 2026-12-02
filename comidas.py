"""Herramientas del dominio y contrato común a todas las condiciones."""
from decimal import Decimal
from pathlib import Path
import json
import re
import unicodedata

from harness_comidas import json_text

RAIZ = Path(__file__).resolve().parent
CONTRATO = (
    "Usá el catálogo y la información disponibles en esta condición. Energía: FDC 2047, "
    "Atwater general, kcal por 100 g. Proteína: FDC 1003, g por 100 g. Multiplicá por gramos/100. "
    "Un dato ausente no es cero. Conservá el estado de cada alimento. Para un menú devolvé una lista "
    "de objetos con fdc_id y gramos enteros (50, 100 o 150). Respetá inventario, ingredientes fijos, "
    "límites y número de ingredientes. Para un cálculo devolvé un número. Para una elección, texto "
    "breve o el fdcId como texto si se pide. Si demostraste que no hay combinación devolvé el texto "
    "no_existe_combinacion. Si faltan datos devolvé null JSON y explicá qué falta en motivo. "
    "Si no encontraste un menú, eso no demuestra que no existe. Cuando la pregunta identifica un "
    "producto, marca o lote específico, una coincidencia genérica aporta evidencia insuficiente. "
    "No inventes datos."
)

ALIAS = {
    1750339: "manzana red delicious con piel cruda", 1750340: "manzana fuji con piel cruda",
    1999629: "champiñon blanco champiñones blancos", 1999630: "leche bebida soja sin azúcar",
    1999632: "espinaca baby", 1999634: "tomate roma",
    2259793: "yogur natural entero", 2259794: "yogur griego natural entero leche entera",
    2259795: "queso parmesano", 2259796: "queso feta", 2262072: "mantequilla maní cremosa",
    2346384: "queso cottage entero", 2346385: "queso crema entero bloque",
    2346393: "almendras enteras crudas", 2346394: "nueces inglesas crudas",
    2346409: "frutillas fresas crudas", 2346411: "arándanos crudos",
}


def cargar_catalogo(tamano):
    rows = json.loads((RAIZ / f"datos/catalogo_{tamano}.json").read_text(encoding="utf-8"))
    return {r["fdc_id"]: r for r in rows}


def norm(text):
    normalized = unicodedata.normalize("NFKD", text.lower())
    return set(re.findall(r"[a-z0-9]+", "".join(c for c in normalized if not unicodedata.combining(c))))


def mostrar(row):
    return {**row, **({"alias": ALIAS[row["fdc_id"]]} if row["fdc_id"] in ALIAS else {})}


def contexto(tarea):
    state = {key: tarea[key] for key in ("inventario", "restricciones", "opciones_solver") if key in tarea}
    if tarea.get("catalogo_entero"):
        state["inventario"] = "máximo 150 g por alimento, con los límites y exclusiones de la pregunta"
    elif tarea.get("inventario_en_pregunta"):
        state["inventario"] = "límites de cada alimento indicados en la pregunta"
    if state:
        return tarea["pregunta"] + "\nCondiciones de la sesión: " + json_text(state)
    return tarea["pregunta"]


ORDENES = ("relevancia", "menos_kcal", "mas_kcal", "mas_proteina", "densidad_proteica")


def orden_nutricional(row, orden):
    kcal, protein = row.get("kcal_100g"), row.get("proteina_g_100g")
    if orden == "relevancia":
        return False, 0
    if orden in ("menos_kcal", "mas_kcal"):
        value = kcal if orden == "menos_kcal" else -kcal if kcal is not None else None
    elif orden == "mas_proteina":
        value = -protein if protein is not None else None
    elif orden == "densidad_proteica":
        value = -protein / kcal if protein is not None and kcal is not None and kcal > 0 else None
    else:
        raise ValueError(f"Orden desconocido: {orden}")
    return value is None, value if value is not None else 0


class Sesion:
    def __init__(self, catalogo, tarea):
        self.catalogo = catalogo
        self.inventario = ({int(i): g for i, g in tarea["inventario"].items()}
                           if "inventario" in tarea else {i: 150 for i in catalogo})
        self.restricciones = tarea.get("restricciones", {})
        self.opciones = tarea.get("opciones_solver", {})

    def buscar_alimentos(self, texto, limite=5, desde=0, orden="relevancia", solo_disponibles=False):
        words = norm(texto) - {"de", "con", "la", "el", "g", "en", "y", "sin"}
        ranking = []
        for i, row in self.catalogo.items():
            if solo_disponibles and self.inventario.get(i, 0) < 50:
                continue
            terms = norm(row["descripcion"] + " " + ALIAS.get(i, "") + " " + str(i))
            matches = len(terms & words)
            if matches or not words:
                # Un ID explícito prevalece sobre el parecido con otros nombres.
                relevancia = (str(i) not in words, -matches)
                health_rank = orden_nutricional(row, orden)
                key = relevancia + health_rank if orden == "relevancia" else health_rank + relevancia
                ranking.append((key, i))
        ranking.sort()
        page = ranking[desde:desde + limite]
        return {"candidatos": [{"fdc_id": i, "descripcion": self.catalogo[i]["descripcion"],
                                "alias": ALIAS.get(i)} for _, i in page],
                "total": len(ranking),
                "siguiente": desde + limite if desde + limite < len(ranking) else None}

    def consultar_nutrientes(self, ids):
        return {"alimentos": [mostrar(self.catalogo[i]) for i in ids if i in self.catalogo],
                "ids_ausentes": [i for i in ids if i not in self.catalogo]}

    def totales_decimales(self, porciones):
        totals = {}
        for key, field in (("kcal", "kcal_100g"), ("proteina_g", "proteina_g_100g")):
            values = [(self.catalogo[p["fdc_id"]].get(field), p["gramos"]) for p in porciones]
            totals[key] = (None if any(v is None for v, _ in values) else
                           sum((Decimal(str(v)) * g / 100 for v, g in values), Decimal(0)))
        return totals

    def calcular_totales(self, porciones):
        if any(p["fdc_id"] not in self.catalogo for p in porciones):
            return {"error": "No consta el fdcId en el catálogo"}
        return totales_json(self.totales_decimales(porciones))

    def validar_comida(self, porciones):
        errores = []
        ids = [p["fdc_id"] for p in porciones]
        if not self.opciones.get("minimum_items", 1) <= len(ids) <= self.opciones.get("maximum_items", 3):
            errores.append("Cantidad de ingredientes inválida")
        if len(set(ids)) != len(ids):
            errores.append("Ingredientes repetidos")
        by_id = {p["fdc_id"]: p["gramos"] for p in porciones}
        for i, g in by_id.items():
            if g not in (50, 100, 150) or g > self.inventario.get(i, 0):
                errores.append(f"Porción o inventario inválido para {i}")
        for i, g in self.opciones.get("fixed", {}).items():
            if by_id.get(int(i)) != g:
                errores.append(f"Conservá {g} g de {i}")
        if any(i not in self.catalogo for i in ids):
            return {"estado": "invalida", "errores": errores + ["No consta el fdcId en el catálogo"]}
        value = self.totales_decimales(porciones)
        faltan = []
        for kind in ("min", "max"):
            for k, bound in self.restricciones.get(kind, {}).items():
                n = value.get(k)
                if n is None:
                    faltan.append(k)
                elif (kind == "min" and n < Decimal(str(bound))) or (kind == "max" and n > Decimal(str(bound))):
                    errores.append(f"{k}={n} incumple {kind}={bound}")
        return {"estado": "invalida" if errores else "no_verificable" if faltan else "valida",
                "errores": errores, "faltantes": faltan, "totales": totales_json(value)}


def totales_json(totals):
    return {k: float(n) if n is not None else None for k, n in totals.items()}


def ficha(nombre, descripcion, properties, required):
    return {"type": "function", "function": {"name": nombre, "description": descripcion,
             "parameters": {"type": "object", "properties": properties, "required": required,
                            "additionalProperties": False}}}


PORCIONES = {"type": "array", "minItems": 1, "maxItems": 3,
            "items": {"type": "object", "additionalProperties": False,
                      "properties": {"fdc_id": {"type": "integer"}, "gramos": {"type": "integer",
                                     "enum": [50, 100, 150]}}, "required": ["fdc_id", "gramos"]}}
RESPUESTA = {"type": ["string", "number", "array", "null"], "items": PORCIONES["items"]}
FINAL = {"respuesta": RESPUESTA, "motivo": {"type": "string"}}
FORMATO_FINAL = {"type": "object", "properties": FINAL, "required": list(FINAL),
                 "additionalProperties": False}

FICHAS = [
    ficha("buscar_alimentos", "Busca nombres, alias o identificadores. Para explorar todo el catálogo, "
          "usá texto vacío y orden (menos_kcal, mas_kcal, mas_proteina o densidad_proteica). "
          "solo_disponibles filtra por inventario. Devuelve IDs, nombres y el cursor siguiente.",
          {"texto": {"type": "string"}, "limite": {"type": "integer", "minimum": 1, "maximum": 12},
           "desde": {"type": "integer", "minimum": 0}, "orden": {"type": "string", "enum": list(ORDENES)},
           "solo_disponibles": {"type": "boolean"}}, ["texto"]),
    ficha("consultar_nutrientes", "Consulta kcal 2047 y proteína 1003, por 100 g. Conserva los faltantes.",
          {"ids": {"type": "array", "items": {"type": "integer"}, "minItems": 1, "maxItems": 12}}, ["ids"]),
    ficha("calcular_totales", "Escala por gramos y suma energía y proteína del menú. No elige porciones.",
          {"porciones": PORCIONES}, ["porciones"]),
    ficha("validar_comida", "Comprueba cantidades, ingredientes fijos e inventario y restricciones originales. No busca un menú.",
          {"porciones": PORCIONES}, ["porciones"]),
    ficha("terminar", "Entrega la respuesta con motivo. Si la pregunta pide un número, respuesta es ese número. "
          "Si pide un fdcId, una opción o no_existe_combinacion, respuesta es ese texto. Solo si pide armar "
          "un menú, respuesta es la lista de porciones. Para datos ausentes, respuesta es null JSON. "
          "Llamá terminar sola.", FINAL, list(FINAL)),
]
