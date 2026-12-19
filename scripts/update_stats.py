"""Generate the profile's public GitHub cards from public GitHub data."""

import json
import os
import re
import time
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from charts import activity, languages

OWNER = "zakariyashahid777-hue"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
API = "https://api.github.com"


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
            time.sleep(2**attempt)


def language_data():
    """Sum Linguist bytes and independent repository counts, with no weighting."""
    repos = {}
    page = 1
    while True:
        batch = json.loads(
            fetch(f"{API}/users/{OWNER}/repos?type=owner&per_page=100&page={page}")
        )
        if not isinstance(batch, list):
            raise TypeError("Unexpected GitHub repository data")
        for repo in batch:
            if (
                repo["owner"]["login"].lower() == OWNER.lower()
                and not repo["private"]
                and not repo["fork"]
                and repo["name"].lower() != OWNER.lower()
            ):
                repos[repo["id"]] = repo["name"]
        if len(batch) < 100:
            break
        page += 1
    sizes, counts = Counter(), Counter()
    code_repos = 0
    for name in repos.values():
        values = json.loads(
            fetch(f"{API}/repos/{OWNER}/{quote(name, safe='')}/languages")
        )
        if not isinstance(values, dict) or not all(
            type(v) is int and v >= 0 for v in values.values()
        ):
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
        if (
            not total
            or len(days) < 365
            or (max(days) - min(days)).days + 1 != len(days)
        ):
            raise ValueError("Incomplete GitHub contribution calendar")
        expected = 0 if total[1] == "No" else int(total[1].replace(",", ""))
        if expected != sum(days.values()):
            raise ValueError("Calendar does not match GitHub's public total")
        return dict(sorted(days.items()))


def main():
    calendar = PublicCalendar()
    calendar.feed(fetch(f"https://github.com/users/{OWNER}/contributions"))
    calendar.close()
    days = calendar.daily()
    if abs(max(days) - datetime.now(UTC).date()) > timedelta(days=1):
        raise ValueError("Outdated public contribution calendar")

    sizes, counts, repos = language_data()
    print(f"Contributions: {sum(days.values())} through {max(days)}")
    print(
        f"Linguist: {sum(sizes.values())} bytes, {repos} public projects, {len(sizes)} languages"
    )

    # Render everything first so a failed validation preserves the previous snapshot.
    cards = {}
    for small, suffix in ((False, ""), (True, "-sm")):
        cards[f"activity{suffix}.svg"] = activity(days, small)
        cards[f"languages{suffix}.svg"] = languages(sizes, counts, repos, small)
    for name, content in cards.items():
        (ASSETS / name).write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
