"""Pure game logic for Thai Checkers (Mak-hot).

This module has no pygame imports, so the rules can be tested headlessly.

Coordinates are (row, col) with row 0 at the top of the board.
White starts at the bottom (rows 6-7) and moves toward row 0.
Black starts at the top (rows 0-1) and moves toward row 7.
Pieces only ever stand on dark squares, where (row + col) is odd.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Set, Tuple

BOARD_SIZE = 8
WHITE = "white"
BLACK = "black"

Pos = Tuple[int, int]
DIAGONALS: Tuple[Pos, ...] = ((-1, -1), (-1, 1), (1, -1), (1, 1))


@dataclass(frozen=True)
class Piece:
    color: str
    king: bool = False


Board = Dict[Pos, Piece]


@dataclass(frozen=True)
class Move:
    start: Pos
    path: Tuple[Pos, ...]       # start square followed by every landing square
    captures: Tuple[Pos, ...]   # enemy squares jumped, in jump order
    promotes: bool = False      # True if the piece is crowned when the move ends

    @property
    def end(self) -> Pos:
        return self.path[-1]

    @property
    def is_capture(self) -> bool:
        return bool(self.captures)


def opponent(color: str) -> str:
    return BLACK if color == WHITE else WHITE


def forward_dr(color: str) -> int:
    """Row delta of a man's forward step."""
    return -1 if color == WHITE else 1


def promotion_row(color: str) -> int:
    """Row on which the given color's men are crowned (the opponent's back rank)."""
    return 0 if color == WHITE else BOARD_SIZE - 1


def in_bounds(pos: Pos) -> bool:
    r, c = pos
    return 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE


def is_dark(pos: Pos) -> bool:
    r, c = pos
    return (r + c) % 2 == 1


def initial_board() -> Board:
    board: Board = {}
    for r in range(BOARD_SIZE):
        for c in range(BOARD_SIZE):
            if not is_dark((r, c)):
                continue
            if r < 2:
                board[(r, c)] = Piece(BLACK)
            elif r >= BOARD_SIZE - 2:
                board[(r, c)] = Piece(WHITE)
    return board


# ---------------------------------------------------------------------------
# Move generation
# ---------------------------------------------------------------------------

def _simple_destinations(board: Board, pos: Pos, piece: Piece) -> List[Pos]:
    r, c = pos
    dests: List[Pos] = []
    if piece.king:
        for dr, dc in DIAGONALS:
            rr, cc = r + dr, c + dc
            while in_bounds((rr, cc)) and (rr, cc) not in board:
                dests.append((rr, cc))
                rr += dr
                cc += dc
    else:
        dr = forward_dr(piece.color)
        for dc in (-1, 1):
            dest = (r + dr, c + dc)
            if in_bounds(dest) and dest not in board:
                dests.append(dest)
    return dests


def _jump_options(board: Board, pos: Pos, piece: Piece) -> List[Tuple[Pos, Pos]]:
    """Single jumps available from pos as (landing, jumped_square) pairs."""
    r, c = pos
    options: List[Tuple[Pos, Pos]] = []
    if piece.king:
        # Flying king: slide over empty squares, jump the first enemy piece,
        # and land on any empty square directly beyond it.
        for dr, dc in DIAGONALS:
            rr, cc = r + dr, c + dc
            while in_bounds((rr, cc)) and (rr, cc) not in board:
                rr += dr
                cc += dc
            if not in_bounds((rr, cc)) or board[(rr, cc)].color == piece.color:
                continue
            victim = (rr, cc)
            lr, lc = rr + dr, cc + dc
            while in_bounds((lr, lc)) and (lr, lc) not in board:
                options.append(((lr, lc), victim))
                lr += dr
                lc += dc
    else:
        # Man: jump only diagonally forward, onto the empty square right behind.
        dr = forward_dr(piece.color)
        for dc in (-1, 1):
            victim = (r + dr, c + dc)
            landing = (r + 2 * dr, c + 2 * dc)
            if (in_bounds(landing) and victim in board
                    and board[victim].color != piece.color
                    and landing not in board):
                options.append((landing, victim))
    return options


def _extend_chain(board: Board, pos: Pos, piece: Piece,
                  path: List[Pos], captures: List[Pos],
                  out: List[Tuple[Tuple[Pos, ...], Tuple[Pos, ...]]]) -> None:
    options = _jump_options(board, pos, piece)
    if not options:
        # A chain is complete only when no further jump is possible.
        if captures:
            out.append((tuple(path), tuple(captures)))
        return
    for landing, victim in options:
        # Captured pieces are removed immediately, so they cannot be jumped twice.
        next_board = dict(board)
        del next_board[victim]
        _extend_chain(next_board, landing, piece,
                      path + [landing], captures + [victim], out)


def _capture_chains(board: Board, start: Pos, piece: Piece
                    ) -> List[Tuple[Tuple[Pos, ...], Tuple[Pos, ...]]]:
    chains: List[Tuple[Tuple[Pos, ...], Tuple[Pos, ...]]] = []
    work = dict(board)
    del work[start]  # the moving piece leaves its square
    _extend_chain(work, start, piece, [start], [], chains)
    return chains


def _crowns(piece: Piece, end: Pos, color: str) -> bool:
    return not piece.king and end[0] == promotion_row(color)


def generate_moves(board: Board, color: str) -> List[Move]:
    """All legal moves for color. If any capture exists, only captures are returned."""
    captures: List[Move] = []
    for pos, piece in board.items():
        if piece.color != color:
            continue
        for path, victims in _capture_chains(board, pos, piece):
            captures.append(Move(pos, path, victims,
                                 promotes=_crowns(piece, path[-1], color)))
    if captures:
        return captures

    moves: List[Move] = []
    for pos, piece in board.items():
        if piece.color != color:
            continue
        for dest in _simple_destinations(board, pos, piece):
            moves.append(Move(pos, (pos, dest), (),
                              promotes=_crowns(piece, dest, color)))
    return moves


def apply_move(board: Board, move: Move) -> Board:
    """Return a new board with the move applied. The move must be legal."""
    new = dict(board)
    piece = new.pop(move.start)
    for victim in move.captures:
        del new[victim]
    if move.promotes:
        piece = replace(piece, king=True)
    new[move.end] = piece
    return new


# ---------------------------------------------------------------------------
# Game state
# ---------------------------------------------------------------------------

class Game:
    """Holds the board, whose turn it is, and the winner once the game ends."""

    def __init__(self, board: Optional[Board] = None, turn: str = WHITE):
        self.board: Board = dict(board) if board is not None else initial_board()
        self.turn = turn
        self.winner: Optional[str] = None
        self.end_reason = ""
        self.last_move: Optional[Move] = None
        self._legal: List[Move] = []
        self._refresh()

    @property
    def legal_moves(self) -> List[Move]:
        return list(self._legal)

    def moves_from(self, pos: Pos) -> List[Move]:
        return [m for m in self._legal if m.start == pos]

    def destinations(self, pos: Pos) -> Dict[Pos, Move]:
        """Map each reachable end square to the move to play there.

        If several chains end on the same square, the one capturing the most
        pieces is chosen.
        """
        best: Dict[Pos, Move] = {}
        for move in self.moves_from(pos):
            current = best.get(move.end)
            if current is None or len(move.captures) > len(current.captures):
                best[move.end] = move
        return best

    def mandatory_capture(self) -> bool:
        return any(m.is_capture for m in self._legal)

    def capturing_pieces(self) -> Set[Pos]:
        return {m.start for m in self._legal if m.is_capture}

    def piece_counts(self) -> Dict[str, int]:
        counts = {WHITE: 0, BLACK: 0}
        for piece in self.board.values():
            counts[piece.color] += 1
        return counts

    def make_move(self, move: Move) -> None:
        if self.winner is not None:
            raise ValueError("the game is over")
        if move not in self._legal:
            raise ValueError("illegal move")
        self.board = apply_move(self.board, move)
        self.last_move = move
        self.turn = opponent(self.turn)
        self._refresh()

    def try_move(self, start: Pos, end: Pos) -> Optional[Move]:
        """Play the move from start to end if one exists; return it, else None."""
        move = self.destinations(start).get(end)
        if move is None:
            return None
        self.make_move(move)
        return move

    def _refresh(self) -> None:
        self._legal = generate_moves(self.board, self.turn)
        if not self._legal:
            self.winner = opponent(self.turn)
            has_pieces = any(p.color == self.turn for p in self.board.values())
            self.end_reason = ("The opponent has no pieces left." if not has_pieces
                               else "The opponent has no legal moves.")
