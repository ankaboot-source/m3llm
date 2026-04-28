-- 1. Enable Vector Extension
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. Enable RLS on all existing tables in public schema
DO $$
DECLARE
    row record;
BEGIN
    FOR row IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', row.tablename);
    END LOOP;
END;
$$;

-- 3. Create function to enable RLS on new tables
CREATE OR REPLACE FUNCTION public.enable_rls_on_new_table()
RETURNS event_trigger
LANGUAGE plpgsql
AS \$func\$
DECLARE
    obj record;
BEGIN
    FOR obj IN SELECT * FROM pg_event_trigger_ddl_commands() WHERE command_tag = 'CREATE TABLE' LOOP
        IF obj.schema_name = 'public' THEN
            EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', obj.object_identity);
        END IF;
    END LOOP;
END;
\$func\$;

-- 4. Create Event Trigger for new tables
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_event_triggers WHERE evtname = 'tr_enable_rls_on_new_table') THEN
        CREATE EVENT TRIGGER tr_enable_rls_on_new_table
        ON ddl_command_end
        WHEN TAG IN ('CREATE TABLE')
        EXECUTE FUNCTION public.enable_rls_on_new_table();
    END IF;
END;
$$;
