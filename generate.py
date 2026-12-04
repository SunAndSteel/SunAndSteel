
import os
import json
import urllib.request
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from pathlib import Path

API_URL = "https://api.github.com/graphql"
TOKENS = ["PERSONAL_TOKEN", "WORK_TOKEN"]
OUTPUT_FILE = "contributions.svg"

now = datetime.now(timezone.utc)
end = now.date()
start = end - timedelta(days=364)

query = """
query($from: DateTime!, $to: DateTime!) {
  viewer {
    login
    contributionsCollection(from: $from, to: $to) {
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

counts = defaultdict(int)
accounts = set()

for name in TOKENS:
    token = os.environ.get(name)

    if not token:
        raise RuntimeError(f"Missing secret: {name}")

    payload = {
        "query": query,
        "variables": {
            "from": f"{start}T00:00:00Z",
            "to": now.strftime("%Y-%m-%dT%H:%M:%SZ")
        }
    }

    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "Contribution-Graph"
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)

    if result.get("errors"):
        raise RuntimeError(
            json.dumps(result["errors"], indent=2)
        )

    viewer = result["data"]["viewer"]
    login = viewer["login"]

    if login in accounts:
        raise RuntimeError(
            "Both tokens belong to the same account."
        )

    accounts.add(login)

    collection = viewer["contributionsCollection"]
    calendar = collection["contributionCalendar"]

    print(
        f'{login}: '
        f'{calendar["totalContributions"]} contributions'
    )

    print(
        f'Restricted contributions: '
        f'{collection["restrictedContributionsCount"]}'
    )

    for week in calendar["weeks"]:
        for day in week["contributionDays"]:
            counts[day["date"]] += day["contributionCount"]

days = [
    start + timedelta(days=i)
    for i in range(365)
]

total = sum(
    counts[day.isoformat()]
    for day in days
)

maximum = max(
    (counts[day.isoformat()] for day in days),
    default=0
)

print(f"Combined contributions: {total}")

BACKGROUND = "#0d1117"
BORDER = "#30363d"
TEXT = "#e6edf3"
MUTED = "#8b949e"

COLORS = [
    "#161b22",
    "#0e4429",
    "#006d32",
    "#26a641",
    "#39d353"
]

WIDTH = 800
HEIGHT = 184
CELL = 11
STEP = 14
LEFT = 42
TOP = 52

offset = (start.weekday() + 1) % 7

MONTHS = [
    "Jan", "Feb", "Mar", "Apr",
    "May", "Jun", "Jul", "Aug",
    "Sep", "Oct", "Nov", "Dec"
]

def get_color(count):
    if count == 0:
        return COLORS[0]

    ratio = count / max(maximum, 1)

    if ratio <= 0.25:
        return COLORS[1]
    if ratio <= 0.50:
        return COLORS[2]
    if ratio <= 0.75:
        return COLORS[3]

    return COLORS[4]

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" '
    f'width="{WIDTH}" height="{HEIGHT}" '
    f'viewBox="0 0 {WIDTH} {HEIGHT}">',

    '<style>'
    'text { font-family: -apple-system, '
    'BlinkMacSystemFont, Segoe UI, sans-serif; }'
    '</style>',

    f'<rect width="{WIDTH}" height="{HEIGHT}" '
    f'rx="6" fill="{BACKGROUND}"/>',

    f'<text x="12" y="21" fill="{TEXT}" '
    f'font-size="14" font-weight="500">'
    f'{total:,} contributions in the last year'
    '</text>',

    f'<rect x="1" y="29" width="{WIDTH - 2}" '
    f'height="{HEIGHT - 30}" rx="6" '
    f'fill="none" stroke="{BORDER}"/>'
]

for label, row in [
    ("Mon", 1),
    ("Wed", 3),
    ("Fri", 5)
]:
    y = TOP + row * STEP + 9

    svg.append(
        f'<text x="9" y="{y}" '
        f'fill="{MUTED}" font-size="10">'
        f'{label}</text>'
    )

last_month_x = -100

for i, day in enumerate(days):
    index = i + offset
    week = index // 7
    weekday = index % 7
    x = LEFT + week * STEP
    y = TOP + weekday * STEP
    count = counts[day.isoformat()]
    color = get_color(count)

    svg.append(
        f'<rect x="{x}" y="{y}" '
        f'width="{CELL}" height="{CELL}" '
        f'rx="2" fill="{color}" '
        f'stroke="#ffffff" stroke-opacity="0.05">'
        f'<title>{day.isoformat()}: '
        f'{count} contributions</title>'
        '</rect>'
    )

    if i == 0 or day.day == 1:
        if x - last_month_x >= 28:
            svg.append(
                f'<text x="{x}" y="{TOP - 7}" '
                f'fill="{MUTED}" font-size="10">'
                f'{MONTHS[day.month - 1]}</text>'
            )

            last_month_x = x

svg.append(
    f'<text x="{LEFT}" y="171" '
    f'fill="{MUTED}" font-size="10">'
    'Contributions'
    '</text>'
)

legend_x = WIDTH - 130
legend_y = 161

svg.append(
    f'<text x="{legend_x - 25}" '
    f'y="{legend_y + 9}" '
    f'fill="{MUTED}" font-size="10">Less</text>'
)

for i, color in enumerate(COLORS):
    svg.append(
        f'<rect x="{legend_x + i * STEP}" '
        f'y="{legend_y}" '
        f'width="{CELL}" height="{CELL}" '
        f'rx="2" fill="{color}"/>'
    )

svg.append(
    f'<text x="{legend_x + 5 * STEP + 3}" '
    f'y="{legend_y + 9}" '
    f'fill="{MUTED}" font-size="10">More</text>'
)

svg.append("</svg>")

Path(OUTPUT_FILE).write_text(
    "\n".join(svg),
    encoding="utf-8"
)

print(f"Successfully generated {OUTPUT_FILE}")
