#!/usr/bin/env python3
"""Import Lichess puzzle database into Supabase (chitranj_puzzles table).

Strategy (Approach B — weighted per-theme quotas):
  - Popularity >= 95 (high quality; ~912K pool, all themes have puzzles)
  - RatingDeviation < 80 (stable rating)
  - Match puzzles by ANY theme in their themes[] array (not just primary_theme)
  - Sub-sample per (theme, elo_band) with WEIGHTED quotas based on pedagogical
    importance:
      * HIGH   (200/bucket): fundamental themes (mateIn1-5, fork, pin, skewer,
                 deflection, backRankMate, smotheredMate)
      * MEDIUM (100/bucket): intermediate tactics (discoveredAttack, doubleCheck,
                 interference, clearance, intermezzo, zugzwang, sacrifice,
                 attraction, hangingPiece, capturingDefender, etc.)
      * LOW    ( 30/bucket): rare/named themes (balestraMate, bodenMate, etc.)
      * PHASE  ( 50/bucket): opening, middlegame, endgame, endgame types
  - A puzzle can appear under multiple themes (that's how Lichess tags work).
  - Idempotent: ON CONFLICT (puzzle_id) DO NOTHING.

Usage:
  python scripts/import_lichess_puzzles.py [--csv path] [--dry-run] [--batch-size 500]

Requires:
  - SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY env vars.
  - Python deps: zstandard, requests.
  - The CSV file: download from https://database.lichess.org/lichess_db_puzzle.csv.zst
"""
from __future__ import annotations

import argparse
import csv
import io
import logging
import os
import sys
from collections import defaultdict
from typing import Iterator

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("import_puzzles")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
DEFAULT_CSV = "/tmp/lichess_db_puzzle.csv.zst"
POPULARITY_MIN = 95          # raised from 80 → higher quality, all themes still covered
RATING_DEV_MAX = 80
ELO_BAND_SIZE = 200
ELO_FLOOR_MIN = 400
ELO_FLOOR_MAX = 2600

# ---------------------------------------------------------------------------
# Weighted quotas per theme (per elo_band bucket)
# ---------------------------------------------------------------------------
# Themes NOT listed here are not actively collected (they'll still appear as
# co-tags on collected puzzles, but we don't quota-sample for them).
THEME_QUOTAS: dict[str, int] = {
    # --- HIGH quota (200/bucket): fundamental, most pedagogically useful ---
    "mateIn1": 200, "mateIn2": 200, "mateIn3": 200, "mateIn4": 200, "mateIn5": 200,
    "fork": 200, "pin": 200, "skewer": 200, "deflection": 200,
    "backRankMate": 200, "smotheredMate": 200,
    # --- MEDIUM quota (100/bucket): intermediate tactics ---
    "discoveredAttack": 100, "discoveredCheck": 100, "doubleCheck": 100,
    "interference": 100, "clearance": 100, "intermezzo": 100, "zugzwang": 100,
    "sacrifice": 100, "attraction": 100, "hangingPiece": 100,
    "capturingDefender": 100, "quietMove": 100, "xRayAttack": 100,
    "advancedPawn": 100, "trappedPiece": 100, "defensiveMove": 100,
    "promotion": 100, "enPassant": 100, "exposedKing": 100,
    "kingsideAttack": 100, "queensideAttack": 100, "attackingF2F7": 100,
    # --- LOW quota (30/bucket): rare / named mate patterns ---
    "anastasiaMate": 30, "arabianMate": 30, "balestraMate": 30, "blindSwineMate": 30,
    "bodenMate": 30, "cornerMate": 30, "doubleBishopMate": 30, "dovetailMate": 30,
    "epauletteMate": 30, "hookMate": 30, "killBoxMate": 30, "morphysMate": 30,
    "operaMate": 30, "pillsburysMate": 30, "swallowstailMate": 30,
    "triangleMate": 30, "vukovicMate": 30, "underPromotion": 30, "castling": 30,
    "collinearMove": 30,
    # --- PHASE quota (50/bucket): game phases + endgame types ---
    "opening": 50, "middlegame": 50, "endgame": 50,
    "rookEndgame": 50, "pawnEndgame": 50, "knightEndgame": 50,
    "bishopEndgame": 50, "queenEndgame": 50, "queenRookEndgame": 50,
    # --- OUTCOME (50/bucket) ---
    "advantage": 50, "crushing": 50, "equality": 50,
    # --- SOURCE (30/bucket) ---
    "master": 30, "masterVsMaster": 30, "superGM": 30, "playerGames": 30,
    # --- DIFFICULTY (50/bucket) ---
    "short": 50, "long": 50, "veryLong": 50, "oneMove": 50,
}

# All themes we actively collect (for quick lookup)
ACTIVE_THEMES = set(THEME_QUOTAS.keys())


def elo_band(rating: int) -> int:
    band = (rating // ELO_BAND_SIZE) * ELO_BAND_SIZE
    return max(ELO_FLOOR_MIN, min(band, ELO_FLOOR_MAX))


def mate_in_from_themes(themes: list[str]) -> int | None:
    for t in themes:
        if t.startswith("mateIn") and len(t) == 7 and t[6:].isdigit():
            return int(t[6:])
    return None


def primary_theme(themes: list[str]) -> str:
    """Pick the first theme in THEME_QUOTAS priority order (for primary_theme column).
    Falls back to the first theme, or 'mix'."""
    theme_set = set(themes)
    # Priority: mateIn → named mates → core tactics → phases → rest
    for t in ACTIVE_THEMES:
        if t in theme_set:
            return t
    return themes[0] if themes else "mix"


# ---------------------------------------------------------------------------
# Streaming CSV reader (zstd)
# ---------------------------------------------------------------------------
def stream_puzzles(csv_path: str) -> Iterator[dict]:
    try:
        import zstandard as zstd
    except ImportError:
        log.error("zstandard library required: pip install zstandard")
        sys.exit(1)

    dctx = zstd.ZstdDecompressor()
    with open(csv_path, "rb") as fh:
        with dctx.stream_reader(fh) as reader:
            text = io.TextIOWrapper(reader, encoding="utf-8")
            reader_csv = csv.reader(text)
            for row in reader_csv:
                if row and row[0] == "PuzzleId":
                    continue
                if len(row) < 10:
                    continue
                yield {
                    "puzzle_id": row[0],
                    "fen": row[1],
                    "moves": row[2],
                    "rating": int(row[3]),
                    "rating_deviation": int(row[4]),
                    "popularity": int(row[5]),
                    "nb_plays": int(row[6]),
                    "themes": row[7].split() if row[7] else [],
                    "game_url": row[8] if row[8] else None,
                    "opening_tags": row[9].split() if len(row) > 9 and row[9] else [],
                }


# ---------------------------------------------------------------------------
# Supabase REST client
# ---------------------------------------------------------------------------
class SupabaseREST:
    def __init__(self, url: str, key: str):
        self.url = url.rstrip("/")
        self.key = key
        import requests
        self.session = requests.Session()
        self.session.headers.update({
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Prefer": "return=minimal,resolution=ignore-duplicates",
        })

    def insert_batch(self, table: str, rows: list[dict]) -> int:
        if not rows:
            return 0
        url = f"{self.url}/rest/v1/{table}"
        resp = self.session.post(url, json=rows, timeout=120)
        if resp.status_code not in (200, 201):
            log.error("Insert failed: %s %s", resp.status_code, resp.text[:300])
            return 0
        return len(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Import Lichess puzzles into Supabase")
    ap.add_argument("--csv", default=DEFAULT_CSV, help="Path to lichess_db_puzzle.csv.zst")
    ap.add_argument("--dry-run", action="store_true", help="Don't insert, just report counts")
    ap.add_argument("--batch-size", type=int, default=500, help="Insert batch size")
    ap.add_argument("--limit", type=int, default=0, help="Stop after N input rows (0=no limit)")
    ap.add_argument("--truncate", action="store_true",
                    help="Truncate chitranj_puzzles before inserting (full re-import)")
    args = ap.parse_args()

    supabase_url = os.environ.get("SUPABASE_URL") or os.environ.get("SH_SUPABASE_PROJECT_URL", "")
    supabase_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SH_SUPABASE_SERVICE_ROLE_KEY", "")
    if not args.dry_run and (not supabase_url or not supabase_key):
        log.error("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set.")
        sys.exit(1)

    if not os.path.exists(args.csv):
        log.error("CSV not found: %s — download from https://database.lichess.org/lichess_db_puzzle.csv.zst", args.csv)
        sys.exit(1)

    client = None if args.dry_run else SupabaseREST(supabase_url, supabase_key)

    # Optional truncate for clean re-import
    if args.truncate and client:
        log.info("Truncating chitranj_puzzles...")
        resp = client.session.delete(f"{supabase_url}/rest/v1/chitranj_puzzles?popularity=neq.-1", timeout=60)
        log.info("Truncate result: %s", resp.status_code)

    # Pass 1: stream, filter, collect per (theme, elo_band) with weighted quotas.
    # A puzzle is collected for EACH active theme it has (multi-label).
    # To avoid inserting the same puzzle_id multiple times, we deduplicate by
    # puzzle_id — each puzzle is inserted once, with ALL its themes in themes[].
    # The quota controls how many puzzles per (theme, elo_band) we keep, but a
    # puzzle counts toward ALL its active themes' quotas simultaneously.
    buckets: dict[tuple[str, int], int] = defaultdict(int)  # (theme, elo_band) → count
    seen = 0
    kept_puzzles: dict[str, dict] = {}  # puzzle_id → row (dedup)

    for p in stream_puzzles(args.csv):
        seen += 1
        if args.limit and seen > args.limit:
            break
        if p["popularity"] < POPULARITY_MIN:
            continue
        if p["rating_deviation"] >= RATING_DEV_MAX:
            continue

        # Which active themes does this puzzle have?
        puzzle_active_themes = [t for t in p["themes"] if t in ACTIVE_THEMES]
        if not puzzle_active_themes:
            continue

        band = elo_band(p["rating"])

        # Check if this puzzle fits within the quota for ALL its active themes.
        # A puzzle is kept if it fits in at least one (theme, band) bucket that
        # hasn't reached its quota. We add it to all its active themes' buckets.
        fits = False
        for theme in puzzle_active_themes:
            key = (theme, band)
            if buckets[key] < THEME_QUOTAS[theme]:
                fits = True
                break

        if not fits:
            continue

        # Keep the puzzle (dedup by puzzle_id)
        if p["puzzle_id"] in kept_puzzles:
            continue

        kept_puzzles[p["puzzle_id"]] = {
            "puzzle_id": p["puzzle_id"],
            "fen": p["fen"],
            "moves": p["moves"],
            "rating": p["rating"],
            "rating_deviation": p["rating_deviation"],
            "popularity": p["popularity"],
            "nb_plays": p["nb_plays"],
            "themes": p["themes"],
            "opening_tags": p["opening_tags"],
            "game_url": p["game_url"],
            "mate_in": mate_in_from_themes(p["themes"]),
            "primary_theme": primary_theme(p["themes"]),
            "elo_band": band,
        }

        # Increment quota counters for all active themes
        for theme in puzzle_active_themes:
            buckets[(theme, band)] += 1

        if seen % 500000 == 0:
            log.info("Scanned %d rows, kept %d puzzles, buckets=%d", seen, len(kept_puzzles), len(buckets))

    log.info("Pass 1 done: scanned %d, kept %d unique puzzles, buckets=%d", seen, len(kept_puzzles), len(buckets))

    # Report per-theme totals
    theme_totals: dict[str, int] = defaultdict(int)
    for (theme, _band), cnt in buckets.items():
        theme_totals[theme] += cnt
    log.info("Per-theme puzzle counts (all elo bands):")
    for theme, cnt in sorted(theme_totals.items(), key=lambda x: -x[1]):
        quota = THEME_QUOTAS.get(theme, 0)
        log.info("  %-25s %5d  (quota/bucket=%d)", theme, cnt, quota)

    # Report themes with 0 puzzles (shouldn't happen at pop>=95, but check)
    zero_themes = [t for t in ACTIVE_THEMES if theme_totals.get(t, 0) == 0]
    if zero_themes:
        log.warning("Themes with 0 puzzles: %s", ", ".join(sorted(zero_themes)))
    else:
        log.info("All %d active themes have puzzles.", len(ACTIVE_THEMES))

    if args.dry_run:
        log.info("Dry run — not inserting.")
        return

    # Pass 2: insert in batches (idempotent via ON CONFLICT DO NOTHING).
    all_rows = list(kept_puzzles.values())
    total_inserted = 0
    for i in range(0, len(all_rows), args.batch_size):
        batch = all_rows[i:i + args.batch_size]
        n = client.insert_batch("chitranj_puzzles", batch)
        total_inserted += n
        log.info("Inserted batch %d/%d (%d rows, total %d/%d)",
                 i // args.batch_size + 1,
                 (len(all_rows) + args.batch_size - 1) // args.batch_size,
                 n, total_inserted, len(all_rows))

    log.info("Done. Total inserted: %d", total_inserted)


if __name__ == "__main__":
    main()