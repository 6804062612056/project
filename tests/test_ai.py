"""Tests for the computer opponent. Run with: python -m unittest discover -s tests"""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import ai  # noqa: E402
from game_logic import BLACK, WHITE, Piece, generate_moves, initial_board  # noqa: E402


def make_board(*pieces):
    board = {}
    for spec in pieces:
        row, col, color = spec[0], spec[1], spec[2]
        king = spec[3] if len(spec) > 3 else False
        board[(row, col)] = Piece(color, king)
    return board


class ChooseMoveTests(unittest.TestCase):
    def test_returns_a_legal_move_for_every_difficulty(self):
        board = initial_board()
        legal = generate_moves(board, BLACK)
        for diff in ai.DIFFICULTIES:
            move = ai.choose_move(board, BLACK, diff, random.Random(0))
            self.assertIn(move, legal, diff.name)

    def test_returns_none_without_legal_moves(self):
        board = make_board((7, 0, BLACK))  # a black man on its last row cannot move
        self.assertIsNone(ai.choose_move(board, BLACK, ai.HARD, random.Random(0)))

    def test_does_not_mutate_board(self):
        board = initial_board()
        snapshot = dict(board)
        ai.choose_move(board, BLACK, ai.MEDIUM, random.Random(0))
        self.assertEqual(board, snapshot)

    def test_hard_avoids_walking_into_a_capture(self):
        # Black man at (2,1). Moving to (3,2) lets white jump it; (3,0) is safe.
        board = make_board((2, 1, BLACK), (4, 3, WHITE), (7, 6, WHITE))
        for diff in (ai.MEDIUM, ai.HARD):
            move = ai.choose_move(board, BLACK, diff, random.Random(0))
            self.assertEqual(move.end, (3, 0), diff.name)


class EvaluateTests(unittest.TestCase):
    def test_evaluation_is_antisymmetric_for_mirror_positions(self):
        board = make_board((3, 2, WHITE), (4, 5, BLACK))
        self.assertEqual(ai.evaluate(board, WHITE), -ai.evaluate(board, BLACK))

    def test_king_worth_more_than_man(self):
        man = make_board((4, 3, WHITE))
        king = make_board((4, 3, WHITE, True))
        self.assertGreater(ai.evaluate(king, WHITE), ai.evaluate(man, WHITE))


if __name__ == "__main__":
    unittest.main()
