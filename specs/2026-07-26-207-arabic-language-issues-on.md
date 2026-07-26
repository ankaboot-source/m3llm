# Arabic language issues on `/aslema` landing page

> **Issue:** [ankaboot-source/m3llm#207](https://github.com/ankaboot-source/m3llm/issues/207)
> **Date:** 2026-07-26
> **Status:** Implementation spec — three bounded fixes (Arabic font sizing, Tunisian copy voice, RTL correctness) on the existing `/ar/aslema` landing page.
> **Base branch:** `main`

---

## Problem

The Arabic version of the landing page at `/ar/aslema` "does not feel well" for three reasons reported in the issue:

1. **Font size is too small.** Arabic script (with diacritics, denser glyphs, and taller x-height characteristics) requires a larger font size than French/Latin to be equally readable. The current page applies the same font-size scale to both languages and has **no Arabic-specific font-size override**.
2. **The text does not feel Tunisian.** The Arabic copy mixes Tunisian darja (`كيفاش`, `نجم`, `وش`, `كيما`, `باش`, `بنبرات بلادنا`) with Modern Standard Arabic (`متجذّر`, `الضيافة`, `مكيافة`, `مكافحة`) and inconsistent punctuation (ASCII `,` mixed with Arabic `،`). The user references existing Tunisian sites (artify.tn, takiacademy.com, tunisietelecom.tn/particulier) as the target feel.
3. **The voice button's jasmine loader is not RTL-reversed** (should be on the left instead of the right), and there are broader RTL issues to find and fix across the landing page.

### Current state (grounded in the codebase)

The landing page is an Astro 5 + Tailwind 4 + React 19 static site in `landing/`. A single `landing/src/pages/aslema.astro` renders **both** French (`/aslema`, `lang="fr" dir="ltr"`) and Arabic (`/ar/aslema`, `lang="ar" dir="rtl"`) by switching on the URL prefix via `getLangFromUrl()`. `landing/src/pages/ar/aslema.astro` is an alias route with identical content. All copy lives in `landing/src/i18n/content.ts` (AR keys at lines 114-223, plus per-capability `*Ar` fields at 234-722 and FAQ `qAr`/`aAr` at 730-784). RTL is set on `<html dir>` in `landing/src/layouts/Base.astro:13`.

**Fonts:** The only Arabic web font is **Harmattan** (Google Fonts, weights 400/700), loaded conditionally on RTL pages in `Base.astro:29-33`. Latin fallback is self-hosted DM Sans. Font-family vars in `landing/src/styles/global.css:128-141` and re-asserted at `:root` in lines 313-319 put Harmattan first. The single RTL-specific CSS rule in the entire 1793-line stylesheet is `[dir="rtl"] body { font-family: 'Harmattan', system-ui, sans-serif; }` (`global.css:470-473`).

**Font sizes (the "too small" concern):** No Arabic-specific size override exists. The Arabic body copy users actually read sits at **0.85rem–0.9rem (13.6px–14.4px)** in several places:

| Selector | File:line | Size | Used for |
|---|---|---|---|
| `.value-promise-subtle` | `global.css:1657` | `0.9rem` (14.4px) | Section subhead |
| `.promise-card-hook` | `global.css:878` | `0.85rem` (13.6px) | Card hook text |
| `.value-pillar-desc` | `global.css:1453` | `0.9rem` (14.4px) | Pillar descriptions (long body copy) |
| `.chat-text` | `global.css:998` | `0.9rem` (14.4px) | Capability chat-demo bubbles |
| `.hero-send-btn-text` | `global.css:698` | `0.9rem` (14.4px) | Send-link button label |
| `.section-heading` | `global.css:386` | `clamp(1.25rem, 3vw, 1.75rem)` (20-28px) | Section headings |
| `.promise-title` | `global.css:777` | `clamp(1.1rem, 2.5vw, 1.4rem)` (17.6-22.4px) | Promise h3 |
| `.promise-card-title` | `global.css:869` | `1rem` (16px) | Card titles |
| `.motto` (hero h1) | `global.css:376` | `clamp(1.75rem, 5vw, 3rem)` (28-48px) | Hero motto (only generously-sized text) |

For Arabic script with diacritics, 13.6–14.4px body text is on the small side; the French version uses the same sizes so the issue is structural but more visible in Arabic.

**Tunisian voice (the "does not feel Tunisian" concern):** Verbatim samples from `content.ts`:
- `inputPlaceholder` (AR): `مرحبا، كيفاش نجم نعاونك؟` — darja ✓
- `pillar1Desc` (AR): `ما عندناش تأثير بالسياسة الخارجية الأمريكية… m3llm متجذّر في القيم التونسية: الضيافة، المذهب المالكي…` — darja + MSA mix, ASCII/Arabic comma mix
- `pillar5Desc` (AR): `…ماشي خيار, هي سيادتنا المعرفية مضمونة.` — ASCII comma `,` (inconsistent with Arabic `،` elsewhere)
- `voiceBody` (AR): `m3llm يهضر و يسمع. صوتو هو صوت عبد العزيز العروي, تونسي، صوتو، نبرتو، دفؤو.` — ASCII comma + Arabic comma in the same sentence

The voice persona (عبد العزيز العروي / Abdelaziz Laroui) is a real Tunisian cultural reference — keep it. The problem is **inconsistency**: darja and MSA alternate within the same paragraph, and punctuation is mixed. Tunisian reference sites (artify.tn, takiacademy.com, tunisietelecom.tn/particulier) lean consistently into a Tunisian-flavored Arabic voice rather than alternating registers.

**RTL / voice-button-loader (the RTL concern):** The codebase uses **physical properties almost everywhere** — only one logical property exists in the whole stylesheet (`inset-inline-end: 1rem` on `.voice-modal-close`, `global.css:1668`). Confirmed RTL bugs:

| Element | File:line | Current (physical) | RTL effect |
|---|---|---|---|
| **Voice CTA jasmine loader** (the one called out in the issue) | `global.css:1540` (`.voice-cta-jasmine`) | `position: absolute; right: 1.05rem;` | Jasmine bloom pinned to physical right edge of button. Under RTL the text is right-aligned, so the bloom stacks against the right wall instead of nestling next to the text on the start side. **Should be on the left under RTL.** |
| Floating QuickNav | `QuickNav.tsx:149` | `fixed top-4 left-4 z-50 md:left-1/2 md:-translate-x-1/2` | Nav floats on physical left = the **end** side for Arabic readers. Should be on the right (start side) under RTL. |
| Chat-bubble tails | `global.css:1004, 1026-1027, 1075` | `border-bottom-right-radius` / `border-bottom-left-radius` (physical) | Chat bubble "tail" corner points the wrong way under RTL. |
| `.jasmine-hover::after` decoration | `global.css:21, 19-44` | `padding-right: 2.4rem; right: 0.6rem;` | Hover bloom lands on the wrong side of `.jasmine-hover` buttons under RTL. |
| `.promise-card-accent` gradient bar | `global.css:833-848` | `left: 0` | Accent bar on the wrong edge of the card under RTL. |
| LanguagePicker container | `aslema.astro:19` | `fixed top-4 right-4 z-40` | Accidentally correct (right = start side for AR), but not logical. |

**Already RTL-neutral (no change needed):** All CSS rotations/scales are symmetric (`voiceGlowRotate` 0→360°, `jasmineSpin` 0→360°, `jasmineFloat` ±6°, `voiceIconBounce` scale, `jasminePulse` 0→180°, `voice-modal-close:hover` rotate 90°, `.hero-send-btn:focus-within` rotate 8°). The hero send button (`.hero-send-btn`, `Hero.tsx:170-183`) is a flex child and is naturally RTL-correct. The voice modal and legal modal already set `dir={isRtl ? 'rtl' : 'ltr'}` explicitly (`GlobalModals.tsx:105, 178`).

---

## Goals

### Primary goal
Make `/ar/aslema` feel like a native Tunisian Arabic landing page: comfortably readable type, a consistent Tunisian-darja voice, and correct RTL layout — with no regressions on the French `/aslema` page.

### In scope (this spec)
1. **Arabic font sizing** — add an `[dir="rtl"]` font-size override block in `global.css` that lifts Arabic body copy to a comfortable reading size, while leaving the French page untouched.
2. **Tunisian copy voice** — revise the Arabic strings in `content.ts` to a consistent Tunisian-darja register, standardize punctuation to Arabic `،`, and align tone with the referenced Tunisian sites' feel.
3. **RTL correctness** — convert the confirmed physical-property RTL bugs to logical properties (or `dir`-branched Tailwind classes where logical utilities are unavailable), with the voice CTA jasmine loader as the headline fix.

### Non-goals
- Changing the default entry point (Caddy still redirects `/` → `/aslema?w=1` = French). Arabic discoverability is a separate concern.
- Adding a second Arabic web font (Cairo, Tajawal, etc.). Harmattan is the established brand Arabic face; the issue is size, not family.
- Rebuilding the OpenWebUI image. Only `landing/**` changes → triggers `deploy.yml` full-infra workflow (~20-30 min), no open-webui/litellm rebuild.
- Restructuring the i18n architecture (single `aslema.astro` rendering both languages stays).
- Translating brand names (`m3llm`, `Google`, `Microsoft`, `OpenAI`, `PDF`, `CNSS/CNAM`) — these stay as-is, matching the French page convention.

---

## Approach

### Decision
Three independent, parallelizable fix lanes in `landing/`, each touching a distinct file set so they can be implemented concurrently and merged as one PR:

| Lane | Files touched | Concern |
|---|---|---|
| **A — Arabic font sizing** | `landing/src/styles/global.css` (add `[dir="rtl"]` size overrides) | Font size |
| **B — Tunisian copy voice** | `landing/src/i18n/content.ts` (AR strings only) | Text feel |
| **C — RTL correctness** | `landing/src/styles/global.css` (logical properties) + `landing/src/components/QuickNav.tsx` (nav anchor) | RTL / jasmine loader |

Lanes A and C both edit `global.css` but in **non-overlapping regions** (A adds a new `[dir="rtl"]` size block; C converts specific physical properties to logical ones in existing rules). They must be sequenced or carefully merged if done in parallel — see Risks.

### Lane A — Arabic font sizing

Add a single scoped `[dir="rtl"]` font-size override block in `global.css` (near the existing `[dir="rtl"] body` rule at line 470) that lifts Arabic body copy ~15-20% above the Latin baseline. Arabic typography guidance: body text should be ≥16px (1rem) for comfortable reading with diacritics; small captions ≥14px.

Proposed override targets (final values to be confirmed in implementation against a live screenshot):

| Selector | Current | Proposed AR override | Rationale |
|---|---|---|---|
| `.value-pillar-desc` | `0.9rem` (14.4px) | `1.05rem` (~16.8px) | Long body copy — primary reading surface |
| `.promise-card-hook` | `0.85rem` (13.6px) | `1rem` (16px) | Sub-14px is too small for Arabic |
| `.chat-text` | `0.9rem` (14.4px) | `1.05rem` (~16.8px) | Chat-demo body text |
| `.value-promise-subtle` | `0.9rem` (14.4px) | `1.05rem` (~16.8px) | Section subhead |
| `.hero-send-btn-text` | `0.9rem` (14.4px) | `1rem` (16px) | Button label |
| `.promise-card-title` | `1rem` (16px) | `1.1rem` (~17.6px) | Card titles — small bump for hierarchy |
| `.section-heading` | `clamp(1.25rem, 3vw, 1.75rem)` | `clamp(1.4rem, 3.2vw, 2rem)` | Section headings — bump the whole clamp |
| `.promise-title` | `clamp(1.1rem, 2.5vw, 1.4rem)` | `clamp(1.25rem, 2.8vw, 1.6rem)` | Promise h3 — bump the whole clamp |

The hero `.motto` (28-48px) is already generous — leave it. The override block uses `[dir="rtl"]` scoping so the French page is untouched. Implementation must verify the bumps don't break line-clamp or fixed-height containers (e.g. chat bubbles, card heights) — check for `overflow: hidden` + `-webkit-line-clamp` on affected elements.

### Lane B — Tunisian copy voice

Revise the Arabic strings in `content.ts` (lines 114-223 plus the `*Ar` fields at 234-722 and FAQ `qAr`/`aAr` at 730-784) to a **consistent Tunisian-darja register**:

1. **Register consistency** — prefer darja for user-facing conversational copy (hero, CTAs, voice section, FAQ questions); allow light MSA for formal/technical nouns where darja has no equivalent (e.g. `الخصوصية` "privacy", `المعالجة` "processing"). Remove MSA verbs/forms that have natural darja equivalents (e.g. `متجذّر` → `متأصّل` or rephrase to `عندنا قيم تونسية` style; `مكافحة` → `مقاومة` or rephrase). The goal is a darja-first voice that reads like artify.tn / takiacademy.com / tunisietelecom.tn — not a MSA textbook.
2. **Punctuation standardization** — replace all ASCII `,` in Arabic strings with Arabic `،` (U+060C). Keep ASCII `,` only inside Latin brand-name spans if any. Audit `pillar5Desc` (line 145) and `voiceBody` (line 156) explicitly — both have ASCII commas.
3. **Tone alignment** — the voice section (`voiceTitle`, `voiceDesc`, `voiceHeading`, `voiceSubheading`, `voiceBody`, `voiceCta`) should lean fully into darja warmth (`صوتو، نبرتو، دفؤو` is good darja; keep that energy). The pillars can stay slightly more formal but should not alternate registers mid-paragraph.
4. **Keep unchanged:** brand names (`m3llm`, `Google`, `Microsoft`, `OpenAI`, `PDF`, `CNSS/CNAM`, `INPDP`), the voice persona name `عبد العزيز العروي`, and any string that is already consistent darja.

Implementation should produce a before/after diff of every changed Arabic string for review, since copy changes are high-signal and hard to auto-verify. A native Tunisian Arabic review pass is recommended before merge (see Validation).

### Lane C — RTL correctness

Convert confirmed physical-property RTL bugs to logical properties (or `dir`-branched Tailwind classes). Logical properties auto-flip under `dir="rtl"` and keep the French page identical.

| Element | File:line | Fix |
|---|---|---|
| **Voice CTA jasmine loader** (headline fix) | `global.css:1540` `.voice-cta-jasmine` | `right: 1.05rem;` → `inset-inline-end: 1.05rem;` (logical). Under RTL this auto-flips to the left edge = start side, nestling next to the right-aligned text. |
| `.jasmine-hover::after` decoration | `global.css:21, 19-44` | `padding-right: 2.4rem;` → `padding-inline-end: 2.4rem;` and `right: 0.6rem;` → `inset-inline-end: 0.6rem;` |
| `.promise-card-accent` gradient bar | `global.css:833-848` | `left: 0;` → `inset-inline-start: 0;` |
| Chat-bubble tails | `global.css:1004, 1026-1027, 1075` | `border-bottom-right-radius` / `border-bottom-left-radius` → logical `border-end-start-radius` / `border-end-end-radius` so the tail corner flips with direction. Verify user vs assistant bubble tail direction against the chat-demo rendering. |
| Floating QuickNav | `QuickNav.tsx:149` | `fixed top-4 left-4 z-50 md:left-1/2 md:-translate-x-1/2` → use `dir`-branched classes (Tailwind 4 has limited logical inset utilities): `${isAr ? 'right-4' : 'left-4'} z-50 md:left-1/2 md:-translate-x-1/2` **or** adopt `inset-inline-start` via an inline style / arbitrary variant. The existing `isAr` branch pattern at line 96 is the precedent. |

**Do not touch** the already-RTL-neutral rotations/scales, the hero send button (naturally correct), or the voice/legal modal `dir` attributes (already correct). The LanguagePicker `fixed top-4 right-4` is accidentally correct — leave it unless a broader logical-property pass is explicitly requested.

---

## Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **Lanes A and C both edit `global.css`** — merge conflict if parallelized | Medium | Low | Sequence the two lanes (A then C, or C then A) OR agree on non-overlapping line regions before parallel dispatch. The regions are distinct (A adds a new block near line 470; C edits specific rules at 21, 833, 1004, 1540). |
| Font-size bumps overflow fixed-height containers (chat bubbles, cards with `-webkit-line-clamp`) | Medium | Medium | After Lane A, screenshot every affected component on `/ar/aslema`. Check for clipped descenders/diacritics. Adjust container `min-height` or `line-height` alongside the size bump if needed. |
| Copy changes (Lane B) shift meaning or introduce typos | Medium | High | Require a before/after diff of every changed string. Recommend a native Tunisian Arabic reviewer sign off before merge. Do not auto-translate — edit in place. |
| Logical-property conversion breaks a layout that relied on the physical direction | Low | Medium | Each conversion is scoped to a single property on a single selector. Test each affected element on both `/aslema` (LTR, must stay identical) and `/ar/aslema` (RTL, must improve). |
| Tailwind 4 lacks a logical equivalent for `left-1/2 -translate-x-1/2` (QuickNav centering) | Medium | Low | Keep the `isAr` branch pattern already used at `QuickNav.tsx:96, 183` — branch on `isAr` for the anchor side, keep the centering transform as-is. |
| Deploy is slow (~20-30 min full infra) so iteration is expensive | High | Low | Batch all three lanes into one PR/one deploy. Do local `npm run dev` in `landing/` for visual iteration before pushing. |
| Harmattan at larger sizes looks too heavy or spacing breaks | Low | Low | Harmattan 400/700 are the only weights; the bumps are modest (15-20%). Verify in screenshot. If 700 is too heavy at the new size, drop to 400 for body and reserve 700 for headings. |

---

## Validation

### Build / static checks
- `npm run build` in `landing/` succeeds (Astro static build, no type errors in `.tsx` components).
- `npm run dev` local: `/aslema` (French) renders **identically** to pre-change (regression baseline). `/ar/aslema` (Arabic) shows the three fixes.

### Visual E2E (mandatory per AGENTS.md §"Functional E2E Test")
This is a `landing/**`-only change → triggers `deploy.yml` full-infra workflow (~20-30 min). Wait for `gh run list --workflow=deploy.yml --limit 1` to show `completed` + `success`, confirm `headSha` matches the pushed commit, then test on **https://m3llm.cafe/ar/aslema**:

| Use case | How to verify | Pass criteria |
|---|---|---|
| **1. Arabic font size (happy path)** | Visit `/ar/aslema`, screenshot the pillars section + a capability chat demo | Body copy (`.value-pillar-desc`, `.chat-text`) reads at a comfortable size — no squinting, diacritics visible. Compare side-by-side with the pre-change screenshot. |
| **2. Tunisian voice (happy path)** | Read the hero motto, pillar descriptions, voice section, and 2 FAQ entries on `/ar/aslema` | Copy reads in a consistent Tunisian-darja register throughout — no jarring MSA verbs mid-paragraph, punctuation consistently Arabic `،`. |
| **3. Voice CTA jasmine loader RTL (headline fix)** | On `/ar/aslema`, hover the "اسمع m3llm" voice CTA button | The jasmine bloom appears on the **left** side of the button (start side under RTL), nestling next to the right-aligned text — not pinned to the right wall. |
| **4. Floating QuickNav RTL** | On `/ar/aslema`, observe the floating nav/hamburger position | Nav floats on the **right** edge of the screen (start side for Arabic), not the left. |
| **5. Chat-bubble tails RTL** | On `/ar/aslema`, scroll to a capability chat demo | User vs assistant bubble tails point in the directionally correct corner under RTL. |
| **6. French page regression (edge case)** | Visit `/aslema` (French), screenshot hero + pillars + voice CTA hover | French page is **visually identical** to pre-change — no font-size, layout, or bloom-position drift. |
| **7. `.jasmine-hover` buttons RTL** | On `/ar/aslema`, hover any `.jasmine-hover` CTA (e.g. voice-modal CTA) | Hover bloom appears on the start side (left under RTL), not the right. |

At least use cases 1, 3, and 6 must pass to declare the work done (font size + headline RTL fix + no French regression). Use cases 2 and 4-5, 7 complete the issue scope.

### Copy review (Lane B)
- Produce a before/after diff of every changed Arabic string in `content.ts`.
- Recommend a native Tunisian Arabic speaker review the diff before merge (the orchestrator is not a native-Arabic copy reviewer).

### Out of scope for validation
- OpenWebUI chat tool invocation (no plugin/tool/sync changes).
- LiteLLM, Caddy, Supabase, or any backend service.
- Browser interaction inside Rich-UI iframes (none on the landing page).