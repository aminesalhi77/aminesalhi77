"""Generate the animated GIFs in assets/ with Pillow.

Outputs (all looping, GIF89a, palette-limited):
  assets/typing-demo.gif       typing animation with blinking caret
  assets/matrix-rain.gif       falling ASCII columns (seamless loop)
  assets/progress-bars.gif     language bars growing from 0 (data from assets/langs.svg)
  assets/contribution-snake.gif  snake moving through the calendar cells
                               (data from assets/contribution-snake.svg)

Run after scripts/generate_cards.py so the data-driven GIFs match the current SVGs.
Requires Pillow. Uses DejaVu Sans Mono when present, otherwise Pillow's default font.
"""
import os
import random
import re
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
MAX_BYTES = 3 * 1024 * 1024

# Locked palette.
BG = (13, 17, 23)        # #0D1117
PANEL = (22, 27, 34)     # #161B22
GRID = (33, 38, 45)      # #21262D
BORDER = (48, 54, 61)    # #30363D
MUTED = (139, 148, 158)  # #8B949E
TEXT = (230, 237, 243)   # #E6EDF3
CYAN = (34, 211, 238)    # #22D3EE
GREEN = (63, 185, 80)    # #3FB950
BLUE = (23, 147, 209)    # #1793D1
PURPLE = (168, 85, 247)  # #A855F7

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "C:\\Windows\\Fonts\\consola.ttf",
]


def load_font(size):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def mix(fg, bg, alpha):
    return tuple(int(round(bg[i] + (fg[i] - bg[i]) * alpha)) for i in range(3))


def quantize_sequence(frames, colors=128):
    """Build one shared palette from a few frames, then map every frame to it (no dithering)."""
    samples = [frames[0], frames[len(frames) // 2], frames[-1]]
    w = samples[0].width
    strip = Image.new("RGB", (w, sum(s.height for s in samples)))
    y = 0
    for s in samples:
        strip.paste(s, (0, y))
        y += s.height
    palette_img = strip.quantize(colors=colors, method=Image.Quantize.MEDIANCUT)
    return [f.quantize(palette=palette_img, dither=Image.Dither.NONE) for f in frames]


def save_gif(name, frames, durations):
    path = os.path.join(ASSETS, name)
    frames = quantize_sequence(frames)
    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        disposal=2,
    )
    size = os.path.getsize(path)
    if size > MAX_BYTES:
        raise SystemExit("%s is %d bytes, over the 3 MB limit" % (name, size))
    with Image.open(path) as im:
        n = getattr(im, "n_frames", 1)
        header = open(path, "rb").read(6)
    print("%s: %d bytes, %d frames, header %s" % (name, size, n, header.decode("ascii")))


# ---------------------------------------------------------------- typing-demo
TYPING_LINES = [
    ("CachyOS + KDE Plasma + fish + Konsole + Cursor", CYAN),
    ("Full-Stack & Desktop Developer", TEXT),
    ("Rust + Tauri | C++ + Qt6 | React + TypeScript", CYAN),
    ("Data & AI \u2014 PostgreSQL \u00b7 Python \u00b7 RAG", GREEN),
]


def typing_demo():
    W, H = 900, 200
    font = load_font(22)
    # Each state: (shown strings, caret line index, caret column, is_typing, hold)
    states = []
    shown = ["" for _ in TYPING_LINES]
    states.append((list(shown), 0, 0, True, False))
    for li, (text, _) in enumerate(TYPING_LINES):
        for ci in range(len(text)):
            shown[li] = text[: ci + 1]
            states.append((list(shown), li, ci + 1, True, False))
        if li < len(TYPING_LINES) - 1:
            for _ in range(3):  # short pause at the end of each line
                states.append((list(shown), li + 1, 0, False, False))
    for _ in range(12):  # hold the finished block
        states.append((list(shown), len(TYPING_LINES) - 1, len(TYPING_LINES[-1][0]), False, True))

    frames, durations = [], []
    line_h = 36
    top = 44
    for idx, (lines, cl, cc, typing, hold) in enumerate(states):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=8, fill=BG, outline=GRID)
        d.rectangle((0, 0, W, 30), fill=PANEL)
        for k, col in enumerate([(70, 70, 78), (70, 70, 78), GREEN]):
            d.ellipse((12 + k * 18, 9, 22 + k * 18, 19), fill=col)
        d.text((W // 2 - 80, 8), "amine@cachyos: ~/profile", font=load_font(13), fill=MUTED)
        for li, (text, colour) in enumerate(TYPING_LINES):
            y = top + li * line_h
            d.text((40, y), lines[li], font=font, fill=colour)
        blink_on = (idx // 6) % 2 == 0
        if blink_on:
            text = TYPING_LINES[cl][0][:cc]
            cx = 40 + (font.getlength(text) if text else 0)
            cy = top + cl * line_h
            d.rectangle((cx, cy + 2, cx + font.getlength("M"), cy + 26), fill=CYAN)
        frames.append(img)
        durations.append(2000 if hold and idx == len(states) - 1 else 65)
    save_gif("typing-demo.gif", frames, durations)


# --------------------------------------------------------------- matrix-rain
def matrix_rain():
    W, H = 900, 120
    cell = 16
    cols = W // cell
    rows = H // cell
    chars = "01ARCH23456789"
    font = load_font(14)
    frames_n = 60  # 60 frames at 80 ms = 4.8 s, loops seamlessly
    rnd = random.Random(7)
    columns = []
    for c in range(cols):
        length = rnd.randint(5, 12)
        offset = rnd.random()  # phase in [0, 1)
        colour = CYAN if rnd.random() < 0.6 else GREEN
        columns.append((length, offset, colour))
    period_rows = rows + 12  # wrap after the column has fully left the frame

    frames = []
    for f in range(frames_n):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        tick = (f // 6) % 10  # glyphs change every 6 frames, period divides the loop
        for c, (length, offset, colour) in enumerate(columns):
            head = (offset + f / frames_n) * period_rows  # in rows, periodic in frames
            for k in range(length):
                r = int(head) - k
                if r < 0 or r >= rows:
                    continue
                alpha = 1.0 - k / length
                if k == 0:
                    shade = colour
                else:
                    shade = mix(colour, BG, 0.25 + 0.6 * alpha)
                ch = chars[(c * 31 + r * 17 + tick * 7) % len(chars)]
                d.text((c * cell + 3, r * cell + 1), ch, font=font, fill=shade)
        frames.append(img)
    save_gif("matrix-rain.gif", frames, [80] * frames_n)


# ------------------------------------------------------------- progress-bars
def read_languages():
    path = os.path.join(ASSETS, "langs.svg")
    svg = open(path, encoding="utf-8").read()
    pairs = re.findall(r'<text[^>]*>([A-Za-z#+\s.]+)</text>\s*', svg)
    pct = re.findall(r'<text[^>]*>([0-9.]+%)</text>', svg)
    names = [p for p in pairs if p not in ("Top Languages", "non-fork repositories")]
    langs = list(zip(names, pct))
    if not langs:
        raise SystemExit("no language rows found in assets/langs.svg")
    return langs[:6]


def progress_bars():
    W, H = 900, 300
    langs = read_languages()
    colours = [GREEN, CYAN, BLUE, PURPLE, CYAN, GREEN]
    font = load_font(15)
    title_font = load_font(16)
    frames_n = 60
    bar_x, bar_max = 200, 600  # 100% = 600 px
    stagger, grow = 3, 24
    frames, durations = [], []
    for f in range(frames_n):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=8, fill=BG, outline=GRID)
        d.text((25, 22), "Top Languages", font=title_font, fill=CYAN)
        d.text((25, 46), "non-fork repositories", font=font, fill=MUTED)
        for i, (name, pct_s) in enumerate(langs):
            pct = float(pct_s.rstrip("%"))
            y = 84 + i * 36
            t = max(0.0, min(1.0, (f - i * stagger) / grow))
            ease = 1 - (1 - t) ** 3
            width = int(round(bar_max * (pct / 100.0) * ease))
            d.text((25, y), name, font=font, fill=TEXT)
            d.rounded_rectangle((bar_x, y + 4, bar_x + bar_max, y + 16), radius=6, fill=GRID)
            if width > 0:
                d.rounded_rectangle((bar_x, y + 4, bar_x + width, y + 16), radius=6, fill=colours[i % len(colours)])
            if ease > 0.99:
                d.text((bar_x + bar_max + 12, y), pct_s, font=font, fill=MUTED)
        frames.append(img)
        durations.append(80)
    save_gif("progress-bars.gif", frames, durations)


# ---------------------------------------------------------- contribution-snake
def read_calendar():
    path = os.path.join(ASSETS, "contribution-snake.svg")
    svg = open(path, encoding="utf-8").read()
    cells = []
    for d_attr, attrs in re.findall(r'<path d="([^"]*)"([^>]*)/>', svg):
        m = re.search(r'fill="(#[0-9A-Fa-f]{6})"', attrs)
        fill = tuple(int(m.group(1)[i:i + 2], 16) for i in (1, 3, 5)) if m else PANEL
        for x, y in re.findall(r'M([\d.]+) ([\d.]+)h12v12h-12z', d_attr):
            cells.append((float(x), float(y), fill))
    poly = re.search(r'<polyline points="([^"]*)"', svg)
    points = []
    if poly:
        for pair in poly.group(1).split():
            x, y = pair.split(",")
            points.append((float(x), float(y)))
    total = re.search(r'<text x="875"[^>]*>([^<]*)</text>', svg)
    return cells, points, total.group(1) if total else ""


def snake_length(points):
    total = 0.0
    segs = []
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        seg = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        segs.append((x1, y1, x2, y2, total, seg))
        total += seg
    return segs, total


def point_at(segs, dist):
    for x1, y1, x2, y2, start, seg in segs:
        if start <= dist <= start + seg and seg > 0:
            t = (dist - start) / seg
            return x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
    last = segs[-1]
    return last[2], last[3]


def contribution_snake():
    W, H = 900, 220
    cells, points, caption = read_calendar()
    if not cells:
        raise SystemExit("no calendar cells found in assets/contribution-snake.svg")
    font_title = load_font(16)
    font_small = load_font(12)
    font_tiny = load_font(10)
    segs, total = snake_length(points) if len(points) > 1 else ([], 0.0)
    frames_n = 60
    frames = []
    for f in range(frames_n):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=8, fill=BG, outline=GRID)
        d.text((25, 14), "Contribution Calendar", font=font_title, fill=CYAN)
        if caption:
            tw = font_small.getlength(caption)
            d.text((W - 25 - tw, 18), caption, font=font_small, fill=MUTED)
        d.line((25, 46, W - 25, 46), fill=GRID)
        for x, y, colour in cells:
            d.rounded_rectangle((x, y + 20, x + 12, y + 32), radius=2, fill=colour)
        if segs:
            head = (f / frames_n) * total
            tail_len = 110.0
            steps = 24
            trail = []
            for s in range(steps + 1):
                dist = head - tail_len + tail_len * s / steps
                if dist < 0:
                    continue
                trail.append(point_at(segs, min(dist, total)))
            for k in range(len(trail) - 1):
                alpha = (k + 1) / len(trail)
                colour = mix(GREEN, BG, 0.25 + 0.75 * alpha)
                (x1, y1), (x2, y2) = trail[k], trail[k + 1]
                d.line((x1 + 6, y1 + 26, x2 + 6, y2 + 26), fill=colour, width=4)
            if trail:
                hx, hy = trail[-1]
                d.ellipse((hx + 1, hy + 21, hx + 11, hy + 31), fill=GREEN)
        d.text((25, 196), "Snake path through active days", font=font_tiny, fill=MUTED)
        frames.append(img)
    save_gif("contribution-snake.gif", frames, [80] * frames_n)


def main():
    if not os.path.isdir(ASSETS):
        raise SystemExit("assets/ not found")
    typing_demo()
    matrix_rain()
    progress_bars()
    contribution_snake()


if __name__ == "__main__":
    sys.exit(main())
