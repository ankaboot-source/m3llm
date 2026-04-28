-- Enable pg_net extension if not already enabled (requires Supabase wrappers/pg_net)
CREATE EXTENSION IF NOT EXISTS pg_net;

-- Create the Trigger Function
CREATE OR REPLACE FUNCTION public.fn_trigger_update_customer_plan()
RETURNS trigger AS $$
DECLARE
  edge_function_url text;
  service_role_key text;
BEGIN
  -- We construct the local URL for development, but in production, these should ideally come from Vault or environment.
  -- For local/Supabase hosted, calling via the anon/service role endpoint is standard.
  -- To make it robust across environments without hardcoding, we use the project URL.
  
  -- Assuming local development url by default, adjust per environment.
  -- This is a standard pattern for calling own edge functions.
  edge_function_url := current_setting('app.settings.edge_function_url', true) || '/update-customer-plan';
  
  -- Fallback for local testing if setting is missing
  IF edge_function_url IS NULL OR edge_function_url = '/update-customer-plan' THEN
    edge_function_url := 'http://kong:8000/functions/v1/update-customer-plan';
  END IF;

  service_role_key := current_setting('app.settings.service_role_key', true);

  PERFORM
    net.http_post(
      url := edge_function_url,
      headers := jsonb_build_object(
        'Content-Type', 'application/json',
        'Authorization', 'Bearer ' || COALESCE(service_role_key, 'ANON_KEY_PLACEHOLDER')
      ),
      body := jsonb_build_object('record', row_to_json(NEW))
    );
    
  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Create the Trigger
DROP TRIGGER IF EXISTS tr_sync_litellm_plan ON public."group";
CREATE TRIGGER tr_sync_litellm_plan
AFTER INSERT OR UPDATE ON public."group"
FOR EACH ROW
WHEN (NEW.name IS DISTINCT FROM OLD.name OR TG_OP = 'INSERT')
EXECUTE FUNCTION public.fn_trigger_update_customer_plan();