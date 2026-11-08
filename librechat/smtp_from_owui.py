#!/usr/bin/env python3
"""One-shot: reuse OpenWebUI's SMTP config for LibreChat password-reset emails.

OpenWebUI (prod) stores its SMTP settings in the ``config`` table of its
Postgres database (``DATABASE_URL``) as JSONB: ``data -> 'smtp'`` with keys
``host``, ``port``, ``user``, ``pass``, ``from_name``, ``from_address``,
``tls``. This script copies them into the root ``.env`` as ``SMTP_*`` keys,
which ``librechat/docker-compose.librechat.yml`` maps onto LibreChat's
``EMAIL_*`` environment.

Contract:

* NEVER prints values — only key names and status lines (CI logs are public
  to the org; SMTP credentials must not leak).
* Existing ``.env`` keys always win (idempotent re-runs, manual overrides).
* Only flips ``LIBRECHAT_ALLOW_PASSWORD_RESET=true`` when a real SMTP config
  exists. This matters for security: with no ``EMAIL_*`` configured,
  LibreChat's ``requestPasswordReset`` returns the reset link directly in the
  HTTP response — enabling the flow without SMTP would allow account takeover.
* Exit codes: ``0`` = success OR "no SMTP configured in OWUI" (soft no-op,
  reset stays disabled); ``1`` = connection/schema failure (caller decides
  severity; the deploy step treats it as a warning).

Env: ``DATABASE_URL`` (required), ``ENV_FILE`` (default ``.env``).
Runs inside the ``user-migrate`` service image (python:3.12-alpine +
psycopg2-binary), which is attached to ``supabase_default`` + ``m3llm-net``.
"""

from __future__ import annotations

import json
import os
import re
import sys

KEY_LINE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=")


def _extract_smtp(blob) -> dict | None:
    """Validate a config JSON blob and return its smtp block, or None.

    Accepts a dict, or a str/bytes holding one. Anything else (lists,
    scalars — psycopg2 auto-parses `json` columns) is rejected, not raised.
    """
    if not blob:
        return None
    if isinstance(blob, (str, bytes)):
        try:
            blob = json.loads(blob)
        except (ValueError, TypeError):
            return None
    if not isinstance(blob, dict):
        return None
    smtp = blob.get("smtp") or None
    if not smtp or not str(smtp.get("host") or "").strip():
        return None
    if smtp.get("enabled") is False:
        print("smtp: configured but DISABLED in OpenWebUI — treating as absent")
        return None
    return smtp


def _try_key_value_schema(conn) -> dict | None:
    """Newer OWUI layout: config(key text, value json, updated_at bigint).

    The smtp block may live as its own row (key='smtp', value=the block) or
    nested inside a larger settings value ({..., "smtp": {...}}).
    """
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT key, value FROM config ORDER BY updated_at DESC NULLS LAST LIMIT 200"
            )
            rows = cur.fetchall()
    except Exception as exc:  # noqa: BLE001 — fall through to discovery
        print(f"diag: key/value config query failed: {type(exc).__name__}")
        conn.rollback()
        return None
    parsed_rows = []
    for key, value in rows:
        if isinstance(value, (str, bytes)):
            try:
                value = json.loads(value)
            except (ValueError, TypeError):
                pass
        parsed_rows.append((key, value))
        if key == "smtp" and isinstance(value, dict) and str(value.get("host") or "").strip():
            if value.get("enabled") is False:
                print("smtp: configured but DISABLED in OpenWebUI — treating as absent")
                return None
            print("smtp: found as config key 'smtp'")
            return value
        smtp = _extract_smtp(value)
        if smtp is not None:
            print(f"smtp: found nested under config key '{key}'")
            return smtp
    # Miss: print names-only diagnostics (key names + value FIELD NAMES —
    # structure, never values) so the next iteration can target the real
    # storage location of the smtp block.
    print(f"diag: key/value config has {len(parsed_rows)} row(s), no smtp block found")
    for key, value in parsed_rows:
        if isinstance(value, dict):
            fields = ",".join(sorted(str(k) for k in value.keys()))[:220] or "-"
            print(f"diag: key '{key}' fields: {fields}")
        elif isinstance(value, list):
            print(f"diag: key '{key}' value: list[{len(value)}]")
        else:
            print(f"diag: key '{key}' value type: {type(value).__name__}")
    return None


def _try_known_schema(conn) -> dict | None:
    """OWUI's documented layout: config(data JSONB) in the default path."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT data FROM config ORDER BY updated_at DESC NULLS LAST LIMIT 1"
            )
            row = cur.fetchone()
    except Exception as exc:  # noqa: BLE001 — fall through to discovery
        print(f"diag: config.data query failed: {type(exc).__name__}")
        conn.rollback()
        return None
    return _extract_smtp(row[0]) if row else None


def fetch_smtp(database_url: str) -> dict | None:
    """Read OpenWebUI's smtp block from its Postgres config storage.

    Tries the documented ``config(data)`` layout first, then the newer
    key/value ``config(key, value)`` layout, then discovers any ``%config%``
    table with a JSON column holding an ``smtp`` block (schema drift
    tolerance; only table/column NAMES are printed, never values).
    Returns the smtp dict, or None when absent/disabled. Raises on connection
    errors (caller maps that to exit 1).
    """
    import psycopg2

    conn = psycopg2.connect(database_url, connect_timeout=15)
    try:
        smtp = _try_known_schema(conn)
        if smtp is not None:
            return smtp
        smtp = _try_key_value_schema(conn)
        if smtp is not None:
            return smtp
        with conn.cursor() as cur:
            cur.execute(
                "SELECT table_schema, table_name, column_name "
                "FROM information_schema.columns "
                "WHERE data_type IN ('jsonb', 'json') AND table_name ILIKE '%config%' "
                "ORDER BY 1, 2 LIMIT 20"
            )
            candidates = cur.fetchall()
        for schema, table, column in candidates:
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f'SELECT "{column}" FROM "{schema}"."{table}" LIMIT 20'
                    )
                    rows = cur.fetchall()
            except Exception as exc:  # noqa: BLE001
                print(f"diag: {schema}.{table}.{column} unreadable: {type(exc).__name__}")
                conn.rollback()
                continue
            for (blob,) in rows:
                blobs = blob if isinstance(blob, list) else [blob]
                for item in blobs:
                    smtp = _extract_smtp(item)
                    if smtp is not None:
                        print(f"smtp: found in {schema}.{table}.{column}")
                        return smtp
        return None
    finally:
        conn.close()


def env_quote(value: str) -> str:
    """Single-quote a value for a compose/bash dotenv line."""
    return "'" + value.replace("'", "'\\''") + "'"


def build_mapping(smtp: dict) -> dict[str, str]:
    """Map OWUI's smtp JSON onto the .env keys the compose file consumes."""
    mapping: dict[str, str] = {}
    host = str(smtp.get("host") or "").strip()
    if host:
        mapping["SMTP_HOST"] = host
    port = str(smtp.get("port") or "").strip()
    if port:
        mapping["SMTP_PORT"] = port
    user = str(smtp.get("user") or "").strip()
    password = str(smtp.get("pass") or "").strip()
    # LibreChat requires BOTH or NEITHER (warns + drops auth otherwise).
    if user and password:
        mapping["SMTP_USERNAME"] = user
        mapping["SMTP_PASSWORD"] = password
    elif user or password:
        print("smtp: WARN — partial credentials (user XOR pass) — copying none")
    from_addr = str(smtp.get("from_address") or smtp.get("from") or "").strip()
    if from_addr:
        mapping["SMTP_FROM"] = from_addr
    from_name = str(smtp.get("from_name") or "").strip()
    if from_name:
        mapping["SMTP_FROM_NAME"] = from_name
    # OWUI tls=true means implicit TLS (465); else STARTTLS (587/25).
    mapping["LIBRECHAT_EMAIL_ENCRYPTION"] = "tls" if smtp.get("tls") else "starttls"
    mapping["LIBRECHAT_ALLOW_PASSWORD_RESET"] = "true"
    return mapping


def update_env(env_file: str, mapping: dict[str, str]) -> tuple[list[str], list[str]]:
    """Append missing keys to env_file. Existing keys always win.

    Returns (added_keys, skipped_keys). Atomic write, mode preserved/600.
    """
    lines: list[str] = []
    existing: set[str] = set()
    if os.path.exists(env_file):
        with open(env_file, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        for line in lines:
            match = KEY_LINE.match(line)
            if match:
                existing.add(match.group(1))
    added: list[str] = []
    skipped: list[str] = []
    block: list[str] = []
    for key, value in mapping.items():
        if key in existing:
            skipped.append(key)
            continue
        block.append(f"{key}={env_quote(value)}")
        added.append(key)
    if block:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append("# --- LibreChat password-reset SMTP (smtp_from_owui.py) ---")
        lines.extend(block)
        tmp = env_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, env_file)
    return added, skipped


def dump_schema_diagnostics(database_url: str) -> None:
    """Print table/column NAMES (never values) to diagnose schema drift."""
    try:
        import psycopg2

        conn = psycopg2.connect(database_url, connect_timeout=15)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT table_schema, table_name FROM information_schema.tables "
                    "WHERE table_name ILIKE '%config%' ORDER BY 1, 2 LIMIT 20"
                )
                for schema, table in cur.fetchall():
                    print(f"diag: table {schema}.{table}")
                cur.execute(
                    "SELECT column_name, data_type FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = 'config' "
                    "ORDER BY ordinal_position"
                )
                cols = cur.fetchall()
                rendered = ", ".join(f"{c}({t})" for c, t in cols) or "<none>"
                print(f"diag: public.config columns: {rendered}")
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001
        print(f"diag: schema introspection failed: {type(exc).__name__}")


def main() -> int:
    database_url = (os.environ.get("DATABASE_URL") or "").strip()
    env_file = os.environ.get("ENV_FILE") or ".env"
    if not database_url:
        print("ERROR: DATABASE_URL is not set", file=sys.stderr)
        return 1
    try:
        smtp = fetch_smtp(database_url)
    except Exception as exc:  # noqa: BLE001 — redact any DSN before printing
        detail = re.sub(
            r"postgresql(?:ql)?://[^@\s]+@", "postgresql://<redacted>@", str(exc)
        )
        print(
            f"ERROR: cannot read OWUI config table: {type(exc).__name__}: {detail}",
            file=sys.stderr,
        )
        dump_schema_diagnostics(database_url)
        return 1
    if smtp is None:
        print("smtp: NOT configured in OpenWebUI — nothing copied (reset stays disabled)")
        return 0
    mapping = build_mapping(smtp)
    added, skipped = update_env(env_file, mapping)
    print(f"smtp: copied {len(added)} key(s) into {env_file}: {', '.join(added) or '-'}")
    print(f"smtp: already present (kept): {', '.join(skipped) or '-'}")
    if "SMTP_HOST" not in added and "SMTP_HOST" not in skipped:
        print("smtp: WARN — no host extracted", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
