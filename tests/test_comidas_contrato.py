import json

import pytest

import config
import llm
import modelo_comidas
from agente_comidas import buscar_menu_fijo, candidatos_fijos, ejecutar
from comidas import FICHAS, Sesion, contexto
from harness_comidas import Corrida
from tests.test_llm import servidor


def alimento(i, kcal, proteina):
    return {"fdc_id": i, "descripcion": f"Alimento de prueba {i}",
            "kcal_100g": kcal, "proteina_g_100g": proteina}


def test_busqueda_ordenada_pagina_y_filtra_antes_de_rankear():
    session = Sesion({1: alimento(1, 105, 8), 2: alimento(2, 200, 30), 3: alimento(3, 100, 20),
                      4: alimento(4, None, 10), 5: alimento(5, 1, 1)},
                     {"inventario": {"1": 150, "2": 150, "3": 100, "4": 150, "5": 40}})
    page = session.buscar_alimentos("", limite=2, orden="densidad_proteica", solo_disponibles=True)
    assert [row["fdc_id"] for row in page["candidatos"]] == [3, 2]
    assert page["total"] == 4 and page["siguiente"] == 2
    last = session.buscar_alimentos("", limite=2, desde=page["siguiente"],
                                   orden="densidad_proteica", solo_disponibles=True)
    assert [row["fdc_id"] for row in last["candidatos"]] == [1, 4]
    assert last["siguiente"] is None and "proteina_g_100g" not in last["candidatos"][0]


def test_camino_fijo_considera_pisos_de_energia_y_preserva_fijos():
    catalog = {i: alimento(i, 60 + i, 4) for i in range(1, 20)}
    catalog[20] = alimento(20, 350, 24)
    tarea = {"inventario": {str(i): 150 for i in catalog},
             "restricciones": {"min": {"kcal": 305, "proteina_g": 20}},
             "opciones_solver": {"fixed": {"10": 50}, "minimum_items": 2, "maximum_items": 2}}
    session = Sesion(catalog, tarea)
    candidates = candidatos_fijos(session, {10})
    result = buscar_menu_fijo(session, candidates)
    assert 20 in candidates
    assert not result["inventario_explorado"]
    assert result["propuesta"]["porciones"] == [{"fdc_id": 10, "gramos": 50},
                                              {"fdc_id": 20, "gramos": 100}]
    assert session.validar_comida(result["propuesta"]["porciones"])["estado"] == "valida"


def test_busqueda_parcial_o_sin_datos_no_certifica_inviabilidad():
    catalog = {1: alimento(1, 90, 5), 2: alimento(2, None, 8)}
    tarea = {"inventario": {"1": 150, "2": 150},
             "restricciones": {"min": {"kcal": 300}}}
    sesion = Sesion(catalog, tarea)
    partial = buscar_menu_fijo(sesion, [1])
    assert not partial["inventario_explorado"] and not partial["sin_combinacion_demostrada"]
    incomplete = buscar_menu_fijo(sesion, [1, 2])
    assert incomplete["inventario_explorado"] and incomplete["ids_con_datos_faltantes"] == [2]
    assert not incomplete["sin_combinacion_demostrada"]
    assert buscar_menu_fijo(Sesion(catalog, tarea | {"inventario": {"1": 150}}),
                           [1])["sin_combinacion_demostrada"]


def finalizar(respuesta):
    return llm.Respuesta({"role": "assistant", "content": "", "tool_calls": [{
        "id": "final", "function": {"name": "terminar", "arguments": {
            "respuesta": respuesta, "motivo": "A partir del inventario del ejemplo."}}}]},
        100, 10, 3)


def test_error_de_formato_comun_no_cuenta_como_rechazo_del_verificador():
    class Log:
        def __init__(self):
            self.events = []

        def evento(self, name, **fields):
            self.events.append((name, fields))

    catalog = {1: alimento(1, 120, 20)}
    tarea = {"pregunta": "Elegí una porción del alimento de prueba 1 con al menos 10 g de proteína.",
             "restricciones": {"min": {"proteina_g": 10}},
             "inventario": {"1": 150}, "inventario_en_pregunta": True}
    assert '"1":150' not in contexto(tarea)
    for condicion in ("base", "verifica"):
        cfg = config.cargar(config.CONFIG.with_name("config_comidas.toml"))
        log = Log()
        valid_menu = [{"fdc_id": 1, "gramos": 50}]
        replies = iter((finalizar("Un menú sin estructura"), finalizar(valid_menu)))
        corrida = Corrida(cfg, log, lambda mensajes, **_: next(replies))
        assert ejecutar(corrida, catalog, tarea, condicion)[:2] == ("respondida", valid_menu)
        assert any(name == "resultado_herramienta" and not e["ok"] for name, e in log.events)
        assert sum(name == "verificacion_menu" for name, _ in log.events) == (condicion == "verifica")
        assert all(name != "verificacion_rechazo" for name, _ in log.events)


def test_adaptador_envia_esquema_completo_y_reconoce_json_invalido(servidor):
    pytest.importorskip("langchain_ollama")
    servidor.respuesta = (200, {"model": "qwen3:8b", "done": True,
                                "message": {"role": "assistant", "content": "hola"},
                                "prompt_eval_count": 100, "eval_count": 10})
    opts = dict(modelo="qwen3:8b", num_ctx=8192, temperatura=0, semilla=42, think=False,
                num_predict=800, herramientas=FICHAS)
    mensajes = [{"role": "user", "content": "?"}]
    modelo_comidas.chat(mensajes, **opts)
    [request] = servidor.recibidos
    assert request["tools"] == FICHAS
    assert request["stream"] is False and request["truncate"] is False

    servidor.respuesta = (200, "json roto")
    with pytest.raises(llm.LLMError, match="Respuesta inválida de Ollama"):
        modelo_comidas.chat(mensajes, **opts)
