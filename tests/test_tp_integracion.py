import json
from argparse import Namespace

import pytest

import agente
import config
from evaluar_comidas import filas
from experimentar_comidas import correr
import llm
import modelo_comidas
from agente_comidas import ejecutar
from comidas import cargar_catalogo
from harness_comidas import Corrida
from tareas_comidas import piloto, puntuar
from tests.test_llm import servidor  # fixture HTTP del kit
from trazas.esquema import leer_eventos, validar_archivo
from trazas.registro import Registro


def call(name, args, id_="mismo-id"):
    return {"id": id_, "function": {"name": name, "arguments": args}}


def response(*calls):
    return llm.Respuesta({"role": "assistant", "content": "", "tool_calls": list(calls)},
                         120, 20, 10, "stop")


def test_mundial_recupera_llamadas_rotas_y_usa_datos_reales(monkeypatch, tmp_path):
    replies = iter([
        response(call("goleadores", '{"torneo":'), call("no_existe", {})),
        response(call("goleadores", {"torneo": 1978})),
        response(call("terminar", {"respuesta": "Mario Kempes", "motivo": "Ranking de 1978"})),
    ])
    received = []

    def chat(messages, **kwargs):
        received.append(list(messages))
        return next(replies)

    monkeypatch.setattr(llm, "chat", chat)
    cfg = config.cargar()
    log = Registro(tmp_path, "mundial")
    log.evento("corrida_inicio", modelo="qwen3:8b", config=cfg)
    estado, answer, pasos = agente.bucle("¿Quién fue el goleador de 1978?", cfg, log)
    log.evento("corrida_fin", estado=estado, respuesta=answer, pasos=pasos)
    assert (estado, answer, pasos) == ("respondida", "Mario Kempes", 3)
    assert validar_archivo(log.ruta) == []
    assert len([m for m in received[-1] if m["role"] == "tool"]) == 3
    assert "Kempes" in received[-1][-1]["content"]


def test_b_rechaza_menu_del_piloto_y_devuelve_el_error_al_modelo(tmp_path):
    catalog = cargar_catalogo(50)
    case = piloto()[2]
    invalid = [{"fdc_id": i, "gramos": 150} for i in (2259794, 2346384, 1750340)]
    valid = [{"fdc_id": i, "gramos": g} for i, g in ((2259794, 50), (2346384, 150), (1750340, 100))]
    for cond in ("base", "verifica"):
        replies = iter([response(call("terminar", {"respuesta": m, "motivo": "Menú propuesto"}))
                        for m in (invalid, valid)])
        prompts = []

        def chat(mensajes, **_):
            prompts.append(list(mensajes))
            return next(replies)

        cfg = config.cargar(config.CONFIG.with_name("config_comidas.toml"))
        log = Registro(tmp_path, cond)
        log.evento("corrida_inicio", modelo="qwen3:8b", config=cfg)
        run = Corrida(cfg, log, chat)
        state, answer, reason = ejecutar(run, catalog, case, cond)
        log.evento("corrida_fin", estado=state, respuesta=json.dumps(answer), pasos=run.pasos)
        assert validar_archivo(log.ruta) == []
        assert puntuar(case, catalog, state, answer, reason)[0] == (cond == "verifica")
        if cond == "verifica":
            assert "392.1" in prompts[1][-1]["content"]
            assert any(e["evento"] == "verificacion_rechazo" for _, e in leer_eventos(log.ruta)[0])


def test_langchain_con_api_nativa_falsa_preserva_herramientas_y_contexto(servidor):
    pytest.importorskip("langchain_ollama")
    from comidas import FICHAS
    servidor.respuesta = (200, {
        "model": "qwen3:8b", "done": True, "done_reason": "stop",
        "message": {"role": "assistant", "content": "", "tool_calls": [
            {"function": {"name": "consultar_nutrientes", "arguments": {"ids": [2259794]}}}]},
        "prompt_eval_count": 100, "eval_count": 20,
    })
    result = modelo_comidas.chat([{"role": "user", "content": "?"}], modelo="qwen3:8b",
                                 num_ctx=8192, temperatura=0, semilla=42, think=False,
                                 num_predict=800, herramientas=FICHAS)
    assert result.tokens_entrada == 100 and result.tokens_salida == 20
    assert result.mensaje["tool_calls"][0]["function"]["arguments"] == {"ids": [2259794]}
    [pedido] = servidor.recibidos
    assert pedido["options"]["num_ctx"] == 8192
    assert pedido["think"] is False and pedido["truncate"] is False
    assert {f["function"]["name"] for f in pedido["tools"]} == {f["function"]["name"] for f in FICHAS}


def test_correr_y_reanudar_libro_abierto_con_evaluacion(servidor, tmp_path):
    pytest.importorskip("langchain_ollama")
    servidor.respuesta = (200, {
        "model": "qwen3:8b", "done": True, "done_reason": "stop",
        "message": {"role": "assistant", "content": '{"respuesta":null,"motivo":"Falta la proporción"}'},
        "prompt_eval_count": 3300, "eval_count": 21,
    })
    args = Namespace(config=config.CONFIG.with_name("config_comidas.toml"), catalogo=50,
                     fase="diagnostico", condiciones="libro_abierto", solo="D5",
                     salida=tmp_path, formulacion=None, reintentar_errores=False)
    correr(args)
    correr(args)
    assert len(servidor.recibidos) == 1
    prompt = servidor.recibidos[0]["messages"][-1]["content"]
    assert prompt.count('"fdc_id":') == 50
    [row] = list(filas(tmp_path))
    assert row["resultado"] == "abstencion_correcta" and row["tokens"] == 3321
