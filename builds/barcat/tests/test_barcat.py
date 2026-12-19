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


class BucketMeans(unittest.TestCase):
    def test_no_compression_when_width_ge_len(self):
        vals = [1.0, 2.0, 3.0]
        self.assertEqual(bc.bucket_means(vals, 5), vals)
        self.assertEqual(bc.bucket_means(vals, 3), vals)
        self.assertEqual(bc.bucket_means(vals, 0), vals)

    def test_exact_division(self):
        # 6 values into 3 buckets -> pairwise means
        self.assertEqual(bc.bucket_means([0, 2, 4, 6, 8, 10], 3), [1.0, 5.0, 9.0])

    def test_uneven_division_sizes_differ_by_one(self):
        # 7 into 3 -> sizes 3,2,2 (extra goes to the leading buckets)
        out = bc.bucket_means([1, 2, 3, 4, 5, 6, 7], 3)
        self.assertEqual(len(out), 3)
        self.assertAlmostEqual(out[0], (1 + 2 + 3) / 3)
        self.assertAlmostEqual(out[1], (4 + 5) / 2)
        self.assertAlmostEqual(out[2], (6 + 7) / 2)

    def test_preserves_overall_mean_order(self):
        out = bc.bucket_means(list(range(100)), 10)
        self.assertEqual(len(out), 10)
        self.assertTrue(all(out[i] < out[i + 1] for i in range(len(out) - 1)))


class ResolveDelimiter(unittest.TestCase):
    def test_default_is_comma(self):
        self.assertEqual(bc.resolve_delimiter(None), (",", None))

    def test_tab_aliases(self):
        self.assertEqual(bc.resolve_delimiter("\\t"), ("\t", None))
        self.assertEqual(bc.resolve_delimiter("tab"), ("\t", None))
        self.assertEqual(bc.resolve_delimiter("\t"), ("\t", None))

    def test_single_char(self):
        self.assertEqual(bc.resolve_delimiter(";"), (";", None))

    def test_multi_char_is_error(self):
        delim, err = bc.resolve_delimiter(";;")
        self.assertIsNone(delim)
        self.assertIn("single character", err)


class ParseColumns(unittest.TestCase):
    def test_by_name_with_header(self):
        lines = ["region,revenue\n", "north,1200\n", "south,800\n"]
        rows, skipped, err = bc.parse_columns(lines, "revenue", "region", ",", False)
        self.assertIsNone(err)
        self.assertEqual(rows, [("north", 1200.0), ("south", 800.0)])
        self.assertEqual(skipped, [])

    def test_by_index_no_header(self):
        lines = ["north,1200\n", "south,800\n"]
        rows, _, err = bc.parse_columns(lines, "1", "0", ",", False)
        self.assertIsNone(err)
        self.assertEqual(rows, [("north", 1200.0), ("south", 800.0)])

    def test_index_with_forced_header_skips_first_row(self):
        lines = ["region,revenue\n", "north,1200\n"]
        rows, _, err = bc.parse_columns(lines, "1", "0", ",", True)
        self.assertEqual(rows, [("north", 1200.0)])

    def test_no_label_col_uses_row_number(self):
        lines = ["x,10\n", "y,20\n"]
        rows, _, _ = bc.parse_columns(lines, "1", None, ",", False)
        self.assertEqual(rows, [("1", 10.0), ("2", 20.0)])

    def test_bad_name_is_setup_error(self):
        lines = ["a,b\n", "1,2\n"]
        rows, skipped, err = bc.parse_columns(lines, "nope", None, ",", False)
        self.assertEqual(rows, [])
        self.assertIn("not found", err)

    def test_name_spec_auto_enables_header(self):
        # naming a column implies the first row is a header even without --header
        lines = ["revenue\n", "1200\n", "800\n"]
        rows, _, err = bc.parse_columns(lines, "revenue", None, ",", False)
        self.assertIsNone(err)
        self.assertEqual([v for _, v in rows], [1200.0, 800.0])

    def test_index_spec_keeps_first_row_as_data(self):
        # all-integer specs with no --header treat every row (incl. the first)
        # as data — nothing is silently dropped
        lines = ["10,20\n", "30,40\n"]
        rows, _, err = bc.parse_columns(lines, "1", "0", ",", False)
        self.assertEqual(rows, [("10", 20.0), ("30", 40.0)])

    def test_nonnumeric_value_cell_skipped(self):
        lines = ["a,x\n", "b,5\n", "c,oops\n"]
        rows, skipped, err = bc.parse_columns(lines, "1", "0", ",", False)
        self.assertEqual(rows, [("b", 5.0)])
        self.assertEqual(len(skipped), 2)

    def test_out_of_range_index_skips_row(self):
        lines = ["a,1\n", "b,2\n"]
        rows, skipped, err = bc.parse_columns(lines, "9", None, ",", False)
        self.assertEqual(rows, [])
        self.assertEqual(len(skipped), 2)

    def test_name_match_wins_over_integer(self):
        # a column literally named "0" is reachable by name even though "0"
        # also reads as an index
        lines = ["0,count\n", "alpha,7\n"]
        rows, _, err = bc.parse_columns(lines, "count", "0", ",", False)
        self.assertEqual(rows, [("alpha", 7.0)])

    def test_tab_delimiter(self):
        lines = ["a\t10\n", "b\t25\n"]
        rows, _, err = bc.parse_columns(lines, "1", "0", "\t", False)
        self.assertEqual(rows, [("a", 10.0), ("b", 25.0)])

    def test_quoted_field_with_embedded_delimiter(self):
        # csv quoting: a comma inside a quoted label must not split the row
        lines = ['label,value\n', '"north, inc",500\n']
        rows, _, err = bc.parse_columns(lines, "value", "label", ",", False)
        self.assertEqual(rows, [("north, inc", 500.0)])

    def test_quoted_field_with_embedded_newline(self):
        # a newline inside a quoted field is reassembled (not split into two
        # records) and then sanitized like any other control char
        lines = ['label,value\n', '"multi\n', 'line",5\n', 'plain,7\n']
        rows, _, err = bc.parse_columns(lines, "value", "label", ",", False)
        self.assertIsNone(err)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0], ("multi?line", 5.0))
        self.assertEqual(rows[1], ("plain", 7.0))

    def test_empty_input(self):
        rows, skipped, err = bc.parse_columns([], "0", None, ",", False)
        self.assertEqual((rows, skipped, err), ([], [], None))

    def test_blank_rows_ignored(self):
        lines = ["a,1\n", "\n", "  \n", "b,2\n"]
        rows, _, _ = bc.parse_columns(lines, "1", "0", ",", False)
        self.assertEqual(rows, [("a", 1.0), ("b", 2.0)])

    def test_control_chars_in_label_sanitized(self):
        lines = ["a\x1b[31mx,5\n"]
        rows, _, _ = bc.parse_columns(lines, "1", "0", ",", False)
        self.assertNotIn("\x1b", rows[0][0])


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

    def test_spark_width_buckets_long_stream(self):
        stream = "\n".join(str(i) for i in range(200))
        code, out, err = self._run(["--spark", "--width", "40", "--no-color"], stream)
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(len(lines[0]), 40)  # exactly N glyphs
        self.assertIn("n 200", lines[1])     # summary over the original stream

    def test_spark_width_ge_len_is_unchanged(self):
        code, out, err = self._run(["--spark", "--width", "40", "--no-color"],
                                   "1 2 3 4 5 6 7 8 9 10\n")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()[0]), 10)  # no bucketing

    def test_col_by_name_exits_0(self):
        code, out, err = self._run(
            ["--value-col", "revenue", "--label-col", "region", "--no-color"],
            "region,revenue\nnorth,1200\nsouth,800\n",
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 2)
        self.assertTrue(out.splitlines()[0].startswith("north"))

    def test_col_by_index_no_header(self):
        code, out, err = self._run(
            ["--value-col", "1", "--label-col", "0", "--no-color"],
            "north,1200\nsouth,800\n",
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 2)

    def test_col_tab_delimiter(self):
        code, out, err = self._run(
            ["--value-col", "1", "--label-col", "0", "--delimiter", "\\t", "--no-color"],
            "a\t10\nb\t25\n",
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 2)

    def test_col_bad_name_exits_2(self):
        code, out, err = self._run(
            ["--value-col", "nope", "--no-color"], "a,b\n1,2\n"
        )
        self.assertEqual(code, 2)
        self.assertIn("not found", err)

    def test_col_all_rows_skipped_exits_1(self):
        # no header, a valid index, but every value cell is non-numeric: all
        # rows skipped -> exit 1 (distinct from the exit-2 setup errors)
        code, out, err = self._run(
            ["--value-col", "1", "--no-color"], "a,x\nb,y\n"
        )
        self.assertEqual(code, 1)
        self.assertEqual(out, "")

    def test_col_index_beyond_header_exits_2(self):
        # with a header the width is known, so an out-of-range index is a clear
        # setup error, not a silent all-skip
        code, out, err = self._run(
            ["--value-col", "9", "--header", "--no-color"], "a,b\n1,2\n3,4\n"
        )
        self.assertEqual(code, 2)
        self.assertIn("out of range", err)

    def test_label_index_beyond_header_exits_2(self):
        code, out, err = self._run(
            ["--value-col", "1", "--label-col", "9", "--header", "--no-color"],
            "a,b\n1,2\n",
        )
        self.assertEqual(code, 2)
        self.assertIn("out of range", err)

    def test_col_bom_prefixed_csv_by_name(self):
        # a UTF-8 BOM (Excel "CSV UTF-8" export) must not break --value-col by
        # name on the first column
        code, out, err = self._run(
            ["--value-col", "revenue", "--label-col", "region", "--no-color"],
            "\ufeffregion,revenue\nnorth,1200\nsouth,800\n",
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 2)
        self.assertTrue(out.splitlines()[0].startswith("north"))

    def test_col_bom_prefixed_file_by_name(self):
        # the file path uses utf-8-sig, which strips a leading BOM; verify a
        # real BOM-prefixed file selects the first column by name
        import tempfile
        with tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False, encoding="utf-8-sig"
        ) as fh:
            fh.write("region,revenue\nnorth,1200\n")
            path = fh.name
        try:
            code, out, err = self._run_file(
                ["--value-col", "revenue", "--label-col", "region", "--no-color", path]
            )
            self.assertEqual(code, 0)
            self.assertTrue(out.splitlines()[0].startswith("north"))
        finally:
            os.unlink(path)

    def _run_file(self, argv):
        import io
        import sys
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
        try:
            code = bc.main(argv)
            return code, sys.stdout.getvalue(), sys.stderr.getvalue()
        finally:
            sys.stdout, sys.stderr = old_out, old_err

    def test_col_crlf_line_endings(self):
        code, out, err = self._run(
            ["--value-col", "1", "--label-col", "0", "--no-color"],
            "a,10\r\nb,25\r\n",
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 2)
        self.assertNotIn("\r", out)

    def test_col_negative_index(self):
        # -1 selects the last column
        code, out, err = self._run(
            ["--value-col", "-1", "--label-col", "0", "--no-color"],
            "north,x,1200\nsouth,y,800\n",
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 2)
        self.assertTrue(out.splitlines()[0].endswith("1.2k"))

    def test_col_with_spark_conflict_exits_2(self):
        code, out, err = self._run(
            ["--value-col", "0", "--spark", "--no-color"], "1 2 3\n"
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")

    def test_label_col_without_value_col_exits_2(self):
        code, out, err = self._run(["--label-col", "0", "--no-color"], "a 5\n")
        self.assertEqual(code, 2)

    def test_col_multichar_delimiter_exits_2(self):
        code, out, err = self._run(
            ["--value-col", "1", "--delimiter", ";;", "--no-color"], "a;;5\n"
        )
        self.assertEqual(code, 2)
        self.assertIn("single character", err)

    def test_col_composes_with_log(self):
        code, out, err = self._run(
            ["--value-col", "1", "--label-col", "0", "--log", "--no-color"],
            "a,1\nb,1000\nc,1000000\n",
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(out.splitlines()), 3)
        self.assertTrue(out.splitlines()[2].endswith("1M"))


class AllocCells(unittest.TestCase):
    def test_sums_to_total(self):
        for vals, total in (([1, 1, 1], 10), ([5, 3, 2], 7), ([80, 60, 20], 25)):
            self.assertEqual(sum(bc._alloc_cells(vals, total)), total)

    def test_zero_value_gets_zero(self):
        self.assertEqual(bc._alloc_cells([0, 5, 0], 10), [0, 10, 0])

    def test_all_zero_or_nonpositive_total(self):
        self.assertEqual(bc._alloc_cells([0, 0], 10), [0, 0])
        self.assertEqual(bc._alloc_cells([1, 2], 0), [0, 0])

    def test_proportional_with_remainder(self):
        # 1:1:1 over 10 -> 4/3/3 (largest remainders get the leftovers), sums 10
        self.assertEqual(sum(bc._alloc_cells([1, 1, 1], 10)), 10)
        self.assertEqual(max(bc._alloc_cells([1, 1, 1], 10)), 4)


class ParseMultiColumns(unittest.TestCase):
    def test_by_name_with_header(self):
        lines = ["region,q1,q2\n", "north,80,60\n", "south,40,90\n"]
        rows, names, skipped, err = bc.parse_multi_columns(lines, "q1,q2", "region", ",", False)
        self.assertIsNone(err)
        self.assertEqual(names, ["q1", "q2"])
        self.assertEqual(rows, [("north", [80.0, 60.0]), ("south", [40.0, 90.0])])
        self.assertEqual(skipped, [])

    def test_by_index_no_header(self):
        lines = ["north,80,60\n", "south,40,90\n"]
        rows, names, _, err = bc.parse_multi_columns(lines, "1,2", "0", ",", False)
        self.assertIsNone(err)
        self.assertEqual(names, ["1", "2"])
        self.assertEqual(rows, [("north", [80.0, 60.0]), ("south", [40.0, 90.0])])

    def test_negative_index_from_end(self):
        lines = ["north,80,60\n", "south,40,90\n"]
        rows, names, _, err = bc.parse_multi_columns(lines, "-2,-1", "0", ",", False)
        self.assertIsNone(err)
        self.assertEqual(rows, [("north", [80.0, 60.0]), ("south", [40.0, 90.0])])

    def test_whole_row_skipped_on_one_bad_cell(self):
        # multi-series needs every series present; a single bad cell drops the row
        lines = ["region,q1,q2\n", "a,5,7\n", "b,x,9\n", "c,3,4\n"]
        rows, _, skipped, err = bc.parse_multi_columns(lines, "q1,q2", "region", ",", False)
        self.assertIsNone(err)
        self.assertEqual(rows, [("a", [5.0, 7.0]), ("c", [3.0, 4.0])])
        self.assertEqual(len(skipped), 1)

    def test_nonfinite_cell_skips_row(self):
        lines = ["a,1,nan\n", "b,2,3\n"]
        rows, _, skipped, err = bc.parse_multi_columns(lines, "1,2", "0", ",", False)
        self.assertEqual(rows, [("b", [2.0, 3.0])])
        self.assertEqual(len(skipped), 1)

    def test_bad_name_is_setup_error(self):
        lines = ["a,b\n", "1,2\n"]
        rows, names, skipped, err = bc.parse_multi_columns(lines, "a,nope", None, ",", False)
        self.assertEqual(rows, [])
        self.assertIn("not found", err)

    def test_out_of_range_named_index_is_setup_error(self):
        lines = ["a,b\n", "1,2\n"]
        rows, _, _, err = bc.parse_multi_columns(lines, "0,9", None, ",", True)
        self.assertIn("out of range", err)

    def test_empty_spec_is_setup_error(self):
        rows, _, _, err = bc.parse_multi_columns(["a,1\n"], ",,", None, ",", False)
        self.assertIn("at least one column", err)

    def test_no_label_col_uses_row_number(self):
        lines = ["10,20\n", "30,40\n"]
        rows, _, _, err = bc.parse_multi_columns(lines, "0,1", None, ",", False)
        self.assertEqual(rows, [("1", [10.0, 20.0]), ("2", [30.0, 40.0])])

    def test_single_series(self):
        lines = ["a,10\n", "b,20\n"]
        rows, names, _, err = bc.parse_multi_columns(lines, "1", "0", ",", False)
        self.assertEqual(names, ["1"])
        self.assertEqual(rows, [("a", [10.0]), ("b", [20.0])])


class RenderGrouped(unittest.TestCase):
    def test_row_per_series_plus_legend(self):
        rows = [("north", [80.0, 60.0]), ("south", [40.0, 90.0])]
        out = bc.render_grouped(rows, ["q1", "q2"], 60, False)
        # 2 labels x 2 series + 1 legend line
        self.assertEqual(len(out), 5)
        self.assertTrue(out[-1].startswith("series:"))
        self.assertIn("q1", out[-1])
        self.assertIn("q2", out[-1])

    def test_label_printed_once_per_group(self):
        rows = [("north", [80.0, 60.0])]
        out = bc.render_grouped(rows, ["q1", "q2"], 60, False)
        self.assertTrue(out[0].lstrip().startswith("north"))
        self.assertFalse(out[1].lstrip().startswith("north"))

    def test_values_printed(self):
        rows = [("north", [80.0, 60.0])]
        out = bc.render_grouped(rows, ["q1", "q2"], 60, False)
        self.assertTrue(out[0].rstrip().endswith("80"))
        self.assertTrue(out[1].rstrip().endswith("60"))

    def test_color_escapes_only_when_enabled(self):
        rows = [("a", [1.0, 2.0])]
        self.assertNotIn("\x1b", "\n".join(bc.render_grouped(rows, ["x", "y"], 60, False)))
        self.assertIn("\x1b", "\n".join(bc.render_grouped(rows, ["x", "y"], 60, True)))

    def test_global_scale_across_series(self):
        # the largest value anywhere fills the bar; a value half of it is ~half
        rows = [("a", [100.0, 50.0])]
        out = bc.render_grouped(rows, ["x", "y"], 80, False)
        bar0 = out[0].split("x")[1].rsplit("100", 1)[0]
        bar1 = out[1].split("y")[1].rsplit("50", 1)[0]
        self.assertGreater(len(bar0.strip()), len(bar1.strip()))


class RenderStacked(unittest.TestCase):
    def test_one_bar_per_label_plus_legend(self):
        rows = [("north", [80.0, 60.0, 20.0]), ("south", [40.0, 90.0, 30.0])]
        out = bc.render_stacked(rows, ["q1", "q2", "q3"], 60, False)
        self.assertEqual(len(out), 3)  # 2 bars + legend
        self.assertTrue(out[-1].startswith("series:"))

    def test_total_is_printed(self):
        rows = [("north", [80.0, 60.0, 20.0])]
        out = bc.render_stacked(rows, ["q1", "q2", "q3"], 60, False)
        self.assertTrue(out[0].rstrip().endswith("160"))

    def test_segments_separated_without_color(self):
        rows = [("north", [80.0, 60.0, 20.0])]
        out = bc.render_stacked(rows, ["q1", "q2", "q3"], 60, False)
        self.assertIn("│", out[0])  # separators carved between segments

    def test_no_separator_with_color_but_colored_segments(self):
        rows = [("north", [80.0, 60.0, 20.0])]
        out = bc.render_stacked(rows, ["q1", "q2", "q3"], 60, True)
        self.assertNotIn("│", out[0])
        self.assertGreaterEqual(out[0].count("\x1b[38;5;"), 3)  # three colored segments

    def test_bar_width_equal_for_equal_totals(self):
        # two labels with the same total get the same bar length (comparable)
        import unicodedata
        def dw(s):
            return sum(0 if unicodedata.combining(c) else
                       (2 if unicodedata.east_asian_width(c) in ("W", "F") else 1) for c in s)
        rows = [("a", [80.0, 60.0, 20.0]), ("b", [50.0, 50.0, 60.0])]
        out = bc.render_stacked(rows, ["q1", "q2", "q3"], 60, False)
        bar_a = out[0][out[0].index(" ") + 1: out[0].rstrip().rindex(" ")]
        bar_b = out[1][out[1].index(" ") + 1: out[1].rstrip().rindex(" ")]
        self.assertEqual(dw(bar_a.strip("│").replace("│", "")) + bar_a.count("│"),
                         dw(bar_b.strip("│").replace("│", "")) + bar_b.count("│"))

    def test_nonzero_total_shows_a_sliver(self):
        rows = [("big", [1000.0]), ("tiny", [1.0])]
        out = bc.render_stacked(rows, ["v"], 40, False)
        # the tiny bar is nonempty (at least one glyph) despite the dominating one
        bar_tiny = out[1].split(" ", 1)[1].rstrip()
        self.assertTrue(any(ch in bar_tiny for ch in bc.FULL_BLOCK))


class RenderLegend(unittest.TestCase):
    def test_plain_lists_names_in_order(self):
        line = bc.render_legend(["q1", "q2", "q3"], False)
        self.assertEqual(line.index("q1") < line.index("q2") < line.index("q3"), True)
        self.assertNotIn("\x1b", line)

    def test_color_has_swatch_per_series(self):
        line = bc.render_legend(["a", "b"], True)
        self.assertEqual(line.count("\x1b[38;5;"), 2)


class MainMultiSeries(unittest.TestCase):
    """End-to-end exit codes and output for --value-cols / --stacked."""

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

    CSV = "region,q1,q2,q3\nNorth,80,60,20\nSouth,40,90,30\nEast,55,15,70\n"

    def test_grouped_default(self):
        code, out, err = self._run(
            ["--label-col", "region", "--value-cols", "q1,q2,q3", "--no-color"], self.CSV)
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(len(lines), 3 * 3 + 1)  # 3 labels x 3 series + legend
        self.assertTrue(lines[-1].startswith("series:"))

    def test_stacked(self):
        code, out, err = self._run(
            ["--label-col", "region", "--value-cols", "q1,q2,q3", "--stacked", "--no-color"],
            self.CSV)
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(len(lines), 3 + 1)  # 3 bars + legend
        self.assertTrue(lines[0].rstrip().endswith("160"))

    def test_log_rejected(self):
        code, out, err = self._run(
            ["--value-cols", "1,2", "--log", "--no-color"], self.CSV)
        self.assertEqual(code, 2)
        self.assertIn("--log", err)
        self.assertEqual(out, "")

    def test_spark_conflict(self):
        code, out, err = self._run(["--value-cols", "1,2", "--spark", "--no-color"], self.CSV)
        self.assertEqual(code, 2)
        self.assertIn("bare-number stream", err)

    def test_value_col_and_value_cols_conflict(self):
        code, out, err = self._run(
            ["--value-col", "1", "--value-cols", "2,3", "--no-color"], self.CSV)
        self.assertEqual(code, 2)
        self.assertIn("pick one", err)

    def test_stacked_without_value_cols(self):
        code, out, err = self._run(["--stacked", "--no-color"], "a 5\n")
        self.assertEqual(code, 2)
        self.assertIn("--stacked needs", err)

    def test_negative_value_rejected(self):
        code, out, err = self._run(
            ["--value-cols", "0,1", "--no-color"], "5,-3\n")
        self.assertEqual(code, 1)
        self.assertIn(">= 0", err)
        self.assertEqual(out, "")

    def test_garbage_cell_skipped_not_fatal(self):
        code, out, err = self._run(
            ["--label-col", "region", "--value-cols", "q1,q2", "--no-color"],
            "region,q1,q2\nA,5,7\nB,x,9\nC,3,4\n")
        self.assertEqual(code, 0)
        self.assertIn("skipped 1", err)
        # A and C present (2 labels x 2 series), B dropped
        self.assertEqual(len([l for l in out.splitlines() if not l.startswith("series:")]), 4)

    def test_no_usable_rows_exits_1(self):
        code, out, err = self._run(
            ["--label-col", "region", "--value-cols", "q1", "--no-color"],
            "region,q1\nA,x\nB,y\n")
        self.assertEqual(code, 1)
        self.assertIn("no usable rows", err)

    def test_empty_input_exits_1(self):
        code, out, err = self._run(["--value-cols", "0,1", "--no-color"], "")
        self.assertEqual(code, 1)

    def test_bad_column_name_exits_2(self):
        code, out, err = self._run(
            ["--label-col", "region", "--value-cols", "q1,nope", "--no-color"], self.CSV)
        self.assertEqual(code, 2)
        self.assertIn("not found", err)

    def test_narrow_width_no_crash(self):
        code, out, err = self._run(
            ["--label-col", "region", "--value-cols", "q1,q2,q3", "--no-color", "-w", "20"],
            self.CSV)
        self.assertEqual(code, 0)
        self.assertTrue(len(out.splitlines()) >= 4)

    def test_tsv_via_delimiter(self):
        code, out, err = self._run(
            ["--label-col", "0", "--value-cols", "1,2", "--delimiter", "tab", "--no-color"],
            "north\t80\t60\nsouth\t40\t90\n")
        self.assertEqual(code, 0)
        self.assertEqual(len([l for l in out.splitlines() if not l.startswith("series:")]), 4)


if __name__ == "__main__":
    unittest.main()
