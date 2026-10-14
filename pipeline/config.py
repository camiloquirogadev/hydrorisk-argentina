"""Configuración del pipeline: rutas, CRS, pesos y umbrales de normalización."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# --- Rutas de datos ---
DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
DEPARTMENTS_FILE = DATA_DIR / "departamentos.geojson"
WATERWAYS_FILE = DATA_DIR / "waterways.geojson"
DEM_TILES_DIR = DATA_DIR / "dem_tiles"       # Copernicus GLO-90, teselas de 1°
POPULATION_FILE = DATA_DIR / "population.tif"
STATIC_FACTORS_FILE = DATA_DIR / "static_factors.csv"  # generado por static_factors.py

# Departamentos que no se procesan: Antártida Argentina (sin población ni red
# hídrica relevante, y su DEM pesa más que todo el continente).
SKIP_DEPARTMENTS = ["94028"]

# --- CRS ---
CRS_WGS84 = "EPSG:4326"                     # intercambio / almacenamiento
# Proyección equal-area para cálculos de área/estadística zonal a escala nacional.
# South America Albers Equal Area Conic (cubre todo el país en una sola zona).
CRS_EQUAL_AREA = "ESRI:102033"

MODEL_VERSION = os.getenv("MODEL_VERSION", "v0.1")

# Distancia (m) para considerar un área "cerca" de un curso de agua.
NEAR_WATER_BUFFER_M = 1000

# --- Pesos del índice (suman 1.0; ver docs/risk-model.md) ---
WEIGHTS = {
    "rain": 0.35,
    "hand": 0.20,
    "waterway": 0.20,
    "slope": 0.10,
    "exposure": 0.15,
}

# --- Umbrales de normalización (v0.1, nacional, sin calibrar) ---
# Cada variable se lleva a 0-100 con estos límites. Los perfiles regionales
# sobrescriben estos valores por región/departamento en versiones futuras.
NORM = {
    # Lluvia acumulada 72h: 0 mm -> 0, >= 120 mm -> 100 (a definir por región)
    "rain_72h_mm": {"min": 0.0, "max": 120.0},
    # HAND: más bajo = más riesgo. HAND 0 m -> 100, >= 25 m -> 0 (invertido)
    "hand_mean": {"min": 0.0, "max": 25.0, "invert": True},
    # % de área cerca de cursos de agua: 0% -> 0, 100% -> 100
    "pct_area_near_water": {"min": 0.0, "max": 100.0},
    # Pendiente media: terreno llano acumula. 0° -> 100, >= 15° -> 0 (invertido)
    "slope_mean": {"min": 0.0, "max": 15.0, "invert": True},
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
