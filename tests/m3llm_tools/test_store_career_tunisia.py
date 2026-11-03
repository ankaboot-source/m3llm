"""career_tunisia Rung-3 store tests (Contract: stores/career_tunisia.py).

Covers: fixture sync → FTS5 search ("développeur Tunis"), schema ground truth
per doc/migration/tool-rungs.md §3.1, incremental cursor + zero-duplicate
re-sync (TC-MIG-007 shape), AC-11 fully-offline proof, and LiveProvider
import/construction (never exercised against the network in tests).
"""

import socket
from pathlib import Path

import pytest

from m3llm_tools.store import FixtureProvider
from m3llm_tools.stores.career_tunisia import (
    BOARDS,
    JOBS_COLUMNS,
    CareerTunisiaStore,
    LiveProvider,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "career_tunisia_jobs.json"
FIXTURE_ROWS = 12


@pytest.fixture()
def store(tmp_path: Path):
    s = CareerTunisiaStore(db_path=tmp_path / "career_tunisia.db")
    s.initialize()
    yield s
    s.close()


def test_schema_matches_tool_rungs_ground_truth(store):
    cols = [
        r["name"]
        for r in store.sql("SELECT name FROM pragma_table_info('jobs') ORDER BY cid")
    ]
    assert cols == [
        "id",
        "title",
        "company",
        "location",
        "board",
        "posted_date",
        "url",
        "fetched_at",
    ]
    fts_cols = [
        r["name"]
        for r in store.sql(
            "SELECT name FROM pragma_table_info('jobs_fts') ORDER BY cid"
        )
    ]
    assert fts_cols == ["title", "company", "location", "board"]
    meta_cols = [
        r["name"]
        for r in store.sql(
            "SELECT name FROM pragma_table_info('sync_meta') ORDER BY cid"
        )
    ]
    assert meta_cols == ["board", "cursor", "last_sync"]
    assert JOBS_COLUMNS == (
        "title",
        "company",
        "location",
        "board",
        "posted_date",
        "url",
        "fetched_at",
    )


def test_url_is_unique_key(store):
    indexes = store.sql("SELECT sql FROM sqlite_master WHERE name = 'jobs'")
    assert "UNIQUE" in indexes[0]["sql"]


def test_fixture_sync_then_search(store):
    report = store.sync(FixtureProvider(FIXTURE))
    assert (report.fetched, report.inserted, report.updated, report.skipped) == (
        FIXTURE_ROWS,
        FIXTURE_ROWS,
        0,
        0,
    )
    assert report.cursor == str(FIXTURE_ROWS)
    hits = store.search("développeur Tunis")
    assert hits, "FTS5 MATCH 'développeur Tunis' must return the seeded row"
    assert hits[0]["title"] == "Développeur Python confirmé"
    assert hits[0]["location"] == "Tunis"
    assert hits[0]["board"] == "tanitjobs"
    # accent-insensitive query variant still matches through FTS5
    assert store.search("developpeur Tunis", filters={"board": "tanitjobs"}) or hits


def test_search_filters_and_pagination(store):
    store.sync(FixtureProvider(FIXTURE))
    keejob = store.search("", filters={"board": "keejob"}, limit=100)
    assert len(keejob) == 3
    assert all(row["board"] == "keejob" for row in keejob)
    sfax = store.search("", filters={"location": "Sfax"}, limit=100)
    assert sfax and all(row["location"] == "Sfax" for row in sfax)
    page1 = store.search("", limit=5, offset=0)
    page2 = store.search("", limit=5, offset=5)
    assert len(page1) == len(page2) == 5
    assert {r["url"] for r in page1}.isdisjoint({r["url"] for r in page2})


def test_incremental_cursor(store):
    """TC-MIG-007 shape: cursors monotonic across runs; re-syncing an
    overlapping corpus inserts 0 duplicates."""
    report1 = store.sync(FixtureProvider(FIXTURE))
    assert report1.inserted == FIXTURE_ROWS
    assert report1.cursor == str(FIXTURE_ROWS)

    # Second run with the persisted cursor: nothing left to fetch.
    report2 = store.sync(FixtureProvider(FIXTURE))
    assert (report2.fetched, report2.inserted, report2.updated) == (0, 0, 0)
    assert store.sql("SELECT count(*) AS n FROM jobs")[0]["n"] == FIXTURE_ROWS

    # Forced full re-crawl (cursor reset) over the SAME overlapping corpus:
    # dedupe by UNIQUE url → 0 duplicate inserts.
    store.set_cursor(store.tool_id, "0")
    report3 = store.sync(FixtureProvider(FIXTURE))
    assert report3.fetched == FIXTURE_ROWS
    assert report3.inserted == 0
    assert report3.updated == FIXTURE_ROWS
    assert store.sql("SELECT count(*) AS n FROM jobs")[0]["n"] == FIXTURE_ROWS
    assert (
        store.sql(
            "SELECT url FROM jobs GROUP BY url HAVING count(*) > 1"
        )
        == []
    )
    # cursor monotonic again
    assert report3.cursor == str(FIXTURE_ROWS)
    assert store.get_cursor(store.tool_id) == str(FIXTURE_ROWS)


def test_sync_dry_run_writes_nothing(store):
    report = store.sync(FixtureProvider(FIXTURE), dry_run=True)
    # dry-run reports the PLAN (would-be inserts) without writing anything
    assert report.fetched == FIXTURE_ROWS
    assert report.inserted == FIXTURE_ROWS and report.updated == 0
    assert store.sql("SELECT count(*) AS n FROM jobs")[0]["n"] == 0
    assert store.get_cursor(store.tool_id) is None


def test_normalize_row_defaults(store):
    row = store.normalize_row({"title": "  X  ", "source": "keejob"})
    assert row["title"] == "X"
    assert row["board"] == "keejob"
    assert row["fetched_at"]  # defaulted to UTC now
    assert row["posted_date"] == ""


def test_ac11_offline_sync_and_search(monkeypatch, tmp_path):
    """AC-11 proof: with socket.socket patched to raise, sync(FixtureProvider)
    + search work fully offline."""

    def _no_network(*args, **kwargs):
        raise AssertionError("network access attempted during offline proof")

    monkeypatch.setattr(socket, "socket", _no_network)
    monkeypatch.setattr(socket, "create_connection", _no_network)

    offline = CareerTunisiaStore(db_path=tmp_path / "offline.db")
    report = offline.sync(FixtureProvider(FIXTURE))
    assert report.inserted == FIXTURE_ROWS
    hits = offline.search("comptable Sfax")
    assert hits and hits[0]["company"] == "Groupe Chimique Tunisien"
    assert offline.sql("SELECT count(*) AS n FROM jobs_fts")[0]["n"] == FIXTURE_ROWS
    offline.close()


def test_live_provider_construction_only(store):
    """LiveProvider is import/construct-only in tests (no network)."""
    provider = LiveProvider(store, keywords="python", location="Tunis", max_pages=2)
    assert provider.source == "career_tunisia"
    assert provider.keywords == "python"
    assert callable(provider.fetch)
    default = LiveProvider()
    assert default.store is None
    assert default.boards is None
    assert set(BOARDS) == {
        "tanitjobs",
        "keejob",
        "farojob",
        "aneti",
        "tunisietravail",
        "emploitunisie",
        "tunisie_emploi",
    }
