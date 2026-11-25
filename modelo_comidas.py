"""Adaptador LangChain del Bloque 2. Conserva los contadores nativos de Ollama."""
from time import perf_counter
import json

import llm


def chat(mensajes, *, modelo, num_ctx, temperatura, semilla, think, num_predict,
         herramientas=None, formato=None, timeout_s=300):
    import httpx
    from langchain_core.exceptions import OutputParserException
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
    from langchain_ollama import ChatOllama
    from langsmith import tracing_context
    from ollama import ResponseError
    from pydantic import ValidationError

    def completar_contrato(request):
        if request.method == "POST" and request.url.path.endswith("/api/chat"):
            body = json.loads(request.content)
            # LangChain delega la solicitud al SDK de Ollama, que omite ciertas
            # restricciones del esquema de herramientas cuando serializa.
            if herramientas:
                body["tools"] = herramientas
            body["truncate"] = False
            encoded = json.dumps(body).encode()
            request.stream = httpx.ByteStream(encoded)
            request.headers["content-length"] = str(len(encoded))

    model = ChatOllama(model=modelo, base_url=llm.host(), num_ctx=num_ctx, temperature=temperatura,
                       seed=semilla, reasoning=think, num_predict=num_predict, format=formato,
                       client_kwargs={"timeout": timeout_s, "event_hooks": {"request": [completar_contrato]}})
    inputs = []
    for message in mensajes:
        content = message["content"]
        if message["role"] == "assistant":
            calls = [{"id": c["id"], "name": c["function"]["name"], "args": c["function"]["arguments"]}
                     for c in message.get("tool_calls", [])]
            inputs.append(AIMessage(content=content, tool_calls=calls))
        elif message["role"] == "tool":
            inputs.append(ToolMessage(content=content, name=message["tool_name"],
                                      tool_call_id=message["tool_call_id"]))
        else:
            kind = SystemMessage if message["role"] == "system" else HumanMessage
            inputs.append(kind(content=content))
    start = perf_counter()
    try:
        runnable = model.bind_tools(herramientas) if herramientas else model
        with tracing_context(enabled=False):
            # El mismo modo no streaming que en el piloto y el Bloque 1.
            message = runnable.invoke(inputs, stream=False)
    except ResponseError as exc:
        description = str(exc).casefold()
        error = llm.ContextOverflow if any(s in description for s in ("context size", "context length")) else llm.LLMError
        raise error(str(exc), exc.status_code) from exc
    except (httpx.HTTPError, ConnectionError, TimeoutError) as exc:
        raise llm.LLMError(str(exc)) from exc
    except (ValidationError, OutputParserException, json.JSONDecodeError) as exc:
        # El SDK puede rechazar una respuesta antes de que el loop vea sus argumentos.
        detail = str(exc).splitlines()[0][:300]
        raise llm.LLMError(f"Respuesta inválida de Ollama: {detail}", 502) from exc
    usage = message.usage_metadata
    if not usage:
        raise llm.LLMError("Ollama no informó los contadores de tokens")
    calls = [{"id": c.get("id"), "function": {"name": c.get("name"), "arguments": c.get("args")}}
             for c in [*message.tool_calls, *message.invalid_tool_calls]]
    return llm.Respuesta({"role": "assistant", "content": message.content, "tool_calls": calls},
                         usage["input_tokens"], usage["output_tokens"],
                         round((perf_counter() - start) * 1000), message.response_metadata.get("done_reason"))
