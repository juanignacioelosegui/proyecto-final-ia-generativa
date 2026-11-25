"""Preparar y ejecutar lotes reanudables de comidas en Ollama local o Colab."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
import json
import platform
import subprocess
import time

import config
import llm
import modelo_comidas
from agente_comidas import CONDICIONES, ejecutar
from comidas import RAIZ, cargar_catalogo
from harness_comidas import Corrida, json_text
from preparar_anexo import referencias
from tareas_comidas import BORRADOR, PARAFRASIS, diagnostico, leer, piloto, preparar
from trazas.esquema import leer_eventos, validar_archivo
from trazas.registro import Registro


def huella(value):
    return sha256(json_text(value).encode()).hexdigest()


def guardar(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def construir_prueba(catalogo):
    parafrasis = leer(PARAFRASIS)
    borrador = leer(BORRADOR)
    recomputadas = referencias(catalogo)
    if len(borrador) != 15 or len({t["id"] for t in borrador}) != 15:
        raise ValueError("El borrador debe contener 15 identificadores distintos")
    if len(catalogo) == 50 and huella(borrador) != huella(recomputadas):
        raise ValueError("Las referencias del borrador difieren del cálculo. Revisá preparar_anexo.py.")
    if [t["id"] for t in borrador] != [t["id"] for t in recomputadas]:
        raise ValueError("El cálculo debe cubrir los mismos identificadores que el borrador")
    tareas = []
    for tarea in recomputadas:
        forms = [tarea["pregunta"], *parafrasis[tarea["id"]]]
        if len(forms) != 3 or len(set(forms)) != 3:
            raise ValueError(f"Se necesitan tres redacciones distintas: {tarea['id']}")
        tareas.extend(tarea | {"pregunta": q, "formulacion": i} for i, q in enumerate(forms))
    if len(tareas) != 45:
        raise ValueError("Se esperaban 15 tareas con 3 redacciones")
    return tareas


def congelar(path, tamano):
    if path.exists():
        raise ValueError(f"El congelamiento ya existe: {path}. Usá otro nombre para una revisión.")
    catalogo = cargar_catalogo(tamano)
    tareas = construir_prueba(catalogo)
    guardar(path, {"congelado_utc": datetime.now(timezone.utc).isoformat(),
                   "tamano": tamano, "catalogo_sha256": huella(list(catalogo.values())),
                   "tareas_sha256": huella(tareas), "tareas": tareas})


def metadata(modelo):
    digest = llm.digest(modelo)
    if not digest:
        raise ValueError(f"Modelo no disponible. Ejecutá ollama pull {modelo}")
    try:
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                             text=True, capture_output=True, timeout=10, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        gpu = None
    return {"modelo_digest": digest, "ollama_version": llm.version(), "gpu_detectada": gpu,
            "python": platform.python_version(), "langchain_ollama": version("langchain-ollama"),
            "langchain_core": version("langchain-core")}


def configuracion_condicion(cfg, condicion):
    limite = {"libro_cerrado": 1, "libro_abierto": 1, "camino_fijo": 2}.get(condicion)
    if limite is None:
        return cfg
    return cfg | {"frenos": cfg["frenos"] | {
        "max_pasos": min(limite, cfg["frenos"]["max_pasos"])}}


def comprobar_identidad(first, manifest, case, condition, task_id):
    expected = {"tarea": task_id, "condicion": condition, "pregunta": case["pregunta"],
                "catalogo_sha256": manifest["catalogo_sha256"],
                "modelo": manifest["config"]["modelo"]["nombre"],
                "config": configuracion_condicion(manifest["config"], condition) | manifest["entorno"]}
    differences = [k for k, value in expected.items() if first.get(k) != value]
    if differences:
        raise ValueError(f"Traza ajena a la condición {condition} de {task_id}. Campos: {differences}")


def error_transitorio(eventos):
    if len(eventos) < 2 or eventos[-1][1]["estado"] != "error":
        return False
    error = eventos[-2][1]
    if error["evento"] != "error_modelo":
        return False
    if "reintentable" in error:
        return error["reintentable"] is True
    return error.get("motivo", "").startswith(("sin respuesta de ", "HTTP 408:", "HTTP 429:", "HTTP 5"))


def correr(args):
    cfg = config.cargar(args.config)
    catalogo = cargar_catalogo(args.catalogo)
    catalog_hash = huella(list(catalogo.values()))
    if args.fase == "prueba":
        frozen = leer(args.congelado)
        if frozen["tamano"] != args.catalogo or frozen["catalogo_sha256"] != catalog_hash:
            raise ValueError("El catálogo difiere del congelamiento")
        cases = frozen["tareas"]
        if huella(cases) != frozen["tareas_sha256"]:
            raise ValueError("Las tareas difieren del congelamiento")
        congelamiento = {k: frozen.get(k) for k in ("congelado_utc", "tareas_sha256", "catalogo_sha256")}
    else:
        cases = [preparar(t, catalogo) | {"formulacion": 0}
                 for t in (piloto() if args.fase == "piloto" else diagnostico())]
        congelamiento = None
    condiciones = args.condiciones.split(",")
    validas = {*CONDICIONES, "voto"}
    if set(condiciones) - validas or len(set(condiciones)) != len(condiciones):
        raise ValueError("Condiciones inválidas o repetidas")
    selected = set(args.solo.split(",")) if args.solo else {t["id"] for t in cases}
    if selected - {t["id"] for t in cases}:
        raise ValueError("Hay identificadores de tareas desconocidos")
    a_correr = [t for t in cases if t["id"] in selected and
                (args.formulacion is None or t["formulacion"] == args.formulacion)]
    if not a_correr:
        raise ValueError("La selección no contiene tareas con esa formulación")
    env = metadata(cfg["modelo"]["nombre"])
    sources = ["experimentar_comidas.py", "agente_comidas.py", "harness_comidas.py", "comidas.py", "modelo_comidas.py",
               "tareas_comidas.py", "preparar_anexo.py", "evaluar_comidas.py", "llm.py"]
    run_config = {"fase": args.fase, "catalogo": args.catalogo, "catalogo_sha256": catalog_hash,
                  "tareas_sha256": huella(cases), "config": cfg, "entorno": env, "congelamiento": congelamiento,
                  "codigo": {n: sha256((RAIZ / n).read_bytes()).hexdigest() for n in sources},
                  "tareas": cases}
    run = args.salida
    manifest = run / "manifiesto.json"
    if manifest.exists():
        if leer(manifest) != run_config:
            raise ValueError("Cambió el diseño o entorno de la corrida. Usá otra carpeta de salida.")
    else:
        guardar(manifest, run_config)
    # Intercalar condiciones por tarea facilita retomar los mismos pares tras una desconexión.
    for case in a_correr:
        task_id = f"{case['id']}-f{case['formulacion']}"
        for condition in condiciones:
            folder = run / condition
            final = folder / (task_id + ".jsonl")
            anterior = None
            if final.exists():
                problems = validar_archivo(final)
                if problems:
                    raise ValueError(f"Traza existente inválida: {final}. {problems}")
                eventos = leer_eventos(final)[0]
                comprobar_identidad(eventos[0][1], run_config, case, condition, task_id)
                if not (args.reintentar_errores and error_transitorio(eventos)):
                    continue
                anterior = final.read_bytes()
            cfg_tarea = configuracion_condicion(cfg, condition)
            partial = folder / ".parcial"
            log = Registro(partial, task_id, corrida=f"{run.name}/{condition}")
            log.evento("corrida_inicio", modelo=cfg["modelo"]["nombre"], config=cfg_tarea | env,
                       condicion=condition, pregunta=case["pregunta"], catalogo_sha256=catalog_hash)
            # Las soluciones ni sus metadatos entran al flujo de decisión.
            public = {k: v for k, v in case.items() if k in
                      ("pregunta", "inventario", "restricciones", "opciones_solver", "catalogo_entero",
                       "inventario_en_pregunta")}
            corrida = Corrida(cfg_tarea, log, chat=modelo_comidas.chat)
            estado, answer, motivo = ejecutar(corrida, catalogo, public, condition)
            log.evento("corrida_fin", estado=estado, respuesta=(json_text(answer) if answer is not None else None),
                       respuesta_estructurada=answer, motivo=motivo, pasos=corrida.pasos,
                       duracion_ms=round((time.monotonic() - corrida.inicio) * 1000))
            errors = validar_archivo(log.ruta)
            if errors:
                raise ValueError(f"Traza inválida en {log.ruta}: {errors}")
            if anterior is not None:
                archive = folder / "intentos_previos" / f"{task_id}-{time.time_ns()}.jsonl"
                archive.parent.mkdir(exist_ok=True)
                archive.write_bytes(anterior)
            log.ruta.replace(final)
            print(f"{condition} {task_id}: {estado} ({corrida.pasos} llamadas)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    freeze = commands.add_parser("congelar")
    freeze.add_argument("--catalogo", type=int, choices=(50, 100), required=True)
    freeze.add_argument("--salida", type=Path, required=True)
    batch = commands.add_parser("correr")
    batch.add_argument("--fase", choices=("piloto", "diagnostico", "prueba"), required=True)
    batch.add_argument("--catalogo", type=int, choices=(50, 100), default=50)
    batch.add_argument("--salida", type=Path, required=True)
    batch.add_argument("--congelado", type=Path, default=Path("tareas/congelado.json"))
    batch.add_argument("--condiciones", default=",".join(CONDICIONES))
    batch.add_argument("--config", type=Path, default=RAIZ / "config_comidas.toml")
    batch.add_argument("--solo", help="IDs separados por coma")
    batch.add_argument("--formulacion", type=int, choices=(0, 1, 2))
    batch.add_argument("--reintentar-errores", action="store_true",
                       help="Reintenta fallos transitorios de transporte y archiva el intento anterior")
    args = parser.parse_args()
    try:
        if args.command == "congelar":
            congelar(args.salida, args.catalogo)
            print(args.salida)
        else:
            correr(args)
    except (FileNotFoundError, llm.LLMError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
