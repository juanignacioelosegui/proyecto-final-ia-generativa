"""Informe offline inspirado en el Notebook B. Usa las trazas guardadas y el banco fijado."""
import argparse
from collections import Counter
from csv import DictWriter
from math import comb
from pathlib import Path
import json

from agente_comidas import CONDICIONES
from comidas import cargar_catalogo
from experimentar_comidas import comprobar_identidad, huella
from tareas_comidas import leer, puntuar
from trazas.esquema import leer_eventos, validar_archivo


def signo(ganadas, perdidas):
    n = ganadas + perdidas
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(ganadas, perdidas) + 1)) / 2 ** n)


def objeto(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except (json.JSONDecodeError, ValueError):
            return {}
        if isinstance(parsed, dict):
            return parsed
    return {}


def fdcids(items):
    ids = set()
    if isinstance(items, list):
        for item in items:
            valor = item.get("fdc_id") if isinstance(item, dict) else item
            if type(valor) is int:
                ids.add(valor)
    return ids


def cadena_observada(eventos):
    """Mide reutilización de IDs entre pasos. No puntúa la respuesta ni infiere causalidad."""
    llamadas = {}
    buscados = {}
    consultados = {}
    profundidad = 0
    pasos_con_enlace = set()
    for _, event in eventos:
        tipo = event["evento"]
        if tipo == "voto_intento":
            buscados.clear()
            consultados.clear()
        if tipo == "llamada_herramienta":
            llamadas[event["id"]] = event
        if tipo != "resultado_herramienta" or not event["ok"] or event["truncado"]:
            continue
        call = llamadas[event["id"]]
        paso = call["paso"]
        nombre = call["nombre"]
        contenido = objeto(event.get("contenido"))
        args = objeto(call.get("argumentos"))
        if nombre == "buscar_alimentos":
            ids = fdcids(contenido.get("candidatos"))
            for i in ids:
                buscados.setdefault(i, paso)
            nivel = int(bool(ids))
        elif nombre == "consultar_nutrientes":
            ids = fdcids(contenido.get("alimentos"))
            nivel = 0
            for i in ids:
                anterior = consultados.get(i, (paso, 0))
                esperado = 2 if buscados.get(i, paso) < paso else 1
                nivel = max(nivel, esperado)
                if esperado > anterior[1]:
                    consultados[i] = (paso, esperado)
        elif nombre in ("calcular_totales", "validar_comida"):
            ids = fdcids(args.get("porciones"))
            # Un cálculo puede seguir directo a la búsqueda de IDs o a los nutrientes consultados.
            previo = max(
                [0] + [1 for i in ids if buscados.get(i, paso) < paso]
                + [consultados[i][1] for i in ids if i in consultados and consultados[i][0] < paso]
            )
            nivel = previo + 1 if ids else 0
        else:
            continue
        if nivel > 1:
            pasos_con_enlace.add(paso)
        profundidad = max(profundidad, nivel)
    return profundidad, len(pasos_con_enlace)


def filas(carpeta):
    manifest = leer(carpeta / "manifiesto.json")
    catalogo = cargar_catalogo(manifest["catalogo"])
    if huella(list(catalogo.values())) != manifest["catalogo_sha256"]:
        raise ValueError("Catálogo diferente del registrado")
    if huella(manifest["tareas"]) != manifest["tareas_sha256"]:
        raise ValueError("Tareas diferentes de las registradas")
    bank = {f"{t['id']}-f{t['formulacion']}": t for t in manifest["tareas"]}
    for file in sorted(carpeta.glob("*/*.jsonl")):
        if file.parent.name not in (*CONDICIONES, "voto"):
            raise ValueError(f"Condición desconocida para la traza: {file}")
        errors = validar_archivo(file)
        if errors:
            raise ValueError(f"{file}: {errors}")
        events = leer_eventos(file)[0]
        if file.stem not in bank:
            raise ValueError(f"Traza no incluida en el banco: {file}")
        tarea = bank[file.stem]
        first, last = events[0][1], events[-1][1]
        comprobar_identidad(first, manifest, tarea, file.parent.name, file.stem)
        model = [e for _, e in events if e["evento"] == "llamada_modelo"]
        tools = [e for _, e in events if e["evento"] == "llamada_herramienta" and e["nombre"] != "terminar"]
        answer = last["respuesta_estructurada"]
        if last["respuesta"] is not None:
            if json.loads(last["respuesta"]) != answer:
                raise ValueError(f"Respuesta estructurada y respuesta de la traza difieren: {file}")
        elif answer is not None:
            raise ValueError(f"Falta respuesta en la traza: {file}")
        ok, reason = puntuar(tarea, catalogo, last["estado"], answer, last["motivo"])
        intentos = next((e["intentos"] for _, e in events if e["evento"] == "voto_respuestas"), [])
        voto_aciertos = [puntuar(tarea, catalogo, i["estado"], i["respuesta"], i["motivo"])[0]
                         for i in intentos]
        candidate = ["error_modelo", "plan_invalido", "error_salida", "verificacion_rechazo"]
        if not ok:
            failure = next(((n, e["evento"]) for n, e in events if e["evento"] in candidate
                            or (e["evento"] == "resultado_herramienta" and not e["ok"])),
                           (events[-1][0], "fallo_final"))
        else:
            failure = None
        cadena, turnos_enlazados = cadena_observada(events)
        yield {"tarea": tarea["id"], "formulacion": tarea["formulacion"], "condicion": first["condicion"],
               "nivel": tarea["dificultad"], "tipo": tarea["tipo"], "respondible": tarea["respondible"],
               "acierto": int(ok), "resultado": reason, "respuesta": json.dumps(answer, ensure_ascii=False),
               "llamadas": last["pasos"], "herramientas": len(tools),
               "cadena_observada": cadena, "turnos_con_enlace": turnos_enlazados,
               "rechazos": sum(e["evento"] == "verificacion_rechazo" for _, e in events),
               "voto_intentos": len(intentos),
               "voto_pass_at_3": int(any(voto_aciertos)) if len(intentos) == 3 else "",
               "voto_pass_all_3": int(all(voto_aciertos)) if len(intentos) == 3 else "",
               "tokens": sum(e["tokens_entrada"] + e["tokens_salida"] for e in model),
               "ms": last.get("duracion_ms", sum(e.get("duracion_ms", 0) for _, e in events)),
               "traza": str(file), "primer_evento_marcado": failure[1] if failure else "",
               "linea_marcada": failure[0] if failure else ""}


def resumen(rows, total_esperado=None):
    grupos = {}
    for r in rows:
        grupos.setdefault(r["condicion"], {})[(r["tarea"], r["formulacion"])] = r
    for condition, group in sorted(grupos.items()):
        by_form = Counter()
        total_form = Counter()
        by_level = Counter()
        by_type = Counter()
        categorias = Counter()
        for (_, form), item in group.items():
            by_form[form] += item["acierto"]
            total_form[form] += 1
            by_level[(item["nivel"], item["acierto"])] += 1
            by_type[(item["tipo"], item["acierto"])] += 1
            categorias[item["resultado"]] += 1
        complete = [{group[(t, f)]["acierto"] for f in range(3)}
                    for t in {k[0] for k in group} if all((t, f) in group for f in range(3))]
        print(f"\n{condition}: {sum(by_form.values())}/{len(group)}, "
              f"{sum(r['llamadas'] for r in group.values())} llamadas, "
              f"{sum(r['tokens'] for r in group.values())} tokens, "
              f"{sum(r['ms'] for r in group.values()) / 1000:.2f} s")
        if total_esperado is not None and len(group) < total_esperado:
            print(f"  Cobertura parcial: {len(group)} de {total_esperado} formulaciones.")
        if any(r["herramientas"] for r in group.values()):
            exitos = [r for r in group.values() if r["acierto"]]
            largas = [r for r in group.values() if r["nivel"] == "dificil"]
            print(f"  Cadenas observadas de 2+ en {sum(r['cadena_observada'] >= 2 for r in exitos)}/{len(exitos)} aciertos. "
                  f"Cadenas de 3+ en {sum(r['cadena_observada'] >= 3 for r in largas)}/{len(largas)} tareas difíciles ejecutadas.")
        print("  Redacciones:", ", ".join(f"{f}={by_form[f]}/{total_form[f]}" for f in sorted(total_form)))
        if len(total_form) == 3 and len(set(total_form.values())) == 1 and len(complete) == total_form[0]:
            scores = [by_form[f] / total_form[f] for f in range(3)]
            print(f"  Rango de acierto {min(scores):.1%} a {max(scores):.1%}. "
                  f"Cambian {sum(len(x)>1 for x in complete)}/{len(complete)} tareas entre redacciones.")
        print("  Por nivel y acierto:", dict(by_level), "Resultados:", dict(categorias))
        print("  Por tipo y acierto:", dict(by_type))
        tres = [r for r in group.values() if r["voto_intentos"] == 3]
        if tres:
            print(f"  Al menos un acierto en 3: {sum(r['voto_pass_at_3'] for r in tres)}/{len(tres)}. "
                  f"Tres aciertos en 3: {sum(r['voto_pass_all_3'] for r in tres)}/{len(tres)}.")
    pares = [("base", "plan"), ("base", "verifica"), ("plan", "plan_verifica"),
             ("verifica", "plan_verifica"), ("libro_abierto", "base"),
             ("libro_abierto", "plan_verifica"), ("camino_fijo", "plan_verifica"),
             ("libro_cerrado", "base"), ("voto", "plan_verifica")]
    for a, b in pares:
        if a not in grupos or b not in grupos:
            continue
        ga, gb = grupos[a], grupos[b]
        common = ga.keys() & gb.keys()
        print(f"\n{b} frente a {a}")
        for f in sorted({k[1] for k in common}):
            keys = sorted(k for k in common if k[1] == f)
            wins = [k[0] for k in keys if gb[k]["acierto"] > ga[k]["acierto"]]
            lost = [k[0] for k in keys if gb[k]["acierto"] < ga[k]["acierto"]]
            prueba = f", p exacto={signo(len(wins),len(lost)):.3f}" if f == 0 else ""
            print(f"  Redacción {f}, {len(keys)} pares, gana {len(wins)}, pierde {len(lost)}, "
                  f"empata {len(keys)-len(wins)-len(lost)}{prueba}")
            print(f"  Ganadas {wins}. Perdidas {lost}. "
                  f"Tokens {sum(gb[k]['tokens'] for k in keys)} frente a {sum(ga[k]['tokens'] for k in keys)}")
    comparables = {c: g for c, g in grupos.items() if g and g.keys() == next(iter(grupos.values())).keys()}
    metrics = {c: (sum(r["acierto"] for r in g.values()), sum(r["tokens"] for r in g.values()))
               for c, g in comparables.items()}
    if len(metrics) > 1:
        frontier = [c for c, (a, t) in metrics.items() if not any(
            aa >= a and tt <= t and (aa > a or tt < t) for aa, tt in metrics.values())]
        print("\nFrontera acierto/tokens en condiciones con las mismas filas:", ", ".join(frontier))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corrida", type=Path, required=True)
    p.add_argument("--csv", type=Path)
    args = p.parse_args()
    rows = list(filas(args.corrida))
    if not rows:
        p.exit(1, "La corrida no contiene trazas completas.\n")
    resumen(rows, total_esperado=len(leer(args.corrida / "manifiesto.json")["tareas"]))
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", encoding="utf-8-sig", newline="") as f:
            writer = DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
