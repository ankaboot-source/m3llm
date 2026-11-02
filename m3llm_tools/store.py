"""Rung-3 store framework: local SQLite + FTS5 mirrors (Contract: store.py).

``ToolStore`` is the base class every tool store subclasses (registry lives in
``m3llm_tools.stores``). Subclasses declare DDL via ``schema()`` and wire the
generic sync/search machinery through the class constants ``SYNC_TABLE``,
``SYNC_KEY``, ``FTS_TABLE``, ``CONTENT_TABLE`` and ``FILTER_COLUMNS``.

Design notes:
- FTS5 tables are external-content (``content=<table>, content_rowid=id``) and
  kept fresh by triggers generated with :func:`fts_sync_triggers`.
- ``sync`` drives the provider's async ``fetch`` from sync code: when no event
  loop is running it uses ``asyncio.run``; when called from inside a running
  loop (pytest-asyncio, MCP server) the drain runs in a one-shot worker thread
  with its own loop, so both fixture and live (network) providers work.
- ``sql`` is defense-in-depth read-only: a textual SELECT/WITH single-statement
  guard (UsageError, exit 2) plus a ``mode=ro`` SQLite connection.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import socket
import sqlite3
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, Self, runtime_checkable

from m3llm_tools.exceptions import NotFoundError, UsageError

logger = logging.getLogger(__name__)

__all__ = [
    "FixtureProvider",
    "SyncProvider",
    "SyncReport",
    "ToolStore",
    "fts_sync_triggers",
    "get_store",
    "store_dir",
    "utc_now_iso",
]

_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_ALLOWED_SQL_PREFIXES = ("SELECT", "WITH")
_LINE_COMMENT_RE = re.compile(r"--[^\n]*")
_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)

SYNC_META_DDL = (
    "CREATE TABLE IF NOT EXISTS sync_meta ("
    " board TEXT PRIMARY KEY, cursor TEXT, last_sync TEXT)"
)


def utc_now_iso() -> str:
    """Current UTC time, ISO-8601, second precision."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def store_dir() -> Path:
    """Root directory for tool stores; override with ``M3LLM_STORE_DIR``."""
    return Path(
        os.environ.get("M3LLM_STORE_DIR", "~/.local/share/m3llm")
    ).expanduser()


def fts_sync_triggers(content: str, fts: str, columns: list[str]) -> list[str]:
    """DDL keeping an external-content FTS5 table in sync with ``content``
    via AFTER INSERT/DELETE/UPDATE triggers (``content_rowid=id`` assumed)."""
    cols = ", ".join(columns)
    new_vals = ", ".join(f"new.{c}" for c in columns)
    old_vals = ", ".join(f"old.{c}" for c in columns)
    return [
        (
            f"CREATE TRIGGER IF NOT EXISTS {fts}_ai AFTER INSERT ON {content} BEGIN"
            f" INSERT INTO {fts}(rowid, {cols}) VALUES (new.id, {new_vals}); END"
        ),
        (
            f"CREATE TRIGGER IF NOT EXISTS {fts}_ad AFTER DELETE ON {content} BEGIN"
            f" INSERT INTO {fts}({fts}, rowid, {cols})"
            f" VALUES('delete', old.id, {old_vals}); END"
        ),
        (
            f"CREATE TRIGGER IF NOT EXISTS {fts}_au AFTER UPDATE ON {content} BEGIN"
            f" INSERT INTO {fts}({fts}, rowid, {cols})"
            f" VALUES('delete', old.id, {old_vals});"
            f" INSERT INTO {fts}(rowid, {cols}) VALUES (new.id, {new_vals}); END"
        ),
    ]


@dataclass
class SyncReport:
    """Outcome of one :meth:`ToolStore.sync` run."""

    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    cursor: str = ""


@runtime_checkable
class SyncProvider(Protocol):
    """Async row source consumed by :meth:`ToolStore.sync`.

    ``cursor`` is the store-persisted resume point (None on first sync).
    Providers MAY expose ``source`` (sync_meta key) and update ``cursor``
    as they yield; ``sync`` reads both back by duck typing.
    """

    async def fetch(self, cursor: str | None) -> AsyncIterator[dict]: ...


class FixtureProvider:
    """Loads ``list[dict]`` from a JSON file; cursor = ``str(index)``.

    ``fetch(cursor)`` resumes at ``int(cursor)``; ``self.cursor`` tracks the
    index just past the last yielded row, so a second sync over the same
    fixture fetches nothing (incremental, zero duplicates).
    """

    def __init__(self, path: Path, *, source: str = ""):
        self.path = Path(path)
        self.source = source
        self.cursor: str | None = None

    def _rows(self) -> list[dict]:
        if not self.path.exists():
            raise NotFoundError(
                f"fixture file not found: {self.path}", offending=str(self.path)
            )
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise UsageError(
                f"fixture is not valid JSON: {self.path}: {exc}",
                offending=str(self.path),
            ) from exc
        if not isinstance(data, list):
            raise UsageError(
                f"fixture must be a JSON list of objects: {self.path}",
                hint="top-level value has to be [ {...}, ... ]",
                offending=str(self.path),
            )
        return data

    async def fetch(self, cursor: str | None = None) -> AsyncIterator[dict]:
        rows = self._rows()
        try:
            start = int(cursor) if cursor else 0
        except ValueError:
            raise UsageError(
                f"invalid fixture cursor: {cursor!r}",
                hint="fixture cursors are row indexes ('0', '1', ...)",
                offending="cursor",
            ) from None
        start = max(0, min(start, len(rows)))
        self.cursor = str(start)
        for index in range(start, len(rows)):
            self.cursor = str(index + 1)
            yield rows[index]


def _drain_manual(agen: AsyncIterator[dict]) -> list[dict]:
    """Loop-free drain for providers that never suspend on real IO
    (FixtureProvider). Used when an event loop cannot even be created —
    e.g. the AC-11 offline proof monkeypatches ``socket.socket``, which
    asyncio itself needs for its self-pipe."""
    rows: list[dict] = []
    while True:
        item = agen.__anext__()
        try:
            suspended = item.send(None)
        except StopIteration as stop:
            rows.append(stop.value)
            continue
        except StopAsyncIteration:
            return rows
        del suspended
        raise UsageError(
            "sync provider suspended on real IO but no event loop is available",
            hint="network-bound providers need a working asyncio loop "
            "(socket support); use a fixture provider offline",
        )


def _drain(agen: AsyncIterator[dict]) -> list[dict]:
    """Collect an async iterator from sync code, inside or outside a loop."""

    async def _collect() -> list[dict]:
        return [row async for row in agen]

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        pass
    else:
        # Inside a running loop (pytest-asyncio auto mode, MCP handler):
        # drain in a worker thread with its own event loop so even
        # network-bound providers work without nested-loop errors.
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, _collect()).result()
    try:
        left, right = socket.socketpair()
    except Exception:  # noqa: BLE001 - any socketpair failure means "no loop"
        # An event loop cannot even be built (its self-pipe needs sockets) —
        # e.g. the AC-11 offline proof blocks socket.socket. Fall back to the
        # loop-free manual drain (fixture providers never suspend on IO).
        return _drain_manual(agen)
    left.close()
    right.close()
    return asyncio.run(_collect())


class ToolStore:
    """Base class for Rung-3 tool stores (SQLite + FTS5)."""

    tool_id: str = ""
    SCHEMA_VERSION: int = 1
    #: table written by :meth:`sync` via :meth:`upsert`
    SYNC_TABLE: str = ""
    #: UNIQUE column used for dedupe (e.g. ``url``)
    SYNC_KEY: str = ""
    #: external-content FTS5 virtual table queried by :meth:`search`
    FTS_TABLE: str = ""
    #: content table behind ``FTS_TABLE``
    CONTENT_TABLE: str = ""
    #: columns accepted in ``search(filters=...)``
    FILTER_COLUMNS: frozenset[str] = frozenset()

    def __init__(self, db_path: Path | None = None):
        if not self.tool_id:
            raise UsageError(
                "ToolStore subclasses must define a non-empty tool_id"
            )
        self.db_path = (
            Path(db_path).expanduser()
            if db_path
            else store_dir() / f"{self.tool_id}.db"
        )
        self._conn: sqlite3.Connection | None = None

    # ------------------------------------------------------------ lifecycle

    def connect(self) -> sqlite3.Connection:
        """Lazy connection: ``sqlite3.Row`` factory + WAL journal."""
        if self._conn is None:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            self._conn = conn
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> Self:
        self.initialize()
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    def schema(self) -> list[str]:
        """Subclass DDL, executed by :meth:`initialize`; MUST be idempotent
        (``IF NOT EXISTS``)."""
        return []

    def initialize(self) -> None:
        """Create tables + FTS5 + sync_meta and stamp ``PRAGMA user_version``.
        Safe to call repeatedly."""
        conn = self.connect()
        with conn:
            for statement in self.schema():
                conn.execute(statement)
            conn.execute(SYNC_META_DDL)
            conn.execute(f"PRAGMA user_version = {int(self.SCHEMA_VERSION)}")

    def normalize_row(self, row: dict) -> dict:
        """Hook: coerce a provider row into store columns before upsert."""
        return dict(row)

    # ------------------------------------------------- cursors (sync_meta)

    def get_cursor(self, source: str = "") -> str | None:
        self.initialize()
        row = (
            self.connect()
            .execute(
                "SELECT cursor FROM sync_meta WHERE board = ?", (source,)
            )
            .fetchone()
        )
        return row["cursor"] if row is not None else None

    def set_cursor(self, source: str, cursor: str) -> None:
        self.initialize()
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO sync_meta(board, cursor, last_sync)"
                " VALUES (?, ?, ?)"
                " ON CONFLICT(board) DO UPDATE SET"
                " cursor = excluded.cursor, last_sync = excluded.last_sync",
                (source, str(cursor), utc_now_iso()),
            )

    # --------------------------------------------------------------- upsert

    @staticmethod
    def _check_identifier(name: str, what: str) -> str:
        if not isinstance(name, str) or not _IDENTIFIER_RE.match(name):
            raise UsageError(
                f"invalid {what} name: {name!r}",
                hint=f"{what} must be a plain SQL identifier",
                offending=str(name),
            )
        return name

    def upsert(self, table: str, rows: list[dict], key: str) -> tuple[int, int]:
        """Insert-or-update ``rows`` into ``table`` deduped by UNIQUE ``key``.

        Returns ``(inserted, updated)``. Rows whose ``key`` value is
        missing/empty are silently skipped (counted by neither). The ``id``
        column is never written (INTEGER PRIMARY KEY autoassigns).
        """
        self._check_identifier(table, "table")
        self._check_identifier(key, "key")
        self.initialize()
        conn = self.connect()
        known = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        ).fetchone()
        if known is None:
            raise NotFoundError(
                f"no such table: '{table}'",
                hint=f"tables of store '{self.tool_id}' are created by initialize()",
                offending=table,
            )
        inserted = updated = 0
        with conn:
            for raw in rows:
                row = {k: v for k, v in dict(raw).items() if k != "id"}
                if row.get(key) in (None, ""):
                    continue
                columns = [self._check_identifier(c, "column") for c in row if c != key]
                found = conn.execute(
                    f"SELECT 1 FROM {table} WHERE {key} = ?", (row[key],)
                ).fetchone()
                if found is not None:
                    if columns:
                        assignments = ", ".join(f"{c} = ?" for c in columns)
                        conn.execute(
                            f"UPDATE {table} SET {assignments} WHERE {key} = ?",
                            (*[row[c] for c in columns], row[key]),
                        )
                    updated += 1
                else:
                    all_cols = [key, *columns]
                    placeholders = ", ".join("?" for _ in all_cols)
                    conn.execute(
                        f"INSERT INTO {table} ({', '.join(all_cols)})"
                        f" VALUES ({placeholders})",
                        [row[c] for c in all_cols],
                    )
                    inserted += 1
        return inserted, updated

    # ----------------------------------------------------------------- sync

    def sync(self, provider: SyncProvider, *, dry_run: bool = False) -> SyncReport:
        """Drain ``provider.fetch(cursor)`` and upsert into ``SYNC_TABLE``.

        The cursor is persisted in ``sync_meta`` (keyed by
        ``provider.source`` or the tool id), so repeated syncs are
        incremental and monotonic. ``dry_run=True`` computes the would-be
        report without any write.
        """
        if not self.SYNC_TABLE or not self.SYNC_KEY:
            raise UsageError(
                f"store '{self.tool_id}' does not support sync",
                hint="subclass must set SYNC_TABLE and SYNC_KEY",
            )
        self._check_identifier(self.SYNC_TABLE, "SYNC_TABLE")
        self._check_identifier(self.SYNC_KEY, "SYNC_KEY")
        self.initialize()
        source = getattr(provider, "source", "") or self.tool_id
        cursor = self.get_cursor(source)
        rows = [self.normalize_row(row) for row in _drain(provider.fetch(cursor))]
        report = SyncReport(fetched=len(rows))
        keyed = [r for r in rows if r.get(self.SYNC_KEY) not in (None, "")]
        if dry_run:
            conn = self.connect()
            for row in keyed:
                found = conn.execute(
                    f"SELECT 1 FROM {self.SYNC_TABLE} WHERE {self.SYNC_KEY} = ?",
                    (row[self.SYNC_KEY],),
                ).fetchone()
                if found is not None:
                    report.updated += 1
                else:
                    report.inserted += 1
            report.skipped = report.fetched - report.inserted - report.updated
            report.cursor = cursor or ""
            logger.info(
                "sync dry-run for %s: %s", self.tool_id, report
            )
            return report
        report.inserted, report.updated = self.upsert(
            self.SYNC_TABLE, keyed, self.SYNC_KEY
        )
        report.skipped = report.fetched - report.inserted - report.updated
        new_cursor = getattr(provider, "cursor", None)
        new_cursor = str(new_cursor) if new_cursor is not None else str(len(rows))
        self.set_cursor(source, new_cursor)
        report.cursor = new_cursor
        return report

    # --------------------------------------------------------------- search

    def search(
        self,
        query: str,
        *,
        limit: int = 20,
        offset: int = 0,
        filters: dict | None = None,
    ) -> list[dict]:
        """FTS5 MATCH ``query`` (empty → no MATCH) + equality ``filters`` on
        declared columns, ranked by bm25 then rowid; returns list of dicts."""
        if not self.FTS_TABLE or not self.CONTENT_TABLE:
            raise UsageError(
                f"store '{self.tool_id}' does not support search",
                hint="subclass must set FTS_TABLE and CONTENT_TABLE",
            )
        self._check_identifier(self.FTS_TABLE, "FTS_TABLE")
        self._check_identifier(self.CONTENT_TABLE, "CONTENT_TABLE")
        if limit < 0:
            raise UsageError("limit must be >= 0", offending="limit")
        if offset < 0:
            raise UsageError("offset must be >= 0", offending="offset")
        use_fts = bool(query.strip())
        sql_text = f"SELECT c.* FROM {self.CONTENT_TABLE} c"
        where: list[str] = []
        params: list = []
        if use_fts:
            sql_text += (
                f" JOIN {self.FTS_TABLE} ON {self.FTS_TABLE}.rowid = c.rowid"
            )
            where.append(f"{self.FTS_TABLE} MATCH ?")
            params.append(query)
        for column, value in (filters or {}).items():
            if column not in self.FILTER_COLUMNS:
                raise UsageError(
                    f"unknown filter column '{column}' for store '{self.tool_id}'",
                    hint=f"allowed filters: {', '.join(sorted(self.FILTER_COLUMNS))}",
                    offending=column,
                )
            where.append(f"c.{column} = ?")
            params.append(value)
        if where:
            sql_text += " WHERE " + " AND ".join(where)
        if use_fts:
            sql_text += f" ORDER BY {self.FTS_TABLE}.rank, c.rowid"
        else:
            sql_text += " ORDER BY c.rowid"
        sql_text += " LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        try:
            rows = self.connect().execute(sql_text, params).fetchall()
        except sqlite3.OperationalError as exc:
            raise UsageError(
                f"invalid search query: {exc}",
                hint="query uses FTS5 MATCH syntax — quote phrases, check operators",
                offending=query,
            ) from exc
        return [dict(row) for row in rows]

    # ------------------------------------------------------------------ sql

    def sql(self, statement: str) -> list[dict]:
        """Execute a read-only SELECT (or WITH ... SELECT) and return rows as
        dicts. Anything else → UsageError (exit 2); missing tables →
        NotFoundError (exit 3)."""
        stripped = _BLOCK_COMMENT_RE.sub(
            " ", _LINE_COMMENT_RE.sub(" ", statement or "")
        ).strip()
        if not stripped:
            raise UsageError("empty SQL statement", offending="statement")
        body = stripped.rstrip(";").strip()
        if ";" in body:
            raise UsageError(
                "only a single SELECT statement is allowed",
                hint="remove the extra ';'-separated statements",
                offending="statement",
            )
        first_word = body.split(None, 1)[0].upper()
        if first_word not in _ALLOWED_SQL_PREFIXES:
            raise UsageError(
                f"store sql is read-only: only SELECT is allowed (got {first_word})",
                hint="use sync/search for writes; sql is for inspection queries",
                offending=first_word,
            )
        self.initialize()
        conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(body).fetchall()
        except sqlite3.OperationalError as exc:
            message = str(exc)
            if "no such table" in message or "no such column" in message:
                raise NotFoundError(message, offending=body) from exc
            raise UsageError(f"invalid SQL: {message}", offending="statement") from exc
        finally:
            conn.close()
        return [dict(row) for row in rows]


def get_store(tool_id: str) -> ToolStore | None:
    """Registry lookup (``m3llm_tools.stores``); None when the tool has no
    store. Fresh instance per call (construction is cheap; connect is lazy)."""
    from m3llm_tools.stores import get_store as registry_get_store

    return registry_get_store(tool_id)
