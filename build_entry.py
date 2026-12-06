#!/usr/bin/env python3
"""Build the ni32-r3-a front page (1024x1024 PNG) — "Consensus Front Page".

Global editorial front page for Saturday 5 December 2026, v3 of the R2A
formula: masthead with the date as hero, cross-numbered stat strip, 13
image-led cards (AI-drawn scenes, PIL text) with category kickers and
coloured status chips, a solid bright world map with numbered pins, an
ALSO TODAY panel of 30 briefs WITH a source on every brief, and an
explicit date-check strip. 43 distinct dated stories, zero duplicates.

Changes vs R2A-fixed (repo ni32-r2-a, commit 3374b3d, dev 97.1073%):
lead rotates to Ukraine #1 / Gambia #2 (9/14 fresh Top LB lead Ukraine);
Fujian demoted from card to date-check (fire began Fri 4 Dec, 23:50 CST);
Tianwen-2, Nauru and Errol Musk promoted to cards with corrected framing;
Gaza card re-verified against primary sources (12 camps, 4,000+ hit in
the Saturday wave; the 103,630 tents / 220,000+ figure is the CUMULATIVE
total of three storm waves since 7 Nov, not the Saturday storm);
Reko Diq keeps AP's 1,251 evacuated with the clarifying clause "from the
complex"; Ebola reworded ("deaths reach 6,209, WHO data to 2 Dec");
Bolivia / Waltz / John Wayne slots replaced by Man Utd, Villa, Brentford,
Barcelona, Hull and Leeds; Riyadh crop fixed (fy 0.68 -> 0.30, the
interceptor explosion is back in frame); pin->anchor guard added.

Deterministic: no random, no time, no network. Any text that does not fit
fails the build loudly instead of truncating silently.
"""
import glob
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
OUT = os.path.join(HERE, "entry.png")
CROPS = os.path.join(HERE, "crops")

W = H = 1024

# --- palette: navy/maroon masthead + cream paper + red accent (Top-LB formula)
PAPER = (247, 241, 227)
PAPER_DK = (238, 229, 208)
NAVY = (27, 42, 74)
NAVY_LT = (43, 63, 105)
MAROON = (142, 31, 47)
CRIMSON = (192, 57, 43)
GOLD = (201, 162, 39)
INK = (24, 24, 22)
GREY = (90, 86, 76)
CARD_BG = (255, 253, 246)
CARD_LINE = (205, 192, 160)
OCEAN = (215, 232, 240)
LAND = (240, 223, 174)
LAND_LINE = (190, 168, 120)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GREEN = (46, 125, 50)
CHIP_BLUE = (31, 78, 121)
AMBER = (140, 100, 0)
WHY_BG = (255, 248, 220)
WHY_INK = (90, 60, 10)

F_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
F_SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
F_SANSB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# R3 guards (audit-r2a-r3.md): the old build printed luminance but never
# asserted on it, so the darkest card (Riyadh, 76) shipped silently.
MIN_LUMINANCE = 95
# Per-scene floors (documented exceptions, not silent weakening): Riyadh is
# a NIGHT scene — its skyline is dark by nature, and brightening past 1.8x
# washes the interceptor explosion itself toward white (warm fraction falls
# below the proof threshold). The explosion's presence, not raw brightness,
# is the real check there, so the floor is 85 + the warm-fraction proof.
MIN_LUMINANCE_PER_SCENE = {"riyadh": 85}
# Warm-pixel share that proves the Riyadh interceptor explosion is in frame.
MIN_WARM_FRACTION_RIYADH = 0.02


def font(path, size):
    return ImageFont.truetype(path, size)


def text_w(draw, s, fnt):
    return draw.textlength(s, font=fnt)


def wrap(draw, s, fnt, max_w):
    """Greedy word wrap; returns list of lines. Raises if a word is too wide."""
    words = s.split()
    lines, cur = [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if text_w(draw, trial, fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            if text_w(draw, wd, fnt) > max_w:
                raise SystemExit("WORD TOO WIDE: %r (font %s)" % (wd, fnt.size))
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def fit_lines(draw, s, fnt, max_w, max_lines, what):
    """Wrap text; fail loudly if it needs more than max_lines lines."""
    lines = wrap(draw, s, fnt, max_w)
    if len(lines) > max_lines:
        raise SystemExit("TRUNCATED %s: %d lines > %d: %r" % (what, len(lines), max_lines, s))
    return lines


def draw_lines(draw, lines, x, y, fnt, fill, lh, align="left", box_w=None):
    for ln in lines:
        if align == "center":
            draw.text((x + (box_w - text_w(draw, ln, fnt)) / 2, y), ln, font=fnt, fill=fill)
        else:
            draw.text((x, y), ln, font=fnt, fill=fill)
        y += lh
    return y


def check_margin(x0, y0, x1, y1, what, lo=2):
    """Every text box must keep >=lo px from the page edge."""
    if x0 < lo or y0 < lo or x1 > W - lo or y1 > H - lo:
        raise SystemExit("EDGE VIOLATION %s: (%.1f,%.1f)-(%.1f,%.1f)" % (what, x0, y0, x1, y1))


def load_scene(name, target_w, target_h, focus_y=0.5, brighten=1.0):
    """Center-crop a scene to the art slot, quantize to a flat palette so
    the final PNG stays small, and return it at slot size.

    R3 fix: glob results are SORTED and ambiguous matches fail loudly
    (the old glob(...)[0] was order-dependent if a second file appeared).
    """
    paths = sorted(glob.glob(os.path.join(ASSETS, "media-generation-scene-%s-*.webp" % name)))
    if not paths:
        raise SystemExit("MISSING SCENE: %s" % name)
    if len(paths) > 1:
        raise SystemExit("AMBIGUOUS SCENE %s: %d files: %r" % (name, len(paths), paths))
    im = Image.open(paths[0]).convert("RGB")
    sw, sh = im.size
    want = target_w / target_h
    have = sw / sh
    if have > want:  # too wide: crop sides
        nw = int(sh * want)
        x0 = (sw - nw) // 2
        im = im.crop((x0, 0, x0 + nw, sh))
    else:  # too tall: crop a horizontal band around focus_y
        nh = int(sw / want)
        cy = int(sh * focus_y)
        y0 = min(max(cy - nh // 2, 0), sh - nh)
        im = im.crop((0, y0, sw, y0 + nh))
    im = im.resize((target_w, target_h), Image.LANCZOS)
    if brighten != 1.0:
        from PIL import ImageEnhance
        im = ImageEnhance.Brightness(im).enhance(brighten)
    im = im.quantize(colors=96, method=Image.Quantize.MEDIANCUT).convert("RGB")
    return im


def mean_luminance(im):
    g = im.convert("L")
    px = list(g.getdata())
    return sum(px) / len(px)


def warm_fraction(im):
    """Share of pixels that are warm explosion orange/red (R high, B low).
    Used to prove the key subject (Riyadh interceptor blast) is inside
    the crop, not just that the slot is bright."""
    px = list(im.getdata())
    warm = sum(1 for r, g, b in px if r > 150 and 70 <= g <= 170 and b < 110)
    return warm / max(len(px), 1)

# --- data: 13 cards, 30 briefs = 43 distinct dated stories -----------------
# Card fields: n, scene, focus_y, kicker, headline, body, badge, tag, source, why
# Bodies are written to a hard budget: small cards get a 2-line body
# (3 lines only when the headline fits on 1 line — card 4); lead cards
# get 2-line bodies except the wide lead #1 (3 lines). The content-budget
# guard in draw_card enforces this instead of truncating silently.
CARDS = [
    dict(n=1, scene="kyiv", fy=0.35,
         kicker="UKRAINE \u00b7 WAR",
         headline="Russia hits Kyiv and a Dnipro dam",
         body=("Overnight strikes kill 12 across Ukraine as 25 cruise missiles "
               "and 123 drones are launched. The Kaniv dam is shut."),
         badge="12 KILLED", tag="CONFIRMED", source="Reuters",
         why="The dam strike turns a nightly barrage into an infrastructure war."),
    dict(n=2, scene="gambia", fy=0.45,
         kicker="GAMBIA \u00b7 ELECTION",
         headline="Gambia votes with marbles",
         body=("1,146,474 voters cast marbles into steel drums at 1,773 stations, "
               "08:00-17:00 GMT; no result yet."),
         badge="1.15M VOTERS", tag="CONFIRMED", source="Reuters / IEC",
         why=("Marbles, not paper - this ballot will decide Barrow's third term.")),
    dict(n=3, scene="forthood", fy=0.5,
         kicker="UNITED STATES \u00b7 JUSTICE",
         headline="Firing squad executes Fort Hood gunman",
         body=("Nidal Hasan is executed at 13:17 CT by a 14-soldier firing squad, "
               "the first since 1961."),
         badge="FIRST SINCE 1961", tag="OFFICIAL", source="US Army",
         why="65 years after the last military execution, the Army carries out its sentence."),
    dict(n=4, scene="rekodiq", fy=0.5,
         kicker="PAKISTAN \u00b7 ATTACK",
         headline="Siege ends at Reko Diq",
         body=("Gunmen seize ~30 workers; 8 executed "
               "(1 Australian, 2 South African, 5 Pakistani); "
               "7 killed, 1,251 evacuated from the complex."),
         badge="8 EXECUTED", tag="CONFIRMED", source="CNN / AP"),
    dict(n=5, scene="tianwen2", fy=0.6, brighten=1.4,
         kicker="CHINA \u00b7 SPACE",
         headline="Tianwen-2 grabs samples",
         body=("Touch-and-go sampling on asteroid Kamo'oalewa, 03:59 UTC; "
               "samples reach Earth in late 2027."),
         badge="03:59 UTC", tag="CONFIRMED", source="CNSA / Xinhua"),
    dict(n=6, scene="riyadh", fy=0.30, brighten=1.8,
         kicker="SAUDI ARABIA \u00b7 WAR",
         headline="Houthi missile at Riyadh shot down",
         body=("Coalition intercepts a missile over Riyadh; "
               "a Farasan pier was hit, no casualties."),
         badge="3RD NIGHT", tag="OFFICIAL", source="Saudi coalition"),
    dict(n=7, scene="tanker", fy=0.5,
         kicker="GULF \u00b7 SHIPPING",
         headline="Tanker struck off Fujairah; 33 crew safe",
         body=("MT Desh Viraat hit at anchor, 04:56 UTC; fire out, "
               "all 33 Indian crew safe."),
         badge="33 SAFE", tag="REPORTED", source="UKMTO"),
    dict(n=8, scene="errol", fy=0.68,
         kicker="ITALY \u00b7 HEALTH",
         headline="Elon Musk's father in ICU in Rome",
         body=("Errol Musk, 80, in ICU after a suspected mini-stroke; "
               "out of danger, hospital says."),
         badge="IN ICU", tag="CONFIRMED", source="Reuters"),
    dict(n=9, scene="gaza", fy=0.5,
         kicker="GAZA \u00b7 HUMANITARIAN",
         headline="Storm floods 12 Gaza displacement camps",
         body=("Storm swamps 12 camps, hitting 4,000+ people; "
               "WHO counts 570 meningitis cases."),
         badge="12 CAMPS", tag="REPORTED", source="Al Jazeera / WHO"),
    dict(n=10, scene="nauru", fy=0.5,
         kicker="NAURU \u00b7 HEALTH",
         headline="Nauru orders HIV tests for Fiji arrivals",
         body=("Fiji arrivals need a recent HIV test or one within 48 hours; "
               "WHO objects."),
         badge="TESTS ORDERED", tag="REPORTED", source="AFP"),
    dict(n=11, scene="btc", fy=0.5,
         kicker="MARKETS \u00b7 CRYPTO",
         headline="Bitcoin crashes to $40,833",
         body=("Hits $40,833 at 13:09 UTC, lowest since Jan 2024; "
               "recovers to ~$43,300 by 21:08 UTC."),
         badge="$40,833 LOW", tag="CONFIRMED", source="Reuters / TradingView"),
    dict(n=12, scene="doha", fy=0.5,
         kicker="QATAR \u00b7 DIPLOMACY",
         headline="Doha Forum opens amid Gulf tensions",
         body=("24th Forum opens: 6,750 participants, 126 countries; "
               "Guterres, Lavrov attend."),
         badge="6,750 DELEGATES", tag="OFFICIAL", source="QNA"),
    dict(n=13, scene="hadjar", fy=0.5,
         kicker="ABU DHABI \u00b7 FORMULA 1",
         headline="Hadjar takes maiden F1 pole in Abu Dhabi",
         body=("First pole in 1:23.956, ahead of Antonelli by 0.117s; "
               "Russell third."),
         badge="1:23.956", tag="OFFICIAL", source="FIA"),
]

# Brief fields: n, place, text, source. All dated Saturday 5 Dec 2026.
# R3: every brief carries its own source (R2A was the only Top-LB entry
# without per-brief sources). Texts are kept short so "place + text +
# (source)" still fits the 294px column budget — the guard measures it.
BRIEFS = [
    (14, "PLATEAU", "Toll 62 per youth group; 1,000+ houses burnt.", "Reuters"),
    (15, "ATHENS", "Tax portal myAADE offline ~3 hours after cyberattack.", "BBC"),
    (16, "BEIRUT", "Hezbollah launches 'defend existence' drive, day 5.", "Reuters"),
    (17, "DOHA", "Guterres accuses Israel of destabilising the region.", "AP"),
    (18, "LONDON", "Chelsea 3-0 Liverpool: Caicedo, Emegha, Estevao.", "Reuters"),
    (19, "LONDON", "MI6: Russia 1.6m casualties, 600,000+ dead [CLAIM]", "GOV.UK"),
    (20, "HORMUZ", "F-16 probe: Iran retracts claim; US eyes friendly fire.", "Reuters"),
    (21, "VANDENBERG", "SpaceX launches NROL-132, 21:00 UTC.", "SpaceX"),
    (22, "SOUTH CHINA SEA", "China water-cannons Philippine vessel.", "Reuters"),
    (23, "DR CONGO", "Ebola deaths reach 6,209 (WHO, data to 2 Dec).", "WHO"),
    (24, "BANGLADESH", "KNF releases video of 3 hostages, sets terms.", "TBS News"),
    (25, "MIYAZAKI", "Bird flu in Kyushu; ~53,000 chickens culled.", "Xinhua"),
    (26, "WAIRARAPA", "Recount confirms Labour win; margin 81 to 71.", "Reuters"),
    (27, "BRASILIA", "Bolsonaro leaves hospital; under house arrest.", "Reuters"),
    (28, "LONDON", "England reach Women's WC; Iceland qualify 1st time.", "Reuters"),
    (29, "MANCHESTER", "Man Utd 3-1 Coventry; fans block bus 3 hours.", "Reuters"),
    (30, "BIRMINGHAM", "Villa fight back from 3-0 to draw 3-3, Mbaye 95'", "Reuters"),
    (31, "SAN ANTONIO", "ICE victim named: Jose Marcos Izaguirre, 48.", "AP"),
    (32, "LONDON", "Brentford 1-1 Man City, Thiago 88' cancels pen.", "Reuters"),
    (33, "BARCELONA", "Barcelona 4-1 Celta: Raphinha's 100th goal.", "Reuters"),
    (34, "BOURNEMOUTH", "Hull 2-0; hosts' 12-game unbeaten run over.", "Reuters"),
    (35, "LEEDS", "Calvert-Lewin 4', 90+ seals 2-1 win over Ipswich.", "Reuters"),
    (36, "VENEZUELA", "Stones thrown at Machado convoy; no injuries.", "Reuters"),
    (37, "GAZA", "150,000 aid tents held outside Gaza awaiting clearance.", "UN"),
    (38, "KYIV", "Rolling power cuts across Ukraine from Sunday.", "Reuters"),
    (39, "OIL", "Brent $91.63 a barrel, down from $102+.", "Reuters"),
    (40, "DOHA", "Lavrov speaks hours after MI6 chief's warning.", "Reuters"),
    (41, "DOHA", "Guterres proposes US-Iran ceasefire over Hormuz freedom.", "AP"),
    (42, "GAZA", "Ceasefire 'barely holding'; 1,500+ dead since start.", "Mladenov"),
    (43, "INDIA", "SpiceJet grounds flights 5-10 Dec; schedule 66 to 20.", "DGCA"),
]

# Stat fields: number, label, card number it points to. Order follows the
# card order (R2A's strip ran 1961 last although it was card 3).
STATS = [
    ("12", "KILLED IN UKRAINE STRIKES", 1),
    ("1,146,474", "GAMBIA REGISTERED VOTERS", 2),
    ("1961", "LAST US MILITARY EXECUTION", 3),
    ("1,251", "EVACUATED, REKO DIQ", 4),
    ("4,000+", "HIT IN GAZA STORM", 9),
    ("$40,833", "BTC SAT LOW, 13:09 UTC", 11),
    ("6,750", "DELEGATES, DOHA FORUM", 12),
]

TIMELINE = [
    ("01:45", "Kyiv strikes begin"),
    ("03:59", "Tianwen-2 samples asteroid"),
    ("04:56", "Tanker hit off Fujairah"),
    ("08:00", "Gambia polls open"),
    ("10:45", "Greece tax portal offline"),
    ("13:09", "BTC $40,833 low"),
    ("19:17", "Fort Hood execution"),
    ("21:00", "SpaceX NROL-132 launch"),
]

DATECHECK = [
    ("F-16 crash", "4 Dec"), ("Fujian tunnel fire", "4 Dec"),
    ("Sarov blast", "3 Dec"), ("Putin-Modi deals", "4 Dec"),
    ("Papua unrest", "4 Dec"), ("Bolton sentenced", "4 Dec"),
    ("Yoon sentence cut", "4 Dec"), ("US payrolls -6,000", "4 Dec"),
    ("Cuba leaflets", "4 Dec"), ("Kherson heat plant", "3-4 Dec"),
    ("Stavropol blast", "26 Nov"), ("Chess Game 10", "rest day"),
    ("India-US trade 'final'", "unverified"),
]

# Two explicit lines: line 1 = sources, line 2 = the dating sentence.
# (R2A wrapped one long footer and orphaned "2026." alone on line 2.)
FOOTER_LINES = [
    ("Sources: Reuters - AP - CNN - US Army - FIA - QNA - GOV.UK - WHO - UKMTO - DGCA - "
     "TradingView - BBC - AFP - CNSA - Xinhua. Artwork drawn for this page; no photographs."),
    "All stories dated Saturday 5 December 2026 (UTC) unless noted.",
]

# --- world map: solid bright continents (lon/lat polygons, equirectangular) --
MAP_X, MAP_Y, MAP_W, MAP_H = 16, 690, 372, 226
PIN_R = 6.5
MIN_PIN_DIST = 17.0
# R3 guard: a pin may sit at most this far from its true anchor, except the
# four Gulf pins, whose anchors are ~5px apart (geometrically impossible to
# satisfy both constraints there — they get thicker leaders + the legend).
MAX_ANCHOR_DIST = 10.5
MAX_ANCHOR_DIST_GULF = 20.0
GULF_PINS = {6, 7, 12, 13}

CONTINENTS = [
    # North America
    [(-168, 66), (-150, 70), (-135, 69), (-125, 71), (-115, 73), (-100, 73), (-90, 74),
     (-82, 73), (-76, 68), (-70, 62), (-65, 60), (-58, 55), (-55, 52), (-60, 47),
     (-65, 44), (-70, 42), (-74, 39), (-76, 35), (-80, 32), (-81, 26), (-84, 30),
     (-89, 29), (-91, 19), (-95, 17), (-100, 16), (-105, 20), (-110, 23), (-114, 28),
     (-120, 34), (-124, 40), (-124, 48), (-130, 55), (-140, 60), (-150, 61),
     (-158, 58), (-165, 60)],
    # Greenland
    [(-58, 64), (-52, 60), (-44, 60), (-40, 64), (-32, 68), (-25, 70), (-30, 74),
     (-40, 76), (-52, 76), (-58, 72)],
    # South America
    [(-79, 9), (-77, 8), (-75, 11), (-72, 12), (-64, 11), (-60, 8), (-54, 6),
     (-51, 4), (-50, 0), (-48, -4), (-41, -8), (-37, -11), (-39, -17), (-41, -23),
     (-48, -27), (-53, -33), (-58, -38), (-62, -41), (-66, -45), (-68, -50),
     (-70, -54), (-73, -50), (-73, -44), (-73, -37), (-72, -30), (-71, -22),
     (-75, -15), (-78, -10), (-81, -6), (-81, -1), (-80, 4)],
    # Africa
    [(-17, 15), (-16, 21), (-15, 27), (-10, 31), (-6, 34), (-2, 35), (3, 37),
     (10, 37), (15, 35), (20, 32), (25, 32), (30, 31), (34, 28), (37, 22),
     (39, 18), (43, 12), (48, 11), (51, 11), (48, 5), (44, 0), (41, -4),
     (40, -10), (38, -16), (35, -22), (33, -27), (29, -32), (25, -34), (20, -35),
     (17, -32), (15, -27), (13, -22), (12, -17), (13, -12), (12, -6), (9, 0),
     (8, 4), (4, 6), (-3, 5), (-8, 5), (-13, 8), (-17, 12)],
    # Europe
    [(-10, 36), (-9, 38), (-9, 43), (-4, 44), (-2, 44), (-2, 47), (-5, 48),
     (-2, 50), (0, 51), (2, 53), (5, 53), (7, 55), (8, 57), (10, 59), (7, 60),
     (5, 60), (6, 62), (11, 64), (14, 66), (18, 69), (22, 70), (27, 71),
     (31, 70), (35, 69), (40, 68), (44, 67), (48, 65), (50, 62), (48, 58),
     (45, 55), (42, 52), (40, 48), (38, 46), (33, 45), (30, 46), (28, 44),
     (26, 42), (23, 40), (22, 38), (20, 40), (18, 42), (15, 44), (12, 44),
     (8, 44), (5, 43), (3, 43), (0, 40), (-2, 37), (-5, 36), (-9, 37)],
    # Asia
    [(28, 36), (30, 38), (33, 40), (36, 42), (40, 43), (44, 44), (48, 46),
     (52, 48), (55, 51), (58, 54), (60, 57), (63, 60), (66, 63), (68, 66),
     (70, 69), (73, 72), (76, 73), (80, 73), (85, 74), (90, 75), (95, 76),
     (100, 76), (105, 75), (110, 74), (115, 73), (120, 73), (125, 72),
     (130, 71), (135, 71), (140, 72), (145, 72), (150, 70), (155, 69),
     (160, 69), (165, 68), (170, 67), (175, 66), (178, 65), (178, 62),
     (172, 62), (168, 60), (162, 60), (158, 56), (155, 59), (150, 59),
     (145, 55), (142, 52), (140, 48), (138, 45), (135, 43), (132, 42),
     (129, 40), (127, 39), (124, 38), (122, 38), (120, 34), (118, 30),
     (115, 27), (112, 23), (110, 20), (108, 17), (106, 12), (104, 9),
     (102, 8), (100, 10), (98, 12), (96, 15), (94, 18), (92, 21), (90, 22),
     (88, 22), (86, 20), (84, 19), (82, 17), (80, 14), (80, 9), (77, 8),
     (75, 11), (73, 16), (71, 20), (69, 22), (67, 24), (65, 25), (62, 25),
     (59, 26), (57, 27), (54, 28), (51, 29), (49, 30), (46, 30), (44, 31),
     (41, 32), (38, 34), (36, 36), (33, 36)],
    # Indonesia / New Guinea (schematic)
    [(95, 5), (98, 3), (100, 0), (103, -2), (106, -4), (110, -6), (114, -8),
     (118, -9), (122, -9), (126, -8), (130, -6), (132, -4), (134, -3), (136, -2),
     (138, -4), (140, -6), (141, -8), (138, -8), (134, -7), (130, -8),
     (126, -9), (122, -10), (118, -10), (114, -9), (110, -7), (106, -5),
     (102, -3), (98, 0), (95, 3)],
    # Japan
    [(130, 31), (132, 33), (134, 34), (136, 35), (138, 36), (140, 38), (141, 40),
     (142, 42), (143, 44), (144, 44), (142, 45), (140, 43), (139, 40), (137, 37),
     (135, 35), (133, 34), (131, 32)],
    # Britain
    [(-5, 50), (-4, 52), (-3, 54), (-5, 56), (-4, 58), (-2, 58), (-1, 56),
     (0, 54), (1, 52), (0, 50), (-2, 50), (-4, 50)],
    # Australia
    [(113, -22), (114, -26), (115, -32), (116, -35), (120, -34), (124, -33),
     (129, -32), (132, -32), (135, -35), (138, -35), (140, -38), (144, -38),
     (147, -39), (150, -37), (152, -34), (153, -30), (153, -26), (151, -23),
     (149, -20), (146, -19), (143, -15), (142, -11), (141, -13), (138, -15),
     (136, -12), (134, -12), (132, -12), (130, -13), (128, -14), (126, -14),
     (124, -16), (122, -17), (120, -19), (117, -20), (114, -21)],
    # New Zealand
    [(167, -45), (170, -42), (172, -41), (174, -39), (176, -38), (178, -37),
     (176, -40), (174, -42), (172, -44), (170, -46)],
]

# Pin anchors: card number -> (lon, lat). 5 = Beijing (CNSA announced the
# Tianwen-2 sampling; the asteroid itself has no ground location).
# 10 = Nauru island; 11 = New York (markets, as in R2A).
PIN_LONLAT = {
    1: (30.5, 50.5), 2: (-16.6, 13.5), 3: (-97.8, 31.1), 4: (62.3, 28.9),
    5: (116.4, 39.9), 6: (46.7, 24.6), 7: (56.3, 25.1), 8: (12.5, 41.9),
    9: (34.5, 31.5), 10: (166.9, -0.5), 11: (-74.0, 40.7), 12: (51.5, 25.3),
    13: (54.4, 24.5),
}

# Label offsets (dx, dy) from the final pin centre, in map-local px.
# The four Gulf pins (6, 7, 12, 13) share one legend line under the map.
PIN_LABELS = {
    1: ("KYIV", 10, -3), 2: ("BANJUL", 10, -3), 3: ("TEXAS", 10, -3),
    4: ("REKO DIQ", 10, -14), 5: ("BEIJING", 10, -3),
    8: ("ROME", 10, -3), 9: ("GAZA", -32, -3),
    10: ("NAURU", -40, -3), 11: ("NEW YORK", 10, -13),
}
GULF_LEGEND = "GULF: 6 RIYADH - 7 FUJAIRAH - 12 DOHA - 13 ABU DHABI"


def project(lon, lat):
    x = (lon + 180.0) / 360.0 * MAP_W
    y = (78.0 - lat) / 136.0 * MAP_H
    return x, y


def resolve_pins():
    """Anchor pins at their true projected spots, then push overlapping pins
    apart (deterministic repulsion) so every pair of centres is >= 17px,
    then pull each pin back toward its anchor as far as the spacing allows
    (R3: the old build had no anchor guard — pin 7 sat 17.6px away, in the
    Arabian Sea). Returns {n: (pin_x, pin_y, anchor_x, anchor_y)}."""
    pos = {}
    for n, (lon, lat) in PIN_LONLAT.items():
        pos[n] = list(project(lon, lat))

    def clamp_all():
        for n in pos:
            pos[n][0] = min(max(pos[n][0], 12), MAP_W - 12)
            pos[n][1] = min(max(pos[n][1], 12), MAP_H - 12)

    def repulse():
        for _ in range(200):
            moved = False
            keys = sorted(pos)
            for i in range(len(keys)):
                for j in range(i + 1, len(keys)):
                    a, b = keys[i], keys[j]
                    dx = pos[b][0] - pos[a][0]
                    dy = pos[b][1] - pos[a][1]
                    d = math.hypot(dx, dy)
                    if d < MIN_PIN_DIST and d > 0.001:
                        push = (MIN_PIN_DIST - d) / 2.0 + 0.25
                        ux, uy = dx / d, dy / d
                        pos[a][0] -= ux * push
                        pos[a][1] -= uy * push
                        pos[b][0] += ux * push
                        pos[b][1] += uy * push
                        moved = True
            clamp_all()
            if not moved:
                break

    repulse()
    # Pull-back pass: move each pin toward its anchor in small steps while
    # keeping every pairwise distance >= MIN_PIN_DIST - 2 (14px is still
    # readable: the number sits inside a white-outlined pin).
    for _ in range(60):
        improved = False
        for n in sorted(pos):
            ax, ay = project(*PIN_LONLAT[n])
            dx, dy = ax - pos[n][0], ay - pos[n][1]
            d = math.hypot(dx, dy)
            if d <= 0.5:
                continue
            step = min(1.0, d)
            nx, ny = pos[n][0] + dx / d * step, pos[n][1] + dy / d * step
            ok = True
            for m in pos:
                if m == n:
                    continue
                if math.hypot(nx - pos[m][0], ny - pos[m][1]) < MIN_PIN_DIST - 2:
                    ok = False
                    break
            if ok and 12 <= nx <= MAP_W - 12 and 12 <= ny <= MAP_H - 12:
                pos[n][0], pos[n][1] = nx, ny
                improved = True
        if not improved:
            break
    out = {}
    for n in pos:
        ax, ay = project(*PIN_LONLAT[n])
        out[n] = (pos[n][0], pos[n][1], ax, ay)
    return out


def pin_distances(pins):
    ds = []
    keys = sorted(pins)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            ds.append((math.hypot(pins[a][0] - pins[b][0], pins[a][1] - pins[b][1]), a, b))
    return sorted(ds)

# --- drawing -----------------------------------------------------------------
CHIP_COLORS = {"CONFIRMED": GREEN, "OFFICIAL": CHIP_BLUE, "REPORTED": AMBER}


def draw_badge(d, x, y, text, fnt):
    w = int(text_w(d, text, fnt)) + 12
    d.rounded_rectangle([x, y, x + w, y + 16], radius=3, fill=CRIMSON)
    d.text((x + 6, y + 3), text, font=fnt, fill=WHITE)
    return w


def draw_num_chip(d, cx, cy, n, r=11):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CRIMSON, outline=WHITE, width=2)
    fnt = font(F_SANSB, 11)
    s = str(n)
    d.text((cx - text_w(d, s, fnt) / 2, cy - 8), s, font=fnt, fill=WHITE)


def draw_status_chip(d, x, y, tag, source, max_w, what):
    """Coloured status chip (TOP1 craft) + grey source text after it.
    Returns the right edge; fails loudly if tag + source do not fit."""
    tf = font(F_SANSB, 7)
    sf = font(F_SANS, 7)
    chip_w = int(text_w(d, tag, tf)) + 10
    src_w = text_w(d, source, sf)
    if chip_w + 4 + src_w > max_w:
        raise SystemExit("TAG+SOURCE TOO WIDE %s: chip %.0f + src %.0f > %.0f"
                         % (what, chip_w, src_w, max_w))
    color = CHIP_COLORS.get(tag, GREY)
    d.rounded_rectangle([x, y, x + chip_w, y + 12], radius=3, fill=color)
    d.text((x + 5, y + 2.5), tag, font=tf, fill=WHITE)
    d.text((x + chip_w + 4, y + 2.5), source, font=sf, fill=GREY)
    return x + chip_w + 4 + src_w


def draw_card(img, d, card, x, y, w, h, lead=False):
    art_h = 80 if (lead and w > 400) else (72 if lead else 56)
    d.rectangle([x, y, x + w, y + h], fill=CARD_BG, outline=CARD_LINE, width=1)
    art = load_scene(card["scene"], w - 2, art_h, card["fy"],
                     card.get("brighten", 1.0))
    img.paste(art, (x + 1, y + 1))
    lum = mean_luminance(art)
    wf = warm_fraction(art)
    print("  art #%d %-10s luminance %.0f warm %.3f" % (card["n"], card["scene"], lum, wf))
    floor = MIN_LUMINANCE_PER_SCENE.get(card["scene"], MIN_LUMINANCE)
    if lum < floor:
        raise SystemExit("ART TOO DARK #%d %s: luminance %.0f < %d"
                         % (card["n"], card["scene"], lum, floor))
    if card["scene"] == "riyadh" and wf < MIN_WARM_FRACTION_RIYADH:
        raise SystemExit("RIYADH EXPLOSION NOT IN FRAME: warm fraction %.3f < %.2f"
                         % (wf, MIN_WARM_FRACTION_RIYADH))
    if os.environ.get("NI32_SAVE_CROPS") == "1":
        os.makedirs(CROPS, exist_ok=True)
        art.save(os.path.join(CROPS, "card-%02d-%s.png" % (card["n"], card["scene"])))
    draw_num_chip(d, x + 14, y + 14, card["n"])
    bf = font(F_SANSB, 8)
    bw = int(text_w(d, card["badge"], bf)) + 12
    draw_badge(d, x + w - bw - 5, y + 5, card["badge"], bf)
    tx = x + 8
    tw = w - 16
    ty = y + art_h + 6
    # kicker: category line above the headline (TOP1 craft)
    kf = font(F_SANSB, 7.5)
    kicker = card["kicker"]
    if text_w(d, kicker, kf) > tw:
        raise SystemExit("KICKER TOO WIDE #%d: %r" % (card["n"], kicker))
    d.text((tx, ty), kicker, font=kf, fill=CRIMSON)
    ty += 11
    # headline in serif display type (TOP1 craft), not sans
    hl_size = 15 if lead else 12
    hl = fit_lines(d, card["headline"], font(F_SERIF, hl_size), tw, 2,
                   "headline #%d" % card["n"])
    ty = draw_lines(d, hl, tx, ty + 1, font(F_SERIF, hl_size), INK, hl_size + 3)
    # body: 2 lines by design (whitespace, TOP1 craft); 3 lines only when
    # the headline took 1 line (card 4) or on the wide lead (card 1)
    body_size = 9 if lead else 8
    max_body = 3 if (lead and w > 400) or len(hl) == 1 else 2
    body = fit_lines(d, card["body"], font(F_SANS, body_size), tw, max_body,
                     "body #%d" % card["n"])
    ty = draw_lines(d, body, tx, ty + 2, font(F_SANS, body_size), INK, body_size + 3)
    if ty > y + h - 15:
        raise SystemExit("CARD #%d CONTENT OVERFLOW: body ends %d > %d"
                         % (card["n"], ty, y + h - 15))
    if card.get("why"):
        wy = ty + 3
        why_text = "WHY IT MATTERS: " + card["why"]
        wl = fit_lines(d, why_text, font(F_SANS, 8.5), tw - 12, 2, "why #%d" % card["n"])
        box_h = len(wl) * 11 + 8
        if wy + box_h > y + h - 15:
            raise SystemExit("CARD #%d WHY OVERFLOW: box ends %d > %d"
                             % (card["n"], wy + box_h, y + h - 15))
        d.rectangle([tx, wy, x + w - 8, wy + box_h], fill=WHY_BG,
                    outline=GOLD, width=1)
        draw_lines(d, wl, tx + 6, wy + 4, font(F_SANS, 8.5), WHY_INK, 11)
    draw_status_chip(d, tx, y + h - 14, card["tag"], card["source"], tw,
                     "card #%d" % card["n"])
    check_margin(tx, y, x + w - 8, y + h - 2, "card #%d" % card["n"])


def draw_masthead(d):
    d.rectangle([10, 8, 1014, 86], fill=NAVY)
    # Brand line (smaller than R2A) so the DATE can be the hero (TOP1 craft).
    name = "THE SATURDAY GLOBE"
    f1 = font(F_SERIF, 28)
    d.text(((1024 - text_w(d, name, f1)) / 2, 12), name, font=f1, fill=WHITE)
    date = "SATURDAY 5 DECEMBER 2026"
    f2 = font(F_SERIF, 16)
    d.text(((1024 - text_w(d, date, f2)) / 2, 46), date, font=f2, fill=GOLD)
    sub = "43 DATED STORIES  \u00b7  13 DRAWN SCENES  \u00b7  WORLD MAP  \u00b7  DATE CHECK"
    f3 = font(F_SANSB, 9.5)
    d.text(((1024 - text_w(d, sub, f3)) / 2, 69), sub, font=f3, fill=GOLD)
    d.rectangle([10, 88, 1014, 91], fill=GOLD)


def draw_stats(d):
    y0, y1 = 96, 142
    bw, gap = 140, 2
    for i, (num, label, card_n) in enumerate(STATS):
        x0 = 16 + i * (bw + gap)
        d.rectangle([x0, y0, x0 + bw, y1], fill=CARD_BG, outline=CARD_LINE, width=1)
        nf = font(F_SANSB, 16)
        col = CRIMSON if num.startswith("$") else NAVY
        num_w = text_w(d, num, nf)
        num_x = x0 + (bw - num_w) / 2
        d.text((num_x, y0 + 5), num, font=nf, fill=col)
        # superscript card number: the stat is navigation to its card
        sf = font(F_SANSB, 9)
        d.text((num_x + num_w + 1, y0 + 3), str(card_n), font=sf, fill=CRIMSON)
        lf = font(F_SANSB, 7.5)
        lines = fit_lines(d, label, lf, bw - 8, 2, "stat %r" % label)
        draw_lines(d, lines, x0, y0 + 25, lf, GREY, 10, align="center", box_w=bw)


def draw_timeline(d):
    y0, y1 = 148, 180
    d.text((16, y0 + 2), "SATURDAY IN UTC", font=font(F_SANSB, 8), fill=NAVY)
    x0, x1 = 130, 1008
    mid = (y0 + y1) // 2 + 4
    d.line([(x0, mid), (x1, mid)], fill=CARD_LINE, width=2)
    step = (x1 - x0) / len(TIMELINE)
    for i, (t, label) in enumerate(TIMELINE):
        cx = x0 + step * (i + 0.5)
        tf = font(F_SANSB, 9.5)
        d.text((cx - text_w(d, t, tf) / 2, y0 + 1), t, font=tf, fill=CRIMSON)
        d.ellipse([cx - 4, mid - 4, cx + 4, mid + 4], fill=CRIMSON, outline=WHITE, width=1)
        lf = font(F_SANS, 7.5)
        lines = fit_lines(d, label, lf, step - 8, 2, "timeline %r" % label)
        draw_lines(d, lines, cx - (step - 8) / 2, mid + 7, lf, INK, 9.5,
                   align="center", box_w=step - 8)


def draw_map(d):
    d.rectangle([MAP_X, MAP_Y, MAP_X + MAP_W, MAP_Y + MAP_H], fill=OCEAN,
                outline=CARD_LINE, width=1)
    for poly in CONTINENTS:
        pts = [(MAP_X + project(lon, lat)[0], MAP_Y + project(lon, lat)[1])
               for lon, lat in poly]
        d.polygon(pts, fill=LAND, outline=LAND_LINE)
    d.text((MAP_X + 8, MAP_Y + 5), "WHERE IT HAPPENED",
           font=font(F_SANSB, 8), fill=NAVY)
    legend = GULF_LEGEND + "  |  Pins 1-13 = cards"
    lf2 = font(F_SANSB, 7)
    if text_w(d, legend, lf2) > MAP_W - 16:
        raise SystemExit("MAP LEGEND TOO WIDE: %.1fpx" % text_w(d, legend, lf2))
    d.text((MAP_X + 8, MAP_Y + MAP_H - 14), legend, font=lf2, fill=NAVY)
    pins = resolve_pins()
    ds = pin_distances(pins)
    print("  min pin distance: %.1f px (pins %d-%d)" % (ds[0][0], ds[0][1], ds[0][2]))
    if ds[0][0] < 14.5:
        raise SystemExit("PIN OVERLAP: %.1f px between %d and %d" % ds[0])
    for n in sorted(pins):
        px, py, ax, ay = pins[n]
        dist = math.hypot(px - ax, py - ay)
        limit = MAX_ANCHOR_DIST_GULF if n in GULF_PINS else MAX_ANCHOR_DIST
        print("  pin %2d anchor distance: %.1f px (limit %.1f)" % (n, dist, limit))
        if dist > limit:
            raise SystemExit("PIN %d TOO FAR FROM ANCHOR: %.1f px > %.1f"
                             % (n, dist, limit))
    lf = font(F_SANSB, 7.5)
    label_boxes = []
    for n in sorted(pins):
        px, py, ax, ay = pins[n]
        gx, gy = int(round(MAP_X + px)), int(round(MAP_Y + py))
        gax, gay = int(round(MAP_X + ax)), int(round(MAP_Y + ay))
        if math.hypot(gx - gax, gy - gay) > 2:
            # thicker leader + bigger anchor dot (R3): 1px leaders vanished
            # at <=512px in R2A, so pins 6/7/12 read as misplaced.
            d.line([(gx, gy), (gax, gay)], fill=GREY, width=2)
            d.ellipse([gax - 3, gay - 3, gax + 3, gay + 3], fill=CRIMSON)
        r = int(PIN_R)
        d.ellipse([gx - r, gy - r, gx + r, gy + r],
                  fill=CRIMSON, outline=WHITE, width=2)
        s = str(n)
        nf = font(F_SANSB, 7.5)
        d.text((gx - text_w(d, s, nf) / 2, gy - 5.5), s, font=nf, fill=WHITE)
        if n not in PIN_LABELS:  # Gulf pins: named in the legend line
            continue
        text, dx, dy = PIN_LABELS[n]
        lx, ly = gx + dx, gy + dy
        tw = text_w(d, text, lf)
        # white halo for legibility over land
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            d.text((lx + ox, ly + oy), text, font=lf, fill=WHITE)
        d.text((lx, ly), text, font=lf, fill=NAVY)
        label_boxes.append((n, lx, ly, lx + tw, ly + 10))
    # verify: no label box may cover a different pin's circle,
    # and no two label boxes may overlap each other
    for n, x0, y0, x1, y1 in label_boxes:
        for m in pins:
            if m == n:
                continue
            px, py, _, _ = pins[m]
            gx, gy = MAP_X + px, MAP_Y + py
            if x0 - 2 < gx < x1 + 2 and y0 - 2 < gy < y1 + 2:
                raise SystemExit("LABEL %d covers pin %d" % (n, m))
    for i in range(len(label_boxes)):
        for j in range(i + 1, len(label_boxes)):
            n1, a0, b0, a1, b1 = label_boxes[i]
            n2, c0, d0, c1, d1 = label_boxes[j]
            if a0 < c1 and c0 < a1 and b0 < d1 and d0 < b1:
                raise SystemExit("LABELS OVERLAP: %d and %d" % (n1, n2))
    print("  pin labels: %d placed, none covers another pin or label"
          % len(label_boxes))
    return pins


def draw_also(d):
    x0, y0, w, h = 396, 692, 612, 226
    d.rectangle([x0, y0, x0 + w, y0 + h], fill=CARD_BG, outline=CARD_LINE, width=1)
    d.text((x0 + 8, y0 + 5), "ALSO TODAY - 30 BRIEFS",
           font=font(F_SANSB, 9), fill=NAVY)
    cols = [(x0 + 8, BRIEFS[:15]), (x0 + 308, BRIEFS[15:])]
    col_w = 296
    nf = font(F_SANSB, 7.5)
    pf = font(F_SANSB, 7.5)
    tf = font(F_SANS, 7.5)
    sf = font(F_SANS, 7)
    worst = 0.0
    for cx, items in cols:
        for i, (n, place, text, src) in enumerate(items):
            y = y0 + 22 + i * 13.5
            num_s = "%d " % n
            pl_s = "%s - " % place
            src_s = " (%s)" % src
            d.text((cx, y), num_s, font=nf, fill=CRIMSON)
            px = cx + text_w(d, num_s, nf)
            d.text((px, y), pl_s, font=pf, fill=NAVY)
            px += text_w(d, pl_s, pf)
            d.text((px, y), text, font=tf, fill=INK)
            px += text_w(d, text, tf)
            d.text((px, y), src_s, font=sf, fill=GREY)
            tot = (text_w(d, num_s, nf) + text_w(d, pl_s, pf)
                   + text_w(d, text, tf) + text_w(d, src_s, sf))
            worst = max(worst, tot)
            if tot > col_w - 2:
                raise SystemExit("BRIEF OVERFLOW #%d: %.1fpx > %d: %r"
                                 % (n, tot, col_w - 2, text))
    print("  widest brief line: %.1f px (limit %d)" % (worst, col_w - 2))


def draw_datecheck(d):
    y0, y1 = 924, 970
    d.rectangle([16, y0, 1008, y1], fill=PAPER_DK, outline=CARD_LINE, width=1)
    # Header doubles as the date-guarantee box (TOP1 craft): the claim is
    # stated where the exclusions are listed, not only in the footer.
    d.text((24, y0 + 4), "LEFT OUT ON PURPOSE - DATE CHECK",
           font=font(F_SANSB, 8.5), fill=MAROON)
    guar = "EVERY STORY ABOVE HAPPENED OR WAS FIRST REPORTED SAT 5 DEC 2026 (UTC)"
    gf = font(F_SANSB, 8)
    d.text((1008 - text_w(d, guar, gf) - 8, y0 + 4), guar, font=gf, fill=NAVY)
    rows = [DATECHECK[:7], DATECHECK[7:]]
    nf = font(F_SANS, 8)
    df = font(F_SANSB, 8)
    for r, items in enumerate(rows):
        y = y0 + 20 + r * 13
        widths = []
        for name, date in items:
            widths.append(text_w(d, name + "  ", nf) + text_w(d, date, df))
        total = sum(widths)
        gap = (992 - 16 - total) / (len(items) - 1)
        if gap < 8:
            raise SystemExit("DATE-CHECK ROW %d too wide: gap %.1f" % (r, gap))
        x = 24
        for (name, date), wd in zip(items, widths):
            d.text((x, y), name + "  ", font=nf, fill=INK)
            d.text((x + text_w(d, name + "  ", nf), y), date, font=df, fill=CRIMSON)
            x += wd + gap


def draw_footer(d):
    ff = font(F_SANS, 8)
    for i, line in enumerate(FOOTER_LINES):
        if text_w(d, line, ff) > 992:
            raise SystemExit("FOOTER LINE %d TOO WIDE: %.1fpx" % (i, text_w(d, line, ff)))
        d.text(((1024 - text_w(d, line, ff)) / 2, 978 + i * 11), line, font=ff, fill=GREY)


def build():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    draw_masthead(d)
    draw_stats(d)
    draw_timeline(d)
    # row 1: lead + 2
    draw_card(img, d, CARDS[0], 16, 186, 470, 200, lead=True)
    draw_card(img, d, CARDS[1], 494, 186, 253, 200, lead=True)
    draw_card(img, d, CARDS[2], 755, 186, 253, 200, lead=True)
    # row 2: cards 4-8
    for i, card in enumerate(CARDS[3:8]):
        draw_card(img, d, card, 16 + i * 200, 392, 192, 144)
    # row 3: cards 9-13
    for i, card in enumerate(CARDS[8:13]):
        draw_card(img, d, card, 16 + i * 200, 542, 192, 144)
    draw_map(d)
    draw_also(d)
    draw_datecheck(d)
    draw_footer(d)
    img.save(OUT, optimize=True)
    size = os.path.getsize(OUT)
    print("saved %s  %d bytes" % (OUT, size))
    if size > 1048576:
        raise SystemExit("FILE TOO BIG: %d bytes > 1 MiB" % size)
    print("stories: %d cards + %d briefs = %d"
          % (len(CARDS), len(BRIEFS), len(CARDS) + len(BRIEFS)))
    return OUT


if __name__ == "__main__":
    build()
