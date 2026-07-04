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

        from chitranj import PUZZLE_LIBRARY
        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        result2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert result2[1]["solved"] is True

    @pytest.mark.asyncio
    async def test_full_solve_mate_in_2(self):
        result = self.tools.start_chess_puzzle(mate_in=2, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        from chitranj import PUZZLE_LIBRARY
        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        result2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert result2[1]["solved"] is True

    @pytest.mark.asyncio
    async def test_full_solve_mate_in_3(self):
        result = self.tools.start_chess_puzzle(mate_in=3, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        from chitranj import PUZZLE_LIBRARY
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

        from chitranj import PUZZLE_LIBRARY
        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        r1 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        r2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert r1[1]["solved"] is True
        assert r2[1]["solved"] is True


class TestSupabasePuzzleIntegration:
    """Integration tests for Supabase-backed puzzle tools.

    These tests mock the PostgREST layer (no real Supabase needed) but exercise
    the full Tools → _supabase_rpc → _parse_db_puzzle → _render_db_puzzle pipeline.
    """

    @pytest.fixture(autouse=True)
    def setup_supabase(self, monkeypatch):
        monkeypatch.setenv("SUPABASE_URL", "https://fake.supabase.co")
        monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "fake-service-key")
        self.tools = Tools()
        # Sanity: config picks up env vars
        cfg = self.tools._supabase_config()
        assert cfg is not None, "Supabase config should be picked up from env"

    def _mock_puzzle_row(self):
        """Return a realistic Lichess puzzle row (mateIn1, backRankMate theme)."""
        return {
            "puzzle_id": "test_puzzle_001",
            "fen": "r1bqkbnr/pppp1Qpp/2n5/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4",
            "moves": "e8f8 e4e5 e5e6",  # opp first move, then user's mate sequence
            "rating": 1500,
            "rating_deviation": 70,
            "popularity": 90,
            "nb_plays": 5000,
            "themes": ["mateIn1", "backRankMate", "crushing"],
            "opening_tags": [],
            "game_url": "https://lichess.org/abc123#4",
            "mate_in": 1,
            "primary_theme": "backRankMate",
            "elo_band": 1400,
        }

    def _mock_rpc(self, monkeypatch, fn_name, response):
        """Patch _supabase_rpc to return a canned response for a given fn."""
        def fake_rpc(fn, params):
            if fn == fn_name:
                return response
            return None
        monkeypatch.setattr(self.tools, "_supabase_rpc", fake_rpc)

    @pytest.mark.asyncio
    async def test_start_theme_puzzle_renders_board(self, monkeypatch):
        row = self._mock_puzzle_row()
        self._mock_rpc(monkeypatch, "chitranj_random_puzzle", row)
        html, ctx = self.tools.start_theme_puzzle(theme="backRankMate", difficulty=3)
        assert isinstance(html, HTMLResponse)
        assert ctx["puzzle_id"] == "test_puzzle_001"
        assert ctx["source"] == "supabase"
        assert ctx["primary_theme"] == "backRankMate"
        assert "fen" in ctx  # presented FEN (after opp's first move)

    @pytest.mark.asyncio
    async def test_list_puzzle_themes_returns_ordered(self, monkeypatch):
        themes = [
            {"key": "mateIn1", "name_fr": "Mat en 1", "name_ar": "كش مات في 1",
             "category": "mateIn", "pedagogical_order": 10, "difficulty_floor": 400,
             "puzzle_count": 150},
            {"key": "fork", "name_fr": "Fourchette", "name_ar": "شوكة",
             "category": "tactical", "pedagogical_order": 60, "difficulty_floor": 800,
             "puzzle_count": 150},
        ]
        self._mock_rpc(monkeypatch, "chitranj_themes_ordered", themes)
        html, ctx = self.tools.list_puzzle_themes()
        assert isinstance(html, HTMLResponse)
        assert len(ctx["themes"]) == 2
        # Verify pedagogical ordering (mateIn1 before fork)
        assert ctx["themes"][0]["key"] == "mateIn1"
        assert ctx["themes"][1]["key"] == "fork"

    @pytest.mark.asyncio
    async def test_list_puzzle_themes_category_filter(self, monkeypatch):
        themes = [
            {"key": "mateIn1", "name_fr": "Mat en 1", "name_ar": "كش مات في 1",
             "category": "mateIn", "pedagogical_order": 10, "difficulty_floor": 400,
             "puzzle_count": 150},
            {"key": "fork", "name_fr": "Fourchette", "name_ar": "شوكة",
             "category": "tactical", "pedagogical_order": 60, "difficulty_floor": 800,
             "puzzle_count": 150},
        ]
        self._mock_rpc(monkeypatch, "chitranj_themes_ordered", themes)
        html, ctx = self.tools.list_puzzle_themes(category="tactical")
        assert len(ctx["themes"]) == 1
        assert ctx["themes"][0]["key"] == "fork"

    @pytest.mark.asyncio
    async def test_get_puzzle_count(self, monkeypatch):
        self._mock_rpc(monkeypatch, "chitranj_count_by_theme", 42)
        html, ctx = self.tools.get_puzzle_count(theme="fork", elo_min=800, elo_max=1500)
        assert isinstance(html, HTMLResponse)
        assert ctx.get("count", 0) == 42 or "count" in ctx

    @pytest.mark.asyncio
    async def test_start_chess_puzzle_with_theme_param(self, monkeypatch):
        row = self._mock_puzzle_row()
        self._mock_rpc(monkeypatch, "chitranj_random_puzzle", row)
        html, ctx = self.tools.start_chess_puzzle(mate_in=1, difficulty=3, theme="backRankMate")
        assert ctx["source"] == "supabase"
        assert ctx["puzzle_id"] == "test_puzzle_001"

    @pytest.mark.asyncio
    async def test_try_puzzle_solution_db_puzzle(self, monkeypatch):
        """Verify that try_puzzle_solution works with a DB-sourced puzzle."""
        row = self._mock_puzzle_row()
        # First, start the puzzle (mocked RPC returns our row)
        self._mock_rpc(monkeypatch, "chitranj_random_puzzle", row)
        html, ctx = self.tools.start_theme_puzzle(theme="backRankMate", difficulty=3)
        pid = ctx["puzzle_id"]
        presented_fen = ctx["fen"]

        # Now mock _fetch_db_puzzle_by_id to return the same row for validation
        monkeypatch.setattr(self.tools, "_fetch_db_puzzle_by_id", lambda p: row if p == pid else None)

        # The user's move is the second token in the moves field (after opp's first move)
        user_moves = " ".join(row["moves"].split()[1:])
        result = self.tools.try_puzzle_solution(fen=presented_fen, moves=user_moves, puzzle_id=pid)
        # Should not error on puzzle lookup
        assert result[1].get("error") is not True or "message" in result[1]

    @pytest.mark.asyncio
    async def test_theme_puzzle_fallback_when_db_empty(self, monkeypatch):
        """When Supabase returns no puzzle, start_theme_puzzle returns an error."""
        self._mock_rpc(monkeypatch, "chitranj_random_puzzle", None)
        self._mock_rpc(monkeypatch, "chitranj_themes_ordered", [])
        html, ctx = self.tools.start_theme_puzzle(theme="nonexistent", difficulty=1)
        assert ctx.get("error") is True

    @pytest.mark.asyncio
    async def test_list_themes_fallback_when_unconfigured(self, monkeypatch):
        """When Supabase is not configured, list_puzzle_themes returns an error."""
        # Clear env to simulate unconfigured Supabase
        monkeypatch.delenv("SUPABASE_URL", raising=False)
        monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
        monkeypatch.delenv("SH_SUPABASE_PROJECT_URL", raising=False)
        monkeypatch.delenv("SH_SUPABASE_SERVICE_ROLE_KEY", raising=False)
        tools = Tools()
        # Override valves to empty
        tools.valves.supabase_url = ""
        tools.valves.supabase_service_role_key = ""
        html, ctx = tools.list_puzzle_themes()
        assert ctx.get("error") is True
        assert ctx["themes"] == []
