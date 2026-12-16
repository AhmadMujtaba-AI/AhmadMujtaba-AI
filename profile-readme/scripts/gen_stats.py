"""Generate a live contribution-stats SVG card from the GitHub GraphQL API.

Usage:  GH_TOKEN=... GH_USER=... python scripts/gen_stats.py dist/stats.svg

With a Personal Access Token (scope: read:user) and "Private contributions"
enabled on the profile, the numbers include private-repo activity too.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

TOKEN = os.environ["GH_TOKEN"]
USER = os.environ["GH_USER"]
OUT = sys.argv[1] if len(sys.argv) > 1 else "stats.svg"

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC) { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

req = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
    headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-stats"},
)
with urllib.request.urlopen(req, timeout=30) as r:
    payload = json.load(r)

if "errors" in payload:
    sys.exit(f"GraphQL error: {payload['errors']}")

u = payload["data"]["user"]
cal = u["contributionsCollection"]["contributionCalendar"]
weeks = cal["weeks"]
days = [d for w in weeks for d in w["contributionDays"]]
today = datetime.now(timezone.utc).date().isoformat()
days = [d for d in days if d["date"] <= today]

total = cal["totalContributions"]
active = sum(1 for d in days if d["contributionCount"] > 0)

# streaks
longest = run = 0
for d in days:
    run = run + 1 if d["contributionCount"] > 0 else 0
    longest = max(longest, run)
current = 0
seq = days[:]
if seq and seq[-1]["contributionCount"] == 0:   # today not counted yet
    seq = seq[:-1]
for d in reversed(seq):
    if d["contributionCount"] > 0:
        current += 1
    else:
        break

weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
peak = max(weekly) or 1

# ---------------------------------------------------------------- draw
BG, BORDER, TEXT, MUTED = "#0d1117", "#30363d", "#e6edf3", "#8b949e"
CYAN, PURPLE, GREEN, AMBER = "#36BCF7", "#a371f7", "#3fb950", "#d29922"
SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif"
MONO = "'Fira Code', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"
W, H = 800, 270

metrics = [
    (str(total), "contributions", "last 12 months", CYAN),
    (str(active), "active days", "with at least 1 contribution", PURPLE),
    (f"{current}", "current streak", "days in a row", GREEN),
    (f"{longest}", "longest streak", "days in a row", AMBER),
]

b = f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="14" fill="{BG}" stroke="{BORDER}"/>'
b += (f'<circle cx="28" cy="30" r="4" fill="{GREEN}"><animate attributeName="opacity" values="1;.25;1" dur="2s" repeatCount="indefinite"/></circle>'
      f'<text x="42" y="34.5" font-family="{MONO}" font-size="12.5" fill="{MUTED}">LIVE \u00b7 @{USER}</text>'
      f'<text x="{W-24}" y="34.5" font-family="{MONO}" font-size="12.5" fill="{MUTED}" text-anchor="end">'
      f'{u["repositories"]["totalCount"]} public repos \u00b7 {u["followers"]["totalCount"]} follower{"" if u["followers"]["totalCount"] == 1 else "s"}</text>')

cw = (W - 48) / 4
for i, (val, label, sub, col) in enumerate(metrics):
    x = 24 + i * cw
    b += (f'<text x="{x:.0f}" y="84" font-size="38" font-weight="800" fill="{col}">{val}</text>'
          f'<text x="{x:.0f}" y="106" font-size="14" font-weight="600" fill="{TEXT}">{label}</text>'
          f'<text x="{x:.0f}" y="123" font-size="11.5" fill="{MUTED}">{sub}</text>')

# weekly bars
cx0, cx1, base, maxh = 24, W - 24, 238, 70
n = len(weekly)
slot = (cx1 - cx0) / n
bw = slot * 0.68
defs = (f'<linearGradient id="bar" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{PURPLE}"/><stop offset="1" stop-color="{CYAN}"/></linearGradient>')
for i, v in enumerate(weekly):
    h = max(3, v / peak * maxh) if v else 3
    x = cx0 + i * slot + (slot - bw) / 2
    fill = "url(#bar)" if v else "#21262d"
    b += (f'<rect x="{x:.1f}" y="{base-h:.1f}" width="{bw:.1f}" height="{h:.1f}" rx="2" fill="{fill}">'
          f'<animate attributeName="height" from="0" to="{h:.1f}" dur="0.8s" begin="{i*0.015:.2f}s" fill="freeze"/>'
          f'<animate attributeName="y" from="{base}" to="{base-h:.1f}" dur="0.8s" begin="{i*0.015:.2f}s" fill="freeze"/></rect>')
b += (f'<text x="{cx0}" y="{H-12}" font-family="{MONO}" font-size="10.5" fill="{MUTED}">contributions per week</text>'
      f'<text x="{cx1}" y="{H-12}" font-family="{MONO}" font-size="10.5" fill="{MUTED}" text-anchor="end">'
      f'updated {datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M")} UTC</text>')

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{SANS}">'
       f'<defs>{defs}</defs>{b}</svg>')
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    f.write(svg)
print(f"stats written: total={total} active={active} current={current} longest={longest}")
