"""Configuración del pipeline: rutas, CRS, pesos y umbrales de normalización."""
import os
from pathlib import Path

from dotenv import load_dotenv

from ahp import ahp_weights

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Conexión a PostGIS. Se recortan espacios y saltos de línea de los extremos:
# al pegar el valor en un secreto de GitHub es fácil arrastrar un "Enter".
DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip()
if DATABASE_URL:
    # Si la dirección está mal armada, SQLAlchemy muestra pedazos de ella en
    # el error (puede ser la contraseña). Se valida acá y se falla sin el valor.
    from sqlalchemy.engine import make_url

    try:
        make_url(DATABASE_URL)
    except Exception:  # noqa: BLE001
        raise SystemExit(
            "DATABASE_URL está mal formada (no se muestra el valor). Formato: "
            "postgresql+psycopg://USUARIO:CONTRASEÑA@HOST:PUERTO/BASE"
        ) from None

# --- Rutas de datos ---
DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
DEPARTMENTS_FILE = DATA_DIR / "departamentos.geojson"
WATERWAYS_FILE = DATA_DIR / "waterways.geojson"
DEM_TILES_DIR = DATA_DIR / "dem_tiles"       # Copernicus GLO-90, teselas de 1°
POPULATION_FILE = DATA_DIR / "population.tif"
BIO12_FILE = DATA_DIR / "bio12.tif"         # WorldClim 2.1, precipitación media anual (mm)
STATIC_FACTORS_FILE = DATA_DIR / "static_factors.csv"  # generado por static_factors.py

# Departamentos que no se procesan: Antártida Argentina e Islas del Atlántico
# Sur (sin población permanente; sus recuadros abarcan miles de km de océano y
# el análisis hidrológico no entra en memoria).
SKIP_DEPARTMENTS = ["94028", "94021"]

# --- CRS ---
CRS_WGS84 = "EPSG:4326"                     # intercambio / almacenamiento
# Proyección equal-area para cálculos de área/estadística zonal a escala nacional.
# South America Albers Equal Area Conic (cubre todo el país en una sola zona).
CRS_EQUAL_AREA = "ESRI:102033"

MODEL_VERSION = os.getenv("MODEL_VERSION", "v0.1")

# Distancia (m) para considerar un área "cerca" de un curso de agua.
NEAR_WATER_BUFFER_M = 1000

# --- Pesos del índice (suman 1.0; ver docs/risk-model.md) ---
# Salen de la matriz de comparaciones de a pares de ahp.py (AHP, Saaty). Para
# cambiarlos se editan los juicios allá, no los números acá.
WEIGHTS = ahp_weights()

# --- Umbrales de normalización (v0.1, nacional, sin calibrar) ---
# Cada variable se lleva a 0-100 con estos límites. Los perfiles regionales
# sobrescriben estos valores por región/departamento en versiones futuras.
NORM = {
    # Lluvia acumulada 72h, en absoluto: 0 mm -> 0, >= 120 mm -> 100
    "rain_72h_mm": {"min": 0.0, "max": 120.0},
    # Lluvia 72h relativa al clima: % de la precipitación media anual (BIO12)
    # caída en 72 h. 0% -> 0, >= 8% -> 100. 60 mm son 3% del año en Misiones
    # pero 23% en Mendoza: la misma lluvia no pesa igual en todo el país.
    "rain_72h_pct_annual": {"min": 0.0, "max": 8.0},
    # HAND: más bajo = más riesgo. HAND 0 m -> 100, >= 25 m -> 0 (invertido)
    "hand_mean": {"min": 0.0, "max": 25.0, "invert": True},
    # % de área cerca de cursos de agua: 0% -> 0, 100% -> 100
    "pct_area_near_water": {"min": 0.0, "max": 100.0},
    # Pendiente media: terreno llano acumula. 0° -> 100, >= 15° -> 0 (invertido)
    "slope_mean": {"min": 0.0, "max": 15.0, "invert": True},
    # % del área en depresiones > 1 m (anegamiento): 0% -> 0, >= 15% -> 100
    "pct_depression": {"min": 0.0, "max": 15.0},
    # Cobertura del suelo (MapBiomas): el puntaje es el promedio de las dos.
    # % de área urbana: 0% -> 0, >= 40% -> 100
    "pct_urban": {"min": 0.0, "max": 40.0},
    # Pérdida de vegetación leñosa nativa 1985-2024, en puntos porcentuales del
    # área: 0 -> 0, >= 30 pp -> 100
    "woody_loss_pp": {"min": 0.0, "max": 30.0},
    # Exposición: se normaliza por percentiles de población en compute_index.
}

# Clasificación por nivel de riesgo (ver docs/risk-model.md).
RISK_LEVELS = [
    (0, 25, "bajo"),
    (25, 50, "moderado"),
    (50, 75, "alto"),
    (75, 101, "critico"),
]


def classify(score: float) -> str:
    for lo, hi, name in RISK_LEVELS:
        if lo <= score < hi:
            return name
    return "critico"
