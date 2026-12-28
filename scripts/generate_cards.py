#!/usr/bin/env python3
"""Generate self-hosted profile SVGs from GitHub API data.

Outputs (assets/):
    pin-portfolio.svg, pin-studyhub.svg, pin-deck-of-doom.svg,
    pin-nemsis.svg, pin-black-deck-re.svg, typing.svg, stats.svg,
    langs.svg, trophies.svg, metrics.svg, waka-summary.svg,
    contribution-snake.svg

Rules enforced by this script:
    * Static XML only. No <script>, <foreignObject>, <filter>, external
      <image href>, or SMIL. Motion is CSS @keyframes inside <style>.
    * Every file carries an @media (prefers-reduced-motion: reduce) rule.
    * Base state is fully visible; animation only changes opacity/stroke/fill.
    * Palette: #0D1117 #161B22 #21262D #30363D #8B949E #E6EDF3
      #1793D1 #22D3EE #3FB950 #A855F7 only.
    * No placeholder text. Missing data never renders as "<fill in>". If the
      core GitHub REST data cannot be fetched the script exits non-zero and
      leaves committed files untouched. Contribution data (GraphQL) is
      optional; without it the two contribution-based files are not rewritten.

Usage:
    GITHUB_TOKEN=<token> python3 scripts/generate_cards.py
"""

import json
import math
import os
import re
import sys
import urllib.request
from xml.sax.saxutils import escape

OWNER = "aminesalhi77"
API = "https://api.github.com"
GRAPHQL = "https://api.github.com/graphql"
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

PIN_REPOS = ["Portfolio", "StudyHub", "Deck-of-doom", "Nemsis", "black_deck_re"]

# Stable language-to-palette mapping so the same language is the same colour everywhere.
LANG_COLOR = {
    "C#": BLUE, "JavaScript": CYAN, "GDScript": GREEN, "HTML": PURPLE, "PHP": MUTED,
    "TypeScript": BLUE, "Rust": PURPLE, "C++": CYAN, "Python": GREEN, "Shell": MUTED,
}
RANK_COLORS = [BLUE, CYAN, GREEN, PURPLE, MUTED]

TYPING_LINES = [
    "CachyOS + KDE Plasma + fish + Konsole + Neovim",
    "Full-Stack Web & Desktop Developer",
    "Rust + Tauri | C++ + Qt6 | React + TypeScript",
    "Data & AI \u2014 PostgreSQL \u00b7 Python \u00b7 RAG",
]

REDUCED = "    @media (prefers-reduced-motion: reduce) { * { animation: none !important; } }\n"
ENTER_CSS = (
    "    .enter { animation: enter 0.9s cubic-bezier(0.2, 0.7, 0.2, 1) both; }\n"
    "    @keyframes enter { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: translateY(0); } }\n"
)
FRAME_RULE = (
    "    .frame { animation: frame-glow 6s ease-in-out infinite; }\n"
    "    @keyframes frame-glow { 0%, 100% { stroke: #21262D; } 50% { stroke: #1793D1; } }\n"
)
FRAME_FILES = {"stats.svg", "langs.svg", "trophies.svg", "metrics.svg", "waka-summary.svg"}


class DataError(RuntimeError):
    """Raised when required GitHub data cannot be fetched."""


# ---------------------------------------------------------------- data

def api_get(path):
    req = urllib.request.Request(
        API + path,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "generate-cards-script"},
    )
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def graphql(query, variables):
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "generate-cards-script"},
    )
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        req.add_header("Authorization", "bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if payload.get("errors"):
        raise DataError(str(payload["errors"][0].get("message", "GraphQL error")))
    return payload["data"]


def fetch_profile():
    """Core REST data. Raises DataError on any failure."""
    try:
        user = api_get("/users/" + OWNER)
        repos = []
        page = 1
        while True:
            batch = api_get("/users/%s/repos?per_page=100&type=owner&page=%d" % (OWNER, page))
            if not batch:
                break
            repos.extend(batch)
            if len(batch) < 100:
                break
            page += 1
    except Exception as exc:  # noqa: BLE001
        raise DataError("GitHub REST request failed: %s" % exc)
    by_name = {r["name"].lower(): r for r in repos}
    for name in PIN_REPOS:
        if name.lower() not in by_name:
            raise DataError("pinned repository not found: " + name)
    return user, repos, by_name


CONTRIB_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount date weekday } }
      }
    }
  }
}
"""


def fetch_contributions():
    """Optional GraphQL contribution data. Returns None when unavailable."""
    try:
        data = graphql(CONTRIB_QUERY, {"login": OWNER})
        c = data["user"]["contributionsCollection"]
        cal = c["contributionCalendar"]
        if not cal["weeks"]:
            raise DataError("empty contribution calendar")
        return {
            "total": cal["totalContributions"],
            "weeks": cal["weeks"],
            "commits": c["totalCommitContributions"],
            "prs": c["totalPullRequestContributions"],
            "issues": c["totalIssueContributions"],
        }
    except Exception as exc:  # noqa: BLE001
        print("warning: contribution data unavailable (%s); skipping contribution cards" % exc,
              file=sys.stderr)
        return None


# ---------------------------------------------------------------- helpers

def esc(value):
    return escape(str(value), {'"': "&quot;"})


def fmt(n):
    """Compact: 1234 -> 1.2k."""
    n = int(n or 0)
    if n >= 1000:
        return ("%.1fk" % (n / 1000.0)).replace(".0k", "k")
    return str(n)


def fmt_int(n):
    return "{:,}".format(int(n or 0))


def wrap(text, width, max_lines=2):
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
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        if len(last) > width - 3:
            last = last[: width - 3]
        lines[-1] = last.rstrip() + "..."
    return lines


def svg_open(width, height, label):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" '
        'role="img" aria-label="%s" font-family="%s">\n'
        % (width, height, width, height, esc(label), FONT)
    )


def text(x, y, s, size=12, fill=TEXT, weight=None, anchor=None):
    attrs = 'x="%s" y="%s" font-size="%s" fill="%s"' % (x, y, size, fill)
    if weight:
        attrs += ' font-weight="%s"' % weight
    if anchor:
        attrs += ' text-anchor="%s"' % anchor
    return "  <text %s>%s</text>\n" % (attrs, esc(s))


def rect(x, y, w, h, fill="none", stroke=None, rx=0, sw=1, extra=""):
    out = '  <rect x="%s" y="%s" width="%s" height="%s"' % (x, y, w, h)
    if rx:
        out += ' rx="%s"' % rx
    out += ' fill="%s"' % fill
    if stroke:
        out += ' stroke="%s" stroke-width="%s"' % (stroke, sw)
    return out + extra + " />\n"


def line(x1, y1, x2, y2, stroke=BORDER, sw=1):
    return '  <line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" />\n' % (
        x1, y1, x2, y2, stroke, sw)


def circle(cx, cy, r, fill="none", stroke=None, sw=1.5, extra=""):
    out = '  <circle cx="%s" cy="%s" r="%s" fill="%s"' % (cx, cy, r, fill)
    if stroke:
        out += ' stroke="%s" stroke-width="%s"' % (stroke, sw)
    return out + extra + " />\n"


def frame(w, h):
    return rect(0, 0, w, h, fill=BG, stroke=BORDER, rx=8)


def window_chrome(w, h, title):
    return (
        rect(0, 0, w, 32, fill=PANEL, rx=8)
        + rect(0, 24, w, 8, fill=PANEL)
        + circle(28, 16, 6, fill=BORDER_SOFT)
        + circle(46, 16, 6, fill=BORDER_SOFT)
        + circle(64, 16, 6, fill=GREEN)
        + text(82, 20, title, 13, MUTED)
        + rect(0, 32, 4, h - 32, fill=BLUE)
    )


def star_points(cx, cy, r_out, r_in):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(-90 + i * 36)
        pts.append("%.2f,%.2f" % (cx + r * math.cos(a), cy + r * math.sin(a)))
    return " ".join(pts)


# ---------------------------------------------------------------- icons (drawn shapes)

def icon_star(cx, cy, color, size=5.5):
    return '  <polygon points="%s" fill="none" stroke="%s" stroke-width="1.2" stroke-linejoin="round" />\n' % (
        star_points(cx, cy, size, size * 0.46), color)


def icon_repo(cx, cy, color):
    return (
        rect(cx - 5, cy - 6, 10, 12, stroke=color, rx=1.5, sw=1.3)
        + line(cx - 2.5, cy - 2.5, cx + 2.5, cy - 2.5, color, 1.2)
        + line(cx - 2.5, cy + 1, cx + 2.5, cy + 1, color, 1.2)
    )


def icon_fork(cx, cy, color):
    return (
        circle(cx - 3.5, cy - 4.5, 1.9, stroke=color, sw=1.2)
        + circle(cx + 3.5, cy - 4.5, 1.9, stroke=color, sw=1.2)
        + circle(cx, cy + 4.5, 1.9, stroke=color, sw=1.2)
        + '  <polyline points="%.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="none" stroke="%s" stroke-width="1.2" />\n'
        % (cx - 3.5, cy - 2.6, cx, cy + 2.6, cx + 3.5, cy - 2.6, color)
    )


def icon_user(cx, cy, color):
    return (
        circle(cx, cy - 2.5, 2.6, stroke=color, sw=1.3)
        + '  <path d="M %.1f %.1f Q %.1f %.1f %.1f %.1f" fill="none" stroke="%s" stroke-width="1.3" />\n'
        % (cx - 5, cy + 5, cx, cy - 1.5, cx + 5, cy + 5, color)
    )


def icon_cal(cx, cy, color):
    return rect(cx - 5, cy - 5, 10, 10, stroke=color, rx=1.5, sw=1.2) + line(
        cx - 5, cy - 1.5, cx + 5, cy - 1.5, color, 1.2)


def icon_code(cx, cy, color):
    return text(cx, cy + 3.5, "</>", 9, color, "bold", anchor="middle")


# ---------------------------------------------------------------- pin cards

def pin_card(repo):
    w, h = 400, 130
    name = repo["name"]
    desc = (repo.get("description") or "").strip()
    lang = repo.get("language")
    forked = bool(repo.get("fork"))
    stars = repo.get("stargazers_count", 0)
    forks = repo.get("forks_count", 0)
    updated = (repo.get("pushed_at") or repo.get("updated_at") or "")[:10]

    p = [svg_open(w, h, "Repository pin card: " + name), frame(w, h), rect(0, 0, 4, h, fill=BLUE, rx=2)]
    p.append(icon_repo(27, 22, BLUE))
    p.append(text(42, 27, name, 14, CYAN, "bold"))
    p.append(rect(w - 78, 14, 58, 18, fill=PANEL, stroke=BORDER_SOFT, rx=9))
    p.append(text(w - 49, 27, "Fork" if forked else "Public", 10, MUTED, anchor="middle"))
    p.append(line(20, 42, w - 20, 42))
    if desc:
        for i, l in enumerate(wrap(desc, 48)):
            p.append(text(20, 62 + i * 18, l, 12, TEXT))
    else:
        p.append(text(20, 62, "Forked repository" if forked else "Public repository", 12, MUTED))
    p.append(line(20, 96, w - 20, 96))
    fy = 116
    p.append(circle(24, fy - 4, 4.5, fill=LANG_COLOR.get(lang, MUTED)))
    p.append(text(34, fy, lang or "No language", 12, MUTED))
    p.append(icon_star(156, fy - 4, BLUE))
    p.append(text(166, fy, fmt(stars), 12, MUTED))
    p.append(icon_fork(220, fy - 4, BLUE))
    p.append(text(232, fy, fmt(forks), 12, MUTED))
    if updated:
        p.append(text(w - 20, fy, "Updated " + updated, 11, MUTED, anchor="end"))
    p.append("</svg>\n")
    return "".join(p)


# ---------------------------------------------------------------- typing

def typing_svg():
    """Staggered CSS reveal of four lines over a 14s loop, with a blinking caret."""
    width, height = 900, 84
    line_h = 15
    cycle = 14.0
    top = 26
    p = [svg_open(width, height, "Terminal typing profile introduction"), frame(width, height)]
    p.append("  <style>\n")
    p.append("    .caret { animation: caret 1.1s steps(1) infinite; }\n")
    p.append("    @keyframes caret { 0%, 49% { fill: #22D3EE; } 50%, 100% { fill: #0D1117; } }\n")
    for i in range(len(TYPING_LINES)):
        begin = 0.5 + i * 2.5
        done = begin + 1.8
        p.append("    .l%d { animation: reveal%d %.0fs linear infinite; }\n" % (i + 1, i + 1, cycle))
        p.append("    @keyframes reveal%d { 0%%, %.2f%% { opacity: 0; } %.2f%%, 100%% { opacity: 1; } }\n"
                 % (i + 1, begin / cycle * 100, done / cycle * 100))
    p.append(REDUCED)
    p.append("  </style>\n")
    for i, line_text in enumerate(TYPING_LINES):
        caret = ""
        if i == len(TYPING_LINES) - 1:
            caret = '<tspan class="caret" fill="%s">\u2588</tspan>' % CYAN
        p.append('  <text x="450" y="%d" font-size="15" fill="%s" text-anchor="middle" class="l%d">%s%s</text>\n'
                 % (top + i * line_h, CYAN, i + 1, esc(line_text), caret))
    p.append("</svg>\n")
    return "".join(p)


# ---------------------------------------------------------------- stats

def stats_card(user, repos):
    w, h = 495, 195
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    forks = sum(r.get("forks_count", 0) for r in repos)
    total = len(repos)
    originals = sum(1 for r in repos if not r.get("fork"))
    share = originals / total * 100 if total else 0.0

    rows = [
        (icon_star, "Total stars", fmt(stars), BLUE),
        (icon_fork, "Forks received", fmt(forks), CYAN),
        (icon_repo, "Public repositories", fmt(user["public_repos"]), GREEN),
        (icon_user, "Followers", fmt(user["followers"]), PURPLE),
        (icon_user, "Following", fmt(user["following"]), MUTED),
    ]
    p = [svg_open(w, h, "GitHub statistics card for " + OWNER), frame(w, h)]
    p.append(text(25, 35, "GitHub Stats", 16, CYAN, "bold"))
    p.append(text(470, 35, "@" + OWNER, 12, MUTED, anchor="end"))
    p.append(line(25, 48, 470, 48))
    y = 80
    for icon, label, value, color in rows:
        p.append(icon(40, y - 4, color))
        p.append(text(56, y, label, 13, TEXT))
        p.append(text(300, y, value, 13, color, "bold", anchor="end"))
        y += 22
    cx, cy, r = 390, 116, 42
    p.append(circle(cx, cy, r, stroke=BORDER_SOFT, sw=8))
    p.append(circle(cx, cy, r, stroke=CYAN, sw=8,
                    extra=' pathLength="100" stroke-dasharray="%.1f 100" stroke-linecap="round" '
                          'transform="rotate(-90 %d %d)"' % (share, cx, cy)))
    p.append(text(cx, cy + 5, "%.1f%%" % share, 16, TEXT, "bold", anchor="middle"))
    p.append(text(cx, cy + 19, "original", 10, MUTED, anchor="middle"))
    p.append(text(cx, 182, "Original repository share", 10, MUTED, anchor="middle"))
    p.append("</svg>\n")
    return "".join(p)


# ---------------------------------------------------------------- languages

def language_counts(repos):
    counts = {}
    for r in repos:
        if r.get("fork"):
            continue
        lang = r.get("language")
        if lang:
            counts[lang] = counts.get(lang, 0) + 1
    return counts


def langs_card(repos):
    w, h = 495, 195
    counts = language_counts(repos)
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:6]
    total = sum(counts.values()) or 1
    p = [svg_open(w, h, "Top programming languages card for " + OWNER), frame(w, h)]
    p.append(text(25, 35, "Top Languages", 16, CYAN, "bold"))
    p.append(text(470, 35, "non-fork repositories", 11, MUTED, anchor="end"))
    p.append(line(25, 48, 470, 48))
    if not ranked:
        p.append(text(25, 90, "No language data", 12, MUTED))
    y = 74
    for i, (lang, count) in enumerate(ranked):
        pct = count / total * 100
        color = LANG_COLOR.get(lang, RANK_COLORS[i % len(RANK_COLORS)])
        p.append(circle(30, y - 4, 4.5, fill=color))
        p.append(text(42, y, lang, 12, TEXT))
        p.append(rect(150, y - 8, 250, 8, fill=BORDER, rx=4))
        p.append(rect(150, y - 8, round(max(4.0, 250 * pct / 100), 1), 8, fill=color, rx=4))
        p.append(text(470, y, "%.1f%%" % pct, 12, MUTED, anchor="end"))
        y += 22
    p.append("</svg>\n")
    return "".join(p)


# ---------------------------------------------------------------- trophies

def trophies_card(user, repos):
    w, h = 900, 220
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    forks = sum(r.get("forks_count", 0) for r in repos)
    langs = set(language_counts(repos))
    created = (user.get("created_at") or "")[:10]
    tiles = [
        (icon_star, "Stars earned", fmt_int(stars), BLUE),
        (icon_repo, "Public repositories", fmt_int(user["public_repos"]), CYAN),
        (icon_code, "Languages", fmt_int(len(langs)), GREEN),
        (icon_fork, "Forks received", fmt_int(forks), PURPLE),
        (icon_user, "Followers", fmt_int(user["followers"]), BLUE),
        (icon_cal, "Member since", created, CYAN),
    ]
    cols, rows = [25, 310, 595], [64, 142]
    p = [svg_open(w, h, "Profile trophy cards for " + OWNER), frame(w, h)]
    p.append(text(25, 35, "Profile Trophies", 16, CYAN, "bold"))
    p.append(text(875, 35, "public GitHub data", 11, MUTED, anchor="end"))
    p.append(line(25, 48, 875, 48))
    for idx, (icon, title, value, color) in enumerate(tiles):
        x, y = cols[idx % 3], rows[idx // 3]
        p.append(rect(x, y, 270, 68, fill=PANEL, stroke=BORDER, rx=8))
        p.append(rect(x + 1, y + 12, 3, 44, fill=color, rx=1.5))
        p.append(circle(x + 40, y + 34, 17, fill=BG, stroke=BORDER_SOFT, sw=1))
        p.append(icon(x + 40, y + 34, color))
        p.append(text(x + 70, y + 26, title, 11, MUTED))
        p.append(text(x + 70, y + 52, value, 20 if len(value) < 12 else 15, color, "bold"))
    p.append("</svg>\n")
    return "".join(p)


# ---------------------------------------------------------------- metrics

def metrics_card(user, repos):
    w, h = 900, 300
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    forks = sum(r.get("forks_count", 0) for r in repos)
    rows = [
        ("Public repositories", fmt_int(user["public_repos"]), BLUE),
        ("Total stars", fmt_int(stars), CYAN),
        ("Forks received", fmt_int(forks), GREEN),
        ("Followers", fmt_int(user["followers"]), PURPLE),
        ("Following", fmt_int(user["following"]), BLUE),
        ("Member since", (user.get("created_at") or "")[:10], CYAN),
    ]
    p = [svg_open(w, h, "GitHub metrics for " + OWNER), frame(w, h)]
    p.append(window_chrome(w, h, "amine@cachyos: ~/metrics"))
    p.append(text(25, 70, OWNER + " \u00b7 GitHub metrics", 18, CYAN, "bold"))
    p.append(text(25, 92, "Source: GitHub REST API \u00b7 generated by scripts/generate_cards.py", 12, MUTED))
    for i, (label, value, color) in enumerate(rows):
        x = 25 + (i % 2) * 440
        y = 126 + (i // 2) * 52
        p.append(rect(x, y, 420, 40, fill=PANEL, stroke=BORDER, rx=6))
        p.append(circle(x + 18, y + 20, 4, fill=color))
        p.append(text(x + 32, y + 25, label, 13, TEXT))
        p.append(text(x + 402, y + 25, value, 14, color, "bold", anchor="end"))
    p.append("</svg>\n")
    return "".join(p)


# ---------------------------------------------------------------- waka summary

def waka_summary(user, repos, contrib):
    w, h = 900, 220
    tiles = [
        ("Contributions", fmt_int(contrib["total"]), CYAN),
        ("Commits", fmt_int(contrib["commits"]), BLUE),
        ("Pull requests", fmt_int(contrib["prs"]), GREEN),
        ("Issues", fmt_int(contrib["issues"]), PURPLE),
    ]
    p = [svg_open(w, h, "Coding activity summary for " + OWNER), frame(w, h)]
    p.append(window_chrome(w, h, "amine@cachyos: ~/activity"))
    p.append(text(25, 64, "Coding activity \u00b7 GitHub, last 12 months", 14, CYAN, "bold"))
    for i, (label, value, color) in enumerate(tiles):
        x = 25 + i * 217
        p.append(rect(x, 80, 200, 64, fill=PANEL, stroke=BORDER, rx=8))
        p.append(text(x + 16, 101, label.upper(), 10, MUTED))
        p.append(text(x + 16, 129, value, 22, color, "bold"))
    p.append(text(25, 172, "Languages", 12, MUTED))
    x = 110
    for i, (lang, _) in enumerate(sorted(language_counts(repos).items(), key=lambda kv: (-kv[1], kv[0]))[:6]):
        cw = len(lang) * 7.2 + 26
        color = LANG_COLOR.get(lang, RANK_COLORS[i % len(RANK_COLORS)])
        p.append(rect(x, 160, round(cw, 1), 22, fill=PANEL, stroke=BORDER_SOFT, rx=11))
        p.append(circle(x + 11, 171, 4, fill=color))
        p.append(text(x + 20, 175, lang, 11, TEXT))
        x += cw + 8
    p.append(text(25, 204, "Environment: CachyOS (Arch-based) \u00b7 KDE Plasma \u00b7 fish \u00b7 Konsole \u00b7 Neovim",
                  12, MUTED))
    p.append("</svg>\n")
    return "".join(p)


# ---------------------------------------------------------------- contribution snake

def snake_svg(contrib):
    w, h = 900, 200
    x0, y0, cell, pitch = 25, 62, 12, 16
    weeks = contrib["weeks"]
    counts = [d["contributionCount"] for wk in weeks for d in wk["contributionDays"]]
    nonzero = sorted(c for c in counts if c > 0)

    def quantile(q):
        return nonzero[min(len(nonzero) - 1, int(q * len(nonzero)))] if nonzero else 0

    t1, t2, t3 = quantile(0.25), quantile(0.5), quantile(0.75)

    def level(c):
        if c <= 0:
            return 0
        if c <= t1:
            return 1
        if c <= t2:
            return 2
        if c <= t3:
            return 3
        return 4

    shade = {1: (BLUE, 0.35), 2: (BLUE, 0.6), 3: (CYAN, 0.7), 4: (CYAN, 1.0)}
    empty_d = []
    level_d = {lv: [] for lv in shade}
    for wi, wk in enumerate(weeks):
        for d in wk["contributionDays"]:
            x = x0 + wi * pitch
            y = y0 + d["weekday"] * pitch
            seg = "M%d %dh%dv%dh-%dz" % (x, y, cell, cell, cell)
            lv = level(d["contributionCount"])
            (empty_d if lv == 0 else level_d[lv]).append(seg)
    p = [svg_open(w, h, "Contribution graph for " + OWNER), frame(w, h)]
    p.append("  <style>\n    .head { animation: head-pulse 2s ease-in-out infinite; }\n"
             "    @keyframes head-pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }\n"
             + REDUCED + "  </style>\n")
    p.append(text(25, 35, "Contribution Graph", 16, CYAN, "bold"))
    p.append(text(875, 35, "%s contributions in the last 12 months" % fmt_int(contrib["total"]),
                  12, MUTED, anchor="end"))
    p.append(line(25, 46, 875, 46))
    p.append('  <path d="%s" fill="%s" />\n' % ("".join(empty_d), PANEL))
    for lv in (1, 2, 3, 4):
        color, op = shade[lv]
        if level_d[lv]:
            p.append('  <path d="%s" fill="%s" fill-opacity="%s" />\n' % ("".join(level_d[lv]), color, op))
    pts = []
    for wi in range(len(weeks)):
        row = min(6.0, max(0.0, 3.0 + 2.4 * math.sin(wi * 0.42)))
        pts.append((x0 + wi * pitch + cell / 2, y0 + row * pitch + cell / 2))
    p.append('  <polyline points="%s" fill="none" stroke="%s" stroke-width="3" stroke-linejoin="round" '
             'stroke-linecap="round" opacity="0.9" />\n'
             % (" ".join("%.1f,%.1f" % pt for pt in pts), CYAN))
    hx, hy = pts[-1]
    p.append(circle(round(hx, 1), round(hy, 1), 4.5, fill=GREEN, extra=' class="head"'))
    p.append(text(25, 190, "Decorative snake path \u00b7 source: GitHub contribution calendar", 10, MUTED))
    p.append(text(730, 190, "Less", 10, MUTED))
    for i, lv in enumerate(range(5)):
        sx = 764 + i * 14
        if lv == 0:
            p.append(rect(sx, 182, 10, 10, fill=PANEL, rx=2))
        else:
            color, op = shade[lv]
            p.append(rect(sx, 182, 10, 10, fill=color, rx=2, extra=' fill-opacity="%s"' % op))
    p.append(text(836, 190, "More", 10, MUTED))
    p.append("</svg>\n")
    return "".join(p)


# ---------------------------------------------------------------- output

FRAME_RECT = re.compile(r'(<rect )(x="0" y="0" width="\d+" height="\d+" rx="8")')


def add_motion(name, content):
    """Add the entrance animation and ambient rules to a generated card.

    The card body is wrapped in <g class="enter">, which fades and slides in
    when the image renders. Ambient rules are limited to the card frame (pins
    and summary cards) or to the card's own style block (typing, snake).
    Every card keeps a fully visible base state.
    """
    rules = ""
    if name.startswith("pin-") or name in FRAME_FILES:
        content, n = FRAME_RECT.subn(r'\1class="frame" \2', content, count=1)
        if n != 1:
            raise DataError("frame rect not found in %s" % name)
        rules = FRAME_RULE
    head, rest = content.split("\n", 1)
    inner = ""
    m = re.search(r"  <style>\n(.*?)  </style>\n", rest, re.S)
    if m:
        inner = m.group(1).replace(REDUCED, "")
        rest = rest[:m.start()] + rest[m.end():]
    style = "  <style>\n" + ENTER_CSS + rules + inner + REDUCED + "  </style>\n"
    body, tail = rest.rsplit("</svg>", 1)
    return head + "\n" + style + '  <g class="enter">\n' + body + "  </g>\n</svg>" + tail


def write(name, content):
    content = add_motion(name, content)
    if "<fill in" in content.lower() or "&lt;fill" in content.lower():
        raise DataError("placeholder text found in %s" % name)
    path = os.path.join(ASSETS, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    print("wrote", os.path.relpath(path, ROOT))


def main():
    os.makedirs(ASSETS, exist_ok=True)
    try:
        user, repos, by_name = fetch_profile()
    except DataError as exc:
        print("error: %s; no files were changed" % exc, file=sys.stderr)
        return 1
    contrib = fetch_contributions()

    for name in PIN_REPOS:
        slug = name.lower().replace("_", "-")
        write("pin-%s.svg" % slug, pin_card(by_name[name.lower()]))

    write("typing.svg", typing_svg())
    write("stats.svg", stats_card(user, repos))
    write("langs.svg", langs_card(repos))
    write("trophies.svg", trophies_card(user, repos))
    write("metrics.svg", metrics_card(user, repos))
    if contrib:
        write("waka-summary.svg", waka_summary(user, repos, contrib))
        write("contribution-snake.svg", snake_svg(contrib))
    print("done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
