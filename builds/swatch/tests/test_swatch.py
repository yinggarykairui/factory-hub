#!/usr/bin/env python3
"""Tests for swatch. Run: python3 -m pytest tests/ -q  (or python3 tests/test_swatch.py)."""
import importlib.util
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SWATCH_PATH = ROOT / "swatch"

# Load the extensionless `swatch` executable as a module for unit testing.
_spec = importlib.util.spec_from_loader(
    "swatch_mod", importlib.machinery.SourceFileLoader("swatch_mod", str(SWATCH_PATH))
)
sw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sw)


class TestParsing(unittest.TestCase):
    def test_hex_6(self):
        c = sw.parse_color("#663399")
        self.assertEqual((c.r, c.g, c.b), (102, 51, 153))

    def test_hex_3_expands(self):
        self.assertEqual(sw.parse_color("#639").hex(), "#663399")

    def test_hex_no_hash(self):
        self.assertEqual(sw.parse_color("663399").hex(), "#663399")

    def test_hex_8_alpha(self):
        c = sw.parse_color("#ff000080")
        self.assertEqual((c.r, c.g, c.b), (255, 0, 0))
        self.assertAlmostEqual(c.a, 128 / 255, places=3)

    def test_hex_4_alpha(self):
        c = sw.parse_color("#f008")
        self.assertEqual((c.r, c.g, c.b), (255, 0, 0))

    def test_hex_bad_length(self):
        with self.assertRaises(sw.ColorError):
            sw.parse_color("#12345")

    def test_hex_bad_digit(self):
        with self.assertRaises(sw.ColorError):
            sw.parse_color("#gggggg")

    def test_rgb(self):
        self.assertEqual(sw.parse_color("rgb(102, 51, 153)").hex(), "#663399")

    def test_rgb_no_spaces(self):
        self.assertEqual(sw.parse_color("rgb(102,51,153)").hex(), "#663399")

    def test_rgb_percent(self):
        self.assertEqual(sw.parse_color("rgb(100%, 0%, 0%)").hex(), "#ff0000")

    def test_rgba(self):
        c = sw.parse_color("rgba(255, 0, 0, 0.5)")
        self.assertTrue(c.has_alpha)

    def test_rgb_slash_alpha(self):
        c = sw.parse_color("rgb(255 0 0 / 50%)")
        self.assertEqual((c.r, c.g, c.b), (255, 0, 0))
        self.assertAlmostEqual(c.a, 0.5, places=2)

    def test_rgb_wrong_count(self):
        with self.assertRaises(sw.ColorError):
            sw.parse_color("rgb(1, 2)")

    def test_rgb_nonnumber(self):
        with self.assertRaises(sw.ColorError):
            sw.parse_color("rgb(300,-1,x)")

    def test_rgb_non_finite_rejected(self):
        # Regression: float() accepts these; they must not reach the clamp.
        for bad in ("rgb(inf,0,0)", "rgb(nan,0,0)", "rgb(-inf,0,0)",
                    "rgb(infinity,0,0)", "rgb(1e400,0,0)"):
            with self.assertRaises(sw.ColorError, msg=bad):
                sw.parse_color(bad)

    def test_hsl_non_finite_rejected(self):
        for bad in ("hsl(nan,50%,50%)", "hsl(inf,50%,50%)"):
            with self.assertRaises(sw.ColorError, msg=bad):
                sw.parse_color(bad)

    def test_hsl_deg_suffix(self):
        self.assertEqual(sw.parse_color("hsl(200deg, 90%, 55%)").hex(),
                         sw.parse_color("hsl(200, 90%, 55%)").hex())

    def test_rgb_clamps(self):
        self.assertEqual(sw.parse_color("rgb(300, -1, 0)").hex(), "#ff0000")

    def test_hsl(self):
        self.assertEqual(sw.parse_color("hsl(270, 50%, 40%)").hex(), "#663399")

    def test_hsl_wraps_and_clamps(self):
        # 400 -> 40 deg; l clamped to 0 -> black regardless of hue.
        self.assertEqual(sw.parse_color("hsl(400, 120%, -5%)").hex(), "#000000")

    def test_named(self):
        self.assertEqual(sw.parse_color("rebeccapurple").hex(), "#663399")

    def test_named_case_insensitive(self):
        self.assertEqual(sw.parse_color("ReBeccaPurple").hex(), "#663399")

    def test_unknown_name(self):
        with self.assertRaises(sw.ColorError):
            sw.parse_color("notacolor")

    def test_unknown_func(self):
        with self.assertRaises(sw.ColorError):
            sw.parse_color("cmyk(0,0,0,0)")

    def test_empty(self):
        with self.assertRaises(sw.ColorError):
            sw.parse_color("   ")

    def test_all_input_formats_same_color(self):
        forms = ["#639", "#663399", "663399", "rgb(102,51,153)",
                 "hsl(270,50%,40%)", "rebeccapurple"]
        hexes = {sw.parse_color(f).hex() for f in forms}
        self.assertEqual(hexes, {"#663399"})


class TestFormatting(unittest.TestCase):
    def test_rgb_str(self):
        self.assertEqual(sw.parse_color("#ff6600").rgb_str(), "rgb(255, 102, 0)")

    def test_hsl_str(self):
        self.assertEqual(sw.parse_color("#ff6600").hsl_str(), "hsl(24, 100%, 50%)")

    def test_rgba_str(self):
        self.assertEqual(sw.parse_color("#ff000080").rgb_str(),
                         "rgba(255, 0, 0, %s)" % sw._fmt_alpha(128 / 255))

    def test_alpha_fmt(self):
        self.assertEqual(sw._fmt_alpha(0.5), "0.5")
        self.assertEqual(sw._fmt_alpha(1.0), "1")
        self.assertEqual(sw._fmt_alpha(0.0), "0")

    def test_name_lookup(self):
        self.assertEqual(sw.parse_color("#ff6347").name(), "tomato")

    def test_name_none_for_odd(self):
        self.assertIsNone(sw.parse_color("#123456").name())

    def test_name_none_with_alpha(self):
        # A semi-transparent red is not "red".
        self.assertIsNone(sw.parse_color("rgba(255,0,0,0.5)").name())

    def test_hex8_only_when_transparent(self):
        self.assertEqual(sw.parse_color("rgb(255,0,0)").hex(), "#ff0000")


class TestHarmonies(unittest.TestCase):
    def test_complement_hue(self):
        base = sw.parse_color("hsl(200, 90%, 55%)")
        comp = sw.complement(base)[0]
        self.assertAlmostEqual(comp.hsl()[0], 20, delta=1)

    def test_analogous_count_and_hues(self):
        base = sw.parse_color("hsl(200, 90%, 55%)")
        a = sw.analogous(base)
        self.assertEqual(len(a), 2)
        hues = sorted(round(c.hsl()[0]) for c in a)
        self.assertEqual(hues, [170, 230])

    def test_triad_count_and_hues(self):
        base = sw.parse_color("hsl(200, 90%, 55%)")
        t = sw.triad(base)
        self.assertEqual(len(t), 2)
        hues = sorted(round(c.hsl()[0]) for c in t)
        self.assertEqual(hues, [80, 320])

    def test_shades_count(self):
        base = sw.parse_color("tomato")
        self.assertEqual(len(sw.shades(base, 5)), 5)

    def test_shades_one_is_identity(self):
        base = sw.parse_color("tomato")
        s = sw.shades(base, 1)
        self.assertEqual(len(s), 1)
        self.assertEqual(s[0].hex(), base.hex())

    def test_build_rows_shades_one_no_duplicate(self):
        # --shades 1 should not print a shade row identical to the input row.
        base = sw.parse_color("red")
        args = sw.make_parser().parse_args(["red", "--shades", "1"])
        rows = sw.build_rows(base, args)
        self.assertEqual([label for label, _ in rows], ["input"])

    def test_shades_ramp_descends(self):
        base = sw.parse_color("tomato")
        lights = [c.hsl()[2] for c in sw.shades(base, 5)]
        self.assertEqual(lights, sorted(lights, reverse=True))

    def test_shades_preserve_hue(self):
        base = sw.parse_color("hsl(9, 100%, 64%)")
        for c in sw.shades(base, 6):
            # Lightness extremes can drift hue slightly after 8-bit rounding.
            if 5 < c.hsl()[2] < 95:
                self.assertAlmostEqual(c.hsl()[0], 9, delta=2)


class TestRendering(unittest.TestCase):
    def test_swatch_block_has_escape_when_on(self):
        c = sw.parse_color("#ff0000")
        self.assertIn("\x1b[48;2;255;0;0m", sw.swatch_block(c, True))

    def test_swatch_block_empty_when_off(self):
        self.assertEqual(sw.swatch_block(sw.parse_color("#ff0000"), False), "")

    def test_format_rows_plain_has_no_escape(self):
        rows = [("", sw.parse_color("#ff0000"))]
        out = sw.format_rows(rows, color_on=False)
        self.assertNotIn("\x1b", out)
        self.assertIn("#ff0000", out)

    def test_safe_neutralizes_control(self):
        self.assertNotIn("\x1b", sw._safe("\x1b[31mX\x07"))

    def test_safe_truncates(self):
        self.assertTrue(sw._safe("z" * 5000).endswith("..."))
        self.assertLess(len(sw._safe("z" * 5000)), 60)


class TestCLI(unittest.TestCase):
    def run_cli(self, args, stdin="", env=None):
        e = dict(os.environ)
        e.pop("NO_COLOR", None)
        if env:
            e.update(env)
        return subprocess.run(
            [sys.executable, str(SWATCH_PATH)] + args,
            input=stdin, capture_output=True, text=True, env=e,
        )

    def test_basic(self):
        r = self.run_cli(["#ff6600", "--plain"])
        self.assertEqual(r.returncode, 0)
        self.assertIn("#ff6600", r.stdout)
        self.assertIn("rgb(255, 102, 0)", r.stdout)

    def test_stdin(self):
        r = self.run_cli(["--plain"], stdin="#f00\n#0f0\n#00f\n")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.count("\n"), 3)

    def test_garbage_continues(self):
        r = self.run_cli(["--plain"], stdin="nope\n#ff0000\n")
        self.assertEqual(r.returncode, 1)          # had an error
        self.assertIn("#ff0000", r.stdout)         # but the good one printed
        self.assertIn("nope", r.stderr)

    def test_all_bad(self):
        r = self.run_cli(["zzz", "--plain"])
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "")

    def test_no_input(self):
        r = self.run_cli(["--plain"], stdin="")
        self.assertEqual(r.returncode, 2)

    def test_no_color_env_suppresses_escape(self):
        r = self.run_cli(["#ff0000", "--color"], env={"NO_COLOR": "1"})
        self.assertNotIn("\x1b", r.stdout)

    def test_force_color(self):
        r = self.run_cli(["#ff0000", "--color"])
        self.assertIn("\x1b[48;2;255;0;0m", r.stdout)

    def test_pipe_default_no_color(self):
        # stdout is a pipe here (captured), so swatches are off by default.
        r = self.run_cli(["#ff0000"])
        self.assertNotIn("\x1b", r.stdout)

    def test_help(self):
        r = self.run_cli(["--help"])
        self.assertEqual(r.returncode, 0)
        for flag in ("--shades", "--complement", "--analogous", "--triad",
                     "--plain", "--color", "--version"):
            self.assertIn(flag, r.stdout)

    def test_version(self):
        r = self.run_cli(["--version"])
        self.assertEqual(r.returncode, 0)
        self.assertIn("swatch", r.stdout)

    def test_negative_shades(self):
        r = self.run_cli(["red", "--shades", "-3"])
        self.assertEqual(r.returncode, 2)

    def test_midstream_crash_recovery(self):
        # A bad color mid-stream must not abort: valid colors before and after
        # it still print, and the exit code flags the error.
        r = self.run_cli(["--plain"], stdin="#00ff00\nrgb(inf,0,0)\n#0000ff\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("#00ff00", r.stdout)
        self.assertIn("#0000ff", r.stdout)
        self.assertNotIn("Traceback", r.stderr)

    def test_no_traceback_on_non_finite(self):
        r = self.run_cli(["rgb(inf,0,0)", "--plain"])
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)

    def test_harmony_labels(self):
        r = self.run_cli(["hsl(200,90%,55%)", "--complement", "--plain"])
        self.assertIn("input", r.stdout)
        self.assertIn("complement", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
