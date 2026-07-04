#!/usr/bin/env python3
"""Import Lichess puzzle database into Supabase (chitranj_puzzles table).

Filters:
  - Popularity >= 80 (user constraint — high quality only)
  - RatingDeviation < 80 (stable rating)
  - Sub-sample per (primary_theme, elo_band) to keep storage reasonable.

Usage:
  python scripts/import_lichess_puzzles.py [--max-per-bucket 150] [--dry-run]

Requires:
  - SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY env vars (or .env loaded).
  - Python deps: zstandard, requests, supabase (optional — falls back to REST).
  - The CSV file: download from https://database.lichess.org/lichess_db_puzzle.csv.zst
    and place at the path given by --csv (default: /tmp/lichess_db_puzzle.csv.zst).

The script streams the .zst file line-by-line, filters, buckets, and inserts
in batches via the Supabase REST API (PostgREST).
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
POPULARITY_MIN = 80
RATING_DEV_MAX = 80
ELO_BAND_SIZE = 200  # bucket width
ELO_FLOOR_MIN = 400
ELO_FLOOR_MAX = 2600
DEFAULT_MAX_PER_BUCKET = 150  # puzzles per (theme, elo_band)

# Themes we treat as "primary" for progression. The first matching theme in
# this priority list becomes primary_theme; if none match, we use 'mix'.
PRIMARY_THEME_PRIORITY = [
    # Mate-in lengths first (most pedagogically useful)
    "mateIn1", "mateIn2", "mateIn3", "mateIn4", "mateIn5",
    # Named mate patterns
    "backRankMate", "smotheredMate", "anastasiaMate", "arabianMate", "hookMate",
    "bodenMate", "doubleBishopMate", "operaMate", "cornerMate", "epauletteMate",
    "killBoxMate", "vukovicMate", "dovetailMate", "balestraMate", "blindSwineMate",
    "morphysMate", "pillsburysMate", "swallowstailMate", "triangleMate",
    # Core tactics
    "fork", "pin", "skewer", "deflection", "attraction", "discoveredAttack",
    "discoveredCheck", "doubleCheck", "interference", "clearance", "intermezzo",
    "zugzwang", "quietMove", "sacrifice", "xRayAttack", "hangingPiece",
    "capturingDefender", "enPassant", "promotion", "underPromotion",
    "advancedPawn", "trappedPiece", "defensiveMove", "castling",
    # Phases
    "opening", "middlegame", "endgame",
    # Endgames
    "rookEndgame", "pawnEndgame", "knightEndgame", "bishopEndgame",
    "queenEndgame", "queenRookEndgame",
    # Attacks
    "kingsideAttack", "queensideAttack", "attackingF2F7",
    # Outcomes
    "advantage", "crushing", "equality",
    # Sources
    "master", "masterVsMaster", "superGM", "playerGames",
    # Difficulty
    "short", "long", "veryLong", "oneMove",
]


def elo_band(rating: int) -> int:
    """Floor of the Elo bucket (400, 600, 800, ..., 2600)."""
    band = (rating // ELO_BAND_SIZE) * ELO_BAND_SIZE
    return max(ELO_FLOOR_MIN, min(band, ELO_FLOOR_MAX))


def primary_theme(themes: list[str]) -> str:
    """Pick the first theme in PRIMARY_THEME_PRIORITY, else 'mix'."""
    theme_set = set(themes)
    for t in PRIMARY_THEME_PRIORITY:
        if t in theme_set:
            return t
    return "mix"


def mate_in_from_themes(themes: list[str]) -> int | None:
    """Extract mate-in length from themes list, if present."""
    for t in themes:
        if t.startswith("mateIn") and len(t) == 7 and t[6:].isdigit():
            return int(t[6:])
    return None


# ---------------------------------------------------------------------------
# Streaming CSV reader (zstd)
# ---------------------------------------------------------------------------
def stream_puzzles(csv_path: str) -> Iterator[dict]:
    """Yield puzzle dicts from the .zst CSV, streaming."""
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
                # Skip header row if present (Lichess CSV includes one).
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
# Filtering + bucketing
# ---------------------------------------------------------------------------
def should_keep(p: dict) -> bool:
    """Apply quality filters."""
    if p["popularity"] < POPULARITY_MIN:
        return False
    if p["rating_deviation"] >= RATING_DEV_MAX:
        return False
    return True


def bucket_key(p: dict) -> tuple[str, int]:
    """(primary_theme, elo_band) — the sub-sampling key."""
    return (primary_theme(p["themes"]), elo_band(p["rating"]))


# ---------------------------------------------------------------------------
# Supabase REST client (minimal, no extra deps beyond requests)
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
            "Prefer": "return=minimal",
        })

    def insert_batch(self, table: str, rows: list[dict]) -> int:
        """Insert a batch; return count inserted."""
        if not rows:
            return 0
        url = f"{self.url}/rest/v1/{table}"
        resp = self.session.post(url, json=rows, timeout=60)
        if resp.status_code not in (200, 201):
            log.error("Insert failed: %s %s", resp.status_code, resp.text[:300])
            return 0
        # Prefer: return=minimal → no body. Count from header if present.
        content_range = resp.headers.get("content-range", "")
        if content_range.startswith("0-"):
            try:
                return int(content_range.split("/")[-1])
            except (ValueError, IndexError):
                pass
        return len(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Import Lichess puzzles into Supabase")
    ap.add_argument("--csv", default=DEFAULT_CSV, help="Path to lichess_db_puzzle.csv.zst")
    ap.add_argument("--max-per-bucket", type=int, default=DEFAULT_MAX_PER_BUCKET,
                    help="Max puzzles to keep per (theme, elo_band)")
    ap.add_argument("--dry-run", action="store_true", help="Don't insert, just report counts")
    ap.add_argument("--batch-size", type=int, default=500, help="Insert batch size")
    ap.add_argument("--limit", type=int, default=0, help="Stop after N input rows (0=no limit)")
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

    # Pass 1: stream, filter, bucket, sub-sample.
    buckets: dict[tuple[str, int], list[dict]] = defaultdict(list)
    seen = 0
    kept = 0
    for p in stream_puzzles(args.csv):
        seen += 1
        if args.limit and seen > args.limit:
            break
        if not should_keep(p):
            continue
        key = bucket_key(p)
        if len(buckets[key]) >= args.max_per_bucket:
            continue
        kept += 1
        buckets[key].append({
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
            "primary_theme": key[0],
            "elo_band": key[1],
        })
        if seen % 500000 == 0:
            log.info("Scanned %d rows, kept %d, buckets=%d", seen, kept, len(buckets))

    log.info("Pass 1 done: scanned %d, kept %d, buckets=%d", seen, kept, len(buckets))

    # Report bucket distribution
    theme_counts: dict[str, int] = defaultdict(int)
    for (theme, _band), rows in buckets.items():
        theme_counts[theme] += len(rows)
    log.info("Per-theme counts (top 20):")
    for theme, cnt in sorted(theme_counts.items(), key=lambda x: -x[1])[:20]:
        log.info("  %-20s %5d", theme, cnt)

    if args.dry_run:
        log.info("Dry run — not inserting.")
        return

    # Pass 2: insert in batches.
    all_rows = [r for rows in buckets.values() for r in rows]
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