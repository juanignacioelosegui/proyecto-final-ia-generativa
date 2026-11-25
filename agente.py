"""Bloque 1. Loop manual del Mundial sobre la API nativa de Ollama.

    uv run agente.py -p "¿Qué edad tenía el goleador del Mundial 1978 el día de la final?" --log trazas/mi_corrida
    uv run agente.py -p "..." --tarea mun-024 --log trazas/mi_corrida --config config.toml

El ciclo, el control de argumentos, los reintentos y las trazas están en harness.py.
Las herramientas, validadores y scripts de medición provienen del kit docente.
"""
import argparse
import sys
from pathlib import Path

import config as configuracion
import llm
from harness import Corrida, ciclo
from herramientas.mundial import FICHAS, HERRAMIENTAS
from trazas.registro import Registro, SinRegistro

RAIZ = Path(__file__).resolve().parent


def bucle(pregunta: str, config: dict, registro) -> tuple[str, str | None, int]:
    """Devuelve (estado, respuesta, pasos). Estados: respondida, negada, tope_pasos, tope_tokens, error."""
    corrida = Corrida(config, registro)
    mensajes = [
        {"role": "system", "content": (
            "Respondé preguntas sobre Mundiales usando solo la evidencia de las herramientas. "
            "Mirá los resultados y sus errores antes de decidir. Los nombres del catálogo están en inglés. "
            "Usá los filtros de partidos para buscar encuentros concretos y resumen para contar o sumar "
            "sobre todos los partidos elegidos sin recortar. "
            "Usá calcular para cuentas y edades. Llamá terminar sola con el dato exacto como texto breve "
            "y un motivo. Si falta el dato necesario, devolvé null JSON y explicá qué falta. "
            "Una consulta vacía o truncada por sí sola no demuestra ausencia."
        )},
        {"role": "user", "content": pregunta},
    ]
    estado, respuesta, motivo = ciclo(corrida, mensajes, FICHAS, HERRAMIENTAS)
    if motivo:
        registro.evento("motivo_final", motivo=motivo)
    return estado, respuesta, corrida.pasos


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
    registro.evento("corrida_inicio", modelo=modelo, config=config | entorno_del_servidor(modelo),
                    pregunta=argumentos.pregunta)
    try:
        estado, respuesta, pasos = bucle(argumentos.pregunta, config, registro)
    except (ValueError, OSError) as error:
        registro.evento("corrida_fin", estado="error", respuesta=None, pasos=0, motivo=str(error))
        print(error, file=sys.stderr)
        return 1
    registro.evento("corrida_fin", estado=estado, respuesta=respuesta, pasos=pasos)
    print(respuesta if respuesta is not None else f"({estado})")
    return int(estado == "error")


if __name__ == "__main__":
    sys.exit(main())
