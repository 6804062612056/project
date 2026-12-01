"""Unit tests for the Thai Checkers rules. Run with: python -m unittest discover -s tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from game_logic import (  # noqa: E402
    BLACK,
    WHITE,
    Game,
    Move,
    Piece,
    apply_move,
    generate_moves,
    initial_board,
    is_dark,
)


def make_board(*pieces):
    """Build a board from (row, col, color) or (row, col, color, king) tuples."""
    board = {}
    for spec in pieces:
        row, col, color = spec[0], spec[1], spec[2]
        king = spec[3] if len(spec) > 3 else False
        board[(row, col)] = Piece(color, king)
    return board


def ends(moves):
    return {m.end for m in moves}


class SetupTests(unittest.TestCase):
    def test_eight_pieces_per_side(self):
        board = initial_board()
        whites = [p for p in board.values() if p.color == WHITE]
        blacks = [p for p in board.values() if p.color == BLACK]
        self.assertEqual(len(whites), 8)
        self.assertEqual(len(blacks), 8)

    def test_pieces_only_on_dark_squares(self):
        for pos in initial_board():
            self.assertTrue(is_dark(pos), pos)

    def test_white_bottom_black_top(self):
        board = initial_board()
        for (row, _), piece in board.items():
            if piece.color == WHITE:
                self.assertGreaterEqual(row, 6)
            else:
                self.assertLessEqual(row, 1)

    def test_game_starts_with_white_and_no_winner(self):
        game = Game()
        self.assertEqual(game.turn, WHITE)
        self.assertIsNone(game.winner)
        self.assertEqual(game.piece_counts(), {WHITE: 8, BLACK: 8})


class ManMovementTests(unittest.TestCase):
    def test_white_man_moves_one_diagonal_forward_only(self):
        board = make_board((4, 3, WHITE))
        moves = generate_moves(board, WHITE)
        self.assertEqual(ends(moves), {(3, 2), (3, 4)})
        self.assertTrue(all(len(m.path) == 2 for m in moves))

    def test_black_man_moves_down_the_board(self):
        board = make_board((3, 4, BLACK))
        self.assertEqual(ends(generate_moves(board, BLACK)), {(4, 3), (4, 5)})

    def test_man_cannot_move_backward(self):
        board = make_board((3, 4, WHITE))
        self.assertNotIn((4, 3), ends(generate_moves(board, WHITE)))
        self.assertNotIn((4, 5), ends(generate_moves(board, WHITE)))

    def test_man_blocked_by_own_piece(self):
        board = make_board((4, 3, WHITE), (3, 2, WHITE))
        moves = [m for m in generate_moves(board, WHITE) if m.start == (4, 3)]
        self.assertEqual(ends(moves), {(3, 4)})

    def test_man_at_edge_has_one_move(self):
        board = make_board((4, 7, WHITE))
        self.assertEqual(ends(generate_moves(board, WHITE)), {(3, 6)})


class MandatoryCaptureTests(unittest.TestCase):
    def test_capture_is_forced_over_simple_move(self):
        board = make_board((5, 2, WHITE), (4, 3, BLACK))
        moves = generate_moves(board, WHITE)
        self.assertTrue(all(m.is_capture for m in moves))
        self.assertEqual(ends(moves), {(3, 4)})

    def test_simple_moves_when_no_capture(self):
        board = make_board((5, 2, WHITE), (0, 7, BLACK))
        self.assertEqual(ends(generate_moves(board, WHITE)), {(4, 1), (4, 3)})

    def test_capture_blocked_when_landing_occupied(self):
        board = make_board((5, 2, WHITE), (4, 3, BLACK), (3, 4, BLACK))
        moves = generate_moves(board, WHITE)
        self.assertFalse(any(m.is_capture for m in moves))
        self.assertEqual(ends(moves), {(4, 1)})

    def test_man_cannot_capture_backward(self):
        board = make_board((3, 4, WHITE), (4, 3, BLACK))
        moves = generate_moves(board, WHITE)
        self.assertFalse(any(m.is_capture for m in moves))
        self.assertEqual(ends(moves), {(2, 3), (2, 5)})

    def test_mandatory_applies_to_every_piece(self):
        # Only the piece at (5,2) can capture; the piece at (6,7) must still capture.
        board = make_board((5, 2, WHITE), (4, 3, BLACK), (6, 7, WHITE))
        moves = generate_moves(board, WHITE)
        self.assertTrue(all(m.is_capture for m in moves))
        self.assertEqual({m.start for m in moves}, {(5, 2)})

    def test_game_reports_mandatory_capture(self):
        game = Game(board=make_board((5, 2, WHITE), (4, 3, BLACK)), turn=WHITE)
        self.assertTrue(game.mandatory_capture())
        self.assertEqual(game.capturing_pieces(), {(5, 2)})


class MultiJumpTests(unittest.TestCase):
    def setUp(self):
        # White at (6,1) jumps (5,2) to (4,3), then jumps (3,4) to (2,5).
        self.board = make_board((6, 1, WHITE), (5, 2, BLACK), (3, 4, BLACK))

    def test_double_jump_is_one_move(self):
        moves = generate_moves(self.board, WHITE)
        self.assertEqual(len(moves), 1)
        move = moves[0]
        self.assertEqual(move.path, ((6, 1), (4, 3), (2, 5)))
        self.assertEqual(move.captures, ((5, 2), (3, 4)))

    def test_chain_must_be_completed(self):
        # Stopping at (4,3) after the first jump is not a legal move.
        self.assertNotIn((4, 3), ends(generate_moves(self.board, WHITE)))

    def test_captured_pieces_removed_on_apply(self):
        move = generate_moves(self.board, WHITE)[0]
        new_board = apply_move(self.board, move)
        self.assertEqual(new_board, {(2, 5): Piece(WHITE)})

    def test_branching_chains_give_separate_moves(self):
        board = make_board((6, 3, WHITE), (5, 2, BLACK), (5, 4, BLACK),
                           (3, 2, BLACK), (3, 6, BLACK))
        moves = generate_moves(board, WHITE)
        found = {(m.end, m.captures) for m in moves}
        self.assertEqual(found, {((2, 3), ((5, 2), (3, 2))),
                                 ((2, 7), ((5, 4), (3, 6)))})


class PromotionTests(unittest.TestCase):
    def test_simple_move_onto_back_rank_promotes(self):
        board = make_board((1, 2, WHITE))
        moves = generate_moves(board, WHITE)
        self.assertEqual(ends(moves), {(0, 1), (0, 3)})
        self.assertTrue(all(m.promotes for m in moves))

    def test_capture_ending_on_back_rank_promotes(self):
        board = make_board((2, 1, WHITE), (1, 2, BLACK))
        moves = generate_moves(board, WHITE)
        self.assertEqual(len(moves), 1)
        self.assertTrue(moves[0].promotes)
        new_board = apply_move(board, moves[0])
        self.assertTrue(new_board[(0, 3)].king)

    def test_black_promotes_on_bottom_rank(self):
        board = make_board((5, 2, BLACK), (6, 3, WHITE))
        moves = generate_moves(board, BLACK)
        self.assertEqual(len(moves), 1)
        self.assertEqual(moves[0].end, (7, 4))
        self.assertTrue(moves[0].promotes)

    def test_middle_of_board_does_not_promote(self):
        board = make_board((3, 2, WHITE))
        self.assertFalse(any(m.promotes for m in generate_moves(board, WHITE)))

    def test_king_stays_king_without_promotion_flag(self):
        board = make_board((0, 3, WHITE, True))
        moves = generate_moves(board, WHITE)
        self.assertFalse(any(m.promotes for m in moves))
        new_board = apply_move(board, moves[0])
        self.assertTrue(new_board[moves[0].end].king)


class FlyingKingTests(unittest.TestCase):
    def test_king_slides_any_distance_in_all_four_directions(self):
        board = make_board((4, 3, WHITE, True))
        expected = {(3, 2), (2, 1), (1, 0),
                    (3, 4), (2, 5), (1, 6), (0, 7),
                    (5, 2), (6, 1), (7, 0),
                    (5, 4), (6, 5), (7, 6)}
        self.assertEqual(ends(generate_moves(board, WHITE)), expected)

    def test_king_slide_stops_at_blocker(self):
        board = make_board((4, 3, WHITE, True), (2, 1, WHITE))
        dests = {m.end for m in generate_moves(board, WHITE) if m.start == (4, 3)}
        self.assertIn((3, 2), dests)
        self.assertNotIn((2, 1), dests)
        self.assertNotIn((1, 0), dests)

    def test_king_captures_from_distance_with_multiple_landings(self):
        board = make_board((7, 0, WHITE, True), (4, 3, BLACK))
        moves = generate_moves(board, WHITE)
        self.assertEqual(ends(moves), {(3, 4), (2, 5), (1, 6), (0, 7)})
        self.assertTrue(all(m.captures == ((4, 3),) for m in moves))

    def test_king_landing_stops_at_next_blocker(self):
        board = make_board((7, 0, WHITE, True), (4, 3, BLACK), (2, 5, WHITE))
        moves = generate_moves(board, WHITE)
        self.assertEqual(ends(moves), {(3, 4)})

    def test_king_cannot_jump_two_pieces_in_a_row(self):
        board = make_board((7, 0, WHITE, True), (4, 3, BLACK), (3, 4, BLACK))
        moves = generate_moves(board, WHITE)
        self.assertFalse(any(m.is_capture for m in moves))
        self.assertEqual({m.end for m in moves if m.start == (7, 0)}, {(6, 1), (5, 2)})

    def test_king_cannot_jump_own_piece(self):
        board = make_board((7, 0, WHITE, True), (4, 3, WHITE))
        moves = generate_moves(board, WHITE)
        self.assertFalse(any(m.is_capture for m in moves))

    def test_king_captures_backward(self):
        board = make_board((3, 4, WHITE, True), (5, 2, BLACK))
        moves = generate_moves(board, WHITE)
        self.assertEqual(ends(moves), {(6, 1), (7, 0)})
        self.assertTrue(all(m.is_capture for m in moves))

    def test_king_multi_jump(self):
        # Jump (4,3) landing on (2,5), then jump (1,4) landing on (0,3).
        board = make_board((7, 0, WHITE, True), (4, 3, BLACK), (1, 4, BLACK))
        moves = generate_moves(board, WHITE)
        chain = [m for m in moves if m.end == (0, 3)]
        self.assertEqual(len(chain), 1)
        self.assertEqual(chain[0].captures, ((4, 3), (1, 4)))
        self.assertNotIn((2, 5), ends(moves))  # cannot stop mid-chain


class GameFlowTests(unittest.TestCase):
    def test_turns_alternate(self):
        game = Game()
        move = game.legal_moves[0]
        game.make_move(move)
        self.assertEqual(game.turn, BLACK)

    def test_illegal_move_rejected(self):
        game = Game()
        bogus = Move((5, 0), ((5, 0), (4, 1)), ())
        with self.assertRaises(ValueError):
            game.make_move(bogus)

    def test_try_move_returns_none_for_non_destination(self):
        game = Game()
        self.assertIsNone(game.try_move((6, 1), (6, 3)))
        self.assertEqual(game.turn, WHITE)

    def test_win_by_capturing_last_piece(self):
        game = Game(board=make_board((5, 2, WHITE), (4, 3, BLACK)), turn=WHITE)
        game.try_move((5, 2), (3, 4))
        self.assertEqual(game.winner, WHITE)
        self.assertEqual(game.piece_counts()[BLACK], 0)

    def test_win_when_opponent_has_no_legal_moves(self):
        # Black man on the bottom rank cannot move at all.
        game = Game(board=make_board((3, 4, WHITE), (7, 0, BLACK)), turn=WHITE)
        game.try_move((3, 4), (2, 3))
        self.assertEqual(game.winner, WHITE)
        self.assertIn("no legal moves", game.end_reason)

    def test_no_moves_after_game_over(self):
        game = Game(board=make_board((5, 2, WHITE), (4, 3, BLACK)), turn=WHITE)
        game.try_move((5, 2), (3, 4))
        with self.assertRaises(ValueError):
            game.make_move(Move((3, 4), ((3, 4), (2, 3)), ()))

    def test_side_to_move_without_pieces_loses(self):
        game = Game(board=make_board((7, 0, BLACK)), turn=WHITE)
        self.assertEqual(game.winner, BLACK)
        self.assertIn("no pieces", game.end_reason)


if __name__ == "__main__":
    unittest.main()
