"""Leer cronológicamente una traza del TP y sus resultados de herramientas."""
import argparse
import json
from pathlib import Path

from trazas.esquema import leer_eventos, validar_eventos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", type=Path)
    parser.add_argument("--ancho", type=int, default=200, help="Ancho de cada evento. Usá 0 para mostrar todo")
    args = parser.parse_args()
    events, errors = leer_eventos(args.archivo)
    errors += validar_eventos(events)
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    for linea, event in events:
        fields = {k: v for k, v in event.items()
                  if k not in {"evento", "ts", "corrida", "tarea", "paso", "config"}}
        body = json.dumps(fields, ensure_ascii=False)
        if args.ancho > 0 and len(body) > args.ancho:
            body = body[:args.ancho] + "…"
        paso = event.get("paso", "-")
        print(f"{linea:>3}  paso {str(paso):>2}  {event['evento']:<23} {body}")


if __name__ == "__main__":
    main()
