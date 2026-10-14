-- Esquema HydroRisk Argentina (PostGIS)
-- Aplicar sobre una base con la extensión PostGIS habilitada.

CREATE EXTENSION IF NOT EXISTS postgis;

-- Departamentos / partidos: unidad de análisis nacional.
CREATE TABLE IF NOT EXISTS departments (
    id          BIGINT PRIMARY KEY,
    name        TEXT NOT NULL,
    province    TEXT,
    code        TEXT,                       -- código INDEC/IGN si existe
    geom        geometry(MultiPolygon, 4326) NOT NULL,
    centroid    geometry(Point, 4326),
    source      TEXT,
    updated_at  TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_departments_geom ON departments USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_departments_centroid ON departments USING GIST (centroid);

-- Factores estáticos por departamento (precomputados una vez).
CREATE TABLE IF NOT EXISTS department_static_factors (
    department_id       BIGINT PRIMARY KEY REFERENCES departments(id),
    hand_mean           DOUBLE PRECISION,   -- Height Above Nearest Drainage (m)
    drainage_density    DOUBLE PRECISION,   -- km de cursos / km2
    pct_area_near_water DOUBLE PRECISION,   -- % de área cerca de cursos de agua
    elevation_mean      DOUBLE PRECISION,
    slope_mean          DOUBLE PRECISION,   -- grados
    pct_depression      DOUBLE PRECISION,   -- % del área en depresiones > 1 m (anegamiento)
    bio12_mm            DOUBLE PRECISION,   -- precipitación media anual, WorldClim 2.1
    pct_urban           DOUBLE PRECISION,   -- % de área urbana (MapBiomas, 2024)
    woody_loss_pp       DOUBLE PRECISION,   -- pérdida de leñosas nativas 1985-2024 (pp)
    population_exposed  DOUBLE PRECISION,
    source              TEXT,
    computed_at         TIMESTAMPTZ DEFAULT now()
);

-- Clima por departamento (dinámico, diario).
CREATE TABLE IF NOT EXISTS weather_by_department (
    id              BIGSERIAL PRIMARY KEY,
    department_id   BIGINT REFERENCES departments(id),
    observed_at     TIMESTAMPTZ NOT NULL,
    rain_24h_mm     DOUBLE PRECISION,
    rain_72h_mm     DOUBLE PRECISION,
    rain_forecast_mm DOUBLE PRECISION,
    api_source      TEXT,
    raw_payload     JSONB
);
CREATE INDEX IF NOT EXISTS idx_weather_dept_time
    ON weather_by_department (department_id, observed_at DESC);

-- Índice de riesgo combinado (por corrida).
CREATE TABLE IF NOT EXISTS risk_assessments (
    id              BIGSERIAL PRIMARY KEY,
    department_id   BIGINT REFERENCES departments(id),
    calculated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    rain_score      DOUBLE PRECISION,
    hand_score      DOUBLE PRECISION,
    waterway_score  DOUBLE PRECISION,
    slope_score     DOUBLE PRECISION,
    exposure_score  DOUBLE PRECISION,
    ponding_score   DOUBLE PRECISION,       -- anegamiento (depresiones del terreno)
    landcover_score DOUBLE PRECISION,       -- cobertura del suelo (MapBiomas)
    total_score     DOUBLE PRECISION,
    risk_level      TEXT,                   -- bajo | moderado | alto | critico
    explanation     JSONB,                  -- variables usadas, faltantes, fuentes
    model_version   TEXT
);
CREATE INDEX IF NOT EXISTS idx_risk_dept_time
    ON risk_assessments (department_id, calculated_at DESC);

-- Red hidrográfica.
CREATE TABLE IF NOT EXISTS waterways (
    id          BIGSERIAL PRIMARY KEY,
    name        TEXT,
    type        TEXT,
    geom        geometry(MultiLineString, 4326) NOT NULL,
    source      TEXT,
    source_url  TEXT
);
CREATE INDEX IF NOT EXISTS idx_waterways_geom ON waterways USING GIST (geom);

-- Catálogo de fuentes.
CREATE TABLE IF NOT EXISTS data_sources (
    id                BIGSERIAL PRIMARY KEY,
    name              TEXT NOT NULL,
    url               TEXT,
    type              TEXT,
    license           TEXT,
    refresh_frequency TEXT,
    last_success_at   TIMESTAMPTZ,
    quality_notes     TEXT
);

-- Registro de corridas de ingesta/cálculo.
CREATE TABLE IF NOT EXISTS ingestion_runs (
    id                BIGSERIAL PRIMARY KEY,
    source            TEXT,
    started_at        TIMESTAMPTZ DEFAULT now(),
    finished_at       TIMESTAMPTZ,
    status            TEXT,                 -- running | success | error
    records_received  INTEGER,
    records_saved     INTEGER,
    error_message     TEXT
);

-- ---------------------------------------------------------------------------
-- Seguridad (igual que migrations_003_seguridad.sql)
-- ---------------------------------------------------------------------------
-- Cierra la API REST pública de Supabase sobre las tablas del proyecto.
--
-- Supabase expone el esquema public por PostgREST. Sin RLS, el rol anon (la
-- clave publicable, que es pública por diseño) puede leer, modificar y borrar
-- todo. Este proyecto no usa esa API: el backend y el pipeline se conectan
-- directo a Postgres como el dueño de las tablas, que no queda alcanzado por
-- RLS. Por eso alcanza con activar RLS sin políticas y quitar los permisos.

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'departments', 'waterways', 'department_static_factors',
        'weather_by_department', 'risk_assessments', 'data_sources',
        'ingestion_runs'
    ] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM anon, authenticated', t);
    END LOOP;
END $$;

-- Que las tablas y secuencias que se creen en el futuro tampoco nazcan abiertas.
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM anon, authenticated;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated;
