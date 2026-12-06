#!/usr/bin/env python3
"""Regenerate misskey.json from Taiyakidos' Misskey RSS feed.

index.html renders misskey.json as the "recent Misskey notes" section.
Misskey RSS items carry a fixed title, so each entry uses an excerpt of
the note body as its title. The file is only rewritten when its content
actually changes.

Usage:
    python3 scripts/update_misskey.py [--output PATH] [--feed PATH]

Without --feed, the RSS feed is downloaded from misskey.io.
"""

import argparse
import email.utils
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import timedelta, timezone
from pathlib import Path

FEED_URL = "https://misskey.io/@Taiyakidos.rss"

# misskey.io rejects the default Python-urllib user agent with HTTP 403,
# so every feed request sends a regular browser user agent instead.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

MAX_POSTS = 3
EXCERPT_LIMIT = 80
JST = timezone(timedelta(hours=9))
CONTENT = {"c": "http://purl.org/rss/1.0/modules/content/"}


def excerpt(raw_html, limit=EXCERPT_LIMIT):
    """Plain-text excerpt of a note body, truncated to `limit` chars."""
    text = re.sub(r"<[^>]+>", " ", raw_html or "")
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[:limit] + "…"
    return text


def fetch_notes(feed_xml):
    """Return up to MAX_POSTS note dicts from RSS XML."""
    root = ET.fromstring(feed_xml)
    notes = []
    for item in root.iter("item"):
        url = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        body = item.findtext("c:encoded", "", CONTENT) or \
            (item.findtext("description") or "")
        text = excerpt(body)
        if not url or not pub or not text:
            continue
        date = email.utils.parsedate_to_datetime(pub)
        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)
        date = date.astimezone(JST)
        notes.append({
            "title": text,
            "url": url,
            "date": date.strftime("%Y-%m-%d"),
            "dateLabel": f"{date.year}年{date.month}月{date.day}日",
        })
        if len(notes) >= MAX_POSTS:
            break
    if not notes:
        raise ValueError("No notes found in Misskey RSS feed")
    return notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default=None,
                    help="misskey.json path (default: repo root)")
    ap.add_argument("--feed", default=None,
                    help="local RSS file path (default: download)")
    args = ap.parse_args()

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = Path(__file__).resolve().parent.parent / "data" / "misskey.json"

    if args.feed:
        feed_xml = Path(args.feed).read_bytes()
    else:
        request = urllib.request.Request(
            FEED_URL, headers={"User-Agent": USER_AGENT}
        )
        with urllib.request.urlopen(request, timeout=30) as r:
            feed_xml = r.read()

    notes = fetch_notes(feed_xml)
    content = json.dumps(
        {"articles": notes}, ensure_ascii=False, indent=2
    ) + "\n"

    if output_path.exists() and \
            output_path.read_text(encoding="utf-8") == content:
        print(f"misskey.json already up to date ({len(notes)} notes)")
        return 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")
    print(f"misskey.json updated with {len(notes)} notes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
