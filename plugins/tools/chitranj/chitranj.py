"""
title: Chitranj
author: Badreddine
description: Play chess against Stockfish (with Sunfish fallback) via OpenWEBUI
requirements: python-chess
version: 2.0.0
"""

import asyncio
import base64
import concurrent.futures
import logging
from collections import namedtuple
from itertools import count
from typing import Optional

import chess
import chess.engine
import chess.svg
from fastapi.responses import HTMLResponse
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


def _board_to_html_response(
    board: chess.Board,
    lastmove: Optional[chess.Move] = None,
    size: int = 480,
    message: str = "",
) -> HTMLResponse:
    """Render a chess board as an HTMLResponse for Rich UI embedding in OpenWebUI."""
    svg_data = chess.svg.board(board, size=size, lastmove=lastmove)
    html = (
        '<!DOCTYPE html>\n'
        '<html lang="fr">\n'
        '<head>\n'
        '<meta charset="UTF-8">\n'
        '<style>\n'
        'body{margin:0;padding:0;display:flex;flex-direction:column;align-items:center;'
        'justify-content:center;font-family:system-ui,-apple-system,BlinkMacSystemFont,'
        '"Segoe UI",Roboto,sans-serif;background:#f3f4f6;}\n'
        '.board-wrapper{padding:12px;background:#fff;border-radius:8px;'
        'box-shadow:0 1px 3px rgba(0,0,0,0.1);}\n'
        '.board-wrapper svg{display:block;max-width:100%;height:auto;}\n'
        '.status-text{margin-top:12px;font-size:15px;color:#1f2937;text-align:center;'
        'max-width:' + str(size) + 'px;line-height:1.4;padding:0 8px;}\n'
        '</style>\n'
        '</head>\n'
        '<body>\n'
        '<div class="board-wrapper">\n'
        + svg_data + '\n'
        '</div>\n'
        '<div class="status-text">' + message + '</div>\n'
        '<script>\n'
        'function reportHeight(){'
        'const h=document.documentElement.scrollHeight;'
        'parent.postMessage({type:"iframe:height",height:h},"*");}\n'
        'window.addEventListener("load",reportHeight);\n'
        'new ResizeObserver(reportHeight).observe(document.body);\n'
        '</script>\n'
        '</body>\n'
        '</html>'
    )
    return HTMLResponse(content=html, headers={"Content-Disposition": "inline"})


# ===========================================================================
# SUNFISH ENGINE (inlined) — public domain by Thomas Ahle
# Stripped of UCI loop and import side-effects for use as a library.
# ===========================================================================

piece = {"P": 100, "N": 280, "B": 320, "R": 479, "Q": 929, "K": 60000}
pst = {
    'P': (   0,   0,   0,   0,   0,   0,   0,   0,
            78,  83,  86,  73, 102,  82,  85,  90,
             7,  29,  21,  44,  40,  31,  44,   7,
           -17,  16,  -2,  15,  14,   0,  15, -13,
           -26,   3,  10,   9,   6,   1,   0, -23,
           -22,   9,   5, -11, -10,  -2,   3, -19,
           -31,   8,  -7, -37, -36, -14,   3, -31,
             0,   0,   0,   0,   0,   0,   0,   0),
    'N': ( -66, -53, -75, -75, -10, -55, -58, -70,
            -3,  -6, 100, -36,   4,  62,  -4, -14,
            10,  67,   1,  74,  73,  27,  62,  -2,
            24,  24,  45,  37,  33,  41,  25,  17,
            -1,   5,  31,  21,  22,  35,   2,   0,
           -18,  10,  13,  22,  18,  15,  11, -14,
           -23, -15,   2,   0,   2,   0, -23, -20,
           -74, -23, -26, -24, -19, -35, -22, -69),
    'B': ( -59, -78, -82, -76, -23,-107, -37, -50,
           -11,  20,  35, -42, -39,  31,   2, -22,
            -9,  39, -32,  41,  52, -10,  28, -14,
            25,  17,  20,  34,  26,  25,  15,  10,
            13,  10,  17,  23,  17,  16,   0,   7,
            14,  25,  24,  15,   8,  25,  20,  15,
            19,  20,  11,   6,   7,   6,  20,  16,
            -7,   2, -15, -12, -14, -15, -10, -10),
    'R': (  35,  29,  33,   4,  37,  33,  56,  50,
            55,  29,  56,  67,  55,  62,  34,  60,
            19,  35,  28,  33,  45,  27,  25,  15,
             0,   5,  16,  13,  18,  -4,  -9,  -6,
           -28, -35, -16, -21, -13, -29, -46, -30,
           -42, -28, -42, -25, -25, -35, -26, -46,
           -53, -38, -31, -26, -29, -43, -44, -53,
           -30, -24, -18,   5,  -2, -18, -31, -32),
    'Q': (   6,   1,  -8,-104,  69,  24,  88,  26,
            14,  32,  60, -10,  20,  76,  57,  24,
            -2,  43,  32,  60,  72,  63,  43,   2,
             1, -16,  22,  17,  25,  20, -13,  -6,
           -14, -15,  -2,  -5,  -1, -10, -20, -22,
           -30,  -6, -13, -11, -16, -11, -16, -27,
           -36, -18,   0, -19, -15, -15, -21, -38,
           -39, -30, -31, -13, -31, -36, -34, -42),
    'K': (   4,  54,  47, -99, -99,  60,  83, -62,
           -32,  10,  55,  56,  56,  55,  10,   3,
           -62,  12, -57,  44, -67,  28,  37, -31,
           -55,  50,  11,  -4, -19,  13,   0, -49,
           -55, -43, -52, -28, -51, -47,  -8, -50,
           -47, -42, -43, -79, -64, -32, -29, -32,
            -4,   3, -14, -50, -57, -18,  13,   4,
            17,  30,  -3, -14,   6,  -1,  40,  18),
}
for k, table in pst.items():
    padrow = lambda row: (0,) + tuple(x + piece[k] for x in row) + (0,)
    pst[k] = sum((padrow(table[i * 8 : i * 8 + 8]) for i in range(8)), ())
    pst[k] = (0,) * 20 + pst[k] + (0,) * 20

A1, H1, A8, H8 = 91, 98, 21, 28
N, E, S, W = -10, 1, 10, -1
directions = {
    "P": (N, N + N, N + W, N + E),
    "N": (N + N + E, E + N + E, E + S + E, S + S + E, S + S + W, W + S + W, W + N + W, N + N + W),
    "B": (N + E, S + E, S + W, N + W),
    "R": (N, E, S, W),
    "Q": (N, E, S, W, N + E, S + E, S + W, N + W),
    "K": (N, E, S, W, N + E, S + E, S + W, N + W),
}
initial = (
    "         \n"  #   0 -  9
    "         \n"  #  10 - 19
    " rnbqkbnr\n"  #  20 - 29
    " pppppppp\n"  #  30 - 39
    " ........\n"  #  40 - 49
    " ........\n"  #  50 - 59
    " ........\n"  #  60 - 69
    " ........\n"  #  70 - 79
    " PPPPPPPP\n"  #  80 - 89
    " RNBQKBNR\n"  #  90 - 99
    "         \n"  # 100 -109
    "         \n"  # 110 -119
)

MATE_LOWER = piece["K"] - 10 * piece["Q"]
MATE_UPPER = piece["K"] + 10 * piece["Q"]
Move = namedtuple("Move", "i j prom")


class Position(namedtuple("Position", "board score wc bc ep kp")):
    def gen_moves(self):
        for i, p in enumerate(self.board):
            if not p.isupper():
                continue
            for d in directions[p]:
                for j in count(i + d, d):
                    q = self.board[j]
                    if q.isspace() or q.isupper():
                        break
                    if p == "P":
                        if d in (N, N + N) and q != ".":
                            break
                        if d == N + N and (i < A1 + N or self.board[i + N] != "."):
                            break
                        if d in (N + W, N + E) and q == "." and j not in (self.ep, self.kp, self.kp - 1, self.kp + 1):
                            break
                        if A8 <= j <= H8:
                            for prom in "NBRQ":
                                yield Move(i, j, prom)
                            break
                    yield Move(i, j, "")
                    if p in "PNK" or q.islower():
                        break
                    if i == A1 and self.board[j + E] == "K" and self.wc[0]:
                        yield Move(j + E, j + W, "")
                    if i == H1 and self.board[j + W] == "K" and self.wc[1]:
                        yield Move(j + W, j + E, "")

    def rotate(self, nullmove=False):
        return Position(
            self.board[::-1].swapcase(), -self.score, self.bc, self.wc,
            119 - self.ep if self.ep and not nullmove else 0,
            119 - self.kp if self.kp and not nullmove else 0,
        )

    def move(self, move):
        i, j, prom = move
        p, q = self.board[i], self.board[j]
        put = lambda board, i, p: board[:i] + p + board[i + 1 :]
        board = self.board
        wc, bc, ep, kp = self.wc, self.bc, 0, 0
        score = self.score + self.value(move)
        board = put(board, j, board[i])
        board = put(board, i, ".")
        if i == A1:
            wc = (False, wc[1])
        if i == H1:
            wc = (wc[0], False)
        if j == A8:
            bc = (bc[0], False)
        if j == H8:
            bc = (False, bc[1])
        if p == "K":
            wc = (False, False)
            if abs(j - i) == 2:
                kp = (i + j) // 2
                board = put(board, A1 if j < i else H1, ".")
                board = put(board, kp, "R")
        if p == "P":
            if A8 <= j <= H8:
                board = put(board, j, prom)
            if j - i == 2 * N:
                ep = i + N
            if j == self.ep:
                board = put(board, j + S, ".")
        return Position(board, score, wc, bc, ep, kp)

    def value(self, move):
        i, j, prom = move
        p, q = self.board[i], self.board[j]
        score = pst[p][j] - pst[p][i]
        if q.islower():
            score += pst[q.upper()][119 - j]
        if abs(j - self.kp) < 2:
            score += pst["K"][119 - j]
        if p == "K" and abs(i - j) == 2:
            score += pst["R"][(i + j) // 2]
            score -= pst["R"][A1 if j < i else H1]
        if p == "P":
            if A8 <= j <= H8:
                score += pst[prom][j] - pst["P"][j]
            if j == self.ep:
                score += pst["P"][119 - j]
        return score


Entry = namedtuple("Entry", "lower upper")


class Searcher:
    def __init__(self):
        self.tp_score = {}
        self.tp_move = {}
        self.history = set()
        self.nodes = 0

    def bound(self, pos, gamma, depth, can_null=True):
        self.nodes += 1
        depth = max(depth, 0)
        if pos.score <= -MATE_LOWER:
            return -MATE_UPPER
        entry = self.tp_score.get((pos, depth, can_null), Entry(-MATE_UPPER, MATE_UPPER))
        if entry.lower >= gamma:
            return entry.lower
        if entry.upper < gamma:
            return entry.upper
        if can_null and depth > 0 and pos in self.history:
            return 0

        def moves():
            yield None, -self.bound(pos.rotate(nullmove=True), 1 - gamma, depth - 3, can_null=False)
            if depth == 0:
                return
            val, move = self.tp_move.get(pos), self.tp_move.get(pos)
            if val:
                yield val, -self.bound(pos.move(val), 1 - gamma, depth - 1, can_null=False)
            for val in pos.gen_moves():
                if val != move:
                    yield val, -self.bound(pos.move(val), 1 - gamma, depth - 1, can_null=False)

        best = -MATE_UPPER
        for move, score in moves():
            best = max(best, score)
            if best >= gamma:
                if move is not None:
                    self.tp_move[pos] = move
                break

        if best < gamma and best < 0 and depth > 0:
            is_dead = lambda pos: any(pos.value(m) >= MATE_LOWER for m in pos.gen_moves())
            if all(is_dead(pos.move(m)) for m in pos.gen_moves()):
                in_check = is_dead(pos.rotate(nullmove=True))
                best = -MATE_UPPER if in_check else 0

        if move is not None and self.tp_move.get(pos) == move:
            self.tp_move[pos] = move

        if best >= gamma:
            self.tp_score[(pos, depth, can_null)] = Entry(best, entry.upper)
        else:
            self.tp_score[(pos, depth, can_null)] = Entry(entry.lower, best)
        return best

    def search(self, history):
        self.nodes = 0
        self.history = set(history)
        self.tp_score.clear()
        self.tp_move.clear()
        gamma = 0
        for depth in range(1, 1000):
            lower, upper = -MATE_UPPER, MATE_UPPER
            while lower < upper:
                score = self.bound(history[-1], gamma, depth)
                if score >= gamma:
                    lower = score
                else:
                    upper = score - 1
                yield depth, gamma, score, self.tp_move.get(history[-1])
                gamma = (lower + upper + 1) // 2


# UCI helpers

def _parse_square(c):
    fil, rank = ord(c[0]) - ord("a"), int(c[1]) - 1
    return A1 + fil - 10 * rank


def _render_square(i):
    rank, fil = divmod(i - A1, 10)
    return chr(fil + ord("a")) + str(-rank + 1)


class SunfishAdapter:
    """Wraps sunfish search. Accepts/returns raw FEN/UCI strings."""

    def __init__(self, limit: int = 5):
        self.limit = limit

    def _board_to_sunfish(self, fen: str) -> Position:
        """Convert a FEN string to a sunfish Position."""
        parts = fen.split()
        board_part = parts[0]
        turn = parts[1] if len(parts) > 1 else "w"
        castling = parts[2] if len(parts) > 2 else "-"
        ep = parts[3] if len(parts) > 3 else "-"

        rows = board_part.split("/")
        sf_rows = []
        for row in rows:
            sf_row = ""
            for ch in row:
                if ch.isdigit():
                    sf_row += "." * int(ch)
                else:
                    sf_row += ch
            sf_rows.append(sf_row)

        # Sunfish board: each rank is 10 chars with padding
        board_str = (
            "         \n"  # 0-9
            "         \n"  # 10-19
        )
        for sf_row in sf_rows:
            board_str += " " + sf_row + "\n"
        board_str += (
            "         \n"  # 100-109
            "         \n"  # 110-119
        )

        wc = ("Q" in castling, "K" in castling)
        bc = ("q" in castling, "k" in castling)
        ep_sq = _parse_square(ep) if ep != "-" else 0

        pos = Position(board_str, 0, wc, bc, ep_sq, 0)
        if turn == "b":
            pos = pos.rotate()
        return pos

    def _evaluate(self, pos: Position) -> int:
        score = 0
        for ch in pos.board:
            if ch in piece:
                score += piece[ch]
            elif ch.islower() and ch.upper() in piece:
                score -= piece[ch.upper()]
        return score

    def _minimax(self, pos: Position, depth: int, alpha: int, beta: int, maximizing: bool) -> int:
        if depth == 0:
            return self._evaluate(pos)
        moves = list(pos.gen_moves())
        if not moves:
            return -MATE_UPPER if maximizing else MATE_UPPER
        if maximizing:
            max_eval = -MATE_UPPER
            for move in moves:
                new_pos = pos.move(move).rotate()
                eval_score = self._minimax(new_pos, depth - 1, alpha, beta, False)
                max_eval = max(max_eval, eval_score)
                alpha = max(alpha, eval_score)
                if beta <= alpha:
                    break
            return max_eval
        else:
            min_eval = MATE_UPPER
            for move in moves:
                new_pos = pos.move(move).rotate()
                eval_score = self._minimax(new_pos, depth - 1, alpha, beta, True)
                min_eval = min(min_eval, eval_score)
                beta = min(beta, eval_score)
                if beta <= alpha:
                    break
            return min_eval

    def play(self, fen: str) -> str:
        pos = self._board_to_sunfish(fen)
        best_move = None
        best_score = -MATE_UPPER
        for move in pos.gen_moves():
            new_pos = pos.move(move).rotate()
            score = -self._minimax(new_pos, self.limit - 1, -MATE_UPPER, MATE_UPPER, True)
            if score > best_score:
                best_score = score
                best_move = move
        if best_move is None:
            raise RuntimeError("Sunfish could not find a move")
        turn = fen.split()[1] if len(fen.split()) > 1 else "w"
        i, j = best_move.i, best_move.j
        if turn == "b":
            i, j = 119 - i, 119 - j
        return _render_square(i) + _render_square(j) + best_move.prom.lower()

    def analyse(self, fen: str) -> dict:
        pos = self._board_to_sunfish(fen)
        best_move = None
        best_score = -MATE_UPPER
        for move in pos.gen_moves():
            new_pos = pos.move(move).rotate()
            score = -self._minimax(new_pos, self.limit - 1, -MATE_UPPER, MATE_UPPER, True)
            if score > best_score:
                best_score = score
                best_move = move
        if best_move is None:
            return {"score": 0, "pv": []}
        turn = fen.split()[1] if len(fen.split()) > 1 else "w"
        i, j = best_move.i, best_move.j
        if turn == "b":
            i, j = 119 - i, 119 - j
        uci = _render_square(i) + _render_square(j) + best_move.prom.lower()
        return {"score": best_score, "pv": [uci]}


# ===========================================================================
# SUNFISH ADAPTER WRAPPER (lazily initializes the inlined SunfishAdapter)
# ===========================================================================

class SunfishAdapterWrapper:
    def __init__(self, limit: int = 5):
        self.limit = limit
        self._adapter = None

    def _get_adapter(self):
        if self._adapter is None:
            self._adapter = SunfishAdapter(limit=self.limit)
        return self._adapter

    def play(self, board: chess.Board):
        adapter = self._get_adapter()
        uci = adapter.play(board.fen())
        return chess.Move.from_uci(uci)

    def analyse(self, board: chess.Board):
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
    """Wraps Stockfish via TCP (preferred) or Sunfish (fallback)."""

    DEFAULT_CONNECT_TIMEOUT = 5.0
    DEFAULT_MOVE_TIMEOUT = 30.0

    def __init__(self, host: str = "stockfish", port: int = 4081):
        self.host = host
        self.port = port
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None
        self._use_tcp = False
        self._lock = asyncio.Lock()
        self._sunfish: Optional[SunfishAdapterWrapper] = None

    def _cleanup_connection(self) -> None:
        """Close TCP connection and reset state."""
        if self._writer:
            try:
                self._writer.close()
            except Exception:
                pass
        self._reader = None
        self._writer = None
        self._use_tcp = False

    async def _connect(self) -> bool:
        """Attempt TCP connection to Stockfish and perform UCI handshake."""
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=self.DEFAULT_CONNECT_TIMEOUT,
            )
            await self._send("uci")
            await self._read_until("uciok")
            await self._send("isready")
            await self._read_until("readyok")
            self._use_tcp = True
            logger.info("Connected to Stockfish at %s:%d", self.host, self.port)
            return True
        except Exception as e:
            logger.warning(MESSAGES["stockfish_missing"] + " (%s:%d: %s)", self.host, self.port, e)
            self._cleanup_connection()
            return False

    async def _send(self, line: str) -> None:
        self._writer.write((line + "\n").encode())
        await self._writer.drain()

    async def _read_until(self, prefix: str) -> list[str]:
        lines: list[str] = []
        while True:
            raw = await asyncio.wait_for(self._reader.readline(), timeout=self.DEFAULT_MOVE_TIMEOUT)
            if not raw:  # EOF — connexion fermée par Stockfish
                raise ConnectionResetError("Stockfish fermé la connexion durant le handshake")
            line = raw.decode().strip()
            if line:
                lines.append(line)
            if line.startswith(prefix):
                return lines

    def _init_sunfish(self):
        try:
            self._sunfish = SunfishAdapterWrapper(limit=5)
            logger.info("Sunfish fallback engine loaded.")
        except Exception as e:
            logger.error("Failed to load Sunfish fallback: %s", e)
            raise RuntimeError("No chess engine available (Stockfish unreachable, Sunfish failed).") from e

    async def _ensure_engine(self) -> bool:
        if self._use_tcp:
            return True
        if self._sunfish is not None:
            return False
        async with self._lock:
            if self._use_tcp or self._sunfish is not None:
                return self._use_tcp
            if await self._connect():
                return True
            self._init_sunfish()
            return False

    async def configure_difficulty(self, difficulty: int):
        if not self._use_tcp:
            return
        elo = difficulty_to_elo(difficulty)
        async with self._lock:
            await self._send("setoption name UCI_LimitStrength value true")
            await self._send(f"setoption name UCI_Elo value {elo}")
            await self._send("isready")
            await self._read_until("readyok")

    async def play(self, board: chess.Board, difficulty: int = 10) -> chess.Move:
        if await self._ensure_engine():
            await self.configure_difficulty(difficulty)
            async with self._lock:
                await self._send(f"position fen {board.fen()}")
                await self._send("go movetime 1000")
                while True:
                    raw = await asyncio.wait_for(self._reader.readline(), timeout=self.DEFAULT_MOVE_TIMEOUT)
                    if not raw:  # EOF — Stockfish fermé la connexion
                        self._cleanup_connection()
                        raise ConnectionResetError("Stockfish fermé la connexion pendant la recherche")
                    line = raw.decode().strip()
                    if line.startswith("bestmove"):
                        uci = line.split()[1] if len(line.split()) >= 2 else "(none)"
                        if uci == "(none)":
                            raise RuntimeError("Stockfish returned no move")
                        return chess.Move.from_uci(uci)
            raise RuntimeError("Stockfish did not return a move")  # unreachable
        else:
            return self._sunfish.play(board)

    async def analyse(self, board: chess.Board, depth: int = 15) -> dict:
        if await self._ensure_engine():
            async with self._lock:
                await self._send(f"position fen {board.fen()}")
                await self._send(f"go depth {depth}")
                score_cp = None
                pv: list[chess.Move] = []
                while True:
                    raw = await asyncio.wait_for(self._reader.readline(), timeout=self.DEFAULT_MOVE_TIMEOUT)
                    if not raw:  # EOF — Stockfish fermé la connexion
                        self._cleanup_connection()
                        raise ConnectionResetError("Stockfish fermé la connexion pendant l'analyse")
                    line = raw.decode().strip()
                    if line.startswith("bestmove"):
                        break
                    if line.startswith("info"):
                        parts = line.split()
                        i = 1
                        while i < len(parts):
                            if parts[i] == "score":
                                if i + 2 < len(parts) and parts[i + 1] == "cp":
                                    score_cp = int(parts[i + 2])
                                i += 3
                            elif parts[i] == "pv" and not pv:
                                pv = [chess.Move.from_uci(m) for m in parts[i + 1:] if m.lower() != "(none)"]
                                i = len(parts)
                            else:
                                i += 1
                score = chess.engine.PovScore(
                    chess.engine.Cp(score_cp if score_cp is not None else 0),
                    board.turn,
                )
                return {"score": score, "pv": pv}
        else:
            return self._sunfish.analyse(board)

    async def get_hint(self, board: chess.Board, difficulty: int = 10) -> chess.Move:
        return await self.play(board, difficulty=difficulty)

    async def quit(self):
        if self._writer:
            try:
                await self._send("quit")
                self._writer.close()
                await self._writer.wait_closed()
            except Exception:
                pass
            self._reader = None
            self._writer = None
            self._use_tcp = False


# ---------------------------------------------------------------------------
# OpenWEBUI Tools
# ---------------------------------------------------------------------------

class Tools:
    def __init__(self):
        self.valves = self.Valves()
        self._engine: Optional[ChessEngine] = None

    class Valves(BaseModel):
        stockfish_host: str = Field(default="stockfish", description="Stockfish TCP hostname")
        stockfish_port: int = Field(default=4081, description="Stockfish TCP port")
        default_difficulty: int = Field(default=10, ge=1, le=20, description="Default difficulty (1-20)")
        max_analysis_depth: int = Field(default=15, ge=5, le=25, description="Max analysis depth")
        board_size: int = Field(default=480, ge=240, le=960, description="SVG board size in pixels")

    @staticmethod
    def _run_sync(coro):
        """Safely run a coroutine from a sync context (uvicorn event loop)."""
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()

    def _get_engine(self) -> ChessEngine:
        if self._engine is None:
            self._engine = ChessEngine(self.valves.stockfish_host, self.valves.stockfish_port)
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

    # -- Public sync tools (OpenWebUI discovers these) -----------------------

    def start_chess_game(self, difficulty: int = 10):
        """Start a new chess game against the engine."""
        board = chess.Board()
        html = _board_to_html_response(
            board,
            size=self.valves.board_size,
            message=MESSAGES["new_game"].format(difficulty=difficulty),
        )
        context = {
            "fen": board.fen(),
            "turn": "white",
            "message": MESSAGES["new_game"].format(difficulty=difficulty),
        }
        return html, context

    def make_chess_move(self, fen: str, move: str, difficulty: int = 10) -> dict:
        """Play user's move and respond with engine move."""
        return self._run_sync(self._make_chess_move_async(fen, move, difficulty))

    def analyze_position(self, fen: str, depth: int = 15) -> dict:
        """Analyze a position with the engine."""
        return self._run_sync(self._analyze_position_async(fen, depth))

    def get_hint(self, fen: str, difficulty: int = 10) -> dict:
        """Suggest the best move for the player whose turn it is."""
        return self._run_sync(self._get_hint_async(fen, difficulty))

    # -- Async implementations -----------------------------------------------

    async def _make_chess_move_async(self, fen: str, move: str, difficulty: int = 10):
        board = chess.Board(fen)
        user_move = chess.Move.from_uci(move)

        if user_move not in board.legal_moves:
            legal = ", ".join(m.uci() for m in board.legal_moves)
            msg = MESSAGES["invalid_move"].format(move=move, legal=legal)
            html = _board_to_html_response(board, size=self.valves.board_size, message=msg)
            context = {"error": True, "fen": fen, "message": msg}
            return html, context

        user_move_san = board.san(user_move)
        board.push(user_move)

        engine = self._get_engine()
        status_info = self._game_status(board)

        if status_info["status"] != "ongoing":
            msg_key = status_info["status"]
            msg = MESSAGES.get(msg_key, "Partie terminée.").format(
                winner=status_info.get("winner", ""),
                reason=status_info["status"],
            )
            html = _board_to_html_response(board, lastmove=user_move, size=self.valves.board_size, message=msg)
            context = {
                "fen": board.fen(),
                "user_move_uci": move,
                "user_move_san": user_move_san,
                "status": status_info["status"],
                "turn": "white" if board.turn == chess.WHITE else "black",
                "message": msg,
            }
            return html, context

        try:
            engine_move = await asyncio.wait_for(engine.play(board, difficulty=difficulty), timeout=15.0)
        except (asyncio.TimeoutError, ConnectionResetError, RuntimeError) as e:
            logger.warning("Engine play failed for fen=%s: %s", fen, e)
            msg = f"Le moteur d'échecs n'a pas répondu à temps ({type(e).__name__}). Veuillez réessayer."
            html = _board_to_html_response(board, lastmove=user_move, size=self.valves.board_size, message=msg)
            context = {
                "error": True,
                "fen": fen,
                "message": msg,
            }
            return html, context
        stockfish_move_san = board.san(engine_move)
        board.push(engine_move)

        status_info = self._game_status(board)
        msg = f"{MESSAGES['your_move'].format(move=move)} {MESSAGES['stockfish_move'].format(move=engine_move.uci())}"
        html = _board_to_html_response(board, lastmove=engine_move, size=self.valves.board_size, message=msg)

        context = {
            "fen": board.fen(),
            "user_move_uci": move,
            "user_move_san": user_move_san,
            "stockfish_move_uci": engine_move.uci(),
            "stockfish_move_san": stockfish_move_san,
            "status": status_info["status"],
            "turn": "white" if board.turn == chess.WHITE else "black",
            "message": msg,
        }
        return html, context

    async def _analyze_position_async(self, fen: str, depth: int = 15):
        board = chess.Board(fen)
        engine = self._get_engine()
        info = await engine.analyse(board, depth=depth)

        score = info.get("score")
        pv = info.get("pv", [])
        best_move = pv[0].uci() if pv else "N/A"
        eval_str = str(score) if score else "N/A"
        msg = MESSAGES["analysis"].format(eval=eval_str, move=best_move)

        html = _board_to_html_response(board, size=self.valves.board_size, message=msg)
        context = {
            "fen": board.fen(),
            "evaluation": eval_str,
            "best_move_uci": best_move,
            "principal_variation": [m.uci() for m in pv[:4]],
            "depth": depth,
            "message": msg,
        }
        return html, context

    async def _get_hint_async(self, fen: str, difficulty: int = 10):
        board = chess.Board(fen)
        engine = self._get_engine()
        hint_move = await engine.get_hint(board, difficulty=difficulty)

        board.push(hint_move)
        info = await engine.analyse(board, depth=10)
        score = info.get("score")
        eval_str = str(score) if score else "N/A"
        board.pop()

        hint_move_san = board.san(hint_move)
        msg = MESSAGES["hint"].format(move=hint_move_san, eval=eval_str)
        html = _board_to_html_response(board, lastmove=hint_move, size=self.valves.board_size, message=msg)

        context = {
            "fen": board.fen(),
            "suggested_move_uci": hint_move.uci(),
            "evaluation_after": eval_str,
            "message": msg,
        }
        return html, context
