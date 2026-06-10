#!/usr/bin/env python3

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
KNOWLEDGE_DIR = os.environ.get("KNOWLEDGE_DIR", "/knowledge")
MAX_RETRIES = int(os.environ.get("MAX_RETRIES", "30"))
RETRY_DELAY = int(os.environ.get("RETRY_DELAY", "5"))
API_RETRY_ATTEMPTS = int(os.environ.get("API_RETRY_ATTEMPTS", "3"))
API_RETRY_DELAY = int(os.environ.get("API_RETRY_DELAY", "5"))
SKILLS_DIR = os.environ.get("SKILLS_DIR", "/plugins/skills")
RAG_EMBEDDING_MODEL = os.environ.get("RAG_EMBEDDING_MODEL", "namoos")  # Embedding model for RAG processing
M3LLM_MODEL_ID = os.environ.get("M3LLM_MODEL_ID", "m3llm")  # Model ID for m3llm in OpenWebUI
USE_OIKB_FOR_KNOWLEDGE = os.environ.get("USE_OIKB_FOR_KNOWLEDGE", "").lower() in ("true", "1", "yes")
OIKB_KB_NAME = os.environ.get("OIKB_KB_NAME", "m3llm-knowledge")
OIKB_SYNC_TIMEOUT = int(os.environ.get("OIKB_SYNC_TIMEOUT", "600"))


RAG_EMBEDDING_ENGINE = os.environ.get("RAG_EMBEDDING_ENGINE", "openai")
RAG_OPENAI_API_BASE_URL = os.environ.get("RAG_OPENAI_API_BASE_URL", "")
RAG_OPENAI_API_KEY = os.environ.get("RAG_OPENAI_API_KEY", "")
RAG_EMBEDDING_BATCH_SIZE = int(os.environ.get("RAG_EMBEDDING_BATCH_SIZE", "1"))
ENABLE_ASYNC_EMBEDDING = os.environ.get("ENABLE_ASYNC_EMBEDDING", "True").lower() == "true"
RAG_EMBEDDING_CONCURRENT_REQUESTS = int(os.environ.get("RAG_EMBEDDING_CONCURRENT_REQUESTS", "0"))
RAG_UPLOAD_DELAY_SECONDS = float(os.environ.get("RAG_UPLOAD_DELAY_SECONDS", "2.0"))
RAG_BATCH_SIZE = int(os.environ.get("RAG_BATCH_SIZE", "1"))

# API version detection (v0.9.6+ uses /models/list?page=1 and 'items', older uses /models and 'data')
_openwebui_api_version = None


def get_openwebui_version(token):
    """Detect OpenWebUI API version by comparing both endpoints."""
    global _openwebui_api_version
    if _openwebui_api_version is not None:
        return _openwebui_api_version
    
    # Test legacy endpoint
    url_legacy = f"{OPENWEBUI_URL}/api/v1/models"
    status_legacy, body_legacy = api_request(url_legacy, "GET", token)
    legacy_models = []
    if status_legacy == 200 and isinstance(body_legacy, dict):
        legacy_models = body_legacy.get("data", [])
    
    # Test v0.9.6+ endpoint
    url_new = f"{OPENWEBUI_URL}/api/v1/models/list?page=1"
    status_new, body_new = api_request(url_new, "GET", token)
    new_models = []
    if status_new == 200 and isinstance(body_new, dict):
        new_models = body_new.get("items", [])
    
    # Heuristic: prefer the endpoint that actually returns models.
    # On v0.9.5 forward-compat, /models/list returns {"items": []} while /models returns {"data": [...]}.
    # On true v0.9.6+, /models/list returns items and /models may NOT work.
    # NOTE: the model *update* endpoint in v0.9.5+ is /api/v1/models/model/update (v0.9.6+ path),
    #       while the legacy /api/v1/models/id/{id}/update does not exist.
    # Therefore, prefer v0.9.6+ when the new endpoint works, even if legacy list also works.
    if status_new == 200 and len(new_models) > 0:
        _openwebui_api_version = "0.9.6+"
        print(f"[INFO] OpenWebUI API version: 0.9.6+ (uses /models/list?page=1, 'items') — {len(new_models)} models")
    elif status_legacy == 200:
        _openwebui_api_version = "legacy"
        print(f"[INFO] OpenWebUI API version: legacy (uses /models, 'data') — {len(legacy_models)} models")
    elif status_new == 200:
        _openwebui_api_version = "0.9.6+"
        print(f"[INFO] OpenWebUI API version: 0.9.6+ (uses /models/list?page=1, 'items') — fallback, 0 models")
    else:
        print(f"[WARN] Could not detect OpenWebUI API version, defaulting to legacy")
        _openwebui_api_version = "legacy"
    return _openwebui_api_version


def list_models(token):
    """List all models, compatible with both v0.9.6+ and legacy APIs.
    
    Returns:
        list: Models on success (may be empty)
        None: If the API call failed (network error or non-200 status)
    """
    version = get_openwebui_version(token)
    if version == "0.9.6+":
        url = f"{OPENWEBUI_URL}/api/v1/models/list?page=1"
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
    else:
        url = f"{OPENWEBUI_URL}/api/v1/models"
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
            return body.get("data", [])
        return body if isinstance(body, list) else []


def list_base_models(token):
    """List base (provider) models — v0.9.6+ admin endpoint.
    
    Returns:
        list: Base models on success (may be empty)
        None: If the API call failed (non-200 or network error)
    """
    url = f"{OPENWEBUI_URL}/api/v1/models/base"
    body = {}
    for attempt in range(API_RETRY_ATTEMPTS + 1):
        status, body = api_request(url, "GET", token)
        if status == 200:
            break
        if status in (500, 502, 503, 504) and attempt < API_RETRY_ATTEMPTS:
            log(f"  Transient error {status} listing base models, retrying ({attempt + 1}/{API_RETRY_ATTEMPTS})...")
            time.sleep(API_RETRY_DELAY)
            continue
        return None
    if isinstance(body, dict):
        return body.get("items", body.get("data", []))
    return list(body) if isinstance(body, (list, tuple)) else []


def create_model(token, payload):
    """Create a workspace model via POST /api/v1/models/create.
    
    Returns (status, body) tuple.
    """
    url = f"{OPENWEBUI_URL}/api/v1/models/create"
    status, body = api_request(url, "POST", token, payload)
    return status, body


def get_model_by_id(token, model_id):
    """Get a specific model by ID, compatible with both API versions."""
    models = list_models(token)
    if models is None:
        return None
    for m in models:
        if m.get("id") == model_id:
            return m
    return None


def _model_params(model):
    """Extract params from a model record, handling v0.9.6+ (info.params) and legacy (params)."""
    info = model.get("info") or {}
    return info.get("params") or model.get("params") or {}


def _full_model_payload(model, overrides=None):
    """Build a complete model update payload that preserves all server-side fields.

    OpenWebUI 0.9.6+ overwrites missing fields to null, so we must send every
    top-level property that should survive the update.
    """
    payload = {
        "id": model["id"],
        "base_model_id": model.get("base_model_id") or model.get("id"),
        "name": model.get("name", model["id"]),
        "meta": (model.get("meta") or {}).copy(),
        "params": (_model_params(model) or {}).copy(),
        "access_grants": model.get("access_grants") or [{"resource_type": "model", "resource_id": model["id"], "principal_type": "user", "principal_id": "*", "permission": "read"}],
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
    """Update a model, compatible with both API versions."""
    version = get_openwebui_version(token)
    if version == "0.9.6+":
        url = f"{OPENWEBUI_URL}/api/v1/models/model/update"
    else:
        url = f"{OPENWEBUI_URL}/api/v1/models/id/{model_id}/update"
    
    # Ensure payload has required fields
    if "id" not in payload:
        payload["id"] = model_id
    
    status, body = api_request(url, "POST", token, payload)
    # Fallback for misdetected versions or backported endpoints
    if status in (405, 404) and version == "0.9.6+":
        fallback_url = f"{OPENWEBUI_URL}/api/v1/models/id/{model_id}/update"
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
    
    # --- Global default system prompt ---
    url = f"{OPENWEBUI_URL}/api/v1/configs/models"
    status, body = api_request(url, "GET", token)
    if status == 200:
        params = body.get("DEFAULT_MODEL_PARAMS", {}) or {}
        if params.get("system") != system_prompt:
            params["system"] = system_prompt
            payload = {
                "DEFAULT_MODELS": body.get("DEFAULT_MODELS"),
                "DEFAULT_PINNED_MODELS": body.get("DEFAULT_PINNED_MODELS"),
                "MODEL_ORDER_LIST": body.get("MODEL_ORDER_LIST", []),
                "DEFAULT_MODEL_METADATA": body.get("DEFAULT_MODEL_METADATA", {}),
                "DEFAULT_MODEL_PARAMS": params,
            }
            s, b = api_request(url, "POST", token, payload)
            if 200 <= s < 300:
                print("[OK] Global system prompt injected")
            else:
                print(f"[WARN] Failed to set global system prompt: {s} {b}")
                ok = False
        else:
            print("[OK] Global system prompt already up to date")
    else:
        print(f"[WARN] Failed to fetch model config: {status} {body}")
        ok = False

    # --- Also set system prompt directly on m3llm model ---
    target = get_model_by_id(token, M3LLM_MODEL_ID)
    
    if not target and get_openwebui_version(token) == "0.9.6+":
        # On v0.9.6+, models from LiteLLM are base models — check base list
        base_models = list_base_models(token)
        if base_models is not None:
            for bm in base_models:
                if bm.get("id") == M3LLM_MODEL_ID:
                    log(f"[INFO] Found {M3LLM_MODEL_ID} as base model — auto-creating workspace wrapper")
                    wrapper_payload = {
                        "id": M3LLM_MODEL_ID,
                        "base_model_id": M3LLM_MODEL_ID,
                        "name": bm.get("name", M3LLM_MODEL_ID),
                        "meta": bm.get("meta") or {},
                        "params": {"system": system_prompt},
                        "access_grants": [{"resource_type": "model", "resource_id": M3LLM_MODEL_ID, "principal_type": "user", "principal_id": "*", "permission": "read"}],
                        "is_active": True,
                    }
                    create_status, create_body = create_model(token, wrapper_payload)
                    if 200 <= create_status < 300:
                        log(f"[OK] Created workspace model wrapper for {M3LLM_MODEL_ID} with system prompt")
                        print(f"[OK] Created workspace model wrapper for {M3LLM_MODEL_ID} with system prompt")
                        # Refresh target
                        target = get_model_by_id(token, M3LLM_MODEL_ID)
                        if not target:
                            print(f"[WARN] Workspace wrapper created but model not visible — may need a moment to propagate")
                    elif create_status == 400:
                        detail = str(create_body.get("detail", "")).lower() if isinstance(create_body, dict) else str(create_body).lower()
                        if "already registered" in detail or "id_taken" in detail or "already exists" in detail:
                            log(f"[INFO] Workspace model wrapper already exists for {M3LLM_MODEL_ID}")
                            target = get_model_by_id(token, M3LLM_MODEL_ID)
                        else:
                            print(f"[WARN] Failed to create workspace model wrapper for {M3LLM_MODEL_ID}: {create_status} {create_body}")
                    else:
                        print(f"[WARN] Failed to create workspace model wrapper for {M3LLM_MODEL_ID}: {create_status} {create_body}")
                    break
            else:
                print(f"[WARN] Model {M3LLM_MODEL_ID} not found in base models either — system prompt not linked per-model")
        else:
            print(f"[WARN] Failed to list base models — cannot link system prompt")
    elif not target:
        print(f"[WARN] Model {M3LLM_MODEL_ID} not found in workspace models — system prompt not linked per-model")
    
    if target:
        # Params location varies by version: v0.9.6+ uses info.params, legacy uses params directly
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
            print(f"[DEBUG] Sending update payload: params.system={system_prompt[:50]}...")
            s, b = update_model(token, M3LLM_MODEL_ID, update_payload)
            if 200 <= s < 300:
                print(f"[OK] Linked system prompt to model {M3LLM_MODEL_ID}")
                # Verify the update worked
                verify_models = list_models(token)
                if verify_models is not None:
                    for m in verify_models:
                        if m.get("id") == M3LLM_MODEL_ID:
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


def upload_file(token, file_path):
    filename = Path(file_path).name
    content_type = get_content_type(file_path)
    boundary = "----FormBoundary7MA4YWxkTrZu0gW"
    with open(file_path, "rb") as f:
        file_data = f.read()
    parts = []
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
        resp = urllib.request.urlopen(req, timeout=120)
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


def list_knowledge_bases(token):
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/"
    status, body = api_request(url, "GET", token)
    if status != 200:
        return {}
    existing = {}
    items = []
    if isinstance(body, list):
        items = body
    elif isinstance(body, dict):
        items = body.get("items", body.get("data", []))
    for kb in items:
        existing[kb.get("name", "")] = kb.get("id", "")
    return existing


def create_knowledge_base(token, name, description=""):
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/create"
    payload = {"name": name, "description": description}
    status, body = api_request(url, "POST", token, payload)
    if 200 <= status < 300:
        kb_id = body.get("id", "")
        print(f"  CREATED knowledge: {name}")
        return kb_id
    print(f"  ERROR creating knowledge {name}: {status} {body}")
    return None


def wait_for_file_processing(token, file_id, max_wait=300, poll_interval=2):
    status_url = f"{OPENWEBUI_URL}/api/v1/files/{file_id}/process/status"
    waited = 0
    while waited < max_wait:
        status, body = api_request(status_url, "GET", token)
        if status == 404:
            print(f"    READY  file_id={file_id} (no process/status endpoint, assuming done)")
            return True
        if status != 200:
            time.sleep(poll_interval)
            waited += poll_interval
            continue
        file_status = body.get("status") if isinstance(body, dict) else None
        if file_status == "completed":
            print(f"    READY  file_id={file_id} after {waited}s")
            return True
        if file_status == "failed":
            error_detail = body.get("detail") or body.get("error") or body.get("message") or ""
            print(f"    FAIL   file_id={file_id} processing failed: status={file_status}, error={error_detail!r}, body={body}")
            return False
        time.sleep(poll_interval)
        waited += poll_interval
    print(f"    WARN   file_id={file_id} not processed after {max_wait}s, proceeding anyway")
    return True


def add_file_to_knowledge(token, knowledge_id, file_id, max_retries=3, delay=10):
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/{knowledge_id}/file/add"
    for attempt in range(1, max_retries + 1):
        status, body = api_request(url, "POST", token, {"file_id": file_id}, timeout=120)
        if 200 <= status < 300:
            return True
        if status == 400:
            detail = ""
            if isinstance(body, dict):
                detail = str(body.get("detail", ""))
            if "duplicate content" in detail.lower():
                print(f"    SKIP   file_id={file_id} already in kb={knowledge_id} (duplicate content)")
                return True
            print(f"    ERROR  add file_id={file_id} to kb={knowledge_id}: {status} {body}")
            return False
        if status == 0:
            print(f"    RETRY  add file_id={file_id} to kb={knowledge_id} (network error, attempt {attempt}/{max_retries}): {body}")
            if attempt < max_retries:
                time.sleep(delay)
            continue
        print(f"    ERROR  add file_id={file_id} to kb={knowledge_id}: {status} {body}")
        return False
    print(f"    FAIL   add file_id={file_id} to kb={knowledge_id} after {max_retries} network retries")
    return False


def get_knowledge_files(token, knowledge_id):
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/{knowledge_id}"
    status, body = api_request(url, "GET", token)
    if status != 200:
        return {}
    files = body.get("files") or []
    return {f.get("filename", f.get("meta", {}).get("name", "")): f.get("id", "") for f in files}


def remove_file_from_knowledge(token, knowledge_id, file_id):
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/{knowledge_id}/file/remove"
    status, body = api_request(url, "POST", token, {"file_id": file_id}, timeout=30)
    if 200 <= status < 300:
        print(f"    REMOVED old file_id={file_id} from kb={knowledge_id}")
        return True
    print(f"    WARN   remove file_id={file_id} from kb={knowledge_id}: {status} {body}")
    return False


def sync_file_to_knowledge(token, entry, kb_name, kb_id):
    filename = entry.name
    file_id = None
    processed = False
    for attempt in range(1, 4):
        if not file_id:
            file_id = upload_file(token, str(entry))
            if not file_id:
                print(f"    RETRY  {filename} upload failed (network, attempt {attempt}/3)")
                time.sleep(3)
                continue
        if not processed:
            processed = wait_for_file_processing(token, file_id)
            if not processed:
                print(f"    RETRY  {filename} processing failed (attempt {attempt}/3)")
                time.sleep(3)
                continue
        if add_file_to_knowledge(token, kb_id, file_id):
            print(f"    ADDED  {filename} -> knowledge/{kb_name}")
            return True
        print(f"    FAIL   {filename} -> knowledge/{kb_name}")
        return False
    print(f"    FAIL   {filename} -> knowledge/{kb_name} after 3 attempts")
    return False


def update_knowledge_access(token, knowledge_id, group_ids):
    access_grants = [
        {"grantee_type": "group", "grantee_id": gid, "permission": "read"}
        for gid in group_ids
    ]
    if not access_grants:
        return True
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/{knowledge_id}/access/update"
    status, body = api_request(url, "POST", token, {"access_grants": access_grants})
    if 200 <= status < 300:
        print(f"    ACCESS  grants set for kb={knowledge_id}")
        return True
    print(f"    ERROR   access update for kb={knowledge_id}: {status} {body}")
    return False


def load_knowledge_descriptions():
    desc_path = Path(KNOWLEDGE_DIR) / "knowledge_descriptions.json"
    if desc_path.is_file():
        try:
            with open(desc_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            print(f"  WARN    could not load {desc_path}: {e}")
    return {}


def update_knowledge_description(token, knowledge_id, name, description):
    url = f"{OPENWEBUI_URL}/api/v1/knowledge/{knowledge_id}/update"
    status, body = api_request(url, "POST", token, {"name": name, "description": description})
    if 200 <= status < 300:
        print(f"    DESC    updated")
        return True
    print(f"    WARN    description update failed: {status} {body}")
    return False


def test_embedding_endpoint(token):
    """Quick health-check for the RAG embedding endpoint"""
    url = f"{OPENWEBUI_URL}/api/v1/embeddings"
    payload = {"model": RAG_EMBEDDING_MODEL, "input": ["test"]}
    try:
        status, body = api_request(url, "POST", token, payload, timeout=30)
        if status == 200:
            emb_len = len(body.get("data", [{}])[0].get("embedding", []))
            print(f"[OK] Embedding endpoint healthy — vector dim={emb_len}")
            return True
        print(f"[WARN] Embedding endpoint returned {status}: {body}")
    except Exception as e:
        print(f"[WARN] Embedding endpoint test failed: {e}")
    return False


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


def _maybe_sleep():
    """Rate-limit delay between uploads to avoid embedding API throttling (429)."""
    if RAG_UPLOAD_DELAY_SECONDS > 0:
        time.sleep(RAG_UPLOAD_DELAY_SECONDS)


def sync_knowledge(token):
    knowledge_path = Path(KNOWLEDGE_DIR)
    if not knowledge_path.is_dir():
        print("[SKIP] No knowledge directory found")
        return True
    test_embedding_endpoint(token)
    existing_kbs = list_knowledge_bases(token)
    # Collect KB IDs for linking to m3llm model
    synced_kb_ids = []
    groups = list_groups(token)
    all_group_ids = [g["id"] for g in (groups or {}).values() if g.get("id")]
    if not all_group_ids:
        print("[WARN] No groups found — skipping knowledge access grants")
    knowledge_descriptions = load_knowledge_descriptions()
    errors = 0
    for entry in sorted(knowledge_path.iterdir()):
        if not entry.is_file():
            continue
        if entry.name.startswith("."):
            continue
        if entry.name == "knowledge_descriptions.json":
            continue
        suffix = entry.suffix.lower()
        if suffix not in (".md", ".txt", ".pdf", ".csv", ".json"):
            continue
        kb_name = entry.stem
        description = knowledge_descriptions.get(kb_name, f"Auto-synced from {entry.name}")
        if kb_name in existing_kbs:
            kb_id = existing_kbs[kb_name]
            print(f"  EXISTS  knowledge: {kb_name}")
        else:
            kb_id = create_knowledge_base(token, kb_name, description)
            if not kb_id:
                errors += 1
                continue
        update_knowledge_description(token, kb_id, kb_name, description)
        synced_kb_ids.append({"id": kb_id, "name": kb_name})
        existing_files = get_knowledge_files(token, kb_id)
        if entry.name in existing_files:
            old_file_id = existing_files[entry.name]
            print(f"    UPDATE {entry.name} (removing old version)")
            remove_file_from_knowledge(token, kb_id, old_file_id)
        if not sync_file_to_knowledge(token, entry, kb_name, kb_id):
            errors += 1
            continue
        _maybe_sleep()
        if all_group_ids:
            update_knowledge_access(token, kb_id, all_group_ids)
    return errors, synced_kb_ids


def link_knowledge_to_model(token, kb_ids):
    """Link synced knowledge bases to the m3llm workspace model."""
    if not kb_ids:
        print("[SKIP] No knowledge bases to link")
        return True
    
    models = list_models(token)
    if models is None:
        print("[ERROR] Failed to list models — cannot link knowledge bases")
        return False
    if not models:
        print("[WARN] No models found for KB linking")
        return False
    
    target = get_model_by_id(token, M3LLM_MODEL_ID)
    if not target:
        print(f"[WARN] Model {M3LLM_MODEL_ID} not found — cannot link knowledge bases")
        return False
    
    meta = target.get("meta") or {}
    current_kbs = meta.get("knowledge") or []
    # Build list of {id, name, type} objects
    desired = []
    for kb in kb_ids:
        desired.append({"id": kb["id"], "name": kb["name"], "type": "knowledge"})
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


# --- oikb-based knowledge sync (OpenWebUI 0.9.6+) ---
def sync_oikb_knowledge(token):
    """Use oikb CLI to sync knowledge bases — requires OpenWebUI 0.9.6+.
    
    Falls back to legacy sync if oikb is unavailable or fails.
    """
    import shutil
    import tempfile

    if not shutil.which("oikb"):
        log("[INFO] oikb not installed — falling back to legacy knowledge sync")
        return None  # Signal fallback

    knowledge_path = Path(KNOWLEDGE_DIR)
    if not knowledge_path.is_dir():
        print("[SKIP] No knowledge directory found")
        return True, []

    kb_id = ensure_oikb_kb(token, OIKB_KB_NAME)
    if not kb_id:
        log("[WARN] Failed to ensure oikb KB — falling back to legacy knowledge sync")
        return None

    synced_kb_ids = [{"id": kb_id, "name": OIKB_KB_NAME}]
    
    # Build oikb config inline for this sync run
    # By default: sync all files under KNOWLEDGE_DIR
    # oikb expects a source config; we use the local filesystem source.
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
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as cfg:
        cfg.write("\n".join(cfg_lines))
        cfg_path = cfg.name
    try:
        print(f"[INFO] Running oikb sync (config={cfg_path} ...)")
        result = subprocess.run(
            ["oikb", "sync", cfg_path, "--kb-id", kb_id, "--token", token],
            capture_output=True, text=True, timeout=OIKB_SYNC_TIMEOUT,
            env={**os.environ, "OPEN_WEBUI_URL": OPENWEBUI_URL, "OPEN_WEBUI_API_KEY": token},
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
    except FileNotFoundError:
        log("[WARN] oikb not found — falling back to legacy knowledge sync")
        return None
    finally:
        try:
            Path(cfg_path).unlink(missing_ok=True)
        except Exception:
            pass


def ensure_oikb_kb(token, name):
    """Ensure a knowledge base exists (by name), returning its ID."""
    existing = list_knowledge_bases(token)
    if existing is None:
        return None
    # existing is a dict: name -> id
    if name in existing:
        return existing[name]
    # Create a single KB for oikb to manage
    return create_knowledge_base(token, name, description="Auto-managed by oikb")


def link_oikb_knowledge_to_model(token, kb_ids):
    """Version of link_knowledge_to_model compatible with oikb-style single KB.
    Uses the same workspace-model meta key (knowledge) as legacy."""
    if not kb_ids:
        print("[SKIP] No knowledge bases to link")
        return True

    models = list_models(token)
    if models is None:
        print("[ERROR] Failed to list models — cannot link knowledge bases")
        return False
    if not models:
        print("[WARN] No models found for KB linking")
        return False

    target = get_model_by_id(token, M3LLM_MODEL_ID)
    if not target:
        print(f"[WARN] Model {M3LLM_MODEL_ID} not found — cannot link knowledge bases")
        return False

    meta = target.get("meta") or {}
    current_kbs = meta.get("knowledge") or []
    desired = [{"id": kb["id"], "name": kb["name"], "type": "knowledge"} for kb in kb_ids]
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

    # Force ENABLE_SIGNUP = True (OpenWebUI v0.9.6 sets it to False after first admin signup)
    _force_admin_config(token, {"ENABLE_SIGNUP": True})

    return errors == 0


M3LLM_ICON_PATH = "/static/assets/m3llm-chechia.png"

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
]

M3LLM_REQUIRED_FILTER_IDS = [
    "tunisian_holiday_filter",
    "msa_tunisien_filter",
    "wisdom",
]

M3LLM_REQUIRED_SKILL_IDS = [
    "conte-tunisien",
]


def sync_model_config(token):
    target_model_id = M3LLM_MODEL_ID
    
    models = list_models(token)
    if models is None:
        log(f"[ERROR] Failed to list models — API call failed")
        return False
    if not models:
        log(f"[WARN] No models found — skipping config sync")
        return True
    
    target = get_model_by_id(token, target_model_id)
    if not target:
        log(f"[WARN] Model '{target_model_id}' not found — skipping config sync")
        return True
    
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
    prompts_path = Path(PROMPTS_DIR)
    if not prompts_path.is_dir():
        log("[SKIP] No prompts directory found")
        return True
    prompt_files = sorted(
        f for f in prompts_path.iterdir()
        if f.is_file() and f.suffix.lower() == ".json"
    )
    if not prompt_files:
        log("[SKIP] No prompt JSON files found in prompts directory")
        return True
    errors = 0
    for pf in prompt_files:
        try:
            data = json.loads(pf.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            log(f"  ERROR   {pf.name}: {e}")
            errors += 1
            continue
        command = data.get("command", "")
        if not command:
            log(f"  ERROR   {pf.name}: missing 'command' field")
            errors += 1
            continue
        payload = {
            "name": command,
            "command": command,
            "title": data.get("title", command),
            "content": data.get("content", ""),
            "description": data.get("description", ""),
        }
        if data.get("access_control") is not None:
            payload["access_control"] = data["access_control"]
        create_url = f"{OPENWEBUI_URL}/api/v1/prompts/create"
        status, body = api_request(create_url, "POST", token, payload)
        if 200 <= status < 300:
            log(f"  CREATED prompt /{command}")
            continue
        if status == 400:
            detail = ""
            if isinstance(body, dict):
                detail = str(body.get("detail", ""))
            if "already" in detail.lower() or "id_taken" in detail.lower() or "command_taken" in detail.lower():
                prompt_id = ""
                if isinstance(body, dict):
                    prompt_id = str(body.get("id", ""))
                if not prompt_id:
                    list_url = f"{OPENWEBUI_URL}/api/v1/prompts/?"
                    ls, lb = api_request(list_url, "GET", token)
                    if ls == 200 and isinstance(lb, list):
                        for p in lb:
                            if p.get("command", "").lstrip("/") == command.lstrip("/"):
                                prompt_id = p.get("id", "")
                                break
                if prompt_id:
                    update_url = f"{OPENWEBUI_URL}/api/v1/prompts/id/{prompt_id}/update"
                    status2, body2 = api_request(update_url, "POST", token, payload)
                    if 200 <= status2 < 300:
                        log(f"  UPDATED prompt /{command}")
                        continue
                    log(f"  ERROR   {pf.name}: update failed ({status2}) {body2}")
                    errors += 1
                    continue
        log(f"  ERROR   {pf.name}: create failed ({status}) {body}")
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
            {"grantee_type": "user", "grantee_id": "*", "permission": "read"}
        ]
    }
    status, body = api_request(url, "POST", token, payload)
    return 200 <= status < 300, status, body


def ensure_tool_access(token, plugin_id, category):
    if category != "tools":
        return True
    get_url = f"{OPENWEBUI_URL}/api/v1/tools/id/{plugin_id}"
    status, body = api_request(get_url, "GET", token)
    if status != 200:
        print(f"  WARN    {category}/{plugin_id}: could not fetch state ({status})")
        return False
    if body.get("access_control") is None:
        print(f"  OK      {category}/{plugin_id} already public")
        return True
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
    is_public = body.get("access_control") is None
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
    if not is_public:
        pub_ok, pub_status, pub_body = _make_plugin_public(token, plugin_id, "functions")
        if pub_ok:
            print(f"  PUBLIC   {category}/{plugin_id}")
        else:
            print(f"  ERROR   {category}/{plugin_id}: set public failed ({pub_status}) {pub_body}")
            ok = False
    if is_active and is_global and is_public:
        print(f"  OK      {category}/{plugin_id} already active+global+public")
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
    health_check_models = list_models(token)
    if health_check_models is None:
        log("ERROR: Core OpenWebUI API is broken — list_models() failed")
        sys.exit(1)
    log(f"OpenWebUI API healthy ({len(health_check_models)} models found)")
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
    
    log("\n--- Knowledge ---")
    if USE_OIKB_FOR_KNOWLEDGE:
        log("[INFO] oikb mode enabled — using oikb for knowledge sync")
        oikb_result = sync_oikb_knowledge(token)
        if oikb_result is None:
            log("[INFO] oikb failed or unavailable — falling back to legacy knowledge sync")
            knowledge_errors, synced_kb_ids = sync_knowledge(token)
            if knowledge_errors:
                log(f"[WARN] Legacy knowledge sync had {knowledge_errors} error(s)")
            log("\n--- Link Knowledge to Model ---")
            if not link_knowledge_to_model(token, synced_kb_ids):
                errors += 1
        else:
            ok_oikb, synced_kb_ids = oikb_result
            log("\n--- Link Knowledge to Model ---")
            if not link_oikb_knowledge_to_model(token, synced_kb_ids):
                errors += 1
    else:
        knowledge_errors, synced_kb_ids = sync_knowledge(token)
        if knowledge_errors:
            log(f"[WARN] Knowledge sync had {knowledge_errors} error(s) — files may still be processing on server side")
        log("\n--- Link Knowledge to Model ---")
        if not link_knowledge_to_model(token, synced_kb_ids):
            errors += 1
    log("\n--- Prompt Suggestions ---")
    if not sync_prompt_suggestions(token):
        errors += 1
    log("\n--- Skills ---")
    if not sync_skills(token):
        errors += 1
    log("\n--- Workspace Prompts ---")
    if not sync_workspace_prompts(token):
        errors += 1
    if errors:
        log(f"\nDone with {errors} error(s)")
        sys.exit(1)
    log("\nAll synced successfully (plugins + system prompt + knowledge + prompts + skills)")
    sys.exit(0)


if __name__ == "__main__":
    main()
