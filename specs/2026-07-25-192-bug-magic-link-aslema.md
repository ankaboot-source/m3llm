# Spec #192 — Fix magic-link on `/aslema`: 405/500 on `POST /functions/v1/auth-magic-link` + "Recevoir mon lien" button overflow

- **Issue:** [ankaboot-source/m3llm#192](https://github.com/ankaboot-source/m3llm/issues/192)
- **Base branch:** `main`
- **Feature branch:** `looper/planner/192-bug-magic-link-aslema`
- **Related:** PR #180 (merged, closed #170), issue #146, spec PR #173 for #170
- **Date:** 2026-07-25

---

## 1. Problem

The magic-link passwordless sign-in flow on `https://m3llm.cafe/aslema` is broken in production. A user types a message, presses Enter, types their email, presses Enter (or clicks "Recevoir mon lien"), and sees:

> Erreur. Réessaie ou utilise les boutons ci-dessous.

Two distinct defects are reported:

### 1.1 Backend — `POST /functions/v1/auth-magic-link` fails

The issue title reports **HTTP 405 Method Not Allowed**. Live investigation against production reveals the *current* state is more nuanced:

| Request | Live result | Source |
|---|---|---|
| `GET /functions/v1/auth-magic-link` | **405** `{"error":"method not allowed"}` | Edge Function itself (`index.ts:99-101`) |
| `OPTIONS /functions/v1/auth-magic-link` | **204** (CORS preflight OK) | Edge Function (`index.ts:95-97`) |
| `POST /functions/v1/auth-magic-link` `{"email":"test@example.com","message":"hi"}` | **500** `{"error":"pending_signups insert failed (404): {\"code\":\"PGRST205\",...,\"message\":\"Could not find the table 'public.pending_signups' in the schema cache\"}"}` | Edge Function → PostgREST |

So the function **is deployed and running** (Kong routes to it, it returns its own JSON with CORS headers). The 405 the user observed corresponds to a non-POST request (e.g. a browser GET, a stale retry, or a pre-deploy state). The actual POST path is **500** because the `public.pending_signups` table does not exist on the production database.

**Root cause of the missing table:** the migration `supabase/migrations/20260725000000_pending_signups.sql` **never applied successfully** on production. The `db-migrations.yml` workflow run for commit `3a05562` (PR #180) completed with `conclusion: failure`. The failure is in the `DO $$ ... $$` block (lines 28-48):

```sql
PERFORM cron.unschedule('cleanup-pending-signups');
```

The SQL comment on lines 34-36 claims:

> Unschedule any previous job with the same name so re-running the migration is idempotent. cron.unschedule returns boolean and is a no-op if the job does not exist.

This is **incorrect**. `cron.unschedule(jobname)` raises `XX000 — could not find valid entry for job 'cleanup-pending-signups'` when no job with that name exists (it does not return boolean/false for a missing job). Because the `DO $$` block has **no `EXCEPTION WHEN` wrapper**, the error propagates, the `INSERT INTO supabase_migrations.schema_migrations` never runs, and `supabase db push` exits 1. Supabase's transactional migration format rolls back the entire batch — so the `CREATE TABLE public.pending_signups` (lines 5-12) is also rolled back, even though it executed before the failing `cron.unschedule`.

Result: `pending_signups` table missing → Edge Function's `POST /rest/v1/pending_signups` gets HTTP 404 `PGRST205` → function throws → returns 500 → frontend shows the error phase.

### 1.2 Frontend — "Recevoir mon lien" button text overflows

The send button `.hero-send-btn` (`landing/src/styles/global.css:611-621`) is a **fixed 40×40 px circle**:

```css
.hero-send-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 9999px;
  color: var(--primary);
  background: transparent;
  transition: background 0.3s ease, transform 0.3s ease;
}
```

In `Hero.tsx:168-172`, when `phase === 'email'`, the button content switches from a single 26×26 jasmine SVG icon to a `<span>` containing the text "Recevoir mon lien" (fr, ~14 chars) plus a 20×20 jasmine SVG:

```tsx
{phase === 'email' ? (
  <span className="inline-flex items-center gap-1.5 text-sm font-semibold">
    {t('sendLinkButton')}
    <JasmineSvg size={20} />
  </span>
) : phase === 'error' ? (
  <JasmineSvg size={26} />
) : (
  <JasmineSvg size={26} />
)}
```

The text (~14 chars at `text-sm` ≈ 14px) cannot fit horizontally inside a 40px-wide circle. There is no `white-space`, `min-width`, `padding`, or phase-specific override. The text leaks outside the button bounds. The Arabic variant `استلم رابطي` (~10 chars) also overflows.

The `message` and `error` phases render only an icon and are unaffected — the overflow is exclusive to the `email` phase.

---

## 2. Goals

1. **`POST /functions/v1/auth-magic-link` returns 200** `{"ok":true}` for a valid `{email, message}` body on production — the `pending_signups` row is inserted and the Supabase Auth OTP email is sent.
2. **The `pending_signups` migration applies cleanly** on production and is **idempotent** (re-running it does not error on `cron.unschedule` for a missing job).
3. **Pressing Enter in the email field** submits the form (triggers the magic-link request). *(Already works — `Hero.tsx:150-155` handles `onKeyDown` Enter for the email phase. Verify, do not regress.)*
4. **Clicking "Recevoir mon lien"** submits the form. *(Already works — `Hero.tsx:159-163` handles `onClick` for the email phase. Verify, do not regress.)*
5. **The "Recevoir mon lien" text fits inside the button** without overflow, in both French and Arabic, on both light and dark themes, across mobile and desktop widths.
6. **No regression** to the `message` phase (icon-only circular button) or the `error` phase.

---

## 3. Approach

Two independent fixes — one backend (blocking), one frontend (cosmetic). They touch separate files and can be developed and deployed in parallel, but both must land before the issue is closed.

### 3.1 Backend — make the migration idempotent + apply it on production

**File:** `supabase/migrations/20260725000000_pending_signups.sql` (lines 28-48)

The `DO $$` block must not raise when the `cleanup-pending-signups` cron job does not exist. Two acceptable approaches (pick one):

**Option A — guard with `EXISTS` against `cron.job` (preferred, no exception swallowing):**

Replace line 37 (`PERFORM cron.unschedule('cleanup-pending-signups');`) with:

```sql
IF EXISTS (
    SELECT 1 FROM cron.job
    WHERE jobname = 'cleanup-pending-signups'
      AND username = current_user
) THEN
    PERFORM cron.unschedule('cleanup-pending-signups');
END IF;
```

This checks the `cron.job` catalog table before calling `unschedule`, so the error is never raised. The `username = current_user` predicate mirrors `cron.unschedule(jobname)`'s internal lookup (`cron_unschedule_named` in pg_cron's `src/job_metadata.c` scans by both `jobname` and `username = current_user`), so the guard passes only when `unschedule` is guaranteed to succeed — including the role-mismatch case where a job with the same name exists but is owned by a different role. It is deterministic and does not hide other errors.

**Option B — wrap in `EXCEPTION WHEN OTHERS`:**

```sql
BEGIN
    PERFORM cron.unschedule('cleanup-pending-signups');
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'cleanup-pending-signups job not found; skipping unschedule';
END;
```

This swallows any error from `unschedule`. Less precise than Option A (would also hide a genuine failure unrelated to "job not found"), but simpler.

**Recommendation: Option A** — it targets the exact condition (job exists) without a catch-all.

**Production apply:** after the migration file is fixed and merged to `main`, the `db-migrations.yml` workflow will re-run on push (triggered by `supabase/migrations/**` path changes). `supabase db push` will see the migration is not in `supabase_migrations.schema_migrations` (because it never applied) and will apply it. Verify the workflow goes green and the table exists afterward.

If the workflow does not re-trigger automatically (e.g. because the file content change is only inside a `DO` block and the path filter still matches), trigger `db-migrations.yml` manually via `workflow_dispatch`.

**No Edge Function code change is required** — `supabase/functions/auth-magic-link/index.ts` is correct. The 405 for non-POST is by design (the function only accepts POST + OPTIONS). The 500 will disappear once the table exists.

### 3.2 Frontend — fix the button overflow in the email phase

**Files:**
- `landing/src/components/blocks/Hero.tsx:157-178` (the button render)
- `landing/src/styles/global.css:611-621` (the `.hero-send-btn` rule)

The cleanest fix: keep the circular icon button for the `message` and `error` phases, and switch to a **pill-shaped button** for the `email` phase. Two sub-approaches:

**Option A — CSS-only, phase-scoped class (preferred, minimal JSX change):**

1. In `Hero.tsx`, add a conditional class to the button when `phase === 'email'`:

```tsx
className={`hero-send-btn text-primary shrink-0 disabled:opacity-50${phase === 'email' ? ' hero-send-btn-wide' : ''}`}
```

2. In `global.css`, add after the `.hero-send-btn` block (after line 621):

```css
.hero-send-btn-wide {
  width: auto;
  min-width: 40px;
  padding: 0 1rem;
  white-space: nowrap;
}
```

This overrides the fixed `width: 40px` with `width: auto`, adds horizontal padding so the text + icon breathe, and `white-space: nowrap` prevents the text from wrapping. The `border-radius: 9999px` is inherited so it stays a pill. The `height: 40px` is inherited so it matches the input height.

**Option B — separate button element for the email phase:**

Render a distinct `<button class="hero-send-pill ...">` for `phase === 'email'` and keep the circular `.hero-send-btn` for the other phases. More JSX churn, but clearer separation.

**Recommendation: Option A** — one extra class, no structural JSX change, the hover/focus styles in `.hero-input-premium:hover .hero-send-btn` still apply because `.hero-send-btn-wide` is also `.hero-send-btn`.

**Arabic variant:** the Arabic string `استلم رابطي` is shorter but still wider than 40px; the pill fix covers both. Verify in the AR page (`landing/src/pages/ar/aslema.astro`).

**Dark mode:** the button uses `color: var(--primary)` and `background: transparent` — no change needed; the pill inherits the same tokens. Verify visually.

> **Note — divergence from issue #192's stated acceptance criteria.** Issue #192 lists two frontend acceptance criteria that this spec does not fully honor: (1) "The 'Recevoir mon lien' text fits inside the **input chat field**, not the jasmin button" and (2) "The jasmin button is removed or repurposed (it has no purpose at this point)." The pill-button approach above keeps the CTA text inside the jasmin button (now a pill) and keeps the button as the submit trigger. This was chosen over the issue's input-field preference because the button is the form's submit trigger (`Hero.tsx:159-163` `onClick`), moving the CTA text into the input field would require a larger UX redesign (placeholder vs. inline label, focus/empty states, RTL handling), and the pill preserves the existing interaction model (Enter or click submits). The implementer should confirm with the issue author before building the pill; if the issue's preference should be honored instead, revise Goal #5 and this section to move the CTA text into the input field (as a placeholder or inline label) and remove/repurpose the jasmin button. Either way, the spec should not silently contradict the issue it closes.

---

## 4. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **Migration still fails on re-apply** (e.g. `pg_cron` extension state differs, or `cron.job` table name is different in the self-hosted Supabase version) | Medium | High — table still missing, feature still broken | Test the migration locally against the self-hosted Supabase stack first (`docker compose -f supabase/docker/docker-compose.yml up`, run `supabase db push`). Check the `db-migrations.yml` logs after the push. If it fails again, read the exact error and adjust. |
| **`supabase db push` does not re-apply** because it thinks the migration already ran (if a partial schema_migrations entry exists) | Low | High | Check `SELECT * FROM supabase_migrations.schema_migrations WHERE version = '20260725000000';` on prod. If a row exists but the table doesn't, the migration will need a manual `psql` apply or a new migration file with a fresh timestamp. |
| **OTP email not delivered** (Supabase Auth SMTP misconfigured on self-hosted) | Low | Medium — table insert succeeds, function returns 200, but user never gets the email | Out of scope for this issue (the issue is about the 405/500 + button). If discovered, file a separate issue. The function returns 200 as long as the Supabase `/auth/v1/otp` call returns 2xx, regardless of actual delivery. |
| **Button pill breaks the input row layout** on very narrow mobile widths (the pill + input overflow the `.hero-input-premium` container) | Low | Low | The container is `max-w-2xl` (672px) with `flex items-center gap-3`; the input is `flex-1` and the button is `shrink-0`. On a 320px screen the pill (~140px) + input (~150px) + gaps fit. Test at 360px and 320px viewport widths. If needed, reduce pill padding to `0 0.75rem` on mobile via a media query. |
| **CORS `Allow-Origin` locked to `https://m3llm.cafe`** blocks local dev testing | Low | Low | Out of scope — the function is production-only. Local dev can test the migration + button CSS without calling the live function. |
| **`cron.schedule` itself fails** if `pg_cron` is enabled but not configured (e.g. missing `cron.database_name` setting) | Low | Medium — migration fails again | The `EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_cron')` guard on line 33 means `cron.schedule` only runs if the extension is actually installed. If `pg_cron` is installed but misconfigured, that is a separate infra issue. The `EXISTS` guard against `cron.job` for the unschedule (Option A) is safe regardless. |

---

## 5. Validation

### 5.1 Backend (migration + Edge Function)

- [ ] **Migration applies locally:** run `supabase db push` against a local self-hosted Supabase stack; confirm `pending_signups` table exists and `supabase_migrations.schema_migrations` has the row. Run it a second time; confirm it is a no-op (no error, no duplicate).
- [ ] **Migration applies on production:** after merge to `main`, confirm `db-migrations.yml` workflow is `completed` + `success`. Confirm `headSha` matches the merge commit.
- [ ] **Table exists on production:** `psql` query (or Supabase Studio) `SELECT to_regclass('public.pending_signups');` returns `pending_signups`, not NULL.
- [ ] **`POST /functions/v1/auth-magic-link` returns 200:** `curl -X POST https://m3llm.cafe/functions/v1/auth-magic-link -H 'Content-Type: application/json' -d '{"email":"<test-email>","message":"hello"}'` returns `{"ok":true}` with HTTP 200. (Use a real inbox you control to verify the magic-link email arrives.)
- [ ] **Non-POST still returns 405 (by design):** `curl -i https://m3llm.cafe/functions/v1/auth-magic-link` (GET) returns 405 `{"error":"method not allowed"}`. This is expected and not a bug.
- [ ] **OPTIONS preflight still returns 204:** `curl -i -X OPTIONS https://m3llm.cafe/functions/v1/auth-magic-link` returns 204 with CORS headers.

### 5.2 Frontend (button overflow)

- [ ] **Visual check — French:** load `https://m3llm.cafe/aslema`, type a message, press Enter, confirm the "Recevoir mon lien" text fits inside the pill button with no overflow. Screenshot.
- [ ] **Visual check — Arabic:** load `https://m3llm.cafe/ar/aslema`, repeat, confirm `استلم رابطي` fits. Screenshot.
- [ ] **Mobile width:** DevTools at 360px and 320px viewport — confirm the pill + input do not overflow the container and the text is not clipped.
- [ ] **Dark mode:** toggle dark theme, confirm the pill is legible (text + icon visible against the container background).
- [ ] **No regression — message phase:** the circular icon button still renders as a 40×40 circle with the jasmine SVG.
- [ ] **No regression — error phase:** the circular icon button still renders; the error text + retry link below are unaffected.

### 5.3 E2E (browser, per AGENTS.md)

- [ ] **Happy path:** on `https://m3llm.cafe/aslema`, type a message → Enter → type a real email → click "Recevoir mon lien" → confirm the success phase shows `Lien envoyé ! Vérifie ton email.` (i18n key `linkSentSuccess`). Confirm the email arrives and the magic link redirects to `/auth/callback` → `/?q=<message>` with the user authenticated.
- [ ] **Edge case — invalid email:** type `not-an-email` → click → confirm the error phase shows (the function returns 400 `email is not valid`).
- [ ] **Edge case — empty message:** (if reachable) confirm the message phase does not advance to email on empty input (`Hero.tsx:53-54` guards this).

### 5.4 Deploy wait

This change touches `supabase/migrations/**` (triggers `db-migrations.yml`, ~5 min) and `landing/src/**` (triggers the landing deploy workflow). Wait per the AGENTS.md table before E2E testing. Confirm the deployed sha matches the merge commit.