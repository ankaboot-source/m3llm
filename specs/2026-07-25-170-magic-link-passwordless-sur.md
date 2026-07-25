# Magic-link passwordless sur /Aslema — Approche A (Edge Function orchestre, OWUI stateless)

> **Issue:** [ankaboot-source/m3llm#170](https://github.com/ankaboot-source/m3llm/issues/170)
> **Date:** 2026-07-25
> **Status:** Planning spec — defines the architecture, components, and validation for a passwordless magic-link auth flow on `/Aslema` where Supabase Edge Functions orchestrate everything and OpenWebUI is used stateless via its admin API. No OWUI fork; one sed patch for auto-submit.
> **Base branch:** `main`
> **Supersedes:** `specs/2026-07-24-170-magic-link-passwordless-sur.md` (same architecture, refined against codebase verification)

---

## Problem

The `/Aslema` landing page (`landing/src/pages/aslema.astro`) has a fake chat input in `Hero.tsx` that today does nothing useful: clicking it or pressing Enter always navigates to `https://m3llm.cafe/auth?tab=signup` (a URL that currently 404s — no `/auth` route exists in Caddy's static list, and OWUI's SPA login page is `/login` not `/auth`). The typed message is discarded. Users who want to chat must manually sign up on OpenWebUI with a password — friction that kills conversion.

The goal is to turn that fake input into a real chat entry point: the user types a message, enters their email inline, receives a magic link by email, clicks it, and lands in the chat with their message already sent — without ever typing a password.

### Why this approach (Approche A)

The issue specifies **Approche A**: a Supabase Edge Function orchestrates the entire auth flow, and OpenWebUI is consumed statelessly via its admin API. No OWUI code changes are needed (except a sed patch for auto-submitting the prefilled `?q=` message). This is an intermediate target designed to migrate cleanly to the final target (Supabase as OIDC provider for OWUI, issue #169), where accounts created here by email will merge automatically via `OAUTH_MERGE_ACCOUNTS_BY_EMAIL=true` (`.env.example:33`).

### Discrepancies between the issue and the actual codebase

The issue body makes several assumptions that do not match the current codebase. This spec reconciles them (all verified against `main` on 2026-07-25):

| # | Issue assumption | Codebase reality | Spec resolution |
|---|---|---|---|
| 1 | "Admin API key OWUI (`sk-...`)" | No `sk-` static admin key exists anywhere. The only OWUI admin auth path is `POST /api/v1/auths/signin` with `WEBUI_ADMIN_EMAIL` + `WEBUI_ADMIN_PASSWORD` → JWT (see `scripts/sync_plugins.py:319`, inside `authenticate()` at lines 314–332). | Edge functions store OWUI admin email+password as Supabase vault secrets and signin each invocation to obtain a JWT. |
| 2 | "GET /api/v1/users/search?query=<email>" | Caddy blocks `/api/v1/users/search` with a hardcoded 403 (`caddy/Caddyfile:22-25`, citing GHSA-w9f8-gxf9-rhvw). | Edge functions call OWUI directly on the Docker network (`http://open-webui:8080/...`), bypassing Caddy entirely. The `open-webui` container is on the `supabase_default` external network (`docker-compose.yml:244, 298`), so Supabase edge functions can reach it by container name. |
| 3 | "SMTP production déjà configuré" | `supabase/config.toml` has `[auth.email.smtp]` commented out (lines 230–237, local-dev defaults). SMTP is configured out-of-tree in the self-hosted Supabase deployment. | The magic-link flow depends on prod SMTP being live (it is). No `config.toml` SMTP change needed for prod. Local dev uses GoTrue's dev mailer (inbucket on port 54324). |
| 4 | "Astro callback page délègue tout le travail serveur aux Edge Functions" | `@supabase/supabase-js` is NOT a dependency of `landing/package.json`. The landing is a pure static build (Astro 6, `output: 'static'`, no SSR adapter — `astro.config.mjs:9`). | The callback page is a thin static page that extracts `token_hash` + `type` from the URL and POSTs to the `exchange-owui-token` edge function. No Supabase SDK needed in the landing bundle — the edge function does `verifyOtp` server-side with the service role key. |
| 5 | "site_url" / `emailRedirectTo` | `supabase/config.toml` has `site_url = "http://127.0.0.1:3000"` (line 154) and `additional_redirect_urls = ["https://127.0.0.1:3000"]` (line 156). GoTrue only allows redirects to URLs in the allow-list. | Add `https://m3llm.cafe/auth/callback` to `additional_redirect_urls` in `config.toml` (local dev) and to the prod Supabase env (out-of-tree). The edge function also passes `emailRedirectTo` per-call. |
| 6 | Components table lists 7 items | Missing: Caddyfile update (route `/auth/callback` to static), `config.toml` update (redirect allow-list + function configs), `deploy-supabase-functions.yml` update (new vault secrets), `.env.example` documentation. | Spec adds these as required components. |
| 7 | "Hero.tsx modifié" (implies small edit) | `Hero.tsx` (102 lines) currently has **zero React state** — no `useState`, no `useEffect`, no `fetch`. The input is a plain `<input>` with `handleInputRedirect` that navigates to `signupUrl` on any interaction. Hardcoded URLs at lines 25–26. | The Hero modification is a **complete state-management rewrite**: a 4-state machine (message → email → success → error) with fetch, loading, and i18n. Not a small edit. |
| 8 | Single `.env.example` | **Two** `.env.example` files exist: root `.env.example` (258 lines, OWUI env, has `OAUTH_MERGE_ACCOUNTS_BY_EMAIL=true` at line 33 + `WEBUI_ADMIN_EMAIL/PASSWORD` at lines 36–40) and `config/.env.example` (44 lines, plugin-sync env). | The new edge-function secrets (`OWUI_BASE_URL`, `OWUI_ADMIN_EMAIL`, `OWUI_ADMIN_PASSWORD`) are deployed as GitHub Secrets → Supabase vault (out-of-tree workflow), NOT in either `.env.example`. Document them in the root `.env.example` for reference only. |

---

## Goals

### Primary goal

Let a user type a message on `/Aslema`, enter their email inline, receive a magic link, click it, and land in the OWUI chat with their message auto-sent — without ever typing a password.

### v1 scope (this spec)

- **Inline email capture**: `Hero.tsx` input transforms from message → email inline (same DOM position, no navigation), then POSTs `{email, message}` to the `auth-magic-link` edge function.
- **Magic link email**: `auth-magic-link` edge function inserts a `pending_signups` row and triggers Supabase OTP (`signInWithOtp` with `emailRedirectTo`).
- **Callback + token exchange**: `landing/src/pages/auth/callback.astro` (static) receives the Supabase redirect, POSTs `token_hash` to `exchange-owui-token` edge function, which verifies the OTP, creates/resets the OWUI user, and returns a JWT + the original message.
- **OWUI entry**: callback redirects to `https://m3llm.cafe/auth?token=<jwt>&q=<message_url_encoded>`. OWUI sets the cookie, prefills the chat, and a sed patch auto-submits.
- **Cleanup**: pg_cron deletes `pending_signups` rows older than 1 hour.
- **Returning users**: if `localStorage.token` exists, the existing `Base.astro` redirect logic already sends them to `/` (the chat). Magic link is only requested when the OWUI session has expired. Additionally, Caddy's `m3llm_aslema` cookie (set by `Base.astro:53` once a user has ever had an OWUI session) short-circuits the `/` → `/aslema?w=1` redirect — so returning users with the cookie land directly on the chat.

### Out of scope (deferred to issue #169 — final target)

- Supabase as OIDC provider for OWUI (native OIDC, no admin API user provisioning).
- OWUI session sync with Supabase session (currently OWUI is the sole source of truth for its own JWT).
- Account linking UI / merge confirmation flow.
- Password removal for existing OWUI users who still have passwords.

### Non-goals

- No OWUI fork or source modification beyond the single sed patch in `build_openwebui.sh`.
- No new email service — reuse Supabase Auth (GoTrue) + existing prod SMTP.
- No SSR for the landing — the callback page is static and delegates all server work to edge functions.
- No changes to the OWUI login/signup pages themselves (`/login`, `/signup`).
- No changes to the plugin/tools/filters system.

---

## Approach

### Decision

Implement Approche A as specified in the issue: Supabase Edge Functions orchestrate the full auth flow; OWUI is consumed stateless via its admin API. The only OWUI-side change is a sed patch that auto-submits a `?q=` prefilled prompt on page load.

### Architecture

```
User types message on /Aslema → Hero.tsx transforms input to email inline
  → POST https://db.m3llm.cafe/functions/v1/auth-magic-link {email, message}
    → INSERT pending_signups(email, message, status='pending', expires_at=now()+15min)
    → supabase.auth.admin.signInWithOtp({ email, email_redirect_to: 'https://m3llm.cafe/auth/callback' })
    → 200 OK → Hero.tsx shows "Check your email"

User clicks magic link in email → Supabase redirects to https://m3llm.cafe/auth/callback?token_hash=...&type=magiclink
  → callback.astro (static, served by Caddy @static) extracts token_hash + type
  → POST https://db.m3llm.cafe/functions/v1/exchange-owui-token {token_hash, type}
    → supabase.auth.admin.verifyOtp({ token_hash, type: 'magiclink' }) → Supabase session + email
    → SELECT pending_signups WHERE email=$1 AND status='pending' AND expires_at > now()
      → if not found: 410 Gone (expired or consumed)
    → OWUI user lookup: POST http://open-webui:8080/api/v1/auths/signin {email, password: random}
      → if 401 (user doesn't exist or wrong password):
        → POST http://open-webui:8080/api/v1/auths/add {name: email, email, password: random, role: 'user'}
          → if add conflicts (existing user with a known password):
            → GET http://open-webui:8080/api/v1/users/search?query=<email> (admin JWT, bypasses Caddy)
            → POST http://open-webui:8080/api/v1/users/{id}/update {password: random}
            → POST http://open-webui:8080/api/v1/auths/signin {email, password: random}
          → returns JWT
      → if 200: JWT obtained (existing user, password was already reset to random on a previous magic-link login)
    → UPDATE pending_signups SET status='consumed', updated_at=now() WHERE id=$row_id
    → 200 {jwt, message} → callback.astro does 302 to /auth?token=<jwt>&q=<message_url_encoded>

OWUI loads /auth?token=<jwt>&q=<message>
  → OWUI sets cookie 'token' (native behavior)
  → sed patch: if URL has ?q=, prefill chat input and call submitPrompt()
  → user is in chat, message sent, never typed a password
```

**Key architectural decisions:**

1. **Edge functions call OWUI on the Docker network** (`http://open-webui:8080`), not through Caddy. This bypasses the Caddy-level 403 on `/api/v1/users/search` and avoids TLS overhead. The `open-webui` container is on the `supabase_default` external network (`docker-compose.yml:244, 298`), reachable from the Supabase edge-runtime container.

2. **No `/users/search` needed in the happy path.** Instead of searching for the user first, the edge function attempts `POST /api/v1/auths/signin` with a random password. If it fails (401/404), the user doesn't exist (or the password doesn't match) → create via `POST /api/v1/auths/add`. If it succeeds, the user exists and the password was already reset to the random value on a previous magic-link login. The 3-step fallback (search → update → signin) is only triggered when `add` returns a conflict (existing user with a known password on first magic-link login). This minimizes API calls in the common case. **Important**: for existing users who have a password they know, the first magic-link login resets their password to a random value they'll never see — they can still use magic link to log in, but can no longer use their old password. This is acceptable for a passwordless-first flow and aligns with the migration to OIDC (#169) where passwords become irrelevant.

3. **`exchange-owui-token` does `verifyOtp` server-side** with the service role key. The landing callback page never touches Supabase directly — no `@supabase/supabase-js` dependency needed in the landing bundle. This keeps the service role key server-side only.

4. **The `pending_signups` row is the consumption anchor.** The OTP itself is single-use (GoTrue), but the pending row adds a second layer: it carries the original message (so the edge function can return it to the callback) and enforces a 15-min TTL + single consumption (`status` transition `pending → consumed`). A replay of the same `token_hash` fails at GoTrue's `verifyOtp` (already consumed). A replay with a new OTP for the same pending row fails because the row is already `consumed`.

5. **OWUI `/auth?token=` handling — verified prerequisite with callback fallback.** The flow depends on OWUI's `/auth` route consuming a `?token=` query param (storing it as the `token` cookie + `localStorage.token`, then redirecting to `/`). This behavior lives in the upstream OWUI fork that `scripts/build_openwebui.sh` clones at build time (`TAG=v0.10.2`), not in this repo's `openweb-ui/` tree (which only holds CSS/HTML/static overrides). **Prerequisite (Validation §Prerequisites)**: before implementation, clone the OWUI fork at the pinned `TAG` and confirm `/auth?token=` handling (expected in `src/routes/auth/+page.svelte` via `searchParams.get('token')` + cookie/localStorage set + redirect to `/`). **Fallback if absent**: the callback page (`landing/src/pages/auth/callback.astro`) must set the `token` cookie + `localStorage.token` itself before redirecting to `/?q=<message>` (the sed patch then only handles `?q=` auto-submit). This makes the flow robust regardless of OWUI native behavior. The `?q=` param is preserved through the redirect and read by the sed patch on the chat page.

6. **Returning users are handled by existing infrastructure.** `Base.astro:51` checks `localStorage.token` and redirects to `/` when `?w=1` is present. Caddy's `@root_not_welcomed` matcher (`Caddyfile:41-45`) redirects `/` → `/aslema?w=1` **unless** the `m3llm_aslema` cookie is present (set by `Base.astro:53` on first OWUI session). So a returning user with a valid OWUI session lands directly on the chat — no magic-link flow triggered. The magic link is only requested when the OWUI session has expired.

### Components

| # | Component | Path | Action | Responsibility |
|---|---|---|---|---|
| 1 | Edge Function `auth-magic-link` | `supabase/functions/auth-magic-link/index.ts` | Create | Receives `{email, message}`, validates email, inserts `pending_signups` row, calls `supabase.auth.admin.signInWithOtp()` with `emailRedirectTo`. Returns 200. |
| 2 | Edge Function `exchange-owui-token` | `supabase/functions/exchange-owui-token/index.ts` | Create | Receives `{token_hash, type}`, verifies OTP via `supabase.auth.admin.verifyOtp()`, fetches the pending row, signs in to OWUI (or creates user, or resets password), marks row consumed, returns `{jwt, message}`. |
| 3 | Migration `pending_signups` | `supabase/migrations/20260725000001_pending_signups.sql` | Create | Creates `pending_signups` table + indexes + pg_cron cleanup job. |
| 4 | Callback page | `landing/src/pages/auth/callback.astro` | Create | Static page: extracts `token_hash` + `type` from URL, POSTs to `exchange-owui-token`, redirects to `/auth?token=<jwt>&q=<message>`. Shows a loading spinner + error states. |
| 5 | Hero.tsx | `landing/src/components/blocks/Hero.tsx` | Modify (full state rewrite) | Transform input from message → email inline on submit. POST `{email, message}` to `auth-magic-link`. Show "Check your email" state. Preserve the typed message through the flow. Currently has zero React state — this is a complete state-management rewrite. |
| 6 | i18n strings | `landing/src/i18n/content.ts` | Modify | Add new UI strings (email placeholder, "Recevoir mon lien", "Check your email", error messages) in both `fr` and `ar` locales. |
| 7 | sed patch auto-submit | `scripts/build_openwebui.sh` | Modify | Add a grep-guarded sed patch that makes the chat page auto-submit when `?q=` is present at load. Cache-bust via `.patch-sentinel`. |
| 8 | Caddyfile | `caddy/Caddyfile` | Modify | Add `/auth/callback` + `/auth/callback/*` + `/ar/auth/callback` + `/ar/auth/callback/*` to the `@static` path list (line 31) so Caddy serves the callback page from the landing dist (not OWUI). |
| 9 | `supabase/config.toml` | `supabase/config.toml` | Modify | Add `https://m3llm.cafe/auth/callback` to `additional_redirect_urls` (line 156). Add `[functions.auth-magic-link]` + `[functions.exchange-owui-token]` blocks with `verify_jwt = false` (public endpoints). |
| 10 | `deploy-supabase-functions.yml` | `.github/workflows/deploy-supabase-functions.yml` | Modify | Add `OWUI_BASE_URL`, `OWUI_ADMIN_EMAIL`, `OWUI_ADMIN_PASSWORD` to the vault secrets sync block (PL/pgSQL `vault.create_secret` / `vault.update_secret`). Add corresponding `secrets:`/`vars:`/`envs:` entries. |
| 11 | `.env.example` (root) | `.env.example` | Modify | Document the new secrets needed by the edge functions (for reference — actual values are GitHub Secrets → Supabase vault, not in `.env`). |

### Component details

#### 1. `auth-magic-link` edge function

```
POST /functions/v1/auth-magic-link
Body: { "email": "user@example.com", "message": "salut m3llm" }
```

- Validate email format (basic regex). Reject empty `message` (the whole point is to carry it through).
- Atomic upsert backed by the partial unique index `uniq_pending_signups_email_pending` (at most one `pending` row per email):
  ```
  INSERT INTO pending_signups (id, email, message, status, expires_at)
  VALUES (gen_random_uuid(), $1, $2, 'pending', now() + interval '15 minutes')
  ON CONFLICT (email) WHERE status = 'pending'
  DO UPDATE SET message = EXCLUDED.message, expires_at = EXCLUDED.expires_at, updated_at = now();
  ```
  This makes the "update the existing row" semantics atomic: concurrent requests for the same email (double-click, two tabs, retry after a network blip) update one row instead of inserting duplicates.
- Retrieve Supabase service role key from vault (same pattern as `update-customer-plan/index.ts`).
- `supabase.auth.admin.signInWithOtp({ email, email_redirect_to: 'https://m3llm.cafe/auth/callback' })`.
- Return `200 { "status": "pending", "expires_in": 900 }`.
- On duplicate pending row for the same email: the `ON CONFLICT` clause above updates the existing row's `message` + `expires_at` atomically; re-trigger OTP (GoTrue rate-limits to 2/hour per email).
- `verify_jwt = false` (public endpoint — anyone can request a magic link for any email; GoTrue's own rate limit + email ownership is the security boundary).
- **Template**: follow `supabase/functions/update-customer-plan/index.ts` (Deno std `serve`, env via `Deno.env.get()`, no `@supabase/supabase-js` — call GoTrue's admin API via `fetch` with the service role key in the `Authorization` header).

#### 2. `exchange-owui-token` edge function

```
POST /functions/v1/exchange-owui-token
Body: { "token_hash": "...", "type": "magiclink" }
```

- `supabase.auth.admin.verifyOtp({ token_hash, type: 'magiclink' })` → Supabase session + user email. If verification fails → `401 { "error": "invalid_or_expired_token" }`.
- `SELECT id, message, status, expires_at FROM pending_signups WHERE email = $1 AND status = 'pending' AND expires_at > now() ORDER BY created_at DESC LIMIT 1`. If not found → `410 { "error": "expired_or_consumed" }`.
- Generate random password: `crypto.randomUUID() + crypto.randomUUID()` (64 chars, URL-safe, 256 bits of entropy). The user never sees it.
- **OWUI admin auth**: sign in with `OWUI_ADMIN_EMAIL` + `OWUI_ADMIN_PASSWORD` (vault secrets) via `POST http://open-webui:8080/api/v1/auths/signin` → admin JWT. Same pattern as `scripts/sync_plugins.py:319` (`authenticate()` at lines 314–332). The admin JWT is cached per-invocation only (edge functions are stateless).
- `POST http://open-webui:8080/api/v1/auths/signin { email, password: random }` (user signin, not admin):
  - **200** → existing user, password was already reset to this random value on a previous magic-link login. Use the returned JWT.
  - **401/404** → user doesn't exist or password doesn't match. Create: `POST http://open-webui:8080/api/v1/auths/add { name: email, email, password: random, role: 'user' }` (with admin JWT in `Authorization` header) → JWT.
    - **If `add` conflicts** (existing user with a known password — email already registered): the 3-step fallback:
      1. `GET http://open-webui:8080/api/v1/users/search?query=<email>` (admin JWT, bypasses Caddy 403 via Docker network).
      2. `POST http://open-webui:8080/api/v1/users/{id}/update { password: random }` (admin JWT).
      3. `POST http://open-webui:8080/api/v1/auths/signin { email, password: random }` → JWT.
- `UPDATE pending_signups SET status = 'consumed', updated_at = now() WHERE id = $row_id AND status = 'pending'` (atomic — if 0 rows affected, it was already consumed → 410).
- Return `200 { "jwt": "<owui_jwt>", "message": "<original_message>" }`.
- `verify_jwt = false` (the Supabase OTP is the auth boundary, not a Supabase JWT).

#### 3. `pending_signups` migration

```sql
-- 20260725000001_pending_signups.sql
CREATE EXTENSION IF NOT EXISTS pg_cron;

CREATE TABLE IF NOT EXISTS public.pending_signups (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email       text NOT NULL,
  message     text NOT NULL,
  status      text NOT NULL DEFAULT 'pending',
  owui_token  text,
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  expires_at  timestamptz NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pending_signups_email_status ON public.pending_signups (email, status);
CREATE INDEX IF NOT EXISTS idx_pending_signups_expires_at ON public.pending_signups (expires_at);

-- Partial unique index: at most one 'pending' row per email.
-- This backs the atomic upsert in auth-magic-link (INSERT ... ON CONFLICT)
-- so concurrent requests for the same email update the existing row instead
-- of inserting duplicates.
CREATE UNIQUE INDEX IF NOT EXISTS uniq_pending_signups_email_pending
  ON public.pending_signups (email) WHERE status = 'pending';

-- pg_cron cleanup: delete rows older than 1 hour
-- PREREQUISITE: confirm pg_cron is enabled before running this migration.
--   Run: SHOW shared_preload_libraries;  -- must include 'pg_cron'
--   pg_cron requires shared_preload_libraries='pg_cron' in postgresql.conf
--   (a Supabase-level config that lives out-of-tree in the self-hosted deployment).
--   If absent, CREATE EXTENSION will error and cron.schedule() will fail.
-- FALLBACK: if pg_cron is unavailable, skip the cron.schedule() block above and
--   deploy a Supabase scheduled edge function named `cleanup-pending-signups`
--   running every 15 min (cron: "*/15 * * * *") that executes:
--     DELETE FROM public.pending_signups WHERE created_at < now() - interval '1 hour'
--   via the service role key. See Validation §Prerequisites for the full procedure.
SELECT cron.schedule(
  'cleanup_pending_signups',
  '*/15 * * * *',
  $$DELETE FROM public.pending_signups WHERE created_at < now() - interval '1 hour'$$
);
```

**Note**: `pg_cron` is not referenced anywhere in this repo's `supabase/` directory (no `config.toml` entry, no migration, no init script), so its availability on the self-hosted instance must be confirmed before running the migration — see the prerequisite in the migration comment above and Validation §Prerequisites. The migration includes `CREATE EXTENSION IF NOT EXISTS pg_cron` (safe if already enabled, errors if `pg_cron` is not in `shared_preload_libraries`). If `pg_cron` is unavailable, either (i) enable it in the Supabase postgres config and restart, or (ii) replace the pg_cron job with the `cleanup-pending-signups` scheduled edge function described above. The `expires_at` check in `exchange-owui-token` is the functional safety net — cron is just housekeeping.

#### 4. Callback page (`landing/src/pages/auth/callback.astro`)

A static Astro page (new directory `landing/src/pages/auth/` — does not exist today) that:
1. Reads `token_hash` + `type` from `window.location.search`.
2. Shows a loading state ("Vérification de votre lien…").
3. `fetch('https://db.m3llm.cafe/functions/v1/exchange-owui-token', { method: 'POST', body: JSON.stringify({ token_hash, type }) })`.
4. On `200 { jwt, message }`: `window.location.replace('https://m3llm.cafe/auth?token=' + jwt + '&q=' + encodeURIComponent(message))`.
5. On `401`: show "Lien invalide ou expiré." + a link back to `/aslema`.
6. On `410`: show "Ce lien a déjà été utilisé." + a link back to `/aslema`.
7. On network error: show "Erreur de connexion. Réessayez." + retry button.

Uses `Base.astro` layout but **must not** trigger the `localStorage.token` redirect (the user doesn't have a token yet at this point — the redirect only fires when `?w=1` is present, which the callback URL won't have, so this is safe by design).

#### 5. Hero.tsx modification

Current state (`landing/src/components/blocks/Hero.tsx`, 102 lines): a plain text `<input>` (no id, no name, no `<form>`) with `handleInputRedirect` (line 28) that navigates to `signupUrl` (hardcoded `https://m3llm.cafe/auth?tab=signup` at line 25) on any interaction. **Zero React state** — no `useState`, no `useEffect`, no `fetch`. Hydrated with `client:load` from `aslema.astro:23`.

New behavior (complete state-management rewrite):
1. **State 1 — message input**: user types a message. On submit (Enter or button click), store the message in React state (`useState`) and transform the input to **email mode** (same DOM position, change `type="text"` → `type="email"`, change placeholder, change button label to "Recevoir mon lien").
2. **State 2 — email input**: user types email. On submit, `POST` to `auth-magic-link`. Show loading state on the button.
3. **State 3 — success**: "Un lien a été envoyé à `<email>`. Vérifiez votre boîte mail." + a "Retour" link to re-edit.
4. **State 4 — error**: show the error message from the edge function + retry.

The transformation is inline (no navigation, no route change). The message is carried in React state and sent to the edge function, which stores it in `pending_signups` and returns it through the callback flow.

**Back button**: in email mode, a "←" or "Retour" affordance lets the user go back to editing the message.

#### 6. i18n strings (`landing/src/i18n/content.ts`)

Add new UI strings in both `fr` and `ar` locales (the file is 70.7K, full i18n catalog). New keys needed:
- `emailPlaceholder` — "Votre email" / "بريدك الإلكتروني"
- `receiveLink` (button) — "Recevoir mon lien" / "أرسل لي الرابط"
- `checkEmail` (success) — "Un lien a été envoyé à {email}. Vérifiez votre boîte mail." / "تم إرسال رابط إلى {email}. تحقق من بريدك."
- `backToMessage` — "Retour" / "رجوع"
- `invalidLink` — "Lien invalide ou expiré." / "الرابط غير صالح أو منتهي الصلاحية."
- `alreadyUsed` — "Ce lien a déjà été utilisé." / "تم استخدام هذا الرابط بالفعل."
- `connectionError` — "Erreur de connexion. Réessayez." / "خطأ في الاتصال. حاول مرة أخرى."

#### 7. sed patch auto-submit (`scripts/build_openwebui.sh`)

Add a new grep-guarded sed patch (same style as the existing `isSameOrigin` patch at lines 90–101 and Whisper patches at lines 107–136) that modifies the OWUI chat page to auto-submit when `?q=` is present in the URL at load.

**Target file**: the Svelte component that handles the chat page load / initial prompt. In OWUI v0.10.2 (current `TAG` at `build_openwebui.sh:10`), this is likely `src/lib/components/chat/Chat.svelte` or `src/routes/(app)/+page.svelte`. The exact target must be identified during implementation by grepping for where URL search params are read on mount.

**Patch logic** (conceptual):
```javascript
// On chat page mount, if URL has ?q=, set it as the prompt and auto-submit
const q = new URLSearchParams(window.location.search).get('q');
if (q) {
  // set prompt input value
  // call submitPrompt() after a tick
  // clean ?q= from URL
}
```

**Guard**: `grep -q` for a sentinel string that only exists if the patch hasn't been applied yet. If the upstream source changes and the sentinel can't be found, print a WARNING and skip (same as existing patches). Cache-bust via `date -u > "$SRC/.patch-sentinel"` (line 98 pattern).

**Template** (follow the canonical pattern from `build_openwebui.sh:90-101`):
```bash
# Patch auto-submit ?q= prefilled prompt
TARGET_FILE="$SRC/<path-to-chat-svelte>"
if grep -q "<sentinel-that-only-exists-unpatched>" "$TARGET_FILE"; then
  sed -i 's#<old>#<new>#' "$TARGET_FILE"
  echo "  Patched auto-submit ?q= prefilled prompt"
  date -u +"%Y-%m-%dT%H:%M:%SZ" > "$SRC/.patch-sentinel"
else
  echo "  WARNING: <sentinel> pattern not found — auto-submit patch skipped!"
fi
```

**Update `AGENTS.md`** "Active sed patches" table to document the new patch.

#### 8. Caddyfile update

Add to the `@static` path list in `caddy/Caddyfile` (line 31):
```
/auth/callback /auth/callback/* /ar/auth/callback /ar/auth/callback/*
```
This ensures Caddy serves the callback page from `./landing/dist` (static, mounted at `/srv/landing` per `docker-compose.yml:41`) instead of proxying to OWUI. The `/auth` route itself (without `/callback`) stays on the catch-all → OWUI (OWUI's auth page handles `?token=`).

#### 9. `supabase/config.toml` update

- `additional_redirect_urls` (line 156): add `"https://m3llm.cafe/auth/callback"` to the existing list.
- Add function config blocks (after the existing `[functions.update-customer-plan]` block at line 408):
```toml
[functions.auth-magic-link]
verify_jwt = false

[functions.exchange-owui-token]
verify_jwt = false
```

#### 10. `deploy-supabase-functions.yml` update

Add to the `vault.create_secret` / `vault.update_secret` PL/pgSQL block:
```sql
SELECT id INTO secret_id FROM vault.secrets WHERE name = 'owui_base_url';
  IF found THEN PERFORM vault.update_secret(secret_id, '$OWUI_BASE_URL');
  ELSE PERFORM vault.create_secret('$OWUI_BASE_URL', 'owui_base_url'); END IF;
SELECT id INTO secret_id FROM vault.secrets WHERE name = 'owui_admin_email';
  IF found THEN PERFORM vault.update_secret(secret_id, '$OWUI_ADMIN_EMAIL');
  ELSE PERFORM vault.create_secret('$OWUI_ADMIN_EMAIL', 'owui_admin_email'); END IF;
SELECT id INTO secret_id FROM vault.secrets WHERE name = 'owui_admin_password';
  IF found THEN PERFORM vault.update_secret(secret_id, '$OWUI_ADMIN_PASSWORD');
  ELSE PERFORM vault.create_secret('$OWUI_ADMIN_PASSWORD', 'owui_admin_password'); END IF;
```
Add `OWUI_BASE_URL`, `OWUI_ADMIN_EMAIL`, `OWUI_ADMIN_PASSWORD` to the `envs:` list and the corresponding `secrets:`/`vars:` blocks. Values: `OWUI_BASE_URL = http://open-webui:8080` (Docker network path), `OWUI_ADMIN_EMAIL` and `OWUI_ADMIN_PASSWORD` from GitHub secrets (same values as `WEBUI_ADMIN_EMAIL` / `WEBUI_ADMIN_PASSWORD` in the root `.env`).

#### 11. `.env.example` (root) update

Document the new secrets for reference (actual values are GitHub Secrets → Supabase vault, not read from `.env` by the edge functions):
```env
# --- Magic-link auth (edge functions read these from Supabase vault, not from .env) ---
# OWUI_BASE_URL=http://open-webui:8080   # Docker network path (edge functions → OWUI)
# OWUI_ADMIN_EMAIL=                       # same as WEBUI_ADMIN_EMAIL
# OWUI_ADMIN_PASSWORD=                    # same as WEBUI_ADMIN_PASSWORD
```
The root `.env.example` already has `WEBUI_ADMIN_EMAIL` / `WEBUI_ADMIN_PASSWORD` at lines 36–40 and `OAUTH_MERGE_ACCOUNTS_BY_EMAIL=true` at line 33. The new entries are documentation-only (commented) since the edge functions deploy out-of-tree.

### Security

| Concern | Mitigation |
|---|---|
| **OWUI admin credentials in edge functions** | Stored as Supabase vault secrets (encrypted at rest), never in the landing bundle or client-side code. Retrieved at runtime by the edge function. |
| **Random password generation** | `crypto.randomUUID() + crypto.randomUUID()` (64 chars, URL-safe, 256 bits of entropy). Never communicated to the user. Pattern matches OWUI's own auto-provisioning for LDAP/OAuth users. |
| **Pending row TTL** | 15 minutes. `expires_at = now() + interval '15 minutes'`. The edge function checks `expires_at > now()` before issuing a JWT. Expired rows return 410 Gone. |
| **Single consumption** | `status` transitions `pending → consumed` atomically (`UPDATE ... WHERE status = 'pending'` — if 0 rows affected, it was already consumed). Replay → 410 Gone. |
| **GoTrue OTP single-use** | Supabase's `verifyOtp` is single-use by design. A replayed `token_hash` fails at GoTrue level before reaching the pending row check. |
| **Rate limiting** | GoTrue `email_sent = 2` per hour per email (`supabase/config.toml:192`). A user can request 2 magic links/hour. Acceptable for auth. The edge function should surface a 429 to the user if GoTrue rejects. |
| **Email enumeration** | The `auth-magic-link` function always returns 200 (even for unknown emails) to prevent enumeration. The `exchange-owui-token` function creates an account on first use — no "user not found" leak. |
| **CSRF on edge functions** | Both functions use POST with JSON body. `verify_jwt = false` is safe because: `auth-magic-link` is idempotent (sends an email, doesn't change auth state), `exchange-owui-token` requires a valid GoTrue OTP (single-use, time-limited). |
| **`?q=` injection** | The message is URL-encoded by the callback page and decoded by OWUI. The sed patch sets it as the prompt text (not as code). OWUI's prompt input is a contenteditable div — no HTML injection risk. |
| **Admin JWT leakage** | The edge function obtains the admin JWT per-invocation and does not log it or return it. Only the user's JWT is returned to the callback. |
| **Existing user password reset** | First magic-link login for an existing password-user resets their password to a random value. They can still log in via magic link but not via their old password. This is intentional (passwordless-first). In-product notice is deferred to a follow-up issue (see Risk #2); v1 resets silently. |

### Migration path to final target (issue #169)

This intermediate target is designed to migrate cleanly:
- All accounts created here use the user's email as the key. When Supabase becomes an OIDC provider for OWUI (#169), `OAUTH_MERGE_ACCOUNTS_BY_EMAIL=true` (`.env.example:33`) will merge these accounts on first OIDC login.
- The `pending_signups` table and both edge functions can be retired once OIDC is live (the OWUI native OIDC flow replaces the admin-API user provisioning).
- The sed patch for `?q=` auto-submit is independent of the auth method and remains useful regardless.

---

## Risks

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| 1 | **sed patch for `?q=` auto-submit breaks on OWUI version bump** | Medium | High — chat page won't auto-submit, user sees a prefilled but unsent message | grep guard + WARNING on skip (same as existing patches). Test after every OWUI version bump. Fallback: user manually presses Enter. |
| 2 | **Existing user can't log in with old password after magic-link login** | High (by design) | Medium — user confusion if they try their old password | Deferred to a follow-up issue — existing users are notified via email on first magic-link login (the `auth-magic-link` edge function can include a notice in the OTP email template, or a follow-up adds a one-time post-login banner via `{jwt, message, password_reset: true}` from `exchange-owui-token`). v1 does not surface an in-product notice; the password-reset is silent. Acceptable for passwordless-first. Resolved fully when OIDC (#169) lands. |
| 3 | **`/users/search` fallback path (search → update → signin) is complex** | Medium | Medium — 3 API calls instead of 1, more failure modes | Only triggered for existing users with a password on first magic-link login. After that, the random password is stable and `signin` succeeds directly. Order: try `signin` first, then `add`, then `search+update+signin` as last resort. |
| 4 | **GoTrue `email_sent = 2/hour` is too tight** | Low | Low — user waits up to 30 min for reset | Acceptable for auth. If needed, raise via Supabase env config (out-of-tree). |
| 5 | **Edge function can't reach `open-webui:8080` on Docker network** | Low | High — entire flow fails | The `open-webui` container is on `supabase_default` (external network, `docker-compose.yml:244, 298`). Verify network connectivity during implementation with a test edge function. Fallback: call OWUI via `https://m3llm.cafe` (through Caddy) — but then `/users/search` is blocked and the 3-step fallback path is unavailable. |
| 6 | **SMTP not configured in local dev** | Certain | Low — local dev uses GoTrue dev mailer (inbucket on port 54324) | Document that magic-link only works end-to-end in prod (or with inbucket running locally). |
| 7 | **`pg_cron` not enabled on self-hosted Supabase** | Low | Low — pending rows accumulate (small table) | Confirm via `SHOW shared_preload_libraries;` (see Validation §Prerequisites). If `pg_cron` is unavailable, deploy the `cleanup-pending-signups` scheduled edge function (every 15 min) as fallback. Rows are also cleaned by the `expires_at` check (they just linger until then). |
| 8 | **Caddy `@static` list grows unwieldy** | Low | Low — maintenance burden | Acceptable. The list is already long; adding 4 entries is incremental. |
| 9 | **`?q=` message is lost if user opens the magic link in a different browser** | Medium | Medium — user lands in chat with no message | The message is stored in `pending_signups` and returned by `exchange-owui-token`, so it survives cross-device. The redirect to `/auth?token=...&q=...` carries it. If the user switches browsers mid-flow, the cookie/token won't be there but the message is in the URL. |
| 10 | **Race condition: two magic links for the same email** | Low | Low — second OTP supersedes the first | `pending_signups` row is updated (not duplicated) — `message` + `expires_at` are refreshed. The first OTP becomes unusable (GoTrue single-use). |
| 11 | **Hero.tsx rewrite breaks existing i18n / hydration** | Low | Medium — landing page broken | The rewrite preserves the `useTranslations(lang)` pattern and `client:load` hydration. Test both `fr` and `ar` locales after the change. |

---

## Validation

### Prerequisites (confirm before implementation begins)

1. **OWUI `/auth?token=` handling** — clone the OWUI fork at the pinned `TAG` (`v0.10.2`, see `scripts/build_openwebui.sh:10`) and confirm the `/auth` route consumes a `?token=` query param (expected in `src/routes/auth/+page.svelte` via `searchParams.get('token')` → sets `token` cookie + `localStorage.token` → redirects to `/`). If present, the callback page redirects to `/auth?token=<jwt>&q=<message>` and OWUI handles the rest. If absent, the callback page (`landing/src/pages/auth/callback.astro`) must set the `token` cookie + `localStorage.token` itself before redirecting to `/?q=<message>`; the sed patch then only handles `?q=` auto-submit. This gates Decision #5 and acceptance criterion #3.

2. **`pg_cron` availability** — on the self-hosted Supabase, run `SHOW shared_preload_libraries;`. It must include `pg_cron`. If it does, the migration's `CREATE EXTENSION IF NOT EXISTS pg_cron` + `cron.schedule(...)` will succeed. If it does not, either (i) enable `pg_cron` in the Supabase postgres config (`shared_preload_libraries = 'pg_cron'`) and restart Postgres, or (ii) skip the `cron.schedule(...)` block in the migration and deploy a Supabase scheduled edge function named `cleanup-pending-signups` (schedule `*/15 * * * *`) that executes `DELETE FROM public.pending_signups WHERE created_at < now() - interval '1 hour'` via the service role key. The `expires_at` check in `exchange-owui-token` is the functional safety net; cron is housekeeping only.

### Acceptance criteria

1. **Inline email capture**: typing a message on `/Aslema` and submitting transforms the input to email mode inline (no navigation). Entering an email and clicking "Recevoir mon lien" sends a POST to the edge function and shows a success state.
2. **Magic link email**: an email is received within 1 minute containing a link to `https://m3llm.cafe/auth/callback?token_hash=...&type=magiclink`.
3. **New user flow**: clicking the link → callback page → redirect to `/auth?token=<jwt>&q=<message>` → OWUI chat with the message auto-sent. The user appears in OWUI's user list with `role=user`.
4. **Existing user flow**: same as above, but the user's OWUI account is reused (password reset to random). No duplicate account.
5. **Returning user**: a user with a valid `localStorage.token` visiting `/Aslema` (or `/` with the `m3llm_aslema` cookie) is redirected to `/` (the chat). No magic-link flow triggered.
6. **Expired link**: clicking a magic link older than 15 min shows "Lien invalide ou expiré."
7. **Replayed link**: clicking a magic link twice shows "Ce lien a déjà été utilisé." on the second click.
8. **Cleanup**: `pending_signups` rows older than 1 hour are deleted by pg_cron.
9. **No OWUI fork**: the only OWUI change is the sed patch in `build_openwebui.sh`. No files under `openweb-ui/src/` or `openweb-ui/backend/` are modified (except the sed-patched upstream files at build time).
10. **i18n**: both `fr` and `ar` locales render the new Hero states and callback error messages correctly.

### E2E browser test (mandatory per AGENTS.md)

After deploy, test on `https://m3llm.cafe`:

**Use case 1 — happy path (new user)**:
1. Navigate to `https://m3llm.cafe/aslema` in a fresh browser session (no `localStorage.token`).
2. Type a message in the Hero input. Submit. Verify the input transforms to email mode inline.
3. Enter a test email. Submit. Verify the success state appears.
4. Check the test email inbox. Click the magic link.
5. Verify the callback page loads, then redirects to `/auth?token=...&q=...`.
6. Verify OWUI loads the chat with the original message auto-sent.
7. Screenshot the final chat state.

**Use case 2 — edge case (expired link)**:
1. Request a magic link. Wait 16+ minutes (or use a test row with a short TTL).
2. Click the link. Verify the "Lien invalide ou expiré." error page.
3. Verify no OWUI session is created.

**Use case 3 — returning user**:
1. With a valid `localStorage.token`, navigate to `https://m3llm.cafe/?w=1` (or `/aslema?w=1`).
2. Verify redirect to `/` (the chat). No magic-link flow triggered.

**Deploy wait**: this change touches `landing/**`, `caddy/Caddyfile`, `supabase/functions/**`, `supabase/config.toml`, `supabase/migrations/`, `scripts/build_openwebui.sh`, `.github/workflows/deploy-supabase-functions.yml`, `.env.example`. This triggers:
- `deploy.yml` (full infra: Caddy + landing + OWUI rebuild for sed patch) — **~20-30 min**.
- `deploy-supabase-functions.yml` (edge functions + vault secrets) — **~5 min**.
- `db-migrations.yml` (pending_signups migration) — **~3 min**.

Wait 30 min before first poll, then poll every 5 min until all three workflows are `completed` + `success`. Confirm `headSha` matches the commit.

### Unit/integration tests

- **Edge functions**: unit test the email validation, pending row logic, and OWUI API call sequencing (mock the fetch calls). Test the 3-step fallback path (signin → add → search+update+signin).
- **Hero.tsx**: unit test the state machine (message mode → email mode → success/error states) with React Testing Library.
- **Callback page**: unit test the URL param extraction + fetch + redirect logic.
- **Migration**: test that the table + indexes + cron job are created correctly (run against a local Supabase).

---

## References

- **Issue**: [ankaboot-source/m3llm#170](https://github.com/ankaboot-source/m3llm/issues/170) — Magic-link passwordless sur /Aslema via Edge Function + admin API OWUI (Approche A)
- **Related issue**: [ankaboot-source/m3llm#169](https://github.com/ankaboot-source/m3llm/issues/169) — Supabase as OIDC provider for OWUI (final target)
- **Existing spec convention**: `specs/2026-07-24-146-engineer-tool-2d-dimensioned.md`
- **OWUI admin API auth pattern**: `scripts/sync_plugins.py:314-332` (`authenticate()` — `POST /api/v1/auths/signin` with admin email+password → JWT; the literal signin call is at line 319)
- **OWUI API request helper**: `scripts/sync_plugins.py:395-419` (`api_request()` — urllib with retries)
- **Existing edge function pattern**: `supabase/functions/update-customer-plan/index.ts` (Deno std `serve`, vault secret retrieval, `verify_jwt = false`, no `@supabase/supabase-js`)
- **Existing sed patch pattern**: `scripts/build_openwebui.sh:90-136` (grep guard + `sed -i` + `.patch-sentinel` cache-bust)
- **Caddy routing**: `caddy/Caddyfile:6-55` (static list at line 31 + catch-all to OWUI at lines 47–54) + `caddy/Caddyfile:22-25` (`/users/search` 403 block) + `caddy/Caddyfile:41-45` (`@root_not_welcomed` redirect with `m3llm_aslema` cookie check)
- **Base.astro redirect logic**: `landing/src/layouts/Base.astro:37-66` (`localStorage.token` at line 51 + `?w=1` → redirect to `/`; sets `m3llm_aslema` cookie at line 53)
- **Supabase Auth config**: `supabase/config.toml:150-237` (`[auth]`, `[auth.rate_limit]` with `email_sent = 2` at line 192, `[auth.email]` with SMTP commented at lines 230–237)
- **Edge function config**: `supabase/config.toml:408-409` (existing `[functions.update-customer-plan]` block — template for new function blocks)
- **Edge function deploy workflow**: `.github/workflows/deploy-supabase-functions.yml` (SSH + `cp -r` + vault sync + restart)
- **Docker network**: `docker-compose.yml:244` (`open-webui` on `supabase_default` external network) + `docker-compose.yml:298` (`supabase_default` network definition)
- **Two `.env.example` files**: root `.env.example` (258 lines, OWUI env, `OAUTH_MERGE_ACCOUNTS_BY_EMAIL=true` at line 33, `WEBUI_ADMIN_EMAIL/PASSWORD` at lines 36–40) + `config/.env.example` (44 lines, plugin-sync env)
- **AGENTS.md sections**: "Source-level sed patches (build-time)", "Functional E2E Test (browser)", "OpenWebUI Customization"