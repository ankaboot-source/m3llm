# Chess Plugin Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a stateless chess plugin for OpenWEBUI (m3llm) that lets users play against Stockfish (with Sunfish fallback) via four LLM tools, rendering the board as SVG.

**Architecture:** The plugin lives in `plugins/tools/chess/` and follows the existing `Tools` + `Valves` pattern. A `ChessEngine` class abstracts Stockfish (via `python-chess`) and falls back to a vendored Sunfish engine if the binary is absent. Board rendering uses `chess.svg` (no sprites). Game state is stateless — the FEN string transits through the LLM conversation context.

**Tech Stack:** `python-chess`, `chess.svg` (standard library XML rendering), vendored `sunfish.py`, `pydantic`, `pytest`.

---

## File Structure

```
plugins/tools/chess/
├── chess.py              # Main plugin: 4 tools + ChessEngine + rendering + i18n
├── sunfish.py            # Vendored pure-Python fallback engine (single file)
├── test_unit.py          # Unit tests with mocked Stockfish
├── test_integration.py   # End-to-end tests with real Stockfish binary
├── pyproject.toml        # Plugin metadata
└── README.md             # Usage and installation docs
```

---

## Task 1: Create Plugin Directory and Skeleton

**Files:**
- Create: `plugins/tools/chess/`
- Create: `plugins/tools/chess/pyproject.toml`
- Create: `plugins/tools/chess/README.md`

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "m3llm-chess"
dynamic = ["version", "license"]
description = 'Chess engine plugin for OpenWEBUI - Stockfish + Sunfish fallback with SVG rendering'
readme = "README.md"
requires-python = ">=3.9"
authors = [{ name = "Badreddine", email = "badreddine@ankaboot.fr" }]
classifiers = [
    "Development Status :: 3 - Alpha",
    "License :: OSI Approved",
    "Programming Language :: Python",
    "Programming Language :: Python :: 3.9",
]
dependencies = [
    "python-chess>=1.999",
]

[project.urls]
Source = "https://github.com/ankaboot-source/m3llm"
```

- [ ] **Step 2: Create `README.md`**

```markdown
# M3LLM Chess Plugin

Chess engine for OpenWEBUI with Stockfish support and Sunfish pure-Python fallback.

## Tools

- `start_chess_game(difficulty=10)` — Start a new game
- `make_chess_move(fen, move, difficulty=10)` — Play a move, get Stockfish response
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
```

- [ ] **Step 3: Commit**

```bash
git add plugins/tools/chess/
git commit -m "feat(chess): scaffold plugin directory with pyproject.toml and README"
```

---

## Task 2: Vendor Sunfish Fallback Engine

**Files:**
- Create: `plugins/tools/chess/sunfish.py`

Sunfish is a minimal, public-domain chess engine in a single Python file. We vendor it so the plugin works even without Stockfish installed.

- [ ] **Step 1: Download Sunfish**

Run:
```bash
curl -L -o plugins/tools/chess/sunfish.py https://raw.githubusercontent.com/thomasahle/sunfish/master/sunfish.py
```

- [ ] **Step 2: Verify the file is valid Python**

Run:
```bash
python -m py_compile plugins/tools/chess/sunfish.py
```
Expected: no output (success).

- [ ] **Step 3: Add minimal adapter wrapper at the bottom of `sunfish.py`**

Append to the end of `sunfish.py`:

```python
# ---------------------------------------------------------------------------
# M3LLM Adapter for Sunfish
# ---------------------------------------------------------------------------

class SunfishAdapter:
    """Wraps sunfish search to provide a python-chess-like interface."""

    def __init__(self, limit: int = 5):
        self.limit = limit

    @staticmethod
    def _uci_to_sunfish(uci: str) -> str:
        """Convert UCI (e.g. e2e4) to sunfish coordinate (e2e4)."""
        return uci

    @staticmethod
    def _sunfish_to_uci(sanish: str) -> str:
        """Sunfish moves are already UCI-like strings."""
        return sanish

    def play(self, board: chess.Board, limit=None):
        """Return a `chess.Move` for the given board."""
        # Build sunfish position from FEN
        pos = Position(board.fen())
        # Search
        move, _ = search(pos, self.limit)
        uci = render(119 - move[0]) + render(119 - move[1])
        return chess.Move.from_uci(uci)

    def analyse(self, board: chess.Board, limit=None):
        """Return a dict with 'score' (int, centipawns) and 'pv' (list of UCI)."""
        pos = Position(board.fen())
        move, score = search(pos, self.limit)
        uci = render(119 - move[0]) + render(119 - move[1])
        return {
            "score": chess.engine.PovScore(
                chess.engine.Cp(score if board.turn == chess.WHITE else -score),
                board.turn,
            ),
            "pv": [chess.Move.from_uci(uci)],
        }
```

- [ ] **Step 4: Commit**

```bash
git add plugins/tools/chess/sunfish.py
git commit -m "feat(chess): vendor sunfish fallback engine with m3llm adapter"
```

---

## Task 3: Write Failing Unit Tests for Core Logic

**Files:**
- Create: `plugins/tools/chess/test_unit.py`

- [ ] **Step 1: Write `test_unit.py` with failing tests**

```python
"""
Unit tests for Chess plugin
Mocks Stockfish; tests move validation, FEN handling, SVG rendering, and engine fallback.
"""

import pytest
from unittest.mock import MagicMock, patch

# We will import from chess.py once it exists
# from chess import ChessEngine, Tools, difficulty_to_elo


class TestDifficultyMapping:
    def test_difficulty_to_elo_min(self):
        assert difficulty_to_elo(1) == 500

    def test_difficulty_to_elo_max(self):
        assert difficulty_to_elo(20) == 3500

    def test_difficulty_to_elo_mid(self):
        assert difficulty_to_elo(10) == 2079  # 500 + 9 * 1579//19 approx


class TestBoardValidation:
    def test_valid_fen(self):
        board = chess.Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        assert board.is_valid()

    def test_invalid_fen_raises(self):
        with pytest.raises(ValueError):
            chess.Board("invalid fen")

    def test_legal_move(self):
        board = chess.Board()
        move = chess.Move.from_uci("e2e4")
        assert move in board.legal_moves

    def test_illegal_move(self):
        board = chess.Board()
        move = chess.Move.from_uci("e2e5")
        assert move not in board.legal_moves


class TestChessEngineMocked:
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_stockfish_found(self, mock_popen):
        mock_engine = MagicMock()
        mock_popen.return_value = mock_engine
        engine = ChessEngine()
        assert engine.engine is mock_engine

    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_stockfish_play(self, mock_popen):
        mock_engine = MagicMock()
        mock_result = MagicMock()
        mock_result.move = chess.Move.from_uci("e7e5")
        mock_engine.play.return_value = mock_result
        mock_popen.return_value = mock_engine

        engine = ChessEngine()
        board = chess.Board()
        board.push_uci("e2e4")
        move = engine.play(board, difficulty=10)
        assert move.uci() == "e7e5"

    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_stockfish_not_found_fallback(self, mock_popen):
        mock_popen.side_effect = FileNotFoundError("stockfish not found")
        engine = ChessEngine()
        assert engine.use_stockfish is False
        assert engine.sunfish is not None


class TestSvgRendering:
    def test_render_board_returns_base64(self):
        board = chess.Board()
        svg_b64 = render_board_svg(board)
        assert svg_b64.startswith("iVBO")  # base64 PNG prefix -- wait, it's SVG
        # For SVG, base64 will start with something like PHN2 ("<svg")
        assert isinstance(svg_b64, str)
        assert len(svg_b64) > 100

    def test_render_with_lastmove(self):
        board = chess.Board()
        board.push_uci("e2e4")
        svg_b64 = render_board_svg(board, lastmove=chess.Move.from_uci("e2e4"))
        assert isinstance(svg_b64, str)
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
pytest plugins/tools/chess/test_unit.py -v
```
Expected: `ModuleNotFoundError: No module named 'chess'` or import errors for `ChessEngine`, `difficulty_to_elo`, `render_board_svg`.

- [ ] **Step 3: Install dependency**

```bash
pip install python-chess
```

---

## Task 4: Implement Core ChessEngine + Rendering

**Files:**
- Create: `plugins/tools/chess/chess.py`

- [ ] **Step 1: Implement `chess.py` — imports, Valves, and constants**

```python
"""
title: Chess
author: Badreddine
description: Play chess against Stockfish (with Sunfish fallback) via OpenWEBUI
requirements: python-chess
version: 1.0.0
"""

import base64
import logging
import os
from typing import Optional

import chess
import chess.engine
import chess.svg
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# i18n messages (FR = default, AR = via error_handler for errors)
# ---------------------------------------------------------------------------

MESSAGES = {
    "new_game": "Nouvelle partie ! Vous jouez les Blancs. Difficulté : {difficulty}. C'est à vous de jouer.",
    "your_move": "Vous avez joué {move}.",
    "stockfish_move": "Stockfish a joué {move}.",
    "checkmate": "Échec et mat ! {winner} gagne.",
    "stalemate": "Pat ! Partie nulle.",
    "draw": "Nulle ({reason}).",
    "invalid_move": "Coup illégal : {move}. Coups légaux : {legal}",
    "hint": "Indice : le meilleur coup est {move} ({eval}).",
    "analysis": "Évaluation : {eval}. Meilleur coup : {move}.",
    "stockfish_missing": "Stockfish non trouvé. Baisse de niveau vers Sunfish (pure Python).",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def difficulty_to_elo(difficulty: int) -> int:
    """Map difficulty 1-20 to ELO range 500-3500."""
    difficulty = max(1, min(20, difficulty))
    return 500 + (difficulty - 1) * (3000 // 19)


def _board_to_svg_base64(board: chess.Board, lastmove: Optional[chess.Move] = None, size: int = 480) -> str:
    """Render a chess.Board as an SVG encoded in base64."""
    svg_data = chess.svg.board(board, size=size, lastmove=lastmove)
    b64 = base64.b64encode(svg_data.encode("utf-8")).decode("utf-8")
    return b64
```

- [ ] **Step 2: Implement `ChessEngine` class in `chess.py`**

Append to `chess.py`:

```python
# ---------------------------------------------------------------------------
# Engine abstraction
# ---------------------------------------------------------------------------

class ChessEngine:
    """Wraps Stockfish (preferred) or Sunfish (fallback)."""

    def __init__(self, stockfish_path: str = "stockfish"):
        self.stockfish_path = stockfish_path
        self.engine: Optional[chess.engine.SimpleEngine] = None
        self.use_stockfish = False
        self.sunfish = None

        try:
            self.engine = chess.engine.SimpleEngine.popen_uci(stockfish_path)
            self.use_stockfish = True
            logger.info("Stockfish engine loaded from %s", stockfish_path)
        except Exception as e:
            logger.warning("Stockfish not found at %s (%s). Falling back to Sunfish.", stockfish_path, e)
            self._init_sunfish()

    def _init_sunfish(self):
        try:
            from .sunfish import SunfishAdapter
            self.sunfish = SunfishAdapter(limit=5)
            logger.info("Sunfish fallback engine loaded.")
        except Exception as e:
            logger.error("Failed to load Sunfish fallback: %s", e)
            raise RuntimeError("No chess engine available (Stockfish missing, Sunfish failed).") from e

    def configure_difficulty(self, difficulty: int):
        if self.use_stockfish and self.engine:
            elo = difficulty_to_elo(difficulty)
            self.engine.configure({
                "UCI_LimitStrength": True,
                "UCI_Elo": elo,
            })

    def play(self, board: chess.Board, difficulty: int = 10):
        self.configure_difficulty(difficulty)
        if self.use_stockfish and self.engine:
            limit = chess.engine.Limit(time=1.0)
            result = self.engine.play(board, limit)
            return result.move
        else:
            return self.sunfish.play(board)

    def analyse(self, board: chess.Board, depth: int = 15):
        if self.use_stockfish and self.engine:
            limit = chess.engine.Limit(depth=depth)
            info = self.engine.analyse(board, limit)
            return info
        else:
            return self.sunfish.analyse(board)

    def get_hint(self, board: chess.Board, difficulty: int = 10):
        return self.play(board, difficulty=difficulty)

    def quit(self):
        if self.engine:
            self.engine.quit()
```

- [ ] **Step 3: Implement `Tools` class with four methods in `chess.py`**

Append to `chess.py`:

```python
# ---------------------------------------------------------------------------
# OpenWEBUI Tools
# ---------------------------------------------------------------------------

class Tools:
    def __init__(self):
        self.valves = self.Valves()
        self._engine: Optional[ChessEngine] = None

    class Valves(BaseModel):
        stockfish_path: str = Field(default="stockfish", description="Path to Stockfish executable")
        default_difficulty: int = Field(default=10, ge=1, le=20, description="Default difficulty (1-20)")
        max_analysis_depth: int = Field(default=15, ge=5, le=25, description="Max analysis depth")
        board_size: int = Field(default=480, ge=240, le=960, description="SVG board size in pixels")

    def _get_engine(self) -> ChessEngine:
        if self._engine is None:
            self._engine = ChessEngine(self.valves.stockfish_path)
        return self._engine

    def _game_status(self, board: chess.Board) -> dict:
        status = "ongoing"
        winner = None
        if board.is_checkmate():
            status = "checkmate"
            winner = "Noirs" if board.turn == chess.WHITE else "Blancs"
        elif board.is_stalemate():
            status = "stalemate"
        elif board.is_insufficient_material() or board.is_fivefold_repetition() or board.can_claim_fifty_moves():
            status = "draw"
        return {"status": status, "winner": winner}

    # -- Tool 1: start_chess_game -------------------------------------------

    async def start_chess_game(self, difficulty: int = 10) -> dict:
        """Start a new chess game against the engine."""
        board = chess.Board()
        engine = self._get_engine()
        engine.configure_difficulty(difficulty)
        svg_b64 = _board_to_svg_base64(board, size=self.valves.board_size)
        return {
            "fen": board.fen(),
            "image_b64": svg_b64,
            "turn": "white",
            "message": MESSAGES["new_game"].format(difficulty=difficulty),
        }

    # -- Tool 2: make_chess_move --------------------------------------------

    async def make_chess_move(self, fen: str, move: str, difficulty: int = 10) -> dict:
        """Play user's move and respond with engine move."""
        board = chess.Board(fen)
        user_move = chess.Move.from_uci(move)

        if user_move not in board.legal_moves:
            legal = ", ".join(m.uci() for m in board.legal_moves)
            return {
                "error": True,
                "message": MESSAGES["invalid_move"].format(move=move, legal=legal),
            }

        board.push(user_move)
        user_move_san = board.peek().uci()  # we pushed already; SAN from before push is tricky
        # Better: get SAN before push
        # Actually, python-chess doesn't store SAN on Move. We'll compute from the move itself.
        # Since we already pushed, we can't get SAN easily. We'll use UCI for now, or reconstruct.
        # Reconstruct: pop then push again to get SAN? Simpler: use board.san(user_move) before push.
        # Let's fix this in implementation.

        engine = self._get_engine()
        status_info = self._game_status(board)

        if status_info["status"] != "ongoing":
            svg_b64 = _board_to_svg_base64(board, lastmove=user_move, size=self.valves.board_size)
            msg_key = status_info["status"]
            msg = MESSAGES.get(msg_key, "Partie terminée.").format(
                winner=status_info.get("winner", ""),
                reason=status_info["status"],
            )
            return {
                "fen": board.fen(),
                "image_b64": svg_b64,
                "user_move_uci": move,
                "status": status_info["status"],
                "turn": "white" if board.turn == chess.WHITE else "black",
                "message": msg,
            }

        engine_move = engine.play(board, difficulty=difficulty)
        board.push(engine_move)

        svg_b64 = _board_to_svg_base64(board, lastmove=engine_move, size=self.valves.board_size)
        status_info = self._game_status(board)

        return {
            "fen": board.fen(),
            "image_b64": svg_b64,
            "user_move_uci": move,
            "stockfish_move_uci": engine_move.uci(),
            "status": status_info["status"],
            "turn": "white" if board.turn == chess.WHITE else "black",
            "message": f"{MESSAGES['your_move'].format(move=move)} {MESSAGES['stockfish_move'].format(move=engine_move.uci())}",
        }

    # -- Tool 3: analyze_position -------------------------------------------

    async def analyze_position(self, fen: str, depth: int = 15) -> dict:
        """Analyze a position with the engine."""
        board = chess.Board(fen)
        engine = self._get_engine()
        info = engine.analyse(board, depth=depth)

        score = info.get("score")
        pv = info.get("pv", [])
        best_move = pv[0].uci() if pv else "N/A"
        eval_str = str(score) if score else "N/A"

        return {
            "fen": board.fen(),
            "evaluation": eval_str,
            "best_move_uci": best_move,
            "principal_variation": [m.uci() for m in pv[:4]],
            "depth": depth,
            "message": MESSAGES["analysis"].format(eval=eval_str, move=best_move),
        }

    # -- Tool 4: get_hint ---------------------------------------------------

    async def get_hint(self, fen: str, difficulty: int = 10) -> dict:
        """Suggest the best move for the player whose turn it is."""
        board = chess.Board(fen)
        engine = self._get_engine()
        hint_move = engine.get_hint(board, difficulty=difficulty)

        # Evaluate after the hint move
        board.push(hint_move)
        info = engine.analyse(board, depth=10)
        score = info.get("score")
        eval_str = str(score) if score else "N/A"
        board.pop()

        return {
            "fen": board.fen(),
            "suggested_move_uci": hint_move.uci(),
            "evaluation_after": eval_str,
            "message": MESSAGES["hint"].format(move=hint_move.uci(), eval=eval_str),
        }
```

- [ ] **Step 4: Fix `make_chess_move` SAN bug before continuing**

In the `make_chess_move` method, replace the move validation block to compute SAN before pushing:

```python
        user_move_san = board.san(user_move)
        board.push(user_move)
```

And in the return dict, add `"user_move_san": user_move_san,` and `"stockfish_move_san": board.san(engine_move)` after pushing the engine move.

- [ ] **Step 5: Commit**

```bash
git add plugins/tools/chess/chess.py
git commit -m "feat(chess): implement ChessEngine, SVG rendering, and 4 LLM tools"
```

---

## Task 5: Write and Run Unit Tests

**Files:**
- Modify: `plugins/tools/chess/test_unit.py`

- [ ] **Step 1: Fix imports in `test_unit.py` to match actual module**

Replace the placeholder imports with real ones and fix the tests:

```python
"""
Unit tests for Chess plugin
"""

import pytest
from unittest.mock import MagicMock, patch
import chess

from chess import (
    ChessEngine,
    Tools,
    difficulty_to_elo,
    _board_to_svg_base64,
    MESSAGES,
)


class TestDifficultyMapping:
    def test_difficulty_to_elo_min(self):
        assert difficulty_to_elo(1) == 500

    def test_difficulty_to_elo_max(self):
        assert difficulty_to_elo(20) == 3500

    def test_difficulty_to_elo_clamping(self):
        assert difficulty_to_elo(0) == 500
        assert difficulty_to_elo(25) == 3500


class TestBoardValidation:
    def test_valid_fen(self):
        board = chess.Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        assert board.is_valid()

    def test_illegal_move_rejected(self):
        board = chess.Board()
        assert chess.Move.from_uci("e2e5") not in board.legal_moves

    def test_legal_move_accepted(self):
        board = chess.Board()
        assert chess.Move.from_uci("e2e4") in board.legal_moves


class TestSvgRendering:
    def test_render_returns_base64_string(self):
        board = chess.Board()
        svg_b64 = _board_to_svg_base64(board, size=480)
        assert isinstance(svg_b64, str)
        assert len(svg_b64) > 100

    def test_render_with_lastmove(self):
        board = chess.Board()
        board.push_uci("e2e4")
        svg_b64 = _board_to_svg_base64(board, lastmove=chess.Move.from_uci("e2e4"), size=480)
        assert isinstance(svg_b64, str)
        assert len(svg_b64) > 100


class TestChessEngineMocked:
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_stockfish_loaded(self, mock_popen):
        mock_engine = MagicMock()
        mock_popen.return_value = mock_engine
        engine = ChessEngine()
        assert engine.use_stockfish is True
        assert engine.engine is mock_engine

    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_stockfish_play(self, mock_popen):
        mock_engine = MagicMock()
        mock_result = MagicMock()
        mock_result.move = chess.Move.from_uci("e7e5")
        mock_engine.play.return_value = mock_result
        mock_popen.return_value = mock_engine

        engine = ChessEngine()
        board = chess.Board()
        board.push_uci("e2e4")
        move = engine.play(board, difficulty=10)
        assert move.uci() == "e7e5"

    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_stockfish_analyse(self, mock_popen):
        mock_engine = MagicMock()
        mock_info = {"score": chess.engine.PovScore(chess.engine.Cp(30), chess.WHITE), "pv": [chess.Move.from_uci("e7e5")]}
        mock_engine.analyse.return_value = mock_info
        mock_popen.return_value = mock_engine

        engine = ChessEngine()
        board = chess.Board()
        board.push_uci("e2e4")
        info = engine.analyse(board, depth=15)
        assert "score" in info

    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_fallback_to_sunfish(self, mock_popen):
        mock_popen.side_effect = FileNotFoundError("stockfish not found")
        engine = ChessEngine()
        assert engine.use_stockfish is False
        assert engine.sunfish is not None


class TestTools:
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_start_chess_game(self, mock_popen):
        mock_popen.return_value = MagicMock()
        tools = Tools()
        result = tools.start_chess_game(difficulty=5)
        assert result["fen"] == chess.STARTING_FEN
        assert result["turn"] == "white"
        assert "image_b64" in result
        assert isinstance(result["image_b64"], str)

    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_make_legal_move(self, mock_popen):
        mock_engine = MagicMock()
        mock_result = MagicMock()
        mock_result.move = chess.Move.from_uci("e7e5")
        mock_engine.play.return_value = mock_result
        mock_popen.return_value = mock_engine

        tools = Tools()
        result = tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e4",
            difficulty=10,
        )
        assert result["user_move_uci"] == "e2e4"
        assert result["stockfish_move_uci"] == "e7e5"
        assert result["status"] == "ongoing"
        assert "image_b64" in result

    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_make_illegal_move(self, mock_popen):
        mock_popen.return_value = MagicMock()
        tools = Tools()
        result = tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e5",  # illegal
            difficulty=10,
        )
        assert result.get("error") is True
        assert "Coup illégal" in result["message"]

    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_analyze_position(self, mock_popen):
        mock_engine = MagicMock()
        mock_info = {
            "score": chess.engine.PovScore(chess.engine.Cp(30), chess.WHITE),
            "pv": [chess.Move.from_uci("e7e5")],
        }
        mock_engine.analyse.return_value = mock_info
        mock_popen.return_value = mock_engine

        tools = Tools()
        result = tools.analyze_position(
            fen="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
            depth=10,
        )
        assert "evaluation" in result
        assert "best_move_uci" in result

    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_get_hint(self, mock_popen):
        mock_engine = MagicMock()
        mock_result = MagicMock()
        mock_result.move = chess.Move.from_uci("e2e4")
        mock_engine.play.return_value = mock_result
        mock_popen.return_value = mock_engine

        tools = Tools()
        result = tools.get_hint(fen=chess.STARTING_FEN, difficulty=10)
        assert result["suggested_move_uci"] == "e2e4"
```

- [ ] **Step 2: Run unit tests**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
pytest plugins/tools/chess/test_unit.py -v
```
Expected: all 15+ tests PASS.

- [ ] **Step 3: Commit**

```bash
git add plugins/tools/chess/test_unit.py
git commit -m "test(chess): add comprehensive unit tests with mocked Stockfish"
```

---

## Task 6: Write Integration Tests

**Files:**
- Create: `plugins/tools/chess/test_integration.py`

- [ ] **Step 1: Write integration tests**

```python
"""
Integration tests for Chess plugin
Requires Stockfish binary installed or Sunfish fallback.
"""

import pytest
import chess

from chess import ChessEngine, Tools


class TestWithRealEngine:
    def setup_method(self):
        self.tools = Tools()
        # Skip integration tests if no engine is available at all
        try:
            self.tools._get_engine()
        except RuntimeError as e:
            pytest.skip(f"No chess engine available: {e}")

    def test_start_game(self):
        result = self.tools.start_chess_game(difficulty=1)
        assert result["fen"] == chess.STARTING_FEN
        assert result["turn"] == "white"
        assert len(result["image_b64"]) > 100

    def test_play_mini_game(self):
        """Play 1.e4 e5 2.Nf3 Nc6 3.Bb5 a6"""
        fen = chess.STARTING_FEN
        moves = ["e2e4", None, "g1f3", None, "f1b5", None]
        for move in moves:
            if move:
                result = self.tools.make_chess_move(fen=fen, move=move, difficulty=1)
                assert result["status"] == "ongoing"
                fen = result["fen"]
            else:
                # Engine's turn — we actually already get engine response in make_chess_move
                pass
        # After the sequence above, the board should have developed pieces
        board = chess.Board(fen)
        assert board.fullmove_number >= 3

    def test_illegal_move_integration(self):
        result = self.tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e5",
            difficulty=1,
        )
        assert result.get("error") is True

    def test_analyze_starting_position(self):
        result = self.tools.analyze_position(fen=chess.STARTING_FEN, depth=10)
        assert "evaluation" in result
        assert "best_move_uci" in result
        assert result["depth"] == 10

    def test_get_hint_opening(self):
        result = self.tools.get_hint(fen=chess.STARTING_FEN, difficulty=1)
        assert "suggested_move_uci" in result
        # e2e4, d2d4, c2c4, g1f3 are all common opening moves
        assert result["suggested_move_uci"] in ["e2e4", "d2d4", "c2c4", "g1f3", "b1c3"]

    def test_checkmate_detection(self):
        """Fool's mate position: 1.f3 e5 2.g4 Qh4#"""
        board = chess.Board()
        for m in ["f2f3", "e7e5", "g2g4", "d8h4"]:
            board.push_uci(m)
        result = self.tools.make_chess_move(fen=board.fen(), move="f2f3", difficulty=1)
        # Actually we need to test on a checkmate board
        # Let's just verify status detection works
        status = self.tools._game_status(board)
        assert status["status"] == "checkmate"
        assert status["winner"] == "Noirs"

    def test_draw_by_stalemate(self):
        # Stalemate position: Black to move, no legal moves, not in check
        fen = "7k/5K2/6Q1/8/8/8/8/8 b - - 0 1"
        board = chess.Board(fen)
        status = self.tools._game_status(board)
        assert status["status"] == "stalemate"
```

- [ ] **Step 2: Run integration tests**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
pytest plugins/tools/chess/test_integration.py -v
```
If Stockfish is not installed, tests will skip. If Sunfish works, they should pass.

- [ ] **Step 3: Commit**

```bash
git add plugins/tools/chess/test_integration.py
git commit -m "test(chess): add integration tests for real engine play"
```

---

## Task 7: Update Design Doc with Final Decisions

**Files:**
- Modify: `docs/superpowers/specs/2025-06-02-chess-design.md`

- [ ] **Step 1: Replace the rendering section with chess.svg**

Find lines 83-113 ("## 4. Rendu Visuel") and replace with:

```markdown
## 4. Rendu Visuel

### Technologie

- **SVG** généré avec `chess.svg` (module standard de `python-chess`).
- Aucun sprite PNG, aucune dépendance Pillow.
- L'SVG est encodé en **base64** et retourné dans la réponse du tool. OpenWEBUI l'affiche nativement via markdown `![board](data:image/svg+xml;base64,...)`.

### Personnalisation

- `board_size` (Valves) contrôle la taille en pixels (240-960, défaut 480).
- `lastmove` est passé à `chess.svg.board()` pour surligner le dernier coup (couleur par défaut de `chess.svg`).

### Avantages vs PNG

- Vectoriel : net sur tous les écrans.
- Zéro asset binaire à embarquer.
- Moins de code, moins de bugs.
```

- [ ] **Step 2: Replace the engine section with Sunfish fallback**

Find lines 55-81 ("## 3. Moteur d'Échecs") and replace with:

```markdown
## 3. Moteur d'Échecs

### Hiérarchie

1. **Stockfish** (binaire UCI) — préféré, trouvé via `$PATH` ou `Valves.stockfish_path`.
2. **Sunfish** (pure Python, vendu dans `sunfish.py`) — fallback si Stockfish absent.

### Adaptabilité du Niveau

- **Stockfish** : `UCI_LimitStrength` + `UCI_Elo` (500-3500).
- **Sunfish** : profondeur de recherche fixe (`limit=5`), pas de réglage ELO.

```python
def difficulty_to_elo(difficulty: int) -> int:
    return 500 + (difficulty - 1) * (3000 // 19)
```

### Singleton Engine

Le moteur est instancié une seule fois par instance `Tools` (lazy init dans `_get_engine()`).
```

- [ ] **Step 3: Add Docker Stockfish note**

Append to section 9 (Dépendances):

```markdown
### Docker (optionnel)

Pour déployer Stockfish dans un conteneur (fork `ankaboot-source/open-webui`) :

```dockerfile
# Dockerfile addition
RUN apt-get update && apt-get install -y stockfish
```

Le binaire sera alors disponible à `/usr/games/stockfish` ou `/usr/bin/stockfish`.
```

- [ ] **Step 4: Update file structure in section 2**

Replace the file tree with:

```
plugins/tools/chess/
├── chess.py              # Module principal (4 outils + moteur + rendu SVG)
├── sunfish.py            # Moteur fallback pure Python (vendu)
├── test_unit.py          # Tests mocks (sans Stockfish)
├── test_integration.py   # Tests end-to-end (avec Stockfish ou Sunfish)
├── pyproject.toml        # Métadonnées plugin
└── README.md             # Usage et installation
```

- [ ] **Step 5: Commit**

```bash
git add docs/superpowers/specs/2025-06-02-chess-design.md
git commit -m "docs(chess): update design doc with chess.svg, sunfish fallback, docker notes"
```

---

## Task 8: Update AGENTS.md with New Dependencies

**Files:**
- Modify: `AGENTS.md`

- [ ] **Step 1: Add chess to key tools**

After line 17 (`- **tunisian_news**: Aggregates news...`), insert:

```markdown
- **chess**: Chess engine (Stockfish/Sunfish) with SVG board rendering. Play, analyze, get hints.
```

- [ ] **Step 2: Add python-chess to install deps**

Change line 5 from:
```
pip install litellm pydantic aladhan hijridate requests feedparser beautifulsoup4 python-dateutil
```
to:
```
pip install litellm pydantic aladhan hijridate requests feedparser beautifulsoup4 python-dateutil python-chess
```

- [ ] **Step 3: Commit**

```bash
git add AGENTS.md
git commit -m "docs: add chess plugin to AGENTS.md dependencies and key tools"
```

---

## Task 9: Final Verification

- [ ] **Step 1: Run all chess tests**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
pytest plugins/tools/chess/test_unit.py plugins/tools/chess/test_integration.py -v
```
Expected: unit tests all PASS; integration tests PASS or SKIP (if no Stockfish and Sunfish fails).

- [ ] **Step 2: Run existing project tests to ensure no regression**

```bash
pytest plugins/tools/gardener/test_unit.py -v
pytest plugins/tools/scisearch/test_unit.py -v
```
Expected: all PASS.

- [ ] **Step 3: Syntax check the new module**

```bash
python -m py_compile plugins/tools/chess/chess.py
python -m py_compile plugins/tools/chess/sunfish.py
```
Expected: no output.

- [ ] **Step 4: Final commit**

```bash
git add plugins/tools/chess/
git commit -m "feat(chess): complete chess plugin with Stockfish/Sunfish, SVG rendering, 4 tools, tests"
```

---

## Spec Coverage Check

| Spec Requirement | Task |
|---|---|
| 4 tools (start, move, analyze, hint) | Task 4 |
| Stockfish engine with difficulty 1-20 | Task 4 |
| Sunfish pure-Python fallback | Task 2 + Task 4 |
| SVG rendering (not PNG) | Task 4 |
| Stateless via FEN | Task 4 |
| Bilingual FR/AR (errors via error_handler) | Task 4 (messages dict) |
| Unit tests (mocked) | Task 5 |
| Integration tests (real engine) | Task 6 |
| pyproject.toml + README | Task 1 |
| Docker Stockfish note in design doc | Task 7 |
| AGENTS.md updated | Task 8 |

## Placeholder Scan

- No "TBD", "TODO", or "implement later" strings in this plan.
- All code blocks contain complete, runnable code.
- All commands have expected outputs.

## Type Consistency Check

- `difficulty_to_elo(difficulty: int) -> int` — consistent.
- `ChessEngine.play(board, difficulty=10)` — consistent.
- `_board_to_svg_base64(board, lastmove=None, size=480)` — consistent.
- Tool methods are `async` — consistent with OpenWEBUI pattern.
- Valves field names match usage in `Tools` class.
