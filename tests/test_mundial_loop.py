"""Regresiones del loop sobre datos reales del Mundial con respuestas Ollama guionadas."""
import agente
import config
import llm
from tests.ayudas import leer
from trazas import esquema
from trazas.registro import Registro


def _respuesta(nombre, argumentos, razon_fin="stop"):
    return llm.Respuesta({
        "role": "assistant", "content": "",
        "tool_calls": [{"function": {"name": nombre, "arguments": argumentos}}],
    }, 24, 12, 9, razon_fin)


def _corrida(monkeypatch, tmp_path, pregunta, respuestas, opciones=None):
    respuestas = iter(respuestas)
    mensajes_modelo = []

    def guion(mensajes, **kwargs):
        mensajes_modelo.append(list(mensajes))
        respuesta = next(respuestas)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta

    monkeypatch.setattr(llm, "chat", guion)
    cfg = config.cargar()
    cfg["frenos"].update(opciones or {})
    registro = Registro(tmp_path, "mundial")
    registro.evento("corrida_inicio", modelo="qwen3:8b", config=cfg, pregunta=pregunta)
    estado, respuesta, pasos = agente.bucle(pregunta, cfg, registro)
    registro.evento("corrida_fin", estado=estado, respuesta=respuesta, pasos=pasos)
    assert not esquema.validar_archivo(registro.ruta)
    return leer(registro.ruta), mensajes_modelo


def test_edad_de_kempes_encadena_sql_y_fechas(herramientas_con_db, monkeypatch, tmp_path):
    # Calienta la base en un hilo distinto del que ejecutará las herramientas. Un caché global
    # de conexiones SQLite vuelve imposible la cadena bajo el timeout por herramienta.
    assert herramientas_con_db.buscar_torneos(anio=1978)[0]["final"] == "1978-06-25"
    eventos, mensajes = _corrida(
        monkeypatch, tmp_path, "¿Qué edad tenía el goleador del Mundial 1978 el día de la final?", [
            _respuesta("goleadores", '{"torneo":1978,"n":1}'),
            _respuesta("buscar_jugador", {"nombre": "Mario Kempes"}),
            _respuesta("buscar_torneos", {"anio": 1978}),
            _respuesta("calcular", {"expresion": "1978-06-25 - 1954-07-15"}),
            _respuesta("terminar", {"respuesta": "23", "motivo": "La diferencia da 23 años cumplidos."}),
        ],
    )
    assert eventos[-1]["respuesta"] == "23"
    assert all(e["ok"] for e in eventos if e["evento"] == "resultado_herramienta")
    assert mensajes[1][-2]["tool_calls"][0]["function"]["arguments"] == {"torneo": 1978, "n": 1}
    assert "1954-07-15" in mensajes[2][-1]["content"]


def test_abstencion_registra_que_el_anio_no_esta_en_la_base(herramientas_con_db, monkeypatch, tmp_path):
    eventos, _ = _corrida(monkeypatch, tmp_path, "¿Quién ganó el Mundial femenino de 2023?", [
        _respuesta("buscar_torneos", {"anio": 2023, "femenino": True}),
        _respuesta("terminar", {"respuesta": None, "motivo": "La base femenina llega hasta 2019."}),
    ])
    evidencia = next(e for e in eventos if e["evento"] == "resultado_herramienta")
    assert '"anios_disponibles":' in evidencia["contenido"] and "2019" in evidencia["contenido"]
    assert eventos[-1]["estado"] == "negada" and eventos[-1]["respuesta"] is None
    assert any("2019" in e.get("motivo", "") for e in eventos)


def test_resumen_evita_perder_partidos_por_recorte(herramientas_con_db, monkeypatch, tmp_path):
    eventos, mensajes = _corrida(monkeypatch, tmp_path, "¿Cuántos partidos tuvo el Mundial 1986?", [
        _respuesta("partidos", {"torneo": 1986}),
        _respuesta("partidos", {"torneo": 1986, "resumen": True}),
        _respuesta("terminar", {"respuesta": "52", "motivo": "El resumen encontró 52 partidos."}),
    ])
    primera, segunda, _ = [e for e in eventos if e["evento"] == "resultado_herramienta"]
    assert primera["truncado"] and not segunda["truncado"]
    assert '"partidos":52' in mensajes[2][-1]["content"]
    assert herramientas_con_db.partidos(2022, resumen=True)["definidos_por_penales"] == 5
    assert herramientas_con_db.partidos(1998, seleccion="France", resumen=True)["goles_seleccion_sin_desempate"] == 15
    assert herramientas_con_db.partidos(2022, etapa="final")[0]["fecha"] == "2022-12-18"


def test_recupera_longitud_y_falla_de_servidor_sin_aceptar_final_parcial(monkeypatch, tmp_path):
    eventos, _ = _corrida(monkeypatch, tmp_path, "Pregunta de prueba", [
        llm.LLMError("falla transitoria", estado=503),
        _respuesta("terminar", {"respuesta": "13", "motivo": "parcial"}, razon_fin="length"),
        _respuesta("terminar", {"respuesta": None, "motivo": "Falta evidencia."}),
    ], {"max_pasos": 3})
    assert any(e["evento"] == "reintento_modelo" for e in eventos)
    assert any("num_predict" in e.get("motivo", "") for e in eventos)
    assert len([e for e in eventos if e["evento"] == "llamada_herramienta"]) == 1
    assert eventos[-1]["estado"] == "negada" and eventos[-1]["pasos"] == 3
