#!/usr/bin/env python3
"""Tests for humanize. Run: python3 -m pytest tests/ -q  (or python3 tests/test_humanize.py)."""
import importlib.machinery
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUMANIZE_PATH = ROOT / "humanize"

# Load the extensionless `humanize` executable as a module for unit testing.
_spec = importlib.util.spec_from_loader(
    "humanize_mod",
    importlib.machinery.SourceFileLoader("humanize_mod", str(HUMANIZE_PATH)),
)
hz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hz)


def run(args, stdin=None):
    """Invoke the CLI as a subprocess; return (returncode, stdout, stderr)."""
    proc = subprocess.run(
        [sys.executable, str(HUMANIZE_PATH)] + list(args),
        input=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return proc.returncode, proc.stdout, proc.stderr


class TestBytesFormat(unittest.TestCase):
    def test_si_known_vectors(self):
        cases = {
            0: "0 B",
            512: "512 B",
            999: "999 B",
            1000: "1 kB",
            1500000: "1.5 MB",
            1234567: "1.23 MB",
            1_000_000_000: "1 GB",
            1_500_000_000_000: "1.5 TB",
        }
        for n, want in cases.items():
            with self.subTest(n=n):
                self.assertEqual(hz.human_bytes(n), want)

    def test_iec_known_vectors(self):
        self.assertEqual(hz.human_bytes(1024, iec=True), "1 KiB")
        self.assertEqual(hz.human_bytes(1572864, iec=True), "1.5 MiB")
        self.assertEqual(hz.human_bytes(1023, iec=True), "1023 B")
        self.assertEqual(hz.human_bytes(1536000, iec=True), "1.46 MiB")

    def test_unit_promotes_on_rounding(self):
        # 999999 SI rounds to 1000 kB -> must promote to 1 MB
        self.assertEqual(hz.human_bytes(999999), "1 MB")
        # 999999999 -> 1 GB, not 1000 MB
        self.assertEqual(hz.human_bytes(999_999_999), "1 GB")

    def test_negative_keeps_sign(self):
        self.assertEqual(hz.human_bytes(-1500000), "-1.5 MB")
        self.assertEqual(hz.human_bytes(-512), "-512 B")

    def test_precision_override(self):
        self.assertEqual(hz.human_bytes(1536000, precision=0), "2 MB")
        self.assertEqual(hz.human_bytes(1536000, precision=3), "1.536 MB")
        self.assertEqual(hz.human_bytes(1500000, precision=2), "1.50 MB")

    def test_non_integer_bytes_rejected(self):
        with self.assertRaises(hz.ValueParseError):
            hz.human_bytes(1.5)


class TestBytesParse(unittest.TestCase):
    def test_si_units(self):
        self.assertEqual(hz.parse_bytes("1.5 MB"), 1500000)
        self.assertEqual(hz.parse_bytes("1kB"), 1000)
        self.assertEqual(hz.parse_bytes("2GB"), 2_000_000_000)
        self.assertEqual(hz.parse_bytes("512"), 512)
        self.assertEqual(hz.parse_bytes("512 B"), 512)

    def test_iec_units(self):
        self.assertEqual(hz.parse_bytes("1 KiB"), 1024)
        self.assertEqual(hz.parse_bytes("1.5 MiB"), 1572864)

    def test_bare_prefix_letter_is_si(self):
        self.assertEqual(hz.parse_bytes("1.5M"), 1500000)
        self.assertEqual(hz.parse_bytes("2K"), 2000)

    def test_case_insensitive(self):
        self.assertEqual(hz.parse_bytes("1mb"), 1_000_000)
        self.assertEqual(hz.parse_bytes("1MiB"), 1048576)

    def test_negative(self):
        self.assertEqual(hz.parse_bytes("-1.5MB"), -1500000)

    def test_rejects_garbage(self):
        for bad in ("abc", "", "1.5 QB", "5 banana", "MB", "1.2.3MB"):
            with self.subTest(bad=bad):
                with self.assertRaises(hz.ValueParseError):
                    hz.parse_bytes(bad)

    def test_roundtrip_exact(self):
        for n in (0, 1000, 1500000, 2_000_000_000, 512):
            with self.subTest(n=n):
                self.assertEqual(hz.parse_bytes(hz.human_bytes(n)), n)


class TestCountFormat(unittest.TestCase):
    def test_compact_vectors(self):
        cases = {
            999: "999",
            1000: "1K",
            1500: "1.5K",
            1234567: "1.23M",
            1_000_000: "1M",
            1_200_000_000: "1.2B",
            1_000_000_000_000: "1T",
        }
        for n, want in cases.items():
            with self.subTest(n=n):
                self.assertEqual(hz.human_count(n), want)

    def test_group(self):
        self.assertEqual(hz.human_count(1234567, group=True), "1,234,567")
        self.assertEqual(hz.human_count(-1234567, group=True), "-1,234,567")
        self.assertEqual(hz.human_count(999, group=True), "999")

    def test_negative(self):
        self.assertEqual(hz.human_count(-1234567), "-1.23M")

    def test_promotes_on_rounding(self):
        self.assertEqual(hz.human_count(999_999), "1M")

    def test_precision(self):
        self.assertEqual(hz.human_count(1234567, precision=0), "1M")
        self.assertEqual(hz.human_count(1234567, precision=1), "1.2M")


class TestCountParse(unittest.TestCase):
    def test_suffixes(self):
        self.assertEqual(hz.parse_count("1.23M"), 1230000)
        self.assertEqual(hz.parse_count("2K"), 2000)
        self.assertEqual(hz.parse_count("1.2B"), 1_200_000_000)
        self.assertEqual(hz.parse_count("1.2G"), 1_200_000_000)  # g == b
        self.assertEqual(hz.parse_count("3T"), 3_000_000_000_000)

    def test_grouped_integer(self):
        self.assertEqual(hz.parse_count("1,234,567"), 1234567)

    def test_plain(self):
        self.assertEqual(hz.parse_count("42"), 42)

    def test_negative(self):
        self.assertEqual(hz.parse_count("-1.23M"), -1230000)

    def test_rejects_garbage(self):
        for bad in ("abc", "", "1.2X", "K"):
            with self.subTest(bad=bad):
                with self.assertRaises(hz.ValueParseError):
                    hz.parse_count(bad)


class TestDurFormat(unittest.TestCase):
    def test_compact_vectors(self):
        cases = {
            0: "0s",
            45: "45s",
            90: "1m 30s",
            3725: "1h 2m 5s",
            90061: "1d 1h 1m 1s",
            604800: "1w",
            608523: "1w 1h 2m 3s",
        }
        for n, want in cases.items():
            with self.subTest(n=n):
                self.assertEqual(hz.human_dur(n), want)

    def test_clock_vectors(self):
        self.assertEqual(hz.human_dur(3725, clock=True), "1:02:05")
        self.assertEqual(hz.human_dur(45, clock=True), "0:00:45")
        self.assertEqual(hz.human_dur(90061, clock=True), "1:01:01:01")
        self.assertEqual(hz.human_dur(0, clock=True), "0:00:00")

    def test_negative(self):
        self.assertEqual(hz.human_dur(-3725), "-1h 2m 5s")
        self.assertEqual(hz.human_dur(-3725, clock=True), "-1:02:05")

    def test_fractional_seconds(self):
        self.assertEqual(hz.human_dur(5.5), "5.5s")
        self.assertEqual(hz.human_dur(65.5), "1m 5.5s")
        self.assertEqual(hz.human_dur(5.5, clock=True), "0:00:05.5")


class TestDurParse(unittest.TestCase):
    def test_compact(self):
        self.assertEqual(hz.parse_dur("1h 2m 5s"), 3725)
        self.assertEqual(hz.parse_dur("90m"), 5400)
        self.assertEqual(hz.parse_dur("1.5h"), 5400)
        self.assertEqual(hz.parse_dur("2d3h"), 183600)
        self.assertEqual(hz.parse_dur("1w"), 604800)

    def test_clock(self):
        self.assertEqual(hz.parse_dur("1:02:05"), 3725)
        self.assertEqual(hz.parse_dur("02:05"), 125)
        self.assertEqual(hz.parse_dur("1:01:01:01"), 90061)

    def test_bare_seconds(self):
        self.assertEqual(hz.parse_dur("3725"), 3725)
        self.assertEqual(hz.parse_dur("90"), 90)

    def test_negative(self):
        self.assertEqual(hz.parse_dur("-1h 2m 5s"), -3725)
        self.assertEqual(hz.parse_dur("-1:02:05"), -3725)

    def test_fractional(self):
        self.assertEqual(hz.parse_dur("1m 5.5s"), 65.5)

    def test_rejects_garbage(self):
        for bad in ("abc", "", "1x2y", "1:2:3:4:5", "::", "1h banana"):
            with self.subTest(bad=bad):
                with self.assertRaises(hz.ValueParseError):
                    hz.parse_dur(bad)


class TestRoundTrips(unittest.TestCase):
    def test_count_roundtrip(self):
        for n in (1230000, 2000, 1_200_000_000, 42):
            with self.subTest(n=n):
                self.assertEqual(hz.parse_count(hz.human_count(n)), n)

    def test_dur_roundtrip(self):
        for n in (3725, 90061, 45, 604800, 608523):
            with self.subTest(n=n):
                self.assertEqual(hz.parse_dur(hz.human_dur(n)), n)

    def test_dur_clock_roundtrip(self):
        for n in (3725, 90061, 125):
            with self.subTest(n=n):
                self.assertEqual(hz.parse_dur(hz.human_dur(n, clock=True)), n)


class TestNonFinite(unittest.TestCase):
    """inf / nan / overflow must be rejected in every domain and direction (no nonsense, no crash)."""

    def test_format_rejects_non_finite(self):
        for fn in (hz.human_bytes, hz.human_count, hz.human_dur):
            for bad in ("inf", "-inf", "nan", "1e999"):
                with self.subTest(fn=fn.__name__, bad=bad):
                    with self.assertRaises(hz.ValueParseError):
                        fn(bad)

    def test_count_group_rejects_non_finite(self):
        for bad in ("inf", "nan", "1e999"):
            with self.subTest(bad=bad):
                with self.assertRaises(hz.ValueParseError):
                    hz.human_count(bad, group=True)

    def test_parse_rejects_non_finite(self):
        for fn in (hz.parse_bytes, hz.parse_count, hz.parse_dur):
            for bad in ("inf", "nan", "1e999"):
                with self.subTest(fn=fn.__name__, bad=bad):
                    with self.assertRaises(hz.ValueParseError):
                        fn(bad)


class TestCLI(unittest.TestCase):
    def test_format_each_domain(self):
        self.assertEqual(run(["bytes", "1500000"]), (0, "1.5 MB\n", ""))
        self.assertEqual(run(["count", "1234567"]), (0, "1.23M\n", ""))
        self.assertEqual(run(["dur", "3725"]), (0, "1h 2m 5s\n", ""))

    def test_dur_value_with_spaces_from_args(self):
        # "1h 2m 5s" arrives as three argv tokens; they must rejoin.
        code, out, err = run(["dur", "--parse", "1h", "2m", "5s"])
        self.assertEqual((code, out), (0, "3725\n"))

    def test_parse_direction(self):
        self.assertEqual(run(["bytes", "--parse", "1.5 MB"])[:2], (0, "1500000\n"))
        self.assertEqual(run(["count", "-p", "1.23M"])[:2], (0, "1230000\n"))

    def test_negative_value_argument(self):
        self.assertEqual(run(["bytes", "-512"])[:2], (0, "-512 B\n"))
        self.assertEqual(run(["count", "-1234567"])[:2], (0, "-1.23M\n"))

    def test_double_dash(self):
        self.assertEqual(run(["bytes", "--", "-512"])[:2], (0, "-512 B\n"))

    def test_value_error_exit_1(self):
        code, out, err = run(["bytes", "abc"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertTrue(err.strip())
        self.assertNotIn("Traceback", err)

    def test_usage_error_exit_2(self):
        for args in (["frobnicate", "5"], [], ["dur", "--iec", "5"], ["bytes", "--xyz"]):
            with self.subTest(args=args):
                code, out, err = run(args)
                self.assertEqual(code, 2)
                self.assertNotIn("Traceback", err)

    def test_help_is_accurate_and_exits_0(self):
        code, out, err = run(["--help"])
        self.assertEqual(code, 0)
        # every flag the parser accepts is documented
        for flag in ("--parse", "--iec", "--group", "--clock", "--precision", "--version", "bytes", "count", "dur"):
            self.assertIn(flag, out, f"{flag} missing from --help")

    def test_version(self):
        code, out, err = run(["--version"])
        self.assertEqual(code, 0)
        self.assertIn(hz.VERSION, out)

    def test_stdin_line_mode(self):
        code, out, err = run(["bytes"], stdin="1500000\n2048\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, "1.5 MB\n2.05 kB\n")

    def test_stdin_bad_line_reports_and_exits_1_but_keeps_good(self):
        code, out, err = run(["count"], stdin="1000\nbad\n2000\n")
        self.assertEqual(code, 1)
        self.assertEqual(out, "1K\n2K\n")
        self.assertIn("bad", err)
        self.assertNotIn("Traceback", err)

    def test_empty_stdin_is_ok(self):
        self.assertEqual(run(["bytes"], stdin="")[0], 0)

    def test_no_traceback_on_any_garbage(self):
        for args in (["dur", "1:2:3:4:5"], ["bytes", "5", "QB"], ["count", "1.2X"]):
            with self.subTest(args=args):
                code, out, err = run(args)
                self.assertNotIn("Traceback", err)

    def test_non_finite_exits_1_no_traceback_every_domain(self):
        for dom in ("bytes", "count", "dur"):
            for bad in ("inf", "nan", "1e999"):
                for extra in ([], ["--parse"]):
                    with self.subTest(dom=dom, bad=bad, extra=extra):
                        code, out, err = run([dom] + extra + [bad])
                        self.assertEqual(code, 1, f"{dom} {extra} {bad}: {err}")
                        self.assertNotIn("Traceback", err)
                        self.assertEqual(out, "")

    def test_stdin_non_finite_line_keeps_good_lines(self):
        # one inf line must not abort the stream (the loop catches the finite-check error)
        code, out, err = run(["dur"], stdin="3725\ninf\n90\n")
        self.assertEqual(out, "1h 2m 5s\n1m 30s\n")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)

    def test_dash_value_reads_stdin(self):
        code, out, err = run(["bytes", "-"], stdin="1500000\n")
        self.assertEqual((code, out), (0, "1.5 MB\n"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
