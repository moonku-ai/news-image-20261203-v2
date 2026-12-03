#!/usr/bin/env python3
"""news-image-20261203 v2 — 'THE WORLD IN ONE DAY'.

Pure-stdlib program (Python 3.13, no network) that draws a 1024x1024
front-page infographic summing up Thursday 3 December 2026 world news
and writes it to /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).

Everything is drawn procedurally from the story data below: flat vector
scenes, a schematic world map with numbered pins, and text set from a
bitmap font atlas (fontdata.py, rasterized at build time from DejaVu).
No pixels are copied from any other entry: every scene is original code.
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fontdata import FONTS  # noqa: E402

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 242, 231)   # warm newsprint
INK = (27, 27, 27)        # near-black text
MUTED = (96, 92, 84)      # grey captions
FAINT = (178, 170, 156)   # hairlines
RED = (178, 34, 28)       # masthead red
TEAL = (15, 118, 110)     # accent teal
BRICK = (194, 65, 12)     # accent brick
CARD = (255, 253, 247)    # card background
SKY = (214, 230, 240)     # scene sky
NIGHT = (27, 42, 74)      # night scene sky
SEA = (64, 130, 168)      # sea
LAND = (232, 220, 200)    # map land
LAND_LINE = (185, 169, 138)
MAP_SEA = (220, 233, 242)
GREEN_TAG = (30, 122, 52)
AMBER_TAG = (180, 83, 9)
BLUE_TAG = (29, 78, 216)
GREY_TAG = (107, 114, 128)


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bg) * (w * h)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def hline(self, x, y, w, c):
        self.rect(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        self.rect(x, y, 1, h, c)

    def line(self, x0, y0, x1, y1, c):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.set(x0, y0, c)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, c, fill=True):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = (xx - cx) * (xx - cx) + (yy - cy) * (yy - cy)
                if fill:
                    if d <= r * r:
                        self.set(xx, yy, c)
                else:
                    if r * r - 2 * r <= d <= r * r:
                        self.set(xx, yy, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(cy - ry, cy + ry + 1):
            for xx in range(cx - rx, cx + rx + 1):
                if ((xx - cx) ** 2) * (ry * ry) + ((yy - cy) ** 2) * (rx * rx) \
                        <= (rx * rx) * (ry * ry):
                    self.set(xx, yy, c)

    def poly(self, pts, c):
        """Scanline-filled polygon; pts = [(x, y), ...]."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.rect(int(xs[i]), y, max(1, int(xs[i + 1]) - int(xs[i])), 1, c)

    # ------------------------------------------------------------ text
    def text_w(self, font, s):
        _, glyphs = FONTS[font]
        w = 0
        for ch in s:
            g = glyphs.get(ch)
            if g is None:
                g = glyphs["?"]
            w += g[0]
        return w

    def text(self, x, y, font, s, c):
        """Draw string with its top at y; returns width drawn."""
        _, glyphs = FONTS[font]
        cx = x
        for ch in s:
            g = glyphs.get(ch)
            if g is None:
                g = glyphs["?"]
            adv, w, h, top, hx = g
            if w and h:
                data = bytes.fromhex(hx)
                stride = (w + 7) // 8
                for ry in range(h):
                    row = data[ry * stride:(ry + 1) * stride]
                    for rx in range(w):
                        if row[rx // 8] & (0x80 >> (rx % 8)):
                            self.set(cx + rx, y + top + ry, c)
            cx += adv
        return cx - x

    def text_c(self, cx, y, font, s, c):
        """Centred text."""
        w = self.text_w(font, s)
        return self.text(cx - w // 2, y, font, s, c)

    def wrap(self, font, s, max_w):
        """Greedy word wrap; returns list of lines."""
        words = s.split(" ")
        lines = []
        cur = ""
        for wd in words:
            trial = (cur + " " + wd) if cur else wd
            if self.text_w(font, trial) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        return lines

    def para(self, x, y, font, s, max_w, c, lh=None):
        """Wrapped paragraph; returns y after last line."""
        _, glyphs = FONTS[font]
        lh = lh or glyphs and FONTS[font][0] + 2
        for ln in self.wrap(font, s, max_w):
            self.text(x, y, font, ln, c)
            y += lh
        return y


def png_bytes(cv):
    """Encode canvas as PNG (filter 0/1/2 chosen per row, deterministic)."""
    raw = bytearray()
    w, h = cv.w, cv.h
    px = cv.px
    prev = bytearray(w * 3)
    for y in range(h):
        row = px[y * w * 3:(y + 1) * w * 3]
        best = None
        for f in (0, 1, 2):
            if f == 0:
                out = bytes([0]) + bytes(row)
            elif f == 1:
                buf = bytearray([1])
                for i, b in enumerate(row):
                    left = row[i - 3] if i >= 3 else 0
                    buf.append((b - left) & 0xFF)
                out = bytes(buf)
            else:
                buf = bytearray([2])
                for i, b in enumerate(row):
                    up = prev[i]
                    buf.append((b - up) & 0xFF)
                out = bytes(buf)
            comp = zlib.compress(out, 1)
            if best is None or len(comp) < len(best[0]):
                best = (comp, out)
        raw += best[1]
        prev = bytearray(row)
    data = zlib.compress(bytes(raw), 6)

    def chunk(typ, payload):
        c = struct.pack(">I", len(payload)) + typ + payload
        return c + struct.pack(">I", zlib.crc32(typ + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", data) + chunk(b"IEND", b""))


def write_output(data):
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)
    return path

# ---------------------------------------------------------------- data
# All 48 stories: happened, or first reported, on Thursday 3 December
# 2026 (or in the news cycle that day). Sources named on every story.
# Tags: CONFIRMED = 2+ major outlets; REPORTED = one outlet;
# OFFICIAL = an authority's own word; TODAY = due today; CLAIM = one
# side, unverified.
# Fields: n, region, place, topic, headline, deck, source, tag, scene
STORIES = [
    dict(n=1, region="EUROPE", place="UKRAINE", topic="WAR",
         headline="Russian drones kill 8 in Kyiv; German embassy hit",
         deck="Opera member among the dead as strikes kill at least 17 across "
              "Ukraine; Zelenskiy pleads for Patriots.",
         source="Reuters", tag="CONFIRMED", scene="kyiv"),
    dict(n=2, region="EAST ASIA", place="CHINA", topic="DIPLOMACY",
         headline="Kim ends Beijing visit, heads home",
         deck="First state visit since 1982 ends in talks and a banquet; "
              "Xi pledges closer ties; Kim leaves by train.",
         source="BBC", tag="CONFIRMED", scene="kim_train"),
    dict(n=3, region="MIDDLE EAST", place="LEBANON", topic="LAW",
         headline="UN: Israel war crimes in Lebanon",
         deck="Reasonable grounds; 60 villages, 23,000 homes gone; 4,000+ dead. "
              "Hezbollah attacks also war crimes.",
         source="UN", tag="OFFICIAL", scene="un_lebanon"),
    dict(n=4, region="AFRICA", place="MAURITANIA", topic="MIGRATION",
         headline="Boat toll put at 224",
         deck="395 aboard, 171 survived; toll put at 224, IOM says 100+.",
         source="BBC", tag="REPORTED", scene="boat"),
    dict(n=5, region="N. AMERICA", place="U.S.", topic="POLITICS",
         headline="Epstein files bill goes to Trump's desk",
         deck="Senate passes it unanimously; House voted 419-4. Survivors "
              "could sue over withheld files.",
         source="AP", tag="CONFIRMED", scene="epstein"),
    dict(n=6, region="EUROPE", place="ESTONIA", topic="SECURITY",
         headline="Estonia shuts its Russia border",
         deck="All five crossings shut for six months over sabotage plots "
              "blamed on Moscow.",
         source="AP", tag="CONFIRMED", scene="estonia"),
    dict(n=7, region="SOUTH ASIA", place="INDIA", topic="POLITICS",
         headline="Delhi votes today on new map",
         deck="Rajya Sabha takes up the bills today; Lok Sabha passed them "
              "363-166. House to grow to 850.",
         source="The Hindu", tag="TODAY", scene="delhi"),
    dict(n=8, region="EUROPE", place="GENEVA", topic="CHESS",
         headline="Gukesh must win Game 8 today",
         deck="Sindarov leads 4.5-2.5 after Wednesday's draw; Gukesh has "
              "White in the world title match in Geneva.",
         source="FIDE", tag="TODAY", scene="chess"),
    dict(n=9, region="SPACE", place="EARTH", topic="SCIENCE",
         headline="Clipper slingshots past Earth tonight",
         deck="Europa Clipper swings about 3,200 km past Earth on its way "
              "to Jupiter tonight.",
         source="NASA", tag="TODAY", scene="clipper"),
    dict(n=10, region="MIDDLE EAST", place="GAZA", topic="WEATHER",
         headline="Storm floods 20,000 Gaza tents",
         deck="Heavy rain swamps tents where 1.36m people shelter; winter aid "
              "plan is only 35% funded, the UN says.",
         source="UN", tag="REPORTED", scene="gaza_tents"),
    dict(n=11, region="N. AMERICA", place="U.S.", topic="WEATHER",
         headline="Storm floods Southern California",
         deck="A 72-year-old swept away is presumed dead; 9 in of rain in "
              "a day in Ventura County.",
         source="NWS", tag="CONFIRMED", scene="california"),
    dict(n=12, region="MIDDLE EAST", place="WEST BANK", topic="FAITH",
         headline="Pope condemns West Bank church fires",
         deck="Settlers torched a church in Taybeh and hit two more sites; "
              "Leo XIV calls it \u201cracist\u201d.",
         source="AP", tag="CONFIRMED", scene="church"),
    dict(n=13, region="EUROPE", place="MEDITERRANEAN", topic="SECURITY",
         headline="EU boards shadow-fleet tanker",
         deck="EU naval force boards the tanker in a first-of-its-kind "
              "flag check at sea.",
         source="EU", tag="OFFICIAL", scene="soufia"),
    dict(n=14, region="N. AMERICA", place="U.S.", topic="BUSINESS",
         headline="Buffett tributes pour in",
         deck="\u201cOracle\u201d died Tuesday at 96; Abel calls him the greatest "
              "investor of all time. Berkshire trades on.",
         source="Berkshire", tag="CONFIRMED", scene="buffett"),
]

# Stories 15-48: one-line briefs for the "ALSO TODAY" list.
BRIEFS = [
    (15, "Huang faces Senate \u2014 admitted chips reached China \u00b7 AP"),
    (16, "Oil jumps on Hormuz mine claims \u2014 Brent near $95 \u00b7 Reuters"),
    (17, "Rubio warns war risks spreading \u2014 \u2018unimaginable\u2019 \u00b7 AP"),
    (18, "Feij\u00f3o vows to govern \u2014 PP won 132 seats \u00b7 AP"),
    (19, "Eisenkot near deal to oust Netanyahu \u00b7 AP"),
    (20, "Lebanon arrests ex-Syrian general \u00b7 AP"),
    (21, "Trump seeks $1.5tn military budget \u00b7 AP"),
    (22, "Top US court weighs rifle bans \u00b7 AP"),
    (23, "Hasan execution halted \u2014 was set for today \u00b7 AP"),
    (24, "Libya military plane crash kills crew \u00b7 AP"),
    (25, "Russia summons Albanian, Libyan envoys \u00b7 Reuters"),
    (26, "France expels 2 Russians over drone \u00b7 AP"),
    (27, "November heat hit \u20182030s\u2019 levels \u00b7 AP"),
    (28, "Gaia maps trillions of stars \u00b7 ESA"),
    (29, "Canary arrivals near 16,000 in Nov \u00b7 AP"),
    (30, "California sues Kalshi over sports bets \u00b7 AP"),
    (31, "Mexico protests planned \u00b7 AP"),
    (32, "Kushner denies intel sharing cut \u00b7 AP"),
    (33, "EU ministers seek asylum deal \u00b7 AP"),
    (34, "Uganda mourns Chameleone, 47 \u00b7 AP"),
    (35, "Duterte impeachment trial resumes \u2014 Day 48 \u00b7 GMA"),
    (36, "Kyiv bridges halted in strikes \u00b7 AP"),
    (37, "Moscow claims 852 drones downed \u00b7 Russia"),
    (38, "Cape Town: 122 bodies in funeral probe \u00b7 BBC"),
    (39, "Cherkasy bridge hit in attack \u00b7 AP"),
    (40, "UK envoy home hit by shrapnel \u00b7 AP"),
    (41, "MLB lockout begins \u00b7 AP"),
    (42, "UNESCO lists Chinese cuisine \u00b7 UNESCO"),
    (43, "PNG rejects Bougainville split \u00b7 AP"),
    (44, "Marsh 105 lifts Australia past England \u00b7 AP"),
    (45, "Sikorski accuses Musk \u00b7 AP"),
    (46, "NATO split on drone shootdowns \u00b7 AP"),
    (47, "Gaza toll 1,727 since ceasefire \u00b7 AP"),
    (48, "\u2018Slopaganda\u2019 is Word of the Year \u00b7 OUP"),
]

NUMBERS = [
    ("17", "killed across Ukraine"),
    ("224", "feared dead at sea"),
    ("363\u2013166", "Delhi vote"),
    ("4.5\u20132.5", "Gukesh trails"),
    ("~3,200 km", "Clipper flyby"),
    ("$95", "Brent crude"),
]

TIMELINE = [
    ("OVERNIGHT", "Kim heads home"),
    ("MORNING", "Delhi votes"),
    ("MIDDAY", "Kyiv counts its dead"),
    ("AFTERNOON", "Epstein bill to Trump"),
    ("EVENING", "Gukesh plays Game 8"),
    ("TONIGHT", "Clipper flies by"),
]

TRAPS = ("Buffett died 1 Dec \u2014 tributes today  \u00b7  Alaska 7.5 quake 29\u201330 Nov  "
         "\u00b7  Mexico 6.8 quake 30 Nov  \u00b7  Spain's election Sun 29 Nov  "
         "\u00b7  Kim arrived in Beijing 1 Dec")

REGIONS = ["EUROPE", "EAST ASIA", "MIDDLE EAST", "AFRICA", "N. AMERICA",
           "SOUTH ASIA", "S.E. ASIA", "OCEANIA", "SPACE", "WORLD"]

# Region of every brief (15-48), in order, for the counts line.
BRIEF_REGIONS = [
    "N. AMERICA", "MIDDLE EAST", "EUROPE", "EUROPE", "MIDDLE EAST",
    "MIDDLE EAST", "N. AMERICA", "N. AMERICA", "N. AMERICA", "AFRICA",
    "EUROPE", "EUROPE", "WORLD", "SPACE", "AFRICA",
    "N. AMERICA", "N. AMERICA", "N. AMERICA", "EUROPE", "AFRICA",
    "S.E. ASIA", "EUROPE", "EUROPE", "AFRICA", "EUROPE",
    "EUROPE", "N. AMERICA", "EAST ASIA", "OCEANIA", "OCEANIA",
    "EUROPE", "EUROPE", "MIDDLE EAST", "WORLD",
]

# Pin offsets (map px) so the crowded Europe/Mediterranean cluster does
# not stack: each offset pin gets a leader line to its true location.
PIN_OFFSETS = {
    6: (0, -12), 1: (-13, 0), 8: (-13, 8), 3: (22, -13),
    13: (14, 6), 12: (-14, 7), 10: (21, 13),
}

# (lon, lat) of the 14 illustrated stories, for the map pins.
PINS = {
    1: (30.5, 50.4), 2: (116.4, 39.9), 3: (35.5, 33.9), 4: (-17.0, 20.9),
    5: (-77.0, 38.9), 6: (28.2, 59.4), 7: (77.2, 28.6), 8: (6.1, 46.2),
    9: (-35.0, 10.0), 10: (34.5, 31.5), 11: (-118.2, 34.1),
    12: (35.3, 31.9), 13: (12.0, 37.0), 14: (-96.0, 41.3),
}

# ---------------------------------------------------------------- scenes
def _sky(cv, x, y, w, h, c=SKY):
    cv.rect(x, y, w, h, c)


def scene_kyiv(cv, x, y, w, h):
    _sky(cv, x, y, w, h, NIGHT)
    # stars
    for sx, sy in [(8, 6), (30, 12), (60, 5), (90, 10), (120, 7), (150, 12),
                   (180, 6), (210, 11), (45, 18), (105, 16), (165, 18)]:
        if sx < w:
            cv.set(x + sx, y + sy, (255, 255, 255))
    # dark skyline
    cv.rect(x, y + h - 26, w, 26, (16, 24, 46))
    cv.rect(x + int(w * 0.08), y + h - 44, int(w * 0.16), 44, (24, 34, 62))
    cv.rect(x + int(w * 0.30), y + h - 38, int(w * 0.14), 38, (20, 29, 54))
    # German embassy: lit building with flag
    ex, ey = x + int(w * 0.58), y + h - 52
    cv.rect(ex, ey, int(w * 0.24), 52, (214, 200, 160))
    cv.rect(ex, ey, int(w * 0.24), 6, (150, 40, 30))
    for wy in range(3):
        for wx in range(4):
            cv.rect(ex + 6 + wx * 12, ey + 12 + wy * 12, 7, 8, (255, 214, 110))
    fx = ex + int(w * 0.10)
    cv.vline(fx, ey - 12, 12, INK)
    cv.rect(fx, ey - 12, 14, 3, (0, 0, 0))
    cv.rect(fx, ey - 9, 14, 3, (200, 0, 0))
    cv.rect(fx, ey - 6, 14, 3, (255, 200, 0))
    # explosion burst + smoke over the skyline
    bx, by = x + int(w * 0.36), y + int(h * 0.42)
    cv.circle(bx, by, 10, (255, 120, 30))
    cv.circle(bx, by, 7, (255, 170, 40))
    cv.circle(bx, by, 4, (255, 220, 90))
    for dx, dy in [(-14, -4), (14, -6), (-10, 10), (12, 8), (0, -14)]:
        cv.circle(bx + dx, by + dy, 2, (255, 140, 30))
    cv.circle(bx - 18, by - 8, 6, (120, 120, 125))
    cv.circle(bx + 16, by - 12, 7, (105, 105, 110))
    # drone dots
    cv.set(x + int(w * 0.80), y + 10, (255, 80, 60))
    cv.set(x + int(w * 0.84), y + 16, (255, 80, 60))


def scene_kim_train(cv, x, y, w, h):
    _sky(cv, x, y, w, h)
    # sun
    cv.circle(x + w - 18, y + 12, 8, (255, 210, 90))
    # station building with red roof
    bx, by = x + int(w * 0.55), y + h - 40
    cv.rect(bx, by, int(w * 0.38), 40, (226, 208, 172))
    cv.poly([(bx - 6, by), (bx + int(w * 0.19), by - 14),
             (bx + int(w * 0.38) + 6, by), (bx + int(w * 0.38), by),
             (bx, by)], (178, 52, 40))
    for wx in range(3):
        cv.rect(bx + 8 + wx * 16, by + 10, 9, 12, (90, 110, 130))
    # red carpet
    cv.poly([(bx, y + h), (bx + 14, by + 40), (bx + 40, by + 40),
             (bx + 54, y + h)], (178, 52, 40))
    # flags
    for fx, cols in [(bx + 8, ((200, 0, 0), (255, 220, 0))),
                     (bx + int(w * 0.38) - 16, ((0, 60, 160), (255, 255, 255)))]:
        cv.vline(fx, by - 16, 16, INK)
        cv.rect(fx, by - 16, 12, 4, cols[0])
        cv.rect(fx, by - 12, 12, 4, cols[1])
    # green armoured train
    ty = y + h - 22
    cv.rect(x + 6, ty, int(w * 0.52), 16, (30, 90, 60))
    cv.rect(x + 6, ty, int(w * 0.52), 5, (52, 130, 84))
    for wx in range(5):
        cv.rect(x + 12 + wx * 18, ty + 7, 12, 6, (255, 240, 180))
    for wx in range(4):
        cv.circle(x + 18 + wx * 22, ty + 18, 3, INK)
    cv.rect(x, ty + 20, w, 2, (90, 90, 90))


def scene_un_lebanon(cv, x, y, w, h):
    _sky(cv, x, y, w, h)
    # UN slab building
    bx, by = x + int(w * 0.10), y + h - 44
    cv.rect(bx, by, int(w * 0.34), 44, (240, 244, 248))
    cv.rect(bx, by, int(w * 0.34), 4, (40, 90, 160))
    for wy in range(4):
        for wx in range(4):
            cv.rect(bx + 5 + wx * 13, by + 8 + wy * 9, 8, 5, (120, 170, 210))
    # UN emblem circle
    cv.circle(x + int(w * 0.62), y + 16, 11, (255, 255, 255))
    cv.circle(x + int(w * 0.62), y + 16, 11, (40, 90, 160), fill=False)
    cv.circle(x + int(w * 0.62), y + 16, 5, (40, 90, 160))
    # broken wall / rubble
    rx = x + int(w * 0.55)
    cv.poly([(rx, y + h), (rx + 12, y + h - 22), (rx + 30, y + h - 8),
             (rx + 44, y + h - 26), (rx + 62, y + h - 6), (rx + 76, y + h)],
            (150, 140, 125))
    cv.rect(rx + 8, y + h - 8, 10, 8, (120, 112, 100))
    cv.rect(rx + 40, y + h - 6, 12, 6, (105, 98, 88))


def scene_boat(cv, x, y, w, h):
    _sky(cv, x, y, w, h, SEA)
    # waves
    for wy in range(3):
        yy = y + h - 14 - wy * 8
        for wx in range(0, w, 26):
            cv.line(x + wx, yy, x + wx + 13, yy - 3, (220, 235, 245))
    # capsized hull, tilted
    cv.poly([(x + int(w * 0.30), y + int(h * 0.45)),
             (x + int(w * 0.72), y + int(h * 0.55)),
             (x + int(w * 0.66), y + int(h * 0.68)),
             (x + int(w * 0.36), y + int(h * 0.60))], (60, 45, 35))
    cv.rect(x + int(w * 0.52), y + int(h * 0.50), 16, 5, (200, 60, 40))
    # life ring
    rx, ry = x + int(w * 0.16), y + int(h * 0.62)
    cv.circle(rx, ry, 9, (255, 110, 40))
    cv.circle(rx, ry, 5, SEA)
    cv.rect(rx - 9, ry - 2, 4, 4, (255, 255, 255))
    cv.rect(rx + 5, ry - 2, 4, 4, (255, 255, 255))
    # distant shore
    cv.rect(x, y, w, 6, (232, 220, 200))


def scene_epstein(cv, x, y, w, h):
    _sky(cv, x, y, w, h)
    # capitol dome
    cx = x + w // 2
    cv.rect(cx - int(w * 0.30), y + h - 22, int(w * 0.60), 22, (238, 234, 224))
    for i in range(5):
        cv.rect(cx - int(w * 0.26) + i * int(w * 0.11), y + h - 40, 6, 18,
                (210, 204, 190))
    cv.ellipse(cx, y + h - 46, int(w * 0.16), 12, (245, 242, 234))
    cv.vline(cx, y + h - 58, 12, INK)
    cv.circle(cx, y + h - 60, 2, INK)
    # bill document with red seal
    dx, dy = x + 8, y + h - 26
    cv.rect(dx, dy, 26, 22, (255, 255, 255))
    for ly in range(4):
        cv.rect(dx + 4, dy + 4 + ly * 4, 18, 1, MUTED)
    cv.circle(dx + 20, dy + 17, 4, (178, 34, 28))


def scene_estonia(cv, x, y, w, h):
    _sky(cv, x, y, w, h)
    # road
    cv.rect(x, y + h - 14, w, 14, (120, 120, 120))
    cv.rect(x, y + h - 8, w, 1, (255, 255, 255))
    # concrete blocks
    for bx in range(4):
        cv.rect(x + 8 + bx * 22, y + h - 30, 18, 16, (150, 150, 148))
    # striped barrier arm
    cv.line(x + 6, y + h - 34, x + w - 6, y + h - 44, (200, 40, 30))
    for i in range(6):
        xx = x + 8 + i * 16
        cv.line(xx, y + h - 34 - (i * 10 // 6), xx + 8,
                y + h - 36 - (i * 10 // 6), (255, 255, 255))
    # Estonian flag
    fx = x + w - 20
    cv.vline(fx, y + 6, 26, INK)
    cv.rect(fx, y + 6, 16, 4, (0, 90, 170))
    cv.rect(fx, y + 10, 16, 4, (0, 0, 0))
    cv.rect(fx, y + 14, 16, 4, (255, 255, 255))
    # guard post
    cv.rect(x + 8, y + h - 44, 14, 30, (90, 110, 130))
    cv.rect(x + 8, y + h - 44, 14, 5, (60, 80, 100))


def scene_delhi(cv, x, y, w, h):
    _sky(cv, x, y, w, h)
    # parliament building
    bx, by = x + int(w * 0.06), y + h - 34
    cv.rect(bx, by, int(w * 0.52), 34, (214, 186, 140))
    for i in range(5):
        cv.rect(bx + 6 + i * 16, by + 8, 6, 26, (240, 220, 180))
    cv.poly([(bx - 4, by), (bx + int(w * 0.26), by - 12),
             (bx + int(w * 0.52) + 4, by)], (178, 52, 40))
    # vote tally bars
    tx = x + int(w * 0.60)
    cv.text(tx, y + 4, "SSB9", "363", (30, 122, 52))
    cv.rect(tx, y + 16, int(w * 0.22), 7, (30, 122, 52))
    cv.text(tx, y + 26, "SSB9", "166", (178, 34, 28))
    cv.rect(tx, y + 38, int(w * 0.10), 7, (178, 34, 28))
    # ballot box
    cv.rect(x + int(w * 0.68), y + h - 16, 22, 12, (90, 110, 130))
    cv.rect(x + int(w * 0.70), y + h - 22, 14, 6, (255, 255, 255))


def scene_chess(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (240, 235, 222))
    # board
    bs = min(h - 8, int(w * 0.42))
    bx, by = x + 6, y + (h - bs) // 2
    for r in range(4):
        for c in range(4):
            col = (250, 248, 240) if (r + c) % 2 == 0 else (60, 45, 35)
            cv.rect(bx + c * (bs // 4), by + r * (bs // 4), bs // 4, bs // 4, col)
    # king + pawn
    cv.circle(bx + bs // 8, by + bs // 8, 5, (20, 20, 20))
    cv.circle(bx + 3 * bs // 8, by + 5 * bs // 8, 4, (245, 245, 245))
    # clock
    cx, cy = x + w - 24, y + 28
    cv.circle(cx, cy, 12, (255, 255, 255))
    cv.circle(cx, cy, 12, INK, fill=False)
    cv.line(cx, cy, cx, cy - 8, INK)
    cv.line(cx, cy, cx + 6, cy + 3, INK)
    cv.text(x + int(w * 0.52), y + h - 14, "SSB9", "4.5\u20132.5", RED)


def scene_clipper(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (10, 14, 30))
    for sx, sy in [(10, 8), (40, 5), (70, 12), (110, 6), (150, 10), (190, 7),
                   (25, 20), (90, 22), (140, 18), (180, 22)]:
        if sx < w:
            cv.set(x + sx, y + sy, (255, 255, 255))
    # Earth, lower left
    ex, ey = x + int(w * 0.22), y + h - 6
    cv.circle(ex, ey, 26, (52, 120, 200))
    cv.ellipse(ex - 12, ey - 14, 12, 7, (60, 160, 90))
    cv.ellipse(ex + 4, ey - 22, 9, 5, (60, 160, 90))
    cv.ellipse(ex - 8, ey - 8, 14, 4, (255, 255, 255))
    # trajectory arc
    for t in range(0, 41):
        ax = x + int(w * 0.22) + t * (w - int(w * 0.22) - 30) // 40
        ay = y + h - 30 - int((h * 0.55) * (t / 40.0) * (1 - t / 80.0))
        cv.set(ax, ay, (255, 210, 90))
    # spacecraft with solar panels
    sx, sy = x + w - 34, y + int(h * 0.30)
    cv.rect(sx - 26, sy - 3, 22, 6, (40, 90, 160))
    cv.rect(sx, sy - 5, 10, 10, (220, 180, 60))
    cv.rect(sx + 10, sy - 3, 22, 6, (40, 90, 160))


def scene_gaza_tents(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (180, 190, 200))
    # rain
    for rx in range(6, w, 16):
        cv.line(x + rx, y + 4, x + rx - 4, y + 14, (120, 150, 180))
    # clouds
    cv.ellipse(x + int(w * 0.20), y + 8, 22, 7, (140, 148, 155))
    cv.ellipse(x + int(w * 0.70), y + 6, 26, 8, (140, 148, 155))
    # tents
    for i in range(4):
        tx = x + 8 + i * int(w * 0.23)
        cv.poly([(tx, y + h - 8), (tx + 14, y + h - 30),
                 (tx + 28, y + h - 8)], (238, 230, 210))
        cv.line(tx + 14, y + h - 30, tx + 14, y + h - 8, (180, 170, 150))
    # puddles
    cv.ellipse(x + int(w * 0.30), y + h - 4, 18, 3, (90, 140, 180))
    cv.ellipse(x + int(w * 0.72), y + h - 4, 14, 3, (90, 140, 180))


def scene_california(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (150, 165, 180))
    # storm clouds + rain
    cv.ellipse(x + int(w * 0.25), y + 6, 30, 9, (90, 100, 115))
    cv.ellipse(x + int(w * 0.70), y + 4, 34, 10, (80, 90, 105))
    for rx in range(4, w, 14):
        cv.line(x + rx, y + 16, x + rx - 3, y + 26, (200, 215, 230))
    # flooded street
    cv.rect(x, y + h - 18, w, 18, (70, 130, 175))
    # house roof + car above water
    hx = x + int(w * 0.12)
    cv.poly([(hx, y + h - 18), (hx + 20, y + h - 36), (hx + 40, y + h - 18)],
            (150, 70, 50))
    cv.rect(hx + 6, y + h - 24, 28, 6, (220, 205, 180))
    cx = x + int(w * 0.62)
    cv.rect(cx, y + h - 26, 34, 8, (178, 34, 28))
    cv.rect(cx + 6, y + h - 32, 20, 6, (120, 160, 200))


def scene_church(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (240, 225, 200))
    # church
    bx, by = x + int(w * 0.30), y + h - 34
    cv.rect(bx, by, int(w * 0.40), 34, (232, 214, 176))
    cv.poly([(bx - 4, by), (bx + int(w * 0.20), by - 12),
             (bx + int(w * 0.40) + 4, by)], (150, 50, 40))
    cv.vline(bx + int(w * 0.20), by - 22, 10, INK)
    cv.hline(bx + int(w * 0.20) - 4, by - 19, 8, INK)
    cv.rect(bx + int(w * 0.20) - 3, by + 8, 6, 14, (90, 70, 50))
    # flames at the base
    for fx in range(3):
        fxx = bx + 2 + fx * 14
        cv.poly([(fxx, y + h), (fxx + 5, y + h - 16 - fx * 2),
                 (fxx + 10, y + h)], (240, 130, 30))
        cv.poly([(fxx + 2, y + h), (fxx + 5, y + h - 9),
                 (fxx + 8, y + h)], (255, 210, 60))
    # smoke
    cv.circle(bx + int(w * 0.30), by - 16, 7, (120, 120, 120))
    cv.circle(bx + int(w * 0.34), by - 24, 9, (105, 105, 105))


def scene_soufia(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (70, 130, 175))
    # wave dashes
    for wx in range(8, w, 22):
        cv.line(x + wx, y + h - 8, x + wx + 8, y + h - 8, (200, 220, 235))
    # tanker hull
    hx, hy = x + int(w * 0.08), y + h - 20
    cv.rect(hx, hy, int(w * 0.62), 12, (120, 40, 30))
    cv.rect(hx, hy, int(w * 0.62), 4, (60, 60, 60))
    # containers
    for i, col in enumerate(((40, 90, 160), (200, 140, 40), (60, 140, 70))):
        cv.rect(hx + 6 + i * 26, hy - 12, 24, 12, col)
    # bridge tower + EU flag
    cv.rect(hx + int(w * 0.62) - 14, hy - 22, 14, 22, (230, 225, 210))
    mx = hx + int(w * 0.62) - 7
    cv.vline(mx, hy - 26, 6, INK)
    cv.rect(mx, hy - 32, 14, 7, (0, 50, 150))
    for dx in range(3):
        for dy in range(2):
            cv.set(mx + 3 + dx * 4, hy - 30 + dy * 3, (255, 220, 0))
    # naval vessel alongside
    nx, ny = x + int(w * 0.76), y + h - 16
    cv.rect(nx, ny, 34, 8, (120, 130, 140))
    cv.rect(nx + 6, ny - 8, 14, 8, (140, 150, 160))


def scene_buffett(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (242, 236, 220))
    # rising chart
    ox, oy = x + 8, y + h - 10
    cv.line(ox, y + 6, ox, oy, INK)
    cv.line(ox, oy, x + w - 6, oy, INK)
    pts = [(ox + 6, oy - 6), (ox + 22, oy - 12), (ox + 38, oy - 10),
           (ox + 54, oy - 22), (ox + 70, oy - 20), (ox + 86, oy - 34)]
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], (30, 122, 52))
        cv.line(a[0], a[1] + 1, b[0], b[1] + 1, (30, 122, 52))
    # arrow head
    cv.poly([(ox + 86, oy - 34), (ox + 80, oy - 30), (ox + 84, oy - 26)],
            (30, 122, 52))
    # coins
    for i, (cx, cy) in enumerate([(x + w - 22, y + 12), (x + w - 34, y + 22)]):
        cv.circle(cx, cy, 8, (212, 175, 55))
        cv.circle(cx, cy, 8, (150, 115, 30), fill=False)
        cv.text(cx - 3, cy - 4, "SSB9", "$", (120, 90, 20))
    cv.text(x + 10, y + 6, "SSB9", "96", MUTED)


SCENES = {
    "kyiv": scene_kyiv, "kim_train": scene_kim_train,
    "un_lebanon": scene_un_lebanon, "boat": scene_boat,
    "epstein": scene_epstein, "estonia": scene_estonia,
    "delhi": scene_delhi, "chess": scene_chess,
    "clipper": scene_clipper, "gaza_tents": scene_gaza_tents,
    "california": scene_california, "church": scene_church,
    "soufia": scene_soufia, "buffett": scene_buffett,
}

TAG_COLORS = {"CONFIRMED": GREEN_TAG, "REPORTED": AMBER_TAG,
              "OFFICIAL": BLUE_TAG, "TODAY": RED, "CLAIM": GREY_TAG}

# Coarse continent polygons (lon, lat), equirectangular.
CONTINENTS = [
    [(-168, 66), (-140, 70), (-125, 72), (-110, 73), (-95, 80), (-85, 80),
     (-75, 73), (-65, 60), (-55, 47), (-70, 42), (-75, 35), (-80, 26),
     (-85, 20), (-90, 15), (-97, 16), (-105, 20), (-115, 28), (-125, 40),
     (-140, 60), (-155, 58), (-165, 60)],
    [(-58, 64), (-45, 60), (-30, 68), (-40, 76), (-55, 74)],
    [(-80, 10), (-75, 5), (-60, 0), (-50, -5), (-35, -8), (-40, -20),
     (-48, -28), (-58, -35), (-65, -45), (-70, -54), (-73, -40),
     (-75, -25), (-80, -15), (-80, -5)],
    [(-17, 15), (-10, 30), (0, 36), (10, 37), (20, 32), (32, 31),
     (35, 28), (40, 15), (48, 11), (51, 10), (40, 0), (35, -10),
     (30, -20), (20, -35), (15, -30), (12, -18), (9, -5), (9, 4),
     (-8, 5), (-15, 12)],
    [(-10, 36), (-9, 43), (-2, 48), (0, 50), (5, 58), (10, 57),
     (18, 56), (21, 55), (24, 60), (30, 70), (40, 68), (55, 69),
     (70, 72), (90, 75), (110, 76), (130, 72), (150, 70), (170, 66),
     (178, 65), (170, 60), (160, 55), (150, 45), (140, 40), (130, 35),
     (120, 30), (110, 20), (105, 10), (100, 5), (95, 15), (90, 22),
     (80, 15), (75, 8), (70, 20), (60, 25), (55, 26), (50, 30),
     (45, 28), (40, 35), (35, 36), (30, 36), (25, 40), (20, 40),
     (12, 44), (5, 43), (-2, 37)],
    [(-5, 50), (-3, 53), (-5, 56), (-2, 58), (0, 53), (1, 51)],
    [(130, 31), (132, 33), (135, 34), (138, 35), (140, 38), (142, 42),
     (144, 44)],
    [(113, -22), (114, -30), (120, -34), (130, -32), (140, -38),
     (150, -37), (153, -27), (146, -19), (142, -11), (136, -12),
     (132, -12), (126, -14), (122, -17), (114, -21)],
]
ISLANDS = [(100, 0), (114, 0), (138, -5), (110, -7), (105, -2), (125, 2)]


def draw_map(cv, x, y, w, h):
    cv.rect(x, y, w, h, MAP_SEA)
    lon0, lon1, lat0, lat1 = -168.0, 190.0, -58.0, 84.0

    def proj(lon, lat):
        px = x + int((lon - lon0) / (lon1 - lon0) * w)
        py = y + int((lat1 - lat) / (lat1 - lat0) * h)
        return (px, py)

    for poly in CONTINENTS:
        cv.poly([proj(lo, la) for lo, la in poly], LAND)
    for lo, la in ISLANDS:
        px, py = proj(lo, la)
        cv.ellipse(px, py, 3, 2, LAND)
    for n, (lo, la) in sorted(PINS.items()):
        px, py = proj(lo, la)
        ox, oy = PIN_OFFSETS.get(n, (0, 0))
        if (ox, oy) != (0, 0):
            cv.line(px, py, px + ox, py + oy, (120, 110, 100))
            cv.circle(px, py, 2, RED)
            px, py = px + ox, py + oy
        cv.circle(px, py, 8, RED)
        cv.circle(px, py, 8, (255, 255, 255), fill=False)
        s = str(n)
        tw = cv.text_w("SSB9", s)
        cv.text(px - tw // 2, py - 5, "SSB9", s, (255, 255, 255))


def tag_pill(cv, x, y, tag):
    c = TAG_COLORS[tag]
    w = cv.text_w("SSB9", tag) + 10
    cv.rect(x, y, w, 12, c)
    cv.text(x + 5, y + 1, "SSB9", tag, (255, 255, 255))
    return w


def region_counts():
    counts = {r: 0 for r in REGIONS}
    for s in STORIES:
        counts[s["region"]] += 1
    for r in BRIEF_REGIONS:
        counts[r] += 1
    return counts


def build():
    cv = Canvas(W, H, PAPER)
    MX = 14
    CW = W - 2 * MX

    # ---- masthead
    cv.text(MX, 8, "SSB11", "THE WORLD IN ONE DAY", RED)
    right = "48 STORIES \u00b7 10 REGIONS \u00b7 THU 3 DEC 2026"
    cv.text(MX + CW - cv.text_w("SSB10", right), 9, "SSB10", right, INK)
    cv.rect(MX, 28, CW, 2, INK)

    # ---- headline + deck
    cv.text(MX, 32, "SB44", "Thursday 3 December 2026", INK)
    cv.rect(MX, 80, CW, 1, FAINT)
    cv.text(MX, 86, "S16",
            "Kyiv counts its dead; Kim ends his Beijing visit; "
            "the UN charges war crimes in Lebanon.", INK)

    # ---- numbers strip
    ny, nh = 108, 34
    bw = (CW - 5 * 5) // 6
    for i, (num, label) in enumerate(NUMBERS):
        bx = MX + i * (bw + 5)
        cv.rect(bx, ny, bw, nh, CARD)
        cv.rect(bx, ny, bw, 1, TEAL)
        cv.text_c(bx + bw // 2, ny + 4, "SSB13", num, INK)
        cv.text_c(bx + bw // 2, ny + 21, "SS8", label, MUTED)

    # ---- timeline
    ty = 148
    tw = CW // 6
    for i, (lab, txt) in enumerate(TIMELINE):
        tx = MX + i * tw
        cv.text(tx, ty, "SSB9", lab, RED)
        cv.text(tx, ty + 11, "SS9", txt, INK)
    cv.rect(MX, 170, CW, 1, FAINT)

    # ---- hero row: 2 large stories
    hy, hh = 176, 172
    hw = (CW - 12) // 2
    for i, s in enumerate(STORIES[:2]):
        hx = MX + i * (hw + 12)
        cv.rect(hx, hy, hw, hh, CARD)
        cv.rect(hx, hy, hw, 1, RED)
        SCENES[s["scene"]](cv, hx + 1, hy + 1, hw - 2, 88)
        tag_pill(cv, hx + hw - 78, hy + 6, s["tag"])
        ky = hy + 94
        cv.text(hx + 8, ky, "SSB9",
                "%d \u00b7 %s \u00b7 %s \u2014 %s" % (
                    s["n"], s["region"], s["place"], s["topic"]), RED)
        hy2 = cv.para(hx + 8, ky + 13, "SB18", s["headline"], hw - 16,
                       INK, lh=22)
        cv.para(hx + 8, hy2 + 2, "SS10", s["deck"] + "  SOURCE: " + s["source"],
                hw - 16, MUTED, lh=13)

    # ---- card grid: 12 stories, 4 x 3
    gy = 354
    ch, cw = 106, (CW - 3 * 12) // 4
    for r in range(3):
        for c in range(4):
            s = STORIES[2 + r * 4 + c]
            cx = MX + c * (cw + 12)
            cy = gy + r * (ch + 6)
            cv.rect(cx, cy, cw, ch, CARD)
            SCENES[s["scene"]](cv, cx + 1, cy + 1, cw - 2, 46)
            tag_pill(cv, cx + cw - 62, cy + 5, s["tag"])
            ky = cy + 50
            cv.text(cx + 6, ky, "SSB9",
                    "%d \u00b7 %s \u00b7 %s" % (s["n"], s["region"], s["place"]),
                    RED)
            hy2 = cv.para(cx + 6, ky + 11, "SSB11", s["headline"], cw - 12,
                          INK, lh=12)
            cv.para(cx + 6, hy2 + 1, "SS8",
                    s["deck"] + " \u2014 " + s["source"], cw - 12, MUTED,
                    lh=10)

    # ---- map + also-today list
    my = 690
    cv.text(MX, my, "SSB10", "WHERE IT HAPPENED \u2014 PINS 1\u201314", RED)
    cv.text(MX + 342, my, "SSB10", "ALSO TODAY \u2014 STORIES 15\u201348", RED)
    draw_map(cv, MX, my + 16, 330, 230)
    lx = MX + 342
    lw = CW - 342
    colw = (lw - 12) // 2
    for col in range(2):
        items = BRIEFS[col * 17:(col + 1) * 17]
        ix = lx + col * (colw + 12)
        iy = my + 16
        for n, line in items:
            cv.text(ix, iy, "SSB9", str(n), RED)
            cv.text(ix + 18, iy, "SS9", line, INK)
            iy += 13
    # map caption as a legend inside the map's bottom-left corner
    cv.rect(MX, my + 16 + 230 - 13, 212, 13, CARD)
    cv.text(MX + 3, my + 16 + 230 - 12, "SS8",
            "9 = Clipper flyby, 20:14 UTC tonight.", MUTED)

    # ---- date check
    dy = 942
    cv.rect(MX, dy, CW, 1, RED)
    cv.text(MX, dy + 5, "SSB10",
            "DATE CHECK \u2014 THESE ARE NOT 3 DECEMBER", RED)
    cv.para(MX, dy + 19, "SS9", TRAPS, CW, INK, lh=12)

    # ---- footer
    fy = 982
    cv.rect(MX, fy, CW, 1, FAINT)
    cv.text(MX, fy + 5, "SS8",
            "Every story here happened or was first reported on Thursday "
            "3 December 2026. Sources are named on every story.", MUTED)
    cv.text(MX, fy + 17, "SS8",
            "HOW SURE: OFFICIAL = authority's word \u00b7 CONFIRMED = 2+ major "
            "outlets \u00b7 REPORTED = one outlet \u00b7 CLAIM = one side, "
            "unverified \u00b7 TODAY = due today. Scenes are drawn, not photographs.",
            MUTED)
    return cv


def main():
    cv = build()
    data = png_bytes(cv)
    path = write_output(data)
    print("%s %d bytes" % (path, len(data)))


if __name__ == "__main__":
    main()
