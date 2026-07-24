# Magic-link passwordless sur /Aslema — Approche A (Edge Function orchestre, OWUI stateless)

> **Issue:** [ankaboot-source/m3llm#170](https://github.com/ankaboot-source/m3llm/issues/170)
> **Date:** 2026-07-24
> **Status:** Planning spec — defines the architecture, components, and validation for a passwordless magic-link auth flow on `/Aslema` where Supabase Edge Functions orchestrate everything and OpenWebUI is used stateless via its admin API. No OWUI fork; one sed patch for auto-submit.
> **Base branch:** `main`

---

## Problem

The `/Aslema` landing page (`landing/src/pages/aslema.astro`) has a fake chat input in `Hero.tsx` that today does nothing useful: clicking it or pressing Enter always navigates to `https://m3llm.cafe/auth?tab=signup` (a URL that currently 404s — no `/auth` route exists in Caddy's static list, and OWUI's SPA login page is `/login` not `/auth`). The typed message is discarded. Users who want to chat must manually sign up on OpenWebUI with a password — friction that kills conversion.

The goal is to turn that fake input into a real chat entry point: the user types a message, enters their email inline, receives a magic link by email, clicks it, and lands in the chat with their message already sent — without ever typing a password.

### Why this approach (Approche A)

The issue specifies **Approche A**: a Supabase Edge Function orchestrates the entire auth flow, and OpenWebUI is consumed statelessly via its admin API. No OWUI code changes are needed (except a sed patch for auto-submitting the prefilled `?q=` message). This is an intermediate target designed to migrate cleanly to the final target (Supabase as OIDC provider for OWUI, issue #169), where accounts created here by email will merge automatically via `OAUTH_MERGE_ACCOUNTS_BY_EMAIL=true` (`.env.example:33`).

### Discrepancies between the issue and the actual codebase

The issue body makes several assumptions that do not match the current codebase. This spec reconciles them:

| # | Issue assumption | Codebase reality | Spec resolution |
|---|---|---|---|
| 1 | "Admin API key OWUI (`sk-...`)" | No `sk-` static admin key exists anywhere. The only OWUI admin auth path is `POST /api/v1/auths/signin` with `WEBUI_ADMIN_EMAIL` + `WEBUI_ADMIN_PASSWORD` → JWT (see `scripts/sync_plugins.py:317-324`). | Edge functions store OWUI admin email+password as Supabase vault secrets and signin each invocation to obtain a JWT. |
| 2 | "GET /api/v1/users/search?query=<email>" | Caddy blocks `/api/v1/users/search` with a hardcoded 403 (`caddy/Caddyfile:22-25`, citing GHSA-w9f8-gxf9-rhvw). | Edge functions call OWUI directly on the Docker network (`http://open-webui:8080/...`), bypassing Caddy entirely. The `open-webui` container is on the `supabase_default` external network (`docker-compose.yml`), so Supabase edge functions can reach it by container name. |
| 3 | "SMTP production déjà configuré" | `supabase/config.toml` has `[auth.email.smtp]` commented out (local-dev defaults). SMTP is configured out-of-tree in the self-hosted Supabase deployment via `M3LLM_SUPABASE_SMTP_*` vars in `.github/workflows/deploy-supabase-stack.yml`. | The magic-link flow depends on prod SMTP being live (it is). No `config.toml` SMTP change needed for prod. Local dev uses GoTrue's dev mailer (inbucket). |
| 4 | "Astro callback page délègue tout le travail serveur aux Edge Functions" | `@supabase/supabase-js` is NOT a dependency of `landing/package.json`. The landing is a pure static build (Astro 6, no SSR adapter). | The callback page is a thin static page that extracts `token_hash` + `type` from the URL and POSTs to the `exchange-owui-token` edge function. No Supabase SDK needed in the landing bundle — the edge function does `verifyOtp` server-side with the service role key. |
| 5 | "site_url" / `emailRedirectTo` | `supabase/config.toml` has `site_url = "http://127.0.0.1:3000"` and `additional_redirect_urls = ["https://127.0.0.1:3000"]`. GoTrue only allows redirects to URLs in the allow-list. | Add `https://m3llm.cafe/auth/callback` to `additional_redirect_urls` in `config.toml` (local dev) and to the prod Supabase env (ansible-supabase, out-of-tree). The edge function also passes `emailRedirectTo` per-call. |
| 6 | Components table lists 7 items | Missing: Caddyfile update (route `/auth/callback` to static), `config.toml` update (redirect allow-list + function configs), `deploy-supabase-functions.yml` update (new vault secrets), `.env.example` documentation. | Spec adds these as required components. |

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
- **Returning users**: if `localStorage.token` exists, the existing `Base.astro` redirect logic already sends them to `/` (the chat). Magic link is only requested when the OWUI session has expired.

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
          → returns JWT
      → if 200: JWT obtained (existing user, password was reset — see below)
    → UPDATE pending_signups SET status='consumed', owui_token=NULL WHERE id=$row_id
    → 200 {jwt, message} → callback.astro does 302 to /auth?token=<jwt>&q=<message_url_encoded>

OWUI loads /auth?token=<jwt>&q=<message>
  → OWUI sets cookie 'token' (native behavior)
  → sed patch: if URL has ?q=, prefill chat input and call submitPrompt()
  → user is in chat, message sent, never typed a password
```

**Key architectural decisions:**

1. **Edge functions call OWUI on the Docker network** (`http://open-webui:8080`), not through Caddy. This bypasses the Caddy-level 403 on `/api/v1/users/search` and avoids TLS overhead. The `open-webui` container is on the `supabase_default` external network, reachable from the Supabase edge-runtime container.

2. **No `/users/search` needed.** Instead of searching for the user first, the edge function attempts `POST /api/v1/auths/signin` with a random password. If it fails (401/404), the user doesn't exist (or the password doesn't match) → create via `POST /api/v1/auths/add`. If it succeeds, the user exists and the password was already reset to the random value on a previous magic-link login. This avoids the Caddy-blocked search endpoint entirely and reduces API calls. **Important**: for existing users who have a password they know, this resets their password to a random value they'll never see — they can still use magic link to log in, but can no longer use their old password. This is acceptable for a passwordless-first flow and aligns with the migration to OIDC (#169) where passwords become irrelevant.

3. **`exchange-owui-token` does `verifyOtp` server-side** with the service role key. The landing callback page never touches Supabase directly — no `@supabase/supabase-js` dependency needed in the landing bundle. This keeps the service role key server-side only.

4. **The `pending_signups` row is the consumption anchor.** The OTP itself is single-use (GoTrue), but the pending row adds a second layer: it carries the original message (so the edge function can return it to the callback) and enforces a 15-min TTL + single consumption (`status` transition `pending → consumed`). A replay of the same `token_hash` fails at GoTrue's `verifyOtp` (already consumed). A replay with a new OTP for the same pending row fails because the row is already `consumed`.

5. **OWUI `/auth?token=` is native.** OWUI's auth page already reads a `token` query param, stores it as the `token` cookie + `localStorage.token`, and redirects to `/`. The `?q=` param is preserved through this redirect and read by the sed patch on the chat page.

### Components

| # | Component | Path | Action | Responsibility |
|---|---|---|---|---|
| 1 | Edge Function `auth-magic-link` | `supabase/functions/auth-magic-link/index.ts` | Create | Receives `{email, message}`, validates email, inserts `pending_signups` row, calls `supabase.auth.admin.signInWithOtp()` with `emailRedirectTo`. Returns 200. |
| 2 | Edge Function `exchange-owui-token` | `supabase/functions/exchange-owui-token/index.ts` | Create | Receives `{token_hash, type}`, verifies OTP via `supabase.auth.admin.verifyOtp()`, fetches the pending row, signs in to OWUI (or creates user), marks row consumed, returns `{jwt, message}`. |
| 3 | Migration `pending_signups` | `supabase/migrations/20260725000001_pending_signups.sql` | Create | Creates `pending_signups` table + pg_cron cleanup job. |
| 4 | Callback page | `landing/src/pages/auth/callback.astro` | Create | Static page: extracts `token_hash` + `type` from URL, POSTs to `exchange-owui-token`, redirects to `/auth?token=<jwt>&q=<message>`. Shows a loading spinner + error states. |
| 5 | Hero.tsx | `landing/src/components/blocks/Hero.tsx` | Modify | Transform input from message → email inline on submit. POST `{email, message}` to `auth-magic-link`. Show "Check your email" state. Preserve the typed message through the flow. |
| 6 | sed patch auto-submit | `scripts/build_openwebui.sh` | Modify | Add a grep-guarded sed patch that makes the chat page auto-submit when `?q=` is present at load. Cache-bust via `.patch-sentinel`. |
| 7 | Caddyfile | `caddy/Caddyfile` | Modify | Add `/auth/callback` + `/auth/callback/*` + `/ar/auth/callback` + `/ar/auth/callback/*` to the `@static` path list so Caddy serves the callback page from the landing dist (not OWUI). |
| 8 | `supabase/config.toml` | `supabase/config.toml` | Modify | Add `https://m3llm.cafe/auth/callback` to `additional_redirect_urls`. Add `[functions.auth-magic-link]` + `[functions.exchange-owui-token]` blocks with `verify_jwt = false` (public endpoints). |
| 9 | `deploy-supabase-functions.yml` | `.github/workflows/deploy-supabase-functions.yml` | Modify | Add `OWUI_BASE_URL`, `OWUI_ADMIN_EMAIL`, `OWUI_ADMIN_PASSWORD` to the vault secrets sync block (PL/pgSQL `vault.create_secret` / `vault.update_secret`). Add corresponding `secrets:`/`vars:`/`envs:` entries. |
| 10 | `.env.example` | `.env.example` | Modify | Document the new secrets needed by the edge functions (for local dev / reference). |

### Component details

#### 1. `auth-magic-link` edge function

```
POST /functions/v1/auth-magic-link
Body: { "email": "user@example.com", "message": "salut m3llm" }
```

- Validate email format (basic regex). Reject empty `message` (the whole point is to carry it through).
- `INSERT INTO pending_signups (id, email, message, status, expires_at) VALUES (gen_random_uuid(), $1, $2, 'pending', now() + interval '15 minutes')`.
- Retrieve Supabase service role key from vault (same pattern as `update-customer-plan/index.ts`).
- `supabase.auth.admin.signInWithOtp({ email, email_redirect_to: 'https://m3llm.cafe/auth/callback' })`.
- Return `200 { "status": "pending", "expires_in": 900 }`.
- On duplicate pending row for the same email (unlikely but possible): update the existing row's `message` + `expires_at` and re-trigger OTP (GoTrue rate-limits to 2/hour per email).
- `verify_jwt = false` (public endpoint — anyone can request a magic link for any email; GoTrue's own rate limit + email ownership is the security boundary).

#### 2. `exchange-owui-token` edge function

```
POST /functions/v1/exchange-owui-token
Body: { "token_hash": "...", "type": "magiclink" }
```

- `supabase.auth.admin.verifyOtp({ token_hash, type: 'magiclink' })` → Supabase session + user email. If verification fails → `401 { "error": "invalid_or_expired_token" }`.
- `SELECT id, message, status, expires_at FROM pending_signups WHERE email = $1 AND status = 'pending' AND expires_at > now() ORDER BY created_at DESC LIMIT 1`. If not found → `410 { "error": "expired_or_consumed" }`.
- Generate random password: `crypto.randomUUID() + crypto.randomUUID()` (64 chars, URL-safe). The user never sees it.
- `POST http://open-webui:8080/api/v1/auths/signin { email, password: random }`:
  - **200** → existing user, password was already reset to this random value on a previous magic-link login (or it's a coincidence — astronomically unlikely). Use the returned JWT.
  - **401/404** → user doesn't exist or password doesn't match. Create: `POST http://open-webui:8080/api/v1/auths/add { name: email, email, password: random, role: 'user' }` → JWT.
    - **Note on existing users with a known password**: the first magic-link login for such a user will fail `signin` (random password ≠ their password), then `add` will also fail (email already exists). In that case: the edge function must reset the password. Since `/users/search` is blocked at Caddy but the edge function bypasses Caddy, it can call `GET http://open-webui:8080/api/v1/users/search?query=<email>` with the admin JWT. If found, `POST http://open-webui:8080/api/v1/users/{id}/update { password: random }` then `POST /api/v1/auths/signin`. This 3-step path (search → update → signin) is the fallback when `add` returns a conflict.
- `UPDATE pending_signups SET status = 'consumed', updated_at = now() WHERE id = $row_id`.
- Return `200 { "jwt": "<owui_jwt>", "message": "<original_message>" }`.
- `verify_jwt = false` (the Supabase OTP is the auth boundary, not a Supabase JWT).

**OWUI admin auth**: the edge function needs an admin JWT to call `/api/v1/auths/add` and `/api/v1/users/{id}/update`. It obtains it by signing in with `OWUI_ADMIN_EMAIL` + `OWUI_ADMIN_PASSWORD` (stored as vault secrets) via `POST /api/v1/auths/signin` — the same pattern as `scripts/sync_plugins.py:317-324`. The admin JWT is cached per-invocation (not across invocations — each edge function call is stateless).

#### 3. `pending_signups` migration

```sql
-- 20260725000001_pending_signups.sql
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

CREATE INDEX idx_pending_signups_email_status ON public.pending_signups (email, status);
CREATE INDEX idx_pending_signups_expires_at ON public.pending_signups (expires_at);

-- pg_cron cleanup: delete rows older than 1 hour
-- (requires pg_cron extension, already enabled in self-hosted Supabase)
SELECT cron.schedule(
  'cleanup_pending_signups',
  '*/15 * * * *',
  $$DELETE FROM public.pending_signups WHERE created_at < now() - interval '1 hour'$$
);
```

**Note**: verify `pg_cron` is enabled on the self-hosted Supabase before relying on it. If not, use a Supabase scheduled edge function instead (Supabase supports `pg_cron` + `pg_net` for HTTP-scheduled functions). The migration should `CREATE EXTENSION IF NOT EXISTS pg_cron;` first (safe if already enabled).

#### 4. Callback page (`landing/src/pages/auth/callback.astro`)

A static Astro page that:
1. Reads `token_hash` + `type` from `window.location.search`.
2. Shows a loading state ("Vérification de votre lien…").
3. `fetch('https://db.m3llm.cafe/functions/v1/exchange-owui-token', { method: 'POST', body: JSON.stringify({ token_hash, type }) })`.
4. On `200 { jwt, message }`: `window.location.replace('https://m3llm.cafe/auth?token=' + jwt + '&q=' + encodeURIComponent(message))`.
5. On `401`: show "Lien invalide ou expiré." + a link back to `/aslema`.
6. On `410`: show "Ce lien a déjà été utilisé." + a link back to `/aslema`.
7. On network error: show "Erreur de connexion. Réessayez." + retry button.

Uses `Base.astro` layout but **must not** trigger the `localStorage.token` redirect (the user doesn't have a token yet at this point — the redirect only fires when `?w=1` is present, which the callback URL won't have, so this is safe by design).

#### 5. Hero.tsx modification

Current state (`landing/src/components/blocks/Hero.tsx`): a plain text input with `handleInputRedirect` that navigates to `signupUrl` on any interaction. No state, no fetch, no message preservation.

New behavior:
1. **State 1 — message input**: user types a message. On submit (Enter or button click), store the message in React state and transform the input to **email mode** (same DOM position, change `type="text"` → `type="email"`, change placeholder, change button label to "Recevoir mon lien").
2. **State 2 — email input**: user types email. On submit, `POST` to `auth-magic-link`. Show loading state on the button.
3. **State 3 — success**: "Un lien a été envoyé à `<email>`. Vérifiez votre boîte mail." + a "Retour" link to re-edit.
4. **State 4 — error**: show the error message from the edge function + retry.

The transformation is inline (no navigation, no route change). The message is carried in React state and sent to the edge function, which stores it in `pending_signups` and returns it through the callback flow.

**Back button**: in email mode, a "←" or "Retour" affordance lets the user go back to editing the message.

#### 6. sed patch auto-submit (`scripts/build_openwebui.sh`)

Add a new grep-guarded sed patch (same style as the existing `isSameOrigin` and Whisper patches) that modifies the OWUI chat page to auto-submit when `?q=` is present in the URL at load.

**Target file**: the Svelte component that handles the chat page load / initial prompt. In OWUI v0.10.2, this is likely `src/lib/components/chat/Chat.svelte` or `src/routes/(app)/+page.svelte`. The exact target must be identified during implementation by grepping for where URL search params are read on mount.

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

**Guard**: `grep -q` for a sentinel string that only exists if the patch hasn't been applied yet. If the upstream source changes and the sentinel can't be found, print a WARNING and skip (same as existing patches). Cache-bust via `date -u > "$SRC/.patch-sentinel"`.

**Update `AGENTS.md`** sed patches table to document the new patch.

#### 7. Caddyfile update

Add to the `@static` path list in `caddy/Caddyfile` (currently around line 30):
```
/auth/callback /auth/callback/* /ar/auth/callback /ar/auth/callback/*
```
This ensures Caddy serves the callback page from `./landing/dist` (static) instead of proxying to OWUI. The `/auth` route itself (without `/callback`) stays on the catch-all → OWUI (OWUI's auth page handles `?token=`).

#### 8. `supabase/config.toml` update

- `additional_redirect_urls`: add `"https://m3llm.cafe/auth/callback"` to the existing list.
- Add function config blocks:
```toml
[functions.auth-magic-link]
verify_jwt = false

[functions.exchange-owui-token]
verify_jwt = false
```

#### 9. `deploy-supabase-functions.yml` update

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
Add `OWUI_BASE_URL`, `OWUI_ADMIN_EMAIL`, `OWUI_ADMIN_PASSWORD` to the `envs:` list and the corresponding `secrets:`/`vars:` blocks. Values: `OWUI_BASE_URL = http://open-webui:8080` (Docker network path), `OWUI_ADMIN_EMAIL` and `OWUI_ADMIN_PASSWORD` from GitHub secrets (same values as `WEBUI_ADMIN_EMAIL` / `WEBUI_ADMIN_PASSWORD` in `.env`).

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
| **Existing user password reset** | First magic-link login for an existing password-user resets their password to a random value. They can still log in via magic link but not via their old password. This is intentional (passwordless-first) and documented in the UX. |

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
| 2 | **Existing user can't log in with old password after magic-link login** | High (by design) | Medium — user confusion if they try their old password | Document in the UX ("magic link is now your login method"). Acceptable for passwordless-first. Resolved fully when OIDC (#169) lands. |
| 3 | **`/users/search` fallback path (search → update → signin) is complex** | Medium | Medium — 3 API calls instead of 1, more failure modes | Only triggered for existing users with a password on first magic-link login. After that, the random password is stable and `signin` succeeds directly. Consider: always try `signin` first, then `add`, then `search+update+signin` as last resort. |
| 4 | **GoTrue `email_sent = 2/hour` is too tight** | Low | Low — user waits up to 30 min for reset | Acceptable for auth. If needed, raise via Supabase env config (out-of-tree). |
| 5 | **Edge function can't reach `open-webui:8080` on Docker network** | Low | High — entire flow fails | The `open-webui` container is on `supabase_default` (external network). Verify network connectivity during implementation with a test edge function. Fallback: call OWUI via `https://m3llm.cafe` (through Caddy) — but then `/users/search` is blocked and the 3-step fallback path is unavailable. |
| 6 | **SMTP not configured in local dev** | Certain | Low — local dev uses GoTrue dev mailer (inbucket) | Document that magic-link only works end-to-end in prod (or with inbucket running locally). |
| 7 | **`pg_cron` not enabled on self-hosted Supabase** | Low | Low — pending rows accumulate (small table) | Migration includes `CREATE EXTENSION IF NOT EXISTS pg_cron`. If it fails, rows are cleaned by the `expires_at` check (they just linger). Add a manual cleanup script as fallback. |
| 8 | **Caddy `@static` list grows unwieldy** | Low | Low — maintenance burden | Acceptable. The list is already long; adding 4 entries is incremental. |
| 9 | **`?q=` message is lost if user opens the magic link in a different browser** | Medium | Medium — user lands in chat with no message | The message is stored in `pending_signups` and returned by `exchange-owui-token`, so it survives cross-device. The redirect to `/auth?token=...&q=...` carries it. If the user switches browsers mid-flow, the cookie/token won't be there but the message is in the URL. |
| 10 | **Race condition: two magic links for the same email** | Low | Low — second OTP supersedes the first | `pending_signups` row is updated (not duplicated) — `message` + `expires_at` are refreshed. The first OTP becomes unusable (GoTrue single-use). |

---

## Validation

### Acceptance criteria

1. **Inline email capture**: typing a message on `/Aslema` and submitting transforms the input to email mode inline (no navigation). Entering an email and clicking "Recevoir mon lien" sends a POST to the edge function and shows a success state.
2. **Magic link email**: an email is received within 1 minute containing a link to `https://m3llm.cafe/auth/callback?token_hash=...&type=magiclink`.
3. **New user flow**: clicking the link → callback page → redirect to `/auth?token=<jwt>&q=<message>` → OWUI chat with the message auto-sent. The user appears in OWUI's user list with `role=user`.
4. **Existing user flow**: same as above, but the user's OWUI account is reused (password reset to random). No duplicate account.
5. **Returning user**: a user with a valid `localStorage.token` visiting `/Aslema` is redirected to `/` (existing `Base.astro` behavior, unchanged).
6. **Expired link**: clicking a magic link older than 15 min shows "Lien invalide ou expiré."
7. **Replayed link**: clicking a magic link twice shows "Ce lien a déjà été utilisé." on the second click.
8. **Cleanup**: `pending_signups` rows older than 1 hour are deleted by pg_cron.
9. **No OWUI fork**: the only OWUI change is the sed patch in `build_openwebui.sh`. No files under `openweb-ui/src/` or `openweb-ui/backend/` are modified (except the sed-patched upstream files at build time).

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
- **OWUI admin API auth pattern**: `scripts/sync_plugins.py:317-324` (`POST /api/v1/auths/signin` with admin email+password → JWT)
- **Existing edge function pattern**: `supabase/functions/update-customer-plan/index.ts` (vault secret retrieval, `verify_jwt = false`)
- **Existing sed patch pattern**: `scripts/build_openwebui.sh:80-136` (grep guard + `sed -i` + `.patch-sentinel` cache-bust)
- **Caddy routing**: `caddy/Caddyfile:6-55` (static list + catch-all to OWUI) + `caddy/Caddyfile:22-25` (`/users/search` 403 block)
- **Base.astro redirect logic**: `landing/src/layouts/Base.astro:37-66` (`localStorage.token` + `?w=1` → redirect to `/`)
- **Supabase Auth config**: `supabase/config.toml:150-237` (`[auth]`, `[auth.rate_limit]`, `[auth.email]`)
- **Edge function deploy workflow**: `.github/workflows/deploy-supabase-functions.yml` (SSH + `cp -r` + vault sync + restart)
- **AGENTS.md sections**: "Source-level sed patches (build-time)", "Functional E2E Test (browser)", "OpenWebUI Customization"