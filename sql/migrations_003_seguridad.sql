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
