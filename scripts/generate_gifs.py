#!/usr/bin/env python3
"""Generate the animated GIFs in assets/ with Pillow.

Outputs (looping GIF89a, palette-limited, ASCII text only, no emoji):
  assets/typing-demo.gif               typing banner with blinking caret (900x200)
  assets/matrix-rain.gif               falling ASCII columns, seamless loop (900x120)
  assets/progress-bars.gif             language bars from live GitHub data (900x300)
  assets/contribution-snake.gif        snake through the calendar cells (900x220)
  assets/terminal-demo.gif             fastfetch and pacman session (900x220)
  assets/meme-works-on-my-machine.gif  build log joke (600x180)
  assets/meme-linux-penguin.gif        CachyOS terminal humor (600x180)
  assets/meme-cs-loop.gif              loop and segmentation fault joke (600x180)
  assets/meme-commit-history.gif       git humor (600x180)

Data sources:
  progress-bars.gif reads live data through scripts/generate_cards.py (fetch_profile and
  language_counts), the same non-fork language counts the former Top Languages card used.
  It uses GITHUB_TOKEN or GH_TOKEN when set. contribution-snake.gif reads
  assets/contribution-snake.svg, so run scripts/generate_cards.py first when that data changes.

Usage:
  python3 scripts/generate_gifs.py                 # all GIFs
  python3 scripts/generate_gifs.py terminal-demo   # one GIF by name
"""
import importlib.util
import os
import random
import re
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, "assets")
MAX_BYTES = 3 * 1024 * 1024
SMALL_MAX_BYTES = 2 * 1024 * 1024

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
    """Build one shared palette from sampled frames, then map every frame to it (no dithering)."""
    count = min(8, len(frames))
    picks = [frames[round(i * (len(frames) - 1) / max(1, count - 1))] for i in range(count)]
    strip = Image.new("RGB", (picks[0].width, sum(p.height for p in picks)))
    y = 0
    for p in picks:
        strip.paste(p, (0, y))
        y += p.height
    palette_img = strip.quantize(colors=colors, method=Image.Quantize.MEDIANCUT)
    return [f.quantize(palette=palette_img, dither=Image.Dither.NONE) for f in frames]


def save_gif(name, frames, durations, limit=MAX_BYTES):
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
    if size > limit:
        raise SystemExit("%s is %d bytes, over the %d byte limit" % (name, size, limit))
    with Image.open(path) as im:
        n = getattr(im, "n_frames", 1)
    with open(path, "rb") as fh:
        header = fh.read(6).decode("ascii")
    print("%s: %d bytes, %d frames, header %s, loop 0" % (name, size, n, header))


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
        if (idx // 6) % 2 == 0:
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
    for _ in range(cols):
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
                shade = colour if k == 0 else mix(colour, BG, 0.25 + 0.6 * alpha)
                ch = chars[(c * 31 + r * 17 + tick * 7) % len(chars)]
                d.text((c * cell + 3, r * cell + 1), ch, font=font, fill=shade)
        frames.append(img)
    save_gif("matrix-rain.gif", frames, [80] * frames_n)


# ------------------------------------------------------------- progress-bars
def load_cards():
    spec = importlib.util.spec_from_file_location(
        "generate_cards", os.path.join(HERE, "generate_cards.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_languages():
    """Live top languages: the same non-fork counts the former Top Languages card showed."""
    cards = load_cards()
    try:
        _user, repos, _by_name = cards.fetch_profile()
    except cards.DataError as exc:
        raise SystemExit("live language data unavailable: %s" % exc)
    counts = cards.language_counts(repos)
    total = sum(counts.values()) or 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:6]
    if not ranked:
        raise SystemExit("no language data returned by the GitHub API")
    return [(name, "%.1f%%" % (count / total * 100)) for name, count in ranked]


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
                d.rounded_rectangle((bar_x, y + 4, bar_x + width, y + 16), radius=6,
                                    fill=colours[i % len(colours)])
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


# ------------------------------------------------------ terminal renderer
TERM_TOP = 40
LINE_H = 20


class Term:
    """Scripted terminal window. Each call appends frames; segments are (text, colour) pairs."""

    def __init__(self, width, height, title, font_size=15, overlay=None):
        self.W = width
        self.H = height
        self.title = title
        self.font = load_font(font_size)
        self.title_font = load_font(13)
        self.overlay = overlay
        self.lines = []
        self.cur = None
        self.frames = []
        self.durs = []
        self.max_rows = (height - TERM_TOP - 8) // LINE_H
        self.char_w = self.font.getlength("M")

    def _commit(self):
        if self.cur is not None:
            self.lines.append(self.cur)
            self.cur = None

    def snap(self, ms=60, caret=True):
        idx = len(self.frames)
        img = Image.new("RGB", (self.W, self.H), BG)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, self.W - 1, self.H - 1), radius=8, fill=BG, outline=GRID)
        d.rectangle((1, 1, self.W - 2, 30), fill=PANEL)
        for k, col in enumerate([(70, 70, 78), (70, 70, 78), GREEN]):
            d.ellipse((12 + k * 18, 9, 22 + k * 18, 19), fill=col)
        tw = self.title_font.getlength(self.title)
        d.text(((self.W - tw) / 2, 8), self.title, font=self.title_font, fill=MUTED)
        rows = self.lines + ([self.cur] if self.cur is not None else [])
        rows = rows[-self.max_rows:]
        y = TERM_TOP
        for ri, segs in enumerate(rows):
            x = 18
            for text, colour in segs:
                d.text((x, y), text, font=self.font, fill=colour)
                x += self.font.getlength(text)
            if caret and self.cur is not None and ri == len(rows) - 1 and (idx // 4) % 2 == 0:
                d.rectangle((x + 2, y + 1, x + self.char_w, y + LINE_H - 3), fill=CYAN)
            y += LINE_H
        if self.overlay:
            self.overlay(d, idx)
        self.frames.append(img)
        self.durs.append(ms)

    def start(self, segs):
        self._commit()
        self.cur = [[text, colour] for text, colour in segs]

    def type(self, text, colour, ms=55):
        if self.cur is None:
            self.cur = []
        for ch in text:
            if self.cur and self.cur[-1][1] == colour:
                self.cur[-1][0] += ch
            else:
                self.cur.append([ch, colour])
            self.snap(ms)

    def out(self, segs, ms=350):
        self._commit()
        if isinstance(segs, str):
            segs = [(segs, TEXT)]
        self.lines.append([[text, colour] for text, colour in segs])
        self.snap(ms)

    def wait(self, ms):
        self.snap(ms)

    def bar(self, label, colour, steps, width=20, ms=110):
        self._commit()
        for pct in steps:
            n = round(width * pct / 100)
            self.cur = [["%s [%s%s] %3d%%" % (label, "#" * n, "-" * (width - n), pct), colour]]
            self.snap(ms, caret=False)
        self.lines.append(self.cur)
        self.cur = None

    def blink(self, text, on_colour, off_colour, times, ms=160):
        self._commit()
        for k in range(times):
            self.cur = [[text, on_colour if k % 2 == 0 else off_colour]]
            self.snap(ms, caret=False)
        self.cur = [[text, on_colour]]
        self._commit()
        self.snap(ms, caret=False)

    def clear(self, ms=500):
        self.lines = []
        self.cur = None
        self.snap(ms, caret=False)


# ---------------------------------------------------------- terminal-demo
def terminal_demo():
    t = Term(900, 220, "amine@cachyos: ~")
    prompt = [("amine@cachyos ~ ", CYAN), ("$ ", GREEN)]
    t.start(prompt)
    t.type("fastfetch", TEXT, 70)
    t.wait(300)
    info = [
        ("OS: ", "CachyOS (Arch-based)"),
        ("DE: ", "KDE Plasma"),
        ("Shell: ", "fish"),
        ("Terminal: ", "Konsole"),
        ("Editor: ", "Cursor"),
    ]
    for key, value in info:
        t.out([(key, MUTED), (value, CYAN)], ms=260)
    t.start(prompt)
    t.type("pacman -Syu", TEXT, 60)
    t.wait(200)
    t.out([(":: Starting full system upgrade...", CYAN)], ms=400)
    t.bar("upgrading linux-cachyos", TEXT, list(range(0, 101, 5)), ms=110)
    t.out([(":: system upgraded", GREEN)], ms=500)
    t.start(prompt)
    t.wait(1800)
    t.clear(ms=600)
    save_gif("terminal-demo.gif", t.frames, t.durs, SMALL_MAX_BYTES)


# ------------------------------------------------------------------- memes
def meme_works_on_my_machine():
    t = Term(600, 180, "build")
    prompt = [("~/app ", CYAN), ("$ ", GREEN)]
    t.start(prompt)
    t.type("make build", TEXT, 60)
    t.wait(200)
    t.bar("Compiling", TEXT, list(range(0, 100, 3)) + [99], ms=70)
    t.wait(1000)
    t.out([("1 error", PURPLE)], ms=600)
    t.start(prompt)
    t.type('git commit -m "fix"', TEXT, 50)
    t.wait(200)
    t.out([("[main] fix", MUTED)], ms=400)
    t.out([("Works on my machine.", TEXT)], ms=1300)
    t.out([("Build passed.", GREEN)], ms=1800)
    t.clear(ms=500)
    save_gif("meme-works-on-my-machine.gif", t.frames, t.durs, SMALL_MAX_BYTES)


def meme_linux_penguin():
    W = 600

    def status_dot(d, idx):
        on = (idx // 8) % 2 == 0
        d.ellipse((W - 26, 11, W - 14, 23), fill=GREEN if on else GRID)

    t = Term(W, 180, "~", overlay=status_dot)
    prompt = [("~ ", CYAN), ("$ ", GREEN)]
    t.start(prompt)
    t.type("I use CachyOS", CYAN, 60)
    t.wait(800)
    t.start(prompt)
    t.type("pacman -Syu", TEXT, 60)
    t.wait(200)
    t.out([("0 broken packages", GREEN)], ms=900)
    t.start(prompt)
    t.type("There is no place like 127.0.0.1", MUTED, 45)
    t.wait(2200)
    t.clear(ms=500)
    save_gif("meme-linux-penguin.gif", t.frames, t.durs, SMALL_MAX_BYTES)


def meme_cs_loop():
    t = Term(600, 180, "main.c")
    prompt = [("$ ", GREEN)]
    t.start(prompt)
    t.type("while (alive) { eat(); sleep(); code(); }", TEXT, 35)
    t.wait(500)
    for _ in range(2):
        for fn in ["eat()", "sleep()", "code()"]:
            t.out([(fn + " ... ", MUTED), ("ok", GREEN)], ms=180)
    t.out([("Segmentation fault", PURPLE)], ms=900)
    t.start(prompt)
    t.type("fixed", CYAN, 90)
    t.wait(300)
    t.out([("0 warnings, 0 errors", GREEN)], ms=2200)
    t.clear(ms=500)
    save_gif("meme-cs-loop.gif", t.frames, t.durs, SMALL_MAX_BYTES)


def meme_commit_history():
    t = Term(600, 180, "git log")
    prompt = [("~/app ", CYAN), ("$ ", GREEN)]
    for msg in ["final", "final_final", "final_v2_really_final"]:
        t.start(prompt)
        t.type('git commit -m "%s"' % msg, TEXT, 45)
        t.wait(200)
        t.out([("[main] %s" % msg, MUTED)], ms=700)
    t.start(prompt)
    t.type("git push --force", TEXT, 60)
    t.wait(300)
    t.blink("warning: force push overwrites remote history", PURPLE, BG, times=8, ms=160)
    t.wait(1800)
    t.clear(ms=500)
    save_gif("meme-commit-history.gif", t.frames, t.durs, SMALL_MAX_BYTES)


GENERATORS = {
    "typing-demo": typing_demo,
    "matrix-rain": matrix_rain,
    "progress-bars": progress_bars,
    "contribution-snake": contribution_snake,
    "terminal-demo": terminal_demo,
    "meme-works-on-my-machine": meme_works_on_my_machine,
    "meme-linux-penguin": meme_linux_penguin,
    "meme-cs-loop": meme_cs_loop,
    "meme-commit-history": meme_commit_history,
}


def main(argv):
    if not os.path.isdir(ASSETS):
        raise SystemExit("assets/ not found")
    names = [a[:-4] if a.endswith(".gif") else a for a in argv] or list(GENERATORS)
    unknown = [n for n in names if n not in GENERATORS]
    if unknown:
        raise SystemExit("unknown GIF name(s): %s" % ", ".join(unknown))
    for name in names:
        GENERATORS[name]()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
