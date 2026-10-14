-- Factores agregados después de la Etapa 2 inicial: anegamiento (flujo D8),
-- lluvia relativa al clima (BIO12) y cobertura del suelo (MapBiomas). Para
-- bases creadas antes de este cambio; schema.sql ya incluye las columnas.
ALTER TABLE department_static_factors ADD COLUMN IF NOT EXISTS pct_depression DOUBLE PRECISION;
ALTER TABLE risk_assessments ADD COLUMN IF NOT EXISTS ponding_score DOUBLE PRECISION;
ALTER TABLE department_static_factors ADD COLUMN IF NOT EXISTS bio12_mm DOUBLE PRECISION;
ALTER TABLE department_static_factors ADD COLUMN IF NOT EXISTS pct_urban DOUBLE PRECISION;
ALTER TABLE department_static_factors ADD COLUMN IF NOT EXISTS woody_loss_pp DOUBLE PRECISION;
ALTER TABLE risk_assessments ADD COLUMN IF NOT EXISTS landcover_score DOUBLE PRECISION;
