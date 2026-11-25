"""Una llamada al modelo por la API nativa de Ollama.

Es plomería: manda `num_ctx` en cada llamada, pide que falle en lugar de recortar el prompt en
silencio, y devuelve los contadores del servidor. No reintenta ni decide qué hacer con un error:
los reintentos y la política ante fallas son del loop.
"""
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


class LLMError(RuntimeError):
    """El servidor no respondió, o respondió con un error."""

    def __init__(self, mensaje: str, estado: int | None = None):
        super().__init__(mensaje)
        self.estado = estado


class ContextOverflow(LLMError):
    """El prompt no entra en `num_ctx`."""


@dataclass
class Respuesta:
    mensaje: dict
    tokens_entrada: int
    tokens_salida: int
    duracion_ms: int
    razon_fin: str | None = None   # lo que informa el servidor: «stop», o «length» si se cortó por num_predict


def host() -> str:
    valor = os.environ.get("OLLAMA_HOST", "127.0.0.1:11434")
    return valor if valor.startswith("http") else f"http://{valor}"


def _constante_invalida(texto: str):
    raise ValueError(f"constante ajena a JSON: {texto}")


def _leer_objeto(respuesta, ruta: str) -> dict:
    try:
        datos = json.loads(respuesta.read(), parse_constant=_constante_invalida)
    except (ValueError, UnicodeError) as error:
        raise LLMError(f"Ollama devolvió JSON inválido en {ruta}: {error}") from error
    if not isinstance(datos, dict):
        raise LLMError(f"Ollama devolvió una respuesta que no es un objeto en {ruta}")
    return datos


def _post(ruta: str, cuerpo: dict, timeout_s: float) -> dict:
    pedido = urllib.request.Request(host() + ruta, data=json.dumps(cuerpo).encode(),
                                    headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=timeout_s) as respuesta:
            return _leer_objeto(respuesta, ruta)
    except urllib.error.HTTPError as error:
        texto = error.read().decode("utf-8", errors="replace")
        clase = ContextOverflow if "exceeds the available context size" in texto else LLMError
        raise clase(f"HTTP {error.code}: {texto[:300]}", error.code) from error
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise LLMError(f"sin respuesta de {host()}: {error}") from error


def chat(mensajes: list[dict], *, modelo: str, num_ctx: int, temperatura: float = 0, semilla: int = 1337,
         think: bool = False, num_predict: int = 800, herramientas: list[dict] | None = None,
         formato: dict | None = None, timeout_s: float = 300) -> Respuesta:
    """`formato` es un esquema JSON: el servidor restringe la salida para que lo cumpla."""
    cuerpo = {"model": modelo, "messages": mensajes, "stream": False, "think": think, "truncate": False,
              "options": {"num_ctx": num_ctx, "temperature": temperatura, "seed": semilla,
                          "num_predict": num_predict}}
    if herramientas:
        cuerpo["tools"] = herramientas
    if formato:
        cuerpo["format"] = formato
    inicio = time.perf_counter()
    datos = _post("/api/chat", cuerpo, timeout_s)
    duracion_ms = round((time.perf_counter() - inicio) * 1000)
    mensaje = datos.get("message")
    entrada, salida = datos.get("prompt_eval_count"), datos.get("eval_count")
    if not isinstance(mensaje, dict) or any(type(n) is not int or n < 0 for n in (entrada, salida)):
        raise LLMError(f"la respuesta no trae un mensaje y contadores de tokens válidos: {sorted(datos)}")
    return Respuesta(mensaje, entrada, salida, duracion_ms, datos.get("done_reason"))


def _get(ruta: str) -> dict:
    try:
        with urllib.request.urlopen(host() + ruta, timeout=5) as respuesta:
            return _leer_objeto(respuesta, ruta)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise LLMError(f"no pude leer {ruta} de {host()}: {error}") from error


def version() -> str:
    valor = _get("/api/version").get("version")
    if not isinstance(valor, str) or not valor:
        raise LLMError("Ollama no informó una versión válida")
    return valor


def digest(modelo: str) -> str | None:
    """El digest del modelo descargado, o None si el servidor no lo tiene."""
    modelos = _get("/api/tags").get("models")
    if not isinstance(modelos, list):
        raise LLMError("Ollama no informó una lista de modelos válida")
    for item in modelos:
        if isinstance(item, dict) and item.get("name") == modelo:
            valor = item.get("digest")
            if isinstance(valor, str) and valor:
                return valor
            raise LLMError(f"Ollama no informó el digest de {modelo}")
    return None
