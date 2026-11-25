import copy
import json

import pytest

from comidas import cargar_catalogo
from evaluar_comidas import cadena_observada
from experimentar_comidas import comprobar_identidad, congelar, error_transitorio
from tareas_comidas import puntuar


@pytest.mark.parametrize("escala", [50, 100])
def test_banco_congelado_conserva_15_casos_y_verifica_referencias(tmp_path, escala):
    path = tmp_path / "congelado.json"
    congelar(path, escala)
    with pytest.raises(ValueError, match="ya existe"):
        congelar(path, escala)
    frozen = json.loads(path.read_text(encoding="utf-8"))
    assert frozen["congelado_utc"]
    assert len(frozen["tareas"]) == 45
    originals = [t for t in frozen["tareas"] if t["formulacion"] == 0]
    assert len({t["id"] for t in originals}) == 15
    assert sum(t["dificultad"] == "dificil" and len(t["cadena_prevista"]) >= 3 for t in originals) == 3
    assert sum(len(t["cadena_prevista"]) >= 2 for t in originals) >= 5
    assert sum(t["respuesta"] is None and not t["respondible"] for t in originals) == 3
    amplia = next(t for t in originals if t["id"] == "com-013")
    assert len(amplia["inventario"]) == escala
    t = next(t for t in originals if t["id"] == "com-015")
    assert len(t["inventario"]) == 4 and t["inventario_en_pregunta"]
    assert t["totales_referencia"]["kcal"] == 254.55
    c = cargar_catalogo(escala)
    answer = [{"fdc_id": int(i), "gramos": int(g)} for i, g in (v.split(":") for v in t["respuesta"])]
    assert puntuar(t, c, "respondida", answer, "") == (True, "acierto")
    answer[0]["gramos"] = 100
    assert puntuar(t, c, "respondida", answer, "") == (False, "no_optimo")


def evento(turn, name, args, result):
    call = {"evento": "llamada_herramienta", "id": name, "paso": turn, "nombre": name, "argumentos": args}
    reply = {"evento": "resultado_herramienta", "id": name, "paso": turn, "ok": True,
             "truncado": False, "contenido": json.dumps(result)}
    return [(1, call), (2, reply)]


def test_cadena_distingue_ids_reutilizados_y_llamadas_paralelas():
    search = evento(1, "buscar_alimentos", {"texto": "tomate"}, {"candidatos": [{"fdc_id": 1999634}]})
    info = evento(2, "consultar_nutrientes", {"ids": [1999634]}, {"alimentos": [{"fdc_id": 1999634}]})
    calc = evento(3, "calcular_totales", {"porciones": [{"fdc_id": 1999634, "gramos": 50}]}, {"kcal": 11})
    assert cadena_observada(search + info + calc) == (3, 2)
    paralelo = copy.deepcopy(info)
    for _, entry in paralelo:
        entry["paso"] = 1
    assert cadena_observada(search + paralelo + calc) == (2, 1)
    other = evento(3, "calcular_totales", {"porciones": [{"fdc_id": 7, "gramos": 50}]}, {"kcal": 11})
    assert cadena_observada(search + info + other) == (2, 1)


def test_abstencion_exige_falta_y_distingue_un_numero_no_finito():
    c = cargar_catalogo(50)
    imposible = {"id": "com-004", "respondible": False}
    assert puntuar(imposible, c, "negada", None, "El catálogo no informa el precio") == (True, "abstencion_correcta")
    assert puntuar(imposible, c, "negada", None, "Precio") == (False, "motivo_insuficiente")
    t = {"id": "com-001", "respondible": True, "tipo": "numero", "respuesta": 13.17, "tolerancia": 0.01}
    assert puntuar(t, c, "respondida", float("nan"), "") == (False, "respuesta_incorrecta")


def test_reintento_transitorio_no_reemplaza_agotamiento_del_presupuesto():
    events = [(1, {"evento": "error_modelo", "reintentable": True}),
              (2, {"evento": "corrida_fin", "estado": "error"})]
    assert error_transitorio(events)
    assert not error_transitorio(events[:1] + [(2, {"estado": "tope_pasos"})])
    events[0][1]["reintentable"] = False
    assert not error_transitorio(events)


def test_identidad_de_traza_rechaza_pregunta_incambiable_o_modelo_ajeno():
    cfg = {"modelo": {"nombre": "qwen3:8b"}, "frenos": {"max_pasos": 8}}
    manifest = {"catalogo_sha256": "xyz", "config": cfg, "entorno": {"modelo_digest": "abc"}}
    first = {"tarea": "com-001-f0", "condicion": "base", "pregunta": "Original", "modelo": "qwen3:8b",
             "config": cfg | manifest["entorno"], "catalogo_sha256": "xyz"}
    case = {"pregunta": "Original"}
    comprobar_identidad(first, manifest, case, "base", "com-001-f0")
    with pytest.raises(ValueError, match="pregunta"):
        comprobar_identidad(first | {"pregunta": "Otra"}, manifest, case, "base", "com-001-f0")
    with pytest.raises(ValueError, match="modelo"):
        comprobar_identidad(first | {"modelo": "otro"}, manifest, case, "base", "com-001-f0")
