"""Hexxagon AI — heuristic + minimax with alpha-beta pruning"""

import random
from game import HexBoard, EMPTY, PLAYER1, PLAYER2, BOARD_SIZE, get_neighbours, CELL_COORDINATES, MAX_COORD

EASY = 0     # original heuristic only
MEDIUM = 1   # minimax depth 2
HARD = 2     # minimax depth 4

DIFFICULTY_NAMES = {EASY: "Easy", MEDIUM: "Medium", HARD: "Hard"}
DIFFICULTY_DEPTHS = {EASY: 0, MEDIUM: 2, HARD: 4}


def get_move_score(board: HexBoard, move_type: str, i_from: int, i_to: int, mover: int) -> int:
    score = 0
    if move_type == "m":
        score += 1
        dst = board.cells[i_to]
        for h in get_neighbours(dst.q, dst.r, 1):
            if h in board.hashes:
                v = board.cells[board.hashes[h]].value
                if v == mover:
                    score += 1
                elif v != EMPTY:
                    score += 2
    elif move_type == "j":
        src = board.cells[i_from]
        for h in get_neighbours(src.q, src.r, 1):
            if h in board.hashes:
                v = board.cells[board.hashes[h]].value
                if v == mover:
                    score -= 1
                elif v != EMPTY:
                    score -= 1
        dst = board.cells[i_to]
        for h in get_neighbours(dst.q, dst.r, 1):
            if h in board.hashes:
                v = board.cells[board.hashes[h]].value
                if v == mover:
                    score += 1
                elif v != EMPTY:
                    score += 2
    return score


def evaluate(board: HexBoard, ai_player: int) -> float:
    """Static board evaluation: piece difference + positional bonus."""
    opp = board.opponent(ai_player)
    ai_count = board.scores[ai_player]
    opp_count = board.scores[opp]

    if ai_count == 0:
        return -1000.0
    if opp_count == 0:
        return 1000.0

    score = float(ai_count - opp_count) * 10.0

    # Positional: prefer central cells (lower distance to center 0,0)
    for i, cell in enumerate(board.cells):
        if cell.value == ai_player:
            dist = abs(cell.q) + abs(cell.r) + abs(cell.q + cell.r)
            score += (MAX_COORD - dist / 2) * 0.3
        elif cell.value == opp:
            dist = abs(cell.q) + abs(cell.r) + abs(cell.q + cell.r)
            score -= (MAX_COORD - dist / 2) * 0.3

    return score


def minimax(board: HexBoard, depth: int, alpha: float, beta: float,
            maximizing: bool, ai_player: int) -> tuple[float, tuple | None]:
    opp = board.opponent(ai_player)
    current = ai_player if maximizing else opp

    moves = board.legal_moves(current)

    # Terminal or leaf
    winner = board.find_winner(current)
    if winner is not None:
        if winner == ai_player:
            return 1000.0, None
        elif winner == opp:
            return -1000.0, None
        else:
            return 0.0, None

    if depth == 0:
        return evaluate(board, ai_player), None

    if not moves:
        return evaluate(board, ai_player), None

    # Order moves by heuristic for better pruning
    scored = [(get_move_score(board, mt, fr, to, current), (mt, fr, to)) for mt, fr, to in moves]
    scored.sort(key=lambda x: x[0], reverse=maximizing)

    best_move = scored[0][1]

    if maximizing:
        max_eval = -float("inf")
        for _, move in scored:
            clone = board.clone()
            clone.execute_move(move[1], move[2], move[0])
            val, _ = minimax(clone, depth - 1, alpha, beta, False, ai_player)
            if val > max_eval:
                max_eval = val
                best_move = move
            alpha = max(alpha, val)
            if beta <= alpha:
                break
        return max_eval, best_move
    else:
        min_eval = float("inf")
        for _, move in scored:
            clone = board.clone()
            clone.execute_move(move[1], move[2], move[0])
            val, _ = minimax(clone, depth - 1, alpha, beta, True, ai_player)
            if val < min_eval:
                min_eval = val
                best_move = move
            beta = min(beta, val)
            if beta <= alpha:
                break
        return min_eval, best_move


def choose_move(board: HexBoard, player: int, difficulty: int = EASY) -> tuple[str, int, int] | None:
    moves = board.legal_moves(player)
    if not moves:
        return None

    depth = DIFFICULTY_DEPTHS[difficulty]

    if depth == 0:
        # Original heuristic
        scores = [get_move_score(board, mt, fr, to, player) for mt, fr, to in moves]
        max_score = max(scores)
        best = [moves[i] for i, s in enumerate(scores) if s == max_score]
        return random.choice(best)

    _, best = minimax(board, depth, -float("inf"), float("inf"), True, player)
    return best
