"""Pesos del índice por Proceso Analítico Jerárquico (AHP, Saaty).

Cada par de factores se compara en la escala de Saaty: 1 = igual de
importantes, 3 = moderadamente más, 5 = fuertemente más, 7 = muy fuertemente,
9 = extremadamente (2, 4, 6, 8 son intermedios). Se anota solo el triángulo
superior; el inferior es el recíproco.

Los pesos salen del autovector principal de la matriz, y la razón de
consistencia (CR) dice si los juicios son coherentes entre sí: CR < 0,10 se
acepta; si da más, hay comparaciones que se contradicen y hay que revisarlas.

Los juicios son una propuesta inicial razonada (ver JUSTIFICATION), no un
consenso de expertos. Cambiarlos acá recalcula los pesos que usa config.py.

    python ahp.py   # imprime la matriz, los pesos y la CR
"""
import numpy as np

FACTORS = ["rain", "hand", "waterway", "slope", "exposure", "ponding", "landcover"]

# (fila, columna): cuánto más importa la fila que la columna.
JUDGMENTS = {
    ("rain", "hand"): 2,
    ("rain", "waterway"): 3,
    ("rain", "slope"): 4,
    ("rain", "exposure"): 3,
    ("rain", "ponding"): 2,
    ("hand", "waterway"): 2,
    ("hand", "slope"): 3,
    ("hand", "exposure"): 2,
    ("hand", "ponding"): 1,
    ("waterway", "slope"): 2,
    ("waterway", "exposure"): 1,
    ("waterway", "ponding"): 1 / 2,
    ("slope", "exposure"): 1 / 2,
    ("slope", "ponding"): 1 / 3,
    ("exposure", "ponding"): 1 / 2,
    ("rain", "landcover"): 3,
    ("hand", "landcover"): 2,
    ("waterway", "landcover"): 1,
    ("slope", "landcover"): 1 / 2,
    ("exposure", "landcover"): 1,
    ("ponding", "landcover"): 2,
}

JUSTIFICATION = {
    "rain": "Es el disparador: sin lluvia (o crecida) no hay evento. Domina a todos.",
    "hand": "Mejor predictor físico de inundación por desborde; a la par del anegamiento.",
    "waterway": "Cercanía a ríos: parte de lo que HAND ya mide, por eso pesa menos.",
    "slope": "Modula escurrimiento vs. acumulación; redundante en parte con HAND.",
    "exposure": "Mide impacto, no amenaza: importa, pero no debe dominar el índice.",
    "ponding": "Anegamiento en llanura: el mecanismo que HAND no capta en la pampa.",
    "landcover": "Suelo urbano y pérdida de monte: cambian cuánto escurre, no dónde.",
}

# Índice aleatorio de Saaty por tamaño de matriz.
RANDOM_INDEX = {1: 0, 2: 0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45}


def matrix(factors=FACTORS, judgments=JUDGMENTS) -> np.ndarray:
    n = len(factors)
    a = np.ones((n, n))
    idx = {f: i for i, f in enumerate(factors)}
    for (r, c), v in judgments.items():
        a[idx[r], idx[c]] = v
        a[idx[c], idx[r]] = 1 / v
    return a


def weights(a: np.ndarray) -> tuple[np.ndarray, float]:
    """Autovector principal normalizado y razón de consistencia."""
    vals, vecs = np.linalg.eig(a)
    k = int(np.argmax(vals.real))
    w = np.abs(vecs[:, k].real)
    w /= w.sum()
    n = a.shape[0]
    ci = (vals[k].real - n) / (n - 1)
    cr = ci / RANDOM_INDEX[n] if RANDOM_INDEX[n] else 0.0
    return w, cr


def ahp_weights() -> dict:
    w, cr = weights(matrix())
    if cr >= 0.10:
        raise ValueError(f"Juicios AHP inconsistentes (CR = {cr:.3f} >= 0.10)")
    return {f: round(float(x), 3) for f, x in zip(FACTORS, w)}


if __name__ == "__main__":
    a = matrix()
    w, cr = weights(a)
    print("Matriz de comparaciones:")
    print("          " + " ".join(f"{f[:8]:>8s}" for f in FACTORS))
    for f, row in zip(FACTORS, a):
        print(f"{f[:8]:>8s}  " + " ".join(f"{v:8.2f}" for v in row))
    print("\nPesos:")
    for f, x in sorted(zip(FACTORS, w), key=lambda t: -t[1]):
        print(f"  {f:9s} {x:.3f}   {JUSTIFICATION[f]}")
    print(f"\nRazón de consistencia CR = {cr:.3f} ({'aceptable' if cr < 0.1 else 'REVISAR'})")
