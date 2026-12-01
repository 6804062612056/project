"""Computer opponent for Thai Checkers (Mak-hot).

Pure logic (no pygame). The bot uses minimax with alpha-beta pruning over the
rules in game_logic.py. Difficulty controls search depth and how often the
bot ignores its evaluation and plays a random legal move.
"""
import random
from dataclasses import dataclass
from typing import Optional

from game_logic import BOARD_SIZE, WHITE, Board, Move, apply_move, generate_moves, opponent

PIECE_VALUE = 100
KING_VALUE = 170
ADVANCE_BONUS = 4        # per row a man has advanced toward promotion
CENTER_BONUS = 5         # for men/kings on the central 4x4 block
WIN_SCORE = 100_000      # a win found sooner (more remaining depth) scores higher
INF = float("inf")


@dataclass(frozen=True)
class Difficulty:
    name: str
    depth: int             # plies searched, including the bot's own move
    random_chance: float   # probability of playing a random legal move instead


EASY = Difficulty("Easy", depth=1, random_chance=0.35)
MEDIUM = Difficulty("Medium", depth=2, random_chance=0.1)
HARD = Difficulty("Hard", depth=3, random_chance=0.05)
DIFFICULTIES = (EASY, MEDIUM, HARD)


def evaluate(board: Board, bot: str) -> int:
    """Material plus advancement, positive when good for bot."""
    score = 0
    for (row, col), piece in board.items():
        sign = 1 if piece.color == bot else -1
        if piece.king:
            value = KING_VALUE
        else:
            progress = (BOARD_SIZE - 1 - row) if piece.color == WHITE else row
            value = PIECE_VALUE + progress * ADVANCE_BONUS
        if 2 <= row <= 5 and 2 <= col <= 5:
            value += CENTER_BONUS
        score += sign * value
    return score


def _search(board: Board, to_move: str, depth: int,
            alpha: float, beta: float, bot: str) -> float:
    moves = generate_moves(board, to_move)
    if not moves:
        # The side to move loses. Sooner losses score lower, sooner wins higher.
        return (-WIN_SCORE - depth) if to_move == bot else (WIN_SCORE + depth)
    if depth == 0:
        return evaluate(board, bot)

    # Captures first improves alpha-beta pruning.
    moves.sort(key=lambda m: -len(m.captures))
    next_player = opponent(to_move)
    if to_move == bot:
        best = -INF
        for move in moves:
            value = _search(apply_move(board, move), next_player, depth - 1, alpha, beta, bot)
            best = max(best, value)
            alpha = max(alpha, best)
            if alpha >= beta:
                break
        return best
    best = INF
    for move in moves:
        value = _search(apply_move(board, move), next_player, depth - 1, alpha, beta, bot)
        best = min(best, value)
        beta = min(beta, best)
        if alpha >= beta:
            break
    return best


def choose_move(board: Board, bot: str, difficulty: Difficulty,
                rng: Optional[random.Random] = None) -> Optional[Move]:
    """Pick a legal move for bot, or None if bot has no legal moves."""
    rng = rng or random.Random()
    moves = generate_moves(board, bot)
    if not moves:
        return None
    if rng.random() < difficulty.random_chance:
        return rng.choice(moves)

    scored = []
    for move in moves:
        value = _search(apply_move(board, move), opponent(bot),
                        difficulty.depth - 1, -INF, INF, bot)
        scored.append((value, move))
    best_value = max(value for value, _ in scored)
    best_moves = [move for value, move in scored if value == best_value]
    return rng.choice(best_moves)  # random tie-break keeps play varied
