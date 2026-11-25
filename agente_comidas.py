"""Agente y controles del dominio. El evaluador no participa de las decisiones."""
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from itertools import combinations, product
import json

from comidas import CONTRATO, FICHAS, FORMATO_FINAL, PORCIONES, Sesion, contexto, mostrar, totales_json
from harness_comidas import ciclo, json_text, terminar, validar

CONDICIONES = ("base", "plan", "verifica", "plan_verifica",
               "libro_cerrado", "libro_abierto", "camino_fijo")
AGENTES = frozenset(CONDICIONES[:4])
FORMATO_PLAN = {"type": "object", "properties": {
    "pasos": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 4}},
    "required": ["pasos"], "additionalProperties": False}
FORMATO_BUSQUEDA = {"type": "object", "properties": {
    "busquedas": {"type": "array", "items": {"type": "string"}, "maxItems": 6}},
    "required": ["busquedas"], "additionalProperties": False}


def par(system, pregunta):
    return [{"role": "system", "content": system}, {"role": "user", "content": pregunta}]


def leer_final(corrida, mensajes):
    response, estado = corrida.llamar(mensajes, formato=FORMATO_FINAL, fase="responder")
    if estado:
        return estado, None, None
    try:
        if corrida.razon_fin == "length":
            raise ValueError("El servidor cortó la respuesta al llegar a num_predict")
        data = json.loads(response["content"])
        validar(data, FORMATO_FINAL)
        answer, reason = terminar(data)
        if isinstance(answer, list):
            validar(answer, PORCIONES)
    except (ValueError, TypeError, KeyError) as error:
        corrida.log("error_salida", paso=corrida.pasos, motivo=str(error))
        return "error", None, "Contrato de salida inválido"
    return ("negada" if answer is None else "respondida"), answer, reason


def bucle(corrida, sesion, user, plan=False, verificar=False):
    mensajes = par(
        CONTRATO + " Podés consultar herramientas. Usá resultados de herramientas como evidencia. "
        "Para explorar el catálogo, ordená candidatos según los límites y consultá sus nutrientes. "
        "Para resolver menús, probá candidatos y ajustá si el cálculo muestra un incumplimiento. "
        "Llamá terminar por separado al alcanzar una respuesta.", user,
    )
    if plan:
        response, estado = corrida.llamar(par(
            "Escribí hasta cuatro pasos de un plan breve. Incluí restricciones y datos que vas "
            "a necesitar. No resuelvas la tarea, no inventes IDs ni cantidades. " + CONTRATO,
            user), formato=FORMATO_PLAN, fase="planificar")
        if estado:
            return estado, None, None
        try:
            if corrida.razon_fin == "length":
                raise ValueError("El servidor cortó el plan")
            pasos = validar(json.loads(response["content"]), FORMATO_PLAN)["pasos"]
        except (ValueError, TypeError, KeyError) as exc:
            corrida.log("plan_invalido", paso=corrida.pasos, motivo=str(exc))
        else:
            corrida.log("plan", paso=corrida.pasos, pasos_previstos=pasos)
            mensajes[1]["content"] += "\nPlan orientativo, ajustalo con la evidencia: " + json_text(pasos)

    def validar_final(value):
        # El contrato común se aplica aun sin B. B agrega señal determinista para propuestas de menú.
        if sesion.restricciones and value is not None and value != "no_existe_combinacion" and not isinstance(value, list):
            raise ValueError("La respuesta de menú debe ser una lista de porciones")
        if isinstance(value, list):
            validar(value, PORCIONES)
            if verificar:
                veredicto = sesion.validar_comida(value)
                corrida.log("verificacion_menu", paso=corrida.pasos, propuesta=value, resultado=veredicto)
                if veredicto["estado"] != "valida":
                    return "Corregí el menú con este resultado: " + json_text(veredicto)
        return None

    tools = {f["function"]["name"]: getattr(sesion, f["function"]["name"])
             for f in FICHAS if f["function"]["name"] != "terminar"}
    return ciclo(corrida, mensajes, FICHAS, tools, validar_final)


def candidatos_fijos(sesion, ids):
    disponibles = {i for i, g in sesion.inventario.items() if i in sesion.catalogo and g >= 50}
    if len(disponibles) <= 18:
        return sorted(disponibles)
    elegidos = ids & disponibles
    # La selección predeterminada cubre pisos y techos de energía y el requisito de proteína.
    for orden in ("menos_kcal", "mas_kcal", "mas_proteina", "densidad_proteica"):
        result = sesion.buscar_alimentos("", limite=5, orden=orden, solo_disponibles=True)
        elegidos.update(row["fdc_id"] for row in result["candidatos"])
    return sorted(elegidos)


def buscar_menu_fijo(sesion, candidatos):
    """Enumera un subconjunto fijo con aporte precalculado por porción."""
    fijos = {int(i): g for i, g in sesion.opciones.get("fixed", {}).items()}
    min_items = sesion.opciones.get("minimum_items", 1)
    max_items = sesion.opciones.get("maximum_items", 3)
    minimos = {k: Decimal(str(v)) for k, v in sesion.restricciones.get("min", {}).items()}
    maximos = {k: Decimal(str(v)) for k, v in sesion.restricciones.get("max", {}).items()}
    opciones = {}
    faltantes = set()
    for i in candidatos:
        opciones[i] = []
        for g in (50, 100, 150):
            if g > sesion.inventario[i] or (i in fijos and fijos[i] != g):
                continue
            porcion = {"fdc_id": i, "gramos": g}
            totales = sesion.totales_decimales([porcion])
            if any(v is None for v in totales.values()):
                faltantes.add(i)
                continue
            opciones[i].append((porcion, totales["kcal"], totales["proteina_g"]))

    best = None
    best_kcal = Decimal("Infinity")
    if fijos.keys() <= opciones.keys():
        extras = [i for i in candidatos if i not in fijos and opciones[i]]
        for size in range(max(0, min_items - len(fijos)), max_items - len(fijos) + 1):
            for subset in combinations(extras, size):
                for portions in product(*(opciones[i] for i in (*fijos, *subset))):
                    if not portions:
                        continue
                    kcal = sum(p[1] for p in portions)
                    if kcal >= best_kcal:
                        continue
                    totals = {"kcal": kcal, "proteina_g": sum(p[2] for p in portions)}
                    if any(totals[k] < n for k, n in minimos.items()) or any(totals[k] > n for k, n in maximos.items()):
                        continue
                    best = {"porciones": [p[0] for p in portions], "totales": totales_json(totals)}
                    best_kcal = kcal
    inventario_explorado = {i for i, g in sesion.inventario.items() if g >= 50} == set(candidatos)
    return {"propuesta": best, "inventario_explorado": inventario_explorado,
            "ids_con_datos_faltantes": sorted(faltantes),
            "sin_combinacion_demostrada": best is None and inventario_explorado and not faltantes}


def camino_fijo(corrida, sesion, user):
    consulta, estado = corrida.llamar(par(
        "Extraé hasta seis nombres de alimentos explícitos en la pregunta para buscarlos en el catálogo. "
        "Si pide elegir libremente, devolvé una lista vacía. " + CONTRATO, user),
        formato=FORMATO_BUSQUEDA, fase="extraer")
    if estado:
        return estado, None, None
    try:
        if corrida.razon_fin == "length":
            raise ValueError("El servidor cortó la extracción")
        queries = validar(json.loads(consulta["content"]), FORMATO_BUSQUEDA)["busquedas"]
    except (ValueError, TypeError, KeyError) as exc:
        corrida.log("error_salida", paso=corrida.pasos, motivo=str(exc))
        return "error", None, "Extracción inválida en camino fijo"
    ids = set(sesion.opciones.get("fixed", {}))
    ids = {int(i) for i in ids}
    for q in queries:
        if q.strip():
            ids.update(row["fdc_id"] for row in sesion.buscar_alimentos(q, limite=3)["candidatos"])
    candidates = candidatos_fijos(sesion, ids) if sesion.restricciones else sorted(ids)
    evidence = sesion.consultar_nutrientes(candidates)
    if sesion.restricciones:
        busqueda = buscar_menu_fijo(sesion, candidates)
        evidence["busqueda_menu"] = busqueda
        corrida.log("camino_fijo_candidatos", paso=corrida.pasos, candidatos=candidates, resultado=busqueda)
    return leer_final(corrida, par(CONTRATO, user + "\nConsulta y búsqueda fija: " + json_text(evidence)))


def votar(corrida, sesion, user):
    """Tres intentos sin A/B bajo un único presupuesto total. La votación no ve respuestas esperadas."""
    original = corrida.config
    f = original["frenos"]
    resultados = []
    try:
        for i in range(3):
            if corrida.freno():
                break
            remaining_calls = f["max_pasos"] - corrida.pasos
            remaining_tokens = f["max_tokens"] - corrida.tokens
            remaining_attempts = 3 - i
            local = deepcopy(original)
            local["frenos"]["max_pasos"] = corrida.pasos + (remaining_calls + remaining_attempts - 1) // remaining_attempts
            local["frenos"]["max_tokens"] = corrida.tokens + (remaining_tokens + remaining_attempts - 1) // remaining_attempts
            local["modelo"].update(temperatura=0.7, semilla=original["modelo"]["semilla"] + i)
            corrida.log("voto_intento", intento=i + 1, temperatura=0.7,
                         semilla=local["modelo"]["semilla"], topes=local["frenos"])
            corrida.config = local
            resultados.append(bucle(corrida, sesion, user))
            corrida.config = original
    finally:
        corrida.config = original
    valid = [r for r in resultados if r[0] in ("respondida", "negada")]
    corrida.log("voto_respuestas", intentos=[
        {"estado": state, "respuesta": value, "motivo": reason}
        for state, value, reason in resultados
    ])
    if not valid:
        return corrida.freno() or "error", None, "El voto no obtuvo respuestas válidas"

    def clave(result):
        value = result[1]
        if isinstance(value, list):
            value = sorted((p["fdc_id"], p["gramos"]) for p in value)
        return json_text(value)

    counts = Counter(map(clave, valid))
    winner = max(valid, key=lambda result: counts[clave(result)])
    corrida.log("voto_resultado", candidatos=[r[1] for r in valid], votos=counts,
                 respuesta=winner[1])
    return winner


def ejecutar(corrida, catalogo, tarea, condicion):
    sesion = Sesion(catalogo, tarea)
    user = contexto(tarea)
    if condicion in AGENTES:
        return bucle(corrida, sesion, user, plan=condicion in ("plan", "plan_verifica"),
                     verificar=condicion in ("verifica", "plan_verifica"))
    if condicion == "voto":
        return votar(corrida, sesion, user)
    if condicion == "camino_fijo":
        return camino_fijo(corrida, sesion, user)
    if condicion == "libro_abierto":
        user += "\nCatálogo completo: " + json_text([mostrar(row) for row in catalogo.values()])
    elif condicion != "libro_cerrado":
        raise ValueError(f"Condición desconocida: {condicion}")
    return leer_final(corrida, par(CONTRATO, user))
