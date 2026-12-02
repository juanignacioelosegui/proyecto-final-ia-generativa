"""Respuestas en texto dentro del loop de comidas: rescate y terminar forzado."""
import llm
from harness_comidas import Corrida, ciclo

FICHAS = [
    {"type": "function", "function": {"name": "calcular_totales", "parameters": {
        "type": "object", "properties": {"gramos": {"type": "number"}}, "required": ["gramos"]}}},
    {"type": "function", "function": {"name": "terminar", "parameters": {
        "type": "object", "properties": {"respuesta": {}, "motivo": {"type": "string"}},
        "required": ["respuesta", "motivo"]}}},
]
CONFIG = {"modelo": {"nombre": "qwen3:8b", "num_ctx": 8192, "temperatura": 0, "semilla": 42,
                     "think": False, "num_predict": 800, "timeout_s": 120},
          "frenos": {"max_pasos": 8, "max_tokens": 20000, "max_seg": 180, "reintentos": 0},
          "contexto": {"tope_resultado_caracteres": 4000}}


class Registro:
    def __init__(self):
        self.eventos = []

    def evento(self, tipo, /, **campos):
        self.eventos.append({"evento": tipo, **campos})


def chat_guionado(respuestas, ofrecidas):
    def chat(mensajes, herramientas=None, **_):
        ofrecidas.append([f["function"]["name"] for f in herramientas or []])
        return llm.Respuesta(mensaje=respuestas.pop(0), tokens_entrada=10, tokens_salida=5, duracion_ms=1)
    return chat


def texto(contenido):
    return {"role": "assistant", "content": contenido}


def llamada(nombre, argumentos):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"function": {"name": nombre, "arguments": argumentos}}]}


def correr(respuestas, max_pasos=8):
    ofrecidas, registro = [], Registro()
    config = CONFIG | {"frenos": CONFIG["frenos"] | {"max_pasos": max_pasos}}
    corrida = Corrida(config, registro, chat=chat_guionado(list(respuestas), ofrecidas))
    resultado = ciclo(corrida, [{"role": "user", "content": "?"}], FICHAS,
                      {"calcular_totales": lambda gramos: {"proteina_g": gramos / 10}})
    return resultado, ofrecidas, registro.eventos


def test_despues_de_texto_solo_se_ofrece_terminar_y_luego_vuelven_todas():
    resultado, ofrecidas, eventos = correr([
        texto("La proteína es 5,8 g."),
        llamada("terminar", {"respuesta": 5.8, "motivo": "calculado"}),
    ])
    assert resultado == ("respondida", 5.8, "calculado")
    assert ofrecidas == [["calcular_totales", "terminar"], ["terminar"]]
    assert [e["motivo"] for e in eventos if e["evento"] == "error_salida"] == ["Sin llamada a herramienta"]


def test_vuelven_todas_las_herramientas_despues_de_una_llamada_real():
    _, ofrecidas, _ = correr([
        texto("Necesito calcular."),
        llamada("calcular_totales", {"gramos": 50}),
        llamada("terminar", {"respuesta": 5, "motivo": "ok"}),
    ])
    assert ofrecidas == [["calcular_totales", "terminar"], ["terminar"], ["calcular_totales", "terminar"]]


def test_rescata_una_llamada_escrita_como_json_en_el_texto():
    resultado, _, eventos = correr([
        texto('{"name": "terminar", "arguments": {"respuesta": 12, "motivo": "dato"}}'),
    ])
    assert resultado == ("respondida", 12, "dato")
    assert any(e["evento"] == "llamadas_rescatadas" and e["nombres"] == ["terminar"] for e in eventos)
    assert not any(e["evento"] == "error_salida" for e in eventos)


def test_en_el_ultimo_paso_solo_se_ofrece_terminar():
    _, ofrecidas, _ = correr([
        llamada("calcular_totales", {"gramos": 10}),
        llamada("calcular_totales", {"gramos": 20}),
        llamada("terminar", {"respuesta": 2, "motivo": "ok"}),
    ], max_pasos=3)
    assert ofrecidas[-1] == ["terminar"] and ofrecidas[0] == ["calcular_totales", "terminar"]
