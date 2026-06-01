# Chitranj (شطرنج)

Chess engine plugin for OpenWEBUI with Stockfish support and Sunfish pure-Python fallback.

## Tools

- `start_chess_game(difficulty=10)` — Start a new game
- `make_chess_move(fen, move, difficulty=10)` — Play a move, get engine response
- `analyze_position(fen, depth=15)` — Analyze a position
- `get_hint(fen, difficulty=10)` — Get a hint for the current player

## Rendering

Boards are rendered as SVG using `chess.svg` and returned as base64 data URIs.

## Engine Fallback

1. Try Stockfish binary (path configurable via `stockfish_path` valve)
2. Fallback to vendored Sunfish engine (pure Python, no binary needed)

## Installation

```bash
pip install python-chess
# Optional: install Stockfish for stronger play
sudo apt install stockfish
```
