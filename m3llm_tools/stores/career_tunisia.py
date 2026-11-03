"""career_tunisia Rung-3 store — job listings from 7 Tunisian boards.

Schema ground truth: ``doc/migration/tool-rungs.md`` §3.1 —
``jobs(id INTEGER PK, title, company, location, board, posted_date, url
UNIQUE, fetched_at)`` + FTS5 ``jobs_fts(title, company, location, board,
content=jobs)`` + ``sync_meta(board TEXT PK, cursor TEXT, last_sync TEXT)``
(the latter created by the framework base class).

``LiveProvider`` reuses the production plugin scrapers (wrap-in-place): it
loads ``plugins.tools.career_tunisia.career_tunisia`` through the registry and
calls ``Tools()._scrape_<board>`` per enabled board. A per-board network
failure is logged and the board skipped — partial syncs are OK, never fatal.
"""

from __future__ import annotations

import logging
import re
from collections.abc import AsyncIterator

from m3llm_tools.registry import load_tool_module
from m3llm_tools.settings import apply_valves
from m3llm_tools.store import (
    FixtureProvider,
    ToolStore,
    fts_sync_triggers,
    utc_now_iso,
)

__all__ = [
    "BOARDS",
    "JOBS_COLUMNS",
    "CareerTunisiaStore",
    "FixtureProvider",
    "LiveProvider",
]

logger = logging.getLogger(__name__)

#: board keys — scraper method suffix (``_scrape_<board>``) and Valves flag
#: prefix (``<board>_enabled``) both derive from these names.
BOARDS: tuple[str, ...] = (
    "tanitjobs",
    "keejob",
    "farojob",
    "aneti",
    "tunisietravail",
    "emploitunisie",
    "tunisie_emploi",
)

JOBS_COLUMNS: tuple[str, ...] = (
    "title",
    "company",
    "location",
    "board",
    "posted_date",
    "url",
    "fetched_at",
)

FTS_COLUMNS: list[str] = ["title", "company", "location", "board"]

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def _as_text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _iso_date(value: str) -> str:
    """Keep a leading ``YYYY-MM-DD``; anything unparseable becomes ''."""
    text = _as_text(value)
    return text[:10] if _ISO_DATE_RE.match(text) else ""


class CareerTunisiaStore(ToolStore):
    """SQLite + FTS5 mirror of the career_tunisia job corpus."""

    tool_id = "career_tunisia"
    SYNC_TABLE = "jobs"
    SYNC_KEY = "url"
    FTS_TABLE = "jobs_fts"
    CONTENT_TABLE = "jobs"
    FILTER_COLUMNS = frozenset(JOBS_COLUMNS)

    def schema(self) -> list[str]:
        return [
            (
                "CREATE TABLE IF NOT EXISTS jobs ("
                " id INTEGER PRIMARY KEY,"
                " title TEXT,"
                " company TEXT,"
                " location TEXT,"
                " board TEXT,"
                " posted_date TEXT,"
                " url TEXT UNIQUE,"
                " fetched_at TEXT)"
            ),
            (
                "CREATE VIRTUAL TABLE IF NOT EXISTS jobs_fts USING fts5("
                "title, company, location, board,"
                " content=jobs, content_rowid=id)"
            ),
            *fts_sync_triggers("jobs", "jobs_fts", FTS_COLUMNS),
        ]

    def normalize_row(self, row: dict) -> dict:
        out = {column: _as_text(row.get(column, "")) for column in JOBS_COLUMNS}
        if not out["board"]:
            # plugin scrapers emit the board name under "source"
            out["board"] = _as_text(row.get("source", ""))
        out["posted_date"] = _iso_date(out["posted_date"])
        if not out["fetched_at"]:
            out["fetched_at"] = utc_now_iso()
        return out


def _normalize_job(job: dict, board: str) -> dict:
    """Plugin scraper dict → jobs columns (posted_date ISO, fetched_at UTC)."""
    return {
        "title": _as_text(job.get("title", "")),
        "company": _as_text(job.get("company", "")),
        "location": _as_text(job.get("location", "")),
        "board": _as_text(job.get("source", "")) or board,
        "posted_date": _iso_date(job.get("posted_date", "")),
        "url": _as_text(job.get("url", "")),
        "fetched_at": utc_now_iso(),
    }


class LiveProvider:
    """Wraps the plugin's per-board scrapers (NETWORK — never exercised in
    unit tests; import/construction only).

    Per enabled board: call ``Tools()._scrape_<board>(keywords, location,
    max_pages)`` and yield normalized rows. Any exception on a board logs a
    warning, records the board in ``skipped_boards`` and moves on — a dead
    board never fails the whole sync. Per-board cursors (last successful sync
    time) are written to ``sync_meta`` when a store is attached.
    """

    source = "career_tunisia"

    def __init__(
        self,
        store: CareerTunisiaStore | None = None,
        *,
        keywords: str = "",
        location: str = "",
        max_pages: int | None = None,
        boards: tuple[str, ...] | None = None,
    ):
        self.store = store
        self.keywords = keywords
        self.location = location
        self.max_pages = max_pages
        self.boards = tuple(boards) if boards else None
        self.cursor: str | None = None
        self.skipped_boards: list[str] = []

    def _enabled_boards(self, valves) -> list[str]:
        if not getattr(valves, "scrape_enabled", True):
            return []
        wanted = self.boards or BOARDS
        return [b for b in wanted if getattr(valves, f"{b}_enabled", False)]

    async def fetch(self, cursor: str | None = None) -> AsyncIterator[dict]:
        module = load_tool_module("career_tunisia")
        instance = module.Tools()
        try:
            apply_valves("career_tunisia", instance.valves)
        except Exception:  # pragma: no cover - valve coercion tested in Task 1
            logger.warning(
                "career_tunisia: M3LLM_* env valves not applied", exc_info=True
            )
        max_pages = self.max_pages or getattr(
            instance.valves, "max_pages_per_site", 3
        )
        fetched_any = False
        for board in self._enabled_boards(instance.valves):
            scraper = getattr(instance, f"_scrape_{board}", None)
            if scraper is None:  # pragma: no cover - defensive
                logger.warning(
                    "career_tunisia: board %s has no scraper — skipped", board
                )
                self.skipped_boards.append(board)
                continue
            try:
                jobs = await scraper(self.keywords, self.location, max_pages)
            except Exception as exc:  # noqa: BLE001 - per-board failure: skip, never fatal
                logger.warning(
                    "career_tunisia: board %s failed (%s: %s) — skipped",
                    board,
                    type(exc).__name__,
                    exc,
                )
                self.skipped_boards.append(board)
                continue
            for job in jobs or []:
                fetched_any = True
                yield _normalize_job(job, board)
            if self.store is not None:
                self.store.set_cursor(board, utc_now_iso())
        self.cursor = utc_now_iso() if fetched_any else (cursor or "")
