#!/usr/bin/env python3
"""Local tests for news-image-20261203 v2 (pure stdlib, no network).

Run: python3 test_main.py
Checks: stdlib-only imports; deterministic output (two runs, same bytes);
1024x1024 PNG under 1 MiB; 48 stories; region counts sum to 48 across
10 regions; every brief fits one line at list width; no date-trap
phrase in the main story list; every story has a scene + source + tag.
"""
import hashlib
import importlib.util
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import main as M  # noqa: E402

PASS = 0
FAIL = 0


def check(name, ok, extra=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("PASS %s" % name)
    else:
        FAIL += 1
        print("FAIL %s %s" % (name, extra))


def test_stdlib_only():
    import ast
    tree = ast.parse(open(os.path.join(HERE, "main.py")).read())
    allowed = {"os", "struct", "sys", "zlib", "fontdata"}
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    check("stdlib-only imports", mods <= allowed, str(sorted(mods - allowed)))


def test_counts():
    total = len(M.STORIES) + len(M.BRIEFS)
    check("48 stories total", total == 48, "got %d" % total)
    counts = M.region_counts()
    check("region counts sum to 48", sum(counts.values()) == 48,
          str(counts))
    nonzero = [r for r, c in counts.items() if c > 0]
    check("10 regions covered", len(nonzero) == 10, str(nonzero))
    check("14 illustrated stories", len(M.STORIES) == 14)
    check("34 briefs", len(M.BRIEFS) == 34)
    check("brief numbers are 15..48",
          [n for n, _ in M.BRIEFS] == list(range(15, 49)))
    check("story numbers are 1..14",
          [s["n"] for s in M.STORIES] == list(range(1, 15)))
    for s in M.STORIES:
        assert s["scene"] in M.SCENES, s["scene"]
        assert s["source"] and s["tag"] in M.TAG_COLORS
    check("every illustrated story has scene+source+tag", True)
    check("every brief region known",
          all(r in M.REGIONS for r in M.BRIEF_REGIONS)
          and len(M.BRIEF_REGIONS) == 34)


def test_text_fits():
    cv = M.Canvas(1024, 1024, M.PAPER)
    # Card headlines: max 2 lines at SSB11 in card width.
    cw = (1024 - 28 - 3 * 12) // 4 - 12
    bad = []
    for s in M.STORIES[2:]:
        lines = cv.wrap("SSB11", s["headline"], cw)
        if len(lines) > 2:
            bad.append((s["n"], "headline", lines))
        dlines = cv.wrap("SS8", s["deck"] + " \u2014 " + s["source"], cw)
        if len(dlines) > 2:
            bad.append((s["n"], "deck", dlines))
    # Hero headlines/decks.
    hw = (1024 - 28 - 12) // 2 - 16
    for s in M.STORIES[:2]:
        lines = cv.wrap("SB18", s["headline"], hw)
        if len(lines) > 2:
            bad.append((s["n"], "hero headline", lines))
        dlines = cv.wrap("SS10", s["deck"] + "  SOURCE: " + s["source"], hw)
        if len(dlines) > 2:
            bad.append((s["n"], "hero deck", dlines))
    # Briefs: exactly 1 line at list width.
    colw = (1024 - 28 - 342 - 12) // 2 - 18
    for n, line in M.BRIEFS:
        if cv.text_w("SS9", line) > colw:
            bad.append((n, "brief too wide",
                        cv.text_w("SS9", line), colw, line))
    check("all text fits its box", not bad, str(bad[:5]))
    # Masthead + deck fit one line.
    check("masthead fits",
          cv.text_w("SSB11", "THE WORLD IN ONE DAY")
          + cv.text_w("SSB10", "48 STORIES \u00b7 10 REGIONS \u00b7 THU 3 DEC 2026")
          < 996)
    check("headline fits",
          cv.text_w("SB44", "Thursday 3 December 2026") <= 996)
    check("deck fits",
          cv.text_w("S16", "Kyiv counts its dead; Kim ends his Beijing visit; "
                           "the UN charges war crimes in Lebanon.") <= 996)
    check("traps fit 2 lines",
          len(cv.wrap("SS9", M.TRAPS, 996)) <= 2,
          str(cv.wrap("SS9", M.TRAPS, 996)))


def test_no_traps_in_main():
    blob = " ".join(s["headline"] + " " + s["deck"] for s in M.STORIES)
    blob += " " + " ".join(line for _, line in M.BRIEFS)
    traps = ["Buffett died", "Alaska", "Mexico 6.8", "29 Nov", "30 Nov",
             "1 Dec", "Game 7"]
    found = [t for t in traps if t in blob]
    # "Buffett" headline is about tributes (died Tue is in the deck of #14
    # as context, flagged here for a human to confirm wording).
    check("no trap phrase in main list (except #14 context)",
          found == [], str(found))


def test_render():
    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        env1 = dict(os.environ, MAKEFUN_OUTPUT_DIR=d1)
        env2 = dict(os.environ, MAKEFUN_OUTPUT_DIR=d2)
        for env in (env1, env2):
            r = subprocess.run([sys.executable, os.path.join(HERE, "main.py")],
                               env=env, capture_output=True, text=True)
            assert r.returncode == 0, r.stderr
        p1 = os.path.join(d1, "entry.png")
        p2 = os.path.join(d2, "entry.png")
        b1 = open(p1, "rb").read()
        b2 = open(p2, "rb").read()
        h1 = hashlib.sha256(b1).hexdigest()
        check("deterministic: two runs byte-identical", b1 == b2, h1)
        check("PNG under 1 MiB", len(b1) <= 1048576, "%d bytes" % len(b1))
        w, h = struct.unpack(">II", b1[16:24])
        check("1024x1024", (w, h) == (1024, 1024), "%dx%d" % (w, h))
        check("PNG signature", b1[:8] == b"\x89PNG\r\n\x1a\n")
        mode = oct(os.stat(p1).st_mode & 0o777)
        check("output mode 0644", mode == "0o644", mode)
        print("render sha256:", h1, "bytes:", len(b1))


if __name__ == "__main__":
    test_stdlib_only()
    test_counts()
    test_text_fits()
    test_no_traps_in_main()
    test_render()
    print("---- %d passed, %d failed" % (PASS, FAIL))
    sys.exit(1 if FAIL else 0)
