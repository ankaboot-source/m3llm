#!/usr/bin/env python3
"""One-shot OpenWebUI (Postgres) -> LibreChat (MongoDB) account migration.

Migrates ACCOUNTS ONLY. Chats, files, prompts and other OpenWebUI content are
out of scope.

The script is designed to run as a compose one-shot service inside a
``python:3.12-alpine`` container on the production server. It reads:

* ``DATABASE_URL`` -- OpenWebUI Postgres URI (Supabase stack).
* ``MONGO_URI``    -- LibreChat MongoDB URI, including the database name
  (e.g. ``mongodb://mongodb:27017/LibreChat``).
* ``DRY_RUN``      -- defaults to ``"1"``. Writes ONLY when set to
  ``0``, ``false`` or ``no`` (case-insensitive).

CLI::

    python migrate_users.py            # dry-run (default)
    python migrate_users.py --execute  # same as DRY_RUN=0
    python migrate_users.py --limit 10 --verbose

Exit codes: ``0`` on success/dry-run, ``1`` on connection or schema failure.

All transform helpers at module level are pure and stdlib-only so the offline
test suite can import this file without ``psycopg2``/``pymongo``/``bson``
installed. Third-party imports live inside the I/O functions.
"""

import argparse
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Optional

# ---------------------------------------------------------------------------
# Schema knowledge -- OpenWebUI v0.11.0
# ---------------------------------------------------------------------------

#: Columns that must exist on the OpenWebUI ``user`` table.
REQUIRED_USER_COLUMNS = ("id", "email", "name", "role", "created_at")

#: Columns we use when present. ``last_active_at`` exists but is not needed
#: for the LibreChat user document.
OPTIONAL_USER_COLUMNS = ("username", "profile_image_url", "oauth")

#: Columns we use from the OpenWebUI ``auth`` table when present.
OPTIONAL_AUTH_COLUMNS = ("password", "active")

#: LibreChat collection that stores users.
USERS_COLLECTION = "users"

# Skip reasons used both internally and in the report.
SKIP_PENDING = "pending-role"
SKIP_INACTIVE = "inactive-auth"
SKIP_NO_PASSWORD = "local-no-password"
SKIP_EMPTY_EMAIL = "empty-email"
SKIP_EXISTING = "existing"

SKIP_ORDER = (
    SKIP_PENDING,
    SKIP_INACTIVE,
    SKIP_NO_PASSWORD,
    SKIP_EMPTY_EMAIL,
    SKIP_EXISTING,
)

SKIP_LABELS = {
    SKIP_PENDING: "pending role",
    SKIP_INACTIVE: "inactive auth",
    SKIP_NO_PASSWORD: "local without password",
    SKIP_EMPTY_EMAIL: "empty email",
    SKIP_EXISTING: "already in LibreChat",
}

PASSWORD_HASH_PREFIX = "$2"
USERNAME_MAX_LENGTH = 50
INSERT_BATCH_SIZE = 200

_CREDENTIAL_RE = re.compile(
    r"(?P<prefix>[a-zA-Z][a-zA-Z0-9+.\-]*://)"
    r"(?P<user>[^:/@\s]+):"
    r"(?P<password>[^@\s]*)@"
)


class SchemaError(RuntimeError):
    """The source schema cannot satisfy the migration."""


class MigrationError(RuntimeError):
    """The migration cannot proceed (connection, write, configuration)."""


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------


def redact_uri(uri: Any) -> str:
    """Redact ``user:password@`` credentials in a connection URI.

    Used for every URI or error message echoed to stdout/stderr. Password
    hashes are never printed at all.
    """

    if uri is None:
        return ""
    return _CREDENTIAL_RE.sub(
        lambda match: f"{match.group('prefix')}{match.group('user')}:***@",
        str(uri),
    )


def normalize_email(value: Any) -> str:
    """Return the canonical email form used by LibreChat (trimmed, lowercase)."""

    if value is None:
        return ""
    return str(value).strip().lower()


def ascii_slug(value: Any) -> str:
    """Lowercase ASCII slug: runs of ``[a-z0-9]`` joined with ``-``.

    Non-ASCII text (for example an Arabic-only display name) produces an
    empty string; callers fall back to the email local part.
    """

    if value is None:
        return ""
    return re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")


def text_tokens(value: Any) -> list[str]:
    """Reproduce LibreChat's ``nameTokens``/``usernameTokens``.

    Lowercase, split on non-alphanumeric runs, drop empties, dedupe while
    preserving first-seen order.

    Verified samples: ``"E2E Tester"`` -> ``["e2e", "tester"]``,
    ``"e2etester"`` -> ``["e2etester"]``.
    """

    if value is None:
        return []
    tokens: list[str] = []
    seen: set[str] = set()
    for token in re.split(r"[^a-z0-9]+", str(value).lower()):
        if token and token not in seen:
            seen.add(token)
            tokens.append(token)
    return tokens


def email_tokens(value: Any) -> list[str]:
    """Reproduce LibreChat's ``emailTokens``.

    The full lowercased address comes first, followed by its alphanumeric
    components. Verified sample: ``"e2e@m3llm.test"`` ->
    ``["e2e@m3llm.test", "e2e", "m3llm", "test"]``.
    """

    email = normalize_email(value)
    if not email:
        return []
    tokens = [email]
    seen = {email}
    for token in text_tokens(email):
        if token not in seen:
            seen.add(token)
            tokens.append(token)
    return tokens


def parse_oauth(value: Any) -> dict[str, Any]:
    """Return the OpenWebUI OAuth mapping from a dict or JSON string.

    Malformed values degrade to ``{}`` so a single bad row cannot abort the
    migration. A missing ``oauth`` column means an empty mapping, i.e. every
    user is treated as local.
    """

    if value is None:
        return {}
    if isinstance(value, Mapping):
        return dict(value)
    if isinstance(value, (bytes, bytearray)):
        try:
            value = value.decode("utf-8")
        except UnicodeDecodeError:
            return {}
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return {}
        try:
            parsed = json.loads(text)
        except (TypeError, ValueError):
            return {}
        if isinstance(parsed, Mapping):
            return dict(parsed)
    return {}


def extract_google_sub(oauth: Any) -> Optional[str]:
    """Extract ``oauth['google']['sub']`` from a mapping or JSON string.

    Confirmed OpenWebUI shape: ``{"google": {"sub": "<google subject>"}}``.
    Some deployments double-encode ``oauth['google']`` as JSON; both forms are
    accepted.
    """

    oauth_map = parse_oauth(oauth)
    google = oauth_map.get("google")
    if isinstance(google, str):
        parsed = parse_oauth(google)
        if not parsed:
            return None
        google = parsed
    if not isinstance(google, Mapping):
        return None
    sub = google.get("sub")
    if sub is None:
        return None
    sub_text = str(sub).strip()
    return sub_text or None


def derive_username(
    explicit: Any,
    name: Any,
    email: str,
    max_length: int = USERNAME_MAX_LENGTH,
) -> str:
    """Pick the LibreChat username: explicit -> ASCII slug -> email local part."""

    candidate = ""
    if explicit is not None:
        candidate = str(explicit).strip()
    if not candidate:
        candidate = ascii_slug(name)
    if not candidate:
        candidate = email.split("@", 1)[0] if "@" in email else email
    candidate = candidate.strip()
    return candidate[:max_length]


def filter_avatar(value: Any) -> Optional[str]:
    """Keep absolute http(s) avatars; drop data-URIs and relative paths."""

    if isinstance(value, str) and value.startswith("http"):
        return value
    return None


def epoch_ms_to_datetime(value: Any, now: Optional[datetime] = None) -> datetime:
    """Convert OpenWebUI's bigint epoch milliseconds to aware UTC datetime.

    Falls back to ``now`` (UTC) when ``created_at`` is missing or unusable.
    """

    fallback = now or datetime.now(timezone.utc)
    if fallback.tzinfo is None:
        fallback = fallback.replace(tzinfo=timezone.utc)
    else:
        fallback = fallback.astimezone(timezone.utc)

    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    try:
        milliseconds = int(value)
    except (TypeError, ValueError):
        return fallback
    if milliseconds <= 0:
        return fallback
    try:
        return datetime.fromtimestamp(milliseconds / 1000.0, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return fallback


def _row_get(row: Any, key: str, default: Any = None) -> Any:
    if row is None:
        return default
    try:
        return row.get(key, default)
    except AttributeError:
        return default


def _active_is_false(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return value == 0
    if isinstance(value, str):
        return value.strip().lower() in {"0", "false", "f", "no", "n"}
    return False


def _auth_password(row: Any, auth_row: Any) -> Any:
    if auth_row is not None:
        return _row_get(auth_row, "password")
    # Convenience for callers that pass the joined row instead of a separate
    # auth mapping. The OpenWebUI ``user`` table has no ``password`` column.
    return _row_get(row, "password")


def _auth_active(row: Any, auth_row: Any) -> Any:
    if auth_row is not None:
        return _row_get(auth_row, "active")
    return _row_get(row, "auth_active")


def _valid_bcrypt(value: Any) -> Optional[str]:
    if isinstance(value, str) and value.startswith(PASSWORD_HASH_PREFIX):
        return value
    return None


@dataclass(frozen=True)
class UserPlan:
    """Classification of one OpenWebUI row before MongoDB insertion."""

    email: str
    source_role: str
    provider: str
    role: Optional[str]
    username: str
    display_name: str
    avatar: Optional[str]
    created_at: datetime
    google_id: Optional[str] = None
    password: Optional[str] = field(default=None, repr=False)
    skip_reason: Optional[str] = None

    @property
    def migratable(self) -> bool:
        return self.skip_reason is None


def plan_user(
    row: Any,
    auth_row: Any = None,
    *,
    now: Optional[datetime] = None,
) -> UserPlan:
    """Apply every skip rule and derive the target account fields.

    ``row`` is a mapping with the OpenWebUI ``user`` columns. ``auth_row`` is a
    mapping with ``password``/``active`` from the OpenWebUI ``auth`` table, or
    ``None`` when that table (or its columns) is unavailable.
    """

    email = normalize_email(_row_get(row, "email"))
    raw_role = _row_get(row, "role")
    source_role = "" if raw_role is None else str(raw_role).strip().lower()

    oauth = parse_oauth(_row_get(row, "oauth"))
    google_id = extract_google_sub(oauth)
    provider = "google" if google_id else "local"

    password = _valid_bcrypt(_auth_password(row, auth_row))
    name = _row_get(row, "name")
    display_name = "" if name is None else str(name).strip()
    username = derive_username(_row_get(row, "username"), name, email)
    avatar = filter_avatar(_row_get(row, "profile_image_url"))
    created_at = epoch_ms_to_datetime(_row_get(row, "created_at"), now=now)

    skip_reason: Optional[str] = None
    if not email:
        skip_reason = SKIP_EMPTY_EMAIL
    elif source_role == "pending":
        skip_reason = SKIP_PENDING
    elif _active_is_false(_auth_active(row, auth_row)):
        skip_reason = SKIP_INACTIVE
    elif provider == "local" and password is None:
        skip_reason = SKIP_NO_PASSWORD

    if skip_reason == SKIP_PENDING:
        role: Optional[str] = None
    elif source_role == "admin":
        role = "ADMIN"
    else:
        # OpenWebUI's default role is "user"; unknown roles are safest as USER.
        role = "USER"

    return UserPlan(
        email=email,
        source_role=source_role,
        provider=provider,
        role=role,
        username=username,
        display_name=display_name,
        avatar=avatar,
        created_at=created_at,
        google_id=google_id,
        password=password,
        skip_reason=skip_reason,
    )


def _default_id_factory() -> Any:
    """Create a MongoDB ObjectId, importing bson only when actually needed."""

    from bson import ObjectId

    return ObjectId()


def build_user_doc(
    row: Any,
    auth_row: Any = None,
    id_factory: Optional[Callable[[], Any]] = None,
) -> Optional[dict[str, Any]]:
    """Build the LibreChat ``users`` document for one source row.

    Returns ``None`` when the row must be skipped (pending/inactive/local
    without a bcrypt password/empty email). The caller supplies ``id_factory``
    so offline tests never need ``bson``.
    """

    plan = plan_user(row, auth_row)
    if plan.skip_reason is not None:
        return None

    factory = id_factory or _default_id_factory
    name = plan.display_name or plan.username

    doc: dict[str, Any] = {
        "_id": factory(),
        "name": name,
        "username": plan.username,
        "email": plan.email,
        "emailVerified": True,
        "avatar": plan.avatar,
        "provider": plan.provider,
        "role": plan.role,
        "plugins": [],
        "twoFactorEnabled": False,
        "termsAccepted": False,
        "backupCodes": [],
        "favorites": [],
        "skillStates": {},
        "pinnedOrder": [],
        "personalization": {
            "memories": True,
            "statefulCodeEnvironment": "user",
        },
        "__v": 0,
        "createdAt": plan.created_at,
        "updatedAt": plan.created_at,
        "nameTokens": text_tokens(name),
        "emailTokens": email_tokens(plan.email),
        "usernameTokens": text_tokens(plan.username),
    }
    if plan.provider == "google" and plan.google_id:
        doc["googleId"] = plan.google_id
    if plan.password:
        # Google accounts may legitimately keep the bcrypt hash as well.
        doc["password"] = plan.password
    return doc


# ---------------------------------------------------------------------------
# Source SQL construction
# ---------------------------------------------------------------------------


def build_source_query(
    user_columns: Sequence[str] | set[str],
    auth_columns: Sequence[str] | set[str],
) -> tuple[str, bool]:
    """Build a SELECT using only columns that exist in the source schema.

    Returns ``(sql, uses_auth)``. ``uses_auth`` is true when the query joins
    the ``auth`` table; the I/O layer then passes a separate auth mapping to
    :func:`plan_user`.

    Raises :class:`SchemaError` if a required ``user`` column is missing.
    """

    present_user = set(user_columns)
    present_auth = set(auth_columns)

    missing = [col for col in REQUIRED_USER_COLUMNS if col not in present_user]
    if missing:
        raise SchemaError(
            '"user" table is missing required column(s): ' + ", ".join(missing)
        )

    select_parts = [f'u."{col}"' for col in REQUIRED_USER_COLUMNS]
    for col in OPTIONAL_USER_COLUMNS:
        if col in present_user:
            select_parts.append(f'u."{col}"')

    uses_auth = bool(set(OPTIONAL_AUTH_COLUMNS) & present_auth)
    if uses_auth:
        if "password" in present_auth:
            select_parts.append('a."password"')
        if "active" in present_auth:
            select_parts.append('a."active" AS auth_active')
        from_clause = 'FROM "user" u LEFT JOIN "auth" a ON a.id = u.id'
    else:
        from_clause = 'FROM "user" u'

    sql = "SELECT " + ", ".join(select_parts) + " " + from_clause
    return sql, uses_auth


# ---------------------------------------------------------------------------
# I/O -- third-party imports are deliberately local
# ---------------------------------------------------------------------------


def _read_source_columns(cursor: Any) -> dict[str, set[str]]:
    cursor.execute(
        """
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE table_schema = ANY (current_schemas(false))
          AND table_name IN ('user', 'auth')
        """
    )
    columns: dict[str, set[str]] = {"user": set(), "auth": set()}
    for row in cursor.fetchall():
        table_name = row["table_name"]
        columns.setdefault(table_name, set()).add(row["column_name"])
    return columns


def _load_existing_emails(users: Any) -> set[str]:
    existing: set[str] = set()
    for doc in users.find({}, {"email": 1}):
        email = normalize_email(doc.get("email"))
        if email:
            existing.add(email)
    return existing


def _insert_documents(users: Any, docs: list[dict[str, Any]]) -> tuple[int, int]:
    """Insert documents with ``ordered=False``; return ``(inserted, duplicates)``.

    A concurrently-created LibreChat account is counted as an existing account,
    never updated or deleted. Any other write error aborts the migration.
    """

    from pymongo.errors import BulkWriteError, DuplicateKeyError

    inserted = 0
    duplicates = 0
    for start in range(0, len(docs), INSERT_BATCH_SIZE):
        batch = docs[start : start + INSERT_BATCH_SIZE]
        try:
            result = users.insert_many(batch, ordered=False)
            inserted += len(result.inserted_ids)
            continue
        except DuplicateKeyError:
            # PyMongo raises DuplicateKeyError instead of BulkWriteError when
            # ordered=False and exactly one document collided.
            pass
        except BulkWriteError as exc:
            details = exc.details or {}
            write_errors = details.get("writeErrors") or []
            if not write_errors:
                raise MigrationError("bulk insert failed without per-document errors")
            non_duplicates = [
                err for err in write_errors if err.get("code") != 11000
            ]
            if non_duplicates:
                message = non_duplicates[0].get("errmsg") or "unknown write error"
                raise MigrationError(f"insert failed: {message}") from exc

        # Count what actually landed. This is race-safe and also covers the
        # single-DuplicateKeyError case where PyMongo gives no details.
        batch_ids = [doc["_id"] for doc in batch]
        present = users.count_documents({"_id": {"$in": batch_ids}})
        inserted += present
        duplicates += len(batch) - present

    return inserted, duplicates


def _writes_enabled(value: Any) -> bool:
    if value is None:
        return False
    return str(value).strip().lower() in {"0", "false", "no"}


def _report_mode(dry_run: bool) -> str:
    if dry_run:
        return "DRY-RUN (no writes; set DRY_RUN=0 or use --execute)"
    return "EXECUTE"


def _verbose_line(plan: UserPlan, skip_reason: Optional[str]) -> str:
    role = plan.source_role or "-"
    reason = SKIP_LABELS.get(skip_reason or "", skip_reason or "")
    suffix = f" skip={reason}" if reason else ""
    return (
        f"  - {plan.email or '<no-email>'} provider={plan.provider} "
        f"role={role}{suffix}"
    )


def run_migration(
    database_url: str,
    mongo_uri: str,
    *,
    dry_run: bool,
    limit: Optional[int],
    verbose: bool,
) -> int:
    """Connect, transform, report and (when enabled) insert."""

    import psycopg2
    from psycopg2.extras import RealDictCursor
    from pymongo import MongoClient

    stats = {"skipped": {reason: 0 for reason in SKIP_ORDER}, "google": 0,
             "local": 0, "admins": 0}

    pg_conn = None
    mongo_client = None
    try:
        pg_conn = psycopg2.connect(database_url)
        mongo_client = MongoClient(mongo_uri, serverSelectionTimeoutMS=10000)
        db = mongo_client.get_default_database()
        users = db[USERS_COLLECTION]

        with pg_conn.cursor(cursor_factory=RealDictCursor) as cursor:
            columns = _read_source_columns(cursor)
            if not columns.get("user"):
                raise SchemaError('source table "user" not found')
            if not columns.get("auth"):
                # No auth table: every row is treated as local and will be
                # skipped unless OAuth proves a Google identity.
                pass

            source_sql, uses_auth = build_source_query(
                columns["user"], columns.get("auth", set())
            )

            cursor.execute('SELECT COUNT(*) AS n FROM "user"')
            source_total = int(cursor.fetchone()["n"])

            if limit is not None:
                cursor.execute(
                    source_sql + ' ORDER BY u."created_at" ASC LIMIT %s',
                    (limit,),
                )
            else:
                cursor.execute(source_sql)
            rows = [dict(row) for row in cursor.fetchall()]

        existing_emails = _load_existing_emails(users)

        docs: list[dict[str, Any]] = []
        for row in rows:
            if uses_auth:
                auth_row = {
                    "password": row.get("password"),
                    "active": row.get("auth_active"),
                }
            else:
                auth_row = None

            plan = plan_user(row, auth_row)
            if plan.skip_reason is not None:
                stats["skipped"][plan.skip_reason] += 1
                if verbose:
                    print(_verbose_line(plan, plan.skip_reason))
                continue

            if plan.email in existing_emails:
                stats["skipped"][SKIP_EXISTING] += 1
                if verbose:
                    print(_verbose_line(plan, SKIP_EXISTING))
                continue

            doc = build_user_doc(row, auth_row)
            if doc is None:  # defensive: plan and build must agree
                raise MigrationError(
                    f"transform mismatch for {plan.email or '<no-email>'}"
                )
            docs.append(doc)
            stats[plan.provider] += 1
            if plan.role == "ADMIN":
                stats["admins"] += 1
            if verbose:
                print(_verbose_line(plan, None))

        print("OpenWebUI -> LibreChat account migration")
        print(f"Mode: {_report_mode(dry_run)}")
        print(f"Source: {redact_uri(database_url)}")
        print(f"Target: {redact_uri(mongo_uri)} (collection: {USERS_COLLECTION})")
        limit_note = ""
        if limit is not None:
            limit_note = f" (scanned first {len(rows)})"
        print(f"Source users total: {source_total}{limit_note}")
        print("Skipped:")
        for reason in SKIP_ORDER:
            print(f"  {SKIP_LABELS[reason]}: {stats['skipped'][reason]}")
        print(
            f"To migrate: {len(docs)} "
            f"(google: {stats['google']}, local: {stats['local']})"
        )
        print(f"Admins to migrate: {stats['admins']}")

        if dry_run:
            print("Dry-run: nothing written. Re-run with --execute or DRY_RUN=0.")
            return 0

        users_before = users.count_documents({})
        inserted, duplicates = _insert_documents(users, docs)
        users_after = users.count_documents({})
        print(f"Inserted: {inserted}")
        if duplicates:
            print(
                f"Duplicate emails created concurrently (counted as existing): "
                f"{duplicates}"
            )
        print(f"LibreChat users before/after: {users_before} -> {users_after}")
        return 0
    finally:
        if pg_conn is not None:
            try:
                pg_conn.close()
            except Exception:  # pragma: no cover - close best effort
                pass
        if mongo_client is not None:
            try:
                mongo_client.close()
            except Exception:  # pragma: no cover - close best effort
                pass


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Migrate OpenWebUI accounts (Postgres) to LibreChat (MongoDB). "
            "Chats are not migrated."
        )
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="write to LibreChat (same as DRY_RUN=0)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        metavar="N",
        help="process at most N source users",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="print one line per source user",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be a positive integer")

    database_url = (os.environ.get("DATABASE_URL") or "").strip()
    mongo_uri = (os.environ.get("MONGO_URI") or "").strip()
    if not database_url:
        print("ERROR: DATABASE_URL is not set", file=sys.stderr)
        return 1
    if not mongo_uri:
        print("ERROR: MONGO_URI is not set", file=sys.stderr)
        return 1

    dry_run = not _writes_enabled(os.environ.get("DRY_RUN", "1"))
    if args.execute:
        dry_run = False

    try:
        return run_migration(
            database_url,
            mongo_uri,
            dry_run=dry_run,
            limit=args.limit,
            verbose=args.verbose,
        )
    except SchemaError as exc:
        print(f"ERROR: source schema: {redact_uri(str(exc))}", file=sys.stderr)
        return 1
    except MigrationError as exc:
        print(f"ERROR: migration failed: {redact_uri(str(exc))}", file=sys.stderr)
        return 1
    except Exception as exc:  # connection errors, Mongo configuration, ...
        print(
            f"ERROR: {type(exc).__name__}: {redact_uri(str(exc))}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
