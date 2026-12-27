#!/usr/bin/env python3
"""Tests for codec. Run: python3 -m pytest tests/ -q  (or python3 tests/test_codec.py)."""
import importlib.machinery
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODEC_PATH = ROOT / "codec"

# Load the extensionless `codec` executable as a module for unit testing.
_spec = importlib.util.spec_from_loader(
    "codec_mod", importlib.machinery.SourceFileLoader("codec_mod", str(CODEC_PATH))
)
cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cc)


def run(args, stdin=None):
    """Invoke the CLI as a subprocess; return (returncode, stdout_bytes, stderr_text)."""
    proc = subprocess.run(
        [sys.executable, str(CODEC_PATH)] + list(args),
        input=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return proc.returncode, proc.stdout, proc.stderr.decode("utf-8", "replace")


ALL_CODECS = ["base64", "base64url", "base32", "hex", "url", "html", "rot13", "bin"]


class RoundTrip(unittest.TestCase):
    """done-checklist 1: decode(encode(x)) == x across inputs and codecs."""

    INPUTS = [
        b"hello",
        b"",                      # empty
        "日本語🎉".encode("utf-8"),  # multibyte UTF-8
        b"line one\nline two\n",  # embedded newlines
        b"a b&c<>?/\\=+",         # reserved/url/html chars
        bytes(range(0, 64)),      # raw byte range (for byte-domain codecs)
    ]
    # html/rot13 are character-oriented: only feed them valid UTF-8 text.
    TEXT_ONLY = {"html", "rot13"}

    def test_roundtrip(self):
        for name in ALL_CODECS:
            spec = cc.CODECS[name]
            for data in self.INPUTS:
                if name in self.TEXT_ONLY:
                    try:
                        data.decode("utf-8")
                    except UnicodeDecodeError:
                        continue  # not a valid text input for this codec
                with self.subTest(codec=name, data=data):
                    encoded = spec["encode"](data)
                    self.assertIsInstance(encoded, str)
                    decoded = spec["decode"](encoded)
                    self.assertEqual(decoded, data)


class KnownVectors(unittest.TestCase):
    """done-checklist 3: fixed, hand-checked encode vectors."""

    def test_base64(self):
        self.assertEqual(cc.CODECS["base64"]["encode"](b"hello"), "aGVsbG8=")

    def test_base64url_no_padding(self):
        # base64url emits without '=' padding; '?' would be '/' -> '_' in b64url.
        self.assertEqual(cc.CODECS["base64url"]["encode"](b"hello world?"),
                         "aGVsbG8gd29ybGQ_")

    def test_hex(self):
        self.assertEqual(cc.CODECS["hex"]["encode"](b"hi"), "6869")

    def test_rot13(self):
        self.assertEqual(cc.CODECS["rot13"]["encode"](b"Hello"), "Uryyb")
        # rot13 is its own inverse
        self.assertEqual(cc.CODECS["rot13"]["decode"]("Uryyb"), b"Hello")

    def test_url(self):
        self.assertEqual(cc.CODECS["url"]["encode"](b"a b&c"), "a%20b%26c")

    def test_html(self):
        self.assertEqual(cc.CODECS["html"]["encode"](b"<a>&"), "&lt;a&gt;&amp;")

    def test_base32(self):
        self.assertEqual(cc.CODECS["base32"]["encode"](b"hi"), "NBUQ====")

    def test_bin(self):
        self.assertEqual(cc.CODECS["bin"]["encode"](b"Hi"), "01001000 01101001")


class CliParity(unittest.TestCase):
    """done-checklist 2: argument and stdin inputs agree."""

    def test_arg_vs_stdin_encode(self):
        rc_a, out_a, _ = run(["base64", "hi"])
        rc_s, out_s, _ = run(["base64"], stdin=b"hi")   # printf-style, no newline
        self.assertEqual(rc_a, 0)
        self.assertEqual(rc_s, 0)
        self.assertEqual(out_a, out_s)
        self.assertEqual(out_a, b"aGk=\n")

    def test_decode_strips_trailing_newline_from_stdin(self):
        # `echo aGk= | codec -d base64` -> the shell adds \n, which decode ignores.
        rc, out, _ = run(["-d", "base64"], stdin=b"aGk=\n")
        self.assertEqual(rc, 0)
        self.assertEqual(out, b"hi\n")

    def test_pipe_roundtrip(self):
        rc1, out1, _ = run(["hex"], stdin=b"pipe me")
        rc2, out2, _ = run(["-d", "hex"], stdin=out1)
        self.assertEqual((rc1, rc2), (0, 0))
        self.assertEqual(out2, b"pipe me\n")

    def test_no_newline_flag(self):
        rc, out, _ = run(["-n", "base64", "hi"])
        self.assertEqual(rc, 0)
        self.assertEqual(out, b"aGk=")  # no trailing newline


class BadInput(unittest.TestCase):
    """done-checklist 4 & 5: clean errors, right exit codes, never a traceback."""

    def _assert_clean(self, stderr):
        self.assertNotIn("Traceback", stderr)
        self.assertTrue(stderr.strip(), "expected a message on stderr")

    def test_bad_base64_exits_1(self):
        rc, out, err = run(["-d", "base64", "not@valid!"])
        self.assertEqual(rc, 1)
        self.assertEqual(out, b"")
        self._assert_clean(err)

    def test_odd_hex_exits_1(self):
        rc, out, err = run(["-d", "hex", "abc"])
        self.assertEqual(rc, 1)
        self._assert_clean(err)

    def test_lone_percent_exits_1(self):
        rc, out, err = run(["-d", "url", "a%2"])
        self.assertEqual(rc, 1)
        self._assert_clean(err)
        self.assertNotIn("%%", err)  # the message shows a real '%'

    def test_bad_bin_exits_1(self):
        rc, out, err = run(["-d", "bin", "01012"])
        self.assertEqual(rc, 1)
        self._assert_clean(err)

    def test_base64url_rejects_standard_alphabet(self):
        rc, out, err = run(["-d", "base64url", "a+b/"])
        self.assertEqual(rc, 1)
        self._assert_clean(err)

    def test_unknown_codec_exits_2(self):
        rc, out, err = run(["bogus", "x"])
        self.assertEqual(rc, 2)
        self._assert_clean(err)

    def test_unknown_flag_exits_2(self):
        rc, out, err = run(["--nope", "base64", "x"])
        self.assertEqual(rc, 2)

    def test_no_codec_name_exits_2(self):
        rc, out, err = run([], stdin=b"")  # stdin piped (empty) but no codec name
        self.assertEqual(rc, 2)
        self._assert_clean(err)


class EdgeCases(unittest.TestCase):
    """done-checklist 7: empty, large, null bytes — no crash."""

    def test_empty_arg_encode(self):
        rc, out, _ = run(["base64", ""])
        self.assertEqual(rc, 0)
        self.assertEqual(out, b"\n")  # empty encodes to empty + newline

    def test_null_byte_roundtrip(self):
        payload = b"a\x00b\x00c"
        rc1, out1, _ = run(["base64"], stdin=payload)
        rc2, out2, _ = run(["-d", "base64"], stdin=out1.rstrip(b"\n"))
        self.assertEqual((rc1, rc2), (0, 0))
        self.assertEqual(out2.rstrip(b"\n"), payload)

    def test_large_input(self):
        payload = b"x" * 500_000
        rc1, out1, _ = run(["hex"], stdin=payload)
        rc2, out2, _ = run(["-d", "hex"], stdin=out1)
        self.assertEqual((rc1, rc2), (0, 0))
        self.assertEqual(out2.rstrip(b"\n"), payload)

    def test_empty_stdin_encodes_empty(self):
        rc, out, _ = run(["base64"], stdin=b"")
        self.assertEqual(rc, 0)
        self.assertEqual(out, b"\n")


class ListHelpDetect(unittest.TestCase):
    """done-checklist 6: --list, --help, --detect."""

    def test_list_names_all_codecs(self):
        rc, out, _ = run(["--list"])
        self.assertEqual(rc, 0)
        text = out.decode()
        for name in ALL_CODECS:
            self.assertIn(name, text)
        self.assertEqual(len([ln for ln in text.splitlines() if ln.strip()]),
                         len(ALL_CODECS))

    def test_help_lists_codecs_and_exits_0(self):
        rc, out, _ = run(["--help"])
        self.assertEqual(rc, 0)
        text = out.decode()
        for name in ALL_CODECS:
            self.assertIn(name, text)

    def test_version(self):
        rc, out, _ = run(["--version"])
        self.assertEqual(rc, 0)
        self.assertIn("codec", out.decode())

    def test_detect_identifies_base64(self):
        rc, out, _ = run(["--detect", "aGVsbG8="])
        self.assertEqual(rc, 0)
        text = out.decode()
        self.assertIn("hello", text)          # the decoded payload is shown
        self.assertIn("* base64", text)       # base64 flagged as a likely hit

    def test_detect_identifies_hex(self):
        rc, out, _ = run(["--detect", "48656c6c6f"])
        self.assertEqual(rc, 0)
        self.assertIn("Hello", out.decode())

    def test_detect_no_printable_exits_1(self):
        # Random-looking input no structured codec maps to printable text.
        rc, out, err = run(["--detect", "\x01\x02\x03"])
        # url/html/rot13 "succeed" but on control chars they are not printable;
        # structured codecs reject it -> no starred hit -> exit 1.
        self.assertEqual(rc, 1)

    def test_detect_plain_text_no_structured_hit_exits_1(self):
        # Ordinary text that the structured codecs reject: url/html/rot13 echo
        # it back as "printable", but that is not a detection, so there is no
        # star and the exit code is 1 (exit 0 must mean a starred hit exists).
        rc, out, err = run(["--detect", "hi there!"])
        self.assertEqual(rc, 1)
        self.assertNotIn("* ", out.decode())        # nothing starred
        self.assertIn("no structured codec", err)    # accurate summary line

    def test_detect_from_stdin(self):
        rc, out, _ = run(["--detect"], stdin=b"aGVsbG8=\n")
        self.assertEqual(rc, 0)
        self.assertIn("hello", out.decode())


class AliasResolution(unittest.TestCase):
    def test_aliases_resolve(self):
        self.assertEqual(cc.resolve("b64"), "base64")
        self.assertEqual(cc.resolve("B64URL"), "base64url")
        self.assertEqual(cc.resolve("base16"), "hex")
        self.assertEqual(cc.resolve("binary"), "bin")
        self.assertIsNone(cc.resolve("nope"))

    def test_alias_on_cli(self):
        rc, out, _ = run(["b64", "hi"])
        self.assertEqual(rc, 0)
        self.assertEqual(out, b"aGk=\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
