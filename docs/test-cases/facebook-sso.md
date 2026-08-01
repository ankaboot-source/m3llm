# Test Cases — Facebook SSO (Issue #235)

Covers the "Continue with Facebook" SSO flow added to the m3llm landing page.
The flow reuses the existing magic-link callback (`/auth/callback`) and the
`exchange-owui-token` Edge Function, with one backward-compatible change: the
Edge Function no longer rejects requests that have no `pending_signups` row.

## Legend

- **TC-FB-###** — Facebook SSO test case IDs
- **TC-ML-###** — Magic-link regression test case IDs (must NOT break)

---

## 1. Facebook SSO — Happy Path

### TC-FB-001 — Facebook button renders on landing page (fr)
**Given** the landing page at `/aslema` (French)
**When** the Hero section renders
**Then** a "Continuer avec Facebook" button is visible above the existing
"Créer un compte" / "Se connecter" CTAs, with an "ou" divider between them.
**And** the button links to `/auth/v1/authorize?provider=facebook&redirect_to=https://m3llm.cafe/auth/callback`.

### TC-FB-002 — Facebook button renders on landing page (ar, RTL)
**Given** the landing page at `/aslema` with Arabic locale (`?lang=ar`)
**When** the Hero section renders
**Then** a "أكمل مع Facebook" button is visible with an "أو" divider.
**And** the layout respects RTL direction.

### TC-FB-003 — Facebook OAuth initiation (authorize redirect)
**Given** a user clicks the "Continue with Facebook" button
**When** the browser requests `/auth/v1/authorize?provider=facebook&redirect_to=https://m3llm.cafe/auth/callback`
**Then** Caddy proxies the request to GoTrue (`host.docker.internal:8000`).
**And** GoTrue responds with a 302 redirect to Facebook's OAuth dialog.

### TC-FB-004 — Facebook callback → GoTrue → m3llm callback
**Given** Facebook completes the OAuth flow and redirects to `https://db.m3llm.cafe/auth/v1/callback?code=...`
**When** GoTrue exchanges the code and mints a Supabase access_token
**Then** GoTrue redirects the browser to `https://m3llm.cafe/auth/callback#access_token=...`.

### TC-FB-005 — exchange-owui-token handles missing pending_signups row
**Given** a Facebook SSO user arrives at `/auth/callback` with a valid Supabase access_token
**And** there is NO `pending_signups` row for their email (Facebook SSO does not pre-create one)
**When** `callback.astro` POSTs the access_token to `/functions/v1/exchange-owui-token`
**Then** the Edge Function returns 200 with `{ token: <OWUI JWT>, message: "Connecté. Pose ta question à m3llm." }`.
**And** it does NOT call `markPendingSignupConsumed` (no row to mark).
**And** the OWUI user is created (if new) or found (if existing), same as the magic-link flow.

### TC-FB-006 — Full E2E login (browser)
**Given** a Facebook test account with a verified email
**When** the user clicks "Continue with Facebook", completes Facebook OAuth, and lands on `/auth/callback`
**Then** `localStorage.token` is set with the OWUI JWT.
**And** the user is redirected to `/?q=Connecté. Pose ta question à m3llm.` (default message).
**And** the chat input is pre-filled with the default message.

---

## 2. Magic-Link Regression (must NOT break)

### TC-ML-001 — Magic-link flow still works end-to-end
**Given** a user types a message + email on the landing page and clicks "Recevoir mon lien"
**When** the magic-link email arrives and the user clicks the link
**Then** GoTrue redirects to `/auth/callback#access_token=...`.
**And** `exchange-owui-token` finds the `pending_signups` row, returns the pre-typed message.
**And** `markPendingSignupConsumed` is called on the row.
**And** the user lands on `/?q=<pre-typed message>`.

### TC-ML-002 — Expired magic-link row still returns 410
**Given** a magic-link user whose `pending_signups` row has expired (TTL 15min) or been consumed
**When** `exchange-owui-token` is called and `fetchPendingSignup` returns null
**Then** the function uses the default message (NOT a 410 error).
**Note:** The previous 410 behavior is intentionally removed — Facebook SSO users
never have a pending_signups row, so the 410 was a hard blocker. The default
message fallback is the new contract for all "no row" cases.

### TC-ML-003 — OWUI native signup/login still works
**Given** a user clicks "Créer un compte" or "Se connecter" on the landing page
**When** they complete the OWUI native auth flow at `/auth?tab=signup` or `?tab=login`
**Then** they are logged in to OpenWebUI. (Unchanged — no Facebook SSO impact.)

---

## 3. Config / Infra

### TC-CFG-001 — supabase/config.toml has Facebook provider enabled
**Given** the local dev `supabase/config.toml`
**When** `[auth.external.facebook]` is read
**Then** `enabled = true`, `client_id = "env(SUPABASE_AUTH_EXTERNAL_FACEBOOK_CLIENT_ID)"`,
`secret = "env(SUPABASE_AUTH_EXTERNAL_FACEBOOK_SECRET)"`.

### TC-CFG-002 — Caddy proxies /auth/v1/* on m3llm.cafe
**Given** the `m3llm.cafe` Caddy block
**When** a request hits `/auth/v1/authorize` or `/auth/v1/callback`
**Then** it is reverse-proxied to `host.docker.internal:8000` (GoTrue).

### TC-CFG-003 — .env.example documents Facebook vars
**Given** `.env.example`
**Then** `SUPABASE_AUTH_EXTERNAL_FACEBOOK_CLIENT_ID` and `SUPABASE_AUTH_EXTERNAL_FACEBOOK_SECRET` are present with placeholder values.

### TC-CFG-004 — Deploy workflow injects Facebook env on prod
**Given** the `deploy-supabase-functions.yml` workflow
**When** the `self-hosted-supabase-functions` job runs
**Then** `FACEBOOK_CLIENT_ID` and `FACEBOOK_CLIENT_SECRET` secrets are transferred via SSH.
**And** the script writes `SUPABASE_AUTH_EXTERNAL_FACEBOOK_*` to `~/supabase/docker/.env` before restarting Supabase.

---

## 4. Edge Cases

### TC-EDGE-001 — Facebook returns no email
**Given** a Facebook user whose profile has no verified email
**When** GoTrue completes the OAuth exchange
**Then** GoTrue rejects the signup (email is required for OWUI user creation).
**Note:** `email_optional = false` in config.toml enforces this.

### TC-EDGE-002 — Facebook email matches existing OWUI user
**Given** a Facebook user whose email already has an OWUI account (from magic-link or Google OAuth)
**When** `exchange-owui-token` runs
**Then** the existing OWUI user is found, password rotated, and a new JWT minted.
**And** no duplicate OWUI user is created.

### TC-EDGE-003 — Facebook OAuth app misconfigured (wrong redirect URI)
**Given** the Facebook app's OAuth redirect URI is NOT `https://db.m3llm.cafe/auth/v1/callback`
**When** Facebook completes OAuth
**Then** Facebook shows an error page (redirect URI mismatch). No m3llm-side error.

---

## Verification Plan

| Test | Method | When |
|---|---|---|
| TC-FB-001, TC-FB-002 | Browser screenshot of landing page (fr + ar) | After deploy |
| TC-FB-003 | `curl -I https://m3llm.cafe/auth/v1/authorize?provider=facebook&redirect_to=https://m3llm.cafe/auth/callback` → expect 302 | After deploy |
| TC-FB-005 | Unit test of `exchange-owui-token` with no pending_signups row | Local (Deno) or post-deploy API call |
| TC-FB-006 | Full browser E2E with Facebook test account | After deploy (manual) |
| TC-ML-001 | Browser E2E magic-link flow | After deploy (regression) |
| TC-ML-003 | Browser E2E OWUI native signup | After deploy (regression) |
| TC-CFG-001–004 | `git diff` review | Pre-merge |