"""AC-6b pipeline proof: for EVERY store class in the registry, every table it
CREATEs appears in >=1 INSERT/UPSERT path and >=1 SELECT path.

Two independent legs:
1. static source scan of the store module + the framework module (DDL,
   trigger bodies, SYNC_TABLE/FTS_TABLE/CONTENT_TABLE wiring constants);
2. functional roundtrip via the FixtureProvider: sync, then prove every
   created table is queryable AND non-empty, and the FTS path returns hits.
"""

import inspect
import re
import sys
from pathlib import Path

import pytest

import m3llm_tools.store as store_framework
from m3llm_tools.store import FixtureProvider
from m3llm_tools.stores import STORE_TOOLS, get_store_class

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "fixtures"

# Per-tool functional probes: fixture file + a MATCH query that must hit.
PROBES = {
    "career_tunisia": {
        "fixture": FIXTURE_DIR / "career_tunisia_jobs.json",
        "match_query": "développeur",
        "filter": {"board": "keejob"},
    },
}

CREATE_RE = re.compile(
    r"CREATE\s+(?:VIRTUAL\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"']?(\w+)",
    re.IGNORECASE,
)
INSERT_RE = r"INSERT\s+(?:OR\s+\w+\s+)?INTO\s+{table}\b"
SELECT_RE = r"(?:FROM|JOIN)\s+{table}\b"
CONST_RE = r"(?:SYNC_TABLE|CONTENT_TABLE|FTS_TABLE)\s*=\s*[\"']{table}[\"']"


def _combined_source(cls) -> str:
    """Source of the store's own module + the framework module (the base
    class carries the generic sync_meta DDL, upsert INSERT and SELECTs)."""
    modules = {sys.modules[cls.__module__], store_framework}
    return "\n".join(inspect.getsource(m) for m in sorted(modules, key=lambda m: m.__name__))


def _created_tables(cls) -> set[str]:
    return set(CREATE_RE.findall(_combined_source(cls)))


@pytest.mark.parametrize("tool_id", STORE_TOOLS)
def test_registry_is_nonempty_and_resolvable(tool_id):
    cls = get_store_class(tool_id)
    assert cls is not None
    assert cls.tool_id == tool_id


@pytest.mark.parametrize("tool_id", STORE_TOOLS)
def test_static_scan_write_and_read_paths(tool_id):
    cls = get_store_class(tool_id)
    source = _combined_source(cls)
    created = _created_tables(cls)
    assert created, "static scan found no CREATE TABLE at all"
    for table in sorted(created):
        insert_path = re.search(INSERT_RE.format(table=table), source, re.IGNORECASE)
        upsert_path = re.search(CONST_RE.format(table=table), source) or re.search(
            rf"upsert\(\s*[\"']{table}[\"']", source
        )
        assert insert_path or upsert_path, (
            f"{tool_id}: table '{table}' is CREATEd but has no INSERT/UPSERT path"
        )
        select_path = re.search(SELECT_RE.format(table=table), source, re.IGNORECASE)
        const_path = re.search(CONST_RE.format(table=table), source)
        assert select_path or const_path, (
            f"{tool_id}: table '{table}' is CREATEd but has no SELECT path"
        )


@pytest.mark.parametrize("tool_id", STORE_TOOLS)
def test_functional_roundtrip_every_table_used(tool_id, tmp_path):
    probe = PROBES[tool_id]
    cls = get_store_class(tool_id)
    store = cls(db_path=tmp_path / f"{tool_id}.db")
    try:
        store.initialize()
        report = store.sync(FixtureProvider(probe["fixture"]))
        assert report.inserted > 0
        created = _created_tables(cls)
        for table in sorted(created):
            rows = store.sql(f"SELECT count(*) AS n FROM {table}")
            assert rows[0]["n"] >= 1, (
                f"{tool_id}: table '{table}' still empty after a full sync — "
                "created but never written"
            )
        # FTS5 MATCH path (proves the fts table is both indexed and queried)
        hits = store.search(probe["match_query"])
        assert hits, f"{tool_id}: FTS MATCH probe returned nothing"
        filtered = store.search("", filters=probe["filter"], limit=100)
        assert filtered, f"{tool_id}: column-filter probe returned nothing"
        # cursor path (proves sync_meta is written and read back)
        assert store.get_cursor(store.tool_id) == str(report.fetched)
    finally:
        store.close()
