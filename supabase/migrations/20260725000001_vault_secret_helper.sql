-- Migration: vault secret helper
-- Provides a SECURITY DEFINER function that lets Edge Functions read secrets
-- from the Supabase vault at runtime via PostgREST RPC. In the self-hosted
-- edge-runtime, vault.secrets entries are not automatically injected as Deno
-- env vars, so functions must query the vault directly using the service_role
-- key to obtain credentials stored by the deploy workflow.

CREATE OR REPLACE FUNCTION public.get_vault_secret(secret_name text)
RETURNS text
LANGUAGE sql
SECURITY DEFINER
SET search_path = vault, public
AS $$
  SELECT decrypted_secret FROM vault.decrypted_secrets
  WHERE name = secret_name
  ORDER BY created_at DESC
  LIMIT 1;
$$;

-- Only the service_role can call this function (Edge Functions use the
-- service_role key). Prevent anon/authenticated from reading arbitrary vault
-- secrets through the public RPC endpoint.
REVOKE EXECUTE ON FUNCTION public.get_vault_secret(text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.get_vault_secret(text) TO service_role;