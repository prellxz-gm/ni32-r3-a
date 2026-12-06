#!/usr/bin/env python3
"""Draw the Aston Villa 3-3 Crystal Palace scene FOR THE SLOT RATIO (3.39:1).

Fallback asset for ni32-r3-a: the R2 Villa scene was drawn for a 3:2 canvas
and then band-cropped to a 190x56 slot, which left ~15px headless figures
(audit-r2a-r3.md section (a)). This script draws directly on a 570x168
canvas (exactly 3.39:1), so nothing is cropped: 3 LARGE figures (~40px
tall at slot scale x3, heads ~10px) plus a big "3-3" scoreboard that stays
readable at 256px thumbnail size.

Deterministic, stdlib + PIL only, no network, no randomness.
Usage: python3 tools/draw_villa_scene.py  -> writes
  crops/villa-r3-preview.webp  (preview only; NOT wired into build_entry.py)
To use it as card 8 instead of the Errol Musk scene: copy the preview to
  assets/media-generation-scene-villa-0-r3.webp, set CARDS[7]["scene"] =
  "villa" and CARDS[7]["fy"] = 0.5, rebuild, and re-verify the crop.
"""
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "crops", "villa-r3-preview.webp")

W, H = 570, 168
SKY_TOP = (16, 24, 64)
SKY_BOT = (64, 96, 140)
STANDS = (38, 44, 66)
PITCH_A = (34, 139, 54)
PITCH_B = (46, 158, 66)
WHITE = (255, 255, 255)
CLARET = (149, 0, 56)
SKYBLUE = (149, 198, 225)
PALACE_RED = (200, 30, 40)
PALACE_BLUE = (30, 60, 160)
SKIN = (222, 184, 150)
DARK = (12, 12, 16)
GOLD = (201, 162, 39)

F_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def figure(d, cx, base_y, h, shirt, sleeve, shorts, skin=SKIN, pose="run"):
    """One big block figure: head ~10px at slot scale (30px here), body, legs."""
    head_r = 15
    head_cy = base_y - h + head_r
    # legs
    leg_w = 9
    if pose == "run":
        d.polygon([(cx - 12, base_y), (cx - 4, base_y), (cx - 2, base_y - h // 2),
                   (cx - 10, base_y - h // 2)], fill=DARK)
        d.polygon([(cx + 4, base_y), (cx + 12, base_y), (cx + 10, base_y - h // 2),
                   (cx + 2, base_y - h // 2)], fill=DARK)
    else:  # arms-up celebration
        d.rectangle([cx - 11, base_y - h // 2, cx - 2, base_y], fill=DARK)
        d.rectangle([cx + 2, base_y - h // 2, cx + 11, base_y], fill=DARK)
    # torso (shirt) + sleeves
    d.rectangle([cx - 17, base_y - h + 2 * head_r - 6, cx + 17,
                 base_y - h // 2 + 4], fill=shirt)
    d.rectangle([cx - 26, base_y - h + 2 * head_r - 2, cx - 17,
                 base_y - h // 2], fill=sleeve)
    d.rectangle([cx + 17, base_y - h + 2 * head_r - 2, cx + 26,
                 base_y - h // 2], fill=sleeve)
    if pose == "celebrate":
        # arms raised above the head
        d.rectangle([cx - 26, base_y - h - 8, cx - 17, base_y - h + 2 * head_r],
                    fill=sleeve)
        d.rectangle([cx + 17, base_y - h - 8, cx + 26, base_y - h + 2 * head_r],
                    fill=sleeve)
    # shorts
    d.rectangle([cx - 17, base_y - h // 2, cx + 17, base_y - h // 2 + 14],
                fill=shorts)
    # head
    d.ellipse([cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r],
              fill=skin, outline=(60, 40, 30), width=2)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img = Image.new("RGB", (W, H), SKY_TOP)
    d = ImageDraw.Draw(img)
    # evening sky gradient (bands, flat editorial style)
    for y in range(0, 34):
        t = y / 34.0
        col = tuple(int(SKY_TOP[i] + (SKY_BOT[i] - SKY_TOP[i]) * t)
                    for i in range(3))
        d.line([(0, y), (W, y)], fill=col)
    # floodlight glow, top corners only (thin, never the subject)
    d.ellipse([-40, -28, 90, 26], fill=(235, 240, 200))
    d.ellipse([W - 90, -28, W + 40, 26], fill=(235, 240, 200))
    # crowd strip: one thin 8px band of dots (no heads, no detail)
    d.rectangle([0, 34, W, 42], fill=STANDS)
    for x in range(6, W, 12):
        d.ellipse([x, 35, x + 5, 40],
                  fill=((200, 60, 60) if (x // 12) % 3 == 0 else
                        (230, 220, 180) if (x // 12) % 3 == 1 else (90, 130, 200)))
    # pitch with mowing stripes
    for i, x0 in enumerate(range(0, W, 95)):
        d.rectangle([x0, 42, min(x0 + 95, W), H],
                    fill=PITCH_A if i % 2 == 0 else PITCH_B)
    # pitch markings: touchline, halfway line, centre circle, penalty box
    d.line([(0, 46), (W, 46)], fill=WHITE, width=3)
    d.line([(W // 2, 42), (W // 2, H)], fill=WHITE, width=3)
    d.ellipse([W // 2 - 34, 96, W // 2 + 34, 164], outline=WHITE, width=3)
    d.rectangle([8, 92, 96, H], outline=WHITE, width=3)
    # scoreboard, top-right, big enough to read at 256px: "3-3"
    # (kept clear of all three figures: nearest figure ends at x=436)
    d.rounded_rectangle([448, 50, 562, 96], radius=6, fill=DARK,
                        outline=GOLD, width=3)
    f_score = ImageFont.truetype(F_BOLD, 34)
    d.text((464, 54), "3-3", font=f_score, fill=WHITE)
    f_sub = ImageFont.truetype(F_BOLD, 11)
    # ball near the celebrating Villa striker
    d.ellipse([298, 138, 316, 156], fill=WHITE, outline=DARK, width=2)
    # 3 LARGE figures only (audit: max 3, ~40px tall at slot scale x3 = 120px here)
    figure(d, 130, 160, 118, CLARET, SKYBLUE, WHITE, pose="celebrate")
    figure(d, 280, 158, 112, CLARET, SKYBLUE, WHITE, pose="run")
    figure(d, 410, 160, 112, PALACE_RED, PALACE_BLUE, DARK, pose="run")
    img.save(OUT, lossless=False, quality=90)
    print("wrote %s (%d bytes)" % (OUT, os.path.getsize(OUT)))


if __name__ == "__main__":
    main()
