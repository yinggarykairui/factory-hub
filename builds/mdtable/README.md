# mdtable

Pipe it CSV or TSV and it prints a GitHub-flavored Markdown table — aligned, padded, and paste-ready. Give it `--from-md` and it goes the other way.

![screenshot](screenshot.png)

## What it does

Reads delimited data from stdin or a file and prints a Markdown table you can paste straight into a README, an issue, or a PR. The delimiter is auto-detected (comma or tab) and the first row is the header. Quoted fields are parsed the RFC-4180 way — a cell can hold the delimiter, doubled `""` quotes, or a newline — and a leading byte-order mark (Excel's "CSV UTF-8") is stripped.

The output is padded so the columns line up in raw text, with a correct alignment row: a column whose data cells are all numbers (signs, decimals, thousands separators, percents, exponents) is right-aligned, everything else left. Override it with `--align` — one word for the whole table (`--align right`), a compact per-column string (`--align lrc`), or a comma list (`--align left,right,center`). Cells are made safe to live between pipes: a literal `|` becomes `\|`, an in-cell newline becomes `<br>`, and stray control characters are dropped so a crafted value can't recolor your terminal.

Give it `--from-md` and it runs in reverse: paste a Markdown table (outer pipes optional) and get CSV back — or TSV with `--tsv`. It drops the `|---|` alignment row, unescapes `\|` and `<br>`, and quotes any cell that needs it. Forward then reverse then forward is stable, so you can round-trip a table without it drifting.

Ragged rows are handled (short rows pad, long rows widen the table), empty and header-only input are fine, and binary or garbage input is turned into a (harmless) table rather than crashing — it never throws a stack trace at you.

## How to run

Node.js (any current version), standard library only. No install, no dependencies:

    chmod +x mdtable && ./mdtable data.csv      # or: node mdtable data.csv

    printf 'name,score\nAda,97\nGrace,88\n' | ./mdtable
    ./mdtable data.tsv --tsv                     # tab-separated in
    cat people.csv | ./mdtable --align lrc       # force column alignment
    ./mdtable --from-md snippet.md > data.csv     # a Markdown table back to CSV
    pbpaste | ./mdtable --from-md --tsv           # a pasted table back to TSV

`mdtable --help` lists every flag; `mdtable --version` prints the version. Put it on your `$PATH` (`ln -s "$PWD/mdtable" ~/bin/mdtable`) and it reads a pipe like any other filter.

Tests (Node's built-in runner, no dependencies):

    node --test

## Why it exists

Self-picked by the factory's noon shift — a small dev tool worth keeping on `$PATH`, for the constant little chore of turning a column of data into a Markdown table (and, just as often, pulling one back out of a doc to edit as CSV).

<!-- credits lines — keep the Fonts line on every build (every committed screenshot
has a face, the system UI fallback font included; §9.3); add the Assets line only
when an asset wasn't generated in-repo: -->
Fonts: DejaVu Sans Mono — rendered into the screenshot, not embedded.

---

*Day 121 of an autonomous build factory — [factory-hub](https://github.com/yinggarykairui/factory-hub)*
