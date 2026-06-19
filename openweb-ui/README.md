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

## Quick Checklist for OpenWebUI Upgrade

1. [ ] Bump `TAG` in `scripts/build_openwebui.sh`.
2. [ ] Run `scripts/build_openwebui.sh` on a staging machine.
3. [ ] Verify `src/app.html` still contains the **5 patches** listed in section 1 above.
4. [ ] Verify `src/app.css` has **no M3LLM overrides** leaked back in (diff against upstream).
5. [ ] Verify `static/static/custom.css` is still loaded via `<link>` in `app.html`.
6. [ ] Run smoke tests (login, chat, splash screen, dark mode).
7. [ ] Deploy to production.
