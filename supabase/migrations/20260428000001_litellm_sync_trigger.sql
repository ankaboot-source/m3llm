CREATE EXTENSION IF NOT EXISTS pg_net;

CREATE OR REPLACE FUNCTION public.fn_trigger_update_customer_plan()
RETURNS trigger AS $$
BEGIN
  PERFORM
    net.http_post(
      url := (SELECT decrypted_secret FROM vault.decrypted_secrets WHERE name = 'project_url') || '/functions/v1/update-customer-plan',
      headers := jsonb_build_object(
        'Content-Type', 'application/json',
        'Authorization', 'Bearer ' || (SELECT decrypted_secret FROM vault.decrypted_secrets WHERE name = 'service_role_key')
      ),
      body := jsonb_build_object('record', row_to_json(NEW))
    );
  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS tr_sync_litellm_plan ON public."group";

DROP TRIGGER IF EXISTS tr_sync_litellm_plan_ins ON public."group";
CREATE TRIGGER tr_sync_litellm_plan_ins
AFTER INSERT ON public."group"
FOR EACH ROW
EXECUTE FUNCTION public.fn_trigger_update_customer_plan();

DROP TRIGGER IF EXISTS tr_sync_litellm_plan_upd ON public."group";
CREATE TRIGGER tr_sync_litellm_plan_upd
AFTER UPDATE ON public."group"
FOR EACH ROW
WHEN (NEW.name IS DISTINCT FROM OLD.name)
EXECUTE FUNCTION public.fn_trigger_update_customer_plan();