CREATE EXTENSION IF NOT EXISTS pg_net;

CREATE OR REPLACE FUNCTION public.fn_trigger_sync_group_member_plan()
RETURNS trigger AS $$
DECLARE
  target_user_id text;
  group_name text;
BEGIN
  IF (TG_OP = 'DELETE') THEN
    target_user_id := OLD.user_id;
    group_name := '_DELETED_';
  ELSE
    target_user_id := NEW.user_id;
    SELECT name INTO group_name FROM public."group" WHERE id = NEW.group_id;
  END IF;

  PERFORM
    net.http_post(
      url := (SELECT decrypted_secret FROM vault.decrypted_secrets WHERE name = 'project_url') || '/functions/v1/update-customer-plan',
      headers := jsonb_build_object(
        'Content-Type', 'application/json',
        'Authorization', 'Bearer ' || (SELECT decrypted_secret FROM vault.decrypted_secrets WHERE name = 'service_role_key')
      ),
      body := jsonb_build_object('record', jsonb_build_object('user_id', target_user_id, 'name', group_name))
    );
    
  RETURN NULL;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS tr_sync_litellm_plan ON public."group";
DROP TRIGGER IF EXISTS tr_sync_litellm_plan_ins ON public."group";
DROP TRIGGER IF EXISTS tr_sync_litellm_plan_upd ON public."group";

DROP TRIGGER IF EXISTS tr_sync_litellm_plan_member ON public.group_member;
CREATE TRIGGER tr_sync_litellm_plan_member
AFTER INSERT OR UPDATE OR DELETE ON public.group_member
FOR EACH ROW
EXECUTE FUNCTION public.fn_trigger_sync_group_member_plan();