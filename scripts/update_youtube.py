#!/usr/bin/env python3
"""Regenerate youtube.json from Taiyakidos' YouTube RSS feed.

index.html renders youtube.json as the "latest YouTube videos" section.
The file is only rewritten when its content actually changes.

Usage:
    python3 scripts/update_youtube.py [--output PATH] [--feed PATH]

Without --feed, the RSS feed is downloaded from youtube.com.
"""

import argparse
import json
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

FEED_URL = (
    "https://www.youtube.com/feeds/videos.xml"
    "?channel_id=UCHZR2MPBNdBUooh0jpvCIdw"
)

# Some feed servers reject the default Python-urllib user agent
# with HTTP 403, so every feed request sends a regular browser
# user agent instead.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

MAX_POSTS = 3
JST = timezone(timedelta(hours=9))
ATOM = {"a": "http://www.w3.org/2005/Atom"}


def fetch_videos(feed_xml):
    """Return up to MAX_POSTS video dicts from Atom XML."""
    root = ET.fromstring(feed_xml)
    videos = []
    for entry in root.findall("a:entry", ATOM):
        title = (entry.findtext("a:title", "", ATOM) or "").strip()
        link_el = entry.find("a:link[@rel='alternate']", ATOM)
        url = link_el.get("href") if link_el is not None else ""
        published = (entry.findtext("a:published", "", ATOM) or "").strip()
        if not title or not url or not published:
            continue
        date = datetime.fromisoformat(published.replace("Z", "+00:00"))
        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)
        date = date.astimezone(JST)
        videos.append({
            "title": title,
            "url": url,
            "date": date.strftime("%Y-%m-%d"),
            "dateLabel": f"{date.year}年{date.month}月{date.day}日",
        })
        if len(videos) >= MAX_POSTS:
            break
    if not videos:
        raise ValueError("No videos found in YouTube RSS feed")
    return videos



def fetch_feed():
    """Download the feed, retrying on transient network errors.

    A single failed download used to fail the whole nightly run;
    retry up to 3 times with a short backoff before giving up.
    """
    last_error = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(
                FEED_URL, headers={"User-Agent": USER_AGENT}
            )
            with urllib.request.urlopen(request, timeout=30) as r:
                return r.read()
        except Exception as e:  # retried below, re-raised after 3 attempts
            last_error = e
            if attempt < 2:
                time.sleep(5 * (attempt + 1))
    raise last_error

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default=None,
                    help="youtube.json path (default: repo root)")
    ap.add_argument("--feed", default=None,
                    help="local feed file path (default: download)")
    args = ap.parse_args()

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = Path(__file__).resolve().parent.parent / "data" / "youtube.json"

    if args.feed:
        feed_xml = Path(args.feed).read_bytes()
    else:
        feed_xml = fetch_feed()

    videos = fetch_videos(feed_xml)
    content = json.dumps(
        {"articles": videos}, ensure_ascii=False, indent=2
    ) + "\n"

    if output_path.exists() and \
            output_path.read_text(encoding="utf-8") == content:
        print(f"youtube.json already up to date ({len(videos)} videos)")
        return 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")
    print(f"youtube.json updated with {len(videos)} videos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
