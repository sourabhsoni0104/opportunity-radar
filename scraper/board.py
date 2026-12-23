"""Shared by the updater, the reminders and the tests: loading and checking the data."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
CURATED = ROOT / "curated.json"  # edited by hand
BOARD = ROOT / "opportunities.json"  # generated: curated + scraped
SECTIONS = {"tech", "quant", "research", "fellowship", "hackathon", "women", "startup"}
SCRAPED_PREFIX = "scr-"


class DataError(ValueError):
    pass


def check(entries) -> list[dict]:
    """Return the entries, or raise one DataError that lists every problem."""
    if not isinstance(entries, list):
        raise DataError("the file must contain a list")
    problems, seen = [], set()
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            problems.append(f"entry {number}: not an object")
            continue
        name = f"entry {number} ({entry.get('id', 'no id')})"
        for key in ("id", "section", "title", "org", "url"):
            if not isinstance(entry.get(key), str) or not entry[key].strip():
                problems.append(f"{name}: '{key}' is missing")
        if entry.get("id") in seen:
            problems.append(f"{name}: this id is used twice")
        seen.add(entry.get("id"))
        if entry.get("section") not in SECTIONS:
            problems.append(f"{name}: section must be one of {', '.join(sorted(SECTIONS))}")
        if urlparse(str(entry.get("url"))).scheme not in ("http", "https"):
            problems.append(f"{name}: url must start with http:// or https://")
        if not isinstance(entry.get("confirmed"), bool):
            problems.append(f"{name}: 'confirmed' must be true or false")
        if entry.get("deadline") is not None:
            try:
                date.fromisoformat(entry["deadline"])
            except (TypeError, ValueError):
                problems.append(f"{name}: deadline must look like 2027-03-15, or be null")
    if problems:
        raise DataError("\n".join(problems))
    return entries


def load(path: Path) -> list[dict]:
    try:
        return check(json.loads(path.read_text("utf-8")))
    except json.JSONDecodeError as exc:
        raise DataError(f"{path.name} line {exc.lineno}: {exc.msg}") from exc


def hours_left(deadline: str, now: datetime | None = None) -> float:
    """Until the end of that day in India."""
    end = datetime.fromisoformat(deadline + "T23:59:59+05:30")
    return (end - (now or datetime.now(timezone.utc))).total_seconds() / 3600
