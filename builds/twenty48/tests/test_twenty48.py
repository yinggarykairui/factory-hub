#!/usr/bin/env python3
"""Tests for twenty48.  Runs under both ``python3 -m unittest`` and ``pytest``.

The pure core (slide_merge / move / spawn / can_move) carries most of the
weight; the parser, the colour ladder, seed reproducibility and the batch
loop's garbage tolerance round it out.
"""

import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import twenty48 as t  # noqa: E402


class SlideMerge(unittest.TestCase):
    def test_canonical_cases(self):
        self.assertEqual(t.slide_merge([2, 2, 2, 2]), ([4, 4, 0, 0], 8))
        self.assertEqual(t.slide_merge([2, 2, 4]), ([4, 4, 0], 4))
        self.assertEqual(t.slide_merge([0, 2, 0, 2]), ([4, 0, 0, 0], 4))
        self.assertEqual(t.slide_merge([4, 0, 0, 0]), ([4, 0, 0, 0], 0))

    def test_single_merge_per_tile(self):
        # The leftmost pair merges; the survivor does NOT merge again this move.
        self.assertEqual(t.slide_merge([4, 4, 8]), ([8, 8, 0], 8))
        self.assertEqual(t.slide_merge([2, 2, 2]), ([4, 2, 0], 4))

    def test_no_merge(self):
        self.assertEqual(t.slide_merge([2, 4, 8, 16]), ([2, 4, 8, 16], 0))

    def test_empty_and_length_preserved(self):
        self.assertEqual(t.slide_merge([0, 0, 0]), ([0, 0, 0], 0))
        for line in ([2, 0, 2], [8, 8, 8, 8, 2], [0]):
            out, _ = t.slide_merge(line)
            self.assertEqual(len(out), len(line))

    def test_gained_equals_values_formed(self):
        out, gained = t.slide_merge([2, 2, 4, 4])
        self.assertEqual(out, [4, 8, 0, 0])
        self.assertEqual(gained, 12)


class Move(unittest.TestCase):
    def setUp(self):
        self.board = [
            [2, 2, 0, 0],
            [0, 0, 0, 0],
            [4, 0, 4, 0],
            [0, 0, 0, 0],
        ]

    def test_left(self):
        new, gained, changed = t.move(self.board, "left")
        self.assertEqual(new[0], [4, 0, 0, 0])
        self.assertEqual(new[2], [8, 0, 0, 0])
        self.assertEqual(gained, 12)
        self.assertTrue(changed)

    def test_right(self):
        new, gained, changed = t.move(self.board, "right")
        self.assertEqual(new[0], [0, 0, 0, 4])
        self.assertEqual(new[2], [0, 0, 0, 8])
        self.assertTrue(changed)

    def test_up_down_via_transpose(self):
        col = [[2], [2], [0], [0]]
        up, g_up, _ = t.move(col, "up")
        self.assertEqual(up, [[4], [0], [0], [0]])
        self.assertEqual(g_up, 4)
        down, _, _ = t.move(col, "down")
        self.assertEqual(down, [[0], [0], [0], [4]])

    def test_changed_false_when_nothing_moves(self):
        packed = [[2, 4, 2, 4], [4, 2, 4, 2], [2, 4, 2, 4], [4, 2, 4, 2]]
        _, _, changed = t.move(packed, "left")
        self.assertFalse(changed)

    def test_input_board_not_mutated(self):
        before = [row[:] for row in self.board]
        t.move(self.board, "left")
        self.assertEqual(self.board, before)


class SpawnAndMoves(unittest.TestCase):
    def test_spawn_into_empty_only_and_valid_value(self):
        board = [[2, 2], [2, 0]]
        rng = __import__("random").Random(1)
        self.assertTrue(t.spawn(board, rng))
        self.assertIn(board[1][1], (2, 4))  # only the one empty cell could fill
        self.assertEqual([board[0][0], board[0][1], board[1][0]], [2, 2, 2])

    def test_spawn_full_board_is_false(self):
        board = [[2, 4], [8, 16]]
        rng = __import__("random").Random(1)
        self.assertFalse(t.spawn(board, rng))
        self.assertEqual(board, [[2, 4], [8, 16]])

    def test_can_move(self):
        self.assertTrue(t.can_move([[2, 0], [0, 0]]))        # empty cell
        self.assertTrue(t.can_move([[2, 2], [4, 8]]))        # equal neighbours
        self.assertFalse(t.can_move([[2, 4], [4, 2]]))       # locked


class Seeding(unittest.TestCase):
    def test_same_seed_same_moves_is_identical(self):
        moves = ["up", "left", "down", "right", "up", "up", "left"]
        a = t.Game(4, "share-me")
        b = t.Game(4, "share-me")
        for m in moves:
            a.play(m)
            b.play(m)
        self.assertEqual(a.board, b.board)
        self.assertEqual(a.score, b.score)
        self.assertEqual(a.moves, b.moves)

    def test_different_seed_usually_differs(self):
        a = t.Game(4, "seed-A")
        b = t.Game(4, "seed-B")
        # Two fresh boards with different seeds: overwhelmingly not identical.
        self.assertNotEqual(a.board, b.board)

    def test_initial_board_has_two_tiles(self):
        g = t.Game(4, "x")
        filled = [v for row in g.board for v in row if v]
        self.assertEqual(len(filled), 2)
        self.assertTrue(all(v in (2, 4) for v in filled))

    def test_non_changing_move_does_not_spawn_or_count(self):
        g = t.Game(4, "y")
        # Force a board where "left" changes nothing.
        g.board = [[2, 4, 2, 4], [4, 2, 4, 2], [2, 4, 2, 4], [4, 2, 4, 2]]
        before = [row[:] for row in g.board]
        self.assertFalse(g.play("left"))
        self.assertEqual(g.board, before)
        self.assertEqual(g.moves, 0)

    def test_win_flag_sets_at_2048(self):
        g = t.Game(4, "z")
        g.board = [[1024, 1024, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
        self.assertFalse(g.won)
        g.play("left")
        self.assertTrue(g.won)


class Parser(unittest.TestCase):
    def test_defaults(self):
        opts = t.parse_args([])
        self.assertEqual(opts["size"], 4)
        self.assertIsNone(opts["seed"])
        self.assertIsNone(opts["color"])
        self.assertFalse(opts["batch"])

    def test_size_and_seed_both_forms(self):
        self.assertEqual(t.parse_args(["--size", "6"])["size"], 6)
        self.assertEqual(t.parse_args(["--size=6"])["size"], 6)
        self.assertEqual(t.parse_args(["--seed", "abc"])["seed"], "abc")
        self.assertEqual(t.parse_args(["--seed=abc"])["seed"], "abc")

    def test_color_tristate(self):
        self.assertTrue(t.parse_args(["--color"])["color"])
        self.assertFalse(t.parse_args(["--no-color"])["color"])

    def test_help_and_version_shortcircuit(self):
        self.assertEqual(t.parse_args(["--help"])["_exit"][1], t.EXIT_OK)
        self.assertEqual(t.parse_args(["--version"])["_exit"][1], t.EXIT_OK)

    def test_help_body_mentions_every_flag(self):
        for flag in ("--size", "--seed", "--batch", "--color", "--no-color",
                     "--ascii", "--version", "--help"):
            self.assertIn(flag, t.HELP)
        # Key bindings documented.
        for key in ("w/a/s/d", "h/j/k/l", "arrow"):
            self.assertIn(key, t.HELP)

    def test_bad_size_raises(self):
        for bad in (["--size", "1"], ["--size", "13"], ["--size", "x"]):
            with self.assertRaises(t.UsageError):
                t.parse_args(bad)

    def test_unknown_and_stray_positional(self):
        with self.assertRaises(t.UsageError):
            t.parse_args(["--bogus"])
        with self.assertRaises(t.UsageError):
            t.parse_args(["stray"])
        with self.assertRaises(t.UsageError):
            t.parse_args(["--", "after-dashes"])

    def test_flag_with_unexpected_value(self):
        for bad in (["--batch=1"], ["--color=1"], ["--ascii=x"]):
            with self.assertRaises(t.UsageError):
                t.parse_args(bad)

    def test_missing_value(self):
        with self.assertRaises(t.UsageError):
            t.parse_args(["--size"])


class KeyBindings(unittest.TestCase):
    """The two play modes must agree on every single-letter key, or a game
    recorded one way and replayed the other diverges (critic blocker #1)."""

    def test_batch_letters_match_interactive(self):
        for key, direction in t._KEY_MOVES.items():
            self.assertEqual(
                t.parse_batch_token(key), direction,
                "batch %r should move %s, like interactive" % (key, direction),
            )

    def test_d_and_l_are_right_not_down_left(self):
        self.assertEqual(t.parse_batch_token("d"), "right")
        self.assertEqual(t.parse_batch_token("l"), "right")

    def test_word_forms(self):
        for word in ("up", "down", "left", "right"):
            self.assertEqual(t.parse_batch_token(word), word)
            self.assertEqual(t.parse_batch_token(word.upper()), word)

    def test_commands_are_not_moves(self):
        for cmd in ("r", "n", "q"):
            self.assertIsNone(t.parse_batch_token(cmd))


class ColorLadder(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in
                       ("NO_COLOR", "FORCE_COLOR", "CLICOLOR_FORCE", "TERM")}
        for k in self._saved:
            os.environ.pop(k, None)

    def tearDown(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    class _Stream:
        def __init__(self, tty):
            self._tty = tty

        def isatty(self):
            return self._tty

    def test_explicit_flags_win(self):
        os.environ["NO_COLOR"] = "1"
        self.assertTrue(t.want_color(True, self._Stream(False)))   # --color beats NO_COLOR
        os.environ.pop("NO_COLOR")
        os.environ["FORCE_COLOR"] = "1"
        self.assertFalse(t.want_color(False, self._Stream(True)))  # --no-color beats FORCE

    def test_env_order(self):
        os.environ["NO_COLOR"] = "0"      # non-empty counts, even "0"
        self.assertFalse(t.want_color(None, self._Stream(True)))
        os.environ.pop("NO_COLOR")
        os.environ["FORCE_COLOR"] = "x"
        self.assertTrue(t.want_color(None, self._Stream(False)))
        os.environ.pop("FORCE_COLOR")
        os.environ["TERM"] = "dumb"
        self.assertFalse(t.want_color(None, self._Stream(True)))

    def test_tty_default(self):
        self.assertTrue(t.want_color(None, self._Stream(True)))
        self.assertFalse(t.want_color(None, self._Stream(False)))

    def test_empty_env_counts_as_unset(self):
        os.environ["NO_COLOR"] = ""
        self.assertTrue(t.want_color(None, self._Stream(True)))


class Rendering(unittest.TestCase):
    def test_plain_frame_has_board_and_status(self):
        g = t.Game(4, "r")
        frame = t.render(g, color=False, ascii_only=True, status=t.status_line(g))
        self.assertIn("twenty48", frame)
        self.assertIn("seed r", frame)
        self.assertIn("score 0", frame)
        self.assertIn("+", frame)  # ascii border

    def test_color_frame_has_ansi(self):
        g = t.Game(4, "r")
        frame = t.render(g, color=True, ascii_only=False, status=t.status_line(g))
        self.assertIn("\x1b[38;2;", frame)
        self.assertIn("\x1b[0m", frame)

    def test_every_size_renders(self):
        for n in range(t.MIN_SIZE, t.MAX_SIZE + 1):
            g = t.Game(n, "size-%d" % n)
            frame = t.render(g, color=False, ascii_only=False, status=t.status_line(g))
            # One top rule + n body rows + (n-1) separators + bottom rule present.
            self.assertTrue(frame.count("\n") > n)


class BatchLoop(unittest.TestCase):
    def _run(self, text, extra=None):
        argv_opts = dict(size=4, seed="batch", color=False, ascii_only=True)
        out = io.StringIO()
        err = io.StringIO()
        real_out, real_err = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = out, err
        try:
            code = t.run_batch(stream=io.StringIO(text), **argv_opts)
        finally:
            sys.stdout, sys.stderr = real_out, real_err
        return code, out.getvalue(), err.getvalue()

    def test_plays_and_exits_clean(self):
        code, out, err = self._run("a\nd\ns\nw\nq\n")
        self.assertEqual(code, t.EXIT_OK)
        self.assertIn("twenty48", out)

    def test_garbage_never_crashes(self):
        junk = "\n".join([
            "", "   ", "bogus", "wwww", "123", "\x00\x01", "../../etc", "-9",
            "left left", "UP", "Down", "q",
        ])
        code, out, err = self._run(junk)
        self.assertEqual(code, t.EXIT_OK)
        self.assertIn("is not a move", err)
        # "UP"/"Down" ARE moves (case-insensitive), so at least one frame beyond
        # the initial render was printed.
        self.assertGreater(out.count("twenty48"), 1)

    def test_eof_exits_clean(self):
        code, out, err = self._run("a\nd")  # no trailing q, stream ends
        self.assertEqual(code, t.EXIT_OK)

    def test_flood_does_not_crash(self):
        code, out, err = self._run("\n".join(["a", "d", "w", "s"] * 250))
        self.assertEqual(code, t.EXIT_OK)

    def test_restart_and_new(self):
        code, out, err = self._run("a\nr\nn\nq\n")
        self.assertEqual(code, t.EXIT_OK)


class EndToEnd(unittest.TestCase):
    def test_main_version(self):
        out = io.StringIO()
        real = sys.stdout
        sys.stdout = out
        try:
            code = t.main(["--version"])
        finally:
            sys.stdout = real
        self.assertEqual(code, t.EXIT_OK)
        self.assertIn(t.VERSION, out.getvalue())

    def test_main_usage_error(self):
        err = io.StringIO()
        real = sys.stderr
        sys.stderr = err
        try:
            code = t.main(["--nope"])
        finally:
            sys.stderr = real
        self.assertEqual(code, t.EXIT_USAGE)


if __name__ == "__main__":
    unittest.main()
