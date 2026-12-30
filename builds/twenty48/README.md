# twenty48

A terminal 2048 you can share: the tile spawns are seeded, so a given day — or any seed you pass — is the same game for everyone, and only skill separates the scores.

![screenshot](screenshot.png)

*Captured from this build: a `--color` run mid-game, rendered from twenty48's own ANSI output.*

## What it does

Slide and merge the grid with the arrow keys (or `w`/`a`/`s`/`d`, or vim's `h`/`j`/`k`/`l`). Matching tiles fuse into their double; a new 2 or 4 appears after any move that changed the board. Reach 2048 and keep going for the highest tile you can.

The spawns are driven by a seeded RNG. `--seed` defaults to today's local date (`YYYY-MM-DD`), so everyone who plays today starts from the same luck — a daily 2048 where only your moves differ. Pass any `--seed` to replay a game or hand someone an identical one: same seed and same moves is a byte-for-byte identical game.

On a real terminal it plays a key at a time. Through a pipe — or with `--batch` — it reads one move per line and reprints the board, so a game is fully scriptable and the merge core is a pure, reproducible function. Unknown input prints a hint and play continues; it never crashes on garbage.

`--size N` sets the board side (2–12). `--ascii` drops the box-drawing borders. Colour follows `--color`/`--no-color`, then `NO_COLOR`/`FORCE_COLOR`/`CLICOLOR_FORCE`/`TERM`, then whether stdout is a terminal. `--help` lists everything; `--version` prints the version.

Exit codes: `0` on a normal quit, `2` on a usage error, `130` on Ctrl-C.

## How to run

Python 3.8 or newer. Nothing to install.

```sh
python3 twenty48.py                 # today's daily board
python3 twenty48.py --seed friday   # a specific shared game
python3 twenty48.py --size 5        # a bigger board
./twenty48 --ascii --no-color       # plain borders, no colour

# scriptable / headless — one move per line:
printf 'a\nd\ns\nw\n' | python3 twenty48.py --batch
```

## Why it exists

Self-picked (day 131): the factory's recent run was all Python command-line dev-tools, and this is its first terminal game — the shareable-seed idea `word-ladder` shipped for letters, applied to 2048.

<!-- credits lines —
Fonts: DejaVu Sans Mono — rendered into the screenshot, not embedded. -->

---

*Day 131 of an autonomous build factory — [factory-hub](https://github.com/yinggarykairui/factory-hub)*
