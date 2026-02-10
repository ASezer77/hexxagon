"""Hexxagon game logic — direct port from hexxagon.cs"""

import json

BOARD_SIZE = 58
MAX_COORD = 4

PLAYER1 = 1
PLAYER2 = 2
EMPTY = 0

HEX_DIRECTIONS = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]

# 58 cell coordinates (q, r) — from m_CellCoordinates in hexxagon.cs
CELL_COORDINATES = [
    (0, 4), (-1, 4), (1, 3), (-2, 4), (0, 3),
    (2, 2), (-3, 4), (-1, 3), (1, 2), (3, 1),
    (-4, 4), (-2, 3), (0, 2), (2, 1), (4, 0),
    (-3, 3), (-1, 2), (1, 1), (3, 0), (-4, 3),
    (-2, 2), (0, 1), (2, 0), (4, -1), (-3, 2),
    (3, -1), (-4, 2), (-2, 1), (0, 0), (2, -1),
    (4, -2), (-3, 1), (-1, 0), (1, -1), (3, -2),
    (-4, 1), (-2, 0), (2, -2), (4, -3), (-3, 0),
    (-1, -1), (1, -2), (3, -3), (-4, 0), (-2, -1),
    (0, -2), (2, -3), (4, -4), (-3, -1), (-1, -2),
    (1, -3), (3, -4), (-2, -2), (0, -3), (2, -4),
    (-1, -3), (1, -4), (0, -4),
]

INIT_P1 = [(0, 4), (-4, 0), (4, -4)]
INIT_P2 = [(0, -4), (-4, 4), (4, 0)]


def hash_encode(q: int, r: int) -> int:
    return (q + MAX_COORD) + 10 * (r + MAX_COORD)


def hex_distance(q1: int, r1: int, q2: int, r2: int) -> int:
    return (abs(q1 - q2) + abs(r1 - r2) + abs(q1 + r1 - q2 - r2)) // 2


def get_neighbours(q: int, r: int, radius: int) -> list[int]:
    if radius <= 0:
        return []
    neighbours = []
    cq = q + HEX_DIRECTIONS[4][0] * radius
    cr = r + HEX_DIRECTIONS[4][1] * radius
    for i in range(6):
        for _ in range(radius):
            if abs(cq) <= MAX_COORD and abs(cr) <= MAX_COORD:
                neighbours.append(hash_encode(cq, cr))
            cq += HEX_DIRECTIONS[i][0]
            cr += HEX_DIRECTIONS[i][1]
    return neighbours


class HexCell:
    __slots__ = ("q", "r", "h", "value")

    def __init__(self, q: int, r: int, value: int = EMPTY):
        self.q = q
        self.r = r
        self.h = hash_encode(q, r)
        self.value = value


class HexBoard:
    def __init__(self):
        self.cells: list[HexCell] = []
        self.hashes: dict[int, int] = {}
        self.scores: dict[int, int] = {PLAYER1: 0, PLAYER2: 0}

        for i, (q, r) in enumerate(CELL_COORDINATES):
            cell = HexCell(q, r, EMPTY)
            self.cells.append(cell)
            self.hashes[cell.h] = i

    def initialize(self):
        for cell in self.cells:
            cell.value = EMPTY
        for q, r in INIT_P1:
            self.cells[self.hashes[hash_encode(q, r)]].value = PLAYER1
        for q, r in INIT_P2:
            self.cells[self.hashes[hash_encode(q, r)]].value = PLAYER2
        self.scores = {PLAYER1: 3, PLAYER2: 3}

    def clone(self) -> "HexBoard":
        b = HexBoard()
        for i in range(BOARD_SIZE):
            b.cells[i].value = self.cells[i].value
        b.scores = dict(self.scores)
        return b

    def get_state(self) -> list[int]:
        return [c.value for c in self.cells]

    def set_state(self, state: list[int]):
        for i, v in enumerate(state):
            self.cells[i].value = v
        self._recount_scores()

    def legal_moves(self, player: int) -> list[tuple[str, int, int]]:
        moves = []
        for i, cell in enumerate(self.cells):
            if cell.value != player:
                continue
            for h in get_neighbours(cell.q, cell.r, 1):
                if h in self.hashes:
                    j = self.hashes[h]
                    if self.cells[j].value == EMPTY:
                        moves.append(("m", i, j))
            for h in get_neighbours(cell.q, cell.r, 2):
                if h in self.hashes:
                    j = self.hashes[h]
                    if self.cells[j].value == EMPTY:
                        moves.append(("j", i, j))
        return moves

    def is_move_legal(self, i_from: int, i_to: int, move_type: str) -> bool:
        if not (0 <= i_from < BOARD_SIZE and 0 <= i_to < BOARD_SIZE):
            return False
        if move_type not in ("m", "j"):
            return False
        src = self.cells[i_from]
        dst = self.cells[i_to]
        if src.value == EMPTY or dst.value != EMPTY:
            return False
        d = hex_distance(src.q, src.r, dst.q, dst.r)
        if move_type == "m" and d != 1:
            return False
        if move_type == "j" and d != 2:
            return False
        return True

    def execute_move(self, i_from: int, i_to: int, move_type: str) -> list[int]:
        if not self.is_move_legal(i_from, i_to, move_type):
            return []
        mover = self.cells[i_from].value
        self.cells[i_to].value = mover
        if move_type == "j":
            self.cells[i_from].value = EMPTY
        captured = []
        dst = self.cells[i_to]
        for h in get_neighbours(dst.q, dst.r, 1):
            if h in self.hashes:
                idx = self.hashes[h]
                v = self.cells[idx].value
                if v != EMPTY and v != mover:
                    self.cells[idx].value = mover
                    captured.append(idx)
        self._recount_scores()
        return captured

    def _recount_scores(self):
        s1 = s2 = 0
        for cell in self.cells:
            if cell.value == PLAYER1:
                s1 += 1
            elif cell.value == PLAYER2:
                s2 += 1
        self.scores[PLAYER1] = s1
        self.scores[PLAYER2] = s2

    def find_winner(self, current_mover: int) -> int | None:
        empty = sum(1 for c in self.cells if c.value == EMPTY)
        p1 = self.scores[PLAYER1]
        p2 = self.scores[PLAYER2]
        if p1 == 0:
            return PLAYER2
        if p2 == 0:
            return PLAYER1
        moves = self.legal_moves(current_mover)
        if len(moves) == 0:
            if current_mover == PLAYER1:
                p2 += empty
            else:
                p1 += empty
            empty = 0
        if empty == 0:
            if p1 > p2:
                return PLAYER1
            elif p2 > p1:
                return PLAYER2
            else:
                return 0
        return None

    def opponent(self, player: int) -> int:
        return PLAYER2 if player == PLAYER1 else PLAYER1

    def to_dict(self) -> dict:
        return {"cells": [c.value for c in self.cells]}

    def from_dict(self, data: dict):
        for i, v in enumerate(data["cells"]):
            self.cells[i].value = v
        self._recount_scores()
