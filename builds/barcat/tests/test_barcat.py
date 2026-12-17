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

    def test_high_magnitude_ladder(self):
        # The named SI ladder extends past T so large magnitudes stay compact
        # instead of growing the mantissa back out (1e15 must not read 1000T).
        self.assertEqual(bc.format_number(1e12), "1T")
        self.assertEqual(bc.format_number(1e15), "1P")
        self.assertEqual(bc.format_number(1e18), "1E")
        self.assertEqual(bc.format_number(1e21), "1Z")
        self.assertEqual(bc.format_number(1e24), "1Y")
        self.assertEqual(bc.format_number(1.5e15), "1.5P")

    def test_beyond_ladder_is_short_scientific(self):
        # Past the ladder (>= 1e27) fall back to short scientific, never a
        # hundreds-of-chars label that would wreck the chart layout.
        self.assertEqual(bc.format_number(1e27), "1e27")
        self.assertEqual(bc.format_number(1e308), "1e308")
        self.assertEqual(bc.format_number(-1e308), "-1e308")
        self.assertEqual(bc.format_number(1.2e30), "1.2e30")
        for v in (1e27, 1e100, 1e308, -1e308):
            self.assertLessEqual(len(bc.format_number(v)), 8)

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


class AutoBins(unittest.TestCase):
    def test_about_sqrt(self):
        self.assertEqual(bc.auto_bins(100), 10)
        self.assertEqual(bc.auto_bins(16), 4)

    def test_floor_is_one(self):
        self.assertEqual(bc.auto_bins(1), 1)
        self.assertEqual(bc.auto_bins(0), 1)

    def test_clamped_to_max(self):
        self.assertEqual(bc.auto_bins(10_000_000), bc.MAX_BINS)


class Histogram(unittest.TestCase):
    def test_counts_sum_to_n(self):
        rows = bc.histogram([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 5)
        self.assertEqual(len(rows), 5)
        self.assertEqual(sum(c for _, c in rows), 10)

    def test_explicit_bins_and_edges(self):
        # 1,1,1 and 100,100 fall in the first bin of [1,10000]/3; 10000 in last
        rows = bc.histogram([1, 1, 1, 100, 100, 10000], 3)
        counts = [c for _, c in rows]
        self.assertEqual(counts, [5, 0, 1])

    def test_max_value_lands_in_last_bin(self):
        # the maximum is the closed right edge; it must not fall off the top
        rows = bc.histogram([0, 10], 10)
        self.assertEqual(sum(c for _, c in rows), 2)
        self.assertEqual(rows[-1][1], 1)  # the 10 lands in the last bin

    def test_all_equal_is_single_bin(self):
        rows = bc.histogram([7, 7, 7], 5)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1], 3)
        self.assertIn("7", rows[0][0])

    def test_last_bin_label_is_closed(self):
        rows = bc.histogram([0, 1, 2, 3], 2)
        self.assertTrue(rows[-1][0].endswith("]"))
        self.assertTrue(rows[0][0].endswith(")"))

    def test_negatives_are_binned_not_rejected(self):
        rows = bc.histogram([-5, 0, 5], 2)
        self.assertEqual(sum(c for _, c in rows), 3)

    def test_bins_clamped_to_max(self):
        rows = bc.histogram([1, 2, 3], 10_000_000)
        self.assertEqual(len(rows), bc.MAX_BINS)


class LogFraction(unittest.TestCase):
    def test_min_visible_max_full(self):
        frac = bc.log_fraction([1.0, 1000.0, 1_000_000.0])
        self.assertAlmostEqual(frac(1_000_000.0), 1.0)
        # the smallest value still draws a bar: one decade below min of seven
        self.assertGreater(frac(1.0), 0.0)
        self.assertLess(frac(1.0), frac(1000.0))

    def test_monotonic(self):
        frac = bc.log_fraction([2.0, 20.0, 200.0])
        self.assertLess(frac(2.0), frac(20.0))
        self.assertLess(frac(20.0), frac(200.0))

    def test_all_equal_is_full(self):
        frac = bc.log_fraction([5.0, 5.0, 5.0])
        self.assertAlmostEqual(frac(5.0), 1.0)

    def test_nonpositive_maps_to_zero(self):
        # histogram empty bins (count 0) draw no bar under --log
        frac = bc.log_fraction([0.0, 1.0, 10.0])
        self.assertEqual(frac(0.0), 0.0)
        self.assertEqual(frac(-3.0), 0.0)

    def test_all_nonpositive_is_zero(self):
        frac = bc.log_fraction([0.0, 0.0])
        self.assertEqual(frac(0.0), 0.0)


class RenderBarsLog(unittest.TestCase):
    def test_log_spreads_decades(self):
        # linear: the two small values collapse to a sliver; log keeps them apart
        rows = [("a", 1.0), ("b", 1000.0), ("c", 1_000_000.0)]
        lin = bc.render_bars(rows, 60, color=False, log=False)
        log = bc.render_bars(rows, 60, color=False, log=True)
        # the small bar is strictly longer under log than under linear
        self.assertGreater(len(log[0]), len(lin[0]))

    def test_log_leaves_values_true(self):
        rows = [("a", 1.0), ("b", 1_000_000.0)]
        out = bc.render_bars(rows, 60, color=False, log=True)
        self.assertTrue(out[0].endswith("1"))
        self.assertTrue(out[1].endswith("1M"))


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

    def test_hist_auto_bins_exits_0(self):
        code, out, err = self._run(["--hist", "--no-color"], "\n".join(str(i) for i in range(100)))
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 10)  # auto ~ sqrt(100)

    def test_hist_explicit_bins(self):
        code, out, err = self._run(["--hist", "--bins", "3", "--no-color"], "1 1 1 100 100 10000\n")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 3)

    def test_hist_no_numbers_exits_1(self):
        code, out, err = self._run(["--hist", "--no-color"], "nope\n")
        self.assertEqual(code, 1)
        self.assertIn("no numbers", err)

    def test_hist_bad_bins_exits_2(self):
        code, out, err = self._run(["--hist", "--bins", "0", "--no-color"], "1 2 3\n")
        self.assertEqual(code, 2)
        self.assertIn("--bins", err)

    def test_log_nonpositive_exits_1(self):
        code, out, err = self._run(["--log", "--no-color"], "a 5\nb -3\n")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("> 0", err)

    def test_log_zero_exits_1(self):
        code, out, err = self._run(["--log", "--no-color"], "a 5\nb 0\n")
        self.assertEqual(code, 1)

    def test_log_positive_exits_0(self):
        code, out, err = self._run(["--log", "--no-color"], "a 1\nb 1000000\n")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 2)

    def test_spark_hist_conflict_exits_2(self):
        code, out, err = self._run(["--spark", "--hist", "--no-color"], "1 2 3\n")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")

    def test_spark_log_conflict_exits_2(self):
        code, out, err = self._run(["--spark", "--log", "--no-color"], "1 2 3\n")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")

    def test_width_zero_clamps_to_floor(self):
        # --width 0 must clamp to the 8-cell floor, not fall back to terminal
        # width (which would draw a ~75-cell bar); the line stays short.
        code, out, err = self._run(["--no-color", "--width", "0"], "a 5\n")
        self.assertEqual(code, 0)
        self.assertLess(len(out.splitlines()[0]), 20)

    def test_bins_without_hist_is_ignored(self):
        # --bins only applies to --hist; in bar mode it must not error
        code, out, err = self._run(["--bins", "3", "--no-color"], "a 5\nb 10\n")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
