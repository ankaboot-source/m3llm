"""
Unit tests for Chess plugin (Chitranj)
Mocks TCP connection to Stockfish; tests move validation, FEN handling, SVG rendering, and engine fallback.
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch, call
import chess

from fastapi.responses import HTMLResponse

from chitranj import (
    ChessEngine,
    Tools,
    difficulty_to_elo,
    difficulty_to_sunfish_depth,
    _board_to_svg_base64,
    _board_to_html_response,
    MESSAGES,
    LESSON_EXERCISES,
)


def _fake_reader(lines):
    reader = AsyncMock()
    responses = list(lines)
    index = 0

    async def _readline():
        nonlocal index
        if index < len(responses):
            result = responses[index]
            index += 1
            return (result + "\n").encode()
        return b""

    reader.readline = _readline
    return reader


def _make_mock_tcp(uci_lines):
    reader = _fake_reader(uci_lines)
    writer = AsyncMock()
    return reader, writer


class TestDifficultyMapping:
    def test_difficulty_to_elo_min(self):
        assert difficulty_to_elo(1) == 500

    def test_difficulty_to_elo_max(self):
        assert difficulty_to_elo(20) == 3500

    def test_difficulty_to_elo_clamping(self):
        assert difficulty_to_elo(0) == 500
        assert difficulty_to_elo(25) == 3500

    def test_difficulty_to_sunfish_depth_low(self):
        """Difficulty 1-5 maps to depth 2."""
        assert difficulty_to_sunfish_depth(1) == 2
        assert difficulty_to_sunfish_depth(5) == 2

    def test_difficulty_to_sunfish_depth_mid_low(self):
        """Difficulty 6-10 maps to depth 3."""
        assert difficulty_to_sunfish_depth(6) == 3
        assert difficulty_to_sunfish_depth(10) == 3

    def test_difficulty_to_sunfish_depth_mid_high(self):
        """Difficulty 11-15 maps to depth 4."""
        assert difficulty_to_sunfish_depth(11) == 4
        assert difficulty_to_sunfish_depth(15) == 4

    def test_difficulty_to_sunfish_depth_high(self):
        """Difficulty 16-18 maps to depth 5."""
        assert difficulty_to_sunfish_depth(16) == 5
        assert difficulty_to_sunfish_depth(18) == 5

    def test_difficulty_to_sunfish_depth_max(self):
        """Difficulty 19-20 maps to depth 6."""
        assert difficulty_to_sunfish_depth(19) == 6
        assert difficulty_to_sunfish_depth(20) == 6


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


class TestChessEngineTcpMocked:
    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_connect_success(self, mock_conn):
        reader = _fake_reader(["uciok", "readyok"])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        engine = ChessEngine()
        connected = await engine._connect()
        assert connected is True
        assert engine._use_tcp is True

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_play_via_tcp(self, mock_conn):
        reader = _fake_reader([
            "uciok",
            "readyok",
            "readyok",
            "bestmove e7e5 ponder d2d4",
        ])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        engine = ChessEngine()
        board = chess.Board()
        board.push_uci("e2e4")
        move = await engine.play(board, difficulty=10)
        assert move.uci() == "e7e5"

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_analyse_via_tcp(self, mock_conn):
        reader = _fake_reader([
            "uciok",
            "readyok",
            "info depth 15 score cp 30 pv e7e5 d2d4",
            "bestmove e7e5",
        ])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        engine = ChessEngine()
        board = chess.Board()
        board.push_uci("e2e4")
        info = await engine.analyse(board, depth=15)
        assert "score" in info
        assert "pv" in info

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_fallback_to_sunfish(self, mock_conn):
        mock_conn.side_effect = ConnectionRefusedError("connection refused")

        engine = ChessEngine()
        result = await engine._ensure_engine()
        assert result is False
        assert engine._sunfish is not None
        assert engine._use_tcp is False

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_get_hint_via_tcp(self, mock_conn):
        reader = _fake_reader([
            "uciok",
            "readyok",
            "readyok",
            "bestmove e7e5 ponder d2d4",
        ])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        engine = ChessEngine()
        board = chess.Board()
        board.push_uci("e2e4")
        hint = await engine.get_hint(board, difficulty=10)
        assert hint.uci() == "e7e5"

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_configure_difficulty_sends_uci_options(self, mock_conn):
        reader = _fake_reader(["uciok", "readyok", "readyok"])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        engine = ChessEngine()
        await engine._connect()
        await engine.configure_difficulty(15)

        expected_elo = str(difficulty_to_elo(15))
        written = b"".join(call_args[0][0] for call_args in writer.write.call_args_list)
        assert b"setoption name UCI_LimitStrength value true" in written
        assert b"setoption name UCI_Elo value " + expected_elo.encode() in written

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_play_sunfish_fallback(self, mock_conn):
        mock_conn.side_effect = OSError("network unreachable")

        engine = ChessEngine()
        board = chess.Board()
        board.push_uci("e2e4")
        move = await engine.play(board, difficulty=10)
        assert move in board.legal_moves


class TestChessEngineRobustness:
    @pytest.mark.asyncio
    async def test_read_until_eof_raises_connection_reset(self):
        """_read_until raises ConnectionResetError when reader returns b'' (EOF)."""
        reader = AsyncMock()
        reader.readline = AsyncMock(return_value=b"")
        engine = ChessEngine()
        engine._reader = reader

        with pytest.raises(ConnectionResetError):
            await engine._read_until("uciok")

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_play_eof_during_search_raises_and_cleans_up(self, mock_conn):
        """play() raises ConnectionResetError and cleans up when Stockfish disconnects mid-search."""
        # Handshake succeeds, then connection drops during go movetime
        reader = _fake_reader([
            "uciok",
            "readyok",
            "readyok",
            # After go movetime, EOF (b'')
        ])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        engine = ChessEngine()
        board = chess.Board()
        board.push_uci("e2e4")

        with pytest.raises(ConnectionResetError):
            await engine.play(board, difficulty=10)

        assert engine._use_tcp is False
        assert engine._writer is None
        assert engine._reader is None

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_analyse_eof_raises_and_cleans_up(self, mock_conn):
        """analyse() raises ConnectionResetError and cleans up on disconnection."""
        reader = _fake_reader([
            "uciok",
            "readyok",
            # After go depth, EOF (b'')
        ])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        engine = ChessEngine()
        board = chess.Board()

        with pytest.raises(ConnectionResetError):
            await engine.analyse(board, depth=15)

        assert engine._use_tcp is False
        assert engine._writer is None
        assert engine._reader is None

    @pytest.mark.asyncio
    @patch("asyncio.open_connection", side_effect=OSError("network unreachable"))
    async def test_sunfish_move_is_legal(self, mock_conn):
        """Sunfish fallback returns a legal move."""
        engine = ChessEngine()
        board = chess.Board()
        board.push_uci("e2e4")
        move = await engine.play(board, difficulty=10)
        assert move in board.legal_moves

    @pytest.mark.asyncio
    @patch("asyncio.open_connection", side_effect=OSError("network unreachable"))
    async def test_sunfish_depth_respects_difficulty(self, mock_conn):
        """Sunfish initializes with depth based on difficulty."""
        engine = ChessEngine()
        await engine._ensure_engine(difficulty=3)  # depth 2
        assert engine._sunfish is not None
        assert engine._sunfish.limit == 2

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_cleanup_connection_resets_state(self, mock_conn):
        """_cleanup_connection closes writer and resets state."""
        reader = _fake_reader(["uciok", "readyok"])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        engine = ChessEngine()
        await engine._connect()
        assert engine._use_tcp is True

        engine._cleanup_connection()
        assert engine._use_tcp is False
        assert engine._writer is None
        assert engine._reader is None


class TestTools:
    def test_start_chess_game(self):
        tools = Tools()
        result = tools.start_chess_game(difficulty=5)
        assert isinstance(result[0], HTMLResponse)
        assert result[1]["fen"] == chess.STARTING_FEN
        assert result[1]["turn"] == "white"

    def test_start_chess_game_does_not_init_engine(self):
        tools = Tools()
        result = tools.start_chess_game(difficulty=5)
        assert isinstance(result[0], HTMLResponse)
        assert result[1]["fen"] == chess.STARTING_FEN
        assert tools._engine is None

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_make_legal_move(self, mock_conn):
        reader = _fake_reader([
            "uciok",
            "readyok",
            "readyok",
            "bestmove e7e6",
        ])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        tools = Tools()
        result = await tools._make_chess_move_async(
            fen=chess.STARTING_FEN,
            move="e2e4",
            difficulty=10,
        )
        assert isinstance(result[0], HTMLResponse)
        assert result[1]["user_move_uci"] == "e2e4"
        assert result[1]["stockfish_move_uci"] == "e7e6"
        assert result[1]["status"] == "ongoing"

    @pytest.mark.asyncio
    async def test_make_illegal_move(self):
        tools = Tools()
        result = await tools._make_chess_move_async(
            fen=chess.STARTING_FEN,
            move="e2e5",
            difficulty=10,
        )
        assert isinstance(result[0], HTMLResponse)
        assert result[1].get("error") is True
        assert "Coup illégal" in result[1]["message"]

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_analyze_position(self, mock_conn):
        reader = _fake_reader([
            "uciok",
            "readyok",
            "info depth 10 score cp 30 pv e7e5",
            "bestmove e7e5",
        ])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        tools = Tools()
        result = await tools._analyze_position_async(
            fen="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
            depth=10,
        )
        assert isinstance(result[0], HTMLResponse)
        assert "evaluation" in result[1]
        assert "best_move_uci" in result[1]

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_get_hint(self, mock_conn):
        reader = _fake_reader([
            "uciok", "readyok", "readyok", "bestmove e2e4",
            "uciok", "readyok",
            "info depth 10 score cp 30 pv e7e5",
            "bestmove e7e5",
        ])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        tools = Tools()
        result = await tools._get_hint_async(fen=chess.STARTING_FEN, difficulty=10)
        assert isinstance(result[0], HTMLResponse)
        assert result[1]["suggested_move_uci"] == "e2e4"

    def test_start_chess_game_sync(self):
        tools = Tools()
        result = tools.start_chess_game(difficulty=5)
        assert isinstance(result[0], HTMLResponse)
        assert result[1]["fen"] == chess.STARTING_FEN
        assert result[1]["turn"] == "white"

    def test_make_illegal_move_sync(self):
        tools = Tools()
        result = tools.make_chess_move(
            fen=chess.STARTING_FEN,
            move="e2e5",
            difficulty=10,
        )
        assert isinstance(result[0], HTMLResponse)
        assert result[1].get("error") is True
        assert "Coup illégal" in result[1]["message"]

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_checkmate_detection_end_game(self, mock_conn):
        reader = _fake_reader([
            "uciok",
            "readyok",
            "readyok",
            "bestmove e7e6",
            "uciok",
            "readyok",
            "info depth 10 score cp 30 pv e7e5",
            "bestmove e7e5",
        ])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        tools = Tools()
        board = chess.Board()
        for m in ["f2f3", "e7e5", "g2g4", "d8h4"]:
            board.push_uci(m)
        status = tools._game_status(board)
        assert status["status"] == "checkmate"
        assert status["winner"] == "Noirs"

    @pytest.mark.asyncio
    @patch("asyncio.open_connection", side_effect=ConnectionRefusedError("refused"))
    async def test_make_move_sunfish_fallback_timeout_handled(self, mock_conn):
        """When Sunfish is used, the timeout wrapper catches TimeoutError gracefully."""
        tools = Tools()
        result = await tools._make_chess_move_async(
            fen=chess.STARTING_FEN,
            move="e2e4",
            difficulty=10,
        )
        assert isinstance(result[0], HTMLResponse)
        if result[1].get("error"):
            # If engine timeout occurred, error should be in response
            assert "message" in result[1]
        else:
            # If it succeeded (Sunfish fast enough), verify game continued
            assert "stockfish_move_uci" in result[1]

    @pytest.mark.asyncio
    @patch("asyncio.open_connection")
    async def test_game_won_plays_brand_sound(self, mock_conn):
        """When the user wins by checkmate, the brand signature sound must play."""
        reader = _fake_reader([
            "uciok", "readyok", "readyok",
            "bestmove e7e5",  # engine reply (game already over, won't be used)
        ])
        writer = AsyncMock()
        mock_conn.return_value = (reader, writer)

        tools = Tools()
        # Scholar's mate: position before Qxf7# (white queen on h5 takes f7).
        fen_before_mate = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
        result = await tools._make_chess_move_async(
            fen=fen_before_mate,
            move="h5f7",  # Qh5xf7# — checkmate, white (user) wins
            difficulty=10,
        )
        assert result[1]["status"] == "checkmate"
        body = bytes(result[0].body).decode()
        assert "function playBrandSound" in body
        assert "playBrandSound()" in body
        assert "/audio/notification.mp3" in body

    def test_game_lost_no_brand_sound(self):
        """When the user loses (engine mates), the brand sound must NOT play."""
        import chess

        # Fool's mate final position: black (engine) won, white (user) lost.
        board = chess.Board("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 0 3")
        status = Tools()._game_status(board)
        assert status["status"] == "checkmate"
        assert status["winner"] == "Noirs"  # engine won, user lost
        html = _board_to_html_response(
            board, size=480,
            message="Échec et mat ! Noirs gagne.",
            play_brand_sound=False,  # user lost → no sound
        )
        body = bytes(html.body).decode()
        assert "playBrandSound" not in body


class TestPuzzleTools:
    """Tests for the chess puzzle (coach) tools."""

    def setup_method(self):
        self.tools = Tools()

    def test_start_chess_puzzle_mate_in_1(self):
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        assert isinstance(result[0], HTMLResponse)
        assert "puzzle_id" in result[1]
        assert result[1]["mate_in"] == 1
        assert result[1]["difficulty"] >= 1
        assert result[1]["turn"] in ("white", "black")
        assert "Trait" in result[1]["message"] or "الدور" in result[1]["message"]

    def test_start_chess_puzzle_mate_in_2(self):
        result = self.tools.start_chess_puzzle(mate_in=2, difficulty=1)
        assert isinstance(result[0], HTMLResponse)
        assert "puzzle_id" in result[1]
        assert result[1]["mate_in"] == 2
        assert result[1]["turn"] in ("white", "black")

    def test_start_chess_puzzle_mate_in_3(self):
        result = self.tools.start_chess_puzzle(mate_in=3, difficulty=1)
        assert isinstance(result[0], HTMLResponse)
        assert "puzzle_id" in result[1]
        assert result[1]["mate_in"] == 3
        assert result[1]["turn"] in ("white", "black")

    def test_start_chess_puzzle_invalid_falls_back_to_2(self):
        result = self.tools.start_chess_puzzle(mate_in=5, difficulty=1)
        assert isinstance(result[0], HTMLResponse)
        assert "puzzle_id" in result[1]
        assert result[1]["mate_in"] in (1, 2, 3)

    def test_try_puzzle_correct_solution_mate_in_1(self):
        from chitranj import PUZZLE_LIBRARY

        # Start a mate-in-1 puzzle with difficulty 1
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        # Validate the solution
        result2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert result2[1]["solved"] is True
        assert "Bravo" in result2[1]["message"] or "صحيت" in result2[1]["message"]

    def test_try_puzzle_correct_solution_mate_in_2(self):
        from chitranj import PUZZLE_LIBRARY

        result = self.tools.start_chess_puzzle(mate_in=2, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        result2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert result2[1]["solved"] is True

    def test_try_puzzle_correct_solution_mate_in_3(self):
        from chitranj import PUZZLE_LIBRARY

        result = self.tools.start_chess_puzzle(mate_in=3, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        result2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert result2[1]["solved"] is True

    def test_puzzle_solved_plays_brand_sound(self):
        """A successfully solved puzzle must embed the brand signature sound."""
        from chitranj import PUZZLE_LIBRARY

        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]
        puzzle = PUZZLE_LIBRARY[pid]
        solution = " ".join(puzzle["user_moves"])

        result2 = self.tools.try_puzzle_solution(fen=fen, moves=solution, puzzle_id=pid)
        assert result2[1]["solved"] is True
        body = bytes(result2[0].body).decode()
        assert "function playBrandSound" in body
        assert "playBrandSound()" in body
        assert "/audio/notification.mp3" in body

    def test_puzzle_wrong_solution_no_brand_sound(self):
        """A failed puzzle attempt must NOT embed the brand signature sound."""
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        result2 = self.tools.try_puzzle_solution(fen=fen, moves="a1a2", puzzle_id=pid)
        assert result2[1].get("error") is True
        body = bytes(result2[0].body).decode()
        assert "playBrandSound" not in body

    def test_try_puzzle_wrong_solution(self):
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        # Deliberately wrong move
        result2 = self.tools.try_puzzle_solution(fen=fen, moves="a1a2", puzzle_id=pid)
        assert result2[1].get("error") is True

    def test_try_puzzle_invalid_puzzle_id(self):
        result2 = self.tools.try_puzzle_solution(
            fen=chess.STARTING_FEN, moves="e2e4", puzzle_id="nonexistent"
        )
        assert result2[1].get("error") is True

    def test_try_puzzle_too_many_moves(self):
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        result2 = self.tools.try_puzzle_solution(
            fen=fen, moves="e2e4 e7e5 d2d4", puzzle_id=pid
        )
        assert result2[1].get("error") is True

    def test_try_puzzle_too_few_moves(self):
        result = self.tools.start_chess_puzzle(mate_in=3, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        result2 = self.tools.try_puzzle_solution(
            fen=fen, moves="e2e4", puzzle_id=pid
        )
        assert result2[1].get("error") is True

    def test_get_puzzle_hint_level_1(self):
        from chitranj import PUZZLE_LIBRARY

        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]
        puzzle = PUZZLE_LIBRARY[pid]

        hint = self.tools.get_puzzle_hint(fen=fen, puzzle_id=pid, hint_level=1)
        assert isinstance(hint[0], HTMLResponse)
        assert hint[1]["hint_level"] == 1
        assert "message" in hint[1]
        # Theme should be deterministic and derived from the stored solution
        assert "premier coup" in hint[1]["message"].lower()

    def test_get_puzzle_hint_level_2(self):
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]

        hint = self.tools.get_puzzle_hint(fen=fen, puzzle_id=pid, hint_level=2)
        assert isinstance(hint[0], HTMLResponse)
        assert hint[1]["hint_level"] == 2

    def test_get_puzzle_hint_level_3(self):
        from chitranj import PUZZLE_LIBRARY

        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        fen = result[1]["fen"]
        pid = result[1]["puzzle_id"]
        puzzle = PUZZLE_LIBRARY[pid]

        hint = self.tools.get_puzzle_hint(fen=fen, puzzle_id=pid, hint_level=3)
        assert isinstance(hint[0], HTMLResponse)
        assert hint[1]["hint_level"] == 3
        # Level-3 hint must match the SAN of the first move in the stored solution
        expected_first = chess.Board(fen).san(chess.Move.from_uci(puzzle["user_moves"][0]))
        assert expected_first in hint[1]["message"]

    def test_get_puzzle_hint_invalid_puzzle(self):
        hint = self.tools.get_puzzle_hint(
            fen=chess.STARTING_FEN, puzzle_id="nonexistent", hint_level=1
        )
        assert hint[1].get("error") is True

    def test_reveal_puzzle_solution(self):
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        pid = result[1]["puzzle_id"]

        result2 = self.tools.reveal_puzzle_solution(puzzle_id=pid)
        assert isinstance(result2[0], HTMLResponse)
        assert "solution" in result2[1]
        assert len(result2[1]["solution"]) > 0

    def test_reveal_puzzle_solution_invalid(self):
        result = self.tools.reveal_puzzle_solution(puzzle_id="nonexistent")
        assert result[1].get("error") is True

    def test_difficulty_to_stars(self):
        assert self.tools._difficulty_to_stars(500) == 1
        assert self.tools._difficulty_to_stars(900) == 2
        assert self.tools._difficulty_to_stars(1200) == 3
        assert self.tools._difficulty_to_stars(1600) == 4
        assert self.tools._difficulty_to_stars(2000) == 5

    def test_get_puzzles_by_mate(self):
        m1 = self.tools._get_puzzles_by_mate(1)
        m2 = self.tools._get_puzzles_by_mate(2)
        m3 = self.tools._get_puzzles_by_mate(3)
        assert len(m1) >= 20
        assert len(m2) >= 40
        assert len(m3) >= 40

    def test_start_puzzle_difficulty_filter(self):
        # difficulty=5 may fallback if no puzzles match — still returns valid result
        result = self.tools.start_chess_puzzle(mate_in=1, difficulty=5)
        assert "puzzle_id" in result[1]
        assert result[1]["mate_in"] == 1
        assert result[1]["difficulty"] >= 1
        assert result[1]["rating"] > 0


class TestLessonExercises:
    """Tests for LESSON_EXERCISES bank and get_lesson_exercise method."""

    def test_get_lesson_exercise_valid(self):
        """Valid call returns all expected fields."""
        tools = Tools()
        html, ctx = tools.get_lesson_exercise("mat", 2, 0)
        assert "error" not in ctx
        assert "fen" in ctx
        assert "solution_uci" in ctx
        assert "source_url" in ctx
        assert "source_name" in ctx
        assert "hint" in ctx
        assert ctx["index"] == 0
        assert ctx["total"] >= 1
        assert html  # non-empty HTML response

    def test_get_lesson_exercise_missing_topic_level(self):
        """Missing (topic, level) returns error with available topics."""
        tools = Tools()
        html, ctx = tools.get_lesson_exercise("nonexistent", 99)
        assert ctx.get("error") is True
        assert "message" in ctx
        assert "nonexistent" in ctx["message"]

    def test_get_lesson_exercise_index_out_of_range(self):
        """Out-of-range index returns error with valid range."""
        tools = Tools()
        # Get a valid key first to know the total
        html, ctx = tools.get_lesson_exercise("mat", 2, 0)
        total = ctx["total"]
        html2, ctx2 = tools.get_lesson_exercise("mat", 2, total + 10)
        assert ctx2.get("error") is True
        assert "hors range" in ctx2["message"]

    def test_lesson_exercises_all_valid_fens(self):
        """Every exercise FEN is valid and every solution_uci move is legal."""
        import chess
        for (topic, level), exercises in LESSON_EXERCISES.items():
            for i, ex in enumerate(exercises):
                fen = ex["fen"]
                # FEN must be parseable
                board = chess.Board(fen)
                # Each solution move must be legal from the position
                for move_uci in ex["solution_uci"]:
                    move = chess.Move.from_uci(move_uci)
                    assert move in board.legal_moves, (
                        f"Illegal move {move_uci} in ({topic},{level})[{i}] "
                        f"from FEN {fen}"
                    )
                    board.push(move)

    def test_lesson_exercises_all_sourced(self):
        """No exercise without source_url and source_name."""
        for (topic, level), exercises in LESSON_EXERCISES.items():
            for i, ex in enumerate(exercises):
                assert ex.get("source_url"), (
                    f"Missing source_url in ({topic},{level})[{i}]"
                )
                assert ex.get("source_name"), (
                    f"Missing source_name in ({topic},{level})[{i}]"
                )


class TestSupabasePuzzleTools:
    """Tests for Supabase-backed puzzle methods (mocked REST)."""

    def setup_method(self):
        self.tools = Tools()
        # Configure Supabase valves so _supabase_config() returns non-None
        self.tools.valves.supabase_url = "https://fake.supabase.co"
        self.tools.valves.supabase_service_role_key = "fake-key"

    def _mock_rpc_response(self, fn_name, response_json, status=200):
        """Build a mock for requests.Session.post (RPC calls)."""
        mock_resp = MagicMock()
        mock_resp.status_code = status
        mock_resp.json.return_value = response_json
        mock_session = MagicMock()
        mock_session.headers = {}
        mock_session.post.return_value = mock_resp
        mock_session.get.return_value = mock_resp
        return mock_session

    def test_supabase_config_from_valves(self):
        cfg = self.tools._supabase_config()
        assert cfg is not None
        assert cfg[0] == "https://fake.supabase.co"
        assert cfg[1] == "fake-key"

    def test_supabase_config_none_when_unconfigured(self):
        tools = Tools()
        # Clear valves + env
        tools.valves.supabase_url = ""
        tools.valves.supabase_service_role_key = ""
        with patch.dict("os.environ", {}, clear=True):
            cfg = tools._supabase_config()
            assert cfg is None

    def test_supabase_config_from_env(self):
        tools = Tools()
        tools.valves.supabase_url = ""
        tools.valves.supabase_service_role_key = ""
        with patch.dict("os.environ", {
            "SUPABASE_URL": "https://env.supabase.co",
            "SUPABASE_SERVICE_ROLE_KEY": "env-key",
        }):
            cfg = tools._supabase_config()
            assert cfg is not None
            assert cfg[0] == "https://env.supabase.co"
            assert cfg[1] == "env-key"

    def test_parse_db_puzzle_mate_in_1(self):
        """A mate-in-1 puzzle: moves = [opp_move, user_mating_move]."""
        row = {
            "puzzle_id": "abc123",
            "fen": "4n3/1p3Q2/p5pk/P2Pq3/2Pb4/3B3P/5PP1/6K1 w - - 0 34",
            "moves": "g6g7 f7g6",  # opp move g6g7, user move f7g6 (mate)
            "rating": 861,
            "rating_deviation": 50,
            "popularity": 90,
            "nb_plays": 1000,
            "themes": ["mateIn1"],
            "opening_tags": [],
            "game_url": "https://lichess.org/abc",
            "mate_in": 1,
            "primary_theme": "mateIn1",
            "elo_band": 800,
        }
        parsed = self.tools._parse_db_puzzle(row)
        assert parsed["puzzle_fen"] == row["fen"]
        assert parsed["opp_moves"] == ["g6g7"]
        assert parsed["user_moves"] == ["f7g6"]
        assert parsed["mate_in"] == 1
        assert parsed["rating"] == 861
        assert parsed["primary_theme"] == "mateIn1"

    def test_parse_db_puzzle_mate_in_2(self):
        """A mate-in-2: moves = [opp, user1, opp2, user2]."""
        row = {
            "puzzle_id": "def456",
            "fen": "some_fen",
            "moves": "e7e5 d1h5 e8e7 h5e5",
            "rating": 1200,
            "rating_deviation": 60,
            "popularity": 85,
            "nb_plays": 500,
            "themes": ["mateIn2"],
            "opening_tags": [],
            "game_url": None,
            "mate_in": 2,
            "primary_theme": "mateIn2",
            "elo_band": 1200,
        }
        parsed = self.tools._parse_db_puzzle(row)
        assert parsed["opp_moves"] == ["e7e5"]
        assert parsed["user_moves"] == ["d1h5", "e8e7", "h5e5"]
        assert parsed["mate_in"] == 2

    def test_start_chess_puzzle_uses_db_when_configured(self):
        """When Supabase is configured, start_chess_puzzle should query the DB."""
        # Use a real mate-in-1 puzzle from the DB schema
        db_puzzle = {
            "puzzle_id": "testDB1",
            "fen": "6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1",
            "moves": "g8g8 e1e8",  # opp "passes" (g8g8 is null), user plays e1e8 mate
            "rating": 700,
            "rating_deviation": 50,
            "popularity": 90,
            "nb_plays": 100,
            "themes": ["mateIn1", "backRankMate"],
            "opening_tags": [],
            "game_url": "https://lichess.org/test",
            "mate_in": 1,
            "primary_theme": "mateIn1",
            "elo_band": 600,
        }
        mock_session = self._mock_rpc_response("chitranj_random_puzzle", db_puzzle)
        with patch("requests.Session", return_value=mock_session):
            result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        assert isinstance(result[0], HTMLResponse)
        assert "puzzle_id" in result[1]
        assert result[1]["puzzle_id"] == "testDB1"

    def test_start_chess_puzzle_falls_back_when_db_empty(self):
        """If DB returns null, fall back to PUZZLE_LIBRARY."""
        mock_session = self._mock_rpc_response("chitranj_random_puzzle", None)
        with patch("requests.Session", return_value=mock_session):
            result = self.tools.start_chess_puzzle(mate_in=1, difficulty=1)
        # Should fall back to PUZZLE_LIBRARY
        assert "puzzle_id" in result[1]
        from chitranj import PUZZLE_LIBRARY
        assert result[1]["puzzle_id"] in PUZZLE_LIBRARY

    def test_start_chess_puzzle_falls_back_when_unconfigured(self):
        """When Supabase is not configured, use PUZZLE_LIBRARY."""
        tools = Tools()
        tools.valves.supabase_url = ""
        tools.valves.supabase_service_role_key = ""
        with patch.dict("os.environ", {}, clear=True):
            result = tools.start_chess_puzzle(mate_in=1, difficulty=1)
        assert "puzzle_id" in result[1]
        from chitranj import PUZZLE_LIBRARY
        assert result[1]["puzzle_id"] in PUZZLE_LIBRARY

    def test_list_puzzle_themes_returns_list(self):
        themes_response = [
            {"key": "mateIn1", "name_fr": "Mat en 1", "name_ar": "كش ملك في خطوة",
             "category": "mateIn", "pedagogical_order": 10, "difficulty_floor": 400,
             "puzzle_count": 150},
            {"key": "fork", "name_fr": "Fourchette", "name_ar": "الشوكة",
             "category": "tactical", "pedagogical_order": 60, "difficulty_floor": 600,
             "puzzle_count": 200},
            {"key": "emptyTheme", "name_fr": "Vide", "name_ar": "فارغ",
             "category": "tactical", "pedagogical_order": 70, "difficulty_floor": 600,
             "puzzle_count": 0},
        ]
        mock_session = self._mock_rpc_response("chitranj_themes_ordered", themes_response)
        with patch("requests.Session", return_value=mock_session):
            result = self.tools.list_puzzle_themes()
        assert isinstance(result[0], HTMLResponse)
        assert "themes" in result[1]
        # Zero-puzzle themes must be filtered out of the response
        assert len(result[1]["themes"]) == 2
        keys = [t["key"] for t in result[1]["themes"]]
        assert "emptyTheme" not in keys
        assert result[1]["themes"][0]["key"] == "mateIn1"

    def test_get_puzzle_count_returns_count(self):
        mock_session = self._mock_rpc_response("chitranj_count_by_theme", 42)
        with patch("requests.Session", return_value=mock_session):
            result = self.tools.get_puzzle_count(theme="fork")
        assert "count" in result[1]
        assert result[1]["count"] == 42

    def test_start_theme_puzzle_returns_puzzle(self):
        db_puzzle = {
            "puzzle_id": "themeP1",
            "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "moves": "e7e5 e2e4 e8e7 d1h5",
            "rating": 1000,
            "rating_deviation": 50,
            "popularity": 85,
            "nb_plays": 200,
            "themes": ["fork", "opening"],
            "opening_tags": [],
            "game_url": None,
            "mate_in": None,
            "primary_theme": "fork",
            "elo_band": 1000,
        }
        mock_session = self._mock_rpc_response("chitranj_random_puzzle", db_puzzle)
        with patch("requests.Session", return_value=mock_session):
            result = self.tools.start_theme_puzzle(theme="fork", difficulty=2)
        assert isinstance(result[0], HTMLResponse)
        assert result[1].get("primary_theme") == "fork"

    def test_difficulty_to_elo_range_mapping(self):
        """Test the stars→elo range helper if it exists."""
        if hasattr(self.tools, "_difficulty_to_elo_range"):
            elo_min, elo_max = self.tools._difficulty_to_elo_range(1)
            assert elo_min == 400 and elo_max == 800
            elo_min, elo_max = self.tools._difficulty_to_elo_range(5)
            assert elo_min == 1900 and elo_max == 2800



