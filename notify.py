"""Send a phone notification for the newest bulletin, through the free ntfy app.

The private channel name comes from the NTFY_TOPIC environment variable (a GitHub secret).
"""
import json
import os
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

import requests

import config
import news

PUBLIC = Path(__file__).parent / "public"


def app_address():
    owner, _, repo = os.environ.get("GITHUB_REPOSITORY", "").partition("/")
    if not repo:
        return None
    home = f"https://{owner.lower()}.github.io/"
    return home if repo.lower() == f"{owner.lower()}.github.io" else f"{home}{repo}/"


def compose(data, now):
    """The message, and the moment it should reach the phone."""
    hour, minute = map(int, config.NOTIFY_AT[data["edition"]].split(":"))
    due = datetime.combine(datetime.fromisoformat(data["date"]).date(), time(hour, minute), news.IST)
    # A late build still notifies, after a few minutes for the website to update.
    due = max(due, now + timedelta(minutes=3))
    firsts = {}
    for segment in data["segments"]:
        if segment["story"]:
            firsts.setdefault(segment["label"], segment["headline"])
    message = {
        "title": f"Your {data['edition']} bulletin is ready ({round(data['duration'] / 60)} min)",
        "message": "\n".join(f"• {headline}" for headline in list(firsts.values())[:3]),
        "delay": str(int(due.timestamp())),
    }
    if app_address():
        message["click"] = app_address()
    return message, due


def main():
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print("No NTFY_TOPIC secret is set, so no notification was sent.")
        return
    newest = json.loads((PUBLIC / "editions.json").read_text(encoding="utf-8"))["editions"][0]
    data = json.loads((PUBLIC / "editions" / newest["id"] / "edition.json").read_text(encoding="utf-8"))
    if data["edition"] not in config.NOTIFY_AT:
        print(f"The {data['edition']} bulletin is set to arrive quietly, so no notification was sent.")
        return
    message, due = compose(data, datetime.now(news.IST))
    response = requests.post("https://ntfy.sh/", json={"topic": topic, **message}, timeout=30)
    if not response.ok:
        sys.exit(f"The notification was refused: {response.status_code} {response.text[:200]}")
    print(f"Notification set for {due:%d %b, %H:%M} India time")


if __name__ == "__main__":
    main()
