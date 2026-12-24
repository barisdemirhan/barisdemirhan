"""Redraws assets/activity.svg and assets/activity-narrow.svg from the GitHub contribution calendar.

Standard library only. Text is drawn from the outlines in glyphs.json, because GitHub does not load web fonts in SVGs.
"""
import datetime
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOGIN = os.environ.get("PROFILE_LOGIN", "barisdemirhan")
FONTS = json.loads((Path(__file__).parent / "glyphs.json").read_text())
GROUND, BONE, DIM, CATHODE = "#01090d", "#ede6d6", "#b5b1a6", "#ff6a14"
QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json",
         "User-Agent": "profile-activity"})
    with urllib.request.urlopen(req, timeout=30) as res:
        data = json.load(res)
    if data.get("errors"):
        raise SystemExit(f"GitHub API error: {data['errors']}")
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [(datetime.date.fromisoformat(w["contributionDays"][0]["date"]),
              sum(d["contributionCount"] for d in w["contributionDays"])) for w in cal["weeks"]]
    # Stop here rather than replace a good chart with an empty one.
    if len(weeks) < 50 or not cal["totalContributions"]:
        raise SystemExit("The contribution calendar came back empty; keeping the current chart.")
    return cal["totalContributions"], weeks


class Pen:
    def __init__(self):
        self.used = {}

    def width(self, face, s, size, track):
        f = FONTS[face]
        return sum(f["glyphs"][c][0] * size / f["upm"] + track * size for c in s) - track * size

    def text(self, face, s, x, y, size, track, fill):
        f, k, out = FONTS[face], size / FONTS[face]["upm"], ""
        for c in s:
            adv, d = f["glyphs"][c]
            if d:
                gid = f"{face[0]}{ord(c)}"
                self.used[gid] = d
                out += f'<use href="#{gid}" transform="translate({x:.2f} {y:.2f}) scale({k:.5f} {-k:.5f})"/>'
            x += adv * k + track * size
        return f'<g fill="{fill}">{out}</g>'


def draw(total, weeks, W, M, wide):
    pen, fs = Pen(), 14 if wide else 12.5
    v = [n for _, n in weeks]
    top = max(v)
    head = 34 + FONTS["name"]["cap"] * 40
    y0 = head + 46
    y1 = y0 + (130 if wide else 110)
    H = round(y1 + 48)
    num = f"{total:,}"
    body = pen.text("name", num, M, head, 40, .012, BONE)
    body += pen.text("mono", "contributions in the last year" if wide else "contributions, last year",
                     M + pen.width("name", num, 40, .012) + 14, head, fs, .02, DIM)
    step = (W - 2 * M + 2) / len(v)
    bw = step - 2
    bars = ""
    for i, n in enumerate(v):
        h = max(2, (y1 - y0) * n / top)
        x, q = M + i * step, min(3, bw / 2, h)
        bars += f"M{x:.2f} {y1:.2f}v{q - h:.2f}q0-{q:.2f} {q:.2f}-{q:.2f}h{bw - 2 * q:.2f}q{q:.2f} 0 {q:.2f} {q:.2f}V{y1:.2f}z"
    body += f'<g filter="url(#bloom)"><path fill="{CATHODE}" d="{bars}"/></g>'
    body += f'<path d="M{M} {y1 + .5:.2f}H{W - M}" stroke="{BONE}" stroke-opacity=".3"/>'
    peak = f"{top:,} in one week"
    pw = pen.width("mono", peak, fs, .02)
    px = max(M, min(M + v.index(top) * step + bw / 2 - pw / 2, W - M - pw))
    body += pen.text("mono", peak, px, y0 - 12, fs, .02, BONE)
    last = weeks[0][0].month
    for i, (d, _) in enumerate(weeks):
        if d.month != last:
            last = d.month
            if (wide or d.month % 3 == 1) and M + i * step + 28 < W - M:
                body += pen.text("mono", d.strftime("%b"), M + i * step, y1 + 24, fs - 1, .02, DIM)
    glyphs = "".join(f'<path id="{g}" d="{d}"/>' for g, d in sorted(pen.used.items()))
    label = f"{num} GitHub contributions in the last year, by week. Busiest week: {top:,}."
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{label}">
<defs>{glyphs}<pattern id="gauze" width="5" height="5" patternUnits="userSpaceOnUse"><path d="M0 .5H5M.5 0V5" stroke="{BONE}" stroke-opacity=".035"/></pattern>
<filter id="bloom" x="-12%" y="-40%" width="124%" height="180%" color-interpolation-filters="sRGB">
<feGaussianBlur in="SourceAlpha" stdDeviation="3.2" result="b"/><feFlood flood-color="#ff6a14" flood-opacity=".38"/><feComposite in2="b" operator="in" result="g2"/>
<feGaussianBlur in="SourceAlpha" stdDeviation="9" result="c"/><feFlood flood-color="#ff540a" flood-opacity=".32"/><feComposite in2="c" operator="in" result="g3"/>
<feMerge><feMergeNode in="g3"/><feMergeNode in="g2"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
<rect width="{W}" height="{H}" fill="{GROUND}"/><rect width="{W}" height="{H}" fill="url(#gauze)"/>
{body}</svg>
"""


if __name__ == "__main__":
    total, weeks = fetch()
    out = ROOT / "assets"
    (out / "activity.svg").write_text(draw(total, weeks, 846, 40, True))
    (out / "activity-narrow.svg").write_text(draw(total, weeks, 400, 24, False))
    print(f"{total:,} contributions, {len(weeks)} weeks")
