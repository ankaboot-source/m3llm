#!/usr/bin/env python3
"""Ingest knowledge/ into the m3llm agent's file_search store (issue #244 wave C).

Replays the agent-builder UI's knowledge-upload flow over HTTP so the api
handles everything server-side: disk/S3 storage, rag_api chunking+embeddings
(namoos via LiteLLM) and the agent tool_resources.file_search attachment
(routes/files/files.js handleFileUpload → processFile → uploadVectors +
addResourceFileId).

Auth: a dedicated ADMIN service user is ensured in MongoDB (doc shape per
migrate_users.build_user_doc). No password is ever set or needed — the Bearer
token is a self-signed HS256 JWT with payload {"id": <user _id>}, exactly what
api/strategies/jwtStrategy.js verifies against JWT_SECRET and resolves via
loadJwtUser(payload.id). ADMIN role = manager, so the upload permission check
on the agent passes.

Idempotency: GET /api/files is indexed by filename; already-present basenames
are skipped, so re-runs (every deploy) only upload new/changed files by name.

Exit code: 0 when failures stay under the tolerance (a couple of unreadable
files must not fail the deploy); 1 when the run is massively broken (e.g.
rag_api down → every upload fails) so CI surfaces it loudly.
Secret values are never printed. Env:
  MONGO_URI      mongodb://mongodb:27017/LibreChat (required unless DRY_RUN)
  LIBRECHAT_URL  default http://api:3080
  JWT_SECRET     (required unless DRY_RUN) LibreChat's JWT secret
  AGENT_ID       default agent_m3llm_general
  KNOWLEDGE_DIR  default /app/knowledge
  DRY_RUN=1      list what would be uploaded and exit 0
"""

import datetime
import mimetypes
import os
import sys
from pathlib import Path

AGENT_ID = os.getenv("AGENT_ID", "agent_m3llm_general")
KNOWLEDGE_DIR = Path(os.getenv("KNOWLEDGE_DIR", "/app/knowledge"))
LIBRECHAT_URL = os.getenv("LIBRECHAT_URL", "http://api:3080").rstrip("/")
SERVICE_EMAIL = "knowledge-service@m3llm.local"
SERVICE_NAME = "m3llm Knowledge Service"
SERVICE_USERNAME = "m3llm_knowledge"
EXTENSIONS = {".md", ".txt", ".pdf"}
FAIL_TOLERANCE = 0.10  # >10% of attempted uploads failed → exit 1
PER_FILE_TIMEOUT = (30, 600)  # (connect, read): embeddings are synchronous


def collect_files() -> list:
    """knowledge/**.{md,txt,pdf}; hidden entries (.kate-swp, dotfiles) skipped."""
    files = []
    for p in sorted(KNOWLEDGE_DIR.rglob("*")):
        if not p.is_file():
            continue
        if any(part.startswith(".") for part in p.relative_to(KNOWLEDGE_DIR).parts):
            continue
        if p.suffix.lower() not in EXTENSIONS:
            continue  # excludes knowledge_descriptions.json etc.
        files.append(p)
    return files


def ensure_service_user(mongo_uri: str):
    """Find-or-create the ADMIN service user; returns its _id (ObjectId)."""
    import pymongo

    client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=10_000)
    db = client.get_default_database()
    if db is None:
        raise SystemExit("FATAL: MONGO_URI has no database name")
    user = db["users"].find_one({"email": SERVICE_EMAIL})
    if user:
        print(f"service user: existing ({SERVICE_EMAIL})")
        return db, user["_id"]

    from bson import ObjectId

    now = datetime.datetime.now(datetime.timezone.utc)
    doc = {
        "_id": ObjectId(),
        "name": SERVICE_NAME,
        "username": SERVICE_USERNAME,
        "email": SERVICE_EMAIL,
        "emailVerified": True,
        "avatar": None,
        "provider": "local",
        "role": "ADMIN",
        "plugins": [],
        "twoFactorEnabled": False,
        "termsAccepted": False,
        "backupCodes": [],
        "favorites": [],
        "skillStates": {},
        "pinnedOrder": [],
        "personalization": {"memories": True, "statefulCodeEnvironment": "user"},
        "__v": 0,
        "createdAt": now,
        "updatedAt": now,
    }
    db["users"].insert_one(doc)
    print(f"service user: created ({SERVICE_EMAIL}, role=ADMIN)")
    return db, doc["_id"]


def sign_token(user_id, secret: str) -> str:
    import jwt as pyjwt

    now = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
    return pyjwt.encode(
        {"id": str(user_id), "iat": now, "exp": now + 6 * 3600},
        secret,
        algorithm="HS256",
    )


def existing_filenames(session, headers) -> set:
    r = session.get(f"{LIBRECHAT_URL}/api/files", headers=headers, timeout=PER_FILE_TIMEOUT)
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    text = (r.text or "").strip()
    if not text:
        # rc1 quirk: for a brand-new account db.getFiles yields null and the
        # route answers `200` with an EMPTY body (send(undefined)) — that is a
        # legitimate "no files yet", not an error. Any non-empty non-JSON body
        # (HTML fallback, proxy page) still raises below, loudly.
        return set()
    import json

    data = json.loads(text)
    rows = data if isinstance(data, list) else data.get("files", [])
    return {row.get("filename") for row in rows if isinstance(row, dict)}


def upload(session, headers, path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    with open(path, "rb") as fh:
        r = session.post(
            f"{LIBRECHAT_URL}/api/files",
            headers=headers,
            files={"file": (path.name, fh, mime)},
            data={
                "endpoint": "agents",
                "agent_id": AGENT_ID,
                "tool_resource": "file_search",
            },
            timeout=PER_FILE_TIMEOUT,
        )
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    try:
        return r.json().get("file_id", "?")
    except ValueError:
        return "?"


def main() -> None:
    dry = os.getenv("DRY_RUN", "0") == "1"
    files = collect_files()
    if not files:
        raise SystemExit(f"FATAL: no md/txt/pdf files under {KNOWLEDGE_DIR}")
    print(f"knowledge files found: {len(files)} under {KNOWLEDGE_DIR}")

    if dry:
        for p in files[:20]:
            print(f"  would upload: {p.name}")
        if len(files) > 20:
            print(f"  ... and {len(files) - 20} more")
        print("DRY_RUN: exiting 0")
        return

    mongo_uri = os.getenv("MONGO_URI")
    secret = os.getenv("JWT_SECRET")
    if not mongo_uri or not secret:
        raise SystemExit("FATAL: MONGO_URI and JWT_SECRET are required")

    import requests

    db, user_id = ensure_service_user(mongo_uri)
    if db["agents"].count_documents({"id": AGENT_ID}) == 0:
        raise SystemExit(f"FATAL: agent {AGENT_ID} not in DB — run agent-seed first")

    session = requests.Session()
    headers = {"Authorization": f"Bearer {sign_token(user_id, secret)}"}

    try:
        known = existing_filenames(session, headers)
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"FATAL: GET /api/files failed: {type(exc).__name__}: {exc}")
    print(f"already uploaded: {len(known)} file(s) on the account")

    uploaded = skipped = failed = 0
    for p in files:
        if p.name in known:
            skipped += 1
            continue
        try:
            file_id = upload(session, headers, p)
            uploaded += 1
            print(f"  ok   {p.name} (file_id={file_id})", flush=True)
        except Exception as exc:  # noqa: BLE001 — keep going, tally failures
            failed += 1
            print(f"  FAIL {p.name}: {type(exc).__name__}: {exc}", flush=True)

    attached = db["agents"].find_one({"id": AGENT_ID}, {"tool_resources": 1}) or {}
    n_ids = len(
        ((attached.get("tool_resources") or {}).get("file_search") or {}).get("file_ids") or []
    )
    print(
        f"ingest summary: uploaded={uploaded} skipped={skipped} failed={failed} "
        f"total={len(files)} | agent tool_resources.file_search.file_ids={n_ids}"
    )

    attempted = uploaded + failed
    if attempted and failed / attempted > FAIL_TOLERANCE:
        raise SystemExit(f"FATAL: {failed}/{attempted} uploads failed (> {FAIL_TOLERANCE:.0%})")
    if not attempted and not skipped:
        raise SystemExit("FATAL: nothing uploaded and nothing skipped — corpus/DB mismatch?")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 — one-shot container: surface and fail
        print(f"FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
