#!/usr/bin/env python3
"""twenty48 — a terminal 2048.

Slide and merge a grid with the arrow keys (or wasd / hjkl): matching tiles
fuse into their double, a new 2 or 4 appears after any move that changed the
board, and you keep going for the highest tile you can reach.

The tile spawns are driven by a *seeded* RNG. ``--seed`` defaults to today's
local date, so a given day is the same game for everyone who plays it; pass any
seed to replay or hand someone an identical game. Same seed + same moves means
a byte-for-byte identical game.

Standard library only, no build step. Interactive single-key play when stdin is
a real terminal; otherwise (a pipe, or ``--batch``) it reads one move per line
and re-renders, so the whole game is scriptable and the core is a pure,
seed-reproducible function.
"""

from __future__ import annotations

import datetime
import os
import random
import sys
from typing import List, Optional, Tuple

VERSION = "1.0.0"
PROG = "twenty48"

Board = List[List[int]]

MIN_SIZE = 2
MAX_SIZE = 12
WIN_TILE = 2048

# Exit codes (documented in --help and the README).
EXIT_OK = 0
EXIT_USAGE = 2
EXIT_SIGINT = 130


# --------------------------------------------------------------------------- #
# Pure core: slide / merge / move / spawn.  No I/O, no globals, fully testable.
# --------------------------------------------------------------------------- #

def slide_merge(line: List[int]) -> Tuple[List[int], int]:
    """Collapse one row to the LEFT with 2048 single-merge semantics.

    Non-zero tiles slide together; each tile may take part in at most one merge
    per move, resolved left to right; the result is left-packed and zero-padded
    to the original length.  Returns ``(new_line, gained)`` where ``gained`` is
    the sum of the values *formed* by merges (the score delta).

    ``[2, 2, 2, 2] -> ([4, 4, 0, 0], 8)``,
    ``[2, 2, 4]    -> ([4, 4, 0], 4)``,
    ``[0, 2, 0, 2] -> ([4, 0, 0, 0], 4)``,
    ``[4, 0, 0, 0] -> ([4, 0, 0, 0], 0)``.
    """
    tiles = [v for v in line if v != 0]
    out: List[int] = []
    gained = 0
    i = 0
    while i < len(tiles):
        if i + 1 < len(tiles) and tiles[i] == tiles[i + 1]:
            fused = tiles[i] * 2
            out.append(fused)
            gained += fused
            i += 2
        else:
            out.append(tiles[i])
            i += 1
    out.extend([0] * (len(line) - len(out)))
    return out, gained


def _transpose(board: Board) -> Board:
    return [list(col) for col in zip(*board)]


def move(board: Board, direction: str) -> Tuple[Board, int, bool]:
    """Apply one move to a copy of ``board``.

    ``direction`` is one of ``"left"``, ``"right"``, ``"up"``, ``"down"``.
    Returns ``(new_board, gained, changed)``.  ``changed`` is ``True`` iff at
    least one tile moved or merged — i.e. the new board differs from the old.
    The input board is never mutated.
    """
    if direction == "left":
        rows = [slide_merge(row) for row in board]
        new = [r for r, _ in rows]
        gained = sum(g for _, g in rows)
    elif direction == "right":
        rows = [slide_merge(row[::-1]) for row in board]
        new = [r[::-1] for r, _ in rows]
        gained = sum(g for _, g in rows)
    elif direction == "up":
        t = _transpose(board)
        rows = [slide_merge(row) for row in t]
        new = _transpose([r for r, _ in rows])
        gained = sum(g for _, g in rows)
    elif direction == "down":
        t = _transpose(board)
        rows = [slide_merge(row[::-1]) for row in t]
        new = _transpose([r[::-1] for r, _ in rows])
        gained = sum(g for _, g in rows)
    else:  # pragma: no cover - guarded by the caller's parser
        raise ValueError("direction must be left/right/up/down, not %r" % (direction,))
    return new, gained, new != board


def empty_cells(board: Board) -> List[Tuple[int, int]]:
    """Row-major list of empty (row, col) coordinates — a *fixed* order, so the
    seeded spawn is reproducible."""
    return [
        (r, c)
        for r, row in enumerate(board)
        for c, v in enumerate(row)
        if v == 0
    ]


def spawn(board: Board, rng: random.Random) -> bool:
    """Place a new tile (2 with p=0.9, else 4) into a seeded-random empty cell.

    Mutates ``board`` in place.  Returns ``False`` (placing nothing) when the
    board is full.  The empty cell is chosen from :func:`empty_cells`'s fixed
    order, so a given RNG stream always lands tiles the same way.
    """
    cells = empty_cells(board)
    if not cells:
        return False
    r, c = cells[rng.randrange(len(cells))]
    board[r][c] = 4 if rng.random() < 0.1 else 2
    return True


def can_move(board: Board) -> bool:
    """True while any legal move remains: an empty cell, or two equal
    orthogonally-adjacent tiles."""
    n = len(board)
    for r in range(n):
        for c in range(n):
            v = board[r][c]
            if v == 0:
                return True
            if c + 1 < n and board[r][c + 1] == v:
                return True
            if r + 1 < n and board[r + 1][c] == v:
                return True
    return False


def max_tile(board: Board) -> int:
    return max((v for row in board for v in row), default=0)


# --------------------------------------------------------------------------- #
# Game state
# --------------------------------------------------------------------------- #

class Game:
    """A seeded 2048 game.  All randomness flows through ``self.rng`` so a
    (seed, move-sequence) pair reproduces the game exactly."""

    def __init__(self, size: int, seed: str):
        self.size = size
        self.seed = seed
        self.rng = random.Random(seed)
        self.board: Board = [[0] * size for _ in range(size)]
        self.score = 0
        self.moves = 0
        self.won = False  # set once 2048 is reached; play continues
        spawn(self.board, self.rng)
        spawn(self.board, self.rng)

    def play(self, direction: str) -> bool:
        """Apply a move; spawn a tile if the board changed.  Returns ``changed``."""
        new, gained, changed = move(self.board, direction)
        if changed:
            self.board = new
            self.score += gained
            self.moves += 1
            spawn(self.board, self.rng)
            if not self.won and max_tile(self.board) >= WIN_TILE:
                self.won = True
        return changed

    @property
    def over(self) -> bool:
        return not can_move(self.board)


# --------------------------------------------------------------------------- #
# Colour decision (identical ladder to git-mood, the house default)
# --------------------------------------------------------------------------- #

def _nonempty(name: str) -> bool:
    return bool(os.environ.get(name))


def want_color(force: Optional[bool], stream) -> bool:
    """Decide colour by the first rule that applies.

    ``force`` is ``True`` for ``--color``, ``False`` for ``--no-color``,
    ``None`` when neither was given — explicit flags beat the environment.
    """
    if force is not None:
        return force
    if _nonempty("NO_COLOR"):
        return False
    if _nonempty("FORCE_COLOR"):
        return True
    if _nonempty("CLICOLOR_FORCE"):
        return True
    if os.environ.get("TERM") == "dumb":
        return False
    try:
        if not stream.isatty():
            return False
    except (AttributeError, ValueError):
        return False
    return True


# A muted ramp: empty, then warm low tiles cooling into blue-greys as they climb.
_TILE_BG = {
    0: (36, 34, 40),
    2: (74, 70, 66),
    4: (92, 84, 70),
    8: (150, 104, 58),
    16: (168, 98, 52),
    32: (176, 82, 56),
    64: (176, 64, 60),
    128: (158, 140, 70),
    256: (158, 146, 58),
    512: (150, 150, 54),
    1024: (120, 150, 86),
    2048: (84, 150, 120),
}
_TILE_BG_HIGH = (70, 120, 150)   # 4096 and above
_EMPTY_FG = (90, 86, 94)
_DARK_FG = (32, 30, 36)
_LIGHT_FG = (240, 238, 234)


def _bg_for(value: int) -> Tuple[int, int, int]:
    return _TILE_BG.get(value, _TILE_BG_HIGH)


def _fg_for(value: int) -> Tuple[int, int, int]:
    # Low tiles sit on light-ish fill -> dark text; everything else -> light text.
    return _DARK_FG if value in (2, 4) else _LIGHT_FG


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #

def _cell_width(board: Board) -> int:
    widest = max(len(str(max_tile(board))), 4)
    return widest + 2  # one space of padding each side, minimum 6


def render(game: Game, color: bool, ascii_only: bool, status: str) -> str:
    """Return the full frame for ``game`` as a string (no trailing newline)."""
    n = game.size
    w = _cell_width(game.board)

    if ascii_only:
        tl = tr = bl = br = "+"
        hbar, vbar = "-", "|"
        tjoin = bjoin = cross = ljoin = rjoin = "+"
    else:
        tl, tr, bl, br = "╭", "╮", "╰", "╯"
        hbar, vbar = "─", "│"
        tjoin, bjoin, cross, ljoin, rjoin = "┬", "┴", "┼", "├", "┤"

    seg = hbar * w

    def _rule(left: str, mid: str, right: str) -> str:
        return left + mid.join(seg for _ in range(n)) + right

    top = _rule(tl, tjoin, tr)
    middle = _rule(ljoin, cross, rjoin)
    bottom = _rule(bl, bjoin, br)

    lines: List[str] = []
    title = "%s  ·  seed %s" % (PROG, game.seed)
    lines.append(title)
    lines.append("")
    lines.append(top)
    for r in range(n):
        cells = []
        for c in range(n):
            v = game.board[r][c]
            text = "" if v == 0 else str(v)
            text = text.center(w)
            if color:
                if v == 0:
                    dot = "·".center(w)
                    cells.append(_paint(dot, _bg_for(0), _EMPTY_FG))
                else:
                    cells.append(_paint(text, _bg_for(v), _fg_for(v)))
            else:
                cells.append(text if v else ("·".center(w)))
        lines.append(vbar + vbar.join(cells) + vbar)
        if r != n - 1:
            lines.append(middle)
    lines.append(bottom)
    lines.append("")
    lines.append(
        "score %d   best %d   moves %d" % (game.score, max_tile(game.board), game.moves)
    )
    lines.append(status)
    return "\n".join(lines)


def _paint(text: str, bg: Tuple[int, int, int], fg: Tuple[int, int, int]) -> str:
    br, bgc, bb = bg
    fr, fg_, fb = fg
    return "\x1b[38;2;%d;%d;%d;48;2;%d;%d;%dm%s\x1b[0m" % (fr, fg_, fb, br, bgc, bb, text)


def status_line(game: Game) -> str:
    if game.over:
        return "game over — no moves left.  r restart · n new game · q quit"
    if game.won:
        return "2048 reached — keep going.  r restart · n new game · q quit"
    return "arrows / wasd / hjkl to move · r restart · n new game · q quit"


# --------------------------------------------------------------------------- #
# Input parsing (moves)
# --------------------------------------------------------------------------- #

# Batch move words: the SAME single-letter keys as interactive (_KEY_MOVES),
# plus the full direction words.  The letters must agree across the two modes
# so a game is driven identically whether played live or piped (w/a/s/d and vim
# h/j/k/l: d and l are RIGHT, never down/left).  'r'/'n'/'q' stay commands and
# are handled by the batch loop before this map is consulted.
_BATCH_MOVES = {
    "up": "up", "w": "up", "k": "up",
    "down": "down", "s": "down", "j": "down",
    "left": "left", "a": "left", "h": "left",
    "right": "right", "d": "right", "l": "right",
}


def parse_batch_token(token: str) -> Optional[str]:
    """Map a batch-mode line to a direction, or ``None`` if it is not a move.

    ``w/a/s/d``, vim ``h/j/k/l``, and the full words ``up``/``down``/``left``/
    ``right`` all work, with the single letters meaning exactly what they mean
    in interactive play (``d`` and ``l`` are RIGHT).  ``r``/``n``/``q`` are
    commands, not moves, and are consumed by the loop before this is called.
    """
    return _BATCH_MOVES.get(token.strip().lower())


# --------------------------------------------------------------------------- #
# Interactive (raw tty) loop
# --------------------------------------------------------------------------- #

# Single letter keys -> direction (wasd and vim hjkl).  Arrow-key escape
# sequences are resolved directly in the reader below.  'r'/'n'/'q' are
# commands, so they are deliberately absent here.
_KEY_MOVES = {
    "w": "up", "k": "up",
    "s": "down", "j": "down",
    "a": "left", "h": "left",
    "d": "right", "l": "right",
}


def _read_key(fd: int) -> Optional[str]:
    """Read one logical key from ``fd`` in raw mode.

    Returns a direction (``"up"`` …), a command (``"quit"``, ``"restart"``,
    ``"new"``), or ``None`` for anything else.  Recognises arrow-key escape
    sequences.  Returns ``"quit"`` on EOF.
    """
    ch = os.read(fd, 1)
    if not ch:
        return "quit"
    b = ch.decode("latin-1")
    if b == "\x1b":  # escape — maybe an arrow sequence
        seq = os.read(fd, 2).decode("latin-1")
        return {"[A": "up", "[B": "down", "[C": "right", "[D": "left"}.get(seq)
    if b in ("\x03",):  # Ctrl-C
        raise KeyboardInterrupt
    low = b.lower()
    if low in _KEY_MOVES:
        return _KEY_MOVES[low]
    if low == "q":
        return "quit"
    if low == "r":
        return "restart"
    if low == "n":
        return "new"
    return None


def _draw(frame: str) -> None:
    sys.stdout.write("\x1b[2J\x1b[H" + frame + "\n")
    sys.stdout.flush()


def run_interactive(size: int, seed: str, color: bool, ascii_only: bool) -> int:
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    game = Game(size, seed)
    base_seed = seed
    try:
        tty.setcbreak(fd)
        _draw(render(game, color, ascii_only, status_line(game)))
        while True:
            key = _read_key(fd)
            if key == "quit":
                break
            if key == "restart":
                game = Game(size, base_seed)
            elif key == "new":
                base_seed = _fresh_seed()
                game = Game(size, base_seed)
            elif key in ("up", "down", "left", "right"):
                game.play(key)
            else:
                continue
            _draw(render(game, color, ascii_only, status_line(game)))
    except KeyboardInterrupt:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        return EXIT_SIGINT
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    sys.stdout.write("\n")
    return EXIT_OK


# --------------------------------------------------------------------------- #
# Batch (scriptable, headless) loop
# --------------------------------------------------------------------------- #

def run_batch(size: int, seed: str, color: bool, ascii_only: bool, stream=None) -> int:
    """Read one move per line from ``stream`` (default stdin), re-rendering after
    each.  Never crashes on bad input: an unrecognised line prints a one-line
    hint and play continues; ``q``/``quit`` or EOF exits cleanly."""
    inp = stream if stream is not None else sys.stdin
    game = Game(size, seed)
    base_seed = seed
    print(render(game, color, ascii_only, status_line(game)))
    for raw in inp:
        token = raw.strip()
        low = token.lower()
        if low in ("q", "quit", "exit"):
            break
        if low in ("", ):
            continue
        if low in ("r", "restart"):
            game = Game(size, base_seed)
            print(render(game, color, ascii_only, status_line(game)))
            continue
        if low in ("n", "new"):
            base_seed = _fresh_seed()
            game = Game(size, base_seed)
            print(render(game, color, ascii_only, status_line(game)))
            continue
        direction = parse_batch_token(token)
        if direction is None:
            sys.stderr.write(
                "? %r is not a move — try up/down/left/right, wasd, hjkl, or q to quit\n"
                % (token[:40],)
            )
            continue
        game.play(direction)
        print(render(game, color, ascii_only, status_line(game)))
    return EXIT_OK


def _fresh_seed() -> str:
    return "%08x" % random.randrange(1 << 32)


# --------------------------------------------------------------------------- #
# Argument parsing and entry point
# --------------------------------------------------------------------------- #

HELP = """\
{prog} {version} — a terminal 2048.

Usage:
  {prog} [options]

Slide and merge the grid; matching tiles fuse into their double.  A new 2 or 4
appears after any move that changes the board.  Reach 2048 and keep going.

Moves (the same keys in both modes — d and l are right):
  interactive (a real terminal)   arrow keys, or w/a/s/d, or h/j/k/l
  scriptable (a pipe, or --batch) one move per line: w/a/s/d, h/j/k/l, or the
                                  words up / down / left / right
  r  restart this seed      n  new game (fresh seed)      q  quit

Options:
  --size N        board side, {min}-{max} (default 4)
  --seed S        seed the tile spawns (default: today's date, YYYY-MM-DD) so a
                  day is the same game for everyone; same seed + same moves is a
                  byte-identical game.  --seed=S also works.
  --batch         force line-at-a-time scriptable mode even on a terminal
  --color         force ANSI colour on
  --no-color      force colour off
  --ascii         plain ASCII borders (no box-drawing characters)
  --version, -V   print the version and exit
  --help, -h      show this help and exit

Colour, when neither --color nor --no-color is given, follows the first of:
  NO_COLOR non-empty -> off; FORCE_COLOR / CLICOLOR_FORCE non-empty -> on;
  TERM=dumb -> off; stdout not a terminal -> off; otherwise on.

Exit codes: 0 normal/quit; {usage} usage error; {sigint} on Ctrl-C.
""".format(
    prog=PROG, version=VERSION, min=MIN_SIZE, max=MAX_SIZE,
    usage=EXIT_USAGE, sigint=EXIT_SIGINT,
)


class UsageError(Exception):
    pass


def parse_args(argv: List[str]) -> dict:
    """Parse ``argv`` (without the program name).  Raises :class:`UsageError`
    with a message on any bad input.  Returns a dict of options, or sets the
    special key ``_exit`` when --help/--version short-circuit."""
    opts = {
        "size": 4,
        "seed": None,
        "batch": False,
        "color": None,   # tri-state: None/True/False
        "ascii": False,
    }
    i = 0
    while i < len(argv):
        arg = argv[i]
        name, eq, inline = arg.partition("=")
        has_inline = bool(eq)

        def take_value() -> str:
            nonlocal i
            if has_inline:
                return inline
            i += 1
            if i >= len(argv):
                raise UsageError("%s needs a value" % name)
            return argv[i]

        if name in ("--help", "-h"):
            return {"_exit": (HELP, EXIT_OK)}
        elif name in ("--version", "-V"):
            return {"_exit": ("%s %s\n" % (PROG, VERSION), EXIT_OK)}
        elif name == "--size":
            value = take_value()
            try:
                n = int(value)
            except ValueError:
                raise UsageError("--size wants an integer, not %r" % value)
            if not (MIN_SIZE <= n <= MAX_SIZE):
                raise UsageError(
                    "--size must be %d-%d, not %d" % (MIN_SIZE, MAX_SIZE, n)
                )
            opts["size"] = n
        elif name == "--seed":
            opts["seed"] = take_value()
        elif name == "--batch":
            if has_inline:
                raise UsageError("--batch takes no value")
            opts["batch"] = True
        elif name == "--color":
            if has_inline:
                raise UsageError("--color takes no value")
            opts["color"] = True
        elif name == "--no-color":
            if has_inline:
                raise UsageError("--no-color takes no value")
            opts["color"] = False
        elif name == "--ascii":
            if has_inline:
                raise UsageError("--ascii takes no value")
            opts["ascii"] = True
        elif arg == "--":
            # No positional arguments are expected; anything after -- is an error.
            rest = argv[i + 1:]
            if rest:
                raise UsageError("unexpected argument: %r" % rest[0])
            break
        elif arg.startswith("-") and arg != "-":
            raise UsageError("unknown option: %r" % arg)
        else:
            raise UsageError("unexpected argument: %r" % arg)
        i += 1
    return opts


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        opts = parse_args(argv)
    except UsageError as exc:
        sys.stderr.write("%s: %s\n" % (PROG, exc))
        sys.stderr.write("try '%s --help'\n" % PROG)
        return EXIT_USAGE

    if "_exit" in opts:
        text, code = opts["_exit"]
        sys.stdout.write(text)
        return code

    seed = opts["seed"]
    if seed is None:
        seed = datetime.date.today().isoformat()

    color = want_color(opts["color"], sys.stdout)
    ascii_only = opts["ascii"]
    size = opts["size"]

    interactive = (not opts["batch"]) and _stdin_is_tty()
    try:
        if interactive:
            return run_interactive(size, seed, color, ascii_only)
        return run_batch(size, seed, color, ascii_only)
    except KeyboardInterrupt:
        sys.stderr.write("\n")
        return EXIT_SIGINT


def _stdin_is_tty() -> bool:
    try:
        return sys.stdin.isatty()
    except (AttributeError, ValueError):
        return False


if __name__ == "__main__":
    sys.exit(main())
