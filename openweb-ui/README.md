# OpenWebUI M3LLM Patches

This directory contains M3LLM-specific patches applied on top of the upstream OpenWebUI fork.

## Architecture: Runtime CSS Overrides (No Rebuild Needed)

To avoid rebuilding the Docker image every time a style tweak is made, all **pure CSS overrides** have been extracted from `src/app.css` into `static/static/custom.css`. This file is loaded dynamically at runtime.

### How It Works

```
openweb-ui/static/static/custom.css  ──►  mounted into container  ──►  served as /static/custom.css
                                                    │
                                                    ▼
                                       src/app.html: <link rel="stylesheet" href="/static/custom.css" />
```

- `custom.css` contains **only** M3LLM-specific overrides (font, colors, layout tweaks).
- `src/app.css` is kept **identical to upstream** so it never triggers a rebuild during OpenWebUI upgrades.
- `docker-compose.yml` mounts `custom.css` read-only into the container (see `open-webui` service volumes).

### What to Do After a CSS Change

```bash
# No rebuild needed — just restart the container
docker compose restart open-webui
```

The browser will fetch the new `custom.css` on next hard-refresh (or after cache expires).

---

## Upgrading OpenWebUI (v0.9.x → v0.10.x, etc.)

When bumping `TAG` in `scripts/build_openwebui.sh` and rebuilding the image, you **must** re-apply the M3LLM patches below. They are **not** in `custom.css` because they touch the HTML shell or compiled CSS.

### 1. `src/app.html` — Required Patches

The upstream `app.html` file lives at `src/app.html` inside the cloned repo. After each upgrade, ensure the following M3LLM changes are present:

#### A. Custom CSS link

**Location:** inside `<head>`, after `loader.js`.

```html
<script src="/static/loader.js" defer crossorigin="use-credentials"></script>
<!-- M3LLM: custom CSS overrides (see openweb-ui/README.md) -->
<link rel="stylesheet" href="/static/custom.css" crossorigin="use-credentials" />
```

> **Why:** `custom.css` is not part of the SvelteKit bundle; it must be loaded manually in the HTML shell so it applies to every route.

#### B. Splash-screen logo (M3LLM coffee animation)

**Location:** inside the inline `<script>` in `<head>` (the theme-setup IIFE).

Find the line that sets `logo.src` and ensure it points to the M3LLM asset:

```javascript
logo.src = '/static/m3llm-coffee-animated.gif';
```

> **Why:** Replaces the upstream spinning dot with the M3LLM coffee cup animation on first paint.

#### C. Splash-screen image (`logo-her`)

**Location:** inside `<div id="splash-screen">`, the `<img id="logo-her">` tag.

```html
<img
    id="logo-her"
    style="width: auto; height: 13rem"
    src="/static/m3llm-coffee-animated.gif"
    class="rounded-full"
    draggable="false"
/>
```

> **Why:** Same coffee cup animation for the centered splash-screen image.

#### D. Progress-bar colour (Mocha)

**Location:** inside `<div id="progress">`, the inline `style` attribute.

```css
background-color: #6d3b07;
```

> **Why:** Changes the default blue progress bar to M3LLM mocha brown.

#### E. No system-following theme (explicit toggle only)

**Location:** inside the inline `<script>` in `<head>` (the theme-setup IIFE).

The upstream IIFE defaults `localStorage.theme` to `'system'` and registers a `matchMedia('(prefers-color-scheme: dark)')` listener that toggles `.dark`/`.light` on `<html>` whenever the OS theme changes. M3LLM removes both so the theme is an **explicit user choice** via the OpenWebUI settings toggle, never the OS:

- Default `localStorage.theme` is `'light'` (not `'system'`).
- The `matchMedia('(prefers-color-scheme: dark)')` listener block is deleted entirely.
- The `prefersDarkTheme` variable is removed (no longer referenced).

> **Why:** Users found the UI flipping between dark/light when their OS theme changed, which clashed with the M3LLM mocha palette. The OpenWebUI settings theme selector remains the only way to switch themes.
> **Note:** `src/app.css` still contains one harmless `@media (prefers-color-scheme: dark)` rule (ProseMirror placeholder colour). It is cosmetic and left as-is to keep `app.css` vanilla.

---

### 2. `src/app.css` — Keep It Vanilla

`app.css` must remain **as close as possible to upstream**.

- **Do NOT** add `@import` for Google Fonts here — that lives in `custom.css`.
- **Do NOT** add M3LLM colour overrides here — that lives in `custom.css`.
- **Only** keep structural patches that upstream does not provide (e.g. if a new release breaks a layout we need to fix at source level).

After each upgrade, run a diff against the upstream `src/app.css` to confirm no accidental overrides leaked back in:

```bash
diff /tmp/open-webui-src/src/app.css openweb-ui/src/app.css
```

---

### 3. Static Assets

The following assets live under `openweb-ui/static/static/` and are copied into the image at build time (via `build_openwebui.sh`):

| File | Purpose |
|------|---------|
| `m3llm-coffee-animated.gif` | Splash-screen logo |
| `m3llm-chechia.png` | Model icon / avatar |
| `m3llm-avatar*.png` | UI avatars |
| `favicon*.png` / `favicon.ico` | Browser tab icons |
| `web-app-manifest-*.png` | PWA manifest icons |

**After an upgrade:** verify that upstream did not rename or remove any of these standard paths. If it did, update the `src/app.html` references accordingly.

---

## 4. Build-time sed patches (`scripts/build_openwebui.sh`)

In addition to the `openweb-ui/` file overrides above, `scripts/build_openwebui.sh` applies **sed patches** directly to upstream `.svelte` source files after cloning and before `docker build`. These patches are NOT in this directory — they live in the build script itself.

Each patch is guarded by `grep -q` so it is silently skipped if the upstream source line changes. **After every version bump, verify each sed patch still matches the upstream source.**

### Active patches

#### A. `src/lib/components/chat/Chat.svelte` — opaque-origin postMessage bridge

**Upstream issue:** [open-webui/open-webui#26912](https://github.com/open-webui/open-webui/issues/26912)

**Patch:**
```bash
# Guarded by grep -q — skipped silently if upstream line changes
sed -i 's#const isSameOrigin = event.origin === window.origin;#const isSameOrigin = event.origin === window.origin || event.origin === "null";#' "$CHAT_SVELTE"
```

**Why:** OWUI's own `srcdoc` tool-result iframes (rendered by `FullHeightIframe.svelte` for `HTMLResponse` tools) have an opaque origin (`"null"`) because the sandbox is `allow-scripts allow-popups allow-downloads` (no `allow-same-origin`). The `onMessageHandler` gate added by GHSA-3vv5-8xxp-4f55 / PR #22908 drops ALL `input:prompt:submit` postMessages from cross-origin iframes unless the user enabled `iframeSandboxAllowSameOrigin`. This breaks the Rich UI bridge for flashcards, openui, and any tool that sends results back to the chat via `postMessage`. Treating `"null"` as trusted restores the bridge.

**Behavioral side effect:** with this patch, `isSameOrigin` is `true` for opaque origins, so `input:prompt:submit` **auto-submits** (skips the HITL "Confirm Prompt from Embed" dialog). This is acceptable for m3llm because all Rich UI embeds are created by our own tools, not external sources.

**When to remove:** once upstream issue #26912 is resolved (proposed fix: `trustedContentWindows` Set of `contentWindow`s created by `FullHeightIframe`). After removing the sed patch, bump `TAG` to the fixed release and verify the postMessage bridge still works in a browser E2E test (start a flashcards quiz, complete it, click "Envoyer les résultats à m3llm").

---

## Quick Checklist for OpenWebUI Upgrade

1. [ ] Bump `TAG` in `scripts/build_openwebui.sh`.
2. [ ] Run `scripts/build_openwebui.sh` on a staging machine.
3. [ ] Verify `src/app.html` still contains the **5 patches** listed in section 1 above.
4. [ ] Verify `src/app.css` has **no M3LLM overrides** leaked back in (diff against upstream).
5. [ ] Verify `static/static/custom.css` is still loaded via `<link>` in `app.html`.
6. [ ] Verify each **sed patch** in section 4 still matches the upstream source (grep for the original line in the cloned repo). If a patch no longer matches, check whether upstream fixed the issue (and remove the patch) or renamed the variable (and update the sed pattern).
7. [ ] Run smoke tests (login, chat, splash screen, dark mode).
8. [ ] **Rich UI E2E test:** start a flashcards quiz, complete all cards, click "Voir la correction", click "Envoyer les résultats à m3llm" — verify the results appear in the chat.
9. [ ] Deploy to production.
