"""Refresh public GitHub activity assets and the README snapshot.

Uses only the standard library. The workflow's repository-scoped token
is used for the contribution calendar; public events are a labeled fallback.
No repository contents or private repository names are collected.
"""
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
import json
import os
import re
import sys
import urllib.error
import urllib.request

LOGIN = "aditii0201"
ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
STYLE = """<style>
.panel{fill:#f1f6fb;stroke:#c9d9e7}.primary{fill:#10243b}.secondary{fill:#435d72}.accent{fill:#087f81}.line{stroke:#087f81}
.c0{fill:#dce6ec}.c1{fill:#9dd9ca}.c2{fill:#58bfa8}.c3{fill:#209c89}.c4{fill:#08736c}
@media(prefers-color-scheme:dark){.panel{fill:#101e30;stroke:#31475b}.primary{fill:#f1f6fb}.secondary{fill:#a9c0d4}.accent{fill:#68e0d5}.line{stroke:#68e0d5}.c0{fill:#253649}.c1{fill:#185c59}.c2{fill:#1a8278}.c3{fill:#36b7a3}.c4{fill:#75e4d9}}
.trail{animation:travel 30s linear infinite}
@keyframes travel{from{stroke-dashoffset:24}to{stroke-dashoffset:-1000}}
@media(prefers-reduced-motion:reduce){.trail{animation:none}}
</style>"""


def request(url, payload=None, token=None):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "personal-profile-refresh",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode() if payload is not None else None,
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def get_activity(token):
    user = request("https://api.github.com/users/" + LOGIN)
    metrics = {"Public repositories": user["public_repos"], "Followers": user["followers"]}
    query = """query($login:String!) {
      user(login:$login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }"""
    if token:
        try:
            result = request("https://api.github.com/graphql",
                             {"query": query, "variables": {"login": LOGIN}}, token)
            if result.get("errors"):
                raise ValueError("Contribution calendar unavailable")
            calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            weeks = [[(d["date"], d["contributionCount"]) for d in w["contributionDays"]]
                     for w in calendar["weeks"]]
            metrics["Contributions"] = calendar["totalContributions"]
            return metrics, weeks, "GitHub contribution calendar (past year)", "contributions"
        except (urllib.error.URLError, ValueError, KeyError, TypeError) as exc:
            print("Calendar unavailable; using public event activity:", type(exc).__name__, file=sys.stderr)

    # Public REST events are recent events, not a complete contribution history.
    counts = {}
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=89)
    for page in range(1, 4):
        events = request(
            f"https://api.github.com/users/{LOGIN}/events/public?per_page=100&page={page}"
        )
        for event in events:
            day = event["created_at"][:10]
            if start.isoformat() <= day <= today.isoformat():
                counts[day] = counts.get(day, 0) + 1
        if len(events) < 100:
            break
    first = start - timedelta(days=(start.weekday() + 1) % 7)
    weeks = []
    for offset in range(0, (today-first).days+1, 7):
        week = []
        for i in range(7):
            d = first + timedelta(days=offset+i)
            if start <= d <= today:
                week.append((d.isoformat(), counts.get(d.isoformat(), 0)))
        weeks.append(week)
    metrics["Recent public events"] = sum(counts.values())
    return metrics, weeks, "Recent public events (up to 90 days; incomplete history)", "events"


def frame(title, width, height):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">'
            f'<title id="title">{escape(title)}</title>{STYLE}'
            f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="18" class="panel"/>'
            '<g font-family="Arial,Helvetica,sans-serif">')


def stats_svg(metrics, label):
    parts = [frame("GitHub activity statistics", 920, 165),
             '<text x="28" y="35" class="primary" font-size="21" font-weight="700">GitHub activity</text>',
             f'<text x="28" y="55" class="secondary" font-size="12">{escape(label)}</text>']
    for i, (name, value) in enumerate(metrics.items()):
        x = 28 + i * 295
        parts.append(f'<text x="{x}" y="104" class="accent" font-size="35" font-weight="700">{value:,}</text>')
        parts.append(f'<text x="{x}" y="128" class="secondary" font-size="14">{escape(name)}</text>')
    return "".join(parts) + "</g></svg>\n"


def snake_svg(weeks, label, kind):
    width, height = 920, 194
    parts = [frame("Contribution activity snake", width, height),
             '<text x="26" y="28" class="primary" font-size="18" font-weight="700">Contribution activity</text>',
             f'<text x="26" y="48" class="secondary" font-size="12">{escape(label)}</text>']
    if not weeks:
        raise ValueError("No activity weeks returned")
    dx = min(16, 868 / len(weeks))
    cell = min(12, dx - 2)
    x0, y0 = 27, 64
    peak = max((count for week in weeks for _, count in week), default=0)
    for col, week in enumerate(weeks):
        for day, count in week:
            row = (date.fromisoformat(day).weekday() + 1) % 7
            level = 0 if count == 0 else min(4, 1 + (3 * count // max(1, peak)))
            x, y = x0 + col * dx, y0 + row * 14
            parts.append(f'<rect x="{x:.2f}" y="{y}" width="{cell:.2f}" height="12" rx="2" class="c{level}">'
                         f'<title>{escape(day)}: {count} {kind}</title></rect>')
    left, right = x0 + cell/2, x0 + (len(weeks)-1)*dx + cell/2
    path = f"M{left:.2f} {y0+6}"
    for row in range(7):
        target = right if row % 2 == 0 else left
        path += f"H{target:.2f}"
        if row < 6:
            path += f"V{y0+6+(row+1)*14}"
    parts.append(f'<path d="{path}" class="line trail" fill="none" stroke-width="4" '
                 'stroke-linecap="round" stroke-linejoin="round" pathLength="1000" stroke-dasharray="24 976"/>')
    parts.append('<text x="26" y="180" class="secondary" font-size="11">Animated activity overlay · Dark and light themes</text>')
    return "".join(parts) + "</g></svg>\n"


def main():
    metrics, weeks, label, kind = get_activity(os.environ.get("GITHUB_TOKEN"))
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "github-stats.svg").write_text(stats_svg(metrics, label), encoding="utf-8")
    (ASSETS / "contribution-snake.svg").write_text(snake_svg(weeks, label, kind), encoding="utf-8")
    readme = ROOT / "README.md"
    content = readme.read_text(encoding="utf-8")
    snapshot = "**Activity snapshot:** " + " · ".join(f"{value:,} {name.lower()}" for name, value in metrics.items())
    snapshot += "\n\nSource: " + label + ". Refreshed weekly when data changes."
    new, count = re.subn(r"<!-- ACTIVITY:START -->.*?<!-- ACTIVITY:END -->",
                         lambda _: "<!-- ACTIVITY:START -->\n" + snapshot + "\n<!-- ACTIVITY:END -->",
                         content, flags=re.S)
    if count != 1:
        raise ValueError("Expected one README activity marker block")
    readme.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    main()
