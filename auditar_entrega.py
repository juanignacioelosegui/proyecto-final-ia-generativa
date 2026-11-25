"""Contar cobertura respaldada por trazas de los dos bloques, sin consultar un modelo."""
import argparse
from collections import Counter
from pathlib import Path

from agente_comidas import CONDICIONES
from comidas import RAIZ
from evaluar import TAREAS
from tareas_comidas import BORRADOR, leer
from trazas.esquema import leer_eventos, validar_eventos


def revisar_corrida(carpeta, ids):
    estados = Counter()
    for id_ in ids:
        path = carpeta / f"{id_}.jsonl"
        if not path.is_file():
            estados["faltantes"] += 1
            continue
        eventos, errores = leer_eventos(path)
        errores += validar_eventos(eventos)
        if errores or eventos[0][1]["tarea"] != id_:
            estados["invalidas"] += 1
            continue
        inicio = eventos[0][1]
        eventos_modelo = [event for _, event in eventos if event["evento"] == "llamada_modelo"]
        if inicio["modelo"] != "qwen3:8b" or any(event["modelo"] != "qwen3:8b" for event in eventos_modelo):
            estados["otro_modelo"] += 1
        elif not eventos_modelo:
            estados["sin_respuesta_del_servidor"] += 1
        else:
            estados["con_evidencia"] += 1
            if eventos[-1][1]["estado"] not in {"respondida", "negada"}:
                estados["cierre_por_error_o_tope"] += 1
    return estados


def cobertura(trazas):
    mundial = [task["id"] for task in leer(TAREAS)]
    comidas = [f"{t['id']}-f{i}" for t in leer(BORRADOR) for i in range(3)]
    reportes = [
        ("Mundial", "loop", trazas / "mundial", mundial),
        ("Mundial", "libro cerrado", trazas / "mundial_cerrado", mundial),
    ]
    for condition in CONDICIONES:
        reportes.append(("Comidas", condition, trazas / "comidas_final" / condition, comidas))
    return [(bloque, variante, len(ids), revisar_corrida(path, ids))
            for bloque, variante, path, ids in reportes]


def render(filas):
    lines = [
        "# Cobertura de corridas con trazas",
        "",
        "Una tarea tiene evidencia cuando su traza es válida y registra al menos una respuesta de qwen3:8b. "
        "La cobertura incluye errores y topes posteriores a una respuesta del servidor.",
        "",
        "| Bloque | Condición | Evidencia | Faltan | Inválidas | Otro modelo | Sin respuesta del servidor | Errores o topes con evidencia |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for bloque, variante, total, counts in filas:
        cells = [bloque, variante, f"{counts['con_evidencia']}/{total}"] + [
            str(counts[key]) for key in ("faltantes", "invalidas", "otro_modelo",
                                         "sin_respuesta_del_servidor", "cierre_por_error_o_tope")
        ]
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "", "Para puntuar las respuestas y comparar costos, usá los evaluadores de cada bloque. "
        "Verificá el hardware, el digest y la configuración de cada corrida antes de presentar tiempos o comparaciones.",
        "", "El piloto mínimo del 18/11 está archivado en resultados y se analiza por separado de las corridas principales.",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trazas", type=Path, default=RAIZ / "trazas")
    parser.add_argument("--salida", type=Path)
    args = parser.parse_args()
    text = render(cobertura(args.trazas))
    if args.salida is None:
        print(text, end="")
    else:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(text, encoding="utf-8")
        print(args.salida)


if __name__ == "__main__":
    main()
