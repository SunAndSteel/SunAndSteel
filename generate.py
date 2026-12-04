
import os
import json
import urllib.request
from datetime import datetime, timedelta, timezone
from collections import defaultdict

colors = [
    "#161b22",
    "#0e4429",
    "#006d32",
    "#26a641",
    "#39d353"
]

now = datetime.now(timezone.utc)
end = now.date()
start = end - timedelta(days=364)

query = """
query($from: DateTime!, $to: DateTime!) {
  viewer {
    contributionsCollection(from: $from, to: $to) {
      commitContributionsByRepository(maxRepositories: 100) {
        contributions(first: 100) {
          nodes {
            occurredAt
            commitCount
          }
        }
      }
    }
  }
}
"""

counts = defaultdict(int)

for name in ["PERSONAL_TOKEN", "WORK_TOKEN"]:
    cursor = start

    while cursor <= end:
        last = min(cursor + timedelta(days=29), end)

        payload = {
            "query": query,
            "variables": {
                "from": f"{cursor}T00:00:00Z",
                "to": f"{last}T23:59:59Z"
            }
        }

        request = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {os.environ[name]}",
                "Content-Type": "application/json"
            }
        )

        with urllib.request.urlopen(request) as response:
            result = json.load(response)

        if result.get("errors"):
            raise RuntimeError("GitHub API query failed")

        collection = result["data"]["viewer"][
            "contributionsCollection"
        ]

        for repo in collection["commitContributionsByRepository"]:
            for node in repo["contributions"]["nodes"]:
                counts[node["occurredAt"][:10]] += node["commitCount"]

        cursor = last + timedelta(days=1)

total = sum(counts.values())

svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" '
    'width="800" height="180" viewBox="0 0 800 180">',
    '<rect width="800" height="180" rx="8" fill="#0d1117"/>',
    f'<text x="20" y="24" fill="#e6edf3" font-size="14" '
    f'font-family="Arial">{total} commits - Personal + Work</text>'
]

for i in range(365):
    day = start + timedelta(days=i)
    index = i + (start.weekday() + 1) % 7

    x = 20 + (index // 7) * 14
    y = 52 + (index % 7) * 14

    count = counts[day.isoformat()]
    level = (
        0 if count == 0 else
        1 if count <= 2 else
        2 if count <= 5 else
        3 if count <= 9 else 4
    )

    svg.append(
        f'<rect x="{x}" y="{y}" width="11" height="11" '
        f'rx="2" fill="{colors[level]}">'
        f'<title>{day}: {count} commits</title></rect>'
    )

    if day.day == 1:
        svg.append(
            f'<text x="{x}" y="44" fill="#8b949e" '
            f'font-size="10" font-family="Arial">'
            f'{day.strftime("%b")}</text>'
        )

svg.append("</svg>")

with open("contributions.svg", "w") as file:
    file.write("".join(svg))
