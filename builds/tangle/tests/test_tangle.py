#!/usr/bin/env python3
"""Tests for tangle. Run: python3 -m pytest tests/ -q  (or python3 tests/test_tangle.py)."""
import importlib.machinery
import importlib.util
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TANGLE_PATH = ROOT / "tangle"

# Load the extensionless `tangle` executable as a module for unit testing.
_spec = importlib.util.spec_from_loader(
    "tangle_mod",
    importlib.machinery.SourceFileLoader("tangle_mod", str(TANGLE_PATH)),
)
tg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tg)

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def run(args, env=None, stdin=None):
    """Invoke the CLI as a subprocess; return (returncode, stdout, stderr)."""
    e = dict(os.environ)
    # Strip colour-forcing vars so a test's own expectation is not overridden.
    for k in ("NO_COLOR", "FORCE_COLOR", "CLICOLOR_FORCE", "COLORTERM"):
        e.pop(k, None)
    if env:
        e.update(env)
    proc = subprocess.run(
        [sys.executable, str(TANGLE_PATH)] + list(args),
        input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, env=e,
    )
    return proc.returncode, proc.stdout, proc.stderr


# ---- argument parsing -----------------------------------------------------

class TestParseArgs(unittest.TestCase):
    def test_defaults(self):
        o = tg.parse_args([])
        self.assertEqual(o["action"], "run")
        self.assertIsNone(o["width"])
        self.assertIsNone(o["height"])
        self.assertIsNone(o["seed"])
        self.assertEqual(o["tiles"], tg.DEFAULT_TILES)
        self.assertEqual(o["palette"], tg.DEFAULT_PALETTE)
        self.assertEqual(o["gradient"], tg.DEFAULT_GRADIENT)
        self.assertEqual(o["bias"], 0.5)
        self.assertIsNone(o["color"])
        self.assertFalse(o["ascii"])

    def test_long_and_short_forms_agree(self):
        a = tg.parse_args(["-w", "10", "-H", "5", "-t", "slash", "-p", "ocean"])
        b = tg.parse_args(["--width", "10", "--height", "5", "--tiles", "slash", "--palette", "ocean"])
        self.assertEqual(a, b)

    def test_equals_form(self):
        o = tg.parse_args(["--width=40", "--palette=ember"])
        self.assertEqual(o["width"], 40)
        self.assertEqual(o["palette"], "ember")

    def test_color_flags(self):
        self.assertIs(tg.parse_args(["--color"])["color"], True)
        self.assertIs(tg.parse_args(["--no-color"])["color"], False)
        self.assertIsNone(tg.parse_args([])["color"])

    def test_help_and_version_actions(self):
        self.assertEqual(tg.parse_args(["--help"])["action"], "help")
        self.assertEqual(tg.parse_args(["-h"])["action"], "help")
        self.assertEqual(tg.parse_args(["--version"])["action"], "version")
        self.assertEqual(tg.parse_args(["-V"])["action"], "version")

    def test_help_wins_even_with_other_flags(self):
        # --help short-circuits, so a later bad flag is never reached.
        self.assertEqual(tg.parse_args(["--help", "--frobnicate"])["action"], "help")

    def test_seed_is_kept_as_string(self):
        self.assertEqual(tg.parse_args(["-s", "sunday"])["seed"], "sunday")
        self.assertEqual(tg.parse_args(["-s", "42"])["seed"], "42")

    def test_double_dash_ends_options(self):
        with self.assertRaises(tg.UsageError):
            tg.parse_args(["--", "whatever"])

    def test_bare_double_dash_alone_is_fine(self):
        o = tg.parse_args(["-w", "3", "--"])
        self.assertEqual(o["width"], 3)

    def test_errors(self):
        for bad in (["-w", "abc"], ["-w", "0"], ["-w", "-5"], ["-w", "99999"],
                    ["-H", "0"], ["--bias", "2"], ["--bias", "-1"],
                    ["--bias", "nan"], ["--bias", "inf"], ["--bias", "xyz"],
                    ["-t", "nope"], ["-p", "nope"], ["-g", "nope"],
                    ["--frobnicate"], ["-w"], ["--seed"]):
            with self.assertRaises(tg.UsageError, msg="expected failure for %r" % bad):
                tg.parse_args(bad)


class TestDimAndBiasHelpers(unittest.TestCase):
    def test_dim_bounds(self):
        self.assertEqual(tg._parse_dim("--width", "1"), 1)
        self.assertEqual(tg._parse_dim("--width", str(tg.MAX_DIM)), tg.MAX_DIM)
        for bad in ("0", "-1", str(tg.MAX_DIM + 1), "x", "1.5", ""):
            with self.assertRaises(tg.UsageError):
                tg._parse_dim("--width", bad)

    def test_bias_bounds(self):
        self.assertEqual(tg._parse_bias("0"), 0.0)
        self.assertEqual(tg._parse_bias("1"), 1.0)
        self.assertAlmostEqual(tg._parse_bias("0.25"), 0.25)
        for bad in ("-0.01", "1.01", "nan", "inf", "-inf", "x", ""):
            with self.assertRaises(tg.UsageError):
                tg._parse_bias(bad)


# ---- seed -----------------------------------------------------------------

class TestSeed(unittest.TestCase):
    def test_int_passthrough(self):
        self.assertEqual(tg.seed_value("42"), 42)
        self.assertEqual(tg.seed_value("-7"), -7)

    def test_none(self):
        self.assertIsNone(tg.seed_value(None))

    def test_string_is_stable(self):
        # The whole point: a text seed is reproducible across processes, unlike
        # Python's salted hash().
        self.assertEqual(tg.seed_value("sunday"), tg.seed_value("sunday"))
        self.assertNotEqual(tg.seed_value("sunday"), tg.seed_value("monday"))

    def test_string_seed_is_int(self):
        self.assertIsInstance(tg.seed_value("héllo"), int)


# ---- rendering ------------------------------------------------------------

class TestRender(unittest.TestCase):
    def _plain(self, **kw):
        kw.setdefault("seed", 1)
        kw.setdefault("glyphs", tg.TILE_SETS["half"])
        kw.setdefault("bias", 0.5)
        kw.setdefault("anchors", tg.PALETTES["dusk"])
        kw.setdefault("gradient", "diagonal")
        kw.setdefault("use_color", False)
        return tg.render(kw["width"], kw["height"], kw["seed"], kw["glyphs"],
                         kw["bias"], kw["anchors"], kw["gradient"], kw["use_color"])

    def test_dimensions(self):
        art = self._plain(width=12, height=5)
        lines = art.split("\n")
        self.assertEqual(len(lines), 5)
        for ln in lines:
            self.assertEqual(len(ln), 12)  # no colour -> one glyph per cell

    def test_reproducible(self):
        self.assertEqual(self._plain(width=20, height=8, seed=99),
                         self._plain(width=20, height=8, seed=99))

    def test_seed_changes_pattern(self):
        self.assertNotEqual(self._plain(width=20, height=8, seed=1),
                            self._plain(width=20, height=8, seed=2))

    def test_bias_zero_is_all_first_glyph(self):
        g = tg.TILE_SETS["half"]
        art = self._plain(width=30, height=6, glyphs=g, bias=0.0)
        self.assertEqual(set(art.replace("\n", "")), {g[0]})

    def test_bias_one_is_all_second_glyph(self):
        g = tg.TILE_SETS["half"]
        art = self._plain(width=30, height=6, glyphs=g, bias=1.0)
        self.assertEqual(set(art.replace("\n", "")), {g[1]})

    def test_tri_uses_four_glyphs_and_ignores_bias(self):
        g = tg.TILE_SETS["tri"]
        # bias is ignored for a 4-glyph set, so bias=0.0 must NOT collapse it.
        art = self._plain(width=40, height=40, glyphs=g, bias=0.0, seed=3)
        self.assertEqual(set(art.replace("\n", "")), set(g))

    def test_plain_has_no_ansi(self):
        art = self._plain(width=20, height=4)
        self.assertNotIn("\x1b", art)

    def test_color_has_ansi_and_resets(self):
        art = self._plain(width=20, height=4, use_color=True)
        self.assertIn("\x1b[", art)
        for ln in art.split("\n"):
            self.assertTrue(ln.endswith("\x1b[0m"))
        # strip the codes and every row is still `width` glyphs
        for ln in art.split("\n"):
            self.assertEqual(len(ANSI.sub("", ln)), 20)

    def test_one_by_one(self):
        art = self._plain(width=1, height=1)
        self.assertEqual(len(art.split("\n")), 1)
        self.assertEqual(len(art), 1)


class TestGradient(unittest.TestCase):
    def test_color_endpoints(self):
        anchors = [(0, 0, 0), (255, 255, 255)]
        self.assertEqual(tg.gradient_color(anchors, 0.0), (0, 0, 0))
        self.assertEqual(tg.gradient_color(anchors, 1.0), (255, 255, 255))
        self.assertEqual(tg.gradient_color(anchors, 0.5), (128, 128, 128))

    def test_color_clamps(self):
        anchors = [(10, 20, 30), (40, 50, 60)]
        self.assertEqual(tg.gradient_color(anchors, -5), (10, 20, 30))
        self.assertEqual(tg.gradient_color(anchors, 5), (40, 50, 60))

    def test_single_anchor(self):
        self.assertEqual(tg.gradient_color([(7, 8, 9)], 0.3), (7, 8, 9))

    def test_t_ranges(self):
        for kind in tg.GRADIENTS:
            for (x, y) in ((0, 0), (9, 4), (5, 2)):
                t = tg.gradient_t(kind, x, y, 10, 5)
                self.assertGreaterEqual(t, 0.0)
                self.assertLessEqual(t, 1.0)

    def test_t_single_cell_is_safe(self):
        for kind in tg.GRADIENTS:
            self.assertEqual(tg.gradient_t(kind, 0, 0, 1, 1), 0.0)


# ---- colour resolution ----------------------------------------------------

class TestWantColor(unittest.TestCase):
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
        self.assertTrue(tg.want_color(True, self._Stream(False)))
        os.environ["FORCE_COLOR"] = "1"
        self.assertFalse(tg.want_color(False, self._Stream(True)))

    def test_no_color_beats_force_color(self):
        os.environ["NO_COLOR"] = "1"
        os.environ["FORCE_COLOR"] = "1"
        self.assertFalse(tg.want_color(None, self._Stream(True)))

    def test_force_color_on_non_tty(self):
        os.environ["FORCE_COLOR"] = "1"
        self.assertTrue(tg.want_color(None, self._Stream(False)))

    def test_term_dumb_off(self):
        os.environ["TERM"] = "dumb"
        self.assertFalse(tg.want_color(None, self._Stream(True)))

    def test_isatty_decides_when_unset(self):
        self.assertTrue(tg.want_color(None, self._Stream(True)))
        self.assertFalse(tg.want_color(None, self._Stream(False)))


class TestRgbTo256(unittest.TestCase):
    def test_range(self):
        for rgb in [(0, 0, 0), (255, 255, 255), (128, 64, 200), (10, 10, 10)]:
            n = tg._rgb_to_256(*rgb)
            self.assertTrue(16 <= n <= 255, "%r -> %d" % (rgb, n))

    def test_grey_uses_grey_ramp_or_ends(self):
        self.assertEqual(tg._rgb_to_256(0, 0, 0), 16)
        self.assertEqual(tg._rgb_to_256(255, 255, 255), 231)
        self.assertTrue(232 <= tg._rgb_to_256(128, 128, 128) <= 255)


# ---- the executable, end to end -------------------------------------------

class TestCli(unittest.TestCase):
    def test_version(self):
        code, out, err = run(["--version"])
        self.assertEqual(code, 0)
        self.assertIn(tg.VERSION, out)

    def test_help(self):
        code, out, err = run(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("usage: tangle", out)
        # every tile set, palette and gradient name is documented
        for name in list(tg.TILE_SETS) + list(tg.PALETTES) + list(tg.GRADIENTS):
            self.assertIn(name, out)

    def test_basic_run_shape(self):
        code, out, err = run(["-w", "15", "-H", "6"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        rows = out.rstrip("\n").split("\n")
        self.assertEqual(len(rows), 6)
        for r in rows:
            self.assertEqual(len(r), 15)  # piped -> no colour

    def test_usage_error_exit_code(self):
        code, out, err = run(["--frobnicate"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith("tangle:"))

    def test_no_traceback_on_bad_input(self):
        code, out, err = run(["-w", "abc"])
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)

    def test_piped_is_plain_by_default(self):
        code, out, err = run(["-w", "10", "-H", "3"])
        self.assertNotIn("\x1b", out)

    def test_color_flag_forces_ansi(self):
        code, out, err = run(["-w", "10", "-H", "3", "--color"])
        self.assertIn("\x1b[", out)

    def test_no_color_env(self):
        code, out, err = run(["-w", "10", "-H", "3", "--color"], env={"NO_COLOR": "1"})
        # explicit --color still wins over NO_COLOR (flag beats env)
        self.assertIn("\x1b[", out)
        code, out, err = run(["-w", "10", "-H", "3"], env={"FORCE_COLOR": "1"})
        self.assertIn("\x1b[", out)

    def test_truecolor_env(self):
        code, out, err = run(["-w", "6", "-H", "2", "--color"], env={"COLORTERM": "truecolor"})
        self.assertIn("\x1b[38;2;", out)  # 24-bit sequence
        code, out, err = run(["-w", "6", "-H", "2", "--color"])
        self.assertIn("\x1b[38;5;", out)  # 256-colour fallback

    def test_ascii_is_plain_ascii(self):
        code, out, err = run(["-w", "20", "-H", "4", "--ascii", "--color"])
        self.assertEqual(code, 0)
        self.assertNotIn("\x1b", out)           # --ascii forces colour off
        self.assertTrue(out.rstrip("\n").replace("\n", "").isascii())

    def test_reproducible_across_processes(self):
        _, a, _ = run(["-w", "20", "-H", "5", "-s", "sunday", "-p", "ember"])
        _, b, _ = run(["-w", "20", "-H", "5", "-s", "sunday", "-p", "ember"])
        self.assertEqual(a, b)

    def test_stdin_is_ignored(self):
        # tangle reads no stdin; feeding it some must not hang or change output.
        code, out, err = run(["-w", "8", "-H", "2", "-s", "x"], stdin="garbage\n" * 100)
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
