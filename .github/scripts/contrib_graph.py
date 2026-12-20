"""Render the last year of GitHub contributions as a 3D skyline card, dark and light.

Each day is a tower whose height grows with that day's contributions (square-root scale),
colored with GitHub's own contribution levels so it matches the graph on the profile.

Usage: GITHUB_TOKEN=... GH_USER=areebhirani-beep python3 contrib_graph.py <out_dir>
Standard library only, so the workflow needs no install step.
"""

import json
import math
import os
import sys
import urllib.request
from datetime import date

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}
"""

LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
THEMES = {
    "dark": {
        "card": "#0d1117", "border": "#30363d", "text": "#e6edf3", "muted": "#8b949e",
        "accent": "#3fb950", "cells": ["#21262d", "#0e4429", "#006d32", "#26a641", "#39d353"],
    },
    "light": {
        "card": "#ffffff", "border": "#d0d7de", "text": "#1f2328", "muted": "#59636e",
        "accent": "#1a7f37", "cells": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
    },
}
FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
WIDTH, PAD = 880, 24
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
NAME = "areeb hirani"


def shade(hexcolor, f):
    r, g, b = (int(hexcolor[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c * f))) for c in (r, g, b))


def fmt_day(iso):
    d = date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}"


def month_starts(weeks):
    out, prev = [], None
    for i, w in enumerate(weeks):
        m = date.fromisoformat(w["contributionDays"][0]["date"]).month
        if m != prev:
            out.append((i, MONTHS[m - 1]))
            prev = m
    if len(out) > 1 and out[1][0] - out[0][0] < 3:
        out.pop(0)
    return out


def head(t, total, height, extra_css="", right=None):
    noun = "contribution" if total == 1 else "contributions"
    right = right or f"{total:,} {noun} in the last year"
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{NAME}, {right}">',
        f"<title>{NAME}, {right}</title>",
        "<style>" + extra_css + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>",
        f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>',
        f'<text x="{PAD}" y="42" font-family="{FONT}" font-size="20" font-weight="600" fill="{t["text"]}">{NAME}</text>',
        f'<text x="{WIDTH - PAD}" y="41" font-family="{FONT}" font-size="12" fill="{t["muted"]}" text-anchor="end">{right}</text>',
    ]


def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    if "errors" in data:
        sys.exit(f"graphql error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def skyline(cal, theme):
    t = THEMES[theme]
    weeks, total = cal["weeks"], cal["totalContributions"]
    days = [d for w in weeks for d in w["contributionDays"]]
    peak = max(d["contributionCount"] for d in days) or 1
    best = max(days, key=lambda d: d["contributionCount"])
    last = days[-1]["date"]
    H = 262
    dx, dy = 8.0, 5.5
    p = (WIDTH - 2 * PAD - 7 * dx) / len(weeks)
    x0, y0 = PAD, H - 40
    a = 0.08
    zmax = 92

    def P(i, j, z):
        return (x0 + i * p + j * dx, y0 - j * dy - z)

    def poly(pts, fill, cls=""):
        s = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        return f'<polygon points="{s}" fill="{fill}"{cls}/>'

    css = (".t{transform-box:fill-box;transform-origin:50% 100%;animation:rise .7s cubic-bezier(.2,.8,.2,1) both}"
           "@keyframes rise{from{transform:scaleY(0)}to{transform:none}}"
           ".now{animation:pulse 2.2s ease-in-out infinite}@keyframes pulse{50%{opacity:.35}}")
    out = head(t, total, H, css)
    cells = {}
    for i, w in enumerate(weeks):
        for d in w["contributionDays"]:
            j = date.fromisoformat(d["date"]).isoweekday() % 7
            cells[(i, j)] = d
    best_top = None
    for j in range(6, -1, -1):
        for i in range(len(weeks)):
            d = cells.get((i, j))
            if not d:
                continue
            c = d["contributionCount"]
            lvl = LEVELS.index(d["contributionLevel"])
            col = t["cells"][lvl]
            z = 1.5 if c == 0 else 3 + zmax * math.sqrt(c / peak)
            i0, i1, j0, j1 = i + a, i + 1 - a, j + a, j + 1 - a
            top = [P(i0, j0, z), P(i1, j0, z), P(i1, j1, z), P(i0, j1, z)]
            front = [P(i0, j0, 0), P(i1, j0, 0), P(i1, j0, z), P(i0, j0, z)]
            right = [P(i1, j0, 0), P(i1, j1, 0), P(i1, j1, z), P(i1, j0, z)]
            tip = f"<title>{c} on {d['date']}</title>"
            if c == 0:
                out.append(f"<g>{tip}{poly(front, shade(col, .8))}{poly(top, col)}</g>")
                continue
            now = ' class="now"' if d["date"] == last else ""
            out.append(
                f'<g class="t" style="animation-delay:{i * .014 + (6 - j) * .02:.3f}s">{tip}'
                f'{poly(front, shade(col, .78))}{poly(right, shade(col, .6))}{poly(top, col, now)}</g>'
            )
            if d is best:
                best_top = P(i + .5, j + .5, z)
    for i, name in month_starts(weeks):
        x, y = P(i, 0, 0)
        out.append(f'<text x="{x:.1f}" y="{y + 20:.1f}" font-family="{FONT}" font-size="11" fill="{t["muted"]}">{name}</text>')
    if best_top:
        bx, by = best_top
        out.append(f'<line x1="{bx:.1f}" y1="{by - 4:.1f}" x2="{bx:.1f}" y2="{by - 16:.1f}" stroke="{t["muted"]}" stroke-width="1"/>')
        out.append(f'<text x="{bx:.1f}" y="{by - 21:.1f}" font-family="{FONT}" font-size="11" fill="{t["muted"]}" '
                   f'text-anchor="middle">best day · {best["contributionCount"]} on {fmt_day(best["date"])}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "dist"
    login = os.environ.get("GH_USER", "areebhirani-beep")
    cal = fetch(login, os.environ["GITHUB_TOKEN"])
    os.makedirs(out_dir, exist_ok=True)
    for theme in THEMES:
        with open(os.path.join(out_dir, f"graph-{theme}.svg"), "w") as f:
            f.write(skyline(cal, theme))
    print(f"{cal['totalContributions']} contributions, {len(cal['weeks'])} weeks -> {out_dir}")


if __name__ == "__main__":
    main()
