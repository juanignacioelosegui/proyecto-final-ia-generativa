"""La línea de base a libro cerrado: las mismas tareas, el modelo sin herramientas.

    uv run libro_cerrado.py --corrida trazas/libro_cerrado
    uv run libro_cerrado.py --corrida trazas/libro_cerrado --reanudar
    uv run evaluar.py --corrida trazas/libro_cerrado

Escribe trazas con el mismo esquema que el agente, así que `evaluar.py` las puntúa igual. Sirve para
saber cuánto del Mundial ya sabe el modelo: lo que el agente compra es la respuesta correcta, con
datos que se pueden verificar, y un «los datos no alcanzan» en lugar de una invención.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import llm
from evaluar import normalizar
from tareas.formato import pregunta_con_formato
from trazas import esquema
from trazas.registro import Registro

RAIZ = Path(__file__).resolve().parent
TAREAS = RAIZ / "tareas" / "mundial_publicas.json"
SISTEMA = ("Contestás preguntas sobre los Mundiales de fútbol, de memoria y sin herramientas. "
           "Si no lo sabés o no se puede saber, respondé exactamente: NO SE.")
NO_SE = {"no se", "null"}


def _config(num_ctx: int, temperatura: float, semilla: int, num_predict: int, entorno: dict | None) -> dict:
    return {"num_ctx": num_ctx, "temperatura": temperatura, "semilla": semilla, "think": False,
            "num_predict": num_predict, "linea_de_base": "libro_cerrado"} | (entorno or {})


def responder_tarea(tarea: dict, carpeta: Path, *, modelo: str, num_ctx: int, num_predict: int = 200,
                    temperatura: float = 0, semilla: int = 1337, entorno: dict | None = None, chat=None) -> str:
    """Escribe la traza de una tarea y devuelve el estado final."""
    registro = Registro(carpeta, tarea["id"])
    config = _config(num_ctx, temperatura, semilla, num_predict, entorno)
    pregunta = pregunta_con_formato(tarea)
    registro.evento("corrida_inicio", modelo=modelo, config=config, pregunta=pregunta)
    mensajes = [{"role": "system", "content": SISTEMA}, {"role": "user", "content": pregunta}]
    chat = llm.chat if chat is None else chat
    inicio = time.perf_counter()
    try:
        respuesta = chat(mensajes, modelo=modelo, num_ctx=num_ctx, temperatura=temperatura, semilla=semilla,
                         think=False, num_predict=num_predict)
    except llm.LLMError as error:
        registro.evento("error_modelo", paso=1, fase="libro_cerrado", motivo=str(error),
                        duracion_ms=round((time.perf_counter() - inicio) * 1000))
        registro.evento("corrida_fin", estado="error", respuesta=None, pasos=1, motivo=str(error))
        return "error"
    registro.evento("llamada_modelo", paso=1, modelo=modelo, num_ctx=num_ctx,
                    tokens_entrada=respuesta.tokens_entrada, tokens_salida=respuesta.tokens_salida,
                    duracion_ms=respuesta.duracion_ms, mensaje=respuesta.mensaje, razon_fin=respuesta.razon_fin)
    contenido = respuesta.mensaje.get("content")
    texto = contenido.strip() if isinstance(contenido, str) else ""
    if not texto or respuesta.razon_fin == "length":
        registro.evento("corrida_fin", estado="error", respuesta=None, pasos=1, motivo="Salida vacía o truncada")
        return "error"
    if normalizar(texto) in NO_SE:
        registro.evento("corrida_fin", estado="negada", respuesta=None, pasos=1)
        return "negada"
    registro.evento("corrida_fin", estado="respondida", respuesta=texto, pasos=1)
    return "respondida"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--corrida", type=Path, default=RAIZ / "trazas" / "libro_cerrado")
    parser.add_argument("--tareas", type=Path, default=TAREAS)
    parser.add_argument("--modelo", default="qwen3:8b")
    parser.add_argument("--num-ctx", type=int, default=8192)
    parser.add_argument("--solo", help="ids separados por coma")
    parser.add_argument("--reanudar", action="store_true", help="saltea tareas con traza válida de esta condición")
    argumentos = parser.parse_args()
    tareas = json.loads(argumentos.tareas.read_text(encoding="utf-8"))
    if argumentos.solo:
        pedidas = set(argumentos.solo.split(","))
        desconocidas = pedidas - {t["id"] for t in tareas}
        if desconocidas:
            sys.exit(f"Tareas que no existen: {sorted(desconocidas)}")
        tareas = [t for t in tareas if t["id"] in pedidas]
    entorno = {"ollama_version": llm.version(), "modelo_digest": llm.digest(argumentos.modelo)}
    if not entorno["modelo_digest"]:
        sys.exit(f"Descargá primero el modelo con: ollama pull {argumentos.modelo}")
    print(f"Ollama {entorno['ollama_version']} · {argumentos.modelo} · num_ctx {argumentos.num_ctx}")
    config = _config(argumentos.num_ctx, 0, 1337, 200, entorno)
    for tarea in tareas:
        ruta = argumentos.corrida / f"{tarea['id']}.jsonl"
        if argumentos.reanudar and ruta.exists() and not esquema.validar_archivo(ruta):
            primero = esquema.leer_eventos(ruta)[0][0][1]
            if (primero.get("modelo") != argumentos.modelo or primero.get("config") != config
                    or primero.get("pregunta") != pregunta_con_formato(tarea)):
                sys.exit(f"La traza {ruta} corresponde a otra condición. Elegí una carpeta de corrida nueva.")
            print(f"{tarea['id']}  ya tiene traza válida, se saltea")
            continue
        estado = responder_tarea(tarea, argumentos.corrida, modelo=argumentos.modelo, num_ctx=argumentos.num_ctx,
                                 entorno=entorno)
        print(f"{tarea['id']}  {estado}")
    print(f"\nPuntuar: uv run evaluar.py --corrida {argumentos.corrida}")


if __name__ == "__main__":
    try:
        main()
    except llm.LLMError as error:
        sys.exit(f"No pude hablar con Ollama: {error}")
