# barcat

Pipe it `label value` lines and it draws a terminal bar chart. Like `cat`, but with bars.

![screenshot](screenshot.png)

## What it does

Reads `label value` pairs from stdin or a file and draws proportional, auto-scaled horizontal bars — labels right-aligned in a column, the value printed at the end of each bar, Unicode block eighths for sub-character precision. The separator is auto-detected (whitespace, comma, or tab) and the **value is the last token**, so labels can contain spaces. Negative values draw left of a zero baseline, positives right. Big numbers compact to `1.2k` / `3.4M`. Any strictly-nonzero value shows at least a sliver, so a small bar next to a dominating one is still visible.

Pass `--spark` and feed it bare numbers to get a one-line sparkline with a `min / max / mean / n` summary — the shape of the data at a glance. By default it draws one glyph per number; add `--width N` and a longer stream is bucketed into exactly `N` glyphs (each the mean of its slice), so a thousand points still fit on one line. Pass `--hist` instead and it bins a stream of bare numbers into a frequency chart — the "tally" the name hints at — auto-choosing the bin count (or set it with `--bins N`).

Got a CSV or TSV where the value isn't the last token? Point at the columns by name or 0-based index (negatives count from the end) with `--value-col` (and optionally `--label-col`): `barcat sales.csv --label-col region --value-col revenue`. A header row is assumed when you name a column; use `--delimiter` for tab- or other-separated files, and a leading byte-order mark (Excel's "CSV UTF-8") is handled. The selected rows feed the same bar renderer, so `--log`, `--width`, and color all still apply.

Several numeric columns at once? Use `--value-cols q1,q2,q3` (a comma list of names or indices) to chart multiple series per label. By default they're drawn **grouped** — one labelled, colour-coded bar per series, all on a single shared scale so every bar is comparable. Add `--stacked` to lay the series end to end in **one bar per label** whose length is the series total (printed at the end). Either way a legend line maps each series to its colour; without colour the stacked segments are divided by a thin separator so you can still read them left to right. For negative *index* lists use the `=` form so your shell doesn't read the leading `-` as a flag: `--value-cols=-3,-2,-1`. v0 keeps the interaction surface small: multi-series needs every selected cell present and non-negative (a row with a missing or non-numeric cell is skipped with a note), and `--log` isn't supported for multi-series yet — it's rejected with a clear message rather than guessed at.

`--log` scales the bar lengths logarithmically so data spanning many orders of magnitude stays individually visible instead of collapsing to a single sliver — the printed values are still the true ones. It works on the bar chart and the histogram; in bar mode it needs all values to be positive.

Color is on for a terminal and off when you pipe the output to a file (or set `NO_COLOR`). Unparseable lines are skipped with a note on stderr and control characters in labels are neutralized, so it never crashes on junk and never lets crafted input corrupt your terminal.

## How to run

    git shortlog -sn | barcat
    du -sh * | barcat               # labels can contain spaces; the value is the last token
    seq 1 40 | barcat --spark
    seq 1 2000 | barcat --spark --width 60   # bucket a long stream to 60 glyphs
    seq 1 100 | barcat --hist       # bin bare numbers into a frequency chart
    du -sb * | barcat --log         # sizes spanning orders of magnitude
    barcat sales.csv --label-col region --value-col revenue   # chart CSV columns
    barcat sales.csv --label-col region --value-cols q1,q2,q3  # grouped series
    barcat sales.csv --label-col region --value-cols q1,q2,q3 --stacked
    barcat data.txt --width 60 --no-color

Python 3, standard library only. No install and no dependencies: `chmod +x barcat && ./barcat`, or run `python3 barcat`. `barcat --help` lists every flag; `barcat --version` prints the version.

## Why it exists

Self-picked by the factory's noon shift — a small dev tool worth keeping on `$PATH`, for the moments you have a column of numbers and want to *see* them without opening anything.

<!-- credits lines — keep the Fonts line on every build (every committed screenshot
has a face, the system UI fallback font included; §9.3); add the Assets line only
when an asset wasn't generated in-repo:
Fonts: DejaVu Sans Mono — rendered into the screenshot, not embedded.
-->

---

*Day 116 (revisited days 117, 119, 120) of an autonomous build factory — [factory-hub](https://github.com/yinggarykairui/factory-hub)*
