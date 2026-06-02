"""
Unit tests for Chess plugin (Chitranj)
Mocks Stockfish; tests move validation, FEN handling, SVG rendering, and engine fallback.
"""

import pytest
from unittest.mock import MagicMock, patch
import chess

from chitranj import (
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
        mock_info = {
            "score": chess.engine.PovScore(chess.engine.Cp(30), chess.WHITE),
            "pv": [chess.Move.from_uci("e7e5")],
        }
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
    async def test_start_chess_game(self, mock_popen):
        mock_popen.return_value = MagicMock()
        tools = Tools()
        result = await tools.start_chess_game(difficulty=5)
        assert result["fen"] == chess.STARTING_FEN
        assert result["turn"] == "white"
        assert "image_b64" in result
        assert isinstance(result["image_b64"], str)

    @patch("chess.engine.SimpleEngine.popen_uci")
    async def test_start_chess_game_does_not_init_engine(self, mock_popen):
        tools = Tools()
        result = await tools.start_chess_game(difficulty=5)
        assert result["fen"] == chess.STARTING_FEN
        mock_popen.assert_not_called()

    @patch("chess.engine.SimpleEngine.popen_uci")
    async def test_start_chess_game_does_not_init_engine(self, mock_popen):
        tools = Tools()
        result = await tools.start_chess_game(difficulty=5)
        assert result["fen"] == chess.STARTING_FEN
        mock_popen.assert_not_called()

    @patch("chess.engine.SimpleEngine.popen_uci")
    async def test_make_legal_move(self, mock_popen):
        mock_engine = MagicMock()
        mock_result = MagicMock()
        mock_result.move = chess.Move.from_uci("e7e6")  # legal reply after 1.e4
        mock_engine.play.return_value = mock_result
        mock_popen.return_value = mock_engine

        tools = Tools()
        result = await tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e4",
            difficulty=10,
        )
        assert result["user_move_uci"] == "e2e4"
        assert result["stockfish_move_uci"] == "e7e6"
        assert result["status"] == "ongoing"
        assert "image_b64" in result

    @patch("chess.engine.SimpleEngine.popen_uci")
    async def test_make_illegal_move(self, mock_popen):
        mock_popen.return_value = MagicMock()
        tools = Tools()
        result = await tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e5",  # illegal
            difficulty=10,
        )
        assert result.get("error") is True
        assert "Coup illégal" in result["message"]

    @patch("chess.engine.SimpleEngine.popen_uci")
    async def test_analyze_position(self, mock_popen):
        mock_engine = MagicMock()
        mock_info = {
            "score": chess.engine.PovScore(chess.engine.Cp(30), chess.WHITE),
            "pv": [chess.Move.from_uci("e7e5")],
        }
        mock_engine.analyse.return_value = mock_info
        mock_popen.return_value = mock_engine

        tools = Tools()
        result = await tools.analyze_position(
            fen="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
            depth=10,
        )
        assert "evaluation" in result
        assert "best_move_uci" in result

    @patch("chess.engine.SimpleEngine.popen_uci")
    async def test_get_hint(self, mock_popen):
        mock_engine = MagicMock()
        mock_result = MagicMock()
        mock_result.move = chess.Move.from_uci("e2e4")
        mock_engine.play.return_value = mock_result
        mock_popen.return_value = mock_engine

        tools = Tools()
        result = await tools.get_hint(fen=chess.STARTING_FEN, difficulty=10)
        assert result["suggested_move_uci"] == "e2e4"
