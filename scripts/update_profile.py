"""Render profile assets from GitHub's public repository data and calendar."""

import argparse
import datetime as dt
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.request


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.tooltips = {}
        self.current_tooltip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("data-date") and attrs.get("data-level") is not None:
            self.days[attrs["id"]] = {
                "date": attrs["data-date"], "level": int(attrs["data-level"])
            }
        if tag == "tool-tip" and attrs.get("for"):
            self.current_tooltip = attrs["for"]
            self.tooltips[self.current_tooltip] = ""

    def handle_data(self, data):
        if self.current_tooltip:
            self.tooltips[self.current_tooltip] += data

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.current_tooltip = None

    def records(self):
        records = []
        for key, day in self.days.items():
            text = self.tooltips.get(key, "").strip()
            match = re.match(r"([\d,]+) contributions? on", text)
            if match:
                count = int(match[1].replace(",", ""))
            elif text.startswith("No contributions on"):
                count = 0
            else:
                raise ValueError(f"Unrecognized public contribution tooltip: {key}")
            if day["level"] not in range(5):
                raise ValueError("Invalid calendar level")
            records.append({**day, "count": count})
        if len(records) < 300:
            raise ValueError("Incomplete public calendar; existing assets were not replaced")
        return sorted(records, key=lambda day: day["date"])


def fetch(url, api=False):
    headers = {"User-Agent": "HPR-Profile", "Accept-Language": "en-US,en;q=0.9"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if api:
        headers["Accept"] = "application/vnd.github+json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
                return response.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def svg_document(title, description, body, height):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" aria-labelledby="title desc">
<title id="title">{html.escape(title)}</title><desc id="desc">{html.escape(description)}</desc>
<style>text{{font-family:Inter,'Segoe UI',Arial,sans-serif}}.mono{{font-family:Consolas,monospace;letter-spacing:1px}}@media(prefers-reduced-motion:reduce){{.traveler{{display:none}}}}</style>
<rect x=".5" y=".5" width="1199" height="{height - 1}" rx="20" fill="#0b1527" stroke="#1b304b"/>
{body}</svg>'''


def render_stats(public_repos, days, updated):
    total = sum(day["count"] for day in days)
    active = sum(day["count"] > 0 for day in days)
    body = '<text x="36" y="40" class="mono" fill="#87a8c6" font-size="11">GITHUB / PUBLIC ACTIVITY</text>'
    for index, (value, label, detail) in enumerate([
        (public_repos, "Public repositories", "Projects and learning notes"),
        (total, "Calendar contributions", "From the public GitHub calendar"),
        (active, "Active days", "Days with recorded contributions"),
    ]):
        x = 36 + index * 394
        if index:
            body += f'<path d="M{x - 20} 70V180" stroke="#1b304b"/>'
        body += f'<text x="{x}" y="113" font-size="49" font-weight="700" fill="#a6e8fa">{value:,}</text>'
        body += f'<text x="{x}" y="148" font-size="17" font-weight="600" fill="#e0ecf9">{label}</text>'
        body += f'<text x="{x}" y="175" font-size="12" fill="#819bb8">{detail}</text>'
    body += f'<text x="36" y="220" font-size="10" class="mono" fill="#6988a6">UPDATED {updated} / UTC</text>'
    return svg_document("GitHub statistics for Habibi Putra Rizqullah", f"{public_repos} public repositories, {total} visible contributions, {active} active calendar days. Updated {updated} UTC.", body, 244)


def render_calendar(days, updated):
    first = dt.date.fromisoformat(days[0]["date"])
    first -= dt.timedelta(days=(first.weekday() + 1) % 7)
    colors = ["#13243a", "#1a4864", "#24759a", "#42acc5", "#98e8df"]
    body = '<text x="36" y="42" font-size="22" font-weight="650" fill="#e0ecf9">GitHub Contributions</text>'
    body += '<text x="36" y="67" font-size="12" fill="#819bb8">Public activity over the past year</text>'
    previous_month = None
    month_labels = {}
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    for day in days:
        date = dt.date.fromisoformat(day["date"])
        week = (date - first).days // 7
        row = (date.weekday() + 1) % 7
        x, y = 44 + week * 21, 111 + row * 21
        if date.month != previous_month:
            month_labels[week] = months[date.month - 1]
            previous_month = date.month
        body += f'<rect x="{x}" y="{y}" width="16" height="16" rx="3" fill="{colors[day["level"]]}"><title>{day["date"]}: {day["count"]} contributions</title></rect>'
    for week, label in month_labels.items():
        body += f'<text x="{44 + week * 21}" y="99" font-size="10" fill="#819bb8">{label}</text>'
    body += '<g class="traveler" opacity=".8"><path d="M-8 -5L7 0L-8 5L-4 0Z" fill="#e0fbff"/><animateMotion dur="28s" repeatCount="indefinite" rotate="auto" path="M52 119H1150V140H52V161H1150V182H52V203H1150V224H52V245H1150"/></g>'
    body += f'<text x="36" y="292" font-size="10" class="mono" fill="#6988a6">PUBLIC CALENDAR / UPDATED {updated} UTC</text>'
    for index, color in enumerate(colors):
        body += f'<rect x="{1050 + index * 22}" y="277" width="16" height="16" rx="3" fill="{color}"/>'
    return svg_document("Public contribution calendar for habibiputrar", "Colors and counts follow the public GitHub contribution calendar. The moving arrow is decorative and does not change contribution data.", body, 318)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", default=os.environ.get("PROFILE_USER", "habibiputrar"))
    parser.add_argument("--output", type=Path, default=Path(".output"))
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", args.user):
        parser.error("Invalid GitHub username")
    user = json.loads(fetch(f"https://api.github.com/users/{args.user}", api=True))
    calendar = CalendarParser()
    calendar.feed(fetch(f"https://github.com/users/{args.user}/contributions"))
    days = calendar.records()
    updated = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
    documents = {
        "github-stats.svg": render_stats(user["public_repos"], days, updated),
        "contributions.svg": render_calendar(days, updated),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    for name, document in documents.items():
        (args.output / name).write_text(document, encoding="utf-8")
    print(f"Rendered {len(documents)} assets from {len(days)} public calendar days.")


if __name__ == "__main__":
    main()
