import json

from auditar_entrega import revisar_corrida
import consultar_comidas
import llm
from trazas.esquema import validar_archivo


def test_consulta_nueva_traza_la_validacion_de_un_menu(monkeypatch, tmp_path, capsys):
    menu = [{"fdc_id": i, "gramos": g} for i, g in ((2259794, 50), (2346384, 150), (1750340, 100))]

    def chat(messages, **opts):
        assert "Armá otro menú" in str(messages)
        assert "350" in str(messages)
        return llm.Respuesta({"role": "assistant", "content": "", "tool_calls": [{
            "id": "llamada", "function": {"name": "terminar", "arguments": {
                "respuesta": menu, "motivo": "Menú sobre el inventario de la sesión"
            }}
        }]}, 55, 20, 9, "stop")

    monkeypatch.setattr(consultar_comidas.modelo_comidas, "chat", chat)
    monkeypatch.setattr(consultar_comidas, "metadata", lambda _: {"modelo_digest": "test"})
    session = consultar_comidas.RAIZ / "colab" / "sesion_demo_comidas.json"
    monkeypatch.setattr("sys.argv", ["consultar_comidas.py", "-p", "Armá otro menú", "--condicion", "verifica",
                                     "--sesion", str(session), "--log", str(tmp_path)])
    assert consultar_comidas.main() == 0
    assert json.loads(capsys.readouterr().out)["respuesta"] == menu
    assert not validar_archivo(tmp_path / "libre.jsonl")
    assert revisar_corrida(tmp_path, ["libre", "falta"])["con_evidencia"] == 1
    assert revisar_corrida(tmp_path, ["libre", "falta"])["faltantes"] == 1
