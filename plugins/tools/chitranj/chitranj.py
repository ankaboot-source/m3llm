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
import os
import random
import re
import xml.etree.ElementTree as ET
from collections import namedtuple
from itertools import count
from typing import Optional

import chess
import chess.engine
import chess.svg
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

ET.register_namespace('xlink', 'http://www.w3.org/1999/xlink')

_ASSETS_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "static", "assets"
)


def _svg_file_to_image_tag(path: str, width: int, height: int) -> str:
    if path.endswith('.png'):
        with open(path, 'rb') as f:
            b64 = base64.b64encode(f.read()).decode()
        mime = "image/png"
    else:
        with open(path) as f:
            b64 = base64.b64encode(f.read().encode()).decode()
        mime = "image/svg+xml"
    data_uri = f"data:{mime};base64,{b64}"
    x = (45 - width) / 2
    y = (45 - height) / 2
    return (
        f'<image x="{x}" y="{y}" width="{width}" height="{height}" '
        f'xlink:href="{data_uri}" preserveAspectRatio="xMidYMid meet" '
        f'xmlns:xlink="http://www.w3.org/1999/xlink"/>'
    )


def _recolor_piece(svg_text: str, color_map: dict) -> str:
    for old_c, new_c in color_map.items():
        svg_text = re.sub(
            r'(["\':])' + re.escape(old_c) + r'(["\'])',
            lambda m, nc=new_c: m.group(1) + nc + m.group(2),
            svg_text, flags=re.IGNORECASE,
        )
        svg_text = re.sub(
            r'([:;])' + re.escape(old_c) + r'([;"])',
            lambda m, nc=new_c: m.group(1) + nc + m.group(2),
            svg_text, flags=re.IGNORECASE,
        )
    return svg_text


_black_map = {'#000': '#3D2B20', '#000000': '#3D2B20', '#fff': '#FFF8ED', '#ececec': '#FFF8ED'}
_white_map = {'#fff': '#FFF8ED', '#ffffff': '#FFF8ED', '#000': '#3D2B20', '#000000': '#3D2B20'}

_eb = os.path.join(_ASSETS_DIR, "elephant-black.svg")
_ew = os.path.join(_ASSETS_DIR, "elephant-white.png")
_ak = os.path.join(_ASSETS_DIR, "m3llm-avatar.svg")
_aw = os.path.join(_ASSETS_DIR, "m3llm-avatar-dark-border.png")

if os.path.isfile(_eb) and os.path.isfile(_ew) and os.path.isfile(_ak) and os.path.isfile(_aw):
    chess.svg.PIECES["p"] = _recolor_piece(chess.svg.PIECES["p"], _black_map)
    chess.svg.PIECES["n"] = _recolor_piece(chess.svg.PIECES["n"], _black_map)
    chess.svg.PIECES["r"] = _recolor_piece(chess.svg.PIECES["r"], _black_map)
    chess.svg.PIECES["q"] = _recolor_piece(chess.svg.PIECES["q"], _black_map)
    chess.svg.PIECES["b"] = (
        '<g id="black-bishop" class="black bishop">'
        + _svg_file_to_image_tag(_eb, 42, 42)
        + '</g>'
    )
    chess.svg.PIECES["k"] = (
        '<g id="black-king" class="black king">'
        + _svg_file_to_image_tag(_ak, 27, 42)
        + '</g>'
    )

    chess.svg.PIECES["P"] = _recolor_piece(chess.svg.PIECES["P"], _white_map)
    chess.svg.PIECES["N"] = _recolor_piece(chess.svg.PIECES["N"], _white_map)
    chess.svg.PIECES["R"] = _recolor_piece(chess.svg.PIECES["R"], _white_map)
    chess.svg.PIECES["Q"] = _recolor_piece(chess.svg.PIECES["Q"], _white_map)
    chess.svg.PIECES["B"] = (
        '<g id="white-bishop" class="white bishop">'
        + _svg_file_to_image_tag(_ew, 42, 42)
        + '</g>'
    )
    chess.svg.PIECES["K"] = (
        '<g id="white-king" class="white king">'
        + _svg_file_to_image_tag(_aw, 42, 42)
        + '</g>'
    )

BOARD_COLORS = {
    "square light": "#EBE4DA",
    "square dark": "#D4C4B4",
    "margin": "#3D2B20",
    "outer border": "#3D2B20",
    "inner border": "#3D2B20",
    "coord": "#EBE4DA",
}

PUZZLE_LIBRARY = {
    "x3S4q": {
        "puzzle_fen": "4n3/1p3Q2/p5pk/P2Pq3/2Pb4/3B3P/5PP1/6K1 w - - 0 34",
        "user_moves": ['f7g6'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 861,
    },
    "Ffr14": {
        "puzzle_fen": "5rk1/pp1n2pp/2pb4/3pq3/1P1Q4/P3PB1P/2P2PP1/R4RK1 b - - 4 18",
        "user_moves": ['e5h2'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 771,
    },
    "9qo2h": {
        "puzzle_fen": "4r3/pp1k2pp/8/8/1b1p4/3P4/PPP2PPP/R1B2K2 b - - 0 18",
        "user_moves": ['e8e1'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 481,
    },
    "luD3e": {
        "puzzle_fen": "2r2r1k/ppp1Npp1/4b3/2p5/2B1P2n/P2P4/1PPK2p1/7R w - - 0 24",
        "user_moves": ['h1h4'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 1087,
    },
    "NNYcQ": {
        "puzzle_fen": "7k/7p/4qnp1/1NQ2p2/2P5/5B2/6PP/6K1 b - - 0 32",
        "user_moves": ['e6e1'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 553,
    },
    "ofENY": {
        "puzzle_fen": "r3r1k1/pp3p1p/3p1Bp1/2qP4/2B1bPP1/7P/P6K/R1Q1R3 b - - 0 25",
        "user_moves": ['c5f2'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 936,
    },
    "RAVtG": {
        "puzzle_fen": "8/1k6/8/PKB2q2/1PP5/8/6p1/6R1 b - - 2 44",
        "user_moves": ['f5d7'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 1046,
    },
    "sIzSd": {
        "puzzle_fen": "4k2r/p3pp1p/Q1p3p1/8/3b4/2q4P/Pr3PP1/R4RK1 w k - 2 19",
        "user_moves": ['a6c8'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 1014,
    },
    "NttjO": {
        "puzzle_fen": "N5q1/1p1b1p2/2nPpk2/3p4/p2P4/P2QP2p/1P3PN1/R4R1K b - - 0 26",
        "user_moves": ['g8g2'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 941,
    },
    "Vx9mo": {
        "puzzle_fen": "r2q1b1r/pp1bk1p1/4pn1p/3p3Q/3N4/8/PP1N1PPP/R1B1R1K1 w - - 4 16",
        "user_moves": ['d4f5'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 1278,
    },
    "icZop": {
        "puzzle_fen": "4r1k1/1p4p1/3B3p/1Pp2r2/p1P3Q1/P1bP4/5PR1/5K2 b - - 0 37",
        "user_moves": ['e8e1'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 818,
    },
    "WeftC": {
        "puzzle_fen": "3r1rk1/pp3pp1/5P1p/4R2Q/3qN1P1/2N5/PP2b2P/R6K b - - 0 22",
        "user_moves": ['e2f3'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 1201,
    },
    "2wiZj": {
        "puzzle_fen": "r4r1k/ppp3p1/2n1N2p/n6b/4P2q/2QBB3/PPP2P2/R4RK1 w - - 0 20",
        "user_moves": ['c3g7'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 851,
    },
    "MLHgl": {
        "puzzle_fen": "8/1b5p/4B1p1/2Q2p1k/5p2/5q2/PP4PP/4R2K b - - 0 39",
        "user_moves": ['f3g2'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 839,
    },
    "Jbhv3": {
        "puzzle_fen": "7k/Q5p1/1p2q3/5BKp/7P/6P1/8/8 b - - 1 48",
        "user_moves": ['e6h6'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 1587,
    },
    "Th8g1": {
        "puzzle_fen": "2k3nr/ppp2Qp1/7p/4P3/2r1P3/3PK2b/P1q4P/RN6 w - - 0 19",
        "user_moves": ['f7e8'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 1509,
    },
    "fxK23": {
        "puzzle_fen": "5k2/p5p1/2pp2Bp/np1b4/1b6/8/PP4PP/4R2K w - - 0 30",
        "user_moves": ['e1e8'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 672,
    },
    "DjMwR": {
        "puzzle_fen": "2rr2k1/pp3ppp/8/2B1P3/8/P7/bRK2PPP/6NR b - - 2 21",
        "user_moves": ['c8c5'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 700,
    },
    "qpfKR": {
        "puzzle_fen": "8/ppB4p/2b3p1/2Q2p2/1P3Pr1/1N1k3K/P6P/8 b - - 2 36",
        "user_moves": ['c6g2'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 1061,
    },
    "QhrAG": {
        "puzzle_fen": "1k3r1r/ppp5/3b1n1p/PP2q1p1/8/2P1P3/1B2QPPP/RN3RK1 b - - 4 18",
        "user_moves": ['e5h2'],
        "opp_moves": [],
        "mate_in": 1,
        "rating": 514,
    },
    "H2DjJ": {
        "puzzle_fen": "6k1/5ppp/8/4p2q/2R3n1/6BN/PP4P1/3r1N1K w - - 0 27",
        "user_moves": ['c4c8', 'c8d8'],
        "opp_moves": ['d1d8'],
        "mate_in": 2,
        "rating": 438,
    },
    "9xH3z": {
        "puzzle_fen": "6k1/6p1/7p/ppPp4/3P1p2/P1K2P2/3Q2PP/1q6 b - - 5 34",
        "user_moves": ['b5b4', 'a5b4'],
        "opp_moves": ['a3b4'],
        "mate_in": 2,
        "rating": 1953,
    },
    "WJ2xh": {
        "puzzle_fen": "1R6/7p/2r1P1p1/p2B3k/8/1P6/5RPP/7K b - - 0 35",
        "user_moves": ['c6c1', 'c1f1'],
        "opp_moves": ['f2f1'],
        "mate_in": 2,
        "rating": 574,
    },
    "qgJtJ": {
        "puzzle_fen": "rn4k1/pp2b1pp/8/2pN2P1/2Q4P/P3P3/1PP5/R2KBrq1 w - - 5 23",
        "user_moves": ['d5f6', 'c4g8'],
        "opp_moves": ['g8f8'],
        "mate_in": 2,
        "rating": 1986,
    },
    "EzT9h": {
        "puzzle_fen": "1r3r2/p4p1k/4pBpp/q2pP3/2pP1Q2/5R2/PP4PP/6K1 w - - 4 28",
        "user_moves": ['f4h6', 'f3h3'],
        "opp_moves": ['h7h6'],
        "mate_in": 2,
        "rating": 1192,
    },
    "U0dbX": {
        "puzzle_fen": "5r1k/p5pp/3Q2n1/8/8/1P6/PqPP1RPP/R5K1 b - - 0 20",
        "user_moves": ['b2a1', 'a1f1'],
        "opp_moves": ['f2f1'],
        "mate_in": 2,
        "rating": 830,
    },
    "9oLp0": {
        "puzzle_fen": "2b4k/rq2N2p/p3prpP/8/2p1P3/5P2/PPP3P1/1K1R3R w - - 0 27",
        "user_moves": ['d1d8', 'd8f8'],
        "opp_moves": ['f6f8'],
        "mate_in": 2,
        "rating": 840,
    },
    "qLXUf": {
        "puzzle_fen": "r4r2/ppp1np1k/4b3/3p4/3P4/2P2B2/1P4R2/2K1R3 w - - 0 30",
        "user_moves": ['e1h1', 'h1h3'],
        "opp_moves": ['e6h3'],
        "mate_in": 2,
        "rating": 1183,
    },
    "wFUMz": {
        "puzzle_fen": "6k1/5ppp/5r2/1q2p3/8/P2P1QPP/5RK1/8 w - - 2 32",
        "user_moves": ['f3a8', 'a8b8'],
        "opp_moves": ['b5b8'],
        "mate_in": 2,
        "rating": 710,
    },
    "1JRsV": {
        "puzzle_fen": "2r2k2/1b3p2/2q1p1p1/4P1Q1/2P4R/1Pp5/6PP/6K1 w - - 1 37",
        "user_moves": ['h4h8', 'g5f6'],
        "opp_moves": ['f8g7'],
        "mate_in": 2,
        "rating": 1132,
    },
    "f8C0Z": {
        "puzzle_fen": "r6r/1N3p1k/5Q2/3p2R1/3P2pp/2P3P1/5P1P/6K1 b - - 3 35",
        "user_moves": ['a8a1', 'h4h3'],
        "opp_moves": ['g1g2'],
        "mate_in": 2,
        "rating": 853,
    },
    "VfNRX": {
        "puzzle_fen": "1rb3kr/pp3ppp/2BQq3/8/8/6P1/P3PPKP/7R w - - 0 19",
        "user_moves": ['d6d8', 'd8e8'],
        "opp_moves": ['e6e8'],
        "mate_in": 2,
        "rating": 967,
    },
    "2Gv7v": {
        "puzzle_fen": "1k3r2/ppp5/1q5p/8/8/3Qb1P1/PPP1K3/3R4 w - - 0 39",
        "user_moves": ['d3d8', 'd1d8'],
        "opp_moves": ['f8d8'],
        "mate_in": 2,
        "rating": 654,
    },
    "3BIh7": {
        "puzzle_fen": "5rk1/6pp/4N3/2bP1p2/P5n1/7Q/1P3qPP/R2R3K b - - 3 27",
        "user_moves": ['f2g1', 'g4f2'],
        "opp_moves": ['d1g1'],
        "mate_in": 2,
        "rating": 1360,
    },
    "9vPlt": {
        "puzzle_fen": "5r1k/1b1R2b1/p1np2pp/6N1/2Bq3Q/1P5P/P1P2PP1/1K6 w - - 2 25",
        "user_moves": ['h4h6', 'd7h7'],
        "opp_moves": ['g7h6'],
        "mate_in": 2,
        "rating": 2016,
    },
    "0e7kY": {
        "puzzle_fen": "rn3r1k/7p/p4p2/1p5q/3Q4/1BB2b1P/1P3PP1/R5K1 w - - 0 23",
        "user_moves": ['d4f6', 'c3f6'],
        "opp_moves": ['f8f6'],
        "mate_in": 2,
        "rating": 853,
    },
    "1CtLg": {
        "puzzle_fen": "rn1q1k1r/pb2bppp/1p6/1Bp5/5n2/2N2N2/PP3PPP/R2QR1K1 w - - 0 14",
        "user_moves": ['d1d8', 'e1e8'],
        "opp_moves": ['e7d8'],
        "mate_in": 2,
        "rating": 964,
    },
    "wC5ri": {
        "puzzle_fen": "8/3R1pk1/1p6/3Q2pp/7P/1P2P1K1/5PP1/2r4q b - - 0 37",
        "user_moves": ['h1h4', 'h4g4'],
        "opp_moves": ['g3f3'],
        "mate_in": 2,
        "rating": 1517,
    },
    "lSZ18": {
        "puzzle_fen": "rn4k1/p4ppp/2p5/1q5P/6P1/1P2r3/4NP2/3R1K1R w - - 0 26",
        "user_moves": ['d1d8', 'd8e8'],
        "opp_moves": ['e3e8'],
        "mate_in": 2,
        "rating": 594,
    },
    "5iCc0": {
        "puzzle_fen": "7k/5p2/p1Qp4/3K4/4P1R1/P4P2/1P4nq/8 b - - 0 39",
        "user_moves": ['g2e3', 'h2d2'],
        "opp_moves": ['d5d4'],
        "mate_in": 2,
        "rating": 2182,
    },
    "6Nh70": {
        "puzzle_fen": "r4rk1/1bp3pp/1p4q1/p3Npn1/1PP5/P3P3/2Q1BPPP/3R1RK1 b - - 0 20",
        "user_moves": ['g5h3', 'g6g2'],
        "opp_moves": ['g1h1'],
        "mate_in": 2,
        "rating": 1431,
    },
    "vY1gm": {
        "puzzle_fen": "3r2k1/p1q1pp1p/b5p1/2p5/6N1/1P3P2/PQ1r2PP/R3R1K1 w - - 8 29",
        "user_moves": ['g4h6', 'b2h8'],
        "opp_moves": ['g8f8'],
        "mate_in": 2,
        "rating": 1132,
    },
    "aSyBZ": {
        "puzzle_fen": "8/1pQ3pk/1P5p/4p1q1/4Pn2/5KP1/5P2/3R4 b - - 3 34",
        "user_moves": ['g5h5', 'h5h3'],
        "opp_moves": ['g3g4'],
        "mate_in": 2,
        "rating": 1256,
    },
    "cF3gc": {
        "puzzle_fen": "4k3/r2p1p2/p1nP1Qr1/qpp1P2p/2P2B1P/1Pb5/P4PP1/5RK1 w - - 1 22",
        "user_moves": ['f6h8', 'h8g8'],
        "opp_moves": ['g6g8'],
        "mate_in": 2,
        "rating": 1091,
    },
    "CyhxB": {
        "puzzle_fen": "r6r/p5pp/8/8/4R3/2R1p3/k1P3PP/7K w - - 0 27",
        "user_moves": ['c3b3', 'e4a4'],
        "opp_moves": ['e3e2'],
        "mate_in": 2,
        "rating": 1826,
    },
    "AChEH": {
        "puzzle_fen": "r5k1/p1pq1ppp/2p2b2/5b2/5B2/1BP3Q1/P1P1RPPP/6K1 b - - 0 19",
        "user_moves": ['d7d1', 'd1e1'],
        "opp_moves": ['e2e1'],
        "mate_in": 2,
        "rating": 509,
    },
    "kE8xq": {
        "puzzle_fen": "8/1Q3ppk/2p2r1p/3pP3/P7/2BnP3/R3KP1P/1R5q b - - 4 31",
        "user_moves": ['f6f2', 'h1e4'],
        "opp_moves": ['e2d3'],
        "mate_in": 2,
        "rating": 1914,
    },
    "l48Dm": {
        "puzzle_fen": "6k1/p3rp2/1p1p1pbQ/3P4/8/7P/1q3PP1/2R3K1 w - - 0 34",
        "user_moves": ['c1c8', 'c8e8'],
        "opp_moves": ['e7e8'],
        "mate_in": 2,
        "rating": 825,
    },
    "SRFRq": {
        "puzzle_fen": "6k1/p5p1/6Kp/1R6/8/r1r4P/8/6R1 w - - 2 42",
        "user_moves": ['b5b8', 'b8c8'],
        "opp_moves": ['c3c8'],
        "mate_in": 2,
        "rating": 567,
    },
    "02jeT": {
        "puzzle_fen": "8/1kp5/1p1p4/4p3/4P2q/1PNP1Qb1/1PP3P1/5K2 b - - 3 38",
        "user_moves": ['h4h1', 'h1e1'],
        "opp_moves": ['f1e2'],
        "mate_in": 2,
        "rating": 1033,
    },
    "Ko1UM": {
        "puzzle_fen": "4r1k1/p4ppp/1p6/1Q1Pr3/6q1/PN4P1/4RPKP/8 w - - 0 36",
        "user_moves": ['b5e8', 'e2e8'],
        "opp_moves": ['e5e8'],
        "mate_in": 2,
        "rating": 1295,
    },
    "GQnfq": {
        "puzzle_fen": "6k1/1R4p1/5p1r/2Q1p2p/1B4b1/4K3/1P3P2/6q1 w - - 1 35",
        "user_moves": ['c5f8', 'f8g7'],
        "opp_moves": ['g8h7'],
        "mate_in": 2,
        "rating": 1563,
    },
    "GsCdb": {
        "puzzle_fen": "2q2k1r/p4ppp/1p1R4/2pQ1p2/5n2/6P1/PP1K3P/8 w - - 0 28",
        "user_moves": ['d6d8', 'd5d8'],
        "opp_moves": ['c8d8'],
        "mate_in": 2,
        "rating": 869,
    },
    "mn1yx": {
        "puzzle_fen": "5rk1/3P1ppp/4p3/2Qp4/1pq5/6P1/5P1P/6K1 w - - 6 37",
        "user_moves": ['c5f8', 'd7d8q'],
        "opp_moves": ['g8f8'],
        "mate_in": 2,
        "rating": 1086,
    },
    "wmQZC": {
        "puzzle_fen": "4k2r/p1rq1pp1/1b1P4/1p2P3/2p1B3/P4QP1/1P4KP/3R1R2 b k - 2 31",
        "user_moves": ['d7h3', 'h3h2'],
        "opp_moves": ['g2h1'],
        "mate_in": 2,
        "rating": 914,
    },
    "LBxad": {
        "puzzle_fen": "8/1R3r1k/2p3p1/3pq2p/8/P3Pp1P/5P2/1Q3RK1 b - - 0 41",
        "user_moves": ['e5g5', 'g5g2'],
        "opp_moves": ['g1h1'],
        "mate_in": 2,
        "rating": 1146,
    },
    "hEFgZ": {
        "puzzle_fen": "r5k1/pp3pp1/7p/2p5/3p4/1P1B1q1P/4R3/2K1R3 w - - 0 24",
        "user_moves": ['e2e8', 'e1e8'],
        "opp_moves": ['a8e8'],
        "mate_in": 2,
        "rating": 1204,
    },
    "pLoh7": {
        "puzzle_fen": "3q1rk1/pp3ppp/8/2B1p3/4Pn2/4QP2/P4P1P/R4RK1 b - - 2 19",
        "user_moves": ['d8g5', 'g5g2'],
        "opp_moves": ['g1h1'],
        "mate_in": 2,
        "rating": 1155,
    },
    "anHiI": {
        "puzzle_fen": "r7/5Rp1/1nk1p1N1/p2pP1r1/Pp1p4/3B4/1PP5/2K5 w - - 7 26",
        "user_moves": ['d3b5', 'f7c7'],
        "opp_moves": ['c6c5'],
        "mate_in": 2,
        "rating": 1130,
    },
    "qrgL0": {
        "puzzle_fen": "8/2QR4/5ppk/pp5r/4P3/5P2/1qPK4/8 w - - 0 29",
        "user_moves": ['d7h7', 'c7g3'],
        "opp_moves": ['h6g5'],
        "mate_in": 2,
        "rating": 1833,
    },
    "VzpAo": {
        "puzzle_fen": "k6r/pp3p2/8/1p3p2/3B4/q4QPr/4PP2/3RR1K1 b - - 1 28",
        "user_moves": ['a3f3', 'h3h1', 'h8h2'],
        "opp_moves": ['e2f3', 'g1g2'],
        "mate_in": 3,
        "rating": 1594,
    },
    "TDIKx": {
        "puzzle_fen": "5r2/7p/p3R3/P2p2k1/2pP4/2P2PK1/2r5/4R3 w - - 3 50",
        "user_moves": ['e1e5', 'f3f4', 'e5f5'],
        "opp_moves": ['f8f5', 'g5h5'],
        "mate_in": 3,
        "rating": 1585,
    },
    "LfBgr": {
        "puzzle_fen": "rn4k1/6pp/p3R3/1p4b1/6Q1/6P1/PPq2r1P/RN4K1 w - - 0 18",
        "user_moves": ['e6e8', 'g4e6', 'e8f8'],
        "opp_moves": ['f2f8', 'g8h8'],
        "mate_in": 3,
        "rating": 1085,
    },
    "pdpcM": {
        "puzzle_fen": "1r3r2/p5bk/4Q2p/2p2p2/3q1P2/2pP4/PPP5/2K3RR w - - 0 29",
        "user_moves": ['h1h6', 'e6g6', 'g6h6'],
        "opp_moves": ['g7h6', 'h7h8'],
        "mate_in": 3,
        "rating": 2206,
    },
    "nG3JK": {
        "puzzle_fen": "r1b2rk1/1p1n2p1/p6q/3nP1NQ/3P4/8/PP4PP/R4RK1 w - - 3 21",
        "user_moves": ['f1f8', 'h5f7', 'f7f8'],
        "opp_moves": ['d7f8', 'g8h8'],
        "mate_in": 3,
        "rating": 1157,
    },
    "mIw3k": {
        "puzzle_fen": "rn5k/ppq2Bpp/8/2b4R/8/4rN1P/PP2Q1P1/5RK1 w - - 1 20",
        "user_moves": ['h5h7', 'f3g5', 'e2h5'],
        "opp_moves": ['h8h7', 'h7h8'],
        "mate_in": 3,
        "rating": 1572,
    },
    "a1n53": {
        "puzzle_fen": "r4r1k/p1p4p/1p6/1n3p2/3q4/PP6/K1Q5/6RR w - - 2 30",
        "user_moves": ['h1h7', 'c2h2', 'h2h4'],
        "opp_moves": ['h8h7', 'd4h4'],
        "mate_in": 3,
        "rating": 1256,
    },
    "x3cLG": {
        "puzzle_fen": "r6k/pp1n2pp/8/4p3/2Qp2qr/6P1/1P5P/2R2RK1 w - - 2 30",
        "user_moves": ['c4c8', 'c1c8', 'f1f8'],
        "opp_moves": ['a8c8', 'd7f8'],
        "mate_in": 3,
        "rating": 1153,
    },
    "4cdMW": {
        "puzzle_fen": "4rr1k/1p1R4/p2Q1bp1/2P2p2/8/1P3q2/P4P1P/4R1K1 w - - 0 28",
        "user_moves": ['d6f6', 'e1e8', 'e8f8'],
        "opp_moves": ['f8f6', 'f6f8'],
        "mate_in": 3,
        "rating": 2049,
    },
    "YKlUg": {
        "puzzle_fen": "3r1b1r/k1p3p1/5p1p/PQ1Pp3/Pq2P3/8/1P4PP/2R4K w - - 0 29",
        "user_moves": ['c1c7', 'b5a6', 'a6a7'],
        "opp_moves": ['a7a8', 'a8b8'],
        "mate_in": 3,
        "rating": 1464,
    },
    "msHYc": {
        "puzzle_fen": "r2q2r1/pp3p2/3pb2k/3Np3/2BbP3/6R1/PP3PK1/R7 w - - 0 25",
        "user_moves": ['a1h1', 'h1h3', 'h3h4'],
        "opp_moves": ['e6h3', 'd8h4'],
        "mate_in": 3,
        "rating": 1190,
    },
    "2P8yV": {
        "puzzle_fen": "5r2/p1R4p/6pk/1PQ1p3/3pqP1P/P5PK/4P3/8 b - - 3 41",
        "user_moves": ['e4h1', 'f8f4', 'h1g2'],
        "opp_moves": ['h3g4', 'g3f4'],
        "mate_in": 3,
        "rating": 1768,
    },
    "CHlqX": {
        "puzzle_fen": "r4r1k/6p1/p1p1Rq1p/8/8/1Q6/P4PPP/4R1K1 b - - 1 23",
        "user_moves": ['f6f2', 'f2f1', 'f8f1'],
        "opp_moves": ['g1h1', 'e1f1'],
        "mate_in": 3,
        "rating": 1153,
    },
    "xeCNY": {
        "puzzle_fen": "4r2k/2p1rpp1/bp1p2p1/p2P2N1/q3P3/6QP/5PP1/4R1K1 w - - 0 29",
        "user_moves": ['g3h4', 'h4h7', 'h7h8'],
        "opp_moves": ['h8g8', 'g8f8'],
        "mate_in": 3,
        "rating": 940,
    },
    "sATYh": {
        "puzzle_fen": "r6k/2p2Q1p/p1p3p1/7n/8/4R3/PbPq2PP/5RK1 w - - 0 21",
        "user_moves": ['e3e8', 'f7e8', 'e8f8'],
        "opp_moves": ['a8e8', 'h8g7'],
        "mate_in": 3,
        "rating": 1565,
    },
    "y6KzQ": {
        "puzzle_fen": "2kr1b1r/p2n2pp/p1p1Qn2/8/8/1P3N2/PBP2qPP/2KR3R w - - 0 15",
        "user_moves": ['e6c6', 'b2e5', 'd1d8'],
        "opp_moves": ['c8b8', 'd7e5'],
        "mate_in": 3,
        "rating": 1591,
    },
    "DRFIw": {
        "puzzle_fen": "r4rk1/5Npp/pp2Q3/3pp3/Pq6/1P6/2P2PPP/R5K1 w - - 2 22",
        "user_moves": ['f7h6', 'e6g8', 'h6f7'],
        "opp_moves": ['g8h8', 'f8g8'],
        "mate_in": 3,
        "rating": 1392,
    },
    "aFF7A": {
        "puzzle_fen": "r1b2rk1/1pp2ppp/p3p3/4q3/8/P1N1PQ2/1PP5/2KR1R2 w - - 0 20",
        "user_moves": ['f3f7', 'd1d8', 'f1f8'],
        "opp_moves": ['f8f7', 'f7f8'],
        "mate_in": 3,
        "rating": 1569,
    },
    "EtdMr": {
        "puzzle_fen": "2r2r1k/p2p1ppP/1p1b4/2q5/8/2B4Q/bPP3P1/2KR1B1R w - - 0 22",
        "user_moves": ['c3g7', 'h3h6', 'h6f6'],
        "opp_moves": ['h8g7', 'g7h8'],
        "mate_in": 3,
        "rating": 2043,
    },
    "tKuv0": {
        "puzzle_fen": "r1r3k1/pp1RQppp/8/8/5P2/6P1/PPP2q1P/1K2R3 b - - 9 21",
        "user_moves": ['f2c2', 'c2c1', 'c8c1'],
        "opp_moves": ['b1a1', 'e1c1'],
        "mate_in": 3,
        "rating": 1038,
    },
    "SwBBC": {
        "puzzle_fen": "6k1/5ppp/1rr1p3/4Q3/2B3q1/3P4/5P1P/1R3K2 w - - 0 36",
        "user_moves": ['e5b8', 'b1b8', 'b8c8'],
        "opp_moves": ['b6b8', 'c6c8'],
        "mate_in": 3,
        "rating": 1525,
    },
    "XrGPL": {
        "puzzle_fen": "5rk1/p4q1p/b1N3p1/2P1Q3/P7/2B5/5PPP/4R1K1 b - - 0 34",
        "user_moves": ['f7f2', 'f2f1', 'f8f1'],
        "opp_moves": ['g1h1', 'e1f1'],
        "mate_in": 3,
        "rating": 1076,
    },
    "Lzu5E": {
        "puzzle_fen": "7k/pp3Q2/7q/8/2p3p1/3r2P1/PP3RK1/5R2 b - - 1 42",
        "user_moves": ['h6h3', 'd3g3', 'g3g2'],
        "opp_moves": ['g2g1', 'f2g2'],
        "mate_in": 3,
        "rating": 1228,
    },
    "CWKdm": {
        "puzzle_fen": "r5k1/6pp/p1p1p3/4P2Q/2p1p3/2q5/P5PP/5R1K w - - 0 24",
        "user_moves": ['h5f7', 'f7f8', 'f1f8'],
        "opp_moves": ['g8h8', 'a8f8'],
        "mate_in": 3,
        "rating": 943,
    },
    "ZkcLk": {
        "puzzle_fen": "r4rk1/pp3Npp/2p5/5p2/2Q5/2P1b1P1/PP3P1P/3q1BK1 w - - 2 23",
        "user_moves": ['f7h6', 'c4g8', 'h6f7'],
        "opp_moves": ['g8h8', 'f8g8'],
        "mate_in": 3,
        "rating": 1329,
    },
    "9GFAS": {
        "puzzle_fen": "1q6/1R3Qpk/7p/P1P5/8/4PpP1/8/6K1 b - - 0 38",
        "user_moves": ['b8g3', 'g3g2', 'g2e2'],
        "opp_moves": ['g1f1', 'f1e1'],
        "mate_in": 3,
        "rating": 1241,
    },
    "CDe9y": {
        "puzzle_fen": "5rk1/Q4ppp/8/2Pp4/2pPp3/2q1r2P/R5P1/5RK1 w - - 2 35",
        "user_moves": ['a7f7', 'a2a8', 'f1f8'],
        "opp_moves": ['f8f7', 'f7f8'],
        "mate_in": 3,
        "rating": 1503,
    },
    "yg4le": {
        "puzzle_fen": "8/p2R1ppQ/1pn1pk2/8/1P2n3/P3PN2/4qPPP/b1B3K1 b - - 0 26",
        "user_moves": ['e2f2', 'f2f1', 'e4f2'],
        "opp_moves": ['g1h1', 'f3g1'],
        "mate_in": 3,
        "rating": 1742,
    },
    "fdD0n": {
        "puzzle_fen": "r1b2r2/1p1nq2k/p1p3pp/2P1N3/2BPQ3/8/PP3PPP/2R3K1 w - - 0 19",
        "user_moves": ['e4g6', 'g6h6', 'e5g6'],
        "opp_moves": ['h7h8', 'e7h7'],
        "mate_in": 3,
        "rating": 1703,
    },
    "5kf6C": {
        "puzzle_fen": "1qr4k/1p2Nppp/1p2b3/7Q/3b3N/1B5P/PP3PP1/6K1 w - - 2 24",
        "user_moves": ['h4g6', 'e7g6', 'b3e6'],
        "opp_moves": ['f7g6', 'h8g8'],
        "mate_in": 3,
        "rating": 2050,
    },
    "ySjAP": {
        "puzzle_fen": "5r1k/R5Rp/6b1/6K1/2B5/1P6/8/7r b - - 3 41",
        "user_moves": ['f8f5', 'h1g1', 'f5h5'],
        "opp_moves": ['g5g4', 'g4h4'],
        "mate_in": 3,
        "rating": 1562,
    },
    "FzJ5H": {
        "puzzle_fen": "5rk1/1p2Rppp/p7/3r4/1P1N1Qb1/P3P1Pq/8/5RK1 w - - 7 30",
        "user_moves": ['f4f7', 'e7e8', 'f1f8'],
        "opp_moves": ['f8f7', 'f7f8'],
        "mate_in": 3,
        "rating": 1369,
    },
    "zRCWS": {
        "puzzle_fen": "3r1k2/1p3ppp/pqp5/8/3nQ3/PP5P/2PPRPP1/6K1 w - - 0 26",
        "user_moves": ['e4e7', 'e7e8', 'e2e8'],
        "opp_moves": ['f8g8', 'd8e8'],
        "mate_in": 3,
        "rating": 1139,
    },
    "WVdWk": {
        "puzzle_fen": "2rqr2k/6pp/3p4/p2Q1P2/1p1b4/8/PPP5/1K1R3R w - - 0 31",
        "user_moves": ['h1h7', 'd1h1', 'h1h4'],
        "opp_moves": ['h8h7', 'd8h4'],
        "mate_in": 3,
        "rating": 1385,
    },
    "B2gJv": {
        "puzzle_fen": "6k1/p5p1/7p/2p2Q2/2P1P3/P3q3/4R1PP/7K b - - 0 31",
        "user_moves": ['e3c1', 'c1e1', 'e1f1'],
        "opp_moves": ['e2e1', 'f5f1'],
        "mate_in": 3,
        "rating": 1139,
    },
    "3Xqg1": {
        "puzzle_fen": "r1b3k1/5ppp/p1q1pb2/1p6/2B5/3Q2B1/P1P2PPP/3R2K1 w - - 0 21",
        "user_moves": ['d3d8', 'd1d8', 'd8e8'],
        "opp_moves": ['f6d8', 'c6e8'],
        "mate_in": 3,
        "rating": 1212,
    },
    "HgGC9": {
        "puzzle_fen": "8/p3q1kp/1p4pb/2p2p2/B1P5/3Q2P1/PP4PP/6K1 b - - 0 35",
        "user_moves": ['e7e1', 'h6e3', 'e1f1'],
        "opp_moves": ['d3f1', 'g1h1'],
        "mate_in": 3,
        "rating": 1425,
    },
    "11mu4": {
        "puzzle_fen": "8/p4prk/1p2p3/2p1Q1P1/2P3Rp/3q4/7K/8 w - - 0 40",
        "user_moves": ['g4h4', 'e5b8', 'b8d8'],
        "opp_moves": ['h7g8', 'd3d8'],
        "mate_in": 3,
        "rating": 1601,
    },
    "bJPo6": {
        "puzzle_fen": "8/1R5Q/2rq2p1/6kp/P7/4PBPP/3r1P2/6K1 b - - 0 38",
        "user_moves": ['d6g3', 'c6c1', 'c1d1'],
        "opp_moves": ['f2g3', 'f3d1'],
        "mate_in": 3,
        "rating": 2196,
    },
    "u0TcZ": {
        "puzzle_fen": "8/5pkp/R5p1/5PK1/3r2P1/8/b6r/8 w - - 1 36",
        "user_moves": ['f5f6', 'a6a8', 'a8d8'],
        "opp_moves": ['g7h8', 'd4d8'],
        "mate_in": 3,
        "rating": 1203,
    },
}

# Puzzle messages (FR + AR bilingual)
PUZZLE_MESSAGES = {
    "puzzle_start": "Puzzle {puzzle_id} — Mat en {mate_in} coup(s). Difficulté : {difficulty}\u2605. Envoyez votre solution en notation UCI, tous les coups à la fois (ex: « e2e4 e7e5 »).",
    "puzzle_ar": "اللغز {puzzle_id} — كش مات في {mate_in} دقة(ات). الصعوبة: {difficulty}\u2605. أبعت الحل متاعك بالـUCI، الكل مرة وحدة (مثال: « e2e4 e7e5 »).",
    "correct_full": "Bravo ! Solution complète correcte. {puzzle_id} résolu en {mate_in} coup(s).",
    "correct_full_ar": "برافو! الحل صحيح. اللغز {puzzle_id} تحل في {mate_in} دقة(ات).",
    "correct_partial": "Bien ! {correct}/{total} coups corrects. {remaining} coup(s) restant(s). Continuez !",
    "correct_partial_ar": "مليح! {correct}/{total} دقات صحيحة. باقي {remaining} دقة(ات). كمل!",
    "wrong_move": "Coup incorrect « {move} » à l'étape {step}. Attendu : « {expected} ». Essayez de nouveau !",
    "wrong_move_ar": "الدقة « {move} » غالطة في الخطوة {step}. الصحيح: « {expected} ». حاول مرة أخرى!",
    "extra_moves": "Trop de coups ! Attendu {expected} coup(s), reçu {received}. Essayez de nouveau.",
    "extra_moves_ar": "برشا دقات! لازم {expected} دقة(ات)، بعثت {received}. حاول مرة أخرى.",
    "few_moves": "Pas assez de coups. Attendu {expected} coup(s), reçu {received}. Essayez de nouveau.",
    "few_moves_ar": "الدقات ناقصة. لازم {expected} دقة(ات)، بعثت {received}. حاول مرة أخرى.",
    "hint_level_1": "Indice (niveau 1) : {eval}. Thème : {theme}.",
    "hint_level_1_ar": "تلميح (مستوى 1): {eval}. الموضوع: {theme}.",
    "hint_level_2": "Indice (niveau 2) : Pièce clé — {piece} en {square}.",
    "hint_level_2_ar": "تلميح (مستوى 2): القطعة المهمة — {piece} في {square}.",
    "hint_level_3": "Indice (niveau 3) : Premier coup suggéré — {direction}.",
    "hint_level_3_ar": "تلميح (مستوى 3): الدقة الأولى تقترح — {direction}.",
    "solution_reveal": "Solution du puzzle {puzzle_id} : {solution}",
    "solution_reveal_ar": "حل اللغز {puzzle_id}: {solution}",
}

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


def difficulty_to_sunfish_depth(difficulty: int) -> int:
    """Map difficulty 1-20 to Sunfish search depth (1-5)."""
    difficulty = max(1, min(20, difficulty))
    if difficulty <= 8:
        return 2
    elif difficulty <= 14:
        return 3
    elif difficulty <= 18:
        return 4
    else:
        return 5


def _board_to_svg_base64(board: chess.Board, lastmove: Optional[chess.Move] = None, size: int = 480) -> str:
    """Render a chess.Board as an SVG encoded in base64."""
    svg_data = str(chess.svg.board(board, size=size, lastmove=lastmove, colors=BOARD_COLORS))
    svg_data = svg_data.replace(
        'xmlns:xlink="http://www.w3.org/1999/xlink" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"',
        'xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"',
    )
    b64 = base64.b64encode(svg_data.encode("utf-8")).decode("utf-8")
    return b64


def _board_to_html_response(
    board: chess.Board,
    lastmove: Optional[chess.Move] = None,
    size: int = 480,
    message: str = "",
) -> HTMLResponse:
    """Render a chess board as an HTMLResponse for Rich UI embedding in OpenWebUI."""
    svg_data = str(chess.svg.board(board, size=size, lastmove=lastmove, colors=BOARD_COLORS))
    svg_data = svg_data.replace(
        'xmlns:xlink="http://www.w3.org/1999/xlink" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"',
        'xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"',
    )
    html = (
        '<!DOCTYPE html>\n'
        '<html lang="fr">\n'
        '<head>\n'
        '<meta charset="UTF-8">\n'
        '<style>\n'
            'body{margin:0;padding:20px;text-align:center;font-family:system-ui,'
            '-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:#f3f4f6;min-height:550px;}\n'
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
            'requestAnimationFrame(function(){'
            'const h=Math.max('
            '550,'
            'document.documentElement.scrollHeight,'
            'document.documentElement.offsetHeight,'
            'document.body.scrollHeight,'
            'document.body.offsetHeight'
            ');'
            'window.parent.postMessage({type:"iframe:height",height:h},"*");'
            '});}\n'
            'window.addEventListener("load",function(){'
            'reportHeight();'
            'setTimeout(reportHeight,100);'
            'setTimeout(reportHeight,500);'
            '});\n'
            'new ResizeObserver(function(){reportHeight();}).observe(document.documentElement);\n'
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

    def _search(self, fen: str):
        """Run sunfish Searcher with iterative deepening. Returns (best_move, score)."""
        pos = self._board_to_sunfish(fen)
        searcher = Searcher()
        best_move = None
        best_score = 0
        for depth, gamma, score, move in searcher.search([pos]):
            if move is not None:
                best_move = move
                best_score = score
            if depth >= self.limit:
                break
        if best_move is None:
            # fallback: pick first legal move
            moves = list(pos.gen_moves())
            if not moves:
                raise RuntimeError("Sunfish could not find a move (no legal moves)")
            best_move = moves[0]
            best_score = 0
        turn = fen.split()[1] if len(fen.split()) > 1 else "w"
        i, j = best_move.i, best_move.j
        if turn == "b":
            i, j = 119 - i, 119 - j
        uci = _render_square(i) + _render_square(j) + best_move.prom.lower()
        return chess.Move.from_uci(uci), best_score

    def play(self, fen: str) -> str:
        move, _ = self._search(fen)
        return move.uci()

    def analyse(self, fen: str) -> dict:
        move, score = self._search(fen)
        return {"score": score, "pv": [move.uci()]}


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

    def _init_sunfish(self, difficulty: int = 10):
        try:
            depth = difficulty_to_sunfish_depth(difficulty)
            self._sunfish = SunfishAdapterWrapper(limit=depth)
            logger.info("Sunfish fallback engine loaded (depth=%d).", depth)
        except Exception as e:
            logger.error("Failed to load Sunfish fallback: %s", e)
            raise RuntimeError("No chess engine available (Stockfish unreachable, Sunfish failed).") from e

    async def _ensure_engine(self, difficulty: int = 10) -> bool:
        if self._use_tcp:
            return True
        if self._sunfish is not None:
            return False
        async with self._lock:
            if self._use_tcp or self._sunfish is not None:
                return self._use_tcp
            if await self._connect():
                return True
            self._init_sunfish(difficulty)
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
        if await self._ensure_engine(difficulty):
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

    # -- Puzzle helpers -------------------------------------------------------

    @staticmethod
    def _get_puzzles_by_mate(mate_in: int) -> list:
        """Return all puzzle IDs matching a given mate_in value."""
        return [pid for pid, p in PUZZLE_LIBRARY.items() if p["mate_in"] == mate_in]

    @staticmethod
    def _difficulty_to_stars(rating: int) -> int:
        """Map puzzle rating to 1-5 star difficulty."""
        if rating < 800:
            return 1
        elif rating < 1100:
            return 2
        elif rating < 1500:
            return 3
        elif rating < 1900:
            return 4
        else:
            return 5

    def _random_puzzle(self, mate_in: int) -> tuple:
        """Select a random puzzle of given mate-in depth. Returns (puzzle_id, puzzle_data)."""
        matching = self._get_puzzles_by_mate(mate_in)
        if not matching:
            raise ValueError(f"Aucun puzzle mat en {mate_in} trouvé.")
        pid = random.choice(matching)
        return pid, PUZZLE_LIBRARY[pid]

    # -- Puzzle analysis helpers (engine-based hints) ------------------------

    def _best_move_from_fen(self, fen: str) -> str:
        """Get the engine's best move for a given FEN. Returns UCI string."""
        result = self._run_sync(self._analyze_position_async(fen, depth=self.valves.max_analysis_depth))
        return result[1]["best_move_uci"]

    def _eval_from_fen(self, fen: str) -> str:
        """Get the engine evaluation for a given FEN."""
        result = self._run_sync(self._analyze_position_async(fen, depth=self.valves.max_analysis_depth))
        return result[1]["evaluation"]

    def _mate_theme_description(self, puzzle_fen: str, mate_in: int) -> str:
        """Return a descriptive theme hint based on position analysis."""
        try:
            board = chess.Board(puzzle_fen)
        except Exception:
            return "forçage de mat"

        # Check for common mate patterns
        major_pieces = board.pieces(chess.QUEEN, board.turn) | board.pieces(chess.ROOK, board.turn)
        bishops = board.pieces(chess.BISHOP, board.turn)
        knights = board.pieces(chess.KNIGHT, board.turn)

        if major_pieces and bishops:
            return "attaque combinée (dame/tour + fou)"
        elif len(knights) == 1 and bool(bishops):
            return "attaque fou/cavalier"
        elif board.king(board.turn) and chess.square_distance(
            board.king(board.turn),
            board.king(not board.turn),
        ) < 3:
            return "rois proches, finale tactique"

        return "forçage de mat"

    def _key_piece_info(self, puzzle_fen: str, user_moves: list) -> str:
        """Identify the key piece for the first move."""
        try:
            board = chess.Board(puzzle_fen)
        except Exception:
            return "???"

        if not user_moves:
            return "???"

        first_move = user_moves[0]
        try:
            move = chess.Move.from_uci(first_move)
        except Exception:
            return "pièce clé"

        # Find piece on source square
        piece = board.piece_at(move.from_square)
        if piece:
            piece_names = {"K": "Roi", "Q": "Dame", "R": "Tour", "B": "Fou", "N": "Cavalier", "P": "Pion"}
            piece_name = piece_names.get(piece.symbol().upper(), "Pièce")
            square_name = chess.square_name(move.from_square)
            return f"{piece_name} en {square_name}"

        return "pièce clé"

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

    # -- Puzzle tools --------------------------------------------------------

    def start_chess_puzzle(self, mate_in: int = 2, difficulty: int = 1):
        """Start a mate puzzle. mate_in: 1, 2, or 3. difficulty: 1-5 (filtering level)."""
        if mate_in not in (1, 2, 3):
            mate_in = 2

        matching = [
            pid for pid, p in PUZZLE_LIBRARY.items()
            if p["mate_in"] == mate_in and self._difficulty_to_stars(p["rating"]) >= difficulty
        ]
        if not matching:
            # Fallback: ignore difficulty filter
            matching = self._get_puzzles_by_mate(mate_in)

        pid = random.choice(matching)
        puzzle = PUZZLE_LIBRARY[pid]

        stars = self._difficulty_to_stars(puzzle["rating"])
        msg_fr = PUZZLE_MESSAGES["puzzle_start"].format(
            puzzle_id=pid, mate_in=puzzle["mate_in"], difficulty=stars,
        )
        msg_ar = PUZZLE_MESSAGES["puzzle_ar"].format(
            puzzle_id=pid, mate_in=puzzle["mate_in"], difficulty=stars,
        )

        board = chess.Board(puzzle["puzzle_fen"])
        html = _board_to_html_response(
            board,
            size=self.valves.board_size,
            message=f"{msg_fr}\n{msg_ar}",
        )

        context = {
            "puzzle_id": pid,
            "fen": puzzle["puzzle_fen"],
            "mate_in": puzzle["mate_in"],
            "difficulty": stars,
            "rating": puzzle["rating"],
            "message": msg_fr,
            "message_ar": msg_ar,
        }
        return html, context

    def try_puzzle_solution(self, fen: str, moves: str, puzzle_id: str):
        """Validate a puzzle solution. Provide all your moves space-separated in UCI (e.g. 'e2e4 e7e5')."""
        if puzzle_id not in PUZZLE_LIBRARY:
            msg = f"Puzzle {puzzle_id} introuvable."
            board = chess.Board(fen) if fen else chess.Board()
            html = _board_to_html_response(board, size=self.valves.board_size, message=msg)
            return html, {"error": True, "message": msg}

        puzzle = PUZZLE_LIBRARY[puzzle_id]
        user_moves_list = moves.strip().split()
        expected_user = puzzle["user_moves"]
        expected_opp = puzzle["opp_moves"]

        # Interleave: user_move_1, opp_response_1, user_move_2, opp_response_2, ...
        solution_sequence = []
        for i, um in enumerate(expected_user):
            solution_sequence.append(um)
            if i < len(expected_opp):
                solution_sequence.append(expected_opp[i])

        total_expected = len(expected_user)

        # Validate move count
        if len(user_moves_list) > total_expected:
            msg = PUZZLE_MESSAGES["extra_moves"].format(
                expected=total_expected, received=len(user_moves_list),
            )
            msg_ar = PUZZLE_MESSAGES["extra_moves_ar"].format(
                expected=total_expected, received=len(user_moves_list),
            )
            board = chess.Board(fen)
            html = _board_to_html_response(board, size=self.valves.board_size, message=f"{msg}\n{msg_ar}")
            return html, {"error": True, "fen": fen, "message": msg, "message_ar": msg_ar}

        if len(user_moves_list) < total_expected:
            msg = PUZZLE_MESSAGES["few_moves"].format(
                expected=total_expected, received=len(user_moves_list),
            )
            msg_ar = PUZZLE_MESSAGES["few_moves_ar"].format(
                expected=total_expected, received=len(user_moves_list),
            )
            board = chess.Board(fen)
            html = _board_to_html_response(board, size=self.valves.board_size, message=f"{msg}\n{msg_ar}")
            return html, {"error": True, "fen": fen, "message": msg, "message_ar": msg_ar}

        # Validate each user move (step 1, 3, 5, ... in solution_sequence)
        try:
            board = chess.Board(fen)
        except Exception:
            msg = "FEN invalide."
            board = chess.Board()
            html = _board_to_html_response(board, size=self.valves.board_size, message=msg)
            return html, {"error": True, "message": msg}

        correct_count = 0
        step = 1
        for i, um in enumerate(user_moves_list):
            expected = solution_sequence[i * 2]  # User moves are at even indices of solution_sequence

            try:
                move_obj = chess.Move.from_uci(um)
            except Exception:
                msg = PUZZLE_MESSAGES["wrong_move"].format(
                    move=um, step=step, expected=expected,
                )
                msg_ar = PUZZLE_MESSAGES["wrong_move_ar"].format(
                    move=um, step=step, expected=expected,
                )
                html = _board_to_html_response(board, size=self.valves.board_size, message=f"{msg}\n{msg_ar}")
                return html, {"error": True, "fen": board.fen(), "message": msg, "message_ar": msg_ar}

            if um != expected:
                msg = PUZZLE_MESSAGES["wrong_move"].format(
                    move=um, step=step, expected=expected,
                )
                msg_ar = PUZZLE_MESSAGES["wrong_move_ar"].format(
                    move=um, step=step, expected=expected,
                )
                html = _board_to_html_response(board, size=self.valves.board_size, message=f"{msg}\n{msg_ar}")
                return html, {"error": True, "fen": board.fen(), "message": msg, "message_ar": msg_ar}

            # Push user's move (legal check)
            if move_obj not in board.legal_moves:
                msg = f"Coup illégal : {um}. Coups légaux: {', '.join(m.uci() for m in board.legal_moves)}"
                html = _board_to_html_response(board, size=self.valves.board_size, message=msg)
                return html, {"error": True, "fen": board.fen(), "message": msg}

            board.push(move_obj)
            correct_count += 1
            step += 1

            # Push opponent's forced response if any
            if i < len(expected_opp):
                opp_move = chess.Move.from_uci(expected_opp[i])
                if opp_move in board.legal_moves:
                    board.push(opp_move)

        # All correct
        msg = PUZZLE_MESSAGES["correct_full"].format(
            puzzle_id=puzzle_id, mate_in=puzzle["mate_in"],
        )
        msg_ar = PUZZLE_MESSAGES["correct_full_ar"].format(
            puzzle_id=puzzle_id, mate_in=puzzle["mate_in"],
        )
        html = _board_to_html_response(board, size=self.valves.board_size, message=f"{msg}\n{msg_ar}")
        context = {
            "puzzle_id": puzzle_id,
            "solved": True,
            "fen": board.fen(),
            "message": msg,
            "message_ar": msg_ar,
        }
        return html, context

    def get_puzzle_hint(self, fen: str, puzzle_id: str, hint_level: int = 1):
        """Get progressive hint for a puzzle. Level 1=eval+theme, 2=key piece, 3=best move direction."""
        if puzzle_id not in PUZZLE_LIBRARY:
            msg = f"Puzzle {puzzle_id} introuvable."
            board = chess.Board(fen) if fen else chess.Board()
            html = _board_to_html_response(board, size=self.valves.board_size, message=msg)
            return html, {"error": True, "message": msg}

        puzzle = PUZZLE_LIBRARY[puzzle_id]

        if hint_level == 1:
            try:
                eval_str = self._eval_from_fen(fen)
            except Exception:
                eval_str = "mat forcé"
            theme = self._mate_theme_description(fen, puzzle["mate_in"])
            msg = PUZZLE_MESSAGES["hint_level_1"].format(eval=eval_str, theme=theme)
            msg_ar = PUZZLE_MESSAGES["hint_level_1_ar"].format(eval=eval_str, theme=theme)
            context = {"hint_level": 1, "evaluation": eval_str, "theme": theme}

        elif hint_level == 2:
            piece_info = self._key_piece_info(fen, puzzle["user_moves"])
            msg = PUZZLE_MESSAGES["hint_level_2"].format(piece=piece_info, square="")
            msg_ar = PUZZLE_MESSAGES["hint_level_2_ar"].format(piece=piece_info, square="")
            context = {"hint_level": 2, "key_piece": piece_info}

            # Fix double-space when square is embedded in _key_piece_info
            msg = msg.replace("en .", "").replace("في .", "")
        else:
            # Level 3: engine-based best move
            try:
                best_move = self._best_move_from_fen(fen)
                move_obj = chess.Move.from_uci(best_move)
                board = chess.Board(fen)
                direction = board.san(move_obj)
            except Exception:
                direction = "pièce clé"

            msg = PUZZLE_MESSAGES["hint_level_3"].format(direction=direction)
            msg_ar = PUZZLE_MESSAGES["hint_level_3_ar"].format(direction=direction)
            context = {"hint_level": 3, "direction": direction}

        board = chess.Board(fen)
        html = _board_to_html_response(board, size=self.valves.board_size, message=f"{msg}\n{msg_ar}")
        context.update({"puzzle_id": puzzle_id, "fen": fen, "message": msg, "message_ar": msg_ar})
        return html, context

    def reveal_puzzle_solution(self, puzzle_id: str):
        """Reveal the full solution (all moves) for a puzzle."""
        if puzzle_id not in PUZZLE_LIBRARY:
            msg = f"Puzzle {puzzle_id} introuvable."
            board = chess.Board()
            html = _board_to_html_response(board, size=self.valves.board_size, message=msg)
            return html, {"error": True, "message": msg}

        puzzle = PUZZLE_LIBRARY[puzzle_id]
        solution = " ".join(puzzle["user_moves"])

        msg = PUZZLE_MESSAGES["solution_reveal"].format(
            puzzle_id=puzzle_id, solution=solution,
        )
        msg_ar = PUZZLE_MESSAGES["solution_reveal_ar"].format(
            puzzle_id=puzzle_id, solution=solution,
        )

        board = chess.Board(puzzle["puzzle_fen"])
        html = _board_to_html_response(board, size=self.valves.board_size, message=f"{msg}\n{msg_ar}")
        context = {
            "puzzle_id": puzzle_id,
            "solution": solution,
            "fen": puzzle["puzzle_fen"],
            "message": msg,
            "message_ar": msg_ar,
        }
        return html, context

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
