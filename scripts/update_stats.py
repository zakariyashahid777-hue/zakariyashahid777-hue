"""Generate the profile's public GitHub cards with Python 3.11+ and no dependencies."""

import calendar
import json
import os
import re
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from xml.sax.saxutils import escape

OWNER = "zakariyashahid777-hue"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
API = "https://api.github.com"
WHITE, GRAY, CYAN = "#edf4ff", "#a8bcd2", "#6aeada"
COLORS = {"Jupyter Notebook": "#56c4fa", "Python": "#a998ff", "CSS": "#ed8ed2",
          "JavaScript": "#f6d372", "HTML": "#ff9772", "TypeScript": "#729cff"}


def fetch(url):
    headers = {"User-Agent": "zakariya-profile-stats", "Accept-Language": "en-US"}
    if url.startswith(API + "/"):
        headers.update({"Accept": "application/vnd.github+json"})
        if token := os.getenv("GITHUB_TOKEN"):
            headers["Authorization"] = f"Bearer {token}"
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=30) as response:
                return response.read().decode("utf-8")
        except (URLError, TimeoutError) as error:
            if attempt == 2 or (isinstance(error, HTTPError) and error.code < 500):
                raise
            time.sleep(2 ** attempt)


def language_data():
    """Sum Linguist bytes and independent repository counts, with no weighting."""
    repos = {}
    page = 1
    while True:
        batch = json.loads(fetch(f"{API}/users/{OWNER}/repos?type=owner&per_page=100&page={page}"))
        if not isinstance(batch, list):
            raise ValueError("Unexpected GitHub repository data")
        for repo in batch:
            if (repo["owner"]["login"].lower() == OWNER.lower() and not repo["private"]
                    and not repo["fork"] and repo["name"].lower() != OWNER.lower()):
                repos[repo["id"]] = repo["name"]
        if len(batch) < 100:
            break
        page += 1
    sizes, counts = Counter(), Counter()
    code_repos = 0
    for name in repos.values():
        values = json.loads(fetch(f"{API}/repos/{OWNER}/{quote(name, safe='')}/languages"))
        if not isinstance(values, dict) or not all(type(v) is int and v >= 0 for v in values.values()):
            raise ValueError("Unexpected language totals")
        languages = {k: v for k, v in values.items() if v}
        if languages:
            sizes.update(languages)
            counts.update(languages.keys())
            code_repos += 1
    if not sizes:
        raise ValueError("No code returned by GitHub, keeping previous cards")
    return sizes, counts, code_repos


class PublicCalendar(HTMLParser):
    """Read dates and their numeric tooltips from GitHub's public profile calendar."""
    def __init__(self):
        super().__init__()
        self.dates, self.values = {}, {}
        self.key = None
        self.heading = False
        self.headline = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "h2" and attrs.get("id") == "js-contribution-activity-description":
            self.heading = True
        if tag == "td" and "data-date" in attrs:
            self.dates[attrs["id"]] = date.fromisoformat(attrs["data-date"])
        if tag == "tool-tip":
            self.key = attrs.get("for")

    def handle_data(self, text):
        if self.heading:
            self.headline += text
        if self.key and (m := re.match(r"\s*(No|[\d,]+) contributions? on ", text)):
            self.values[self.key] = int(m[1].replace(",", "")) if m[1] != "No" else 0

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.key = None
        if tag == "h2":
            self.heading = False

    def daily(self):
        # Never infer zero days or accept incomplete data if GitHub changes its markup.
        days = {d: self.values[k] for k, d in self.dates.items()}
        total = re.search(r"(No|[\d,]+)\s+contributions?", self.headline)
        if not total or len(days) < 365 or (max(days) - min(days)).days + 1 != len(days):
            raise ValueError("Incomplete GitHub contribution calendar")
        expected = 0 if total[1] == "No" else int(total[1].replace(",", ""))
        if expected != sum(days.values()):
            raise ValueError("Calendar does not match GitHub's public total")
        return dict(sorted(days.items()))


def text(x, y, value, size=20, fill=WHITE, anchor="start", weight=500, mono=False):
    family = "Consolas, Liberation Mono, monospace" if mono else "Segoe UI, Helvetica, Arial, sans-serif"
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>')


def card(height, title, desc, elements, width=1040):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title>
<desc id="desc">{escape(desc)}</desc>
<rect width="{width}" height="{height}" rx="15" fill="#0b1320"/>
{chr(10).join(elements)}
</svg>
'''
    ElementTree.fromstring(svg)
    return svg


def activity_card(days, small=False):
    months = Counter()
    active = longest = streak = 0
    for day, count in days.items():
        months[day.year, day.month] += count
        active += int(count > 0)
        streak = streak + 1 if count else 0
        longest = max(longest, streak)
    first, last = min(days), max(days)
    period = f"{first:%d %b %Y} – {last:%d %b %Y}"
    peak = max(days.values())
    stats = [(sum(days.values()), "Contributions"), (active, "Active days"),
             (f"{longest}d", "Longest streak"), (peak, "Best day")]
    w = 680 if small else 1040
    a = [text(30, 45, "Contribution activity", 28 if small else 25, WHITE, weight=600),
         text(w-30, 43, period, 20 if small else 18, GRAY, "end", mono=True),
         f'<path d="M30 65H{w-30}" stroke="#23334a"/>']
    for i, (value, label) in enumerate(stats):
        x = [27, 198, 347, 540][i] if small else 40 + 251 * i
        a.append(text(x, 117, value, 38, CYAN if i == 0 else WHITE, weight=600, mono=True))
        a.append(text(x, 148, label, 21 if small else 19, GRAY))
        if i and not small:
            a.append(f'<path d="M{x-28} 90v60" stroke="#26374a"/>')
    top = max(max(months.values()), 1)
    step = (w - 48) / len(months)
    width = step * .58
    for i, ((year, month), value) in enumerate(months.items()):
        x = round(24 + (i + .5) * step, 2)
        h = round(value * 86 / top, 2)
        color = CYAN if value == top else "#61bafb"
        a.append(f'<rect x="{x-width/2:.2f}" y="{283-h}" width="{width:.2f}" height="{h or 2}" rx="3" '
                 f'fill="{color if h else "#30435d"}"/>')
        a.append(text(x, 272 - h, value, 21 if small else 18, WHITE if value else "#90a4bc", "middle", mono=True))
        a.append(text(x, 313, calendar.month_abbr[month], 20 if small else 18, GRAY, "middle"))
    desc = period + ". " + ", ".join(f"{label} {v}" for v, label in stats)
    return card(338, "GitHub contributions by month", desc, a, w)


def language_card(sizes, counts, repo_count, today, small=False):
    total = sum(sizes.values())
    ranked = sorted(sizes, key=lambda k: (-sizes[k], k))
    height = 165 + len(ranked) * 53 if small else 157 + len(ranked) * 44
    cy = (height + 64) // 2
    radius = min(103, (height - 105) / 2)
    if small:
        a = [text(26, 46, "Most used languages", 28, WHITE, weight=600),
             text(651, 44, f"{today:%d %b %Y}", 22, GRAY, "end", mono=True),
             text(26, 84, f"{total/1_000_000:.2f} MB across {repo_count} public repos with code", 22, GRAY),
             '<path d="M26 102H654" stroke="#23334a"/>',
             text(26, 138, "Language", 22, GRAY), text(394, 138, "Byte share", 22, GRAY, "end"),
             text(650, 138, "Repositories", 22, GRAY, "end")]
    else:
        a = [text(34, 43, "Most used languages", 25, WHITE, weight=600),
         text(1006, 42, f"{repo_count} repos with code  /  {today:%d %b %Y}", 18, GRAY, "end", mono=True),
         '<path d="M34 65H1006" stroke="#23334a"/>',
         text(328, 105, "Language", 18, GRAY),
         text(685, 105, "Byte share", 18, GRAY, "end"),
         text(789, 105, "Repositories", 18, GRAY),
         text(1005, 105, "Count", 18, GRAY, "end"),
         text(158, cy + 1, f"{total/1_000_000:.2f}", 34, WHITE, "middle", 600, True),
         text(158, cy + 32, "MB total", 18, GRAY, "middle")]
    desc = [f"{total:,} bytes in {repo_count} public project repositories."]
    offset = 0
    for i, name in enumerate(ranked):
        size = sizes[name]
        count = counts[name]
        color = COLORS.get(name, ["#69eed6", "#fb83a8", "#8ac0ff", "#aec58a", "#c8a1fd"][i % 5])
        share = 100 * size / total
        label = f"{share:.2f}%" if share >= .005 else "<0.01%"
        desc.append(f"{name}: {size:,} bytes ({label}), {count} {'repo' if count == 1 else 'repos'}.")
        if small:
            y = 185 + i * 53
            a += [f'<circle cx="34" cy="{y-8}" r="7" fill="{color}"/>',
                  text(55, y, name, min(24, int(410 / len(name))), WHITE),
                  text(395, y, label, 24, WHITE, "end", mono=True),
                  f'<rect x="439" y="{y-16}" rx="6" width="154" height="13" fill="#233248"/>',
                  f'<rect x="439" y="{y-16}" rx="6" width="{154*count/repo_count:.3f}" height="13" fill="{color}"/>',
                  text(650, y, count, 24, WHITE, "end", mono=True)]
            continue
        y = 148 + i * 44
        a += [f'<circle transform="rotate(-90 158 {cy})" cx="158" cy="{cy}" r="{radius}" fill="none" '
              f'stroke="{color}" stroke-width="24" pathLength="100" stroke-dasharray="{share:.9f} 100" '
              f'stroke-dashoffset="{-offset:.9f}"/>',
              f'<circle cx="335" cy="{y-7}" r="6.5" fill="{color}"/>',
              text(357, y, name, min(21, int(375 / len(name))), WHITE),
              text(685, y, label, 21, WHITE, "end", mono=True),
              f'<rect x="790" y="{y-13}" rx="5" width="149" height="11" fill="#233248"/>',
              f'<rect x="790" y="{y-13}" rx="5" width="{149*count/repo_count:.3f}" height="11" fill="{color}"/>',
              text(1005, y, count, 21, WHITE, "end", mono=True)]
        offset += share
    return card(height, "Language share by bytes and repository count", " ".join(desc), a, 680 if small else 1040)


def main():
    today = datetime.now(timezone.utc).date()
    graph = PublicCalendar()
    graph.feed(fetch(f"https://github.com/users/{OWNER}/contributions"))
    days = graph.daily()
    if abs(max(days) - today) > timedelta(days=1):
        raise ValueError("Outdated contribution data")
    data = language_data()
    cards = {}
    for small, suffix in [(False, ""), (True, "-mobile")]:
        cards[f"activity{suffix}.svg"] = activity_card(days, small)
        cards[f"languages{suffix}.svg"] = language_card(*data, today, small)
    ASSETS.mkdir(exist_ok=True)
    for name, content in cards.items():
        (ASSETS / name).write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
