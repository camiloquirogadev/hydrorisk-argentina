"""Pesos del índice por AHP.

Los pesos no están calibrados contra inundaciones históricas, así que lo único
que los sostiene es que los juicios sean coherentes entre sí y que los números
publicados en el README salgan de acá. Eso es lo que se verifica.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))

from ahp import (  # noqa: E402
    FACTORS,
    JUDGMENTS,
    JUSTIFICATION,
    ahp_weights,
    matrix,
    weights,
)


# --- la matriz -------------------------------------------------------------

def test_la_matriz_es_reciproca():
    a = matrix()
    assert np.allclose(np.diag(a), 1.0)
    assert np.allclose(a, 1.0 / a.T)


def test_cada_juicio_queda_anotado_en_los_dos_sentidos():
    a = matrix()
    idx = {f: i for i, f in enumerate(FACTORS)}
    for (r, c), v in JUDGMENTS.items():
        assert a[idx[r], idx[c]] == pytest.approx(v)
        assert a[idx[c], idx[r]] == pytest.approx(1 / v)


def test_todos_los_factores_tienen_justificacion_escrita():
    assert set(JUSTIFICATION) == set(FACTORS)


# --- consistencia ----------------------------------------------------------

def test_los_juicios_son_consistentes():
    # CR < 0,10 es el umbral de Saaty. Por encima, hay comparaciones que se
    # contradicen y los pesos no se pueden defender.
    _, cr = weights(matrix())
    assert cr < 0.10


def test_el_cr_detecta_juicios_circulares():
    # A mucho mejor que B, B mucho mejor que C, y C mucho mejor que A.
    circular = np.array([
        [1.0, 9.0, 1 / 9],
        [1 / 9, 1.0, 9.0],
        [9.0, 1 / 9, 1.0],
    ])
    _, cr = weights(circular)
    assert cr >= 0.10


# --- los pesos -------------------------------------------------------------

def test_los_pesos_suman_uno_y_son_positivos():
    w, _ = weights(matrix())
    assert w.sum() == pytest.approx(1.0)
    assert (w > 0).all()


def test_ahp_weights_devuelve_un_peso_por_factor():
    w = ahp_weights()
    assert set(w) == set(FACTORS)
    assert sum(w.values()) == pytest.approx(1.0, abs=0.005)


def test_la_lluvia_domina_y_la_pendiente_es_la_que_menos_pesa():
    # Es la premisa declarada en JUSTIFICATION: sin lluvia no hay evento, y la
    # pendiente es en parte redundante con HAND.
    w = ahp_weights()
    assert max(w, key=w.get) == "rain"
    assert min(w, key=w.get) == "slope"


def test_los_pesos_son_los_que_publica_el_readme():
    # Si alguien toca un juicio, este test avisa que la tabla del README quedó
    # desactualizada.
    w = ahp_weights()
    esperado = {
        "rain": 0.30,
        "hand": 0.18,
        "ponding": 0.18,
        "waterway": 0.10,
        "exposure": 0.10,
        "landcover": 0.10,
        "slope": 0.06,
    }
    for factor, valor in esperado.items():
        assert w[factor] == pytest.approx(valor, abs=0.01), factor
