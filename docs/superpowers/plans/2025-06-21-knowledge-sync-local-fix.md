# Knowledge sync local-dev fix — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `scripts/sync_plugins.py` able to populate the m3llm knowledge base on a local developer machine without the `oikb` CLI and with the correct local knowledge directory.

**Architecture:** Keep the existing production `oikb` path untouched; add a direct OpenWebUI API fallback that scans `knowledge/`, uploads files with `knowledge_id` metadata, polls async processing, links the KB to the m3llm model, refreshes the OWUI cache, and verifies the link. Make `KNOWLEDGE_DIR` default to the project-local `knowledge/` folder when not overridden by environment.

**Tech Stack:** Python 3.9+, standard library (`urllib.request`, `json`, `pathlib`, `time`), existing `sync_plugins.py` helpers (`api_request`, `upload_file`, `ensure_oikb_kb`, `link_knowledge_to_model`, `refresh_models_cache`, `verify_knowledge_link`).

---

## File Structure

| File | Role |
|---|---|
| `scripts/sync_plugins.py` | Main orchestrator. Modify `KNOWLEDGE_DIR` default, add `sync_knowledge_files_directly()` fallback, wire it into `sync_oikb_knowledge()` when `oikb` is missing. |
| `scripts/test_sync_knowledge.py` | New integration-style test file for the direct knowledge sync helpers (uses monkey-patched HTTP via `responses` or `unittest.mock`). |
| `AGENTS.md` | Add a "Knowledge Sync (local)" section describing the `--profile sync` Docker path and the new direct local path. |

---

## Task 1: Default `KNOWLEDGE_DIR` to project-local `knowledge/`

**Files:**
- Modify: `scripts/sync_plugins.py:18`

- [ ] **Step 1: Write the failing test**

Create `scripts/test_sync_knowledge.py`:

```python
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def test_knowledge_dir_defaults_to_project_local():
    # When KNOWLEDGE_DIR env var is unset, sync_plugins should default to the
    # project root knowledge/ folder, not /knowledge.
    import importlib
    import sync_plugins

    original = os.environ.pop("KNOWLEDGE_DIR", None)
    try:
        importlib.reload(sync_plugins)
        expected = str(Path(__file__).resolve().parent.parent / "knowledge")
        assert sync_plugins.KNOWLEDGE_DIR == expected, (
            f"Expected KNOWLEDGE_DIR={expected}, got {sync_plugins.KNOWLEDGE_DIR}"
        )
    finally:
        if original is not None:
            os.environ["KNOWLEDGE_DIR"] = original
        importlib.reload(sync_plugins)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest scripts/test_sync_knowledge.py::test_knowledge_dir_defaults_to_project_local -v`

Expected: FAIL with assertion `Expected KNOWLEDGE_DIR=... got /knowledge`.

- [ ] **Step 3: Write minimal implementation**

In `scripts/sync_plugins.py`, replace the constant at line 18:

```python
# Default to the project-local knowledge/ directory when running outside Docker.
# The Docker compose file mounts ./knowledge to /knowledge and overrides this.
KNOWLEDGE_DIR = os.environ.get(
    "KNOWLEDGE_DIR",
    str(Path(__file__).resolve().parent.parent / "knowledge"),
)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest scripts/test_sync_knowledge.py::test_knowledge_dir_defaults_to_project_local -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/sync_plugins.py scripts/test_sync_knowledge.py
git commit -m "fix(sync): default KNOWLEDGE_DIR to project-local knowledge/ folder"
```

---

## Task 2: Add direct knowledge sync helpers

**Files:**
- Modify: `scripts/sync_plugins.py` (new helpers after `upload_file`, around line 546)
- Create: `scripts/test_sync_knowledge.py` (additional tests)

### Helper requirements

1. `collect_knowledge_files(knowledge_dir)` → list of `Path` objects for files matching include/exclude rules equivalent to the oikb config:
   - Include globs: `**/*.md`, `**/*.txt`, `**/*.pdf`, `**/*.csv`, `**/*.json`
   - Exclude: `knowledge_descriptions.json`
   - Skip hidden files and swap files (`.*`, `*.kate-swp`, etc.)
2. `add_file_to_knowledge(token, kb_id, file_id)` → POST `/api/v1/knowledge/{kb_id}/file/add` with body `{"file_id": file_id}`.
3. `wait_for_file_processing(token, file_id, timeout=300, interval=5)` → poll `GET /api/v1/files/{file_id}/process/status` until `status` is not `"processing"`/pending" or timeout.
4. `sync_knowledge_files_directly(token, kb_id)` → scan `KNOWLEDGE_DIR`, ensure KB exists (reuse `ensure_oikb_kb`), upload each file with `upload_file`, wait for processing, add to KB, return `(ok: bool, synced_kb_ids: list)`.

- [ ] **Step 1: Write the failing tests**

Add to `scripts/test_sync_knowledge.py`:

```python
from pathlib import Path
from unittest import mock
import sync_plugins


def test_collect_knowledge_files_filters(tmp_path):
    # Included
    (tmp_path / "history.md").write_text("tunisia")
    (tmp_path / "data.csv").write_text("x")
    # Excluded by extension
    (tmp_path / "image.png").write_text("x")
    # Excluded explicitly
    (tmp_path / "knowledge_descriptions.json").write_text("[]")
    # Hidden / swap files
    (tmp_path / ".secret.txt").write_text("x")
    (tmp_path / "file.txt.kate-swp").write_text("x")
    (tmp_path / ".book.md.swp").write_text("x")
    (tmp_path / "chapter.md~").write_text("x")
    (tmp_path / "#draft.md#").write_text("x")

    result = sync_plugins.collect_knowledge_files(tmp_path)
    names = {p.name for p in result}
    assert names == {"history.md", "data.csv"}


def test_add_file_to_knowledge_calls_api(monkeypatch):
    calls = []

    def fake_api_request(url, method, token, data=None, timeout=30, _retries=None):
        calls.append((url, method, token, data))
        return 200, {"id": "file-123", "status": "completed"}

    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)
    ok = sync_plugins.add_file_to_knowledge("token-abc", "kb-1", "file-123")
    assert ok is True
    assert len(calls) == 1
    url, method, token, data = calls[0]
    assert url == f"{sync_plugins.OPENWEBUI_URL}/api/v1/knowledge/kb-1/file/add"
    assert method == "POST"
    assert data == {"file_id": "file-123"}


def test_wait_for_file_processing_polls_until_done(monkeypatch):
    responses = iter([
        (200, {"id": "f1", "status": "processing"}),
        (200, {"id": "f1", "status": "pending"}),
        (200, {"id": "f1", "status": "completed"}),
    ])

    def fake_api_request(url, method, token, data=None, timeout=30, _retries=None):
        return next(responses)

    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)
    ok = sync_plugins.wait_for_file_processing("token", "f1", timeout=2, interval=0.1)
    assert ok is True


def test_wait_for_file_processing_times_out(monkeypatch):
    def fake_api_request(url, method, token, data=None, timeout=30, _retries=None):
        return 200, {"id": "f1", "status": "processing"}

    monkeypatch.setattr(sync_plugins, "api_request", fake_api_request)
    ok = sync_plugins.wait_for_file_processing("token", "f1", timeout=0.2, interval=0.1)
    assert ok is False


def test_sync_knowledge_files_directly_uploads_and_links(monkeypatch, tmp_path):
    (tmp_path / "story.md").write_text("# Tunisia")

    uploaded = []
    added = []

    def fake_upload(token, file_path):
        uploaded.append(file_path)
        return "f1"

    def fake_wait(token, file_id, **kwargs):
        return True

    def fake_add(token, kb_id, file_id):
        added.append((kb_id, file_id))
        return True

    monkeypatch.setattr(sync_plugins, "upload_file", fake_upload)
    monkeypatch.setattr(sync_plugins, "wait_for_file_processing", fake_wait)
    monkeypatch.setattr(sync_plugins, "add_file_to_knowledge", fake_add)

    ok, kb_ids = sync_plugins.sync_knowledge_files_directly("token", "kb-1", knowledge_dir=tmp_path)
    assert ok is True
    assert kb_ids == [{"id": "kb-1", "name": sync_plugins.OIKB_KB_NAME}]
    assert len(uploaded) == 1
    assert added == [("kb-1", "f1")]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest scripts/test_sync_knowledge.py -v`

Expected: FAIL with `AttributeError` on `sync_plugins.collect_knowledge_files`, etc.

- [ ] **Step 3: Write minimal implementation**

Insert the following helpers in `scripts/sync_plugins.py` after `upload_file()` (around line 546). Note: these helpers assume the caller has already ensured the KB exists; `sync_knowledge_files_directly` receives the KB ID and does not create the KB itself.

```python
# --- direct (oikb-less) knowledge sync helpers ---

KNOWLEDGE_INCLUDE_GLOBS = ["**/*.md", "**/*.txt", "**/*.pdf", "**/*.csv", "**/*.json"]
KNOWLEDGE_EXCLUDE_NAMES = {"knowledge_descriptions.json"}


def _is_hidden_or_swap(path: Path) -> bool:
    """Return True for hidden files, editor swap files, or files inside hidden dirs."""
    for part in path.parts:
        if part.startswith("."):
            return True
    name = path.name
    # Kate swap files, Vim swap files, and Emacs backup files
    return (
        name.endswith(".kate-swp")
        or name.endswith(".swp")
        or name.endswith(".swo")
        or name.endswith("~")
        or (name.startswith("#") and name.endswith("#"))
    )


def collect_knowledge_files(knowledge_dir):
    """Collect files matching oikb's include/exclude rules.

    Returns:
        list[Path]: Files to upload.
    """
    root = Path(knowledge_dir)
    if not root.is_dir():
        return []

    seen = set()
    for pattern in KNOWLEDGE_INCLUDE_GLOBS:
        for path in root.glob(pattern):
            if not path.is_file():
                continue
            if path.name in KNOWLEDGE_EXCLUDE_NAMES:
                continue
            if _is_hidden_or_swap(path):
                continue
            seen.add(path.resolve())
    return sorted(seen)


def add_file_to_knowledge(token, kb_id, file_id):
    """Attach an uploaded file to a knowledge base."""
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/{kb_id}/file/add"
    status, body = api_request(url, "POST", token, {"file_id": file_id})
    if 200 <= status < 300:
        return True
    print(f"    ERROR  add file {file_id} to KB {kb_id} failed: {status} {body}")
    return False


def wait_for_file_processing(token, file_id, timeout=300, interval=5):
    """Poll OpenWebUI until async file processing finishes.

    Returns:
        True if processing completed successfully, False otherwise.
    """
    url = f"{OPENWEBUI_URL}/api/v1/files/{file_id}/process/status"
    deadline = time.time() + timeout
    while time.time() < deadline:
        status, body = api_request(url, "GET", token)
        if status != 200:
            print(f"    ERROR  process status check failed for {file_id}: {status} {body}")
            return False
        proc_status = body.get("status", "")
        if proc_status in ("completed", "done", "success"):
            return True
        if proc_status in ("failed", "error"):
            print(f"    ERROR  file {file_id} processing failed: {body}")
            return False
        # Treat anything else (processing, pending, empty) as not-yet-done.
        time.sleep(interval)
    print(f"    WARN  file {file_id} processing timed out after {timeout}s")
    return False


def sync_knowledge_files_directly(token, kb_id, knowledge_dir=None):
    """Fallback knowledge sync that uses the OpenWebUI API directly.

    Scans knowledge_dir (defaults to KNOWLEDGE_DIR), creates/uses the KB
    identified by kb_id, uploads each matching file, waits for async processing,
    and adds the file to the KB.

    Returns:
        (True, synced_kb_ids) on success, (False, []) on failure.
    """
    knowledge_path = Path(knowledge_dir) if knowledge_dir else Path(KNOWLEDGE_DIR)
    if not knowledge_path.is_dir():
        print("[SKIP] No knowledge directory found")
        return True, []

    files = collect_knowledge_files(knowledge_path)
    if not files:
        print(f"[SKIP] No knowledge files to sync in {knowledge_path}")
        return True, []

    synced_files = 0
    for file_path in files:
        filename = file_path.name
        file_id = upload_file(token, str(file_path))
        if not file_id:
            print(f"    SKIP {filename} (upload failed)")
            continue
        if not wait_for_file_processing(token, file_id):
            print(f"    SKIP {filename} (processing failed/timed out)")
            continue
        if not add_file_to_knowledge(token, kb_id, file_id):
            print(f"    SKIP {filename} (could not attach to KB)")
            continue
        synced_files += 1

    print(f"[OK] Direct knowledge sync: {synced_files}/{len(files)} file(s) attached to KB {kb_id}")
    if synced_files == 0 and len(files) > 0:
        return False, []
    return True, [{"id": kb_id, "name": OIKB_KB_NAME}]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest scripts/test_sync_knowledge.py -v`

Expected: all new tests PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/sync_plugins.py scripts/test_sync_knowledge.py
git commit -m "feat(sync): add oikb-less direct knowledge sync helpers"
```

---

## Task 3: Wire fallback into `sync_oikb_knowledge()`

**Files:**
- Modify: `scripts/sync_plugins.py` (function `sync_oikb_knowledge` at lines 583–641)

- [ ] **Step 1: Write the failing test**

Add to `scripts/test_sync_knowledge.py`:

```python

def test_sync_oikb_knowledge_falls_back_when_oikb_missing(monkeypatch, tmp_path):
    (tmp_path / "book.md").write_text("text")

    import shutil
    monkeypatch.setattr(shutil, "which", lambda cmd: None)
    monkeypatch.setattr(sync_plugins, "ensure_oikb_kb", lambda token, name: "kb-123")

    direct_calls = []

    def fake_direct(token, kb_id, knowledge_dir=None):
        direct_calls.append((token, kb_id, knowledge_dir))
        return True, [{"id": kb_id, "name": sync_plugins.OIKB_KB_NAME}]

    monkeypatch.setattr(sync_plugins, "sync_knowledge_files_directly", fake_direct)
    monkeypatch.setattr(sync_plugins, "KNOWLEDGE_DIR", str(tmp_path))

    result = sync_plugins.sync_oikb_knowledge("my-token")
    assert result == (True, [{"id": "kb-123", "name": sync_plugins.OIKB_KB_NAME}])
    assert direct_calls == [("my-token", "kb-123", None)]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest scripts/test_sync_knowledge.py::test_sync_oikb_knowledge_falls_back_when_oikb_missing -v`

Expected: FAIL — `sync_oikb_knowledge` currently returns `None` when `oikb` is missing.

- [ ] **Step 3: Write minimal implementation**

Modify `sync_oikb_knowledge()` in `scripts/sync_plugins.py` (lines 583–641). Replace the early `return None` on missing `oikb` with a fallback call. The exact diff:

```python
def sync_oikb_knowledge(token):
    """Use oikb CLI to sync knowledge bases.

    Falls back to a direct OpenWebUI API implementation when oikb is
    unavailable, so local-dev environments can still populate the KB.
    """
    import shutil
    import tempfile

    knowledge_path = Path(KNOWLEDGE_DIR)
    if not knowledge_path.is_dir():
        print("[SKIP] No knowledge directory found")
        return True, []

    kb_id = ensure_oikb_kb(token, OIKB_KB_NAME)
    if not kb_id:
        log("[WARN] Failed to ensure oikb KB — knowledge sync unavailable")
        return None

    if not shutil.which("oikb"):
        log("[INFO] oikb not installed — falling back to direct OpenWebUI API sync")
        return sync_knowledge_files_directly(token, kb_id)

    synced_kb_ids = [{"id": kb_id, "name": OIKB_KB_NAME}]

    # Build oikb config inline for this sync run
    cfg_lines = [
        "sources:",
        "  - name: m3llm-knowledge",
        f"    source: {KNOWLEDGE_DIR}",
        f"    kb-id: {kb_id}",
        "    filter:",
        '      include: ["**/*.md", "**/*.txt", "**/*.pdf", "**/*.csv", "**/*.json"]',
        '      exclude: ["knowledge_descriptions.json"]',
        "",
    ]
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = Path(tmpdir) / ".oikb.yaml"
        cfg_path.write_text("\n".join(cfg_lines), encoding="utf-8")
        try:
            print(f"[INFO] Running oikb sync (config={cfg_path} ...)")
            result = subprocess.run(
                ["oikb", "sync"],
                capture_output=True, text=True, timeout=OIKB_SYNC_TIMEOUT,
                env={**os.environ, "OPEN_WEBUI_URL": OPENWEBUI_URL, "OPEN_WEBUI_API_KEY": token},
                cwd=tmpdir,
            )
            if result.returncode == 0:
                print(f"[OK] oikb sync succeeded")
                return True, synced_kb_ids
            else:
                log(f"[WARN] oikb failed: stdout={result.stdout.strip()}, stderr={result.stderr.strip()}")
                return None
        except subprocess.TimeoutExpired:
            log(f"[WARN] oikb sync timed out after {OIKB_SYNC_TIMEOUT}s")
            return None
```

Key changes:
- Moved the knowledge directory check before `oikb` availability check.
- `ensure_oikb_kb()` always runs first. If it fails, `sync_oikb_knowledge` returns `None` because a KB must exist before files can be attached.
- If `oikb` is missing, call `sync_knowledge_files_directly(token, kb_id)`.
- The `except FileNotFoundError` branch is removed because the `shutil.which` guard now handles missing oikb before subprocess is invoked.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest scripts/test_sync_knowledge.py -v`

Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/sync_plugins.py scripts/test_sync_knowledge.py
git commit -m "feat(sync): wire oikb-less fallback into sync_oikb_knowledge"
```

---

## Task 4: Documentation — AGENTS.md local knowledge sync section

**Files:**
- Modify: `AGENTS.md`

- [ ] **Step 1: Write the failing check**

No automated test for markdown content; verify manually by reading the section after writing.

- [ ] **Step 2: Add the section**

Insert a new section after "## Deployment" (before the SSL warning) in `AGENTS.md`:

```markdown
## Knowledge Sync (local)

The knowledge base is populated by `scripts/sync_plugins.py`. In production this is triggered by the `plugin-sync` Docker service. For local development you can run it directly:

### Option 1 — Docker (recommended if OWUI stack is running)

```bash
docker compose --profile sync run --rm plugin-sync
```

This mounts `./knowledge`, `./plugins`, and `./config` read-only and runs the full sync including plugins, system prompt, and knowledge base.

### Option 2 — Local Python (no `oikb` required)

```bash
export OPENWEBUI_URL=http://localhost:8080
export WEBUI_ADMIN_EMAIL=admin@example.com
export WEBUI_ADMIN_PASSWORD=your-password
# optional: export RAG_OPENAI_API_BASE_URL=... RAG_OPENAI_API_KEY=...
python scripts/sync_plugins.py
```

Since `sync_plugins.py` now defaults `KNOWLEDGE_DIR` to the project-local `knowledge/` folder, it scans that directory, creates the KB if needed, uploads files, waits for async processing, and links the KB to the `m3llm` model.
```

- [ ] **Step 3: Verify rendering**

Run: `python -c "import pathlib; print(pathlib.Path('AGENTS.md').read_text())" | grep -A 30 "Knowledge Sync"`

Expected: section appears with both options.

- [ ] **Step 4: Commit**

```bash
git add AGENTS.md
git commit -m "docs(agents): add local knowledge sync instructions"
```

---

## Task 5: Final review & verification

**Files:**
- `scripts/sync_plugins.py`
- `scripts/test_sync_knowledge.py`
- `AGENTS.md`

- [ ] **Step 1: Run the full test file**

```bash
pytest scripts/test_sync_knowledge.py -v
```

Expected: all tests PASS with no warnings.

- [ ] **Step 2: Run a quick syntax/import check on the modified script**

```bash
python -c "import sys; sys.path.insert(0, 'scripts'); import sync_plugins; print(sync_plugins.KNOWLEDGE_DIR)"
```

Expected: no import errors, and the printed path ends with `.../m3llm/knowledge`.

- [ ] **Step 3: Review the diff**

```bash
git diff HEAD --stat
git diff HEAD
```

Expected: changes limited to the planned files and lines.

- [ ] **Step 4: Mark todos complete**

Update `todowrite` to mark implementation, tests, and documentation tasks as completed.

---

## Self-Review

1. **Spec coverage:**
   - [x] Fallback when `oikb` missing — Task 3.
   - [x] Use OpenWebUI API to upload files and attach to KB — Task 2.
   - [x] Default `KNOWLEDGE_DIR` to project-local `knowledge/` — Task 1.
   - [x] Poll processing status — `wait_for_file_processing` in Task 2.
   - [x] Link KB to model, refresh cache, verify — already handled by existing `main()` flow.
   - [x] Tests added — Task 2.
   - [x] AGENTS.md documentation — Task 4.

2. **Placeholder scan:** all steps contain concrete code and commands; no "TODO" or "TBD".

3. **Type consistency:** helpers use consistent signatures; `sync_oikb_knowledge` return type preserved as `(bool, list)` or `None`.

4. **No overlapping write ownership:** single implementer lane; no parallel writers.
