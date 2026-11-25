"""Ejecutar una consigna nueva para el ensayo o la defensa del proyecto."""
import argparse
import json
from pathlib import Path

import config
import llm
import modelo_comidas
from agente_comidas import AGENTES, ejecutar
from comidas import RAIZ, cargar_catalogo
from experimentar_comidas import huella, metadata
from harness_comidas import Corrida, json_text
from trazas.esquema import validar_archivo
from trazas.registro import Registro, SinRegistro


def cargar_sesion(ruta, catalogo):
    if ruta is None:
        return {}
    state = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or state.keys() - {"inventario", "restricciones", "opciones_solver"}:
        raise ValueError("El archivo debe contener un objeto con inventario, restricciones u opciones_solver")
    inventario = state.get("inventario")
    if inventario is not None:
        if not isinstance(inventario, dict) or any(
            not i.isdecimal() or int(i) not in catalogo or type(g) is not int or not 0 <= g <= 150
            for i, g in inventario.items()
        ):
            raise ValueError("El inventario debe usar fdcId del catálogo y gramos enteros entre 0 y 150")
    restricciones = state.get("restricciones", {})
    if not isinstance(restricciones, dict) or restricciones.keys() - {"min", "max"} or any(
        not isinstance(bounds, dict) or bounds.keys() - {"kcal", "proteina_g"} or any(
            type(v) not in (int, float) or not 0 <= v < float("inf") for v in bounds.values()
        ) for bounds in restricciones.values()
    ):
        raise ValueError("Las restricciones deben usar min y max con kcal o proteina_g no negativos")
    options = state.get("opciones_solver", {})
    if not isinstance(options, dict) or options.keys() - {"minimum_items", "maximum_items", "fixed"}:
        raise ValueError("Las opciones de sesión admiten minimum_items, maximum_items y fixed")
    min_items = options.get("minimum_items", 1)
    max_items = options.get("maximum_items", 3)
    if type(min_items) is not int or type(max_items) is not int or not 1 <= min_items <= max_items <= 3:
        raise ValueError("La cantidad de ingredientes debe estar entre 1 y 3")
    fixed = options.get("fixed", {})
    if not isinstance(fixed, dict) or len(fixed) > max_items or any(
        not i.isdecimal() or int(i) not in catalogo or type(g) is not int or g not in (50, 100, 150)
        or (inventario is not None and g > inventario.get(i, 0)) for i, g in fixed.items()
    ):
        raise ValueError("Los ingredientes fijos deben usar identificadores y porciones válidos del inventario")
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-p", "--pregunta", required=True)
    parser.add_argument("--catalogo", type=int, choices=(50, 100), default=50)
    parser.add_argument("--condicion", choices=sorted(AGENTES), default="plan_verifica")
    parser.add_argument("--sesion", type=Path, help="JSON opcional de inventario y restricciones para un menú")
    parser.add_argument("--log", type=Path, help="Carpeta donde escribir la traza libre.jsonl")
    parser.add_argument("--config", type=Path, default=RAIZ / "config_comidas.toml")
    args = parser.parse_args()
    try:
        catalogo = cargar_catalogo(args.catalogo)
        tarea = cargar_sesion(args.sesion, catalogo) | {"pregunta": args.pregunta}
        cfg = config.cargar(args.config)
        env = metadata(cfg["modelo"]["nombre"]) if args.log else {}
        if args.log and (args.log / "libre.jsonl").exists():
            raise ValueError("Ya existe libre.jsonl. Elegí una carpeta distinta para conservar esa traza")
        log = Registro(args.log, "libre") if args.log else SinRegistro()
        log.evento("corrida_inicio", modelo=cfg["modelo"]["nombre"], config=cfg | env,
                   pregunta=args.pregunta, condicion=args.condicion, sesion=tarea,
                   catalogo_sha256=huella(list(catalogo.values())))
        corrida = Corrida(cfg, log, chat=modelo_comidas.chat)
        estado, respuesta, motivo = ejecutar(corrida, catalogo, tarea, args.condicion)
        log.evento("corrida_fin", estado=estado, respuesta=json_text(respuesta) if respuesta is not None else None,
                   respuesta_estructurada=respuesta, motivo=motivo, pasos=corrida.pasos)
        if args.log and (fallas := validar_archivo(log.ruta)):
            raise ValueError(f"Traza inválida: {fallas}")
        print(json_text({"estado": estado, "respuesta": respuesta, "motivo": motivo, "pasos": corrida.pasos}))
    except (OSError, ValueError, llm.LLMError) as exc:
        parser.exit(1, f"{exc}\n")
    return int(estado not in {"respondida", "negada"})


if __name__ == "__main__":
    raise SystemExit(main())
