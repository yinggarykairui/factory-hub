#!/usr/bin/env python3
"""Tests for chrono. Run: python3 -m pytest tests/ -q  (or python3 tests/test_chrono.py)."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHRONO_PATH = ROOT / "chrono"

# Load the extensionless `chrono` executable as a module for unit testing.
_spec = importlib.util.spec_from_loader(
    "chrono_mod", importlib.machinery.SourceFileLoader("chrono_mod", str(CHRONO_PATH))
)
ch = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ch)

UTC = timezone.utc


def cli(*args, env=None):
    """Run chrono as a subprocess; return (rc, stdout, stderr)."""
    import os
    run_env = dict(os.environ)
    if env:
        run_env.update(env)
    proc = subprocess.run(
        [sys.executable, str(CHRONO_PATH), *args],
        capture_output=True, text=True, env=run_env,
    )
    return proc.returncode, proc.stdout, proc.stderr


class TestTimestampParsing(unittest.TestCase):
    def test_epoch_zero(self):
        dt = ch.parse_instant("0")
        self.assertEqual(dt, datetime(1970, 1, 1, tzinfo=UTC))

    def test_seconds(self):
        dt = ch.parse_instant("1700000000")
        self.assertEqual(dt, datetime.fromtimestamp(1700000000, tz=UTC))

    def test_auto_unit_ms(self):
        # 13 digits -> milliseconds; same instant as 1700000000 s.
        dt = ch.parse_instant("1700000000000")
        self.assertEqual(dt, datetime.fromtimestamp(1700000000, tz=UTC))

    def test_auto_unit_us(self):
        dt = ch.parse_instant("1700000000000000")
        self.assertEqual(dt, datetime.fromtimestamp(1700000000, tz=UTC))

    def test_auto_unit_ns(self):
        dt = ch.parse_instant("1700000000000000000")
        self.assertEqual(dt, datetime.fromtimestamp(1700000000, tz=UTC))

    def test_forced_unit(self):
        dt = ch.parse_instant("1700000000", unit="ms")
        self.assertEqual(dt, datetime.fromtimestamp(1700000.0, tz=UTC))

    def test_negative_pre_1970(self):
        dt = ch.parse_instant("-86400")
        self.assertEqual(dt, datetime(1969, 12, 31, tzinfo=UTC))

    def test_float_timestamp(self):
        dt = ch.parse_instant("1700000000.5")
        self.assertEqual(dt.microsecond, 500000)

    def test_auto_unit_detects_by_digits(self):
        self.assertEqual(ch._auto_unit("1700000000"), "s")
        self.assertEqual(ch._auto_unit("1700000000000"), "ms")
        self.assertEqual(ch._auto_unit("1700000000000000"), "us")
        self.assertEqual(ch._auto_unit("1700000000000000000"), "ns")
        self.assertEqual(ch._auto_unit("0"), "s")


class TestISOParsing(unittest.TestCase):
    def test_iso_z(self):
        dt = ch.parse_instant("2026-12-24T12:00:00Z")
        self.assertEqual(dt, datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC))

    def test_iso_roundtrip_to_epoch(self):
        dt = ch.parse_instant("2026-12-24T12:00:00Z")
        self.assertEqual(round(dt.timestamp()), 1798113600)

    def test_iso_with_offset(self):
        # +05:00 means the UTC instant is five hours earlier.
        dt = ch.parse_instant("2026-12-24T12:00:00+05:00")
        self.assertEqual(dt, datetime(2026, 12, 24, 7, 0, 0, tzinfo=UTC))

    def test_iso_date_only_is_midnight_utc(self):
        dt = ch.parse_instant("2026-12-24")
        self.assertEqual(dt, datetime(2026, 12, 24, 0, 0, 0, tzinfo=UTC))

    def test_iso_naive_is_utc(self):
        dt = ch.parse_instant("2026-12-24T12:00:00")
        self.assertEqual(dt, datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC))


class TestNow(unittest.TestCase):
    def test_now_default(self):
        before = datetime.now(tz=UTC)
        dt = ch.parse_instant(None)
        after = datetime.now(tz=UTC)
        self.assertTrue(before <= dt <= after)

    def test_now_word(self):
        dt = ch.parse_instant("now")
        self.assertEqual(dt.tzinfo, UTC)

    def test_now_case_insensitive(self):
        self.assertIsNotNone(ch.parse_instant("NOW"))


class TestGarbage(unittest.TestCase):
    def test_junk_string(self):
        with self.assertRaises(ch.ChronoError):
            ch.parse_instant("zzz")

    def test_empty_string(self):
        with self.assertRaises(ch.ChronoError):
            ch.parse_instant("")

    def test_infinity(self):
        with self.assertRaises(ch.ChronoError):
            ch.parse_instant("1e999")

    def test_out_of_range(self):
        # 12 digits -> auto-detected as seconds -> ~year 33658, out of range.
        with self.assertRaises(ch.ChronoError):
            ch.parse_instant("999999999999")

    def test_out_of_range_big_seconds(self):
        with self.assertRaises(ch.ChronoError):
            ch.parse_instant("1000000000000", unit="s")  # year 33658

    def test_unit_with_now_rejected(self):
        with self.assertRaises(ch.ChronoError):
            ch.parse_instant("now", unit="s")

    def test_unit_with_iso_rejected(self):
        with self.assertRaises(ch.ChronoError):
            ch.parse_instant("2026-12-24", unit="s")

    def test_nan(self):
        with self.assertRaises(ch.ChronoError):
            ch.parse_instant("nan")

    def test_nan_gives_number_error(self):
        # nan/inf should read as "not a finite number", not "not an ISO string".
        for word in ("nan", "inf", "-inf", "infinity"):
            with self.assertRaises(ch.ChronoError) as cm:
                ch.parse_instant(word)
            self.assertIn("finite number", str(cm.exception))


class TestZones(unittest.TestCase):
    def test_utc_zone(self):
        self.assertIs(ch.resolve_zone("UTC"), UTC)
        self.assertIs(ch.resolve_zone("utc"), UTC)

    def test_local_is_none(self):
        self.assertIsNone(ch.resolve_zone(None))

    def test_named_zone(self):
        z = ch.resolve_zone("America/New_York")
        self.assertIsNotNone(z)

    def test_unknown_zone(self):
        with self.assertRaises(ch.ChronoError):
            ch.resolve_zone("Mars/Olympus")


class TestRelative(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC)

    def test_just_now(self):
        self.assertEqual(ch.relative_phrase(self.now, now=self.now), "just now")

    def test_days_ago(self):
        dt = datetime(2026, 12, 21, 12, 0, 0, tzinfo=UTC)
        self.assertEqual(ch.relative_phrase(dt, now=self.now), "3 days ago")

    def test_in_hours(self):
        dt = datetime(2026, 12, 24, 16, 0, 0, tzinfo=UTC)
        self.assertEqual(ch.relative_phrase(dt, now=self.now), "in 4 hours")

    def test_one_day_singular(self):
        dt = datetime(2026, 12, 23, 12, 0, 0, tzinfo=UTC)
        self.assertEqual(ch.relative_phrase(dt, now=self.now), "1 day ago")

    def test_in_one_minute(self):
        dt = datetime(2026, 12, 24, 12, 1, 0, tzinfo=UTC)
        self.assertEqual(ch.relative_phrase(dt, now=self.now), "in 1 minute")


class TestRepresentations(unittest.TestCase):
    def test_rfc2822(self):
        dt = datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC)
        self.assertEqual(ch._rfc2822(dt), "Thu, 24 Dec 2026 12:00:00 +0000")

    def test_json_obj_fields(self):
        dt = ch.parse_instant("2026-12-24T12:00:00Z")
        obj = ch.to_json_obj(dt, UTC, now=dt)
        for key in ("unix_seconds", "unix_millis", "iso_utc", "iso_local",
                    "rfc2822", "day_of_week", "relative"):
            self.assertIn(key, obj)
        self.assertEqual(obj["unix_seconds"], 1798113600)
        self.assertEqual(obj["day_of_week"], "Thursday")

    def test_table_has_labels(self):
        dt = ch.parse_instant("0")
        table = ch.render_table(ch.representations(dt, UTC, now=dt))
        self.assertIn("unix seconds", table)
        self.assertIn("1970-01-01T00:00:00+00:00", table)


class TestCLI(unittest.TestCase):
    def test_no_args_runs(self):
        rc, out, err = cli()
        self.assertEqual(rc, 0, err)
        self.assertIn("unix seconds", out)

    def test_now_runs(self):
        rc, out, err = cli("now")
        self.assertEqual(rc, 0, err)

    def test_epoch_zero_utc(self):
        rc, out, err = cli("0", "--utc")
        self.assertEqual(rc, 0, err)
        self.assertIn("1970-01-01T00:00:00+00:00", out)

    def test_iso_input(self):
        rc, out, err = cli("2026-12-24T12:00:00Z", "--utc")
        self.assertEqual(rc, 0, err)
        self.assertIn("1798113600", out)

    def test_json_mode_valid(self):
        rc, out, err = cli("0", "--json", "--utc")
        self.assertEqual(rc, 0, err)
        obj = json.loads(out)
        self.assertEqual(obj["unix_seconds"], 0)

    def test_format_mode_single_line(self):
        rc, out, err = cli("0", "--format", "%Y", "--utc")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), "1970")

    def test_no_duplicate_local_line_on_utc_host(self):
        # On a UTC host the default output must not repeat the UTC line as "local".
        rc, out, err = cli("1700000000", env={"TZ": "UTC"})
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.count("2023-11-14T22:13:20+00:00"), 1)
        self.assertNotIn("local", out)

    def test_local_line_shown_on_offset_host(self):
        # On a host with a real offset the local line appears and differs.
        rc, out, err = cli("1700000000", env={"TZ": "America/Los_Angeles"})
        self.assertEqual(rc, 0, err)
        self.assertIn("local PST", out)
        self.assertIn("2023-11-14T14:13:20-08:00", out)

    def test_tz_shifts_from_utc(self):
        rc, out, err = cli("2026-12-24T12:00:00Z", "--tz", "America/New_York")
        self.assertEqual(rc, 0, err)
        # NY is UTC-5 in December -> 07:00 local, UTC line still 12:00.
        self.assertIn("2026-12-24T07:00:00-05:00", out)
        self.assertIn("2026-12-24T12:00:00+00:00", out)

    def test_bad_input_exit_2_no_traceback(self):
        rc, out, err = cli("zzz")
        self.assertEqual(rc, 2)
        self.assertIn("chrono:", err)
        self.assertNotIn("Traceback", err)

    def test_empty_input_exit_2(self):
        rc, out, err = cli("")
        self.assertEqual(rc, 2)
        self.assertNotIn("Traceback", err)

    def test_overflow_exit_2(self):
        rc, out, err = cli("1e999")
        self.assertEqual(rc, 2)
        self.assertNotIn("Traceback", err)

    def test_unknown_tz_exit_2(self):
        rc, out, err = cli("0", "--tz", "Mars/Olympus")
        self.assertEqual(rc, 2)
        self.assertIn("unknown time zone", err)

    def test_utc_and_tz_conflict(self):
        rc, out, err = cli("0", "--utc", "--tz", "UTC")
        self.assertEqual(rc, 2)

    def test_bad_unit_rejected_by_argparse(self):
        rc, out, err = cli("0", "--unit", "fortnights")
        self.assertEqual(rc, 2)  # argparse choices -> exit 2

    def test_help_lists_flags(self):
        rc, out, err = cli("--help")
        self.assertEqual(rc, 0)
        for flag in ("--unit", "--tz", "--utc", "--json", "--format", "--version"):
            self.assertIn(flag, out)

    def test_version(self):
        rc, out, err = cli("--version")
        self.assertEqual(rc, 0)
        self.assertIn("chrono", out)

    def test_bad_format_exit_2(self):
        # An invalid strftime directive should be a clean error, not a crash.
        rc, out, err = cli("0", "--format", "%Q", "--utc")
        # %Q is non-standard; glibc passes it through, so accept 0 or 2 but no traceback.
        self.assertIn(rc, (0, 2))
        self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
