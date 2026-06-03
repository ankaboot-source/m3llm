"""
Integration tests for Chess plugin (Chitranj)
Tests via real Stockfish TCP server or Sunfish fallback.
"""

import asyncio
import pytest
import chess

from chitranj import ChessEngine, Tools
from fastapi.responses import HTMLResponse


STOCKFISH_HOST = "127.0.0.1"
STOCKFISH_PORT = 4081


async def _stockfish_available():
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(STOCKFISH_HOST, STOCKFISH_PORT),
            timeout=2.0,
        )
        writer.write(b"quit\n")
        await writer.drain()
        writer.close()
        return True
    except Exception:
        return False


class TestWithRealEngine:
    @pytest.fixture(autouse=True)
    async def setup_engine(self):
        if not await _stockfish_available():
            pytest.skip("Stockfish TCP server not available at {}:{}".format(STOCKFISH_HOST, STOCKFISH_PORT))
        self.engine = ChessEngine(host=STOCKFISH_HOST, port=STOCKFISH_PORT)
        connected = await self.engine._connect()
        if not connected:
            pytest.skip("Could not connect to Stockfish TCP server")

    async def test_play_move(self):
        board = chess.Board()
        board.push_uci("e2e4")
        move = await self.engine.play(board, difficulty=1)
        assert move in board.legal_moves

    async def test_analyse_position(self):
        board = chess.Board()
        info = await self.engine.analyse(board, depth=10)
        assert "score" in info
        assert "pv" in info

    async def test_get_hint(self):
        board = chess.Board()
        hint = await self.engine.get_hint(board, difficulty=1)
        assert hint in board.legal_moves

    async def test_multiple_moves_same_engine(self):
        board = chess.Board()
        for _ in range(3):
            move = await self.engine.play(board, difficulty=1)
            assert move in board.legal_moves
            board.push(move)


class TestWithSunfishFallback:
    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_start_game_sunfish(self):
        result = self.tools.start_chess_game(difficulty=1)
        assert isinstance(result[0], HTMLResponse)
        assert result[1]["fen"] == chess.STARTING_FEN
        assert result[1]["turn"] == "white"

    @pytest.mark.asyncio
    async def test_play_mini_game_sunfish(self):
        result = self.tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e4",
            difficulty=1,
        )
        assert isinstance(result[0], HTMLResponse)
        assert result[1]["status"] == "ongoing"
        assert result[1]["user_move_uci"] == "e2e4"
        assert "stockfish_move_uci" in result[1]
        board = chess.Board(result[1]["fen"])
        assert board.fullmove_number >= 1

    @pytest.mark.asyncio
    async def test_illegal_move(self):
        result = self.tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e5",
            difficulty=1,
        )
        assert isinstance(result[0], HTMLResponse)
        assert result[1].get("error") is True

    @pytest.mark.asyncio
    async def test_analyze_starting_position_sunfish(self):
        result = self.tools.analyze_position(
            fen=chess.STARTING_FEN,
            depth=5,
        )
        assert isinstance(result[0], HTMLResponse)
        assert "evaluation" in result[1]
        assert "best_move_uci" in result[1]

    @pytest.mark.asyncio
    async def test_get_hint_opening_sunfish(self):
        result = self.tools.get_hint(
            fen=chess.STARTING_FEN,
            difficulty=1,
        )
        assert isinstance(result[0], HTMLResponse)
        assert "suggested_move_uci" in result[1]
        board = chess.Board(chess.STARTING_FEN)
        uci = result[1]["suggested_move_uci"]
        move = chess.Move.from_uci(uci)
        assert move in board.legal_moves

    def test_checkmate_detection(self):
        board = chess.Board()
        for m in ["f2f3", "e7e5", "g2g4", "d8h4"]:
            board.push_uci(m)
        status = self.tools._game_status(board)
        assert status["status"] == "checkmate"
        assert status["winner"] == "Noirs"

    def test_draw_by_stalemate(self):
        fen = "7k/5K2/6Q1/8/8/8/8/8 b - - 0 1"
        board = chess.Board(fen)
        status = self.tools._game_status(board)
        assert status["status"] == "stalemate"

    @pytest.mark.asyncio
    async def test_sunfish_difficulty_affects_move_quality(self):
        """Higher difficulty should still produce legal moves (depth varies)."""
        result_low = self.tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e4",
            difficulty=1,
        )
        result_high = self.tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e4",
            difficulty=20,
        )
        # Both should be legal moves
        board_temp = chess.Board(chess.STARTING_FEN)
        board_temp.push_uci("e2e4")
        move_low = chess.Move.from_uci(result_low[1]["stockfish_move_uci"])
        assert move_low in board_temp.legal_moves

        move_high = chess.Move.from_uci(result_high[1]["stockfish_move_uci"])
        assert move_high in board_temp.legal_moves

    @pytest.mark.asyncio
    async def test_consecutive_moves_no_accumulated_slowness(self):
        """Multiple moves should each complete in reasonable time."""
        import time
        for _ in range(3):
            start = time.time()
            result = self.tools.make_chess_move(fen=chess.STARTING_FEN, move="e2e4", difficulty=1)
            elapsed = time.time() - start
            assert elapsed < 30, "Each move should complete in under 30 seconds"
            assert "stockfish_move_uci" in result[1]

    @pytest.mark.asyncio
    async def test_error_response_includes_fen(self):
        """Error responses should include the original FEN for recovery."""
        result = self.tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e5",
            difficulty=1,
        )
        assert result[1].get("error") is True
        assert "fen" in result[1]
        assert result[1]["fen"] == chess.STARTING_FEN


class TestWithPuzzles:
    """Integration tests for chess puzzle (coach) tools using Sunfish fallback."""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_start_puzzle_returns_valid_fen(self):
        result = self.tools.start_chess_puzzle(mate_in=2, difficulty=1)
        assert isinstance(result[0], HTMLResponse)
        fen = result[1]["fen"]
        board = chess.Board(fen)
        assert board.is_valid()
        assert result[1]["puzzle_id"] is not None

    @pytest.mark.asyncio
    async def test_full_solve_mate_in_1(self):
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        from puzzle_data import PUZZLE_LIBRARY
        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        result2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert result2[1]["solved"] is True

    @pytest.mark.asyncio
    async def test_full_solve_mate_in_2(self):
        result = self.tools.start_chess_puzzle(mate_in=2, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        from puzzle_data import PUZZLE_LIBRARY
        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        result2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert result2[1]["solved"] is True

    @pytest.mark.asyncio
    async def test_full_solve_mate_in_3(self):
        result = self.tools.start_chess_puzzle(mate_in=3, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        from puzzle_data import PUZZLE_LIBRARY
        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        result2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert result2[1]["solved"] is True

    @pytest.mark.asyncio
    async def test_wrong_move_returns_error(self):
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        result2 = self.tools.try_puzzle_solution(fen=fen, moves="a1a2", puzzle_id=pid)
        assert result2[1].get("error") is True
        assert "fen" in result2[1]

    @pytest.mark.asyncio
    async def test_reveal_solution(self):
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        pid = result[1]["puzzle_id"]

        result2 = self.tools.reveal_puzzle_solution(puzzle_id=pid)
        assert isinstance(result2[0], HTMLResponse)
        assert len(result2[1]["solution"]) > 0

    @pytest.mark.asyncio
    async def test_hint_returns_message(self):
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        hint = self.tools.get_puzzle_hint(fen=fen, puzzle_id=pid, hint_level=1)
        assert isinstance(hint[0], HTMLResponse)
        assert "message" in hint[1]
        assert hint[1]["hint_level"] == 1

    @pytest.mark.asyncio
    async def test_puzzle_idempotent_replay(self):
        """Same puzzle solution should work twice (stateless, FEN-based)."""
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        from puzzle_data import PUZZLE_LIBRARY
        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        r1 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        r2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert r1[1]["solved"] is True
        assert r2[1]["solved"] is True
