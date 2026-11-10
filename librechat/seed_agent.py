#!/usr/bin/env python3
"""Seed/refresh the `m3llm معلّم` LibreChat agent (issue #244, wave B).

Idempotent — the deploy workflow runs this on EVERY deploy, so the repo files
stay the single source of truth for the agent definition:

  1. `agents` collection      — upsert by {id, tenantId:null}: instructions
     from agent-instructions.md, MCP tool keys derived from tools/manifest.json
     (rc1 wire format `<method>_mcp_m3llm-tools`, delimiter `_mcp_` per
     packages/data-provider/src/config.ts Constants.mcp_delimiter), plus the
     native `web_search`, `memory` and `file_search` tools (file_search activates
      once knowledge-ingest attaches tool_resources.file_search). Author = oldest ADMIN user
     (fallback: oldest user) — agents always need an author ObjectId.
  2. `aclentries` collection  — public VIEW grant (permBits=1, "can view and
     use agent" per PermissionBits) so all 179+ migrated users see and chat
     with the agent without per-user sharing.

The agent id MUST start with `agent_` (isEphemeralAgentId() in
packages/data-provider/src/parsers.ts treats anything else as ephemeral).
librechat.yaml pins new chats to it via a hard-default modelSpec.

No secret values are ever printed. Env:
  MONGO_URI          (required) mongodb://mongodb:27017/LibreChat
  DRY_RUN=1          print the document (minus instructions) and exit 0
  INSTRUCTIONS_PATH  default /app/agent-instructions.md
  MANIFEST_PATH      default /app/manifest.json
"""

import datetime
import json
import os
import sys

AGENT_ID = "agent_m3llm_general"
AGENT_NAME = "m3llm معلّم"
DESCRIPTION = "L'assistant m3llm : savoir tunisien, outils spécialisés, mémoire et recherche web."
PROVIDER = "m3llm"  # custom endpoint name in librechat.yaml (LiteLLM behind it)
MODEL = "m3llm"
MCP_SERVER = "m3llm-tools"
MCP_DELIM = "_mcp_"
NATIVE_TOOLS = ["web_search", "memory", "file_search"]


def tool_keys(manifest: dict) -> list:
    """MCP wire keys for every method of every tool in the manifest."""
    keys = []
    for tool in manifest.get("tools", []):
        for method in tool.get("methods", []):
            name = method.get("method") or method.get("name")
            if not name:
                raise SystemExit(f"FATAL: method without name in tool {tool.get('id')!r}")
            key = f"{name}{MCP_DELIM}{MCP_SERVER}"
            if key in keys:
                # mcp_server.py resolves cross-tool method-name collisions by
                # renaming the wire tool; a duplicate here means the manifest
                # changed and this mapping must be revisited — fail loudly.
                raise SystemExit(f"FATAL: duplicate tool key {key!r} — collision policy needed")
            keys.append(key)
    if not keys:
        raise SystemExit("FATAL: manifest produced no tool keys")
    return keys


def main() -> None:
    uri = os.getenv("MONGO_URI")
    dry = os.getenv("DRY_RUN", "0") == "1"
    instr_path = os.getenv("INSTRUCTIONS_PATH", "/app/agent-instructions.md")
    manifest_path = os.getenv("MANIFEST_PATH", "/app/manifest.json")

    with open(instr_path, encoding="utf-8") as f:
        instructions = f.read()
    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)

    tools = tool_keys(manifest) + NATIVE_TOOLS
    now = datetime.datetime.now(datetime.timezone.utc)
    doc = {
        "id": AGENT_ID,
        "name": AGENT_NAME,
        "description": DESCRIPTION,
        "instructions": instructions,
        "provider": PROVIDER,
        "model": MODEL,
        "tools": tools,
        "mcpServerNames": [MCP_SERVER],
        "tenantId": None,
        "updatedAt": now,
    }

    if dry:
        preview = {**doc, "instructions": f"<{len(instructions)} chars>", "tools": tools[:3] + ["..."]}
        print(json.dumps(preview, ensure_ascii=False, indent=2, default=str))
        print(f"DRY_RUN: {len(tools)} tools ({len(tools) - len(NATIVE_TOOLS)} MCP + {len(NATIVE_TOOLS)} native)")
        return

    if not uri:
        raise SystemExit("FATAL: MONGO_URI is required")
    import pymongo

    client = pymongo.MongoClient(uri, serverSelectionTimeoutMS=10_000)
    db = client.get_default_database()
    if db is None:
        raise SystemExit("FATAL: MONGO_URI has no database name")

    author = db["users"].find_one({"role": "ADMIN"}, sort=[("createdAt", 1)]) or db["users"].find_one(
        sort=[("createdAt", 1)]
    )
    if not author:
        raise SystemExit("FATAL: no users in DB — run the user migration first")
    doc["author"] = author["_id"]
    doc["authorName"] = author.get("name")

    existing = db["agents"].find_one({"id": AGENT_ID, "tenantId": None})
    if existing:
        db["agents"].update_one({"_id": existing["_id"]}, {"$set": doc})
        agent_oid = existing["_id"]
        print(f"agent updated: {AGENT_ID} (_id={agent_oid}) tools={len(tools)}")
    else:
        agent_oid = db["agents"].insert_one({**doc, "createdAt": now}).inserted_id
        print(f"agent created: {AGENT_ID} (_id={agent_oid}) tools={len(tools)}")

    acl_filter = {
        "principalType": "public",
        "resourceType": "agent",
        "resourceId": agent_oid,
        "tenantId": None,
    }
    res = db["aclentries"].update_one(
        acl_filter,
        {"$set": {"permBits": 1}, "$setOnInsert": {"grantedAt": now, "createdAt": now}},
        upsert=True,  # without this the grant is silently never inserted (matched_count=0)
    )
    print(f"public ACL (VIEW): {'created' if res.upserted_id else 'already present'}")
    print(f"author: role={author.get('role')} id={author['_id']} users_in_db={db['users'].count_documents({})}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 — one-shot container: surface and fail
        print(f"FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
