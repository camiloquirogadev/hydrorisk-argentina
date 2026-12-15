"""Normalización de los factores a 0-100.

Es la capa de la que depende todo el índice: si un factor se escala mal, el
número final cambia sin que nada falle. Sin dependencias externas.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))

from normalize import clamp, landcover_score, linear, normalize_field  # noqa: E402


# --- clamp -----------------------------------------------------------------

def test_clamp_recorta_a_los_extremos():
    assert clamp(-10) == 0.0
    assert clamp(150) == 100.0
    assert clamp(42) == 42


# --- linear ----------------------------------------------------------------

def test_linear_lleva_el_rango_a_0_100():
    assert linear(0, 0, 120) == 0.0
    assert linear(60, 0, 120) == 50.0
    assert linear(120, 0, 120) == 100.0


def test_linear_recorta_lo_que_se_pasa_del_rango():
    # 200 mm en 72 h existen; el score no puede dar 166.
    assert linear(200, 0, 120) == 100.0
    assert linear(-5, 0, 120) == 0.0


def test_linear_invertido_da_vuelta_la_escala():
    # HAND: cuanto más alto sobre el drenaje, menos riesgo.
    assert linear(0, 0, 25, invert=True) == 100.0
    assert linear(25, 0, 25, invert=True) == 0.0


def test_linear_sin_dato_devuelve_none():
    # None y NaN no son 0: un departamento sin dato no es un departamento seguro.
    assert linear(None, 0, 120) is None
    assert linear(float("nan"), 0, 120) is None


def test_linear_con_rango_degenerado_no_divide_por_cero():
    assert linear(5, 10, 10) == 0.0


# --- normalize_field -------------------------------------------------------

def test_normalize_field_respeta_el_invert_del_spec():
    spec = {"min": 0.0, "max": 25.0, "invert": True}
    assert normalize_field(0, spec) == 100.0
    assert normalize_field(25, spec) == 0.0


def test_normalize_field_sin_invert_no_invierte():
    spec = {"min": 0.0, "max": 10.0}
    assert normalize_field(10, spec) == 100.0


# --- landcover_score -------------------------------------------------------

NORM = {
    "pct_urban": {"min": 0.0, "max": 50.0},
    "woody_loss_pp": {"min": 0.0, "max": 40.0},
}


def test_landcover_promedia_urbano_y_perdida_de_monte():
    assert landcover_score(50.0, 40.0, NORM) == 100.0
    assert landcover_score(25.0, 0.0, NORM) == 25.0


def test_landcover_usa_lo_que_haya_si_falta_una_parte():
    # Con un solo componente devuelve ese, no la mitad.
    assert landcover_score(50.0, None, NORM) == 100.0
    assert landcover_score(None, 40.0, NORM) == 100.0


def test_landcover_sin_ningun_dato_devuelve_none():
    assert landcover_score(None, None, NORM) is None
    assert landcover_score(float("nan"), float("nan"), NORM) is None
