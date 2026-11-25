"""Agente del Mundial con el loop manual de herramientas sobre Ollama.

    uv run agente.py -p "¿Cuántos goles hizo Messi en el Mundial 2014?" --log trazas/ensayo_mundial
    uv run agente.py -p "..." --tarea mun-024 --log trazas/ensayo_mundial --config config.toml

Lee la configuración y registra el entorno y el resultado de cada corrida.
"""
import argparse
import sys
from pathlib import Path

import config as configuracion
import llm
from harness import loop
from herramientas.mundial import FICHAS, HERRAMIENTAS
from trazas.registro import Registro, SinRegistro

RAIZ = Path(__file__).resolve().parent


SISTEMA = """Sos un agente que responde preguntas sobre los Mundiales de fútbol usando SOLO los datos \
que devuelven las herramientas (la Fjelstul World Cup Database). No uses lo que sabés de memoria: \
todo dato de la respuesta tiene que haber salido de una herramienta.

Reglas:
- Los nombres de selecciones y países están en inglés (Argentina, West Germany, United States).
- Si una búsqueda de jugador es ambigua, elegí el candidato por su id (P-xxxxx) y volvé a llamar con el id.
- Para cualquier cuenta (sumas, restas, edades, diferencias de fechas) usá calcular; no hagas cuentas de cabeza.
- Para contar elementos de una lista larga, usá el campo total_elementos si aparece.
- Cuando tengas la respuesta, llamá a terminar(respuesta, motivo) con la respuesta en el formato que pide la pregunta.
- Si los datos de las herramientas no alcanzan para responder (el dato no existe en la base, o el torneo \
o el jugador no están), llamá a terminar con respuesta null y un motivo que diga qué dato falta. \
Nunca inventes una respuesta."""


def bucle(pregunta: str, config: dict, registro) -> tuple[str, str | None, int]:
    """Devuelve (estado, respuesta, pasos). Estados: respondida, negada, tope_pasos, tope_tokens, error."""
    return loop.correr(pregunta, config, registro, sistema=SISTEMA, fichas=FICHAS,
                       herramientas=HERRAMIENTAS, chat=llm.chat)


def entorno_del_servidor(modelo: str) -> dict:
    """La versión de Ollama y el digest del modelo; null si el servidor no responde."""
    try:
        return {"ollama_version": llm.version(), "modelo_digest": llm.digest(modelo)}
    except llm.LLMError:
        return {"ollama_version": None, "modelo_digest": None}


def main() -> int:
    parser = argparse.ArgumentParser(description="Responde una pregunta sobre los Mundiales con herramientas.")
    parser.add_argument("-p", "--pregunta", required=True)
    parser.add_argument("--tarea", help="id de la tarea, para la traza")
    parser.add_argument("--log", type=Path, help="carpeta de trazas; sin esto no se escribe ninguna")
    parser.add_argument("--config", type=Path, default=configuracion.CONFIG)
    argumentos = parser.parse_args()

    config = configuracion.cargar(argumentos.config)
    registro = Registro(argumentos.log, argumentos.tarea) if argumentos.log else SinRegistro()
    modelo = config["modelo"]["nombre"]
    registro.evento("corrida_inicio", modelo=modelo, config=config | entorno_del_servidor(modelo))
    try:
        estado, respuesta, pasos = bucle(argumentos.pregunta, config, registro)
    except Exception as error:   # noqa: BLE001 — un bug del harness igual cierra la traza
        registro.evento("corrida_fin", estado="error", respuesta=None, pasos=0,
                        motivo=f"{type(error).__name__}: {error}")
        print(error, file=sys.stderr)
        return 1
    registro.evento("corrida_fin", estado=estado, respuesta=respuesta, pasos=pasos)
    print(respuesta if respuesta is not None else f"({estado})")
    return int(estado == "error")


if __name__ == "__main__":
    sys.exit(main())
