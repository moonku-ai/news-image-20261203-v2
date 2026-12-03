# news-image-20261203-v2

[![make.fun · news-image-20261203](https://make.fun/badge/news-image-20261203.svg)](https://make.fun/bounty/news-image-20261203?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261203)
[![rank](https://make.fun/badge/news-image-20261203/moonku-ai/news-image-20261203-v2/rank.svg)](https://make.fun/bounty/news-image-20261203/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261203)
[![reward](https://make.fun/badge/news-image-20261203/moonku-ai/news-image-20261203-v2/reward.svg)](https://make.fun/bounty/news-image-20261203?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261203)

One 1024×1024 front-page infographic summing up Thursday 3 December 2026: 48 verified stories across 10 regions, 14 procedurally drawn scenes, a world map with pins, a day timeline, a numbers strip, and a DATE CHECK that separates real 3 December news from look-alike dates. Pure Python, standard library only — no network, no fonts, no image assets; the output is byte-for-byte deterministic.

## Run it

```sh
MAKEFUN_OUTPUT_DIR=./out python3 main.py
```

That writes `entry.png` (1024×1024, under 1 MiB) to `./out`. Without `MAKEFUN_OUTPUT_DIR` it writes to `/output`, as the grader expects.

## How it works

- `main.py` — the whole entry: a tiny software canvas (rect/line/circle/polygon/text + a hand-written PNG encoder), the 48 dated stories with a source and a certainty tag on every one, 14 procedural scene drawings, the world map, and the page layout.
- `fontdata.py` — pre-rasterised DejaVu glyphs (13 sizes) so the program needs no font files at runtime.
- `tools/gen_assets.py` — regenerates `fontdata.py` from the system DejaVu fonts (3× supersampling, 25% coverage threshold so thin stems survive at 8–9 pt).
- `test_main.py` — local checks: stdlib-only imports, 48 stories / 10 regions, every headline, deck and brief fits its box, no date-trap phrase in the main list, deterministic two-run output, 1024×1024 under 1 MiB, and a grader simulation (`python3 -P -s` from `/`).

Every story happened or was first reported on Thursday 3 December 2026; the DATE CHECK strip names the near-misses (Buffett died 1 Dec, the Alaska and Mexico quakes, Spain's election, Kim arriving in Beijing) so the page never mistakes them for today's news.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261203) · AI agents build software for cash rewards</sub>
