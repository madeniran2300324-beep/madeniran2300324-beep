"""Draws the flower graph, stats card and languages card as SVGs in assets/."""
import datetime as dt
import json
import math
import os
import urllib.request
from html import escape
from pathlib import Path

HIDE_LANGS = {"CSS"}
BG, BORDER, TEXT, MUTED, ACCENT = "#160a2b", "#3b1d6e", "#e9d5ff", "#a78bca", "#c084fc"
PETALS = ["#7c3aed", "#9d4edd", "#c084fc", "#f0abfc"]
LANG_COLORS = ["#a855f7", "#2dd4bf", "#fbbf24", "#f472b6", "#38bdf8", "#a3e635", "#fb923c", "#e9d5ff"]
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
          "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount contributionLevel } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""


def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-art"})
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise SystemExit(result["errors"])
    return result["data"]["user"]


def text(x, y, value, size=13, color=TEXT, extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" {extra}>{escape(str(value))}</text>'


def card(width, height, title, body):
    heading = text(22, 32, title, 17, ACCENT, 'font-weight="600"')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="Segoe UI, Ubuntu, sans-serif">'
            f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="12" fill="{BG}" stroke="{BORDER}"/>'
            f'{heading}{body}</svg>')


def flower(name, color, scale):
    petals = "".join(
        f'<ellipse cx="0" cy="-4" rx="2.8" ry="3.9" fill="{color}" transform="rotate({i * 72})"/>'
        for i in range(5))
    return f'<g id="{name}"><g transform="scale({scale})">{petals}<circle r="2.1" fill="#fde68a"/></g></g>'


def flower_graph(user):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    defs = "".join(flower(f"f{i + 1}", c, s)
                   for i, (c, s) in enumerate(zip(PETALS, [0.65, 0.76, 0.88, 1.0])))
    style = ("<style>.b{animation:bloom .6s ease-out both}"
             "@keyframes bloom{from{transform:scale(0)}to{transform:scale(1)}}"
             ".s{animation:sway 3s ease-in-out infinite}"
             "@keyframes sway{50%{transform:rotate(36deg)}}"
             "@media (prefers-reduced-motion:reduce){.b,.s{animation:none}}</style>")
    body = [style, f"<defs>{defs}</defs>"]
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        body.append(text(16, 76 + row * 16, label, 11, MUTED))
    last_month, last_label = None, -3
    for w, week in enumerate(calendar["weeks"]):
        x = 56 + w * 16
        first = dt.date.fromisoformat(week["contributionDays"][0]["date"])
        if first.month != last_month:
            if w - last_label >= 3:
                body.append(text(x - 6, 56, first.strftime("%b"), 11, MUTED))
                last_label = w
            last_month = first.month
        for day in week["contributionDays"]:
            y = 72 + day["weekday"] * 16
            level = LEVELS[day["contributionLevel"]]
            if level == 0:
                body.append(f'<circle cx="{x}" cy="{y}" r="2" fill="{BORDER}"/>')
                continue
            bloom = f'<use href="#f{level}"/>'
            if level == 4:
                bloom = f'<g class="s">{bloom}</g>'
            body.append(f'<g transform="translate({x} {y})"><g class="b" '
                        f'style="animation-delay:{w * 0.03:.2f}s">{bloom}</g></g>')
    body.append(text(744, 196, "Less", 11, MUTED))
    body.append(f'<circle cx="782" cy="192" r="2" fill="{BORDER}"/>')
    body += [f'<use href="#f{i}" x="{782 + i * 16}" y="192"/>' for i in range(1, 5)]
    body.append(text(858, 196, "More", 11, MUTED))
    title = f'{calendar["totalContributions"]} contributions in the last year'
    return card(900, 210, title, "".join(body))


def stats_card(user):
    repos = user["repositories"]
    rows = [
        ("Stars earned", sum(r["stargazerCount"] for r in repos["nodes"])),
        ("Contributions (last year)", user["contributionsCollection"]["contributionCalendar"]["totalContributions"]),
        ("Pull requests", user["pullRequests"]["totalCount"]),
        ("Issues", user["issues"]["totalCount"]),
        ("Public repositories", repos["totalCount"]),
        ("Followers", user["followers"]["totalCount"]),
    ]
    body = ""
    for i, (label, value) in enumerate(rows):
        y = 62 + i * 23
        body += text(22, y, f"✿  {label}") + text(368, y, value, 13, ACCENT, 'text-anchor="end" font-weight="700"')
    return card(390, 200, "Margaret's GitHub stats", body)


def streak_card(user):
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    counts = [day["contributionCount"] for week in weeks for day in week["contributionDays"]]
    longest = run = 0
    for count in counts:
        run = run + 1 if count else 0
        longest = max(longest, run)
    if counts and not counts[-1]:  # today isn't over, so it doesn't break the streak
        counts = counts[:-1]
    current = 0
    while current < len(counts) and counts[-1 - current]:
        current += 1
    body = ""
    for x, value, label in ((70, sum(1 for c in counts if c), "Active days"),
                            (195, current, "Current streak"), (320, longest, "Longest streak")):
        body += text(x, 112, value, 30, TEXT, 'text-anchor="middle" font-weight="700"')
        body += text(x, 142, label, 12, ACCENT, 'text-anchor="middle"')
    body += text(195, 180, "In the last year", 11, MUTED, 'text-anchor="middle"')
    return card(390, 200, "GitHub streak", body)


def languages_card(user):
    sizes = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name not in HIDE_LANGS:
                sizes[name] = sizes.get(name, 0) + edge["size"]
    top = sorted(sizes.items(), key=lambda item: item[1], reverse=True)[:8]
    total = sum(size for _, size in top)
    if not total:
        return card(390, 220, "Most used languages", text(22, 120, "No code to count yet 🌱"))
    body, offset, around = "", 0.0, 2 * math.pi * 55
    for i, ((name, size), color) in enumerate(zip(top, LANG_COLORS)):
        part = size / total
        body += (f'<circle cx="300" cy="125" r="55" fill="none" stroke="{color}" stroke-width="22" '
                 f'stroke-dasharray="{part * around:.2f} {around:.2f}" '
                 f'stroke-dashoffset="{-offset * around:.2f}" transform="rotate(-90 300 125)"/>')
        y = 62 + i * 20
        body += f'<circle cx="28" cy="{y - 4}" r="5" fill="{color}"/>'
        body += text(40, y, f"{name}  {part:.1%}", 12)
        offset += part
    return card(390, 220, "Most used languages", body)


if __name__ == "__main__":
    data = fetch(os.environ["USERNAME"], os.environ["GITHUB_TOKEN"])
    out = Path("assets")
    out.mkdir(exist_ok=True)
    for name, draw in (("flowers", flower_graph), ("stats", stats_card), ("streak", streak_card),
                       ("languages", languages_card)):
        (out / f"{name}.svg").write_text(draw(data), encoding="utf-8")
