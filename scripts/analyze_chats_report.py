#!/usr/bin/env python3
"""Extract m3llm.cafe user chats in a date range, then ask opencode (headless)
to analyze them and open a GitHub issue with improvement conclusions.

Designed to run at regular intervals (cron / systemd timer) to continuously
optimize m3llm based on real user feedback.

Workflow
--------
1. Authenticate as ops@ankaboot.io (OPS_PASSWORD env var or .env key).
2. List all users, exclude internal accounts (Admin, ops, ankaboot) and the
   developer accounts (Badreddine/Badredine/Bader/Zied) by default.
3. For each remaining user, fetch chats updated within [--since, --until].
4. Save each chat as JSON under <workdir>/chats/<chat_id>.json.
5. Write a compact index (<workdir>/index.json) + a human README.
6. Invoke ``opencode run --auto`` in headless mode, attaching the index and
   a prompt that asks it to analyze the chats and open a GitHub issue.
7. After opencode finishes: delete the opencode session (so nothing is
   persisted in its BDD — privacy) and remove the fetched chat JSONs +
   index (use --keep-data to preserve them).

Usage
-----
    python scripts/analyze_chats_report.py \\
        --since 2026-07-01 --until 2026-08-01

    # Default window = last 7 days
    python scripts/analyze_chats_report.py

    # Custom output dir + dry-run (no opencode call)
    python scripts/analyze_chats_report.py --workdir /tmp/m3llm-report --dry-run

    # Keep fetched data on disk after opencode runs (default: deleted)
    python scripts/analyze_chats_report.py --keep-data

Requirements: curl_cffi (HTTP). Date parsing uses stdlib datetime only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

try:
    from curl_cffi import requests as cffi_requests
except ImportError:  # pragma: no cover
    sys.exit("curl_cffi is required: pip install curl_cffi")


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_URL = "https://m3llm.cafe"
API = f"{BASE_URL}/api/v1"
REPO_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = REPO_ROOT / ".env"

# Accounts excluded from analysis by default.
# Internal: Admin (asslema@m3llm.cafe), ops (ops@ankaboot.io),
#           ankaboot (renimdeal@gmail.com).
# Developers: any name containing Badreddine/Badredine/Bader/Zied.
EXCLUDE_NAME_SUBSTRINGS = ("badreddine", "badredine", "bader", "zied")
EXCLUDE_EMAILS = {
    "asslema@m3llm.cafe",      # Admin
    "ops@ankaboot.io",         # ops
    "renimdeal@gmail.com",     # ankaboot
}

OPENCODE_BIN = os.environ.get("OPENCODE_BIN", "opencode")
DEFAULT_SINCE_DAYS = 7

# GitHub issue configuration.
GH_REPO = "ankaboot-source/m3llm"
DEFAULT_ASSIGNEE = "baderdean"
# Title prefix used to search for the previous report issue.
REPORT_TITLE_PREFIX = "Analyse des chats utilisateurs m3llm.cafe"


# ---------------------------------------------------------------------------
# .env parsing (cannot `source` because line 16 has an unquoted `}`)
# ---------------------------------------------------------------------------

def load_env_value(key: str, env_path: Path = ENV_FILE) -> Optional[str]:
    """Read a single key from a dotenv file without sourcing it."""
    if not env_path.exists():
        return None
    pattern = re.compile(rf"^{re.escape(key)}=(.*)$", re.MULTILINE)
    match = pattern.search(env_path.read_text())
    if not match:
        return None
    value = match.group(1).strip()
    # Strip surrounding quotes
    if value and value[0] in "\"'" and value[-1] == value[0]:
        value = value[1:-1]
    return value


# ---------------------------------------------------------------------------
# HTTP helpers (curl_cffi, never requests)
# ---------------------------------------------------------------------------

def make_session() -> cffi_requests.Session:
    return cffi_requests.Session(impersonate="chrome120")


def authenticate(session: cffi_requests.Session, password: str) -> str:
    resp = session.post(
        f"{API}/auths/signin",
        json={"email": "ops@ankaboot.io", "password": password},
        timeout=30,
    )
    resp.raise_for_status()
    token = resp.json().get("token")
    if not token:
        sys.exit("Authentication failed: no token returned")
    return token


def api_get(session: cffi_requests.Session, token: str, path: str) -> Any:
    url = f"{API}/{path.lstrip('/')}"
    resp = session.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=60)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# User + chat collection
# ---------------------------------------------------------------------------

def list_all_users(session: cffi_requests.Session, token: str) -> list[dict]:
    users: list[dict] = []
    page = 1
    while True:
        data = api_get(session, token, f"users/?page={page}")
        if not data or not isinstance(data, dict):
            break
        batch = data.get("users", [])
        users.extend(batch)
        if len(users) >= data.get("total", 0) or not batch:
            break
        page += 1
    return users


def filter_users(users: list[dict]) -> list[dict]:
    kept: list[dict] = []
    for u in users:
        name = (u.get("name") or "").lower()
        email = (u.get("email") or "").lower()
        if email in EXCLUDE_EMAILS:
            continue
        if any(sub in name for sub in EXCLUDE_NAME_SUBSTRINGS):
            continue
        kept.append(u)
    return kept


def list_user_chats(
    session: cffi_requests.Session, token: str, user_id: str
) -> list[dict]:
    """Return chat summaries (id, title, updated_at) for one user."""
    chats: list[dict] = []
    page = 1
    while True:
        batch = api_get(
            session, token, f"chats/list/user/{user_id}?page={page}"
        )
        if not batch:
            break
        chats.extend(batch)
        if len(batch) < 60:  # last page
            break
        page += 1
    return chats


def fetch_chat(
    session: cffi_requests.Session, token: str, chat_id: str
) -> Optional[dict]:
    return api_get(session, token, f"chats/{chat_id}")


# ---------------------------------------------------------------------------
# Date filtering
# ---------------------------------------------------------------------------

def parse_date_arg(s: Optional[str], default_days_ago: int) -> int:
    """Return a unix timestamp (UTC) for the given date string.

    If ``s`` is None, return now - default_days_ago days.
    Accepts YYYY-MM-DD or full ISO 8601.
    """
    if s is None:
        delta = datetime.now(timezone.utc).timestamp() - default_days_ago * 86400
        return int(delta)
    # Normalize to ISO format with timezone for fromisoformat (3.11+).
    # Handle "YYYY-MM-DD" by appending midnight UTC.
    normalized = s if "T" in s or " " in s else f"{s}T00:00:00+00:00"
    normalized = normalized.replace(" ", "T")
    if "+" not in normalized and not normalized.endswith("Z"):
        normalized += "+00:00"
    normalized = normalized.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def in_window(updated_at: int, since_ts: int, until_ts: int) -> bool:
    return since_ts <= updated_at <= until_ts


# ---------------------------------------------------------------------------
# Previous report retrieval (GitHub issue)
# ---------------------------------------------------------------------------

def fetch_previous_report(workdir: Path) -> Optional[Path]:
    """Fetch the body of the most recent previous report issue.

    Searches GitHub issues for a title starting with REPORT_TITLE_PREFIX,
    saves the body to <workdir>/previous_report.md, returns its path.
    Returns None if no previous report is found (first run).
    """
    search = f"{REPORT_TITLE_PREFIX} in:title"
    try:
        r = subprocess.run(
            [
                "gh", "issue", "list",
                "--repo", GH_REPO,
                "--search", search,
                "--state", "all",
                "--limit", "1",
                "--json", "number,body,title",
            ],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0:
            print(f"[analyze] gh issue list failed: {r.stderr.strip()}")
            return None
        import json as _json
        issues = _json.loads(r.stdout) if r.stdout.strip() else []
        if not issues:
            print("[analyze] no previous report issue found (first run)")
            return None
        prev = issues[0]
        body = prev.get("body") or ""
        if not body.strip():
            print(f"[analyze] previous report #{prev.get('number')} has empty body")
            return None
        out = workdir / "previous_report.md"
        out.write_text(
            f"<!-- Previous report: #{prev.get('number')} — {prev.get('title')} -->\n\n"
            f"{body}\n"
        )
        print(f"[analyze] loaded previous report #{prev.get('number')} ({len(body)} chars)")
        return out
    except Exception as e:
        print(f"[analyze] fetch_previous_report failed: {e}")
        return None


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def run(
    since: Optional[str],
    until: Optional[str],
    workdir: Path,
    dry_run: bool,
    keep_data: bool,
    assignee: str,
    opencode_args: list[str],
) -> int:
    since_ts = parse_date_arg(since, DEFAULT_SINCE_DAYS)
    until_ts = parse_date_arg(until, 0) if until else int(
        datetime.now(timezone.utc).timestamp()
    )

    print(
        f"[analyze] window: {datetime.fromtimestamp(since_ts, tz=timezone.utc).isoformat()} "
        f"→ {datetime.fromtimestamp(until_ts, tz=timezone.utc).isoformat()}"
    )

    password = os.environ.get("OPS_PASSWORD") or load_env_value("OPS_PASSWORD")
    if not password:
        sys.exit("OPS_PASSWORD not found in env or .env")

    workdir.mkdir(parents=True, exist_ok=True)
    chats_dir = workdir / "chats"
    if chats_dir.exists():
        shutil.rmtree(chats_dir)
    chats_dir.mkdir(parents=True)

    session = make_session()
    token = authenticate(session, password)
    print("[analyze] authenticated as ops@ankaboot.io")

    users = list_all_users(session, token)
    print(f"[analyze] {len(users)} users total")

    included = filter_users(users)
    print(f"[analyze] {len(included)} users after exclusions")

    index: list[dict] = []
    fetched = 0
    for u in included:
        uid = u["id"]
        summaries = list_user_chats(session, token, uid)
        windowed = [
            c for c in summaries
            if in_window(c.get("updated_at", 0), since_ts, until_ts)
        ]
        if not windowed:
            continue
        for c in windowed:
            full = fetch_chat(session, token, c["id"])
            if full is None:
                continue
            (chats_dir / f"{c['id']}.json").write_text(
                json.dumps(full, ensure_ascii=False)
            )
            index.append({
                "chat_id": c["id"],
                "user_id": uid,
                "user_name": u.get("name"),
                "user_email": u.get("email"),
                "title": c.get("title"),
                "updated_at": c.get("updated_at"),
            })
            fetched += 1
        print(f"[analyze] {u.get('name')}: {len(windowed)} chats in window")

    print(f"[analyze] fetched {fetched} chats total")

    index_path = workdir / "index.json"
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2))

    readme = workdir / "README.md"
    readme.write_text(_readme(since_ts, until_ts, len(included), fetched))

    if fetched == 0:
        print("[analyze] no chats in window — skipping opencode call")
        return 0

    if dry_run:
        print(f"[analyze] dry-run — data in {workdir}. Skipping opencode.")
        return 0

    prev_report = fetch_previous_report(workdir)
    rc = invoke_opencode(workdir, index_path, assignee, prev_report, opencode_args)

    if not keep_data:
        cleanup_data(workdir)
    return rc


# ---------------------------------------------------------------------------
# Cleanup — delete fetched chats + index after analysis
# ---------------------------------------------------------------------------

def cleanup_data(workdir: Path) -> None:
    """Remove the fetched chat JSONs and index after opencode has run.

    Keeps the workdir itself (and README) so the run is still visible in logs.
    """
    chats_dir = workdir / "chats"
    index_path = workdir / "index.json"
    removed = 0
    if chats_dir.exists():
        for f in chats_dir.glob("*.json"):
            f.unlink()
            removed += 1
        chats_dir.rmdir()
    if index_path.exists():
        index_path.unlink()
    print(f"[analyze] cleaned up {removed} chat files + index (use --keep-data to preserve)")


# ---------------------------------------------------------------------------
# opencode headless invocation
# ---------------------------------------------------------------------------

def invoke_opencode(
    workdir: Path,
    index_path: Path,
    assignee: str,
    prev_report: Optional[Path],
    extra_args: list[str],
) -> int:
    prev_clause = ""
    if prev_report and prev_report.exists():
        prev_clause = (
            f" Un fichier previous_report.md est attaché : il contient le "
            f"rapport précédent. Compare les nouvelles observations avec ce "
            f"rapport — identifie ce qui a été corrigé depuis, ce qui "
            f"persiste, et les nouvelles tendances. Mentionne explicitement "
            f"l'évolution par rapport au rapport précédent dans ton issue."
        )
    prompt = (
        "Tu es l'orchestrateur du projet m3llm. Analyse les chats utilisateurs "
        "récents (fichiers JSON dans le dossier chats/ attaché, index dans "
        "index.json) pour identifier des pistes d'amélioration concrètes du "
        "produit m3llm.cafe : bugs récurrents, outils sous-utilisés, sujets "
        "mal couverts, comportements du modèle à corriger, suggestions de "
        "prompt, etc. Ensuite, crée une issue GitHub sur le dépôt "
        f"{GH_REPO} avec un rapport structuré (titre, résumé, "
        "conclusions numérotées, données chiffrées, questions ouvertes). "
        f"Assigne cette issue à l'utilisateur GitHub @{assignee} via "
        f"`gh issue create --assignee {assignee}`. "
        "Travaille en autonomie, ne pose pas de questions dans le tchat. "
        "N'inclus JAMAIS le contenu privé des utilisateurs dans l'issue — "
        f"seulement des agrégats et statistiques.{prev_clause}"
    )
    session_title = f"m3llm chat report {datetime.now(timezone.utc).date()}"
    files = [str(index_path)]
    if prev_report and prev_report.exists():
        files.append(str(prev_report))
    cmd = [
        OPENCODE_BIN, "run",
        "--auto",
        "--title", session_title,
        "--dir", str(workdir),
        *sum([["-f", f] for f in files], []),
        *extra_args,
        prompt,
    ]
    print(f"[analyze] invoking opencode with {len(files)} file(s) attached ...")
    result = subprocess.run(cmd, cwd=str(workdir))
    # Delete the opencode session so nothing is persisted in its BDD
    # (privacy: user chat content was attached to the prompt). We find the
    # session by the title we set, since --format json output is unreliable
    # in headless mode.
    delete_opencode_session_by_title(session_title)
    return result.returncode


def delete_opencode_session_by_title(title: str) -> None:
    """Find the most recent opencode session matching ``title`` and delete it.

    Falls back to extracting a session id from JSON stdout if provided via
    the OPENCODE_SESSION_ID env var (for advanced users).
    """
    env_sid = os.environ.get("OPENCODE_SESSION_ID")
    if env_sid:
        _delete_one_session(env_sid)
        return
    try:
        r = subprocess.run(
            [OPENCODE_BIN, "session", "list"],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0:
            print(f"[analyze] opencode session list failed: {r.stderr.strip()}")
            return
        sid = _find_session_id_by_title(r.stdout, title)
        if sid:
            _delete_one_session(sid)
        else:
            print(f"[analyze] no opencode session found with title '{title}' to delete")
    except Exception as e:
        print(f"[analyze] opencode session cleanup failed: {e}")


def _find_session_id_by_title(list_stdout: str, title: str) -> Optional[str]:
    """Parse `opencode session list` table output for a session matching title.

    The table has a header row then rows like:
        ses_xxx  <title>  <updated>
    We match the first row whose title column equals ``title``.
    """
    for line in list_stdout.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("Session ID") or stripped.startswith("─"):
            continue
        # Session ids look like ses_xxxxxxxxxxxx
        if not stripped.startswith("ses_"):
            continue
        parts = stripped.split(None, 2)
        if len(parts) < 2:
            continue
        sid = parts[0]
        row_title = parts[1]
        if row_title == title:
            return sid
    return None


def _delete_one_session(session_id: str) -> None:
    try:
        r = subprocess.run(
            [OPENCODE_BIN, "session", "delete", session_id],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode == 0:
            print(f"[analyze] deleted opencode session {session_id} (no BDD persistence)")
        else:
            print(f"[analyze] could not delete opencode session {session_id}: {r.stderr.strip()}")
    except Exception as e:
        print(f"[analyze] opencode session delete failed: {e}")


# ---------------------------------------------------------------------------
# README template
# ---------------------------------------------------------------------------

def _readme(since_ts: int, until_ts: int, n_users: int, n_chats: int) -> str:
    since_dt = datetime.fromtimestamp(since_ts, tz=timezone.utc)
    until_dt = datetime.fromtimestamp(until_ts, tz=timezone.utc)
    return f"""# m3llm chat report — {since_dt.date()} → {until_dt.date()}

Generated by `scripts/analyze_chats_report.py`.

- Users analyzed: {n_users} (internal + developer accounts excluded)
- Chats in window: {n_chats}
- Window: {since_dt.isoformat()} → {until_dt.isoformat()}

## Files

- `index.json` — chat index with user metadata
- `chats/<chat_id>.json` — full chat content (OWUI ChatResponse format)

## Chat structure

- `chat.history.messages` is a dict keyed by message UUID.
- Assistant visible text is in `output` blocks of type `message` →
  `content` is an array of `{{type: "output_text", text: "..."}}`.
- Tool calls: `output` blocks of type `function_call`.
- Tool results: `output` blocks of type `function_call_output`.
"""


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    p = argparse.ArgumentParser(
        description="Extract m3llm.cafe chats in a date window, then ask opencode (headless) to open a GitHub issue."
    )
    p.add_argument("--since", help="Start date (YYYY-MM-DD). Default: 7 days ago.")
    p.add_argument("--until", help="End date (YYYY-MM-DD). Default: now.")
    p.add_argument(
        "--workdir",
        default="/tmp/m3llm-report",
        help="Working directory for fetched chats + index (default: /tmp/m3llm-report).",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch chats but do not invoke opencode.",
    )
    p.add_argument(
        "--keep-data",
        action="store_true",
        help="Keep fetched chat JSONs + index after opencode runs (default: delete them).",
    )
    p.add_argument(
        "--assignee",
        default=DEFAULT_ASSIGNEE,
        help=f"GitHub username to assign the created issue to (default: {DEFAULT_ASSIGNEE}).",
    )
    p.add_argument(
        "--opencode-arg",
        action="append",
        default=[],
        dest="opencode_args",
        help="Extra args passed to `opencode run` (e.g. -m provider/model).",
    )
    args = p.parse_args()
    return run(
        since=args.since,
        until=args.until,
        workdir=Path(args.workdir),
        dry_run=args.dry_run,
        keep_data=args.keep_data,
        assignee=args.assignee,
        opencode_args=args.opencode_args,
    )


if __name__ == "__main__":
    raise SystemExit(main())
