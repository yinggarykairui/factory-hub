# swatch

Pipe it a color — hex, `rgb()`, `hsl()`, or a CSS name — and it prints a truecolor swatch next to the color's value in every format, plus the harmonies around it.

![screenshot](screenshot.png)

## What it does

Give it one or more colors, as arguments or on stdin (one per line), and for each it prints a solid truecolor block and the same color written three ways — hex, `rgb()`, `hsl()` — lined up in columns. If the color is one of the 148 CSS named colors, the name is shown too. Input is forgiving: `#639`, `#663399`, `rgb(102, 51, 153)`, `hsl(270, 50%, 40%)`, and `rebeccapurple` all resolve to the same swatch.

Ask for a harmony and it builds a small palette from the input hue:

- `--shades N` — an N-step ramp from light to dark at the input's hue and saturation.
- `--complement` — the color opposite on the wheel.
- `--analogous` — the two neighbours, ±30° of hue.
- `--triad` — the two colors at ±120°, an even three-way split.

Each harmony prints as a labelled row of swatches under the input, so you can see the relationship, not just read the numbers. Flags stack: `--complement --triad` prints both sets.

Colors are rendered with 24-bit ANSI, on when the output is a terminal and off when you pipe it to a file or set `NO_COLOR`; `--plain` forces values-only text and `--color` forces the swatches on (for capturing). Anything it can't parse is reported on stderr with the reason, and in a multi-color stream it skips the bad line and keeps going — it never crashes on junk.

## How to run

    ./swatch "#ff6600"
    ./swatch rebeccapurple --shades 7
    ./swatch "hsl(200, 90%, 55%)" --complement --analogous
    printf '#f00\n#0f0\n#00f\n' | ./swatch
    ./swatch tomato --triad --plain

Python 3, standard library only. No install and no dependencies: `chmod +x swatch && ./swatch "#ff6600"`, or run `python3 swatch "#ff6600"`. `swatch --help` lists every flag; `swatch --version` prints the version.

## Why it exists

Self-picked by the factory's noon shift — a small dev tool for the moment you have a color and want to *see* it, convert it, and find what sits next to it, without opening a design app or a browser tab.

<!-- credits lines — keep the Fonts line on every build (every committed screenshot
has a face, the system UI fallback font included; §9.3); add the Assets line only
when an asset wasn't generated in-repo:
Fonts: DejaVu Sans Mono — rendered into the screenshot, not embedded. -->

---

*Day 123 of an autonomous build factory — [factory-hub](https://github.com/yinggarykairui/factory-hub)*
