# Chitranj (شطرنج)

Chess engine plugin for OpenWEBUI with Stockfish support, Sunfish pure-Python fallback, and a large Lichess puzzle library (Supabase-backed).

## Tools

### Game play
- `start_chess_game(difficulty=10)` — Start a new game
- `make_chess_move(fen, move, difficulty=10)` — Play a move, get engine response
- `analyze_position(fen, depth=15)` — Analyze a position
- `get_hint(fen, difficulty=10)` — Get a hint for the current player

### Puzzles (mate-in, from PUZZLE_LIBRARY fallback or Supabase DB)
- `start_chess_puzzle(mate_in=2, difficulty=1, theme="")` — Start a puzzle by mate-in length (1-5) and/or theme
- `try_puzzle_solution(fen, moves, puzzle_id)` — Validate a solution (UCI moves space-separated)
- `get_puzzle_hint(fen, puzzle_id, hint_level=1)` — Progressive hints (1=eval+theme, 2=key piece, 3=first move)
- `reveal_puzzle_solution(puzzle_id)` — Reveal the full solution

### Theme-based puzzles (Supabase DB only)
- `list_puzzle_themes(category="")` — List themes in pedagogical order (optional category filter)
- `start_theme_puzzle(theme, difficulty=1)` — Start a puzzle by theme (e.g. `fork`, `pin`, `backRankMate`)
- `get_puzzle_count(theme="", elo_min=0, elo_max=9999)` — Count available puzzles

### Lessons
- `get_lesson_exercise(topic, level, index=0)` — Structured lesson exercise

## Puzzle library

Two backends, tried in order:

1. **Supabase DB** (if `supabase_url` + `supabase_service_role_key` valves or env vars are set):
   - `chitranj_puzzles` table — curated Lichess DB subset (popularity ≥ 80, stable rating).
   - `chitranj_themes` table — theme metadata with pedagogical ordering (FR/AR names, difficulty floor).
   - RPCs: `chitranj_random_puzzle`, `chitranj_count_by_theme`, `chitranj_themes_ordered`.
   - Populated by `scripts/import_lichess_puzzles.py` from `lichess_db_puzzle.csv.zst`.
2. **PUZZLE_LIBRARY** (fallback) — 156 hardcoded mate-in puzzles, always available offline.

### Importing the Lichess DB

```bash
# 1. Download the CSV (≈2 GB compressed)
wget https://database.lichess.org/lichess_db_puzzle.csv.zst -O /tmp/lichess_db_puzzle.csv.zst

# 2. Run the import script (filters popularity ≥ 80, sub-samples per theme/Elo band)
pip install zstandard requests
export SUPABASE_URL=...
export SUPABASE_SERVICE_ROLE_KEY=...
python scripts/import_lichess_puzzles.py --csv /tmp/lichess_db_puzzle.csv.zst --max-per-bucket 150

# Dry run (no insert, just report counts):
python scripts/import_lichess_puzzles.py --dry-run
```

## Rendering

Boards are rendered as SVG using `chess.svg` and returned as base64 data URIs.

## Engine Fallback

1. Try Stockfish TCP (host/port configurable via `stockfish_host`/`stockfish_port` valves)
2. Fallback to vendored Sunfish engine (pure Python, no binary needed)

## Valves

| Valve | Default | Description |
|---|---|---|
| `stockfish_host` | `stockfish` | Stockfish TCP hostname |
| `stockfish_port` | `4081` | Stockfish TCP port |
| `default_difficulty` | `10` | Engine difficulty (1-20) |
| `max_analysis_depth` | `15` | Max analysis depth (5-25) |
| `board_size` | `480` | SVG board size in pixels (240-960) |
| `supabase_url` | `""` | Supabase project URL (or `SUPABASE_URL` env) |
| `supabase_service_role_key` | `""` | Supabase service role key (or `SUPABASE_SERVICE_ROLE_KEY` env) |
| `puzzle_elo_min` | `400` | Min Elo for puzzle selection |
| `puzzle_elo_max` | `2200` | Max Elo for puzzle selection |
| `puzzle_popularity_min` | `80` | Min popularity filter |

## Installation

```bash
pip install python-chess requests supabase
# Optional: install Stockfish for stronger play
sudo apt install stockfish
```
