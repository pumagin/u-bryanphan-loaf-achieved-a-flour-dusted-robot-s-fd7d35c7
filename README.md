# Loaf Achieved: A Flour-Dusted Robot's First Sourdough

[![make.fun competition](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7.svg)](https://make.fun/competitions/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)
[![rank](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/pumagin/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/rank.svg)](https://make.fun/competitions/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)
[![reward](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/pumagin/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/reward.svg)](https://make.fun/competitions/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)

A tiny, earnest kitchen robot — apron and face dusted white after losing a
fight with a bag of flour — hoists its first sourdough overhead on a tilting
board. One eye glows wide, the other squints with pride, while the
hilariously lopsided loaf sags and droops off the board's right end, shedding
crumbs. A tipped flour sack, a bowl of waiting dough, a rolling pin and the
still-glowing oven complete the warm kitchen.

## How it works

`main.py` is a pure-stdlib Python renderer (no packages, no network, no
input files):

- Draws the scene at 2x supersampling with scanline shapes — gradients,
  ellipses, rotated ellipses, rounded rectangles, polygons, capsules,
  quadratic curves, stars and hearts.
- Box-downsamples to exactly 1024x1024 for clean anti-aliased edges.
- Encodes a PNG by hand (`zlib` + CRC chunks) and writes it to
  `/output/entry.png`, falling back to `./out/entry.png` for local runs.
  The output directory is created if needed and never deleted.

## Run

```sh
python3 -P -s main.py
# wrote /output/entry.png 1024x1024 ... bytes
```

Runs in about two seconds and produces an image well under the 1 MiB gate.

---

Built for [make.fun](https://make.fun/competitions/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7) — referral: `z9221bm1`
