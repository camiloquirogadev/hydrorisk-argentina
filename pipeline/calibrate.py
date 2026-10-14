"""Validación y ajuste de pesos contra inundaciones históricas.

Entrada: data/flood_events.csv con una fila por evento y departamento afectado.
Columnas aceptadas (alcanza con una de las dos formas de identificar el depto):
- department_id                 código INDEC de 5 dígitos, o
- province + department         nombres; se cruzan sin tildes ni mayúsculas
- date (opcional)               fecha del evento, solo para el reporte

Sirve el export de DesInventar Argentina (columnas ADM1/ADM2) renombrado, o
una lista armada a mano desde informes de Defensa Civil / prensa.

Qué hace:
1. Marca cada departamento como "con eventos" o "sin eventos".
2. Mide cuánto separa cada factor estático a unos de otros (AUC: 0.5 = azar,
   1.0 = separa perfecto).
3. Busca los pesos de los factores estáticos que mejor separan (regresión
   logística con pesos no negativos) y los reescala para que sumen lo mismo
   que hoy suman en config.WEIGHTS (la lluvia no se toca: es dinámica y no se
   puede validar contra un conteo histórico).

No escribe config.py: imprime los pesos sugeridos y deja un reporte en
data/calibration_report.json para decidir a mano.

Cuidado con la circularidad (docs/risk-model.md): si después se usa el
historial de eventos como factor del índice, no puede usarse también acá.
"""
import json
import unicodedata

import numpy as np
import pandas as pd
from scipy.optimize import minimize

import config
from normalize import landcover_score, normalize_field

STATIC = ["hand", "waterway", "slope", "exposure", "ponding", "landcover"]
EVENTS_FILE = config.DATA_DIR / "flood_events.csv"
REPORT_FILE = config.DATA_DIR / "calibration_report.json"


def _key(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return " ".join(s.lower().replace("departamento", "").replace("partido", "").split())


def _scores(static: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({"department_id": static["department_id"]})
    out["hand"] = static["hand_mean"].map(lambda v: normalize_field(v, config.NORM["hand_mean"]))
    out["waterway"] = static["pct_area_near_water"].map(
        lambda v: normalize_field(v, config.NORM["pct_area_near_water"]))
    out["slope"] = static["slope_mean"].map(lambda v: normalize_field(v, config.NORM["slope_mean"]))
    out["exposure"] = static["population_exposed"].rank(pct=True) * 100.0
    out["ponding"] = static["pct_depression"].map(
        lambda v: normalize_field(v, config.NORM["pct_depression"]))
    out["landcover"] = [landcover_score(u, w, config.NORM) for u, w in
                        zip(static["pct_urban"], static["woody_loss_pp"])]
    return out


def _match_events(events: pd.DataFrame, static: pd.DataFrame) -> pd.Series:
    """Devuelve los department_id afectados por al menos un evento."""
    if "department_id" in events.columns:
        ids = pd.to_numeric(events["department_id"], errors="coerce").dropna().astype(int)
        return ids[ids.isin(static["department_id"])].value_counts()

    lookup = {(_key(p), _key(n)): d for d, p, n in
              static[["department_id", "province", "name"]].itertuples(index=False)}
    keys = [(_key(p), _key(n)) for p, n in zip(events["province"], events["department"])]
    ids = pd.Series([lookup.get(k) for k in keys])
    unmatched = sorted({f"{p} / {n}" for k, (p, n) in
                        zip(keys, zip(events["province"], events["department"]))
                        if k not in lookup})
    if unmatched:
        print(f"Sin cruzar ({len(unmatched)}): {', '.join(unmatched[:15])}"
              + (" ..." if len(unmatched) > 15 else ""))
    return ids.dropna().astype(int).value_counts()


def _auc(score: np.ndarray, label: np.ndarray) -> float:
    """AUC por rangos (Mann-Whitney), sin depender de scikit-learn."""
    ranks = pd.Series(score).rank().to_numpy()
    pos = label == 1
    n1, n0 = pos.sum(), (~pos).sum()
    if n1 == 0 or n0 == 0:
        return float("nan")
    return float((ranks[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _fit_weights(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Regresión logística con coeficientes >= 0 y un poco de regularización."""
    Xs = X / 100.0

    def loss(p):
        b, w = p[0], p[1:]
        z = b + Xs @ w
        return np.mean(np.logaddexp(0, z) - y * z) + 0.01 * np.sum(w ** 2)

    p0 = np.r_[0.0, np.ones(X.shape[1])]
    bounds = [(None, None)] + [(0, None)] * X.shape[1]
    return minimize(loss, p0, bounds=bounds, method="L-BFGS-B").x[1:]


def main():
    if not EVENTS_FILE.exists():
        raise SystemExit(f"Falta {EVENTS_FILE}. Ver el docstring para el formato.")
    static = pd.read_csv(config.STATIC_FACTORS_FILE)
    events = pd.read_csv(EVENTS_FILE)

    counts = _match_events(events, static)
    scores = _scores(static).dropna(subset=STATIC)
    y = scores["department_id"].isin(counts.index).astype(int).to_numpy()
    X = scores[STATIC].to_numpy(dtype=float)
    print(f"Departamentos con eventos: {y.sum()} de {len(y)}")
    if y.sum() < 10:
        raise SystemExit("Menos de 10 departamentos con eventos: muy poco para calibrar.")

    w_now = np.array([config.WEIGHTS[k] for k in STATIC])
    auc = {k: _auc(X[:, i], y) for i, k in enumerate(STATIC)}
    auc_now = _auc(X @ w_now, y)

    fitted = _fit_weights(X, y)
    w_new = fitted / fitted.sum() * w_now.sum() if fitted.sum() > 0 else w_now
    auc_new = _auc(X @ w_new, y)

    print("\nAUC por factor (0.5 = azar):")
    for k, v in auc.items():
        print(f"  {k:9s} {v:.3f}")
    print(f"\nCombinación estática actual:   AUC {auc_now:.3f}")
    print(f"Combinación estática ajustada: AUC {auc_new:.3f}")
    print("\nPesos sugeridos (la lluvia queda en "
          f"{config.WEIGHTS['rain']:.2f}):")
    for k, a, b in zip(STATIC, w_now, w_new):
        print(f"  {k:9s} {a:.2f} -> {b:.2f}")

    REPORT_FILE.write_text(json.dumps({
        "departments_with_events": int(y.sum()),
        "departments_total": int(len(y)),
        "auc_by_factor": auc,
        "auc_current": auc_now,
        "auc_fitted": auc_new,
        "weights_current": dict(zip(STATIC, w_now.round(3).tolist())),
        "weights_suggested": dict(zip(STATIC, w_new.round(3).tolist())),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nReporte: {REPORT_FILE}")


if __name__ == "__main__":
    main()
