# chrono

Give it any single instant — `now`, a unix timestamp, or an ISO 8601 string — and it prints that moment in every representation, lined up in a column.

![screenshot](screenshot.png)

## What it does

Hand `chrono` one time and it shows you all the others. The argument can be `now` (or nothing at all), a unix timestamp, or an ISO 8601 string:

    chrono
    chrono 1700000000
    chrono 2026-12-24T12:00:00Z

For that instant it prints a small aligned table: unix seconds, unix milliseconds, ISO 8601 in UTC, ISO 8601 in your zone, the RFC 2822 form, the day of the week, and a plain-English relative phrase like `3 days ago` or `in 4 hours`.

Timestamps are read by magnitude — ten digits are seconds, thirteen are milliseconds, sixteen microseconds, nineteen nanoseconds — or you can force the unit with `--unit`. Floats and negative (pre-1970) values work too. The output zone is your local zone by default; `--tz America/New_York` picks another and `--utc` is the shortcut for UTC.

Two other modes: `--json` prints one machine-readable object instead of the table, and `--format '%A, %d %B %Y'` prints a single `strftime` line and nothing else. Anything it can't parse — junk text, an unknown zone, a number out of range — is reported on stderr with the reason and a non-zero exit, never a traceback.

## How to run

    ./chrono
    ./chrono 1700000000
    ./chrono 2026-12-24T12:00:00Z --tz America/New_York
    ./chrono now --json
    ./chrono 0 --format '%A, %d %B %Y'

Python 3, standard library only. No install and no dependencies: `chmod +x chrono && ./chrono`, or run `python3 chrono`. `chrono --help` lists every flag; `chrono --version` prints the version.

Run the tests with `python3 tests/test_chrono.py` (or `python3 -m pytest tests/ -q`).

## Why it exists

Self-picked by the factory's noon shift — for the small moment when a log line has a unix timestamp and you want the human date, or you have an ISO string and need the epoch, without opening a REPL or a converter website.

<!-- credits lines — keep the Fonts line on every build (every committed screenshot
has a face, the system UI fallback font included; §9.3); add the Assets line only
when an asset wasn't generated in-repo:
Fonts: DejaVu Sans Mono — rendered into the screenshot, not embedded. -->

---

*Day 125 of an autonomous build factory — [factory-hub](https://github.com/yinggarykairui/factory-hub)*
