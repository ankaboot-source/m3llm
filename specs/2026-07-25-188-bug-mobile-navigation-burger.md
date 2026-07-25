# Bug: mobile navigation burger position on /aslema landing

> **Issue:** [ankaboot-source/m3llm#188](https://github.com/ankaboot-source/m3llm/issues/188)
> **Date:** 2026-07-25
> **Status:** Planning spec — scoped to a CSS/layout fix in the landing page mobile navigation.
> **Base branch:** `main`

---

## Problem

On the mobile responsive view of the `/aslema` landing page, the navigation burger (hamburger) button is visually **mixed above the signup/login call-to-action buttons**. The reporter attached a screenshot showing the burger overlapping the vertical column where the Hero's signup/login CTAs are rendered, making the top of the page look cluttered and the burger feel pasted on top of the content instead of being a clear, standalone navigation affordance.

### Root cause

The burger is **dead-centered horizontally at the top of the viewport**, on the exact same vertical axis as the Hero's centered content stack. Concretely, in `landing/src/components/QuickNav.tsx`:

- The `<nav>` container is `fixed top-4 left-1/2 -translate-x-1/2 z-50` (line 149) — pinned to the horizontal center, 16 px from the top.
- The mobile hamburger button lives inside the `md:hidden` block (lines 158-180) and **inherits that centering**, so the 40×40 burger sits at top-center on every screen narrower than the `md` breakpoint (768 px).
- The desktop pill (`hidden md:flex`, line 153) is also centered, but on desktop there is enough horizontal room and the Hero CTAs sit far below, so the collision is only perceptible on mobile.

In `landing/src/components/blocks/Hero.tsx` (lines 85-98), the signup/login CTAs are `flex flex-wrap items-center justify-center gap-4` — i.e. **centered on the same axis** as the burger. On a narrow mobile viewport the wide primary CTA (`px-8 py-3.5`) plus the secondary CTA wrap onto the centered column, and the fixed burger at `top-4` sits directly above / over that column. Because the burger is `position: fixed` it stays glued there while the Hero content scrolls behind it, so the overlap persists.

Meanwhile `landing/src/pages/aslema.astro` (line 19) already places the `LanguagePicker` in the top-right corner (`fixed top-4 right-4 z-40`). So the top-right corner is taken, the top-center is occupied by the burger, and the standard mobile navigation pattern — **burger in a corner** — is not followed.

### Why this is a layout/positioning bug, not a z-index bug

The burger already has `z-50` (above the Hero content and above `LanguagePicker`'s `z-40`), so it is *visible*. The problem is *where* it is positioned, not *whether* it stacks on top. Raising z-index further would not fix the visual collision; only repositioning the burger off the Hero's centered content axis does.

---

## Goals

### Primary goal
Reposition the mobile burger so it no longer visually collides with the Hero's signup/login CTAs, following the conventional mobile navigation pattern (burger in a top corner), while keeping it fully accessible and easy to reach.

### In scope
- **Mobile only** (`< md`, i.e. `< 768 px`): move the burger out of the horizontal center.
- Keep the **desktop pill navigation unchanged** (`hidden md:flex`) — desktop is not affected by the bug.
- Keep the burger **reachable with the thumb** on common mobile viewport widths (320-414 px).
- Preserve the existing **outside-click** and **Escape** close behavior (`QuickNav.tsx:21-46`).
- Preserve the **dropdown panel** content and its anchor logic; only the burger button's anchor point changes.
- Respect **RTL** (Arabic): the burger corner must mirror so it stays on the "leading" top corner for both `fr` (LTR) and `ar` (RTL).
- Avoid colliding with the **`LanguagePicker`** (currently `fixed top-4 right-4 z-40`).

### Out of scope
- Redesigning the dropdown panel contents or the desktop pill.
- Changing the Hero CTAs, the `LanguagePicker` position, or any other landing block.
- Touching `openweb-ui/` (this is a landing-page-only fix; the OpenWebUI app nav is a separate component).
- Backend, plugins, LiteLLM, or any non-landing change.

---

## Approach

### Recommended fix: move the mobile burger to the top-leading corner

Move the burger button to the **top-left corner on LTR (`fr`)** and the **top-right corner on RTL (`ar`)**, mirroring the reading direction. This is the conventional mobile nav position, leaves the top-trailing corner free for the `LanguagePicker` (which is already `top-4 right-4` and can stay put for LTR), and takes the burger off the Hero's centered content axis entirely.

Concretely, in `landing/src/components/QuickNav.tsx`:

1. **Split the positioning** so the desktop pill keeps its centering and the mobile burger gets its own corner positioning. Today both share the `<nav>`'s `fixed top-4 left-1/2 -translate-x-1/2`. The cleanest change is to:
   - Keep the `<nav>` container as the positioning/`containerRef` anchor but **remove the centering transform from the container** and instead apply centering **only to the desktop pill** wrapper.
   - Apply corner positioning (`fixed top-4 left-4` for LTR / `right-4` for RTL) to the **mobile burger wrapper** (`md:hidden` block).

2. **Use the existing `isAr` flag** (line 16) to pick the corner:
   - LTR (`fr`): burger at `top-4 left-4`.
   - RTL (`ar`): burger at `top-4 right-4`.
   - The `LanguagePicker` stays at `top-4 right-4` for LTR. For RTL it would collide with a `right-4` burger, so the `LanguagePicker` corner must mirror too **or** the burger takes the leading corner and `LanguagePicker` the trailing corner in both directions. The simplest consistent rule: **burger = leading top corner, `LanguagePicker` = trailing top corner**, both mirroring with `dir`. This keeps them on opposite corners in every locale and requires a one-line mirror on the `LanguagePicker` wrapper in `aslema.astro` (currently hardcoded `right-4`).

3. **Re-anchor the dropdown panel** (lines 182-234) relative to the new burger position. Today it is `absolute top-full mt-2 left-1/2 -translate-x-1/2` (centered under the burger). From a corner burger it should open **aligned to the leading edge** (e.g. `left-0` for LTR / `right-0` for RTL) with `min-w-[20rem]` clamped to viewport width (`max-w-[calc(100vw-2rem)]`) so it never overflows the screen on a 320 px device.

4. **Keep `z-50`** on the burger/nav so it stays above Hero content; `LanguagePicker` stays `z-40`. No z-index war needed.

### Files to touch

| File | Change |
|---|---|
| `landing/src/components/QuickNav.tsx` | Reposition the mobile burger to the leading top corner (LTR/RTL aware); re-anchor the mobile dropdown panel to the leading edge with viewport-clamped width. Keep desktop pill centered. |
| `landing/src/pages/aslema.astro` | Mirror the `LanguagePicker` wrapper corner for RTL (`right-4` → leading/trailing based on `dir`) so it never collides with the burger in Arabic. (Only if the "opposite corners" rule is adopted; otherwise leave as-is and accept the burger takes `left-4` even in RTL.) |

No new files. No backend, no plugins, no OpenWebUI source.

### Alternative considered

| Alternative | Verdict |
|---|---|
| **A. Move burger to top-leading corner (recommended)** | Conventional, thumb-reachable, removes the collision, mirrors cleanly for RTL. ✅ |
| B. Keep burger centered but add top padding to the Hero on mobile | Treats the symptom, not the cause; the fixed burger still sits on the content axis and re-collides on scroll. Rejected. |
| C. Move burger to top-trailing corner (same side as `LanguagePicker`) | Collides with `LanguagePicker` on LTR; would force moving the picker too. More churn for no UX gain. Rejected. |
| D. Hide the burger and rely only on the Hero CTAs | Loses navigation to `#made-in-tunisia`, `#capabilities`, etc. on mobile. Rejected. |

---

## Risks

| # | Risk | Mitigation |
|---|---|---|
| 1 | **RTL collision**: in Arabic, a `right-4` burger would overlap the `right-4` `LanguagePicker`. | Adopt the "burger = leading corner, picker = trailing corner" rule and mirror both with `dir`/`isAr`. Verify in the Arabic route (`/ar`). |
| 2 | **Dropdown overflow on small viewports**: a `min-w-[20rem]` panel anchored to a corner can overflow a 320 px screen. | Clamp with `max-w-[calc(100vw-2rem)]` and anchor to the leading edge (`left-0` / `right-0`), not centered. |
| 3 | **Desktop regression**: the centering change must not affect the `md:flex` pill. | Apply centering only to the desktop wrapper, corner positioning only to the `md:hidden` wrapper; verify at ≥ 768 px. |
| 4 | **`containerRef` outside-click logic**: moving the burger must keep the click-outside handler working (it keys off `containerRef.current.contains(target)`). | Keep the `<nav>` as `containerRef` and keep both the burger and its dropdown inside it; the handler already covers both `open` and `dropdownOpen`. |
| 5 | **Visual jump at the `md` breakpoint**: the burger disappears and the pill appears at 768 px. | Both are already `md:hidden` / `hidden md:flex`, so only one is visible at any width; no jump beyond the existing switch. |
| 6 | **Deploy duration**: `landing/**` changes trigger the landing deploy workflow (~lightweight, per #176) or `deploy.yml` full infra. | Confirm which workflow fires from the `paths:` filters before polling; wait for green before browser E2E. |

---

## Validation

### Code-level checks
- `grep -n "fixed top-4" landing/src/components/QuickNav.tsx landing/src/pages/aslema.astro` — confirm the burger uses a corner (not `left-1/2 -translate-x-1/2`) and the `LanguagePicker` corner mirrors for RTL.
- No new files; `git diff --stat` should show only `QuickNav.tsx` (and optionally `aslema.astro`).

### Build check
- `npm run build` (or the landing build command in `.github/workflows/*landing*`) completes without TypeScript/Tailwind errors.

### Browser E2E (mandatory per AGENTS.md — UI customization)
Run on **https://m3llm.cafe/aslema** after the relevant deploy workflow is green and the deployed sha matches the commit.

1. **Mobile LTR (French)** — Chrome DevTools responsive mode at 375×812 (iPhone) and 320×568 (small Android):
   - Burger is in the **top-left** corner; does not overlap the Hero avatar, motto, input, or signup/login CTAs.
   - `LanguagePicker` stays in the top-right corner.
   - Tapping the burger opens the dropdown aligned to the left edge, fully visible (no horizontal overflow), scrollable.
   - Tapping a dropdown item scrolls to the section and closes the menu.
   - Tapping outside / pressing Escape closes the menu.
2. **Mobile RTL (Arabic)** — `/ar/aslema` at the same widths:
   - Burger is in the **top-right** (leading) corner; `LanguagePicker` is in the top-left (trailing) corner; no overlap.
   - Dropdown opens aligned to the right edge, no overflow.
3. **Desktop regression** — viewport ≥ 768 px (1024×768 and 1440×900):
   - Centered translucent pill nav is unchanged; no burger visible.
   - `LanguagePicker` unchanged.
4. **Edge case** — 320 px width: dropdown panel fits within the viewport (clamped width); no horizontal scrollbar.

### Multi-use-case rule (per AGENTS.md)
- Happy path: mobile LTR, burger reachable, dropdown usable, no overlap with CTAs.
- Edge case: mobile RTL + 320 px width, no overflow and no collision with `LanguagePicker`.

Do not mark the issue resolved until at least the mobile LTR happy path passes end-to-end in the browser with a screenshot for regression evidence.