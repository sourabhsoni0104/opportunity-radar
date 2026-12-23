"""
Deadline reminders, sent from your own Gmail to yourself.

  within 5 days    one email a day, on the morning run
  within 24 hours  an email on every run (three a day)

GitHub starts scheduled jobs late, sometimes by hours, so the morning run is recognised by
which schedule fired (RADAR_SCHEDULE) and not by the clock.

  python scraper/send_reminders.py --dry-run    print the email instead of sending it
"""
from __future__ import annotations

import os
import smtplib
import sys
from datetime import datetime
from email.message import EmailMessage

import board

MORNING = "0 3 * * *"


def due(entries: list[dict], morning: bool, now: datetime | None = None):
    urgent, soon = [], []
    for entry in entries:
        if not entry.get("deadline"):
            continue
        hours = board.hours_left(entry["deadline"], now)
        if 0 <= hours <= 24:
            urgent.append((hours, entry))
        elif morning and 24 < hours <= 120:
            soon.append((hours, entry))
    return sorted(urgent, key=lambda x: x[0]), sorted(soon, key=lambda x: x[0])


def compose(urgent, soon, board_url: str) -> tuple[str, str]:
    def lines(items, left):
        return [f"  • {o['title']} ({o['org']}): {left(h)}{'' if o['confirmed'] else ' (estimated date)'}\n    {o['url']}\n"
                for h, o in items]

    body = []
    if urgent:
        body += ["Closes within 24 hours\n"] + lines(urgent, lambda h: f"{h:.0f} hours left")
    if soon:
        body += ["Closes within 5 days\n"] + lines(soon, lambda h: f"{h / 24:.0f} day{'s' if h >= 36 else ''} left")
    if board_url:
        body.append(f"Full board: {board_url}")
    body.append("Estimated dates are projected from last year. Check the link.")
    subject = f"🚨 {len(urgent)} closing within 24 hours" if urgent else f"⏳ {len(soon)} closing within 5 days"
    return f"{subject} · Opportunity Radar", "\n".join(body)


def main(argv: list[str]) -> int:
    schedule = os.getenv("RADAR_SCHEDULE", "")
    urgent, soon = due(board.load(board.BOARD), morning=schedule in ("", MORNING))
    if not urgent and not soon:
        print("Nothing is due. No email sent.")
        return 0
    subject, body = compose(urgent, soon, os.getenv("BOARD_URL", ""))
    if "--dry-run" in argv:
        print(f"Subject: {subject}\n\n{body}")
        return 0
    address, password = os.getenv("GMAIL_ADDRESS", ""), os.getenv("GMAIL_APP_PASSWORD", "")
    if not address or not password:
        print("::notice::Reminders are off: GMAIL_ADDRESS and GMAIL_APP_PASSWORD are not set. See the README.")
        return 0
    message = EmailMessage()
    message["Subject"], message["From"], message["To"] = subject, address, address
    message.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
        server.login(address, password)
        server.send_message(message)
    print(f"Sent: {subject}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
