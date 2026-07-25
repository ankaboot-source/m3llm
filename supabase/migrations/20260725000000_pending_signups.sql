-- Migration: pending_signups
-- Stores pending magic-link sign-up requests so that the first message the user
-- typed before authenticating can be replayed to the model on the callback page.

CREATE TABLE IF NOT EXISTS public.pending_signups (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text NOT NULL,
    message text NOT NULL,
    status text NOT NULL DEFAULT 'pending',
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL
);

-- Explicit RLS enable (the repo also has an event trigger that auto-enables RLS
-- on every new public table, but we set it explicitly here for clarity and so
-- the table is safe even if the trigger is ever removed).
ALTER TABLE public.pending_signups ENABLE ROW LEVEL SECURITY;

-- Index for the email lookup performed by exchange-owui-token.
CREATE INDEX IF NOT EXISTS idx_pending_signups_email ON public.pending_signups(email);

-- Optional pg_cron cleanup. pg_cron is an extension that may not be enabled
-- in every environment (e.g. local dev, fresh cloud project). The DO block
-- checks for availability and silently skips the schedule if the extension
-- is missing — the rows still self-expire logically because the Edge Function
-- filters by `expires_at=gt.now`, and successful exchanges mark the row as
-- `consumed`. The cleanup is just a safety net against orphaned rows.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'pg_cron') THEN
        CREATE EXTENSION IF NOT EXISTS pg_cron;

        IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_cron') THEN
            -- Unschedule any previous job with the same name so re-running the
            -- migration is idempotent. cron.unschedule(jobname text) raises
            -- XX000 when no job with that name exists, so guard with an
            -- existence check against cron.job.
            IF EXISTS (SELECT 1 FROM cron.job WHERE jobname = 'cleanup-pending-signups') THEN
                PERFORM cron.unschedule('cleanup-pending-signups');
            END IF;

            PERFORM cron.schedule(
                'cleanup-pending-signups',
                '0 * * * *',
                $cmd$DELETE FROM public.pending_signups WHERE created_at < now() - interval '1 hour'$cmd$
            );
        END IF;
    ELSE
        RAISE NOTICE 'pg_cron extension is not available on this server; skipping cleanup-pending-signups schedule';
    END IF;
END;
$$;
