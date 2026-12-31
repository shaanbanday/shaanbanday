#!/usr/bin/env python3
"""Draw a pie chart of my GitHub languages as SVG (light and dark).

Each language is sized by how many of my public repos use it, not by code count,
so one huge file can't take over the chart.

Standard library only. Needs a GITHUB_TOKEN environment variable.
If anything goes wrong it exits before writing, so the last good chart stays up.
"""
import json
import math
import os
import urllib.request
from html import escape
from pathlib import Path

# ---- Settings ---------------------------------------------------------------
USERNAME = "shaanbanday"
HIDE_LANGUAGES = set()  # e.g. {"Java", "HTML"}
HIDE_REPOS = {"shaanbanday", "shaanbanday.github.io"}  # this repo and my website
MAX_SLICES = 11  # anything past this is grouped into "Other"

# Language: (light mode, dark mode). Languages not listed use GitHub's colour.
COLORS = {
    "Java": ("#f47230", "#e76624"),
    "MATLAB": ("#257de0", "#338ced"),
    "Python": ("#f2a600", "#d28e05"),
    "C++": ("#00b894", "#00a888"),
    "Scilab": ("#ec4647", "#eb6263"),
    "Brainfuck": ("#5f6670", "#8b929c"),
    "C": ("#6a4ce2", "#9887ef"),
    "HTML": ("#8a5a2b", "#a9743f"),
    "HolyC": ("#3fb4e0", "#4fc0ea"),
    "PLpgSQL": ("#008a17", "#0aac23"),
    "TypeScript": ("#ee7fac", "#e24d8b"),
    "Other": ("#b4bac2", "#565d66"),
}
CAPTION = "By number of repos using each language"
THEMES = {
    "light": {"bg": "#ffffff", "border": "#d1d9e0", "ink": "#1f2328", "muted": "#59636e"},
    "dark": {"bg": "#0d1117", "border": "#3d444d", "ink": "#f0f6fc", "muted": "#9198a1"},
}
OUT_DIR = Path(__file__).resolve().parent.parent / "assets"
# -----------------------------------------------------------------------------

QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER,
                 isFork: false, privacy: PUBLIC) {
      pageInfo { hasNextPage endCursor }
      nodes { name languages(first: 100) { edges { node { name color } } } }
    }
  }
}"""


def fetch_repos():
    repos, cursor = [], None
    while True:
        body = json.dumps({"query": QUERY, "variables": {"login": USERNAME, "cursor": cursor}})
        request = urllib.request.Request(
            "https://api.github.com/graphql",
            data=body.encode(),
            headers={
                "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                "User-Agent": "top-langs-chart",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
        if result.get("errors"):
            raise SystemExit(f"GitHub API error: {result['errors']}")
        page = result["data"]["user"]["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return repos
        cursor = page["pageInfo"]["endCursor"]


def count_languages(repos):
    """Return [(language, repo_count, github_colour)], most used first."""
    counts, github_colors = {}, {}
    for repo in repos:
        if repo["name"] in HIDE_REPOS:
            continue
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name not in HIDE_LANGUAGES:
                counts[name] = counts.get(name, 0) + 1
                github_colors[name] = edge["node"]["color"] or "#8b929c"
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    if len(ranked) > MAX_SLICES:
        rest = sum(count for _, count in ranked[MAX_SLICES - 1:])
        ranked = ranked[:MAX_SLICES - 1] + [("Other", rest)]
    return [(name, count, github_colors.get(name)) for name, count in ranked]


def slice_path(cx, cy, r, start, end):
    """A pie slice from start to end, as fractions of a turn clockwise from 12."""
    if end - start > 0.9999:  # one language only: an arc can't draw a full circle
        return f"M{cx},{cy - r}A{r},{r} 0 1 1 {cx - 0.01},{cy - r}Z"
    (x1, y1), (x2, y2) = (
        (cx + r * math.sin(2 * math.pi * t), cy - r * math.cos(2 * math.pi * t))
        for t in (start, end)
    )
    large = int(end - start > 0.5)
    return f"M{cx},{cy}L{x1:.2f},{y1:.2f}A{r},{r} 0 {large} 1 {x2:.2f},{y2:.2f}Z"


def draw(languages, mode):
    theme = THEMES[mode]
    total = sum(count for _, count, _ in languages)
    row, pad, radius = 24, 24, 100
    height = max(2 * radius, row * len(languages)) + 2 * pad
    width, cx, cy = 480, pad + radius, height / 2
    caption_y = height + 2
    height += 24
    legend_x, legend_y = 272, cy - row * len(languages) / 2

    slices, legend, summary, start = [], [], [], 0.0
    for i, (name, count, github_color) in enumerate(languages):
        share = count / total
        color = COLORS[name][mode == "dark"] if name in COLORS else github_color
        percent = f"{share:.1%}"
        label = escape(name)
        summary.append(f"{label} {percent}")
        slices.append(
            f'<path d="{slice_path(cx, cy, radius, start, start + share)}" fill="{color}"/>'
        )
        y = legend_y + row * i + row / 2
        legend.append(
            f'<rect x="{legend_x}" y="{y - 6}" width="12" height="12" rx="3" fill="{color}"/>'
            f'<text x="{legend_x + 22}" y="{y + 5}" fill="{theme["ink"]}">{label}</text>'
            f'<text x="{width - pad}" y="{y + 5}" fill="{theme["muted"]}" '
            f'text-anchor="end">{percent}</text>'
        )
        start += share

    newline = "\n"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="t">
<title id="t">Programming languages: {", ".join(summary)}</title>
<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" fill="{theme["bg"]}" stroke="{theme["border"]}"/>
<g stroke="{theme["bg"]}" stroke-width="2" stroke-linejoin="round">
{newline.join(slices)}
</g>
<g font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif" font-count="14">
{newline.join(legend)}
<text x="{width / 2}" y="{caption_y}" fill="{theme["muted"]}" font-size="12" text-anchor="middle">{escape(CAPTION)}</text>
</g>
</svg>
"""


def main():
    languages = count_languages(fetch_repos())
    if not languages:
        raise SystemExit("No languages found; keeping the existing chart.")
    charts = {mode: draw(languages, mode) for mode in THEMES}
    OUT_DIR.mkdir(exist_ok=True)
    for mode, svg in charts.items():
        (OUT_DIR / f"top-langs-{mode}.svg").write_text(svg, encoding="utf-8")
    total = sum(count for _, count, _ in languages)
    for name, count, _ in languages:
        print(f"{name:<12}{count:>4}  {count / total:.1%}")


if __name__ == "__main__":
    main()
