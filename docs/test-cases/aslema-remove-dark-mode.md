# Test Cases: Remove Dark Mode from Landing Page /aslema

Issue: #242
Branch: fix/aslema-remove-dark-mode

## Context

The landing page (`/aslema`, `/ar/aslema`) currently respects the OS `prefers-color-scheme: dark` preference and inverts to a dark theme. Issue #242 asks to remove dark mode entirely so the page always renders in the light (cream/mocha) theme regardless of OS preference.

No JavaScript test framework is configured in `landing/` (package.json has only dev/build/preview/lint/format scripts). Verification is therefore build-success + grep assertions + E2E browser visual check.

## Test Cases

### TC-DM-001 — Build succeeds after dark-mode removal
**Preconditions:** Worktree on `fix/aslema-remove-dark-mode`, `landing/node_modules` installed.
**Steps:** Run `npm run build` in `landing/`.
**Expected:** Build completes with exit code 0, `landing/dist/` is regenerated, no Astro/Tailwind errors about missing `.dark` selectors or broken `dark:` variants.

### TC-DM-002 — No prefers-color-scheme trigger in Base.astro
**Steps:** `grep -n "prefers-color-scheme" landing/src/layouts/Base.astro`
**Expected:** No matches. The FOUC inline script that added `document.documentElement.classList.add('dark')` is removed.

### TC-DM-003 — No dual-avatar markup in Hero.tsx
**Steps:** `grep -n "dark:hidden\|hidden dark:block\|m3llm-avatar-dark" landing/src/components/blocks/Hero.tsx`
**Expected:** No matches. Hero renders a single light avatar (`/m3llm-avatar.png`).

### TC-DM-004 — No dual-avatar markup in GlobalModals.tsx
**Steps:** `grep -n "dark:hidden\|hidden dark:block\|m3llm-avatar-dark" landing/src/components/GlobalModals.tsx`
**Expected:** No matches. Voice modal renders a single light avatar.

### TC-DM-005 — No `.dark` selector blocks in global.css (except the harmless @custom-variant)
**Steps:** `grep -n "^\.dark {" landing/src/styles/global.css` and `grep -n "^\.dark \." landing/src/styles/global.css`
**Expected:** No matches for either. The `@custom-variant dark (&:is(.dark *));` declaration on line 6 is intentionally KEPT (harmless when no `.dark` class is ever added; removing it would break shadcn ui `dark:` utility compilation).

### TC-DM-006 — E2E: page renders light theme under OS dark preference
**Preconditions:** `deploy-landing.yml` CI green on the PR; deployed sha matches the PR head.
**Steps:** Open `https://m3llm.cafe/aslema` in a browser with OS dark-mode preference enabled. Screenshot the hero + value-props sections.
**Expected:** Page renders in the light cream/mocha theme (Floral White `#fff8ed` background, Deep Mocha `#4a3a30` accents). No dark inversion of `inversion-block`, hero-cafe-bg, motto-warm, or voice-modal-card. Avatar is the light `m3llm-avatar.png`, not `m3llm-avatar-dark.png`.

### TC-DM-007 — E2E: Arabic page also renders light theme
**Steps:** Open `https://m3llm.cafe/ar/aslema` under OS dark-mode preference. Screenshot.
**Expected:** Same light theme as TC-DM-006. RTL layout intact, Harmattan font applied.

## Out of Scope

- shadcn `ui/*.tsx` components retain their baked-in `dark:` Tailwind utilities (library-generated, out of scope). They compile to dead CSS since no `.dark` class is ever added to `<html>`.
- `landing/public/m3llm-avatar-dark.png` is left in place (unused asset; removing it is out of scope for this issue).
- `@custom-variant dark` declaration in global.css line 6 is intentionally kept.