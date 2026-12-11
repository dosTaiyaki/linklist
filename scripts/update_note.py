#!/usr/bin/env python3
"""Regenerate note.json from Taiyakidos' note RSS feed.

index.html renders note.json as the "latest note articles" section.
The file is only rewritten when its content actually changes.

Usage:
    python3 scripts/update_note.py [--output PATH] [--feed PATH]

Without --feed, the RSS feed is downloaded from note.com.
"""

import argparse
import email.utils
import json
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import timedelta, timezone
from pathlib import Path

FEED_URL = "https://note.com/taiyakidos/rss"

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


def fetch_articles(feed_xml):
    """Return up to MAX_POSTS article dicts from RSS XML."""
    root = ET.fromstring(feed_xml)
    articles = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        url = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if not title or not url or not pub:
            continue
        date = email.utils.parsedate_to_datetime(pub)
        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)
        date = date.astimezone(JST)
        articles.append({
            "title": title,
            "url": url,
            "date": date.strftime("%Y-%m-%d"),
            "dateLabel": f"{date.year}年{date.month}月{date.day}日",
        })
        if len(articles) >= MAX_POSTS:
            break
    if not articles:
        raise ValueError("No articles found in note RSS feed")
    return articles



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
                    help="note.json path (default: repo root note.json)")
    ap.add_argument("--feed", default=None,
                    help="local RSS file path (default: download)")
    args = ap.parse_args()

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = Path(__file__).resolve().parent.parent / "data" / "note.json"

    if args.feed:
        feed_xml = Path(args.feed).read_bytes()
    else:
        feed_xml = fetch_feed()

    articles = fetch_articles(feed_xml)
    content = json.dumps(
        {"articles": articles}, ensure_ascii=False, indent=2
    ) + "\n"

    if output_path.exists() and \
            output_path.read_text(encoding="utf-8") == content:
        print(f"note.json already up to date ({len(articles)} articles)")
        return 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")
    print(f"note.json updated with {len(articles)} articles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
