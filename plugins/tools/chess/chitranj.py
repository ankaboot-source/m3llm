"""
title: Chitranj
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
    return round(500 + (difficulty - 1) * (3000 / 19))


def _board_to_svg_base64(board: chess.Board, lastmove: Optional[chess.Move] = None, size: int = 480) -> str:
    """Render a chess.Board as an SVG encoded in base64."""
    svg_data = chess.svg.board(board, size=size, lastmove=lastmove)
    b64 = base64.b64encode(svg_data.encode("utf-8")).decode("utf-8")
    return b64


# ---------------------------------------------------------------------------
# Sunfish adapter wrapper
# ---------------------------------------------------------------------------

class SunfishAdapterWrapper:
    """Wraps the vendored SunfishAdapter to match python-chess interface."""

    def __init__(self, limit: int = 5):
        self.limit = limit
        self._adapter = None

    def _get_adapter(self):
        if self._adapter is None:
            from sunfish import SunfishAdapter
            self._adapter = SunfishAdapter(limit=self.limit)
        return self._adapter

    def play(self, board: chess.Board):
        """Return a Move for the given board."""
        adapter = self._get_adapter()
        uci = adapter.play(board.fen())
        return chess.Move.from_uci(uci)

    def analyse(self, board: chess.Board):
        """Return a dict with 'score' (PovScore) and 'pv' (list of Move)."""
        adapter = self._get_adapter()
        result = adapter.analyse(board.fen())
        score = result.get("score", 0)
        pv_uci = result.get("pv", [])
        pov_score = chess.engine.PovScore(
            chess.engine.Cp(score if board.turn == chess.WHITE else -score),
            board.turn,
        )
        pv = [chess.Move.from_uci(m) for m in pv_uci]
        return {"score": pov_score, "pv": pv}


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
            self.sunfish = SunfishAdapterWrapper(limit=5)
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

        user_move_san = board.san(user_move)
        board.push(user_move)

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
                "user_move_san": user_move_san,
                "status": status_info["status"],
                "turn": "white" if board.turn == chess.WHITE else "black",
                "message": msg,
            }

        engine_move = engine.play(board, difficulty=difficulty)
        stockfish_move_san = board.san(engine_move)
        board.push(engine_move)

        svg_b64 = _board_to_svg_base64(board, lastmove=engine_move, size=self.valves.board_size)
        status_info = self._game_status(board)

        return {
            "fen": board.fen(),
            "image_b64": svg_b64,
            "user_move_uci": move,
            "user_move_san": user_move_san,
            "stockfish_move_uci": engine_move.uci(),
            "stockfish_move_san": stockfish_move_san,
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
