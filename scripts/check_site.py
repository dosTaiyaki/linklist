#!/usr/bin/env python3
"""linklist の簡易テスト。GitHub Actions の test.yml から push のたびに実行される。

チェック内容:
  1. data/*.json が正しいJSONで、各記事に title / url / date があり、
     url が https かつサービスごとの許可ホストであること
  2. index.html / legacy.html のタグの対応が取れていること
  3. index.html と js/script.js が参照するローカルファイルが実在すること
  4. css/*.css の波括弧の対応が取れていること
  5. index.html にレガシー振り分け（legacy.html への参照）が残っていること

手元で実行する場合: python3 scripts/check_site.py
"""

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
FAILURES = []


def check(name, ok, detail=""):
    print(("OK  " if ok else "FAIL"), name, detail)
    if not ok:
        FAILURES.append(name)


# 1. フィードJSON
FEED_HOSTS = {
    "note.json": {"note.com"},
    "youtube.json": {"www.youtube.com", "youtube.com"},
    "misskey.json": {"misskey.io"},
}
for path in sorted((ROOT / "data").glob("*.json")):
    label = "data/" + path.name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        articles = data["articles"]
        valid = isinstance(articles, list) and all(
            isinstance(a, dict) and all(k in a for k in ("title", "url", "date"))
            for a in articles
        )
        detail = "(%d articles)" % len(articles) if valid else "missing keys"
        hosts = FEED_HOSTS.get(path.name)
        if valid and hosts is not None:
            valid = all(
                urlparse(a["url"]).scheme == "https"
                and urlparse(a["url"]).hostname in hosts
                for a in articles
            )
            if not valid:
                detail = "url is not https or host is not allowed"
        check(label, valid, detail)
    except Exception as e:
        check(label, False, str(e))


# 2. HTMLのタグ対応
VOID = {
    "img", "br", "meta", "link", "source", "hr", "input",
    "area", "base", "col", "embed", "track", "wbr",
}


class Balance(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        elif tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.errors.append("unclosed: " + self.stack.pop())
            self.stack.pop()
        else:
            self.errors.append("stray closing: " + tag)


for name in ("index.html", "legacy.html"):
    parser = Balance()
    parser.feed((ROOT / name).read_text(encoding="utf-8"))
    detail = "; ".join(parser.errors[:3])
    if parser.stack:
        detail = (detail + " " if detail else "") + "unclosed: " + ", ".join(parser.stack)
    check(name + " tag balance", not parser.errors and not parser.stack, detail)


# 3. ローカル参照の実在
index = (ROOT / "index.html").read_text(encoding="utf-8")
refs = set()
for m in re.finditer(r'(?:src|href)="(\./[^"#?]+)', index):
    refs.add(m.group(1))
for m in re.finditer(r'srcset="([^"]+)"', index):
    for part in m.group(1).split(","):
        url = part.strip().split(" ")[0]
        if url.startswith("./"):
            refs.add(url)
script = (ROOT / "js" / "script.js").read_text(encoding="utf-8")
for m in re.finditer(r'"(\./(?:data|assets|css)/[^"]+)"', script):
    refs.add(m.group(1))
missing = sorted(r for r in refs if not (ROOT / r).exists())
check(
    "local references",
    not missing,
    "missing: " + ", ".join(missing) if missing else "(%d files)" % len(refs),
)


# 4. CSSの波括弧
for path in sorted((ROOT / "css").glob("*.css")):
    text = path.read_text(encoding="utf-8")
    check("css/" + path.name + " braces", text.count("{") == text.count("}"))


# 5. レガシー振り分け
check("legacy redirect in index.html", "legacy.html" in index)


print()
if FAILURES:
    print("FAILED:", ", ".join(FAILURES))
    sys.exit(1)
print("All checks passed.")
