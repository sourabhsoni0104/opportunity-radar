"""
Daily refresh.

1. Reads the hand-edited list, curated.json. If someone broke it, the last good copy is
   used and the run ends in an error so that GitHub emails the owner. The board and the
   reminders keep working either way.
2. Pulls active Summer 2027 internships from the SimplifyJobs community tracker.
3. Writes opportunities.json, data.js (for the page) and deadlines.ics (for calendars).
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone

import board

LISTINGS = "https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/{}/.github/scripts/listings.json"
TRACKER = "https://github.com/SimplifyJobs/Summer2027-Internships"
TERM = "Summer 2027"
MAX_INDIA, MAX_REMOTE, MAX_OTHER = 30, 15, 25
SECTION_BY_CATEGORY = {"Quant": "quant", "Software": "tech", "Software Engineering": "tech", "AI/ML/Data": "tech",
                       "Data Science, AI & Machine Learning": "tech"}


def fetch_listings() -> list[dict]:
    for branch in ("dev", "main"):
        try:
            request = urllib.request.Request(LISTINGS.format(branch), headers={"User-Agent": "opportunity-radar"})
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.load(response)
            if isinstance(data, list) and data:
                return data
        except (OSError, ValueError) as exc:
            print(f"  could not read the {branch} branch: {exc}")
    return []


def group(locations: list[str]) -> str:
    text = " | ".join(locations)
    if re.search(r"\bIndia\b", text):
        return "india"
    # "Remote in USA" needs US work permission, so only unrestricted remote counts.
    return "remote" if re.search(r"\bRemote\b(?! in )", text) else "other"


def convert(listings: list[dict]) -> list[dict]:
    """Newest first within India, then remote, then everywhere else."""
    limits = {"india": MAX_INDIA, "remote": MAX_REMOTE, "other": MAX_OTHER}
    picked: dict[str, list[dict]] = {name: [] for name in limits}
    seen: set[str] = set()
    for item in sorted(listings, key=lambda x: x.get("date_posted") or 0, reverse=True):
        title, company = (item.get("title") or "").strip(), (item.get("company_name") or "").strip()
        url, section = item.get("url") or "", SECTION_BY_CATEGORY.get(item.get("category"))
        degrees = item.get("degrees") or []
        if (not item.get("active") or item.get("is_visible") is False or not section or not title or not company
                or not url.startswith(("http://", "https://")) or TERM not in (item.get("terms") or [])
                or (degrees and "Bachelor's" not in degrees)):
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", f"{company}-{title}".lower()).strip("-")
        bucket = picked[group(item.get("locations") or [])]
        if slug in seen or len(bucket) >= limits[group(item.get("locations") or [])]:
            continue
        seen.add(slug)
        places = item.get("locations") or []
        where = "; ".join(places[:3]) + (f" and {len(places) - 3} more" if len(places) > 3 else "")
        posted = datetime.fromtimestamp(item.get("date_posted") or 0, timezone.utc)
        bucket.append({
            "id": board.SCRAPED_PREFIX + slug, "section": section, "title": f"{title} — {company}", "org": company,
            "deadline": None, "confirmed": True, "url": url,
            "note": f"{where or 'Location not listed'}. Posted {posted.day} {posted:%b %Y}. From the Simplify tracker; rolling, so apply early.",
        })
    return picked["india"] + picked["remote"] + picked["other"]


def calendar(entries: list[dict], now: datetime) -> str:
    def text(value: str) -> str:
        return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    def fold(line: str) -> str:  # lines may hold at most 75 bytes
        out, size = "", 0
        for char in line:
            width = len(char.encode())
            if size + width > 73:
                out, size = out + "\r\n ", 1
            out, size = out + char, size + width
        return out

    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//opportunity-radar//EN", "X-WR-CALNAME:Opportunity deadlines"]
    for o in entries:
        if not o["deadline"]:
            continue
        day = date.fromisoformat(o["deadline"])
        label = "Closes" if o["confirmed"] else "Closes (estimated)"
        lines += ["BEGIN:VEVENT", f"UID:{o['id']}@opportunity-radar", f"DTSTAMP:{now:%Y%m%dT%H%M%SZ}",
                  f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}",
                  f"SUMMARY:{label}: {text(o['title'])}", f"DESCRIPTION:{text(o.get('note', ''))}\\n{text(o['url'])}",
                  f"URL:{o['url']}", "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-P3D",
                  f"DESCRIPTION:{text(o['title'])}", "END:VALARM", "END:VEVENT"]
    return "\r\n".join(fold(line) for line in lines + ["END:VCALENDAR"]) + "\r\n"


def main() -> int:
    previous: list[dict] = []
    error = None
    try:
        previous = board.load(board.BOARD)
    except (board.DataError, OSError) as exc:
        print(f"  ignoring the old board: {exc}")
    try:
        curated = board.load(board.CURATED)
    except (board.DataError, OSError) as exc:
        error = str(exc)
        curated = [o for o in previous if not o["id"].startswith(board.SCRAPED_PREFIX)]
        if not curated:
            print(f"::error::curated.json is broken and there is no earlier copy:\n{error}")
            return 1

    scraped = convert(fetch_listings())
    if not scraped:
        print("  tracker unavailable; keeping the listings from last time")
        scraped = [o for o in previous if o["id"].startswith(board.SCRAPED_PREFIX)]

    merged = board.check(curated + scraped)
    now = datetime.now(timezone.utc)
    board.BOARD.write_text(json.dumps(merged, indent=1, ensure_ascii=False) + "\n", "utf-8")
    payload = json.dumps(merged, ensure_ascii=False).replace("</", "<\\/")
    (board.ROOT / "data.js").write_text(
        "// Generated by scraper/update_opportunities.py. Edit curated.json instead.\n"
        f"window.RADAR = {json.dumps({'updated': now.isoformat(timespec='seconds')})};\n"
        f"window.OPPORTUNITIES = {payload};\n", "utf-8")
    (board.ROOT / "deadlines.ics").write_bytes(calendar(curated, now).encode())
    print(f"Board has {len(curated)} curated and {len(scraped)} scraped listings.")
    if error:
        print("::error::curated.json has problems, so the last good copy was used. " + error.replace("\n", "%0A"))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
