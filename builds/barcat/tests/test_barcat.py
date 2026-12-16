"""Unit tests for barcat. Standard library only (unittest).

Run from the repo root:  python3 -m unittest discover -s tests -v
"""
import importlib.util
import os
import unittest

# The program file is named `barcat` (no .py extension); load it as a module.
_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(_HERE, os.pardir, "barcat")
_spec = importlib.util.spec_from_loader(
    "barcat", importlib.machinery.SourceFileLoader("barcat", _SRC)
)
bc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bc)


class FormatNumber(unittest.TestCase):
    def test_small_integers(self):
        self.assertEqual(bc.format_number(0), "0")
        self.assertEqual(bc.format_number(5), "5")
        self.assertEqual(bc.format_number(-5), "-5")
        self.assertEqual(bc.format_number(999), "999")

    def test_thousands_and_up(self):
        self.assertEqual(bc.format_number(1200), "1.2k")
        self.assertEqual(bc.format_number(1000), "1k")
        self.assertEqual(bc.format_number(3_400_000), "3.4M")
        self.assertEqual(bc.format_number(5_000_000_000), "5G")
        self.assertEqual(bc.format_number(-2_500), "-2.5k")

    def test_floats(self):
        self.assertEqual(bc.format_number(3.14159), "3.142")
        self.assertEqual(bc.format_number(0.5), "0.5")
        # a float that is a whole number prints without a point
        self.assertEqual(bc.format_number(4.0), "4")

    def test_nonfinite_defensive(self):
        self.assertEqual(bc.format_number(float("nan")), "nan")
        self.assertEqual(bc.format_number(float("inf")), "inf")
        self.assertEqual(bc.format_number(float("-inf")), "-inf")


class BarCells(unittest.TestCase):
    def test_zero_and_full(self):
        self.assertEqual(bc.bar_cells(0.0, 10), "")
        self.assertEqual(bc.bar_cells(1.0, 10), bc.FULL_BLOCK * 10)

    def test_never_exceeds_width(self):
        # a fraction >1 is clamped; width is the hard cap
        self.assertEqual(bc.display_width(bc.bar_cells(2.0, 6)), 6)
        self.assertEqual(bc.display_width(bc.bar_cells(0.5, 8)), 4)

    def test_fractional_eighths(self):
        # 0.5 of 1 cell == 4 eighths == the mid block glyph
        self.assertEqual(bc.bar_cells(0.5, 1), bc.EIGHTHS[4])
        # 1/8 of one cell == the thinnest glyph
        self.assertEqual(bc.bar_cells(1 / 8, 1), bc.EIGHTHS[1])

    def test_nonzero_floor(self):
        # a tiny-but-nonzero fraction still renders at least one sliver
        self.assertEqual(bc.bar_cells(0.0001, 10), bc.EIGHTHS[1])
        self.assertNotEqual(bc.bar_cells(1e-9, 50), "")


class Sparkline(unittest.TestCase):
    def test_length_matches_input(self):
        self.assertEqual(len(bc.sparkline([1, 2, 3, 4, 5])), 5)

    def test_endpoints_map_to_ramp_ends(self):
        s = bc.sparkline([0, 10])
        self.assertEqual(s[0], bc.SPARK[0])
        self.assertEqual(s[-1], bc.SPARK[-1])

    def test_flat_series_is_mid_ramp(self):
        s = bc.sparkline([7, 7, 7])
        self.assertEqual(set(s), {bc.SPARK[len(bc.SPARK) // 2]})

    def test_empty(self):
        self.assertEqual(bc.sparkline([]), "")


class ParsePairs(unittest.TestCase):
    def test_basic_whitespace(self):
        rows, skipped = bc.parse_pairs(["apples 5\n", "bananas 12\n"])
        self.assertEqual(rows, [("apples", 5.0), ("bananas", 12.0)])
        self.assertEqual(skipped, [])

    def test_label_with_spaces_value_is_last_token(self):
        rows, _ = bc.parse_pairs(["alice smith 1200\n"])
        self.assertEqual(rows, [("alice smith", 1200.0)])

    def test_comma_separated(self):
        rows, _ = bc.parse_pairs(["new york, 8.4\n", "la, 3.9\n"])
        self.assertEqual(rows, [("new york", 8.4), ("la", 3.9)])

    def test_garbage_is_skipped_not_fatal(self):
        rows, skipped = bc.parse_pairs(
            ["good 3\n", "no-value-here\n", "\n", "bad value\n", "inf-row inf\n"]
        )
        self.assertEqual(rows, [("good", 3.0)])
        # blank line ignored silently; the other three are recorded
        self.assertEqual(len(skipped), 3)

    def test_negative_values(self):
        rows, _ = bc.parse_pairs(["a -3\n", "b 5\n"])
        self.assertEqual(rows, [("a", -3.0), ("b", 5.0)])

    def test_control_chars_sanitized(self):
        # a null byte / embedded escape in a label must not reach the terminal
        rows, _ = bc.parse_pairs(["a\x00b 5\n", "x\x1b[31m 3\n"])
        self.assertEqual(rows[0][0], "a?b")
        self.assertNotIn("\x1b", rows[1][0])
        self.assertNotIn("\x00", rows[0][0])

    def test_tab_in_label_becomes_space(self):
        self.assertEqual(bc.sanitize_label("a\tb"), "a b")


class ParseNumbers(unittest.TestCase):
    def test_whitespace_and_commas(self):
        nums, skipped = bc.parse_numbers(["1 2 3\n", "4,5\n"])
        self.assertEqual(nums, [1.0, 2.0, 3.0, 4.0, 5.0])
        self.assertEqual(skipped, [])

    def test_filters_nonnumbers_and_nonfinite(self):
        nums, skipped = bc.parse_numbers(["1 x 2\n", "nan inf 3\n"])
        self.assertEqual(nums, [1.0, 2.0, 3.0])
        self.assertEqual(len(skipped), 3)  # x, nan, inf


class Colorize(unittest.TestCase):
    def test_disabled_is_plain(self):
        self.assertEqual(bc.colorize("hi", 39, False), "hi")

    def test_enabled_wraps_in_escape(self):
        out = bc.colorize("hi", 39, True)
        self.assertTrue(out.startswith("\x1b[38;5;39m"))
        self.assertTrue(out.endswith(bc.RESET))
        self.assertIn("hi", out)


class RenderBars(unittest.TestCase):
    def test_no_escapes_when_color_off(self):
        rows = [("a", 5.0), ("b", 10.0)]
        out = "\n".join(bc.render_bars(rows, 40, color=False))
        self.assertNotIn("\x1b", out)

    def test_escapes_present_when_color_on(self):
        rows = [("a", 5.0), ("b", 10.0)]
        out = "\n".join(bc.render_bars(rows, 40, color=True))
        self.assertIn("\x1b", out)

    def test_every_row_rendered(self):
        rows = [("a", 5.0), ("b", 10.0), ("c", 1.0)]
        self.assertEqual(len(bc.render_bars(rows, 40, color=False)), 3)

    def test_mixed_sign_has_baseline(self):
        rows = [("a", 5.0), ("b", -3.0)]
        out = bc.render_bars(rows, 40, color=False)
        self.assertTrue(all("┃" in line for line in out))

    def test_empty_rows(self):
        self.assertEqual(bc.render_bars([], 40, color=False), [])


class DisplayWidth(unittest.TestCase):
    def test_ascii(self):
        self.assertEqual(bc.display_width("hello"), 5)

    def test_cjk_is_double(self):
        self.assertEqual(bc.display_width("日本"), 4)

    def test_combining_is_zero(self):
        # 'e' + combining acute accent == one visible column
        self.assertEqual(bc.display_width("é"), 1)


class Main(unittest.TestCase):
    """End-to-end exit codes via the main() entry point."""

    def _run(self, argv, stdin_text):
        import io
        import sys

        old_in, old_out, old_err = sys.stdin, sys.stdout, sys.stderr
        sys.stdin = io.StringIO(stdin_text)
        sys.stdout = io.StringIO()
        sys.stderr = io.StringIO()
        try:
            code = bc.main(argv)
            return code, sys.stdout.getvalue(), sys.stderr.getvalue()
        finally:
            sys.stdin, sys.stdout, sys.stderr = old_in, old_out, old_err

    def test_all_garbage_exits_1(self):
        code, out, err = self._run(["--no-color"], "foo bar\nnope\n")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("no usable", err)

    def test_empty_exits_1(self):
        code, out, err = self._run(["--no-color"], "")
        self.assertEqual(code, 1)

    def test_good_input_exits_0(self):
        code, out, err = self._run(["--no-color"], "a 5\nb 10\n")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 2)

    def test_spark_no_numbers_exits_1(self):
        code, out, err = self._run(["--spark", "--no-color"], "nope\n")
        self.assertEqual(code, 1)

    def test_spark_exits_0_with_summary(self):
        code, out, err = self._run(["--spark", "--no-color"], "1 2 3 8 5 2 1\n")
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(len(lines[0]), 7)  # one glyph per number
        self.assertIn("mean", lines[1])

    def test_absurd_width_is_clamped(self):
        # an absurd --width must not build gigabytes of glyphs from one line:
        # the rendered line stays bounded by MAX_WIDTH (plus a little chrome).
        code, out, err = self._run(["--no-color", "--width", "999999999"], "a 5\n")
        self.assertEqual(code, 0)
        line = out.splitlines()[0]
        self.assertLessEqual(len(line), bc.MAX_WIDTH + 64)


if __name__ == "__main__":
    unittest.main()
