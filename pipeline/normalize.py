"""Funciones de normalización a escala 0-100."""
from __future__ import annotations


def clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


def linear(value: float | None, vmin: float, vmax: float,
           invert: bool = False) -> float | None:
    """Lleva `value` de [vmin, vmax] a [0, 100]. Devuelve None si falta el dato."""
    if value is None or value != value:  # value != value: NaN
        return None
    if vmax == vmin:
        return 0.0
    score = (value - vmin) / (vmax - vmin) * 100.0
    if invert:
        score = 100.0 - score
    return clamp(score)


def normalize_field(value: float | None, spec: dict) -> float | None:
    return linear(
        value,
        spec["min"],
        spec["max"],
        invert=spec.get("invert", False),
    )


def landcover_score(pct_urban, woody_loss_pp, norm) -> float | None:
    """Cobertura del suelo: promedio de área urbana y pérdida de monte nativo."""
    parts = [normalize_field(v, norm[k]) for k, v in
             (("pct_urban", pct_urban), ("woody_loss_pp", woody_loss_pp))
             if v is not None and v == v]  # v == v descarta NaN
    return sum(parts) / len(parts) if parts else None
