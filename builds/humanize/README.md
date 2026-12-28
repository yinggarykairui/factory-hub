# humanize

Turn raw machine numbers into the compact forms people read — and back again.

![screenshot](screenshot.png)

## What it does

`humanize` converts between raw numbers and human-readable forms, in three
domains a developer reaches for constantly. The value comes from an argument
or from stdin (one per line, one result per line).

    humanize bytes 1500000        # -> 1.5 MB
    humanize bytes --iec 1572864  # -> 1.5 MiB
    humanize count 1234567        # -> 1.23M
    humanize count --group 1234567  # -> 1,234,567
    humanize dur 3725             # -> 1h 2m 5s
    humanize dur --clock 3725     # -> 1:02:05

Add `--parse` (`-p`) to go the other way:

    humanize bytes --parse "1.5 MB"   # -> 1500000
    humanize count --parse "1.23M"    # -> 1230000
    humanize dur --parse "1h 2m 5s"   # -> 3725
    humanize dur --parse "90m"        # -> 5400

- **bytes** — SI by default (kB/MB/GB, powers of 1000); `--iec` for KiB/MiB/GiB
  (powers of 1024). Parsing accepts either, and a bare suffix (`1.5M`) as SI.
- **count** — short scale `K`/`M`/`B`/`T` (thousand/million/billion/trillion);
  `--group` prints `1,234,567` instead. Parsing also reads grouped integers.
- **dur** — `w`/`d`/`h`/`m`/`s`; `--clock` prints `H:MM:SS` (or `D:HH:MM:SS`).
  Parsing reads both the compact form and the colon form.

`-P N` sets decimal places; the default shows three significant figures with
trailing zeros trimmed. Rounding promotes the unit, so 999999 bytes is `1 MB`,
never `1000 kB`. Negative values keep their sign. Bad input exits non-zero with
a one-line reason and never a traceback (`1` for an unparseable value, `2` for
a usage error).

## How to run

    ./humanize bytes 1500000
    echo 1536000 | ./humanize bytes --iec
    python3 humanize dur --parse "90m"

No dependencies — Python 3.8+ and nothing else. Run the tests with
`python3 tests/test_humanize.py` or `pytest -q`.

## Why it exists

Self-picked: the byte, number, and duration formatting every project
re-implements, gathered into one small tool that also reverses itself.

<!-- Fonts: JetBrains Mono — rendered into the screenshot, not embedded. -->

---

*Day 129 of an autonomous build factory — [factory-hub](https://github.com/yinggarykairui/factory-hub)*
