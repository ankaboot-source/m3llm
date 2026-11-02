"""Framework tests for ``m3llm_tools.store`` (Contract: store.py).

Covers: initialize idempotency + user_version, upsert insert/update counts by
UNIQUE key, search (FTS5 MATCH + column filters + limit/offset), the ``sql``
SELECT-only guard (exit-code taxonomy), store_dir env override, and the
FixtureProvider cursor semantics.
"""

from pathlib import Path

import pytest

from m3llm_tools.exceptions import ExitCode, NotFoundError, UsageError
from m3llm_tools.store import (
    FixtureProvider,
    SyncReport,
    ToolStore,
    fts_sync_triggers,
    get_store,
    store_dir,
)

DUMMY_SCHEMA = [
    (
        "CREATE TABLE IF NOT EXISTS items ("
        " id INTEGER PRIMARY KEY, name TEXT UNIQUE, kind TEXT, body TEXT)"
    ),
    (
        "CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5("
        "name, body, content=items, content_rowid=id)"
    ),
    *fts_sync_triggers("items", "items_fts", ["name", "body"]),
]


class DummyStore(ToolStore):
    """Minimal concrete store exercising the base machinery."""

    tool_id = "dummy"
    SYNC_TABLE = "items"
    SYNC_KEY = "name"
    FTS_TABLE = "items_fts"
    CONTENT_TABLE = "items"
    FILTER_COLUMNS = frozenset({"kind"})

    def schema(self) -> list[str]:
        return DUMMY_SCHEMA


@pytest.fixture()
def store(tmp_path: Path):
    s = DummyStore(db_path=tmp_path / "dummy.db")
    s.initialize()
    yield s
    s.close()


def _rows(store, name: str) -> list[dict]:
    return [dict(r) for r in store.connect().execute(f"SELECT * FROM {name}")]


# ---------------------------------------------------------------- initialize


def test_initialize_idempotent_and_user_version(tmp_path):
    s = DummyStore(db_path=tmp_path / "dummy.db")
    s.initialize()
    s.initialize()  # second call must not raise nor duplicate
    conn = s.connect()
    assert conn.execute("PRAGMA user_version").fetchone()[0] == s.SCHEMA_VERSION == 1
    count = conn.execute(
        "SELECT count(*) FROM sqlite_master WHERE type='table' AND name='items'"
    ).fetchone()[0]
    assert count == 1
    # WAL mode enabled per Contract
    assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    s.close()


def test_default_db_path_under_store_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("M3LLM_STORE_DIR", str(tmp_path / "stores"))
    s = DummyStore()
    assert s.db_path == tmp_path / "stores" / "dummy.db"
    s.close()


# -------------------------------------------------------------------- upsert


def test_upsert_insert_then_update_counts(store):
    rows = [
        {"name": "alpha", "kind": "fruit", "body": "red apple"},
        {"name": "beta", "kind": "fruit", "body": "yellow banana"},
    ]
    assert store.upsert("items", rows, "name") == (2, 0)
    # same UNIQUE key, changed body → update, not duplicate insert
    rows[0]["body"] = "green apple"
    assert store.upsert("items", rows, "name") == (0, 2)
    items = _rows(store, "items")
    assert len(items) == 2
    assert {i["name"]: i["body"] for i in items}["alpha"] == "green apple"
    # new key mixed with existing → counts split
    mixed = rows + [{"name": "gamma", "kind": "veg", "body": "leek"}]
    assert store.upsert("items", mixed, "name") == (1, 2)
    assert len(_rows(store, "items")) == 3


def test_upsert_skips_rows_missing_key(store):
    rows = [{"name": "", "body": "no key"}, {"kind": "ghost", "body": "no name"}]
    assert store.upsert("items", rows, "name") == (0, 0)


def test_upsert_updates_fts_index(store):
    store.upsert("items", [{"name": "alpha", "kind": "x", "body": "unique zebra"}], "name")
    assert store.search("zebra")
    store.upsert("items", [{"name": "alpha", "kind": "x", "body": "unique yak"}], "name")
    assert not store.search("zebra")
    assert store.search("yak")


def test_upsert_rejects_bad_identifiers(store):
    with pytest.raises(UsageError):
        store.upsert("items; DROP TABLE items", [], "name")
    with pytest.raises(UsageError):
        store.upsert("items", [], "name = 1 OR 1")


def test_upsert_unknown_table_not_found(store):
    with pytest.raises(NotFoundError):
        store.upsert("ghosts", [{"name": "x"}], "name")


# -------------------------------------------------------------------- search


@pytest.fixture()
def seeded(store):
    store.upsert(
        "items",
        [
            {"name": f"item {i}", "kind": "even" if i % 2 == 0 else "odd", "body": f"body number {i}"}
            for i in range(10)
        ],
        "name",
    )
    return store


def test_search_fts_match(seeded):
    hits = seeded.search("body number 3")
    assert hits and hits[0]["name"] == "item 3"


def test_search_column_filter(seeded):
    hits = seeded.search("", filters={"kind": "even"}, limit=100)
    assert len(hits) == 5
    assert all(h["kind"] == "even" for h in hits)
    # MATCH + filter combined
    hits = seeded.search("body", filters={"kind": "odd"}, limit=100)
    assert len(hits) == 5
    assert all(h["kind"] == "odd" for h in hits)


def test_search_limit_offset(seeded):
    first = seeded.search("", limit=4, offset=0)
    second = seeded.search("", limit=4, offset=4)
    assert len(first) == 4 and len(second) == 4
    assert {r["name"] for r in first}.isdisjoint({r["name"] for r in second})
    tail = seeded.search("", limit=20, offset=8)
    assert len(tail) == 2


def test_search_unknown_filter_column_usage_error(seeded):
    with pytest.raises(UsageError) as exc:
        seeded.search("", filters={"ghost": "x"})
    assert exc.value.offending == "ghost"
    assert exc.value.exit_code == ExitCode.USAGE


def test_search_negative_limit_offset_usage_error(seeded):
    with pytest.raises(UsageError):
        seeded.search("", limit=-1)
    with pytest.raises(UsageError):
        seeded.search("", offset=-5)


def test_search_bad_fts_syntax_usage_error(seeded):
    with pytest.raises(UsageError):
        seeded.search('"unclosed AND (')


# ----------------------------------------------------------------------- sql


def test_sql_select_only_guard(store):
    store.upsert("items", [{"name": "alpha", "kind": "k", "body": "b"}], "name")
    rows = store.sql("SELECT name, kind FROM items")
    assert rows == [{"name": "alpha", "kind": "k"}]
    for stmt in (
        "UPDATE items SET kind='hacked'",
        "DELETE FROM items",
        "INSERT INTO items(name) VALUES ('x')",
        "DROP TABLE items",
        "PRAGMA journal_mode",
    ):
        with pytest.raises(UsageError) as exc:
            store.sql(stmt)
        assert exc.value.exit_code == ExitCode.USAGE
        assert int(exc.value.exit_code) == 2
    # rejected statements changed nothing
    assert store.sql("SELECT count(*) AS n FROM items")[0]["n"] == 1


def test_sql_multi_statement_rejected(store):
    with pytest.raises(UsageError):
        store.sql("SELECT 1; UPDATE items SET kind='x'")


def test_sql_comment_smuggling_rejected(store):
    with pytest.raises(UsageError):
        store.sql("-- just a comment\nUPDATE items SET kind='x'")


def test_sql_unknown_table_not_found(store):
    with pytest.raises(NotFoundError):
        store.sql("SELECT * FROM ghosts")


def test_sql_empty_statement_usage_error(store):
    with pytest.raises(UsageError):
        store.sql("   ")


# ------------------------------------------------------------------ store_dir


def test_store_dir_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("M3LLM_STORE_DIR", str(tmp_path / "custom"))
    assert store_dir() == tmp_path / "custom"
    monkeypatch.delenv("M3LLM_STORE_DIR")
    assert store_dir() == Path("~/.local/share/m3llm").expanduser()


def test_store_dir_expanduser(monkeypatch):
    monkeypatch.setenv("M3LLM_STORE_DIR", "~/somewhere-else")
    assert store_dir() == Path.home() / "somewhere-else"


# ----------------------------------------------------------- FixtureProvider


def _write_fixture(tmp_path, rows) -> Path:
    import json

    path = tmp_path / "fx.json"
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def test_fixture_provider_cursor_semantics(tmp_path):
    path = _write_fixture(tmp_path, [{"name": "a"}, {"name": "b"}, {"name": "c"}])
    provider = FixtureProvider(path)

    async def collect(p, cursor):
        return [row async for row in p.fetch(cursor)]

    import asyncio

    assert asyncio.run(collect(provider, None)) == [
        {"name": "a"},
        {"name": "b"},
        {"name": "c"},
    ]
    assert provider.cursor == "3"
    assert asyncio.run(collect(provider, "1")) == [{"name": "b"}, {"name": "c"}]
    assert asyncio.run(collect(provider, "99")) == []


def test_fixture_provider_missing_file(tmp_path):
    with pytest.raises(NotFoundError):
        FixtureProvider(tmp_path / "nope.json")._rows()


def test_sync_via_fixture_provider_and_dry_run(tmp_path):
    path = _write_fixture(
        tmp_path,
        [
            {"name": "alpha", "kind": "k", "body": "one"},
            {"name": "beta", "kind": "k", "body": "two"},
        ],
    )
    s = DummyStore(db_path=tmp_path / "dummy.db")
    report = s.sync(FixtureProvider(path), dry_run=True)
    assert isinstance(report, SyncReport)
    # dry-run prints the PLAN (would-be counts) without any write
    assert (report.fetched, report.inserted, report.updated) == (2, 2, 0)
    assert _rows(s, "items") == []  # dry run writes nothing
    assert s.get_cursor("dummy") is None  # and advances no cursor
    report = s.sync(FixtureProvider(path))
    assert (report.fetched, report.inserted, report.updated, report.skipped) == (
        2,
        2,
        0,
        0,
    )
    assert report.cursor == "2"
    assert s.get_cursor("dummy") == "2"
    # second sync: cursor persisted → nothing left to fetch (monotonic)
    report2 = s.sync(FixtureProvider(path))
    assert (report2.fetched, report2.inserted) == (0, 0)
    assert len(_rows(s, "items")) == 2
    s.close()


# ------------------------------------------------------------------ registry


def test_get_store_returns_registered_and_none(monkeypatch, tmp_path):
    monkeypatch.setenv("M3LLM_STORE_DIR", str(tmp_path))
    from m3llm_tools.stores.career_tunisia import CareerTunisiaStore

    store = get_store("career_tunisia")
    assert isinstance(store, CareerTunisiaStore)
    store.close()
    assert get_store("weather") is None
    assert get_store("definitely_not_a_tool") is None
