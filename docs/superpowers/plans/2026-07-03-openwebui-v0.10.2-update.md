# OpenWebUI v0.10.2 Update Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bump OpenWebUI fork from v0.9.6 to v0.10.2 (build-from-source) and clean up v0.9.6 workarounds.

**Architecture:** Tag bump in build script + re-apply 5 app.html patches to new upstream structure + cleanup version references. No migration to official Docker image.

**Tech Stack:** Bash (build script), HTML/JS (app.html), Python (sync_plugins.py, sub_agent.py), Markdown (UPDATE.md)

---

### Task 1: Bump TAG in build_openwebui.sh

**Files:**
- Modify: `scripts/build_openwebui.sh:10`

- [ ] **Step 1: Change TAG from v0.9.6 to v0.10.2**

```bash
# Line 10: TAG="v0.9.6" → TAG="v0.10.2"
```

- [ ] **Step 2: Commit**

```bash
git add scripts/build_openwebui.sh
git commit -m "chore: bump OpenWebUI tag v0.9.6 -> v0.10.2"
```

---

### Task 2: Re-apply 5 app.html patches to upstream v0.10.2 structure

**Files:**
- Modify: `openweb-ui/src/app.html` (full rewrite based on upstream v0.10.2 + m3llm patches)

The upstream v0.10.2 app.html has significant structural changes:
- custom.css link is now native (line 35) — patch (A) just adds M3LLM comment
- Progress bar completely reworked (CSS-only, no JS animation) — patch (D) adapts to new structure
- New `<style>` block at end for splash screen CSS
- `logo-her` has new attributes (loading, fetchpriority, class)

- [ ] **Step 1: Write new app.html based on upstream v0.10.2 + 5 m3llm patches**

Patches to apply:
- **(A)** Add M3LLM comment before custom.css link (line 35)
- **(B)** logo.src → `/static/m3llm-coffee-animated.gif` (line 105)
- **(C)** logo-her src → `/static/m3llm-coffee-animated.gif` (line 153)
- **(D)** progress-bar background-color: `#6d3b07` (was `#fff`), remove `class="bg-white"`
- **(E)** Remove matchMedia, force `localStorage.theme = 'light'`, remove system theme listener

- [ ] **Step 2: Commit**

```bash
git add openweb-ui/src/app.html
git commit -m "fix: re-apply m3llm patches to upstream v0.10.2 app.html structure"
```

---

### Task 3: Cleanup v0.9.6 references in sync_plugins.py

**Files:**
- Modify: `scripts/sync_plugins.py:1025` — refresh_models_cache docstring
- Modify: `scripts/sync_plugins.py:1297` — ENABLE_SIGNUP comment

- [ ] **Step 1: Update refresh_models_cache docstring (line 1025)**

Change `OWUI v0.9.6's` to `OWUI's` (remove version-specific reference since we can't confirm the bug is fixed without a running v0.10.2 instance — keep the workaround, make the comment version-agnostic).

- [ ] **Step 2: Update ENABLE_SIGNUP comment (line 1297)**

Change `OpenWebUI v0.9.6 sets it to False` to `OpenWebUI sets it to False` (version-agnostic).

- [ ] **Step 3: Commit**

```bash
git add scripts/sync_plugins.py
git commit -m "chore: remove v0.9.6 version references from sync_plugins.py comments"
```

---

### Task 4: Update sub_agent.py version reference

**Files:**
- Modify: `plugins/tools/sub_agent/sub_agent.py:765`

- [ ] **Step 1: Update comment (line 765)**

Change `v0.9.6+ auth/header bug` to `OpenWebUI auth/header bug` (version-agnostic).

- [ ] **Step 2: Commit**

```bash
git add plugins/tools/sub_agent/sub_agent.py
git commit -m "chore: remove v0.9.6 version reference from sub_agent.py"
```

---

### Task 5: Update UPDATE.md title

**Files:**
- Modify: `UPDATE.md:1,3`

- [ ] **Step 1: Update title and header**

Line 1: `# Mise a Jour Open WebUI v0.9.6 - Guide Complet` → `# Mise a Jour Open WebUI v0.10.2 - Guide Complet`
Line 3: `## Resume des Changements Majeurs (v0.9.6)` → `## Resume des Changements Majeurs (v0.10.2)`

- [ ] **Step 2: Commit**

```bash
git add UPDATE.md
git commit -m "docs: update UPDATE.md title to v0.10.2"
```

---

### Task 6: Verify — build image locally

- [ ] **Step 1: Run build script**

```bash
bash scripts/build_openwebui.sh
```

Expected: Image `m3llm-prod-open-webui` built successfully.

- [ ] **Step 2: If build fails, inspect errors and fix**