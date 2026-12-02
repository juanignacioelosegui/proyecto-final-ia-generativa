"""Loop y frenos de composición de comidas."""
import json
import math
import queue
import threading
import time

import llm
from harness.loop import llamadas_en_texto

RECORDATORIO = ("No llamaste a ninguna herramienta. Si ya tenés la respuesta, llamá a terminar con "
                "respuesta y motivo: un número si la pregunta pide un número, la lista de porciones solo "
                "si pide un menú. Si los datos no alcanzan, llamá a terminar con respuesta null.")
ULTIMO_PASO = ("Este es tu último paso: llamá ahora a terminar con lo que sabés, o con respuesta null "
               "si los datos que juntaste no alcanzan.")


def json_text(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def validar(value, schema):
    kind = schema.get("type")
    types = {"string": str, "integer": int, "boolean": bool, "object": dict,
             "array": list, "null": type(None)}
    allowed = kind if isinstance(kind, list) else [kind] if kind else []
    if allowed and not any(
        type(value) is types.get(t) or (t == "number" and type(value) in (int, float))
        for t in allowed
    ):
        raise ValueError(f"Se esperaba {kind}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"Valor fuera de {schema['enum']}")
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        if set(schema.get("required", [])) - value.keys():
            raise ValueError("Faltan argumentos obligatorios")
        for key, item in value.items():
            if key not in properties and schema.get("additionalProperties") is False:
                raise ValueError(f"Argumento desconocido: {key}")
            validar(item, properties.get(key, {}))
    if isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", len(value)):
            raise ValueError("Cantidad de elementos inválida")
        for item in value:
            validar(item, schema.get("items", {}))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if type(value) is float and not math.isfinite(value):
            raise ValueError("Número no finito")
        if not schema.get("minimum", value) <= value <= schema.get("maximum", value):
            raise ValueError("Número fuera de rango")
    return value


def con_timeout(func, args, segundos):
    # Las herramientas son operaciones de lectura o cálculo. Si vencen, se descarta su resultado.
    result = queue.Queue(maxsize=1)

    def call():
        try:
            result.put((True, func(**args)))
        except Exception as exc:
            result.put((False, exc))

    threading.Thread(target=call, daemon=True).start()
    try:
        ok, value = result.get(timeout=segundos)
    except queue.Empty as exc:
        raise TimeoutError("La herramienta excedió el tiempo permitido") from exc
    if not ok:
        raise value
    return value


class Corrida:
    def __init__(self, config, registro, chat=None):
        self.config = config
        self.log = registro.evento
        self.chat = chat or llm.chat
        self.pasos = self.tokens = 0
        self.inicio = time.monotonic()
        self.razon_fin = None

    def freno(self):
        f = self.config["frenos"]
        if self.tokens >= f["max_tokens"]:
            return "tope_tokens"
        if self.pasos >= f["max_pasos"]:
            return "tope_pasos"
        if time.monotonic() - self.inicio >= f.get("max_seg", float("inf")):
            return "error"
        return None

    def llamar(self, mensajes, herramientas=None, formato=None, fase="actuar"):
        m = self.config["modelo"]
        f = self.config["frenos"]
        for intento in range(f.get("reintentos", 2) + 1):
            if estado := self.freno():
                return None, estado
            self.pasos += 1
            inicio = time.perf_counter()
            restante = f.get("max_seg", float("inf")) - (time.monotonic() - self.inicio)
            try:
                r = self.chat(
                    mensajes, modelo=m["nombre"], num_ctx=m["num_ctx"],
                    temperatura=m["temperatura"], semilla=m["semilla"], think=m["think"],
                    num_predict=min(m["num_predict"], f["max_tokens"] - self.tokens),
                    herramientas=herramientas, formato=formato,
                    timeout_s=max(0.01, min(m["timeout_s"], restante)),
                )
            except llm.LLMError as exc:
                desborde = isinstance(exc, llm.ContextOverflow)
                reintentable = not desborde and (exc.estado is None or exc.estado in (408, 429) or exc.estado >= 500)
                self.log("error_modelo", paso=self.pasos, fase=fase, motivo=str(exc),
                         estado_http=exc.estado, reintentable=reintentable,
                         duracion_ms=round((time.perf_counter() - inicio) * 1000))
                if desborde:
                    return None, "tope_tokens"
                if not reintentable or intento >= f.get("reintentos", 2) or self.freno():
                    return None, self.freno() or "error"
                self.log("reintento_modelo", paso=self.pasos, intento=intento + 1, motivo=str(exc))
                time.sleep(0.2 * (intento + 1))
                continue
            self.tokens += r.tokens_entrada + r.tokens_salida
            self.razon_fin = r.razon_fin
            self.log("llamada_modelo", paso=self.pasos, fase=fase, modelo=m["nombre"],
                     num_ctx=m["num_ctx"], tokens_entrada=r.tokens_entrada,
                     tokens_salida=r.tokens_salida, duracion_ms=r.duracion_ms,
                     mensaje=r.mensaje, razon_fin=r.razon_fin)
            if self.tokens > f["max_tokens"]:
                return None, "tope_tokens"
            return r.mensaje, None

    def herramienta(self, identificador, nombre, args_original, ejecutar):
        self.log("llamada_herramienta", paso=self.pasos, id=identificador,
                 nombre=nombre, argumentos=args_original if isinstance(args_original, (dict, str))
                 else json_text(args_original))
        start = time.perf_counter()
        try:
            value = ejecutar()
            if value is None or value == [] or value == {} or value == "":
                value = {"sin_resultados": True}
            body = json_text(value)
        except Exception as exc:
            value = {"error": f"{type(exc).__name__}: {exc}"}
            body = json_text(value)
        cap = self.config["contexto"]["tope_resultado_caracteres"]
        truncated = len(body) > cap
        if truncated:
            prefix = body[:max(0, cap - 45)]
            body = json_text({"truncado": True, "fragmento": prefix})
            while len(body) > cap and prefix:
                prefix = prefix[:max(0, len(prefix) - (len(body) - cap))]
                body = json_text({"truncado": True, "fragmento": prefix})
            if len(body) > cap:
                body = "{}" if cap >= 2 else ""
        ok = not (isinstance(value, dict) and ("error" in value or value.get("sin_resultados")))
        self.log("resultado_herramienta", paso=self.pasos, id=identificador, ok=ok,
                 truncado=truncated, caracteres=len(body), contenido=body,
                 duracion_ms=round((time.perf_counter() - start) * 1000))
        return body, value


def terminar(args):
    if not isinstance(args.get("motivo"), str) or not args["motivo"].strip():
        raise ValueError("Indicá un motivo explícito")
    value = args["respuesta"]
    if isinstance(value, str) and (not value.strip() or value.strip().lower() == "null"):
        raise ValueError("Usá null JSON para abstenerte y una respuesta no vacía en los demás casos")
    return value, args["motivo"]


def ciclo(corrida, mensajes, fichas, herramientas, validar_final=None):
    schemas = {f["function"]["name"]: f["function"]["parameters"] for f in fichas}
    ids_usados = set()
    # Después de un turno sin llamada, o en el último paso, solo se ofrece terminar. Igual que en el
    # loop del Mundial: el modelo suele tener la respuesta y la escribe en prosa.
    solo_terminar = [f for f in fichas if f["function"]["name"] == "terminar"]
    forzar_terminar = False
    while True:
        ultimo = corrida.pasos + 1 >= corrida.config["frenos"]["max_pasos"]
        if ultimo and solo_terminar and not forzar_terminar:
            mensajes.append({"role": "user", "content": ULTIMO_PASO})
        disponibles = solo_terminar if solo_terminar and (forzar_terminar or ultimo) else fichas
        mensaje, estado = corrida.llamar(mensajes, disponibles)
        if estado:
            return estado, None, None
        if corrida.razon_fin == "length":
            corrida.log("error_salida", paso=corrida.pasos, motivo="Salida cortada por num_predict")
            mensajes.append({"role": "user", "content":
                             "La salida anterior se cortó. Intentá una llamada más breve."})
            continue
        calls = mensaje.get("tool_calls") or []
        if not calls and (calls := llamadas_en_texto(str(mensaje.get("content") or ""))):
            corrida.log("llamadas_rescatadas", paso=corrida.pasos, cantidad=len(calls),
                        nombres=[str((c.get("function") or {}).get("name")) for c in calls])
        if not isinstance(calls, list) or not calls:
            corrida.log("error_salida", paso=corrida.pasos, motivo="Sin llamada a herramienta")
            mensajes.extend([{"role": "assistant", "content": str(mensaje.get("content", ""))},
                             {"role": "user", "content": RECORDATORIO}])
            forzar_terminar = True
            continue
        forzar_terminar = False
        preparados = []
        for index, raw in enumerate(calls):
            raw = raw if isinstance(raw, dict) else {}
            function = raw.get("function")
            function = function if isinstance(function, dict) else {}
            name = str(function.get("name") or "desconocida")
            args = function.get("arguments", {})
            cid = raw.get("id")
            if not isinstance(cid, str) or not cid or cid in ids_usados:
                cid = f"p{corrida.pasos}-{index}"
                while cid in ids_usados:
                    cid += "-"
            ids_usados.add(cid)
            try:
                parsed = json.loads(args) if isinstance(args, str) else args
            except ValueError:
                parsed = None
            preparados.append((cid, name, args, parsed))
        mensajes.append({"role": "assistant", "content": mensaje.get("content") or "",
                         "tool_calls": [{"id": cid, "type": "function",
                                         "function": {"name": n, "arguments": p if isinstance(p, dict) else {}}}
                                        for cid, n, _, p in preparados]})
        final = None
        for cid, name, args, parsed in preparados:
            def ejecutar():
                if name not in schemas:
                    raise ValueError(f"Herramienta desconocida: {name}")
                validar(parsed, schemas[name])
                if name == "terminar":
                    if len(preparados) != 1:
                        raise ValueError("Llamá terminar sola, después de recibir resultados")
                    value, motivo = terminar(parsed)
                    if validar_final and (error := validar_final(value)):
                        corrida.log("verificacion_rechazo", paso=corrida.pasos, motivo=error,
                                     propuesta=value)
                        return {"error": error}
                    return {"final": True, "respuesta": value, "motivo": motivo}
                return con_timeout(herramientas[name], parsed,
                                   corrida.config["frenos"].get("timeout_herramienta_s", 8))

            body, result = corrida.herramienta(cid, name, args, ejecutar)
            mensajes.append({"role": "tool", "tool_name": name, "name": name,
                             "tool_call_id": cid, "content": body})
            if name == "terminar" and isinstance(result, dict) and result.get("final"):
                final = result
        if final:
            answer = final["respuesta"]
            return ("negada" if answer is None else "respondida"), answer, final["motivo"]
