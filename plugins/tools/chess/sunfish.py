"""
Sunfish Chess Engine - Core Logic (vendored for m3llm)
Public domain code by Thomas Ahle (github.com/thomasahle/sunfish)
Stripped of UCI loop and import side-effects for use as a library.
"""

from __future__ import print_function

import time
import math
from itertools import count
from collections import namedtuple, defaultdict

# Piece values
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

# Board constants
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

# Initial board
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

# namedtuple definitions
Move = namedtuple("Move", "i j prom")


class Position(namedtuple("Position", "board score wc bc ep kp")):
    """A state of a chess game."""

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


# Searcher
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

def parse(c):
    fil, rank = ord(c[0]) - ord("a"), int(c[1]) - 1
    return A1 + fil - 10 * rank


def render(i):
    rank, fil = divmod(i - A1, 10)
    return chr(fil + ord("a")) + str(-rank + 1)


# ---------------------------------------------------------------------------
# M3LLM Adapter (no external chess imports — returns raw UCI strings)
# ---------------------------------------------------------------------------

class SunfishAdapter:
    """Wraps sunfish search. Accepts/returns raw FEN/UCI strings."""

    def __init__(self, limit: int = 5):
        self.limit = limit

    def _board_to_sunfish(self, fen: str) -> Position:
        """Convert a FEN string to a sunfish Position."""
        # Parse FEN: "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        parts = fen.split()
        board_part = parts[0]
        turn = parts[1] if len(parts) > 1 else "w"
        castling = parts[2] if len(parts) > 2 else "-"
        ep = parts[3] if len(parts) > 3 else "-"

        # Build sunfish board string (120 chars with padding)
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

        # Sunfish board layout (rank 8 at index 20, rank 1 at index 90)
        # Each rank is 10 chars: " rnbqkbnr\n"
        board_str = (
            "         \n"  # 0-9
            "         \n"  # 10-19
        )
        for sf_row in sf_rows:
            board_str += " " + sf_row + " \n"
        board_str += (
            "         \n"  # 100-109
            "         \n"  # 110-119
        )

        # Castling rights
        wc = ("Q" in castling, "K" in castling)
        bc = ("q" in castling, "k" in castling)

        # En passant
        ep_sq = 0
        if ep != "-":
            ep_sq = parse(ep)

        pos = Position(board_str, 0, wc, bc, ep_sq, 0)
        # If it's black's turn, rotate so sunfish always plays as white
        if turn == "b":
            pos = pos.rotate()
        return pos

    def _evaluate(self, pos: Position) -> int:
        """Material evaluation from white's perspective."""
        score = 0
        for ch in pos.board:
            if ch in piece:
                score += piece[ch]
            elif ch.islower() and ch.upper() in piece:
                score -= piece[ch.upper()]
        return score

    def _minimax(self, pos: Position, depth: int, alpha: int, beta: int, maximizing: bool) -> int:
        """Minimax with alpha-beta pruning."""
        if depth == 0:
            return self._evaluate(pos)

        moves = list(pos.gen_moves())
        if not moves:
            # Checkmate or stalemate
            # If king is captured or no moves and in check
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
        """Return best move as UCI string for the given FEN."""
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
        uci = render(i) + render(j) + best_move.prom.lower()
        return uci

    def analyse(self, fen: str) -> dict:
        """Return analysis dict with 'score' (int, centipawns) and 'pv' (list of UCI)."""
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
        uci = render(i) + render(j) + best_move.prom.lower()
        return {"score": best_score, "pv": [uci]}

