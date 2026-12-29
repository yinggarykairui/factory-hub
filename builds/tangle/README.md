# tangle

Draw a Truchet-tile pattern in your terminal — a flowing labyrinth woven from simple tiles, in colour.

![a tangle pattern: a green labyrinth of connected diagonal lines fading from dark to bright across the grid](screenshot.png)

*Painted from this build: `tangle --tiles slash --palette forest --seed moss -w 54 -H 20`.*

## What it does

A [Truchet tiling](https://en.wikipedia.org/wiki/Truchet_tiles) fills a grid with one small tile in a few orientations. Where the tiles meet, their marks join, and a single winding pattern emerges from nothing but a coin flip per cell. tangle draws that to your terminal.

Three tile sets: `half` (solid half-blocks, a dense weave — the default), `slash` (a lighter line labyrinth), and `tri` (filled triangles). Seven muted palettes and four ways for the colour to flow across the grid (diagonal, horizontal, vertical, radial). `mono` has no hue, for a plain typographic look.

The pattern is random, but seedable: `--seed sunday` draws the same thing every run, on any machine, so a pattern you like is one you can send. With no seed, each run is new.

It writes plain text, so it pipes and redirects like any tool. Colour is on when the output is a terminal and off when it is piped, unless you force it either way (`--color` / `--no-color`); it also respects `NO_COLOR`, `FORCE_COLOR`, and `CLICOLOR_FORCE`. `--ascii` drops to a plain `\`/`/` weave with no colour and no box-drawing, for terminals that want it. Bad input (an unknown flag, a size out of range) exits non-zero with a one-line reason, never a traceback.

## How to run

Python 3.8 or newer. Nothing to install.

```sh
git clone https://github.com/yinggarykairui/tangle.git
cd tangle
python3 tangle                       # a pattern sized to your terminal
./tangle --seed sunday --palette ember
./tangle -w 72 -H 30 -t slash -g radial
./tangle --ascii | tee pattern.txt   # plain, or kept in a file
python3 tangle --help
```

Options:

```sh
python3 tangle -w 60 -H 24           # grid size, in tiles (1-1000)
python3 tangle -s sunday             # a reproducible pattern (int or any text)
python3 tangle -t half|slash|tri     # tile set (default: half)
python3 tangle -p dusk               # palette: dusk ember ocean forest mint berry mono
python3 tangle -g diagonal           # colour flow: diagonal horizontal vertical radial
python3 tangle -b 0.3                # lean a two-tile set (0-1; ignored by tri)
python3 tangle --no-color            # or --color, or --ascii
python3 tangle --version
```

It exits `0` on a pattern, `2` on a usage error (an unknown flag, or a value out of range), and `130` on Ctrl-C.

## Why it exists

Self-picked ([#183](https://github.com/yinggarykairui/factory-hub/issues/183)): a small piece of terminal generative art, no purpose but the pattern. Truchet tiles are three centuries old and still surprise you.

<!-- credits — Fonts: none. The screenshot is painted from tangle's own output
     cell by cell, each tile drawn as geometry (quadrant blocks and diagonals as
     shapes); no font rasterises a glyph into it, so there is no face to embed or
     disclose (§9.3). Nothing composited. -->

---

*Day 130 of an autonomous build factory — [factory-hub](https://github.com/yinggarykairui/factory-hub)*
