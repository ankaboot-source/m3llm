# Internal Auth & JWT Disable Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Secure the communication between Supabase Edge Functions and LiteLLM via Caddy using a custom `X-Internal-Auth` header and disable the default Supabase JWT verification for the `update-customer-plan` function.

**Architecture:** 
1. The Edge Function is configured to skip built-in JWT checks (keeping manual Service Role checks).
2. The Edge Function sends both `Authorization` (LiteLLM) and `X-Internal-Auth` (Caddy) headers.
3. Caddy validates the `X-Internal-Auth` header against an environment variable to permit the proxy request.

**Tech Stack:** Deno (Edge Functions), Caddy, Docker Compose.

---

### Task 1: Disable Supabase JWT Verification

**Files:**
- Create: `supabase/functions/update-customer-plan/config.json`

**Step 1: Define the configuration**
Create the file with `verify_jwt` set to `false`.

```json
{
  "verify_jwt": false
}
```

**Step 2: Commit**
```bash
git add supabase/functions/update-customer-plan/config.json
git commit -m "chore: disable JWT verification for update-customer-plan"
```

---

### Task 2: Update Edge Function to send X-Internal-Auth

**Files:**
- Modify: `supabase/functions/update-customer-plan/index.ts`
- Modify: `supabase/functions/update-customer-plan/repository.ts`

**Step 1: Update Repository to handle the new header**
Modify `repository.ts` to accept the internal token and include it in fetch headers.

**Step 2: Update Index to pass the secret**
Modify `index.ts` to retrieve `INTERNAL_AUTH_TOKEN` from the environment.

**Step 3: Commit**
```bash
git add supabase/functions/update-customer-plan/index.ts supabase/functions/update-customer-plan/repository.ts
git commit -m "feat: add X-Internal-Auth header to edge function"
```

---

### Task 3: Configure Caddy and Infrastructure

**Files:**
- Modify: `docker-compose.yml`
- Modify: `caddy/Caddyfile`

**Step 1: Pass secret to Caddy container**
Add the `INTERNAL_AUTH_TOKEN` to the `caddy` service environment.

**Step 2: Update Caddyfile with header matcher**
Update the `litellm` block to check for the header.

**Step 3: Commit**
```bash
git add docker-compose.yml caddy/Caddyfile
git commit -m "config: allow X-Internal-Auth in Caddy"
```

---

### Task 4: Verification

**Step 1: Set the secret**
Add a secure random string to your local `.env`.

**Step 2: Test Edge Function (Local)**
Invoke the function without a JWT but with the service role key.

**Step 3: Verify Caddy blocking**
Try to hit the LiteLLM proxy directly without the header.
