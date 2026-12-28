#!/usr/bin/env python3
"""Generate self-hosted profile SVGs from the GitHub API.

Replaces the broken third-party cards (github-readme-stats, github-profile-trophy,
readme-typing-svg) with static SVGs rendered in the locked terminal/Arch palette:

    #0D1117  #161B22  #21262D  #30363D  #8B949E  #E6EDF3
    #1793D1  #22D3EE  #3FB950  #A855F7

Outputs (assets/):
    pin-portfolio.svg, pin-studyhub.svg, pin-deck-of-doom.svg,
    pin-nemsis.svg, pin-black-deck-re.svg, typing.svg,
    stats.svg, langs.svg, trophies.svg, metrics.svg

All SVGs are static valid XML: no <script>, <foreignObject>, <filter>,
no external <image href>, no SMIL <animate>. Animation is CSS-only.

Usage:
    GITHUB_TOKEN=<token> python3 scripts/generate_cards.py

The token is optional (unauthenticated API calls work but are rate-limited).
In CI the workflow passes secrets.GITHUB_TOKEN.
"""

import json
import os
import re
import sys
import urllib.request
import urllib.error
from xml.sax.saxutils import escape

OWNER = "aminesalhi77"
API = "https://api.github.com"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")

# Locked palette.
BG = "#0D1117"
PANEL = "#161B22"
BORDER = "#21262D"
BORDER_SOFT = "#30363D"
MUTED = "#8B949E"
TEXT = "#E6EDF3"
BLUE = "#1793D1"
CYAN = "#22D3EE"
GREEN = "#3FB950"
PURPLE = "#A855F7"
FONT = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

REPOS = ["Portfolio", "StudyHub", "Deck-of-doom", "Nemsis", "black_deck_re"]

# Palette-only rotation for language bars and legend dots.
RANK_COLORS = [BLUE, CYAN, GREEN, PURPLE, BORDER_SOFT, MUTED]

TYPING_LINES = [
    "CachyOS + Hyprland + zsh + kitty + Neovim",
    "Full-Stack Web & Desktop Developer",
    "Rust + Tauri | C++ + Qt6 | React + TypeScript",
    "Data & AI \u2014 PostgreSQL \u00b7 Python \u00b7 RAG",
]


def api_get(path):
    """GET a GitHub API path, returning parsed JSON. Raises on HTTP error."""
    req = urllib.request.Request(
        API + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "generate-cards-script",
        },
    )
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_all():
    """Fetch user + repo data. Falls back to placeholder data on failure."""
    try:
        user = api_get("/users/" + OWNER)
        repos = []
        page = 1
        while True:
            batch = api_get("/users/%s/repos?per_page=100&page=%d" % (OWNER, page))
            if not batch:
                break
            repos.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        pins = {}
        for name in REPOS:
            try:
                pins[name] = api_get("/repos/%s/%s" % (OWNER, name))
            except Exception as exc:  # noqa: BLE001 - keep going with placeholders
                print("warning: could not fetch repo %s: %s" % (name, exc), file=sys.stderr)
                pins[name] = None
        return user, repos, pins
    except Exception as exc:  # noqa: BLE001
        print("warning: GitHub API unavailable (%s); using placeholders" % exc, file=sys.stderr)
        return None, [], {name: None for name in REPOS}


def esc(value):
    return escape(str(value), {'"': "&quot;"})


def wrap(text, width):
    """Greedy word-wrap to at most `width` chars per line, max 2 lines."""
    words = str(text).split()
    lines, cur = [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if len(trial) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        lines = lines[:2]
        if len(lines[1]) > width - 3:
            lines[1] = lines[1][: width - 3] + "..."
    return lines or ["<fill in>"]


def fmt(n):
    """Compact number formatting (1.2k)."""
    n = int(n or 0)
    if n >= 1000:
        return "%.1fk" % (n / 1000.0) if n % 1000 else "%dk" % (n // 1000)
    return str(n)


FRAME_CSS = (
    "  <style>\n"
    "    .frame { animation: frame-glow 6s ease-in-out infinite; }\n"
    "    @keyframes frame-glow { 0%, 100% { stroke: #21262D; } 50% { stroke: #1793D1; } }\n"
    "    @media (prefers-reduced-motion: reduce) { * { animation: none !important; } }\n"
    "  </style>\n"
)
FRAME_FILES = {"stats.svg", "langs.svg", "trophies.svg", "metrics.svg"}


def add_frame_motion(content):
    """Tag the outer card frame and insert frame-glow CSS after the root <svg> line.

    Only the frame border animates; text stays static. Base stroke is #21262D,
    so the card is fully visible if animation is stripped.
    """
    if "<style" in content:
        return content
    content, n = re.subn(
        r'(<rect )(x="0" y="0" width="\d+" height="\d+" rx="8")',
        r'\1class="frame" \2', content, count=1)
    assert n == 1, "frame rect not found"
    head, rest = content.split("\n", 1)
    return head + "\n" + FRAME_CSS + rest


def write(name, content):
    if name.startswith("pin-") or name in FRAME_FILES:
        content = add_frame_motion(content)
    path = os.path.join(ASSETS, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    print("wrote", path)


def svg_open(width, height, label):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
        'width="%d" height="%d" role="img" aria-label="%s" font-family="%s">\n'
        % (width, height, width, height, esc(label), FONT)
    )


def window_chrome(width, height, title):
    """Terminal window header matching the existing assets."""
    return (
        '  <rect x="0" y="0" width="%d" height="32" rx="8" fill="%s" />\n'
        '  <rect x="0" y="24" width="%d" height="8" fill="%s" />\n'
        '  <circle cx="28" cy="16" r="6" fill="#30363D" />\n'
        '  <circle cx="46" cy="16" r="6" fill="#30363D" />\n'
        '  <circle cx="64" cy="16" r="6" fill="%s" />\n'
        '  <text x="82" y="20" font-size="13" fill="%s">%s</text>\n'
        '  <rect x="0" y="32" width="4" height="%d" fill="%s" />\n'
        % (width, PANEL, width, PANEL, GREEN, MUTED, esc(title), height - 32, BLUE)
    )


# ---------------------------------------------------------------- pin cards

def pin_card(repo, fallback_name):
    width, height = 400, 130
    if repo:
        name = repo.get("name") or fallback_name
        desc = repo.get("description") or "<fill in>"
        lang = repo.get("language") or "n/a"
        stars = repo.get("stargazers_count", 0)
        forks = repo.get("forks_count", 0)
        forked = bool(repo.get("fork"))
    else:
        name, desc, lang, stars, forks, forked = fallback_name, "<fill in>", "n/a", 0, 0, False

    lines = wrap(desc, 52)
    lang_color = CYAN
    parts = [svg_open(width, height, "Repository pin card: " + name)]
    parts.append(
        '  <rect x="0" y="0" width="%d" height="%d" rx="8" fill="%s" stroke="%s" />\n'
        % (width, height, BG, BORDER)
    )
    parts.append('  <rect x="0" y="0" width="4" height="%d" rx="2" fill="%s" />\n' % (height, BLUE))
    parts.append(
        '  <text x="20" y="30" font-size="14" font-weight="bold" fill="%s">%s</text>\n'
        % (CYAN, esc(name))
    )
    badge = "Fork" if forked else "Public"
    parts.append(
        '  <rect x="%d" y="16" width="52" height="18" rx="9" fill="%s" stroke="%s" />\n'
        '  <text x="%d" y="29" font-size="10" fill="%s" text-anchor="middle">%s</text>\n'
        % (width - 68, PANEL, BORDER_SOFT, width - 42, MUTED, badge)
    )
    y = 56
    for line in lines:
        parts.append('  <text x="20" y="%d" font-size="12" fill="%s">%s</text>\n' % (y, TEXT, esc(line)))
        y += 18
    stats_y = height - 16
    parts.append(
        '  <circle cx="24" cy="%d" r="5" fill="%s" />\n'
        '  <text x="34" y="%d" font-size="12" fill="%s">%s</text>\n'
        % (stats_y - 4, lang_color, stats_y, MUTED, esc(lang))
    )
    parts.append(
        '  <path d="M 150 %d l 3 6 l 7 1 l -5 5 l 1 7 l -6 -3 l -6 3 l 1 -7 l -5 -5 l 7 -1 z" fill="%s" />\n'
        '  <text x="162" y="%d" font-size="12" fill="%s">%s</text>\n'
        % (stats_y - 10, BLUE, stats_y, MUTED, fmt(stars))
    )
    parts.append(
        '  <path d="M 220 %d v -6 M 220 %d v 6 M 216 %d h 8" stroke="%s" stroke-width="1.6" fill="none" />\n'
        '  <circle cx="220" cy="%d" r="2.4" fill="%s" />\n'
        '  <circle cx="220" cy="%d" r="2.4" fill="%s" />\n'
        '  <text x="232" y="%d" font-size="12" fill="%s">%s</text>\n'
        % (
            stats_y - 4, stats_y - 12, stats_y - 4, BLUE,
            stats_y - 4, BLUE, stats_y - 12, BLUE,
            stats_y, MUTED, fmt(forks),
        )
    )
    parts.append("</svg>\n")
    return "".join(parts)


# ---------------------------------------------------------------- typing

def typing_svg():
    """Staggered CSS reveal of four lines over a 14s loop (no SMIL, no script)."""
    width, height = 900, 84
    line_h = 15
    cycle = 14.0
    top = 26
    parts = [svg_open(width, height, "Terminal typing profile introduction")]
    parts.append(
        '  <rect x="0" y="0" width="%d" height="%d" rx="8" fill="%s" stroke="%s" />\n'
        % (width, height, BG, BORDER)
    )
    parts.append("  <style>\n")
    parts.append("    .caret { animation: caret 1.1s steps(1) infinite; }\n")
    parts.append("    @keyframes caret { 0%, 49% { fill: #22D3EE; } 50%, 100% { fill: #0D1117; } }\n")
    for i in range(len(TYPING_LINES)):
        begin = 0.5 + i * 2.5          # seconds at which line i starts revealing
        done = begin + 1.8             # seconds at which line i is fully shown
        b_pct = begin / cycle * 100
        d_pct = done / cycle * 100
        parts.append("    .l%d { animation: reveal%d %.0fs linear infinite; }\n" % (i + 1, i + 1, cycle))
        parts.append(
            "    @keyframes reveal%d { 0%%, %.2f%% { opacity: 0; } %.2f%%, 100%% { opacity: 1; } }\n"
            % (i + 1, b_pct, d_pct)
        )
    parts.append("    @media (prefers-reduced-motion: reduce) { * { animation: none !important; } }\n")
    parts.append("  </style>\n")
    for i, line in enumerate(TYPING_LINES):
        y = top + i * line_h
        caret = ""
        if i == len(TYPING_LINES) - 1:
            caret = '<tspan class="caret" fill="%s">\u2588</tspan>' % CYAN
        parts.append(
            '  <text x="450" y="%d" font-size="15" fill="%s" text-anchor="middle" class="l%d">%s%s</text>\n'
            % (y, CYAN, i + 1, esc(line), caret)
        )
    parts.append("</svg>\n")
    return "".join(parts)


# ---------------------------------------------------------------- stats

def stats_svg(user, repos):
    width, height = 495, 195
    if user:
        stars = sum(r.get("stargazers_count", 0) for r in repos)
        forks = sum(r.get("forks_count", 0) for r in repos)
        public_repos = user.get("public_repos", len(repos))
        followers = user.get("followers", 0)
        following = user.get("following", 0)
    else:
        stars = forks = public_repos = followers = following = 0

    rows = [
        ("Total Stars", fmt(stars), BLUE),
        ("Total Forks", fmt(forks), CYAN),
        ("Public Repos", fmt(public_repos), GREEN),
        ("Followers", fmt(followers), PURPLE),
        ("Following", fmt(following), MUTED),
    ]
    parts = [svg_open(width, height, "GitHub statistics card for " + OWNER)]
    parts.append(
        '  <rect x="0" y="0" width="%d" height="%d" rx="8" fill="%s" stroke="%s" />\n'
        % (width, height, BG, BORDER)
    )
    parts.append(
        '  <text x="25" y="35" font-size="16" font-weight="bold" fill="%s">GitHub Stats</text>\n' % CYAN
    )
    parts.append('  <line x1="25" y1="48" x2="%d" y2="48" stroke="%s" />\n' % (width - 25, BORDER))
    y = 78
    for label, value, color in rows:
        parts.append('  <circle cx="32" cy="%d" r="4" fill="%s" />\n' % (y - 4, color))
        parts.append('  <text x="46" y="%d" font-size="13" fill="%s">%s</text>\n' % (y, TEXT, esc(label)))
        parts.append(
            '  <text x="%d" y="%d" font-size="13" font-weight="bold" fill="%s" text-anchor="end">%s</text>\n'
            % (width - 25, y, color, esc(value))
        )
        y += 24
    parts.append("</svg>\n")
    return "".join(parts)


# ---------------------------------------------------------------- languages

def langs_svg(repos):
    width, height = 495, 195
    totals = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        lang = repo.get("language")
        if lang:
            totals[lang] = totals.get(lang, 0) + 1
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:6]
    total = sum(v for _, v in ranked) or 1
    colors = {lang: RANK_COLORS[i % len(RANK_COLORS)] for i, (lang, _) in enumerate(ranked)}

    parts = [svg_open(width, height, "Top programming languages card for " + OWNER)]
    parts.append(
        '  <rect x="0" y="0" width="%d" height="%d" rx="8" fill="%s" stroke="%s" />\n'
        % (width, height, BG, BORDER)
    )
    parts.append(
        '  <text x="25" y="35" font-size="16" font-weight="bold" fill="%s">Top Languages</text>\n' % CYAN
    )
    parts.append('  <line x1="25" y1="48" x2="%d" y2="48" stroke="%s" />\n' % (width - 25, BORDER))
    if not ranked:
        parts.append('  <text x="25" y="90" font-size="13" fill="%s">&lt;fill in&gt;</text>\n' % MUTED)
        parts.append("</svg>\n")
        return "".join(parts)

    bar_x, bar_w, bar_y = 25, width - 50, 62
    x = bar_x
    for lang, count in ranked:
        seg = max(2, bar_w * count / total)
        parts.append(
            '  <rect x="%.1f" y="%d" width="%.1f" height="8" fill="%s" />\n'
            % (x, bar_y, seg, colors[lang])
        )
        x += seg
    y = 100
    for i, (lang, count) in enumerate(ranked):
        col_x = 25 + (i % 2) * 225
        row_y = y + (i // 2) * 28
        pct = count / total * 100
        parts.append(
            '  <circle cx="%d" cy="%d" r="5" fill="%s" />\n'
            '  <text x="%d" y="%d" font-size="12" fill="%s">%s</text>\n'
            '  <text x="%d" y="%d" font-size="12" fill="%s">%.1f%%</text>\n'
            % (
                col_x + 5, row_y - 4, colors[lang],
                col_x + 16, row_y, TEXT, esc(lang),
                col_x + 150, row_y, MUTED, pct,
            )
        )
    parts.append("</svg>\n")
    return "".join(parts)


# ---------------------------------------------------------------- trophies

def icon_star(x, y, color):
    return (
        '  <path d="M %d %d l 6 12 l 13 2 l -9 9 l 2 13 l -12 -6 l -12 6 l 2 -13 l -9 -9 l 13 -2 z" '
        'fill="none" stroke="%s" stroke-width="1.6" />\n' % (x, y, color)
    )


def icon_repo(x, y, color):
    return (
        '  <rect x="%d" y="%d" width="24" height="28" rx="3" fill="none" stroke="%s" stroke-width="1.6" />\n'
        '  <line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.6" />\n'
        '  <line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.6" />\n'
        % (x, y, color, x + 6, y + 10, x + 18, y + 10, color, x + 6, y + 18, x + 18, y + 18, color)
    )


def icon_globe(x, y, color):
    return (
        '  <circle cx="%d" cy="%d" r="14" fill="none" stroke="%s" stroke-width="1.6" />\n'
        '  <ellipse cx="%d" cy="%d" rx="6" ry="14" fill="none" stroke="%s" stroke-width="1.2" />\n'
        '  <line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.2" />\n'
        % (x, y, color, x, y, color, x - 14, y, x + 14, y, color)
    )


def icon_fork(x, y, color):
    return (
        '  <circle cx="%d" cy="%d" r="3.4" fill="none" stroke="%s" stroke-width="1.6" />\n'
        '  <circle cx="%d" cy="%d" r="3.4" fill="none" stroke="%s" stroke-width="1.6" />\n'
        '  <circle cx="%d" cy="%d" r="3.4" fill="none" stroke="%s" stroke-width="1.6" />\n'
        '  <path d="M %d %d C %d %d, %d %d, %d %d" fill="none" stroke="%s" stroke-width="1.6" />\n'
        '  <line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.6" />\n'
        % (
            x - 10, y - 12, color, x + 10, y - 12, color, x, y + 12, color,
            x - 10, y - 9, x - 10, y + 2, x + 10, y - 2, x, y + 9, color,
            x, y + 9, x, y + 12, color,
        )
    )


def icon_user(x, y, color):
    return (
        '  <circle cx="%d" cy="%d" r="6" fill="none" stroke="%s" stroke-width="1.6" />\n'
        '  <path d="M %d %d a 10 10 0 0 1 20 0" fill="none" stroke="%s" stroke-width="1.6" />\n'
        % (x, y - 4, color, x - 10, y + 12, color)
    )


def icon_cal(x, y, color):
    return (
        '  <rect x="%d" y="%d" width="26" height="26" rx="3" fill="none" stroke="%s" stroke-width="1.6" />\n'
        '  <line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.6" />\n'
        '  <circle cx="%d" cy="%d" r="2" fill="%s" />\n'
        '  <circle cx="%d" cy="%d" r="2" fill="%s" />\n'
        '  <circle cx="%d" cy="%d" r="2" fill="%s" />\n'
        % (
            x - 13, y - 13, color, x - 13, y - 6, x + 13, y - 6, color,
            x - 6, y + 2, color, x, y + 2, color, x + 6, y + 2, color,
        )
    )


def trophy_tile(x, y, icon_fn, title, value, color):
    out = []
    out.append(
        '  <rect x="%d" y="%d" width="200" height="86" rx="8" fill="%s" stroke="%s" />\n'
        % (x, y, PANEL, BORDER)
    )
    out.append(icon_fn(x + 30, y + 43, color))
    out.append(
        '  <text x="%d" y="%d" font-size="13" font-weight="bold" fill="%s">%s</text>\n'
        % (x + 62, y + 38, TEXT, esc(title))
    )
    out.append(
        '  <text x="%d" y="%d" font-size="16" font-weight="bold" fill="%s">%s</text>\n'
        % (x + 62, y + 62, color, esc(value))
    )
    return "".join(out)


def trophies_svg(user, repos):
    width, height = 900, 220
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    forks = sum(r.get("forks_count", 0) for r in repos)
    public_repos = user.get("public_repos", len(repos)) if user else len(repos)
    followers = user.get("followers", 0) if user else 0
    langs = {r.get("language") for r in repos if r.get("language")}
    created = user.get("created_at", "")[:4] if user else "<fill in>"

    tiles = [
        (icon_star, "Star Collector", fmt(stars), BLUE),
        (icon_repo, "Repo Creator", fmt(public_repos), CYAN),
        (icon_globe, "Polyglot", "%d languages" % len(langs), GREEN),
        (icon_fork, "Forker", fmt(forks), PURPLE),
        (icon_user, "Followers", fmt(followers), BLUE),
        (icon_cal, "On GitHub since", str(created), CYAN),
    ]

    parts = [svg_open(width, height, "Profile trophy cards for " + OWNER)]
    parts.append(
        '  <rect x="0" y="0" width="%d" height="%d" rx="8" fill="%s" stroke="%s" />\n'
        % (width, height, BG, BORDER)
    )
    parts.append(
        '  <text x="25" y="35" font-size="16" font-weight="bold" fill="%s">Profile Trophies</text>\n' % CYAN
    )
    parts.append('  <line x1="25" y1="48" x2="%d" y2="48" stroke="%s" />\n' % (width - 25, BORDER))
    positions = [(25, 64), (245, 64), (465, 64), (685, 64), (25, 162), (245, 162)]
    for (icon, title, value, color), (x, y) in zip(tiles, positions):
        parts.append(trophy_tile(x, y, icon, title, value, color))
    parts.append("</svg>\n")
    return "".join(parts)


# ---------------------------------------------------------------- metrics

def metrics_svg(user, repos):
    width, height = 900, 300
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    forks = sum(r.get("forks_count", 0) for r in repos)
    public_repos = user.get("public_repos", len(repos)) if user else len(repos)
    followers = user.get("followers", 0) if user else 0
    following = user.get("following", 0) if user else 0
    created = user.get("created_at", "")[:10] if user else "<fill in>"

    rows = [
        ("Public repositories", fmt(public_repos)),
        ("Total stars", fmt(stars)),
        ("Total forks", fmt(forks)),
        ("Followers", fmt(followers)),
        ("Following", fmt(following)),
        ("Account created", str(created)),
    ]
    parts = [svg_open(width, height, "GitHub metrics for " + OWNER)]
    parts.append(
        '  <rect x="0" y="0" width="%d" height="%d" rx="8" fill="%s" stroke="%s" />\n'
        % (width, height, BG, BORDER)
    )
    parts.append(window_chrome(width, height, "amine@cachyos: ~/metrics"))
    parts.append(
        '  <text x="25" y="70" font-size="18" font-weight="bold" fill="%s">%s metrics</text>\n'
        % (CYAN, esc(OWNER))
    )
    parts.append(
        '  <text x="25" y="92" font-size="12" fill="%s">Generated by scripts/generate_cards.py from the GitHub API. '
        'Run .github/workflows/metrics.yml for the full lowlighter/metrics report.</text>\n' % MUTED
    )
    y = 126
    for i, (label, value) in enumerate(rows):
        col_x = 25 + (i % 2) * 440
        row_y = y + (i // 2) * 52
        color = [BLUE, CYAN, GREEN, PURPLE][i % 4]
        parts.append(
            '  <rect x="%d" y="%d" width="420" height="40" rx="6" fill="%s" stroke="%s" />\n'
            '  <circle cx="%d" cy="%d" r="4" fill="%s" />\n'
            '  <text x="%d" y="%d" font-size="13" fill="%s">%s</text>\n'
            '  <text x="%d" y="%d" font-size="14" font-weight="bold" fill="%s" text-anchor="end">%s</text>\n'
            % (
                col_x, row_y, PANEL, BORDER,
                col_x + 18, row_y + 20, color,
                col_x + 32, row_y + 25, TEXT, esc(label),
                col_x + 402, row_y + 25, color, esc(value),
            )
        )
    parts.append("</svg>\n")
    return "".join(parts)


def main():
    os.makedirs(ASSETS, exist_ok=True)
    user, repos, pins = fetch_all()

    for name in REPOS:
        slug = name.lower().replace("_", "-")
        write("pin-%s.svg" % slug, pin_card(pins.get(name), name))

    write("typing.svg", typing_svg())
    write("stats.svg", stats_svg(user, repos))
    write("langs.svg", langs_svg(repos))
    write("trophies.svg", trophies_svg(user, repos))
    write("metrics.svg", metrics_svg(user, repos))
    print("done.")


if __name__ == "__main__":
    main()
