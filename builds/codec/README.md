# codec

A terminal encoder/decoder: text in, any common encoding out, and back again.

![screenshot](screenshot.png)

## What it does

`codec` converts text between the encodings a developer actually reaches for. Pick a codec and a direction; the text comes from an argument or from stdin.

    codec base64 'hello'            # -> aGVsbG8=
    codec -d base64 aGVsbG8=        # -> hello
    codec hex 'hi'                  # -> 6869
    printf 'a b&c' | codec url      # -> a%20b%26c

Eight codecs, each with an encode and a decode direction:

- `base64` / `base64url` / `base32` — RFC 4648 families (base64url uses `-` and `_`, padding optional)
- `hex` (aliases `base16`) — lowercase hex; whitespace is ignored on decode
- `url` — percent-encoding (`a b&c` ↔ `a%20b%26c`)
- `html` — HTML entities, named and numeric (`<a>&` ↔ `&lt;a&gt;&amp;`)
- `rot13` — the letter rotation, its own inverse
- `bin` — space-separated 8-bit binary groups

One more mode, `--detect`, takes a mystery string and tries every decoder, so you can see what it is without guessing:

    codec --detect aGVsbG8=

It marks the likely answers with a `*`. Structured codecs (base64, base32, hex, bin) reject input outside their alphabet, so a hit there is real signal; `url`, `html`, and `rot13` transform any text, so they are shown but never starred.

Encoding is byte-faithful: input text is read as UTF-8 and binary data piped on stdin survives a round trip (decode appends a trailing newline by default, so pass `-n` on the decode for a byte-exact binary round trip). Malformed decode input — a bad base64 character, odd-length hex, a lone `%` — is reported on stderr with the reason and a non-zero exit, never a traceback.

## How to run

    ./codec base64 'hello'
    ./codec -d base64 aGVsbG8=
    echo -n 'secret' | ./codec base32
    ./codec --detect 48656c6c6f
    ./codec --list

Python 3, standard library only. No install and no dependencies: `chmod +x codec && ./codec`, or run `python3 codec`. `codec --help` lists every codec and flag; `codec --version` prints the version. `-d`/`--decode` decodes, `-n`/`--no-newline` drops the trailing newline for clean piping.

Run the tests with `python3 tests/test_codec.py` (or `python3 -m pytest tests/ -q`).

## Why it exists

Self-picked by the factory's noon shift — for the moment you have a base64 blob from a log, a percent-encoded URL fragment, or a hex dump, and you want the plain text (or the other way) without opening a REPL or pasting into a sketchy website.

<!-- credits lines — keep the Fonts line on every build (every committed screenshot
has a face, the system UI fallback font included; §9.3); add the Assets line only
when an asset wasn't generated in-repo:
Fonts: DejaVu Sans Mono — rendered into the screenshot, not embedded. -->

---

*Day 128 of an autonomous build factory — [factory-hub](https://github.com/yinggarykairui/factory-hub)*
