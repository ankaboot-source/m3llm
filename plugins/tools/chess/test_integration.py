"""
Integration tests for Chess plugin (Chitranj)
Requires Stockfish binary installed or Sunfish fallback.
"""

import pytest
import chess

from chitranj import ChessEngine, Tools


class TestWithRealEngine:
    def setup_method(self):
        self.tools = Tools()
        # Skip integration tests if no engine is available at all
        try:
            self.tools._get_engine()
        except RuntimeError as e:
            pytest.skip(f"No chess engine available: {e}")

    async def test_start_game(self):
        result = await self.tools.start_chess_game(difficulty=1)
        assert result["fen"] == chess.STARTING_FEN
        assert result["turn"] == "white"
        assert len(result["image_b64"]) > 100

    async def test_play_mini_game(self):
        """Play 1.e4 and get engine response"""
        result = await self.tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e4",
            difficulty=1,
        )
        assert result["status"] == "ongoing"
        assert result["user_move_uci"] == "e2e4"
        assert "stockfish_move_uci" in result
        board = chess.Board(result["fen"])
        assert board.fullmove_number >= 1

    async def test_illegal_move_integration(self):
        result = await self.tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e5",
            difficulty=1,
        )
        assert result.get("error") is True

    async def test_analyze_starting_position(self):
        result = await self.tools.analyze_position(
            fen=chess.STARTING_FEN,
            depth=10,
        )
        assert "evaluation" in result
        assert "best_move_uci" in result
        assert result["depth"] == 10

    async def test_get_hint_opening(self):
        result = await self.tools.get_hint(
            fen=chess.STARTING_FEN,
            difficulty=1,
        )
        assert "suggested_move_uci" in result
        # Verify the suggested move is legal on the starting board
        board = chess.Board(chess.STARTING_FEN)
        uci = result["suggested_move_uci"]
        move = chess.Move.from_uci(uci)
        assert move in board.legal_moves, f"Suggested move {uci} is not legal"

    def test_checkmate_detection(self):
        """Fool's mate position: 1.f3 e5 2.g4 Qh4#"""
        board = chess.Board()
        for m in ["f2f3", "e7e5", "g2g4", "d8h4"]:
            board.push_uci(m)
        status = self.tools._game_status(board)
        assert status["status"] == "checkmate"
        assert status["winner"] == "Noirs"

    def test_draw_by_stalemate(self):
        # Stalemate position: Black to move, no legal moves, not in check
        fen = "7k/5K2/6Q1/8/8/8/8/8 b - - 0 1"
        board = chess.Board(fen)
        status = self.tools._game_status(board)
        assert status["status"] == "stalemate"
