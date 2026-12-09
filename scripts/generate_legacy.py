#!/usr/bin/env python3
"""Generate legacy.html, a single-file version of the linklist page for
legacy browsers (no CSS variables / flex / fetch needed to render).

Reads:
  - index.html        link cards (group headings, hrefs, labels, icons)
  - css/style.css     accent colors (--color-*)
  - data/*.json       latest activity (first article of each feed)
  - assets/...        header / avatar / icon images (embedded as data URIs)

Run from anywhere:  python3 scripts/generate_legacy.py
Output: legacy.html in the repository root.
"""

import base64
import html
import json
import re
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JST = timezone(timedelta(hours=9))

CSS = """
body { margin:0; padding:0; background:#f0f4f8; color:#182430; font-family:"Hiragino Kaku Gothic ProN","Hiragino Sans","Yu Gothic UI","Yu Gothic",Meiryo,"MS PGothic",sans-serif; }
.wrap { max-width:520px; margin:0 auto; padding:12px 12px 24px; }
.header img { width:100%; height:auto; border:0; }
.profile { text-align:center; padding:14px 0 2px; }
.avatar { width:96px; height:96px; border:0; border-radius:48px; }
h1 { font-size:24px; margin:10px 0 6px; }
.profile p { margin:0; color:#506375; font-size:14px; line-height:1.6; }
h2 { font-size:13px; color:#506375; margin:22px 0 8px; letter-spacing:1px; }
.card { display:block; background:#ffffff; border:1px solid #d0deec; border-left:4px solid #d0deec; border-radius:10px; padding:12px 14px; margin:0 0 10px; text-decoration:none; color:#182430; }
.card .ic, .act .ic { display:inline-block; width:24px; text-align:center; vertical-align:middle; margin-right:8px; }
.card svg, .card img, .act svg, .act img { vertical-align:middle; fill:currentColor; border:0; }
.card .label { font-size:15px; font-weight:bold; vertical-align:middle; }
.card .sub { display:block; margin:3px 0 0 32px; font-size:12px; color:#506375; }
.act { display:block; background:#ffffff; border:1px solid #d0deec; border-radius:10px; padding:10px 14px; margin:0 0 10px; text-decoration:none; color:#182430; }
.act .svc { font-size:11px; color:#506375; vertical-align:middle; }
.act .ttl { display:block; font-size:14px; font-weight:bold; margin:3px 0 2px; }
.act .date { font-size:11px; color:#506375; }
.note { font-size:11px; color:#506375; }
.footer { text-align:center; color:#506375; font-size:12px; margin-top:26px; }
@media (prefers-color-scheme: dark) {
  body { background:#111822; color:#f0f4f8; }
  .card, .act { background:#1a2330; border-color:#2a3a4e; color:#f0f4f8; }
  h2, .profile p, .card .sub, .act .svc, .act .date, .note, .footer { color:#a0b2c6; }
}
"""


def data_uri(rel_path, mime):
    raw = (ROOT / rel_path).read_bytes()
    return "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))


def text_of(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def sized_svg(svg):
    if 'width="' not in svg:
        svg = svg.replace("<svg ", '<svg width="20" height="20" ', 1)
    return svg


def main():
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "css" / "style.css").read_text(encoding="utf-8")

    colors = {}
    for name, value in re.findall(r"--(color-[a-z]+):\s*(#[0-9a-fA-F]{3,8})\s*;", css):
        colors.setdefault(name, value)

    img_uris = {
        "header": data_uri("assets/images/header.jpg", "image/jpeg"),
        "avatar": data_uri("assets/images/avatar_200.jpg", "image/jpeg"),
        "threads_b": data_uri("assets/icons/Threads_b_120.png", "image/png"),
        "threads_w": data_uri("assets/icons/Threads_w_120.png", "image/png"),
        "misskey": data_uri("assets/icons/misskey.png", "image/png"),
    }
    misskey_icon = '<img src="%s" alt="" width="20" height="20">' % img_uris["misskey"]
    threads_icon = (
        '<picture><source srcset="%s" media="(prefers-color-scheme: dark)">'
        '<img src="%s" alt="" width="20" height="20"></picture>'
        % (img_uris["threads_w"], img_uris["threads_b"])
    )
    def icon_for(inner):
        span_match = re.search(
            r'<span class="link-card__icon">(.*?)</span><span class="link-card__(?:label|texts)">',
            inner,
            re.S,
        )
        if span_match is None:
            raise ValueError("カードのアイコン部分が見つかりません（index.html の構造が想定と違います）")
        span = span_match.group(1)
        if "<svg" in span:
            svg_match = re.search(r"<svg.*?</svg>", span, re.S)
            if svg_match is None:
                raise ValueError("カードのSVGアイコンが見つかりません（index.html の構造が想定と違います）")
            return sized_svg(svg_match.group(0))
        if "Threads" in span:
            return threads_icon
        if "misskey" in span.lower():
            return misskey_icon
        raise ValueError("カードのアイコン種別を判定できません（index.html の構造が想定と違います）")

    # --- link cards, grouped by the <h2> items inside the nav list ---
    nav_match = re.search(r'<nav class="links".*?</nav>', index, re.S)
    if nav_match is None:
        raise ValueError("リンク一覧の nav が見つかりません（index.html の構造が想定と違います）")
    nav = nav_match.group(0)
    groups = []  # [(heading, [card_html, ...])]
    card_icons = {}  # label -> icon html (reused for the activity icons)
    for item in re.findall(r"<li>(.*?)</li>", nav, re.S):
        heading = re.search(r"<h2[^>]*>(.*?)</h2>", item, re.S)
        if heading:
            groups.append((text_of(heading.group(1)), []))
            continue
        anchor = re.search(
            r'<a class="link-card" href="([^"]+)"[^>]*?style="--accent: var\(--(color-[a-z]+)\)[^"]*"[^>]*>(.*?)</a>',
            item,
            re.S,
        )
        if anchor is None:
            raise ValueError("リンクカードを解釈できません（index.html の構造が想定と違います）: " + item[:80])
        if not groups:
            raise ValueError("見出しより前にリンクカードがあります（index.html の構造が想定と違います）")
        href, color_name, inner = anchor.group(1), anchor.group(2), anchor.group(3)
        label_match = re.search(r'class="link-card__label">(.*?)</span>', inner, re.S)
        if label_match is None:
            raise ValueError("カードのラベルが見つかりません（index.html の構造が想定と違います）")
        label = text_of(label_match.group(1))
        sub_match = re.search(r'class="link-card__sub">(.*?)</span>', inner, re.S)
        icon = icon_for(inner)
        card_icons[label] = icon
        accent = colors.get(color_name, "#d0deec")
        rel = "" if href.startswith("mailto:") else ' rel="noopener noreferrer"'
        card = (
            '<a class="card" href="%s"%s style="border-left-color:%s">'
            '<span class="ic">%s</span><span class="label">%s</span>'
            % (html.escape(href, quote=True), rel, accent, icon, html.escape(label))
        )
        if sub_match:
            card += '<span class="sub">%s</span>' % html.escape(text_of(sub_match.group(1)))
        card += "</a>"
        groups[-1][1].append(card)

    # --- latest activity: first article of each feed, newest first ---
    service_labels = {"note": "note", "youtube": "YouTube"}
    service_icons = {
        "note": card_icons.get("note", ""),
        "youtube": card_icons.get("YouTube", ""),
    }
    # script.js と同じ検証（https + サービスごとの許可ホスト）を通った最初の記事を使う
    allowed_hosts = {
        "note": {"note.com"},
        "youtube": {"www.youtube.com", "youtube.com"},
    }
    latest = []
    for service in ("note", "youtube"):
        feed = json.loads((ROOT / "data" / ("%s.json" % service)).read_text(encoding="utf-8"))
        for article in feed.get("articles") or []:
            parsed = urllib.parse.urlparse(article.get("url", ""))
            if parsed.scheme == "https" and parsed.hostname in allowed_hosts[service]:
                latest.append((service, article))
                break
    latest.sort(key=lambda pair: pair[1].get("date", ""), reverse=True)
    acts = []
    for service, article in latest:
        acts.append(
            '<a class="act" href="%s" rel="noopener noreferrer"><span class="ic">%s</span>'
            '<span class="svc">%s</span><span class="ttl">%s</span>'
            '<span class="date">%s</span></a>'
            % (
                html.escape(article["url"], quote=True),
                service_icons[service],
                service_labels[service],
                html.escape(article["title"]),
                html.escape(article.get("dateLabel", article.get("date", ""))),
            )
        )

    parsed_cards = sum(len(cards) for _, cards in groups)
    expected_cards = nav.count('class="link-card"')
    if parsed_cards != expected_cards:
        raise ValueError(
            "解釈できたカード数（%d）が index.html のカード数（%d）と一致しません"
            % (parsed_cards, expected_cards)
        )

    sections = []
    for heading, cards in groups:
        sections.append("<h2>%s</h2>\n  %s" % (html.escape(heading), "".join(cards)))

    out = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Taiyakidos | リンク一覧</title>
<meta name="description" content="Taiyakidosの各種SNSリンクをまとめたページです。">
<meta name="robots" content="noindex">
<style>%s</style>
</head>
<body>
<div class="wrap">
  <div class="header"><img src="%s" alt="Taiyakidos ヘッダー画像" width="520" height="173"></div>
  <div class="profile">
    <img class="avatar" src="%s" alt="Taiyakidos のプロフィール画像" width="96" height="96">
    <h1>Taiyakidos</h1>
    <p>Taiyakidos の各種SNSリンクまとめ。<br>気になるところからどうぞ。</p>
  </div>
  %s
  <h2>最新の活動</h2>
  %s
  <p class="note">※最新の活動は作成時点のものです。最新情報は各サービスのページでご確認ください。</p>
  <div class="footer"><p>&copy; %d Taiyakidos</p></div>
</div>
</body>
</html>
""" % (
        CSS,
        img_uris["header"],
        img_uris["avatar"],
        "\n  ".join(sections),
        "".join(acts),
        datetime.now(JST).year,
    )

    target = ROOT / "legacy.html"
    target.write_text(out, encoding="utf-8")
    print("Wrote %s (%d bytes)" % (target, len(out.encode("utf-8"))))


if __name__ == "__main__":
    main()
