#!/usr/bin/env python3

import ast
import hashlib
import json
import os
import re
import sys
import subprocess
import time
import urllib.request
import urllib.error
from pathlib import Path

OPENWEBUI_URL = os.environ.get("OPENWEBUI_URL", "http://localhost:8080")
ADMIN_EMAIL = os.environ.get("WEBUI_ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.environ.get("WEBUI_ADMIN_PASSWORD", "")
PLUGINS_DIR = os.environ.get("PLUGINS_DIR", "/plugins")
CONFIG_DIR = os.environ.get("CONFIG_DIR", "/config")
# Default to the project-local knowledge/ directory when running outside Docker.
# The Docker compose file mounts ./knowledge to /knowledge and overrides this.
KNOWLEDGE_DIR = os.environ.get(
    "KNOWLEDGE_DIR",
    str(Path(__file__).resolve().parent.parent / "knowledge"),
)
MAX_RETRIES = int(os.environ.get("MAX_RETRIES", "30"))
RETRY_DELAY = int(os.environ.get("RETRY_DELAY", "5"))
API_RETRY_ATTEMPTS = int(os.environ.get("API_RETRY_ATTEMPTS", "3"))
API_RETRY_DELAY = int(os.environ.get("API_RETRY_DELAY", "5"))
SKILLS_DIR = os.environ.get("SKILLS_DIR", "/plugins/skills")
RAG_EMBEDDING_MODEL = os.environ.get("RAG_EMBEDDING_MODEL", "namoos")  # Embedding model for RAG processing
M3LLM_MODEL_ID = os.environ.get("M3LLM_MODEL_ID", "m3llm")  # Model ID for m3llm in OpenWebUI
OIKB_KB_NAME = os.environ.get("OIKB_KB_NAME", "m3llm-knowledge")
OIKB_SYNC_TIMEOUT = int(os.environ.get("OIKB_SYNC_TIMEOUT", "1800"))


RAG_EMBEDDING_ENGINE = os.environ.get("RAG_EMBEDDING_ENGINE", "openai")
RAG_OPENAI_API_BASE_URL = os.environ.get("RAG_OPENAI_API_BASE_URL", "")
RAG_OPENAI_API_KEY = os.environ.get("RAG_OPENAI_API_KEY", "")
RAG_EMBEDDING_BATCH_SIZE = int(os.environ.get("RAG_EMBEDDING_BATCH_SIZE", "1"))
ENABLE_ASYNC_EMBEDDING = os.environ.get("ENABLE_ASYNC_EMBEDDING", "True").lower() == "true"
RAG_EMBEDDING_CONCURRENT_REQUESTS = int(os.environ.get("RAG_EMBEDDING_CONCURRENT_REQUESTS", "5"))
OIKB_FORCE_RESET = os.environ.get("OIKB_FORCE_RESET", "false").lower() == "true"

# --- Default user permissions (Admin Panel → Settings → Users → Default Permissions) ---
# Sharing toggles are env-var driven so they can be flipped without code edits.
# Defaults reflect the m3llm policy: public chat/calendar sharing ON, user-to-user sharing OFF.
ENABLE_PUBLIC_CHAT_SHARING = os.environ.get("ENABLE_PUBLIC_CHAT_SHARING", "true").lower() == "true"
ENABLE_PUBLIC_CALENDAR_SHARING = os.environ.get("ENABLE_PUBLIC_CALENDAR_SHARING", "true").lower() == "true"
ALLOW_SHARING_WITH_USERS = os.environ.get("ALLOW_SHARING_WITH_USERS", "false").lower() == "true"
# Community sharing (connects the instance to community.openwebui.com) — disabled by default.
ENABLE_COMMUNITY_SHARING = os.environ.get("ENABLE_COMMUNITY_SHARING", "false").lower() == "true"

# Use direct OpenWebUI API sync (upload → wait for processing → attach to KB)
# instead of oikb CLI. Direct sync is slower but gives per-file error reporting
# and waits for embedding to complete before attaching to KB.
USE_DIRECT_SYNC = os.environ.get("USE_DIRECT_SYNC", "true").lower() == "true"

def list_models(token, page=1, per_page=1000):
    """List all models via /models/list endpoint.

    Returns:
        list: Models on success (may be empty)
        None: If the API call failed (network error or non-200 status)
    """
    url = f"{OPENWEBUI_URL}/api/v1/models/list?page={page}&per_page={per_page}"
    body = {}
    for attempt in range(API_RETRY_ATTEMPTS + 1):
        status, body = api_request(url, "GET", token)
        if status == 200:
            break
        if status in (500, 502, 503, 504) and attempt < API_RETRY_ATTEMPTS:
            log(f"  Transient error {status} listing models, retrying ({attempt + 1}/{API_RETRY_ATTEMPTS})...")
            time.sleep(API_RETRY_DELAY)
            continue
        return None
    if isinstance(body, dict):
        return body.get("items", [])
    return []


def list_all_models(token):
    """List ALL models across every page."""
    all_models = []
    page = 1
    per_page = 1000
    while True:
        models = list_models(token, page=page, per_page=per_page)
        if models is None:
            return None
        if not models:
            break
        all_models.extend(models)
        if len(models) < per_page:
            break
        page += 1
    return all_models


def get_base_models(token):
    """List DB base models via /api/v1/models/base (admin-only).

    Base models are DB rows where base_model_id IS NULL. Proxy models
    from LiteLLM/Ollama are fetched live by /api/v1/models, NOT stored
    in the model DB table. This endpoint returns only DB-stored base
    entries (e.g. a manually-created m3llm entry).

    Returns:
        list: Base models on success (may be empty)
        None: If the API call failed (network error or non-200 status)
    """
    url = f"{OPENWEBUI_URL}/api/v1/models/base"
    for attempt in range(API_RETRY_ATTEMPTS + 1):
        status, body = api_request(url, "GET", token)
        if status == 200:
            if isinstance(body, dict):
                return body.get("items", body.get("data", []))
            elif isinstance(body, list):
                return body
            return []
        if status in (500, 502, 503, 504) and attempt < API_RETRY_ATTEMPTS:
            log(f"  Transient error {status} listing base models, retrying ({attempt + 1}/{API_RETRY_ATTEMPTS})...")
            time.sleep(API_RETRY_DELAY)
            continue
        return None
    return None


def create_model(token, payload):
    """Create a workspace model via POST /api/v1/models/create.
    
    Returns (status, body) tuple.
    """
    url = f"{OPENWEBUI_URL}/api/v1/models/create"
    status, body = api_request(url, "POST", token, payload)
    return status, body


def get_model_by_id(token, model_id):
    """Get a specific model by ID (searches every page)."""
    models = list_all_models(token)
    if models is None:
        return None
    for m in models:
        if isinstance(m, dict) and m.get("id") == model_id:
            return m
    return None


def get_model_by_id_with_retry(token, model_id, max_retries=15, delay=3):
    """Get a specific model by ID with retries for eventual consistency."""
    for attempt in range(max_retries + 1):
        model = get_model_by_id(token, model_id)
        if model:
            return model
        # Log available IDs for debugging visibility issues
        all_models = list_all_models(token)
        if all_models is not None:
            all_ids = [m.get("id") for m in all_models if isinstance(m, dict)]
            if all_ids:
                log(f"  Available model IDs (attempt {attempt + 1}): {all_ids}")
            else:
                log(f"  No models returned by list_models (attempt {attempt + 1})")
        if attempt < max_retries:
            log(f"  Model {model_id} not found, retrying ({attempt + 1}/{max_retries})...")
            time.sleep(delay)
    return None


def ensure_m3llm_workspace_model(token, system_prompt=None):
    """Ensure the m3llm model is usable.

    Lookup order (fast path first):
    1. Check DB base models via /api/v1/models/base. If m3llm is found
       there, return it directly — base models support params.system
       and meta.knowledge, so no workspace wrapper is needed. This is
       the normal case when m3llm was created via Admin Settings.
    2. Check workspace models via /api/v1/models/list. If m3llm is found
       there (a wrapper with base_model_id set), return it.
    3. If m3llm exists as a base model but no workspace wrapper exists,
       do NOT try to create one with the same id — that always fails
       "already exists" because the base model DB row already owns that
       id. Just return the base model.
    4. If m3llm is not found anywhere, return None.

    Returns the model dict (base or workspace) or None.
    """
    # 1. Base models first (fast path — the common case)
    base_models = get_base_models(token)
    if base_models is None:
        log(f"[WARN] Failed to list base models")
        return None
    for bm in base_models:
        if isinstance(bm, dict) and bm.get("id") == M3LLM_MODEL_ID:
            return bm
    log(f"[INFO] {M3LLM_MODEL_ID} not found in base models — checking workspace models")

    # 2. Workspace models (wrappers with base_model_id set)
    target = get_model_by_id_with_retry(token, M3LLM_MODEL_ID, max_retries=3, delay=3)
    if target:
        return target

    # 3. Not found in base or workspace models
    log(f"[WARN] Model {M3LLM_MODEL_ID} not found in base or workspace models")
    return None


def _model_params(model):
    """Extract params from a model record (info.params or params)."""
    info = model.get("info") or {}
    return info.get("params") or model.get("params") or {}


def _full_model_payload(model, overrides=None):
    """Build a complete model update payload that preserves all server-side fields.

    OpenWebUI overwrites missing fields to null, so we must send every
    top-level property that should survive the update.
    """
    # Preserve base_model_id exactly as-is (including null) when the key
    # exists; only fall back to id when the key is absent entirely.
    if "base_model_id" in model:
        base_model_id = model["base_model_id"]
    else:
        base_model_id = model.get("id")

    # Clean access_grants: strip server-generated read-only fields
    raw_grants = model.get("access_grants")
    if raw_grants:
        access_grants = []
        for g in raw_grants:
            if isinstance(g, dict):
                access_grants.append({
                    "resource_type": g.get("resource_type", "model"),
                    "resource_id": g.get("resource_id", model["id"]),
                    "principal_type": g.get("principal_type", "user"),
                    "principal_id": g.get("principal_id", "*"),
                    "permission": g.get("permission", "read"),
                })
    else:
        access_grants = [
            {
                "resource_type": "model",
                "resource_id": model["id"],
                "principal_type": "user",
                "principal_id": "*",
                "permission": "read",
            }
        ]

    payload = {
        "id": model["id"],
        "base_model_id": base_model_id,
        "name": model.get("name", model["id"]),
        "meta": (model.get("meta") or {}).copy(),
        "params": (_model_params(model) or {}).copy(),
        "access_grants": access_grants,
        "is_active": model.get("is_active", True),
    }
    if overrides:
        for key, val in overrides.items():
            if isinstance(val, dict) and isinstance(payload.get(key), dict):
                payload[key] = {**payload[key], **val}
            else:
                payload[key] = val
    return payload


def update_model(token, model_id, payload):
    """Update a model via POST /api/v1/models/model/update.

    Falls back to /api/v1/models/id/{model_id}/update for base models
    (base_model_id == null) where the primary endpoint returns 405.
    """
    url = f"{OPENWEBUI_URL}/api/v1/models/model/update"

    if "id" not in payload:
        payload["id"] = model_id

    log(f"[DEBUG] update_model endpoint={url}")
    log(f"[DEBUG] update_model payload id={payload.get('id')} base_model_id={payload.get('base_model_id')} name={payload.get('name')} is_active={payload.get('is_active')}")
    log(f"[DEBUG] update_model payload meta_keys={list(payload.get('meta', {}).keys())} params_keys={list(payload.get('params', {}).keys())}")
    log(f"[DEBUG] update_model payload access_grants_count={len(payload.get('access_grants', []))}")

    status, body = api_request(url, "POST", token, payload)
    if status == 405:
        # Base models (base_model_id=null) use the id-specific endpoint
        fallback_url = f"{OPENWEBUI_URL}/api/v1/models/id/{model_id}/update"
        log(f"[DEBUG] Primary endpoint returned 405, trying fallback: {fallback_url}")
        status, body = api_request(fallback_url, "POST", token, payload)
    return status, body


def wait_for_openwebui():
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            req = urllib.request.Request(f"{OPENWEBUI_URL}/api/v1/auths/signin", method="GET")
            urllib.request.urlopen(req, timeout=5)
            log(f"OpenWebUI is reachable (attempt {attempt})")
            time.sleep(5)
            return True
        except urllib.error.HTTPError:
            log(f"OpenWebUI is reachable (attempt {attempt})")
            time.sleep(5)
            return True
        except urllib.error.URLError:
            pass
        except Exception:
            pass
        if attempt < MAX_RETRIES:
            time.sleep(RETRY_DELAY)
    return False


def authenticate():
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            data = json.dumps({"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}).encode("utf-8")
            req = urllib.request.Request(
                f"{OPENWEBUI_URL}/api/v1/auths/signin",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            resp = urllib.request.urlopen(req, timeout=10)
            body = json.loads(resp.read().decode("utf-8"))
            return body.get("token", "")
        except (urllib.error.URLError, ConnectionResetError, OSError) as e:
            log(f"  Auth network error ({e}), retrying in {RETRY_DELAY}s (attempt {attempt}/{MAX_RETRIES})...")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)
            else:
                raise


def _is_docstring(node):
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def _kernel_shim_regions(shell_tree, shell_lines, kernel_module):
    """Locate the kernel-import shim inside a shell module's AST.

    Returns merged (start, end) 1-based inclusive line regions covering the
    sys.path bootstrap (``_KERNEL_DIR`` assignment + guard), any comment
    lines attached directly above it, and the ``from <kernel_module>
    import ...`` statement(s). Regions separated only by blank lines are
    merged into one.
    """
    regions = []
    for node in shell_tree.body:
        is_kernel_import = (
            isinstance(node, ast.ImportFrom) and node.module == kernel_module
        )
        is_shim_assign = isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "_KERNEL_DIR"
            for target in node.targets
        )
        is_shim_guard = (
            isinstance(node, ast.If) and "_KERNEL_DIR" in ast.unparse(node.test)
        )
        if is_kernel_import or is_shim_assign or is_shim_guard:
            regions.append((node.lineno, node.end_lineno))
    merged = []
    for start, end in sorted(regions):
        while start >= 2 and shell_lines[start - 2].lstrip().startswith("#"):
            start -= 1
        if merged and all(
            not line.strip() for line in shell_lines[merged[-1][1]:start - 1]
        ):
            merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    return merged


def inline_kernel_content(shell_text, kernel_text, kernel_module):
    """Compose a self-contained single-file module from a shell + its kernel.

    OpenWebUI executes ONE ``content`` blob per function and has no
    ``*_kernel.py`` on disk, so discovery uploads the synthesized module:
    shell frontmatter first (both OWUI and ``parse_frontmatter`` read the
    FIRST docstring for title/description), then the kernel's top-level
    code with its module docstring dropped, then the rest of the shell with
    the sys.path shim and the kernel import removed. The shell's underscore
    aliases (``_foo = foo``) resolve against the kernel names now sharing
    the module namespace. Raises ValueError when either side of the
    contract is missing, failing the sync loudly instead of uploading a
    module that would ImportError in prod (issue #244).
    """
    shell_tree = ast.parse(shell_text)
    kernel_tree = ast.parse(kernel_text)
    shell_lines = shell_text.splitlines(keepends=True)
    kernel_lines = kernel_text.splitlines(keepends=True)

    front = shell_tree.body[0] if shell_tree.body else None
    if not _is_docstring(front):
        raise ValueError(f"{kernel_module}: shell has no frontmatter docstring")
    frontmatter = "".join(shell_lines[:front.end_lineno])

    kfront = kernel_tree.body[0] if kernel_tree.body else None
    kernel_body = (
        "".join(kernel_lines[kfront.end_lineno:])
        if _is_docstring(kfront)
        else kernel_text
    )

    regions = _kernel_shim_regions(shell_tree, shell_lines, kernel_module)
    if not regions:
        raise ValueError(
            f"{kernel_module}: no kernel-import shim found in shell; "
            "refusing to compose content that would break OpenWebUI"
        )
    dropped = set()
    for start, end in regions:
        dropped.update(range(start, end + 1))
    remainder = "".join(
        line
        for lineno, line in enumerate(shell_lines, start=1)
        if lineno > front.end_lineno and lineno not in dropped
    )
    return frontmatter + "\n" + kernel_body + "\n" + remainder


def discover_plugins(plugins_dir):
    plugins = []
    base = Path(plugins_dir)
    categories = {"functions": "functions", "tools": "tools"}
    for cat_key, cat_name in categories.items():
        cat_path = base / cat_key
        if not cat_path.is_dir():
            continue
        for entry in sorted(cat_path.iterdir()):
            if not entry.is_dir():
                continue
            py_file = entry / f"{entry.name}.py"
            if not py_file.is_file():
                continue
            plugin_id = entry.name
            if not plugin_id.isidentifier():
                continue
            content = py_file.read_text(encoding="utf-8")
            kernel_file = entry / f"{entry.name}_kernel.py"
            if kernel_file.is_file():
                # Self-contained upload: OpenWebUI prod executes a single
                # content blob and has no kernel file on disk (issue #244).
                content = inline_kernel_content(
                    content,
                    kernel_file.read_text(encoding="utf-8"),
                    f"{entry.name}_kernel",
                )
            title, description = parse_frontmatter(content)
            plugins.append({
                "id": plugin_id,
                "name": title or plugin_id,
                "content": content,
                "meta": {"description": description} if description else {},
                "category": cat_name,
                "file_path": str(py_file),
            })
    return plugins


def parse_frontmatter(content):
    match = re.search(r'"""(.*?)"""', content, re.DOTALL)
    if not match:
        match = re.search(r"'''(.*?)'''", content, re.DOTALL)
    if not match:
        return "", ""
    docstring = match.group(1).strip()
    title = ""
    description = ""
    for line in docstring.split("\n"):
        stripped = line.strip()
        t_match = re.match(r"^title:\s*(.+)$", stripped, re.IGNORECASE)
        if t_match:
            title = t_match.group(1).strip()
            continue
        d_match = re.match(r"^description:\s*(.+)$", stripped, re.IGNORECASE)
        if d_match:
            description = d_match.group(1).strip()
            continue
    if not title:
        first_line = ""
        for line in docstring.split("\n"):
            stripped = line.strip()
            if stripped and not stripped.startswith("==="):
                first_line = stripped
                break
        title = first_line
    return title, description


def api_request(url, method, token, data=None, timeout=30, _retries=None):
    if _retries is None:
        _retries = API_RETRY_ATTEMPTS
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
        raw = resp.read().decode("utf-8")
        if not raw.strip():
            return resp.status, {}
        return resp.status, json.loads(raw)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {"detail": str(e)}
    except (urllib.error.URLError, ConnectionResetError, OSError) as e:
        if _retries > 0:
            log(f"  Network error ({e}), retrying in {API_RETRY_DELAY}s ({_retries} left)...")
            time.sleep(API_RETRY_DELAY)
            return api_request(url, method, token, data, timeout, _retries - 1)
        return 0, {"detail": f"Network error: {e}"}


def upsert_plugin(token, plugin, category):
    plugin_id = plugin["id"]
    payload = {
        "id": plugin_id,
        "name": plugin["name"],
        "content": plugin["content"],
        "meta": plugin["meta"],
    }
    if category == "tools":
        payload["access_control"] = None
    endpoint = "functions" if category == "functions" else "tools"
    create_url = f"{OPENWEBUI_URL}/api/v1/{endpoint}/create"
    status, body = api_request(create_url, "POST", token, payload)
    if 200 <= status < 300:
        print(f"  CREATED {category}/{plugin_id}")
        return True
    if status == 400:
        detail = ""
        if isinstance(body, dict):
            detail = body.get("detail", "")
            if isinstance(detail, dict):
                detail = str(detail)
        detail_lower = str(detail).lower()
        if "already registered" in detail_lower or "id_taken" in detail_lower or "already exists" in detail_lower:
            update_url = f"{OPENWEBUI_URL}/api/v1/{endpoint}/id/{plugin_id}/update"
            status2, body2 = api_request(update_url, "POST", token, payload)
            if 200 <= status2 < 300:
                print(f"  UPDATED {category}/{plugin_id}")
                return True
            else:
                print(f"  ERROR   {category}/{plugin_id}: update failed ({status2}) {body2}")
                return False
    print(f"  ERROR   {category}/{plugin_id}: create failed ({status}) {body}")
    return False


def sync_system_prompt(token):
    prompt_path = Path(CONFIG_DIR) / "SYSTEM_PROMPT.md"
    if not prompt_path.is_file():
        print("[SKIP] No SYSTEM_PROMPT.md found in config dir")
        return True
    system_prompt = prompt_path.read_text(encoding="utf-8").strip()
    if not system_prompt:
        print("[SKIP] SYSTEM_PROMPT.md is empty")
        return True
    ok = True

    # --- Set system prompt only on the m3llm workspace model ---
    # Never touch the global DEFAULT_MODEL_PARAMS so the prompt stays
    # scoped to this model only.
    target = ensure_m3llm_workspace_model(token, system_prompt=system_prompt)
    
    if not target:
        print(f"[WARN] Model {M3LLM_MODEL_ID} not available and could not be created — system prompt not linked per-model")
        return True
    
    if target:
        # OpenWebUI stores params in info.params or params directly
        info = target.get("info") or {}
        current_params = info.get("params") or target.get("params") or {}
        
        current_system = current_params.get("system", "")
        prompt_hash = hash(system_prompt) % 10000
        current_hash = hash(current_system) % 10000 if current_system else 0
        print(f"[DEBUG] System prompt comparison: current_hash={current_hash}, new_hash={prompt_hash}, len_current={len(current_system)}, len_new={len(system_prompt)}")
        
        if current_system == system_prompt:
            print(f"[OK] Model {M3LLM_MODEL_ID} system prompt already up to date")
        else:
            # Build update payload — preserve all model fields so the server
            # doesn't null out base_model_id / access_grants / is_active
            update_payload = _full_model_payload(target, {"params": {"system": system_prompt}})
            log(f"[DEBUG] sync_system_prompt endpoint={OPENWEBUI_URL}/api/v1/models/model/update")
            log(f"[DEBUG] sync_system_prompt payload={json.dumps(update_payload, ensure_ascii=False, default=str)}")
            s, b = update_model(token, M3LLM_MODEL_ID, update_payload)
            if 200 <= s < 300:
                print(f"[OK] Linked system prompt to model {M3LLM_MODEL_ID}")
                # Verify the update worked — check base models (where m3llm
                # lives) plus workspace models as a fallback.
                verify_models = get_base_models(token)
                if verify_models is None:
                    verify_models = list_models(token)
                if verify_models is not None:
                    for m in verify_models:
                        if isinstance(m, dict) and m.get("id") == M3LLM_MODEL_ID:
                            v_params = _model_params(m)
                            v_system = v_params.get("system", "")
                            if v_system == system_prompt:
                                print(f"[OK] VERIFIED: System prompt persisted in DB for {M3LLM_MODEL_ID}")
                            else:
                                print(f"[WARN] VERIFICATION FAILED: DB has different prompt (hash={hash(v_system) % 10000 if v_system else 0})")
                            break
            else:
                print(f"[WARN] Failed to set {M3LLM_MODEL_ID} model system prompt: {s} {b}")
                ok = False
    return ok


def get_content_type(file_path: str) -> str:
    """Get content type based on file extension."""
    suffix = Path(file_path).suffix.lower()
    content_types = {
        ".txt": "text/plain",
        ".md": "text/markdown",
        ".pdf": "application/pdf",
        ".csv": "text/csv",
        ".json": "application/json",
    }
    return content_types.get(suffix, "application/octet-stream")


def upload_file(token, file_path, knowledge_id=None):
    """Upload a file to OpenWebUI.

    When knowledge_id is provided, it's included in the upload metadata so
    OpenWebUI auto-attaches the file to the KB and embeds it into the KB's
    vector collection. Without knowledge_id, the file is processed (text
    extraction + chunking + embedding) but the embeddings land in a generic
    collection — NOT the KB's vector collection. query_knowledge_files only
    searches the KB's vector collection, so files uploaded without
    knowledge_id will return [] on RAG queries even though they appear in
    the KB file list.
    """
    filename = Path(file_path).name
    content_type = get_content_type(file_path)
    boundary = "----FormBoundary7MA4YWxkTrZu0gW"
    with open(file_path, "rb") as f:
        file_data = f.read()
    parts = []
    # Include metadata with knowledge_id so OpenWebUI auto-attaches + embeds
    # into the KB's vector collection (not a generic collection).
    if knowledge_id:
        metadata = json.dumps({"knowledge_id": knowledge_id})
        parts.append(f"--{boundary}".encode())
        parts.append(b'Content-Disposition: form-data; name="metadata"')
        parts.append(b"Content-Type: application/json")
        parts.append(b"")
        parts.append(metadata.encode())
    parts.append(f"--{boundary}".encode())
    parts.append(f'Content-Disposition: form-data; name="file"; filename="{filename}"'.encode())
    parts.append(f"Content-Type: {content_type}".encode())
    parts.append(b"")
    parts.append(file_data)
    parts.append(f"--{boundary}--".encode())
    body = b"\r\n".join(parts)
    url = f"{OPENWEBUI_URL}/api/v1/files/?process=true"
    headers = {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        resp = urllib.request.urlopen(req, timeout=300)
        result = json.loads(resp.read().decode("utf-8"))
        file_id = result.get("id")
        print(f"    UPLOAD {filename} -> file_id={file_id}")
        return file_id
    except urllib.error.HTTPError as e:
        err = e.read().decode()
        print(f"    ERROR  upload failed for {filename}: {e.code} {err}")
        return None
    except Exception as e:
        print(f"    ERROR  upload exception for {filename}: {e}")
        return None


# --- direct (oikb-less) knowledge sync helpers ---

KNOWLEDGE_INCLUDE_GLOBS = ["**/*.md", "**/*.txt", "**/*.csv", "**/*.json"]
KNOWLEDGE_EXCLUDE_NAMES = {"knowledge_descriptions.json"}


def _is_hidden_or_swap(path: Path) -> bool:
    """Return True for hidden files, editor swap files, or files inside hidden dirs."""
    for part in path.parts:
        if part.startswith("."):
            return True
    name = path.name
    return (
        name.endswith(".kate-swp")
        or name.endswith(".swp")
        or name.endswith(".swo")
        or name.endswith("~")
        or (name.startswith("#") and name.endswith("#"))
    )


def collect_knowledge_files(knowledge_dir):
    """Collect files matching oikb's include/exclude rules.

    PDFs are intentionally excluded from RAG sync; they are kept as source
    material in a dedicated folder but not embedded.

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
    """Attach an uploaded file to a knowledge base.

    Uses a longer timeout (300s) because this endpoint triggers embedding
    synchronously for large files.
    """
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/{kb_id}/file/add"
    status, body = api_request(url, "POST", token, {"file_id": file_id}, timeout=300)
    if 200 <= status < 300:
        return True
    print(f"    ERROR  add file {file_id} to KB {kb_id} failed: {status} {body}")
    return False


def wait_for_file_processing(token, file_id, timeout=600, interval=5):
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
        proc_status = body.get("status", "") if isinstance(body, dict) else ""
        if proc_status in ("completed", "done", "success"):
            return True
        if proc_status in ("failed", "error"):
            print(f"    ERROR  file {file_id} processing failed: {body}")
            return False
        time.sleep(interval)
    print(f"    WARN  file {file_id} processing timed out after {timeout}s")
    return False


def get_kb_files(token, kb_id):
    """Return a list of file dicts already present in the knowledge base.

    Uses GET /api/v1/knowledge/{id}/files (paginated, returns
    {"items": [...], "total": N}). Paginates through all pages.

    Each file dict is normalised to {"id", "filename", "size", "created_at"}.
    Returns [] on any API error so callers can treat it as "no known files"
    (dedup is skipped, sync proceeds — safe default).
    """
    out = []
    page = 1
    page_size = 100  # admin can set limit; use a large page to minimise round-trips
    while True:
        url = f"{OPENWEBUI_URL}/api/v1/knowledge/{kb_id}/files?page={page}&limit={page_size}"
        status, body = api_request(url, "GET", token, timeout=60)
        if status != 200:
            print(f"    WARN  get_kb_files: GET /files status={status} — returning {len(out)} files collected so far")
            return out
        items = []
        total = 0
        if isinstance(body, dict):
            items = body.get("items", []) or []
            total = int(body.get("total", 0) or 0)
        elif isinstance(body, list):
            # Defensive: some versions may return a bare list
            items = body
            total = len(items)
        if not isinstance(items, list):
            items = []
        for f in items:
            if not isinstance(f, dict):
                continue
            out.append({
                "id": f.get("id", ""),
                "filename": f.get("filename", f.get("name", "")),
                "size": f.get("size", 0),
                "created_at": f.get("created_at", f.get("createdAt", 0)),
            })
        # Stop when we've collected all items or the page was empty
        if len(items) < page_size or len(out) >= total:
            break
        page += 1
    return out


def get_kb_filenames(token, kb_id):
    """Return a set of filenames already present in the knowledge base.

    Thin wrapper around get_kb_files for backward compatibility.
    """
    return {f["filename"] for f in get_kb_files(token, kb_id) if f["filename"]}


def delete_file(token, file_id):
    """Delete a file from OpenWebUI (and detach it from any KB).

    Uses DELETE /api/v1/files/{file_id}. Returns True on success.
    """
    url = f"{OPENWEBUI_URL}/api/v1/files/{file_id}"
    status, body = api_request(url, "DELETE", token, timeout=60)
    if 200 <= status < 300:
        return True
    print(f"    WARN  delete_file: FAILED file_id={file_id} status={status}")
    return False


def dedup_kb_files(token, kb_id):
    """Remove duplicate files from a knowledge base, keeping the oldest copy.

    Groups files by filename. When a filename appears more than once, all but
    the oldest (lowest created_at, or first in list as tie-breaker) are
    deleted via DELETE /api/v1/files/{id}. This also detaches them from the
    KB automatically.

    Returns the number of duplicate files removed.
    """
    files = get_kb_files(token, kb_id)
    if not files:
        return 0

    # Group by filename
    by_name = {}
    for f in files:
        by_name.setdefault(f["filename"], []).append(f)

    removed = 0
    for filename, group in by_name.items():
        if len(group) <= 1:
            continue
        # Sort by created_at ascending (oldest first); missing created_at
        # (0) sorts first, which is the safe "keep the original" default.
        group.sort(key=lambda f: f.get("created_at", 0))
        keep = group[0]
        dupes = group[1:]
        print(f"[DEDUP] '{filename}': {len(group)} copies — keeping {keep['id']}, removing {len(dupes)} duplicate(s)")
        for f in dupes:
            if delete_file(token, f["id"]):
                removed += 1
    if removed:
        print(f"[OK] Dedup: removed {removed} duplicate file(s) from KB {kb_id}")
    return removed


def remove_stale_kb_files(token, kb_id, knowledge_dir=None):
    """Remove KB files that are no longer present in the local knowledge dir.

    This deletes KB entries for files that were deleted from the repo or are
    excluded by sync rules (e.g. PDFs that have a text/Markdown version, or
    files removed from KNOWLEDGE_INCLUDE_GLOBS). Returns the number of files
    removed from the KB.
    """
    knowledge_path = Path(knowledge_dir) if knowledge_dir else Path(KNOWLEDGE_DIR)
    local_filenames = {p.name for p in collect_knowledge_files(knowledge_path)}
    kb_files = get_kb_files(token, kb_id)
    removed = 0
    for kb_file in kb_files:
        filename = kb_file.get("filename", "")
        if filename and filename not in local_filenames:
            file_id = kb_file.get("id", "")
            if file_id and delete_file(token, file_id):
                print(f"    REMOVE {filename} from KB (no longer in local knowledge set)")
                removed += 1
            else:
                print(f"    WARN  could not remove {filename} from KB")
    if removed:
        print(f"[OK] Removed {removed} stale file(s) from KB {kb_id}")
    return removed


def sync_knowledge_files_directly(token, kb_id, knowledge_dir=None):
    """Fallback knowledge sync that uses the OpenWebUI API directly.

    Assumes the knowledge base identified by kb_id already exists (the caller
    must run ensure_oikb_kb() first). Scans knowledge_dir (defaults to
    KNOWLEDGE_DIR), uploads each matching file, waits for async processing,
    and adds the file to the KB.

    Skips files already present in the KB (by filename) to avoid duplicates
    and speed up routine syncs. Set OIKB_FORCE_RESET=true to wipe the KB first.

    Returns:
        (True, synced_kb_ids) on full success; (False, synced_kb_ids) when any
        file failed to upload/embed (caller keeps the content hash unsaved so
        the next sync retries the failed files — do NOT save the hash).
    """
    knowledge_path = Path(knowledge_dir) if knowledge_dir else Path(KNOWLEDGE_DIR)
    if not knowledge_path.is_dir():
        print("[SKIP] No knowledge directory found")
        return True, []

    files = collect_knowledge_files(knowledge_path)
    if not files:
        print(f"[SKIP] No knowledge files to sync in {knowledge_path}")
        return True, []

    # Dedup + stale-removal are run by the caller (sync_oikb_knowledge) before
    # deciding whether to upload, so they always run even on hash-skip. We
    # still call them here as a safety net for direct invocations.
    dedup_kb_files(token, kb_id)
    remove_stale_kb_files(token, kb_id, knowledge_dir=knowledge_path)

    # Skip files already present in the KB (by filename)
    existing = get_kb_filenames(token, kb_id)
    if existing:
        print(f"[INFO] KB already has {len(existing)} file(s); skipping duplicates")

    synced_files = 0
    skipped = 0
    failed = 0
    for file_path in files:
        filename = file_path.name
        if filename in existing:
            skipped += 1
            continue
        # Upload WITH knowledge_id so OpenWebUI auto-attaches the file to the
        # KB and embeds it into the KB's vector collection. Without this,
        # embeddings land in a generic collection and query_knowledge_files
        # returns [] even though the file appears in the KB file list.
        file_id = upload_file(token, str(file_path), knowledge_id=kb_id)
        if not file_id:
            failed += 1
            print(f"    SKIP {filename} (upload failed)")
            continue
        if not wait_for_file_processing(token, file_id):
            failed += 1
            print(f"    SKIP {filename} (processing failed/timed out)")
            continue
        # Auto-attach should have linked the file already, but call
        # add_file_to_knowledge as a best-effort fallback (auto-attach
        # failures are caught silently in OWUI). Don't skip the file if
        # this fails — the auto-attach may have succeeded.
        add_file_to_knowledge(token, kb_id, file_id)
        synced_files += 1

    print(f"Direct knowledge sync: {synced_files} new, {skipped} skipped, {failed} failed, {len(files)} total in KB {kb_id}")
    if failed > 0:
        # PARTIAL FAILURE: some files failed to upload or embed. Returning
        # True here would save the content hash (save_sync_state) and the
        # next run would short-circuit as "content unchanged — skipping
        # upload", so the failed files would NEVER be retried (observed in
        # prod: 13/19 tunisian gazetteers missing after 2 syncs because the
        # embedding backend rate-limits bursts and each failure ran once).
        # Returning False keeps the hash unsaved so the next sync retries
        # only the missing files (existing ones are skipped by filename).
        print(f"[WARN] {failed} file(s) failed to upload/embed — NOT saving content hash (retried on next sync)")
        return False, [{"id": kb_id, "name": OIKB_KB_NAME}]
    if synced_files == 0 and skipped == 0 and len(files) > 0:
        return False, []
    return True, [{"id": kb_id, "name": OIKB_KB_NAME}]


# --- oikb-based knowledge sync ---
def sync_rag_config(token):
    """Sync RAG embedding config via OpenWebUI API."""
    url = f"{OPENWEBUI_URL}/api/v1/retrieval/embedding/update"

    # Determine effective API base URL
    effective_url = RAG_OPENAI_API_BASE_URL
    if not effective_url and RAG_EMBEDDING_ENGINE == "openai":
        effective_url = "http://litellm:4000/v1"
        print(f"[INFO] RAG_OPENAI_API_BASE_URL is empty; falling back to {effective_url}")

    if not effective_url:
        print("[WARN] RAG_OPENAI_API_BASE_URL is empty and no fallback available — skipping RAG config sync to avoid overwriting working config")
        return True

    payload = {
        "RAG_EMBEDDING_ENGINE": RAG_EMBEDDING_ENGINE,
        "RAG_EMBEDDING_MODEL": RAG_EMBEDDING_MODEL,
        "RAG_EMBEDDING_BATCH_SIZE": RAG_EMBEDDING_BATCH_SIZE,
        "ENABLE_ASYNC_EMBEDDING": ENABLE_ASYNC_EMBEDDING,
        "RAG_EMBEDDING_CONCURRENT_REQUESTS": RAG_EMBEDDING_CONCURRENT_REQUESTS,
        "openai_config": {
            "url": effective_url,
            "key": RAG_OPENAI_API_KEY,
        },
    }

    status, body = api_request(url, "POST", token, payload)
    if 200 <= status < 300:
        print(f"[OK] RAG embedding config synced to {RAG_EMBEDDING_ENGINE}/{RAG_EMBEDDING_MODEL}")
        return True
    print(f"[WARN] Failed to sync RAG config: {status} {body}")
    return False


def test_embedding(token):
    """Test if the embedding model is reachable by making a simple embedding request.

    This catches silent embedding failures before attempting a full knowledge sync.
    Returns True if embedding works, False otherwise.
    """
    import urllib.request

    base_url = RAG_OPENAI_API_BASE_URL or "http://litellm:4000/v1"
    api_key = RAG_OPENAI_API_KEY or ""
    url = f"{base_url}/embeddings"
    payload = json.dumps({"model": RAG_EMBEDDING_MODEL, "input": "test"}).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            if "data" in body and len(body["data"]) > 0:
                embedding = body["data"][0].get("embedding", [])
                print(f"[OK] Embedding model '{RAG_EMBEDDING_MODEL}' is reachable (dim={len(embedding)})")
                return True
            print(f"[WARN] Embedding response has no data: {body}")
            return False
    except Exception as e:
        log(f"[ERROR] Embedding model '{RAG_EMBEDDING_MODEL}' is NOT reachable at {url}: {e}")
        log("[ERROR] RAG sync will fail — files will upload but never get embedded. Fix the embedding model before proceeding.")
        return False


# --- content-hash based sync skip ---
# To avoid re-uploading + re-embedding the entire KB on every deploy when
# nothing has changed, we compute a deterministic hash of all knowledge files
# (relative path + size + content hash) and persist it. If the hash matches
# the last sync, we skip the KB sync entirely. OIKB_FORCE_RESET=true bypasses
# this check and forces a full reset + re-upload.

SYNC_STATE_DIR = os.environ.get("SYNC_STATE_DIR", "/data/sync-state")
SYNC_STATE_FILE = "knowledge_sync_state.json"


def compute_knowledge_hash(knowledge_dir):
    """Compute a deterministic hash of all knowledge files.

    The hash is based on relative path + file size + SHA-256 of content, so
    any addition, deletion, or content change produces a different hash.
    Returns None if the directory doesn't exist or has no matching files.
    """
    knowledge_path = Path(knowledge_dir)
    if not knowledge_path.is_dir():
        return None
    files = collect_knowledge_files(knowledge_path)
    if not files:
        return None
    h = hashlib.sha256()
    for f in sorted(files):
        rel = str(f.relative_to(knowledge_path))
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(str(f.stat().st_size).encode("ascii"))
        h.update(b"\0")
        with open(f, "rb") as fh:
            h.update(hashlib.sha256(fh.read()).hexdigest().encode("ascii"))
        h.update(b"\n")
    return h.hexdigest()


def load_sync_state():
    """Load the last sync state from the state file. Returns dict or {}."""
    state_path = Path(SYNC_STATE_DIR) / SYNC_STATE_FILE
    if not state_path.is_file():
        return {}
    try:
        return json.loads(state_path.read_text(encoding="utf-8"))
    except Exception as e:
        log(f"[WARN] Could not read sync state {state_path}: {e}")
        return {}


def save_sync_state(state):
    """Persist the sync state so the next run can skip if nothing changed."""
    state_path = Path(SYNC_STATE_DIR) / SYNC_STATE_FILE
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except Exception as e:
        log(f"[WARN] Could not write sync state {state_path}: {e}")


def sync_oikb_knowledge(token):
    """Sync knowledge bases via oikb CLI or direct OpenWebUI API.

    When USE_DIRECT_SYNC=true (default), uses the direct API approach which
    uploads each file, waits for embedding to complete, then attaches to KB.
    This is slower but gives per-file error reporting and ensures embeddings
    are actually generated before attaching to the KB.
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

    # Make the KB public so all users (including 'free' group) can access it.
    # Without this, the KB is private to the admin and RAG returns [] for
    # non-admin users.
    ensure_kb_public(token, kb_id)

    # Test embedding model before syncing — if it's down, no point uploading.
    if not test_embedding(token):
        log("[ERROR] Aborting knowledge sync — embedding model is not reachable")
        return None

    # --- Content-hash skip: avoid re-uploading + re-embedding when nothing changed ---
    # OIKB_FORCE_RESET=true bypasses this and forces a full reset + re-upload.
    current_hash = compute_knowledge_hash(KNOWLEDGE_DIR)
    state = load_sync_state()
    last_hash = state.get("knowledge_hash", "")
    last_kb_id = state.get("kb_id", "")

    # Always clean the KB before deciding whether to upload. Dedup removes
    # duplicate copies accumulated by prior buggy syncs, and stale-removal
    # deletes KB files no longer present locally (e.g. PDFs excluded from
    # sync, deleted files). This runs every sync so the KB converges to a
    # clean state even when the content hash hasn't changed.
    if not OIKB_FORCE_RESET:
        removed = dedup_kb_files(token, kb_id)
        if removed:
            log(f"[OK] Pre-sync dedup removed {removed} duplicate file(s)")
        stale_removed = remove_stale_kb_files(token, kb_id)
        if stale_removed:
            log(f"[OK] Pre-sync stale-removal deleted {stale_removed} file(s) no longer in local knowledge/")

    if OIKB_FORCE_RESET:
        log("[INFO] OIKB_FORCE_RESET=true — forcing full KB reset + re-upload")
    elif current_hash and current_hash == last_hash and last_kb_id == kb_id:
        log(f"[OK] Knowledge content unchanged (hash={current_hash[:12]}…) — skipping upload")
        # KB was already cleaned above; no new files to upload.
        save_sync_state({"knowledge_hash": current_hash or "", "kb_id": kb_id})
        return True, [{"id": kb_id, "name": OIKB_KB_NAME}]
    else:
        log(f"[INFO] Knowledge content changed (hash {last_hash[:12] if last_hash else 'none'} → {current_hash[:12] if current_hash else 'none'}…) — syncing")

    # Optionally reset the KB before sync to force full re-upload + re-embedding.
    if OIKB_FORCE_RESET:
        log(f"[INFO] OIKB_FORCE_RESET=true — resetting KB {kb_id} before sync")
        reset_url = f"{OPENWEBUI_URL}/api/v1/knowledge/{kb_id}/reset"
        rs, rb = api_request(reset_url, "POST", token)
        if 200 <= rs < 300:
            log(f"[OK] KB {kb_id} reset — all files removed, will re-upload from scratch")
        else:
            log(f"[WARN] KB reset failed ({rs}): {rb} — continuing with diff sync")

    # Direct sync is the default — it's more robust than oikb because it waits
    # for embedding to complete and gives per-file error reporting.
    if USE_DIRECT_SYNC:
        log("[INFO] USE_DIRECT_SYNC=true — using direct OpenWebUI API sync")
        result = sync_knowledge_files_directly(token, kb_id)
        if result and result[0]:
            save_sync_state({"knowledge_hash": current_hash or "", "kb_id": kb_id})
        return result

    if not shutil.which("oikb"):
        log("[INFO] oikb not installed — falling back to direct OpenWebUI API sync")
        result = sync_knowledge_files_directly(token, kb_id)
        if result and result[0]:
            save_sync_state({"knowledge_hash": current_hash or "", "kb_id": kb_id})
        return result

    synced_kb_ids = [{"id": kb_id, "name": OIKB_KB_NAME}]

    # Build oikb config inline for this sync run
    # NOTE: oikb uses fnmatch (not pathlib glob) for filtering. fnmatch treats
    # `**` literally — `**/*.md` only matches paths with at least one `/`.
    # Root-level files like `soins_bebe_allaitement.md` would NOT match `**/*.md`.
    # So we include both `*.md` (root) and `**/*.md` (subdirs) for each type.
    cfg_lines = [
        "sources:",
        "  - name: m3llm-knowledge",
        f"    source: {KNOWLEDGE_DIR}",
        f"    kb-id: {kb_id}",
        "    filter:",
        '      include: ["*.md", "**/*.md", "*.txt", "**/*.txt", "*.csv", "**/*.csv", "*.json", "**/*.json"]',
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
            # Always print oikb output — even on success — for visibility into
            # how many files were added/modified/unmodified/skipped.
            if result.stdout.strip():
                for line in result.stdout.strip().splitlines():
                    print(f"  [oikb] {line}")
            if result.stderr.strip():
                for line in result.stderr.strip().splitlines():
                    print(f"  [oikb:err] {line}")
            if result.returncode == 0:
                print(f"[OK] oikb sync succeeded")
                # Post-sync verification: check KB file count
                verify_kb_file_count(token, kb_id)
                save_sync_state({"knowledge_hash": current_hash or "", "kb_id": kb_id})
                return True, synced_kb_ids
            else:
                log(f"[WARN] oikb failed (exit {result.returncode})")
                return None
        except subprocess.TimeoutExpired:
            log(f"[WARN] oikb sync timed out after {OIKB_SYNC_TIMEOUT}s")
            return None


def verify_kb_file_count(token, kb_id):
    """Verify that the KB has files after sync.

    Files are processed/embedded async by OpenWebUI after upload, so we
    retry a few times before concluding the KB is empty.
    """
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/{kb_id}"
    max_attempts = 6
    delay = 5
    for attempt in range(1, max_attempts + 1):
        status, body = api_request(url, "GET", token)
        if status != 200:
            log(f"[WARN] Could not verify KB file count (attempt {attempt}): {status} {body}")
            time.sleep(delay)
            continue
        files = []
        if isinstance(body, dict):
            files = body.get("files", [])
        elif isinstance(body, list) and body:
            files = body[0].get("files", []) if isinstance(body[0], dict) else []
        file_count = len(files) if isinstance(files, list) else 0
        if file_count > 0:
            print(f"[OK] KB {kb_id} has {file_count} file(s)")
            return
        # KB empty — wait and retry (async embedding may still be processing)
        if attempt < max_attempts:
            print(f"[INFO] KB has 0 files (attempt {attempt}/{max_attempts}) — waiting {delay}s for async processing...")
            time.sleep(delay)
    log(f"[WARN] KB {kb_id} has 0 files after {max_attempts} attempts — RAG will return empty results")


def ensure_oikb_kb(token, name):
    """Ensure a knowledge base exists (by name), returning its ID."""
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/"
    status, body = api_request(url, "GET", token)
    if status != 200:
        return None
    existing = {}
    items = []
    if isinstance(body, list):
        items = body
    elif isinstance(body, dict):
        items = body.get("items", body.get("data", []))
    for kb in items:
        existing[kb.get("name", "")] = kb.get("id", "")
    if name in existing:
        return existing[name]
    # Create a single KB for oikb to manage
    create_url = f"{OPENWEBUI_URL}/api/v1/knowledge/create"
    payload = {"name": name, "description": "Auto-managed by oikb"}
    status, body = api_request(create_url, "POST", token, payload)
    if 200 <= status < 300:
        kb_id = body.get("id", "")
        print(f"  CREATED knowledge: {name}")
        return kb_id
    print(f"  ERROR creating knowledge {name}: {status} {body}")
    return None


def ensure_kb_public(token, kb_id):
    """Make a knowledge base public so all users (including 'free' group) can access it.

    Without this, the KB is private to the admin who created it, and regular
    users get 'No knowledge bases found' when trying to query it via RAG.
    Uses the same /access/update endpoint pattern as tools and functions.
    """
    # Always call /access/update — access_control=None means private to
    # owner, NOT public.  The endpoint is idempotent: if a public grant
    # already exists it is simply overwritten with the same value.
    access_url = f"{OPENWEBUI_URL}/api/v1/knowledge/{kb_id}/access/update"
    payload = {
        "access_grants": [
            {"principal_type": "user", "principal_id": "*", "permission": "read"}
        ]
    }
    status, body = api_request(access_url, "POST", token, payload)
    if 200 <= status < 300:
        print(f"  PUBLIC   knowledge/{kb_id}")
        return True
    print(f"  ERROR   knowledge/{kb_id}: set public failed ({status}) {body}")
    return False


def ensure_model_public(token, model_id):
    """Make a workspace model public so ALL users (role=user) can access it.

    OpenWebUI v0.11 replaced the access_control field with the AccessGrants
    table: access_control=None means PRIVATE TO OWNER, not public. Without a
    public read grant, check_model_access() raises 'Model not found' for every
    role=user request — which breaks vision_router's rewrite to m3llm-vision
    (all user image chats fail with "Model not found").

    Uses the same /access/update endpoint pattern as ensure_kb_public and
    ensure_tool_access. The endpoint is idempotent: if a public grant already
    exists it is simply overwritten with the same value.
    """
    access_url = f"{OPENWEBUI_URL}/api/v1/models/model/access/update"
    payload = {
        "id": model_id,
        "access_grants": [
            {"principal_type": "user", "principal_id": "*", "permission": "read"}
        ],
    }
    status, body = api_request(access_url, "POST", token, payload)
    if 200 <= status < 300:
        log(f"  PUBLIC   model/{model_id}")
        return True
    print(f"  ERROR   model/{model_id}: set public failed ({status}) {body}")
    return False


def link_knowledge_to_model(token, kb_ids):
    """Link synced knowledge bases to the m3llm workspace model."""
    if not kb_ids:
        print("[SKIP] No knowledge bases to link")
        return True

    # Ensure workspace model exists (auto-create from base if needed)
    target = ensure_m3llm_workspace_model(token)
    if not target:
        print(f"[WARN] Model {M3LLM_MODEL_ID} not available and could not be created — cannot link knowledge bases")
        return False

    meta = target.get("meta") or {}
    current_kbs = meta.get("knowledge") or []
    # Build list of {id, name, type} objects
    desired = []
    for kb in kb_ids:
        desired.append({"id": kb["id"], "name": kb["name"], "type": "collection"})
    # Check if already matched
    current_ids = {k.get("id") for k in current_kbs if isinstance(k, dict)}
    desired_ids = {k["id"] for k in desired}
    if current_ids == desired_ids:
        print(f"[OK] Model {M3LLM_MODEL_ID} already linked to all synced knowledge bases")
        return True
    new_meta = dict(meta)
    new_meta["knowledge"] = desired
    update_payload = _full_model_payload(target, {"meta": new_meta})
    s, b = update_model(token, M3LLM_MODEL_ID, update_payload)
    if 200 <= s < 300:
        print(f"[OK] Linked {len(desired)} knowledge base(s) to model {M3LLM_MODEL_ID}")
        return True
    print(f"[WARN] Failed to link knowledge to {M3LLM_MODEL_ID}: {s} {b}")
    return False


def refresh_models_cache(token):
    """Refresh OpenWebUI's in-memory MODELS cache.

    OWUI's `POST /api/v1/models/model/update` (used by update_model(),
    sync_system_prompt(), sync_model_config(), and link_knowledge_to_model())
    only writes to the DB — it does NOT refresh `app.state.MODELS`. The chat
    completion path reads model dicts from that in-memory cache (refreshed only
    when empty), so stale cache means `model.info.meta.knowledge` is missing at
    request time. This makes OWUI's `get_builtin_tools()` register
    `list_knowledge_bases` (plural) instead of `list_knowledge` (singular),
    causing `Tool 'list_knowledge' not found` in the Sub Agent plugin.

    `GET /api/v1/models?refresh=true` triggers `get_all_models()` which
    repopulates `app.state.MODELS` from the DB. Call this after any model
    update so the next chat request sees fresh `meta.knowledge`.
    """
    url = f"{OPENWEBUI_URL}/api/v1/models?refresh=true"
    status, body = api_request(url, "GET", token)
    if 200 <= status < 300:
        if isinstance(body, list):
            count = len(body)
        elif isinstance(body, dict):
            count = len(body.get("data", body.get("items", [])))
        else:
            count = "?"
        print(f"[OK] Refreshed OpenWebUI in-memory MODELS cache ({count} model(s))")
        return True
    print(f"[WARN] Failed to refresh MODELS cache: {status} {body}")
    return False


def verify_knowledge_link(token, expected_kb_ids=None):
    """Verify that m3llm has knowledge bases linked after cache refresh.

    Reads the model from the refreshed cache and checks that meta.knowledge
    is present and non-empty. If it's missing, attempts a second refresh
    with a short delay to handle eventual consistency.

    Returns True if verified, False if knowledge link is missing/broken.
    """
    kb_ids_info = ""
    if expected_kb_ids:
        kb_ids_info = f" (expected: {[kb.get('id') for kb in expected_kb_ids]})"

    # Read model from cache (should be fresh after refresh_models_cache).
    # Use ensure_m3llm_workspace_model (not get_model_by_id) because m3llm
    # is a base model and /api/v1/models/list only returns workspace models.
    model = ensure_m3llm_workspace_model(token)
    if not model:
        print(f"[WARN] verify_knowledge_link: model {M3LLM_MODEL_ID} not found in cache")
        return False

    meta = model.get("meta") or {}
    knowledge = meta.get("knowledge") or []

    if knowledge:
        kb_ids = [k.get("id") for k in knowledge if isinstance(k, dict)]
        print(f"[OK] verify_knowledge_link: {M3LLM_MODEL_ID} has {len(knowledge)} KB(s) linked: {kb_ids}")
        return True

    # Knowledge missing — try a second refresh with delay (eventual consistency)
    print(f"[WARN] verify_knowledge_link: {M3LLM_MODEL_ID} has NO knowledge linked{kb_ids_info}")
    print("  Retrying refresh with 3s delay (eventual consistency)...")
    time.sleep(3)
    refresh_models_cache(token)
    time.sleep(2)

    model = ensure_m3llm_workspace_model(token)
    if model:
        meta = model.get("meta") or {}
        knowledge = meta.get("knowledge") or []
        if knowledge:
            kb_ids = [k.get("id") for k in knowledge if isinstance(k, dict)]
            print(f"[OK] verify_knowledge_link (retry): {M3LLM_MODEL_ID} now has {len(knowledge)} KB(s): {kb_ids}")
            return True

    print(f"[ERROR] verify_knowledge_link: {M3LLM_MODEL_ID} knowledge link is MISSING after retry")
    print(f"  This will cause 'Tool list_knowledge not found' in chat.")
    print(f"  Fix: re-run sync_plugins.py or call GET /api/v1/models?refresh=true")
    return False


RESTRICTED_GROUP_PERMISSIONS = {
    "chat": {
        "controls": False,
        "system_prompt": False,
        "params": False,
        "valves": False,
        "multiple_models": False,
        "temporary": False,
        "call": True,
    },
    "sharing": {
        "notes": True,
        "public_notes": True,
    },
}


def list_groups(token):
    url = f"{OPENWEBUI_URL}/api/v1/groups/"
    status, body = api_request(url, "GET", token)
    if status != 200:
        print(f"  ERROR listing groups: {status} {body}")
        return None
    groups = []
    if isinstance(body, list):
        groups = body
    elif isinstance(body, dict):
        groups = body.get("items", body.get("data", []))
    return {g.get("name", ""): g for g in groups}


def create_group(token, name, description="", permissions=None):
    url = f"{OPENWEBUI_URL}/api/v1/groups/create"
    payload = {"name": name, "description": description}
    if permissions:
        payload["permissions"] = permissions
    status, body = api_request(url, "POST", token, payload)
    if 200 <= status < 300:
        group_id = body.get("id", "")
        print(f"  CREATED group: {name} (id={group_id})")
        return group_id
    print(f"  ERROR creating group {name}: {status} {body}")
    return None


def update_group(token, group_id, name, permissions):
    url = f"{OPENWEBUI_URL}/api/v1/groups/id/{group_id}/update"
    payload = {
        "name": name,
        "description": f"Auto-synced group: {name}",
        "permissions": permissions,
    }
    status, body = api_request(url, "POST", token, payload)
    if 200 <= status < 300:
        print(f"  UPDATED group: {name} permissions")
        return True
    print(f"  ERROR updating group {name}: {status} {body}")
    return False


def ensure_group(token, name, existing_groups, permissions):
    if name in existing_groups:
        group = existing_groups[name]
        group_id = group.get("id", "")
        current_perms = group.get("permissions") or {}
        needs_update = False
        for section, keys in permissions.items():
            if section not in current_perms:
                needs_update = True
                break
            for k, v in keys.items():
                if current_perms.get(section, {}).get(k) != v:
                    needs_update = True
                    break
            if needs_update:
                break
        if needs_update:
            update_group(token, group_id, name, permissions)
        else:
            print(f"  OK      group: {name} permissions up to date")
        return group_id
    return create_group(
        token, name, description=f"Auto-synced group: {name}", permissions=permissions
    )


def set_config_if_unset(token, key, value):
    url = f"{OPENWEBUI_URL}/api/v1/configs"
    status, body = api_request(url, "GET", token)
    if status != 200:
        print(f"  ERROR reading config for {key}: {status}")
        return False
    current = body.get(key)
    if current is not None and str(current) not in ("", "None"):
        print(f"  SKIP    config {key} already set ({current})")
        return True
    status2, body2 = api_request(url, "POST", token, {key: value})
    if 200 <= status2 < 300:
        print(f"  SET     config {key} = {value}")
        return True
    print(f"  ERROR setting config {key}: {status2} {body2}")
    return False


def _force_admin_config(token, updates):
    url = f"{OPENWEBUI_URL}/api/v1/auths/admin/config"
    status, body = api_request(url, "GET", token)
    if status != 200:
        print(f"  ERROR reading admin config: {status}")
        return
    payload = dict(body)
    changes = []
    for key, value in updates.items():
        if payload.get(key) != value:
            payload[key] = value
            changes.append(key)
    if not changes:
        for key in updates:
            print(f"  OK      admin config {key} already set to {updates[key]}")
        return
    status2, body2 = api_request(url, "POST", token, payload)
    if 200 <= status2 < 300:
        for key in updates:
            print(f"  SET     admin config {key} = {updates[key]}")
    else:
        for key in updates:
            print(f"  ERROR setting admin config {key}: {status2} {body2}")


def set_admin_config_if_unset(token, updates):
    url = f"{OPENWEBUI_URL}/api/v1/auths/admin/config"
    status, body = api_request(url, "GET", token)
    if status != 200:
        print(f"  ERROR reading admin config: {status}")
        return {}
    results = {}
    needs_update = False
    for key, value in updates.items():
        current = body.get(key)
        if current is not None and str(current) not in ("", "None"):
            print(f"  SKIP    admin config {key} already set ({current})")
            results[key] = False
        else:
            needs_update = True
            results[key] = True
    if not needs_update:
        return results
    payload = dict(body)
    for key, value in updates.items():
        if results.get(key, False):
            payload[key] = value
    status2, body2 = api_request(url, "POST", token, payload)
    if 200 <= status2 < 300:
        for key in updates:
            if results.get(key, False):
                print(f"  SET     admin config {key} = {updates[key]}")
        return results
    for key in updates:
        if results.get(key, False):
            print(f"  ERROR setting admin config {key}: {status2} {body2}")
    return results


def sync_default_user_permissions(token):
    """Push default user permissions via /api/v1/users/default/permissions.

    The payload mirrors the Admin Panel → Settings → Users → Default Permissions
    form. Sharing toggles are env-var driven (ENABLE_PUBLIC_CHAT_SHARING,
    ENABLE_PUBLIC_CALENDAR_SHARING, ALLOW_SHARING_WITH_USERS) so they can be
    flipped without code edits. The rest of the permission matrix is kept in
    sync with the m3llm policy defined here.
    """
    url = f"{OPENWEBUI_URL}/api/v1/users/default/permissions"
    payload = {
        "workspace": {
            "models": False, "knowledge": False, "prompts": False,
            "tools": False, "skills": False,
            "models_import": False, "models_export": False,
            "prompts_import": False, "prompts_export": False,
            "tools_import": False, "tools_export": False,
            "skills_import": False, "skills_export": False,
        },
        "sharing": {
            "models": False, "public_models": False,
            "knowledge": False, "public_knowledge": False,
            "prompts": False, "public_prompts": False,
            "tools": False, "public_tools": False,
            "skills": False, "public_skills": False,
            "notes": True, "public_notes": True,
            "folders": False,
            "public_chats": ENABLE_PUBLIC_CHAT_SHARING,
            "public_calendars": ENABLE_PUBLIC_CALENDAR_SHARING,
        },
        "access_grants": {"allow_users": ALLOW_SHARING_WITH_USERS},
        "chat": {
            "controls": False, "valves": False, "system_prompt": False,
            "params": False, "file_upload": True, "web_upload": True,
            "delete": True, "delete_message": True,
            "continue_response": True, "regenerate_response": True,
            "rate_response": True, "edit": True, "share": True,
            "export": True, "import": True, "stt": True, "tts": True,
            "call": True, "multiple_models": False, "temporary": False,
            "temporary_enforced": False,
        },
        "features": {
            "api_keys": False, "notes": True, "channels": True, "folders": True,
            "direct_tool_servers": False, "web_search": True,
            "image_generation": True, "code_interpreter": False,
            "memories": True, "automations": False, "calendar": True,
            "webhooks": False,
        },
        "settings": {"interface": True},
    }
    status, body = api_request(url, "POST", token, payload)
    if 200 <= status < 300:
        log(f"[OK] default user permissions pushed "
            f"(public_chats={ENABLE_PUBLIC_CHAT_SHARING}, "
            f"public_calendars={ENABLE_PUBLIC_CALENDAR_SHARING}, "
            f"allow_users={ALLOW_SHARING_WITH_USERS})")
        return True
    log(f"[ERROR] default user permissions: {status} {body}")
    return False


def sync_groups_and_config(token):
    log("\n--- Groups & Config ---")
    errors = 0

    existing_groups = list_groups(token)
    if existing_groups is None:
        log("[ERROR] Could not list groups")
        return False

    free_id = ensure_group(token, "free", existing_groups, RESTRICTED_GROUP_PERMISSIONS)
    if not free_id:
        errors += 1

    prestige_id = ensure_group(
        token, "Prestige", existing_groups, RESTRICTED_GROUP_PERMISSIONS
    )
    if not prestige_id:
        errors += 1

    admin_updates = {}
    if free_id:
        admin_updates["DEFAULT_GROUP_ID"] = free_id

    admin_email = os.environ.get("ADMIN_EMAIL", "")
    if admin_email:
        admin_updates["ADMIN_EMAIL"] = admin_email

    if admin_updates:
        set_admin_config_if_unset(token, admin_updates)

    # Force ENABLE_SIGNUP = True (OpenWebUI sets it to False after first admin signup)
    _force_admin_config(token, {"ENABLE_SIGNUP": True})

    # Community sharing (community.openwebui.com) — disabled by default via env var.
    _force_admin_config(token, {"ENABLE_COMMUNITY_SHARING": ENABLE_COMMUNITY_SHARING})

    # Default user permissions (sharing toggles env-var driven).
    sync_default_user_permissions(token)

    return errors == 0


# Absolute HTTPS URL — OpenWebUI v0.10.2's profile_image_url validator
# (open_webui.utils.validate.validate_profile_image_url) only accepts three
# exact relative paths (/user.png, /favicon.png, /static/favicon.png), HTTP(S)
# URLs with a hostname, or data:image URIs. A relative /static/assets/... path
# is rejected → the validator silently returns None → the avatar falls back to
# /static/favicon.png (the coffee cup). Using the absolute URL works because:
#   1. The validator accepts HTTP(S) URLs with a hostname.
#   2. The /model/profile/image endpoint 302-redirects to it when
#      ENABLE_PROFILE_IMAGE_URL_FORWARDING is true (set in .env.example; upstream
#      default is True but .env.example previously overrode it to false).
# The image is deployed at https://m3llm.cafe/static/m3llm-chechia.png.
M3LLM_ICON_PATH = "https://m3llm.cafe/static/m3llm-chechia.png"

M3LLM_REQUIRED_CAPABILITIES = {
    "vision": True,
    "image_generation": True,
    "web_search": True,
}

M3LLM_REQUIRED_DEFAULT_FEATURES = ["web_search", "image_generation"]

M3LLM_REQUIRED_TOOL_IDS = [
    "tunisian_news",
    "football_tunisia",
    "gardener",
    "scisearch",
    "chitranj",
    "tunisian_islamic_tools",
    "tunisian_ads",
    "career_tunisia",
    "weather",
    "openstreetmap",
    "visuals_core",
    "openui",
    "sub_agent",
    "flashcards",
    "tunisian_devoirs",
    "json2docx",
    "docx2pdf",
    "illustration",
    "diagrams",
]

M3LLM_REQUIRED_FILTER_IDS = [
    "vision_router",
    "tunisian_holiday_filter",
    "msa_tunisien_filter",
    "error_handler",
    "memory_filter",
]

M3LLM_REQUIRED_SKILL_IDS = [
    "conte-tunisien",
    "echecs",
    "jardinage",
    "sciences",
    "football",
    "sante",
    "cuisine",
    "petites-annonces",
    "code",
    "emploi",
    "pedagogue",
    "illustration",
    "demarches-tunisie",
]

# Auxiliary models that exist in LiteLLM but need a DB row in OpenWebUI to be
# discoverable after filter rewrites (e.g. vision_router rewrites body["model"]
# to "m3llm-vision"; if that model has no DB row with is_active=True, OWUI's
# model registry omits it and chat.py:196 raises "Model not found").
M3LLM_AUXILIARY_MODELS = ["m3llm-vision", "m3llm-reasoning"]


def sync_model_config(token):
    target_model_id = M3LLM_MODEL_ID

    # Ensure workspace model exists (auto-create from base if needed)
    target = ensure_m3llm_workspace_model(token)
    if not target:
        log(f"[ERROR] Model '{target_model_id}' not available and could not be created — skipping config sync")
        return False
    
    is_public = target.get("access_control") is None
    is_active = target.get("is_active", False)
    meta = target.get("meta") or {}
    has_icon = meta.get("profile_image_url") == M3LLM_ICON_PATH
    capabilities = meta.get("capabilities") or {}
    needs_capability_fix = any(
        capabilities.get(k) != v for k, v in M3LLM_REQUIRED_CAPABILITIES.items()
    )
    current_default_features = meta.get("defaultFeatureIds") or []
    needs_feature_fix = sorted(current_default_features) != sorted(
        M3LLM_REQUIRED_DEFAULT_FEATURES
    )
    current_tool_ids = meta.get("toolIds") or []
    needs_tool_fix = sorted(current_tool_ids) != sorted(M3LLM_REQUIRED_TOOL_IDS)
    current_filter_ids = meta.get("defaultFilterIds") or []
    needs_filter_fix = sorted(current_filter_ids) != sorted(M3LLM_REQUIRED_FILTER_IDS)
    current_skill_ids = meta.get("skillIds") or []
    needs_skill_fix = sorted(current_skill_ids) != sorted(M3LLM_REQUIRED_SKILL_IDS)
    needs_active = not is_active
    if (is_public and has_icon and not needs_capability_fix
            and not needs_feature_fix and not needs_tool_fix
            and not needs_filter_fix and not needs_skill_fix and not needs_active):
        log(f"[OK] Model '{target_model_id}' config already up-to-date")
        return True

    # Preserve existing config — only modify fields we manage
    payload = _full_model_payload(target)
    payload["meta"] = meta
    if not is_public:
        payload["access_control"] = None
    if needs_active:
        payload["is_active"] = True
    if not has_icon or needs_capability_fix or needs_feature_fix or needs_tool_fix or needs_filter_fix or needs_skill_fix:
        meta["profile_image_url"] = M3LLM_ICON_PATH
        meta["capabilities"] = {**capabilities, **M3LLM_REQUIRED_CAPABILITIES}
        # Merge instead of overwrite — preserve manually assigned default features
        if M3LLM_REQUIRED_DEFAULT_FEATURES or current_default_features:
            merged_features = list(dict.fromkeys(current_default_features + M3LLM_REQUIRED_DEFAULT_FEATURES))
            meta["defaultFeatureIds"] = merged_features
        else:
            meta["defaultFeatureIds"] = current_default_features
        meta["toolIds"] = M3LLM_REQUIRED_TOOL_IDS
        meta["defaultFilterIds"] = M3LLM_REQUIRED_FILTER_IDS
        meta["skillIds"] = M3LLM_REQUIRED_SKILL_IDS
        payload["meta"] = meta
    
    status2, body2 = update_model(token, target_model_id, payload)
    if 200 <= status2 < 300:
        changes = []
        if not is_public:
            changes.append("public")
        if not has_icon:
            changes.append("icon")
        if needs_capability_fix:
            changes.append("capabilities")
        if needs_feature_fix:
            changes.append("defaultFeatures")
        if needs_tool_fix:
            changes.append("toolIds")
        if needs_filter_fix:
            changes.append("defaultFilterIds")
        if needs_skill_fix:
            changes.append("skillIds")
        if needs_active:
            changes.append("is_active")
        log(f"[OK] Model '{target_model_id}' updated: {', '.join(changes)}")
        return True
    if status2 == 401:
        model_info = target.get("info") or {}
        create_payload = {
            "id": target["id"],
            "name": target.get("name", target_model_id),
            "meta": payload["meta"],
            "params": model_info.get("params", {}),
        }
        create_url = f"{OPENWEBUI_URL}/api/v1/models/create"
        s3, b3 = api_request(create_url, "POST", token, create_payload)
        if 200 <= s3 < 300:
            log(f"[OK] Model '{target_model_id}' created + config synced")
            return True
        log(f"[ERROR] Failed to create model '{target_model_id}' entry: {s3} {b3}")
        return False
    if status2 == 405:
        log(f"[WARN] Model update endpoint not available (405) — skipping config update for '{target_model_id}'")
        return True
    log(f"[ERROR] Failed to update model '{target_model_id}': {status2} {body2}")
    return False


def sync_auxiliary_model(token, model_id):
    """Ensure an auxiliary model (m3llm-vision, m3llm-reasoning) has a DB row
    with is_active=True and the same filters/tools/skills/capabilities as m3llm.

    These models are discovered from LiteLLM but have no OpenWebUI DB row, so
    they are absent from request.app.state.MODELS (is_active=None is falsy at
    utils/models.py:163). When a filter (e.g. vision_router) rewrites
    body["model"] to one of them, chat.py:196 raises "Model not found".

    We use m3llm's base model as a template (same meta, params, filters, tools,
    skills) and create a DB row for the auxiliary model with is_active=True.
    The model must already exist as a LiteLLM-discovered proxy (returned by
    /api/v1/models) — we just ensure it has a DB row with is_active=True.

    Uses get_base_models (which queries /api/v1/models/base and works) rather
    than get_model_by_id_with_retry (which queries /api/v1/models/list —
    workspace models only — and returns None for LiteLLM-discovered proxies).

    ALSO ensures the model is PUBLIC via /access/update (see ensure_model_public):
    without a public read grant, OpenWebUI v0.11's check_model_access() raises
    "Model not found" for every role=user request routed to this model.
    """
    base_models = get_base_models(token)
    if base_models is None:
        log(f"[ERROR] Failed to list base models — skipping auxiliary model '{model_id}'")
        return False

    # ALWAYS ensure public access FIRST (idempotent). Runs before the
    # early-return below so grants are re-asserted even when the config is
    # already up-to-date. A private auxiliary model breaks ALL user image
    # chats (vision_router rewrite → check_model_access → "Model not found").
    if not ensure_model_public(token, model_id):
        log(f"[ERROR] Auxiliary model '{model_id}' could not be made public — user chats would fail")
        return False

    # Find m3llm as the template (it has the full config we want to copy).
    m3llm_template = None
    for bm in base_models:
        if isinstance(bm, dict) and bm.get("id") == M3LLM_MODEL_ID:
            m3llm_template = bm
            break
    if not m3llm_template:
        log(f"[WARN] m3llm base model not found — cannot template auxiliary model '{model_id}'")
        return False

    # Check if the auxiliary model already has a DB row.
    existing = None
    for bm in base_models:
        if isinstance(bm, dict) and bm.get("id") == model_id:
            existing = bm
            break

    # Determine if config needs updating.
    meta = (existing or m3llm_template).get("meta") or {}
    capabilities = meta.get("capabilities") or {}
    needs_capability_fix = any(
        capabilities.get(k) != v for k, v in M3LLM_REQUIRED_CAPABILITIES.items()
    )
    current_tool_ids = meta.get("toolIds") or []
    needs_tool_fix = sorted(current_tool_ids) != sorted(M3LLM_REQUIRED_TOOL_IDS)
    current_filter_ids = meta.get("defaultFilterIds") or []
    needs_filter_fix = sorted(current_filter_ids) != sorted(M3LLM_REQUIRED_FILTER_IDS)
    current_skill_ids = meta.get("skillIds") or []
    needs_skill_fix = sorted(current_skill_ids) != sorted(M3LLM_REQUIRED_SKILL_IDS)
    is_active = (existing or {}).get("is_active", False)
    needs_active = not is_active

    if existing and (not needs_active and not needs_capability_fix and not needs_tool_fix
            and not needs_filter_fix and not needs_skill_fix):
        log(f"[OK] Auxiliary model '{model_id}' config already up-to-date")
        return True

    # Build the meta from m3llm's template config.
    new_meta = (m3llm_template.get("meta") or {}).copy()
    new_meta["capabilities"] = {**capabilities, **M3LLM_REQUIRED_CAPABILITIES}
    new_meta["profile_image_url"] = M3LLM_ICON_PATH
    new_meta["toolIds"] = M3LLM_REQUIRED_TOOL_IDS
    new_meta["defaultFilterIds"] = M3LLM_REQUIRED_FILTER_IDS
    new_meta["skillIds"] = M3LLM_REQUIRED_SKILL_IDS

    if existing:
        # Update the existing DB row.
        payload = _full_model_payload(existing)
        payload["meta"] = new_meta
        payload["is_active"] = True
        # NOTE: access_control=None means PRIVATE TO OWNER in OpenWebUI v0.11
        # (AccessGrants system) — it does NOT make the model public. Public
        # access is granted unconditionally via ensure_model_public() at the
        # top of this function.

        status, body = update_model(token, model_id, payload)
        if 200 <= status < 300:
            changes = []
            if needs_active:
                changes.append("is_active")
            if needs_capability_fix:
                changes.append("capabilities")
            if needs_tool_fix:
                changes.append("toolIds")
            if needs_filter_fix:
                changes.append("defaultFilterIds")
            if needs_skill_fix:
                changes.append("skillIds")
            log(f"[OK] Auxiliary model '{model_id}' updated: {', '.join(changes)}")
            return True
        if status == 405:
            log(f"[WARN] Model update endpoint not available (405) — skipping '{model_id}'")
            return True
        log(f"[ERROR] Failed to update auxiliary model '{model_id}': {status} {body}")
        return False

    # No DB row exists — create one via /api/v1/models/create.
    # Use base_model_id=None (base model pattern, same as m3llm) so OpenWebUI
    # merges this DB row with the LiteLLM-discovered proxy of the same id.
    create_payload = {
        "id": model_id,
        "name": model_id,
        "base_model_id": None,
        "meta": new_meta,
        "params": _model_params(m3llm_template),
        "is_active": True,
    }
    status, body = create_model(token, create_payload)
    if 200 <= status < 300:
        log(f"[OK] Auxiliary model '{model_id}' created with full config (is_active=True)")
        return True
    # If base_model_id=None is rejected, try base_model_id=model_id (workspace
    # model proxying to the LiteLLM-discovered model of the same id).
    if status in (400, 404, 422):
        log(f"[INFO] create with base_model_id=None returned {status} — retrying as workspace proxy")
        create_payload["base_model_id"] = model_id
        status, body = create_model(token, create_payload)
        if 200 <= status < 300:
            log(f"[OK] Auxiliary model '{model_id}' created as workspace proxy with full config")
            return True
    log(f"[ERROR] Failed to create auxiliary model '{model_id}': {status} {body}")
    return False


def ensure_model_icon(token):
    """Unconditionally set the m3llm model avatar to the chechia and verify it persisted.

    This runs as the LAST model-mutating step in main(), after sync_model_config
    and all other updates. It exists because profile_image_url has historically
    been flaky to persist — OpenWebUI's /api/v1/models/list strips it, and some
    update paths can silently reset it to the default (favicon/coffee cup).

    Unlike sync_model_config which early-returns when has_icon=True, this
    function ALWAYS writes profile_image_url and then re-fetches the model to
    confirm the DB actually kept it. If the verification fails, it logs a clear
    error so the next sync run's output shows the problem.
    """
    target = ensure_m3llm_workspace_model(token)
    if not target:
        log(f"[ERROR] ensure_model_icon: model '{M3LLM_MODEL_ID}' not found")
        return False

    meta = target.get("meta") or {}
    current = meta.get("profile_image_url")
    if current == M3LLM_ICON_PATH:
        log(f"[OK] Model icon already set to {M3LLM_ICON_PATH}")
        return True

    log(f"[INFO] Model icon is '{current}' (expected '{M3LLM_ICON_PATH}') — fixing")

    payload = _full_model_payload(target)
    new_meta = {**meta, "profile_image_url": M3LLM_ICON_PATH}
    payload["meta"] = new_meta

    status, body = update_model(token, M3LLM_MODEL_ID, payload)
    if not (200 <= status < 300):
        log(f"[ERROR] ensure_model_icon: update failed ({status}) {body}")
        return False

    # Re-fetch from /base (which does NOT strip profile_image_url) to verify
    verified = ensure_m3llm_workspace_model(token)
    if not verified:
        log(f"[WARN] ensure_model_icon: could not re-fetch model to verify")
        return True

    verified_meta = verified.get("meta") or {}
    verified_icon = verified_meta.get("profile_image_url")
    if verified_icon == M3LLM_ICON_PATH:
        log(f"[OK] Model icon verified: {M3LLM_ICON_PATH}")
        return True

    log(f"[ERROR] ensure_model_icon: verification failed — DB still has '{verified_icon}' after update (status {status})")
    return False


def log(msg):
    print(msg, flush=True)


def sync_prompt_suggestions(token):
    suggestions_path = Path(CONFIG_DIR) / "prompt-suggestions.json"
    if not suggestions_path.is_file():
        log("[SKIP] No prompt-suggestions.json found in config dir")
        return True
    try:
        suggestions = json.loads(suggestions_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        log(f"[ERROR] Failed to read prompt-suggestions.json: {e}")
        return False
    if not isinstance(suggestions, list):
        log("[ERROR] prompt-suggestions.json must be a JSON array")
        return False
    url = f"{OPENWEBUI_URL}/api/v1/configs/suggestions"
    payload = {"suggestions": suggestions}
    status, body = api_request(url, "POST", token, payload)
    if 200 <= status < 300:
        log(f"[OK] Synced {len(suggestions)} prompt suggestions")
        return True
    log(f"[ERROR] Failed to sync prompt suggestions: {status} {body}")
    return False



def sync_workspace_prompts(token):
    """Sync workspace prompts from config/prompts/*.md to OpenWebUI."""
    prompts_dir = Path(CONFIG_DIR) / "prompts"
    if not prompts_dir.is_dir():
        log("[SKIP] No prompts directory found")
        return True
    prompt_files = sorted(
        f for f in prompts_dir.iterdir()
        if f.is_file() and f.suffix.lower() == ".md" and f.name != "README.md"
    )
    if not prompt_files:
        log("[SKIP] No prompt markdown files found in prompts directory")
        return True

    # Fetch existing prompts
    list_url = f"{OPENWEBUI_URL}/api/v1/prompts/"
    list_status, list_body = api_request(list_url, "GET", token)
    existing_prompts = {}
    if list_status == 200 and isinstance(list_body, list):
        for p in list_body:
            cmd = p.get("command", "")
            if cmd:
                existing_prompts[cmd] = p
    elif list_status == 200 and isinstance(list_body, dict):
        items = list_body.get("items", list_body.get("prompts", []))
        for p in items:
            cmd = p.get("command", "")
            if cmd:
                existing_prompts[cmd] = p

    errors = 0
    for pf in prompt_files:
        try:
            content = pf.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            log(f"  ERROR   {pf.name}: {e}")
            errors += 1
            continue

        # Parse YAML frontmatter
        if not content.startswith("---"):
            log(f"  ERROR   {pf.name}: missing YAML frontmatter")
            errors += 1
            continue
        parts = content.split("---", 2)
        if len(parts) < 3:
            log(f"  ERROR   {pf.name}: invalid frontmatter format")
            errors += 1
            continue
        frontmatter = parts[1].strip()
        body = parts[2].strip()

        fm = {}
        for line in frontmatter.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ":" not in line:
                continue
            key, _, value = line.partition(":")
            key = key.strip()
            value = value.strip()
            if not key:
                continue
            # Handle null literal
            if value.lower() == "null":
                fm[key] = None
            else:
                fm[key] = value

        command = fm.get("command", "")
        title = fm.get("title", "")
        name = fm.get("name", title)  # OpenWebUI requires 'name'; default to title
        access_control = fm.get("access_control")

        if not command:
            log(f"  ERROR   {pf.name}: missing 'command' in frontmatter")
            errors += 1
            continue

        payload = {
            "command": command,
            "name": name,
            "content": body,
            "access_control": access_control,
        }

        if command in existing_prompts:
            prompt_id = existing_prompts[command].get("id", existing_prompts[command].get("_id"))
            if not prompt_id:
                log(f"  ERROR   {pf.name}: existing prompt has no id")
                errors += 1
                continue
            update_url = f"{OPENWEBUI_URL}/api/v1/prompts/id/{prompt_id}/update"
            status, resp = api_request(update_url, "POST", token, payload)
            if 200 <= status < 300:
                log(f"  UPDATED prompt /{command}")
            else:
                log(f"  ERROR   {pf.name}: update failed ({status}) {resp}")
                errors += 1
        else:
            create_url = f"{OPENWEBUI_URL}/api/v1/prompts/create"
            status, resp = api_request(create_url, "POST", token, payload)
            if 200 <= status < 300:
                log(f"  CREATED prompt /{command}")
            else:
                log(f"  ERROR   {pf.name}: create failed ({status}) {resp}")
                errors += 1

    log(f"[OK] Synced {len(prompt_files) - errors}/{len(prompt_files)} workspace prompts")
    return errors == 0


def sync_skills(token):
    """Sync skills from /plugins/skills/*.md to OpenWebUI."""
    skills_path = Path(SKILLS_DIR)
    if not skills_path.is_dir():
        log("[SKIP] No skills directory found")
        return True
    skill_files = sorted(
        f for f in skills_path.iterdir()
        if f.is_file() and f.suffix.lower() == ".md"
    )
    if not skill_files:
        log("[SKIP] No skill markdown files found in skills directory")
        return True
    errors = 0
    for sf in skill_files:
        try:
            content = sf.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            log(f"  ERROR   {sf.name}: {e}")
            errors += 1
            continue
        # Parse YAML frontmatter
        if not content.startswith("---"):
            log(f"  ERROR   {sf.name}: missing YAML frontmatter")
            errors += 1
            continue
        parts = content.split("---", 2)
        if len(parts) < 3:
            log(f"  ERROR   {sf.name}: invalid frontmatter format")
            errors += 1
            continue
        frontmatter = parts[1].strip()
        body = parts[2].strip()
        fm = {}
        for line in frontmatter.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ":" not in line:
                continue
            key, _, value = line.partition(":")
            key = key.strip()
            value = value.strip()
            if key:
                fm[key] = value
        skill_name = fm.get("name", "")
        skill_description = fm.get("description", "")
        if not skill_name:
            log(f"  ERROR   {sf.name}: missing 'name' in frontmatter")
            errors += 1
            continue
        # ID: lowercase with hyphens
        skill_id = re.sub(r"\s+", "-", skill_name.lower().strip())
        payload = {
            "id": skill_id,
            "name": skill_name,
            "description": skill_description,
            "content": body,
            "is_active": True,
            "meta": {"tags": []},
            "access_grants": [],
        }
        create_url = f"{OPENWEBUI_URL}/api/v1/skills/create"
        status, body = api_request(create_url, "POST", token, payload)
        skill_created_or_updated = False
        if 200 <= status < 300:
            log(f"  CREATED skill {skill_id}")
            skill_created_or_updated = True
        elif status == 400:
            detail = ""
            if isinstance(body, dict):
                detail = str(body.get("detail", ""))
            if "already" in detail.lower() or "id_taken" in detail.lower():
                # Get existing skill ID
                list_url = f"{OPENWEBUI_URL}/api/v1/skills/list?page=1"
                ls, lb = api_request(list_url, "GET", token)
                skill_id_found = ""
                if ls == 200 and isinstance(lb, dict):
                    items = lb.get("items", [])
                    for s in items:
                        if s.get("id") == skill_id:
                            skill_id_found = s.get("id", "")
                            break
                if skill_id_found:
                    update_url = f"{OPENWEBUI_URL}/api/v1/skills/id/{skill_id_found}/update"
                    status2, body2 = api_request(update_url, "POST", token, payload)
                    if 200 <= status2 < 300:
                        log(f"  UPDATED skill {skill_id}")
                        skill_created_or_updated = True
                    else:
                        log(f"  ERROR   {sf.name}: update failed ({status2}) {body2}")
                        errors += 1
                        continue
                else:
                    log(f"  ERROR   {sf.name}: skill exists but could not find ID to update")
                    errors += 1
                    continue
            else:
                log(f"  ERROR   {sf.name}: create failed ({status}) {body}")
                errors += 1
                continue
        else:
            log(f"  ERROR   {sf.name}: create failed ({status}) {body}")
            errors += 1
            continue

        # Rendre le skill public
        if skill_created_or_updated:
            public_url = f"{OPENWEBUI_URL}/api/v1/skills/id/{skill_id}/access/update"
            public_payload = {
                "access_grants": [
                    {"principal_type": "user", "principal_id": "*", "permission": "read"}
                ]
            }
            ps, pb = api_request(public_url, "POST", token, public_payload)
            if 200 <= ps < 300:
                log(f"  PUBLIC skill {skill_id}")
            else:
                log(f"  WARN   {sf.name}: could not make public ({ps}) {pb}")

    log(f"[OK] Synced {len(skill_files) - errors}/{len(skill_files)} skills")
    return errors == 0


def _make_plugin_public(token, plugin_id, endpoint):
    """Rend un plugin public via l'endpoint /access/update."""
    url = f"{OPENWEBUI_URL}/api/v1/{endpoint}/id/{plugin_id}/access/update"
    payload = {
        "access_grants": [
            {"principal_type": "user", "principal_id": "*", "permission": "read"}
        ]
    }
    status, body = api_request(url, "POST", token, payload)
    return 200 <= status < 300, status, body


def ensure_tool_access(token, plugin_id, category):
    if category != "tools":
        return True
    # Always call /access/update — access_control=None means private to
    # owner, NOT public (same fix as ensure_kb_public).
    ok, status2, body2 = _make_plugin_public(token, plugin_id, "tools")
    if ok:
        print(f"  PUBLIC   {category}/{plugin_id}")
        return True
    print(f"  ERROR   {category}/{plugin_id}: set public failed ({status2}) {body2}")
    return False


def ensure_function_active_and_global(token, plugin_id, category):
    if category != "functions":
        return True
    get_url = f"{OPENWEBUI_URL}/api/v1/functions/id/{plugin_id}"
    status, body = api_request(get_url, "GET", token)
    if status != 200:
        print(f"  WARN    {category}/{plugin_id}: could not fetch state ({status})")
        return False
    is_active = body.get("is_active", False)
    is_global = body.get("is_global", False)
    ok = True
    if not is_active:
        toggle_url = f"{OPENWEBUI_URL}/api/v1/functions/id/{plugin_id}/toggle"
        s, b = api_request(toggle_url, "POST", token)
        if 200 <= s < 300:
            print(f"  ACTIVATED {category}/{plugin_id}")
        else:
            print(f"  ERROR   {category}/{plugin_id}: activate failed ({s}) {b}")
            ok = False
    if not is_global:
        global_url = f"{OPENWEBUI_URL}/api/v1/functions/id/{plugin_id}/toggle/global"
        s, b = api_request(global_url, "POST", token)
        if 200 <= s < 300:
            print(f"  GLOBAL   {category}/{plugin_id}")
        else:
            print(f"  ERROR   {category}/{plugin_id}: set global failed ({s}) {b}")
            ok = False
    # Functions don't have /access/update endpoint (405) — is_global is the only
    # access control mechanism for functions in OpenWebUI. The toggle/global call
    # above already makes them available to all users.
    if is_active and is_global:
        print(f"  OK      {category}/{plugin_id} already active+global")
    return ok


def assign_filters_to_models(token, function_ids):
    url = f"{OPENWEBUI_URL}/api/v1/models/list?page=1"
    status, body = api_request(url, "GET", token)
    if status != 200:
        print(f"  ERROR fetching workspace models: {status}")
        return False

    items = body.get("items", []) if isinstance(body, dict) else []

    ok = True
    for model in items:
        model_id = model.get("id", "")
        if not model_id:
            continue

        meta = model.get("meta") or {}
        current_filter_ids = meta.get("filterIds") or []
        missing = [fid for fid in function_ids if fid not in current_filter_ids]
        if not missing:
            print(f"  OK      model/{model_id}: all filters already assigned")
            continue

        new_filter_ids = current_filter_ids + missing
        payload = _full_model_payload(model, {"meta": {**meta, "filterIds": new_filter_ids}})
        update_url = f"{OPENWEBUI_URL}/api/v1/models/model/update"
        s, b = api_request(update_url, "POST", token, payload)
        if 200 <= s < 300:
            print(f"  ASSIGNED model/{model_id}: filters={missing}")
        else:
            print(f"  ERROR   model/{model_id}: filter assignment failed ({s}) {b}")
            ok = False

    return ok


def main():
    if not ADMIN_EMAIL or not ADMIN_PASSWORD:
        log("ERROR: WEBUI_ADMIN_EMAIL and WEBUI_ADMIN_PASSWORD must be set")
        sys.exit(1)
    log(f"Waiting for OpenWebUI at {OPENWEBUI_URL} ...")
    if not wait_for_openwebui():
        log("ERROR: OpenWebUI not reachable after retries")
        sys.exit(1)
    log("OpenWebUI is reachable")
    log("Authenticating ...")
    try:
        token = authenticate()
    except Exception as e:
        log(f"ERROR: Authentication failed: {e}")
        sys.exit(1)
    if not token:
        log("ERROR: No token received")
        sys.exit(1)
    log("Authenticated successfully")
    log("Verifying OpenWebUI API health...")
    health_workspace = list_models(token)
    health_base = get_base_models(token)
    if health_workspace is None and health_base is None:
        log("ERROR: Core OpenWebUI API is broken — both list_models() and get_base_models() failed")
        sys.exit(1)
    workspace_count = len(health_workspace) if health_workspace else 0
    base_count = len(health_base) if health_base else 0
    log(f"OpenWebUI API healthy ({base_count} base model(s), {workspace_count} workspace model(s))")
    errors = 0
    if not sync_groups_and_config(token):
        errors += 1

    log("\n--- RAG Config ---")
    if not sync_rag_config(token):
        errors += 1

    log(f"Discovering plugins in {PLUGINS_DIR} ...")
    plugins = discover_plugins(PLUGINS_DIR)
    log(f"Found {len(plugins)} plugins")
    function_ids = []
    for plugin in plugins:
        if not upsert_plugin(token, plugin, plugin["category"]):
            errors += 1
            continue
        if not ensure_function_active_and_global(token, plugin["id"], plugin["category"]):
            errors += 1
        if not ensure_tool_access(token, plugin["id"], plugin["category"]):
            errors += 1
        if plugin["category"] == "functions":
            function_ids.append(plugin["id"])

    if function_ids:
        log("\n--- Filter-to-Model Assignment ---")
        if not assign_filters_to_models(token, function_ids):
            errors += 1

    log("\n--- Model Config ---")
    if not sync_model_config(token):
        errors += 1

    log("\n--- System Prompt ---")
    if not sync_system_prompt(token):
        errors += 1
    
    synced_kb_ids = []
    log("\n--- Knowledge ---")
    oikb_result = sync_oikb_knowledge(token)
    if oikb_result is None:
        log("[ERROR] oikb knowledge sync failed — knowledge bases may be out of date")
    else:
        ok_oikb, synced_kb_ids = oikb_result
        if not ok_oikb:
            log("[ERROR] Direct knowledge sync failed — no files could be attached to the KB")
            errors += 1
        log("\n--- Link Knowledge to Model ---")
        if not link_knowledge_to_model(token, synced_kb_ids):
            errors += 1
    log("\n--- Prompt Suggestions ---")
    if not sync_prompt_suggestions(token):
        errors += 1
    log("\n--- Workspace Prompts ---")
    if not sync_workspace_prompts(token):
        errors += 1
    log("\n--- Skills ---")
    if not sync_skills(token):
        errors += 1
    log("\n--- Model Config ---")
    if not sync_model_config(token):
        errors += 1

    # Register auxiliary models (m3llm-vision, m3llm-reasoning) as DB rows
    # with is_active=True + full config. Without this, vision_router's rewrite
    # of body["model"] to "m3llm-vision" hits "Model not found" at chat.py:196
    # because the model is absent from request.app.state.MODELS.
    log("\n--- Auxiliary Models (vision/reasoning) ---")
    for aux_id in M3LLM_AUXILIARY_MODELS:
        if not sync_auxiliary_model(token, aux_id):
            errors += 1

    # Ensure m3llm itself is PUBLIC (v0.11 AccessGrants system). Its public
    # grant was historically added by hand (2026-08-29); without re-asserting
    # it here, a recreated DB row would go private-to-owner and every regular
    # user would get "Model not found" on ALL chats, not just image ones.
    log("\n--- Model Public Access ---")
    if not ensure_model_public(token, M3LLM_MODEL_ID):
        errors += 1

    # Ensure the model avatar is the chechia — runs LAST (after all other
    # model updates) and verifies the DB actually persisted profile_image_url.
    # See ensure_model_icon() docstring for why this is separate from sync_model_config.
    log("\n--- Ensure Model Icon ---")
    if not ensure_model_icon(token):
        errors += 1

    # Refresh OWUI's in-memory MODELS cache as the final step. All model
    # mutations above (knowledge link, system prompt, model config) go through
    # POST /api/v1/models/model/update, which only writes to the DB and leaves
    # app.state.MODELS stale. Without this, the next chat request reads a
    # cached model missing meta.knowledge and the Sub Agent plugin fails with
    # `Tool 'list_knowledge' not found`.
    log("\n--- Refresh Models Cache ---")
    if not refresh_models_cache(token):
        errors += 1

    # Verify the knowledge link is visible in the refreshed cache.
    # If meta.knowledge is still missing after refresh, the next chat
    # request will fail with 'Tool list_knowledge not found'.
    if synced_kb_ids:
        log("\n--- Verify Knowledge Link ---")
        if not verify_knowledge_link(token, synced_kb_ids):
            errors += 1

    if errors:
        log(f"\nDone with {errors} error(s)")
        sys.exit(1)
    log("\nAll synced successfully (plugins + system prompt + knowledge + prompts + skills)")
    sys.exit(0)


if __name__ == "__main__":
    main()
