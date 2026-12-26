#!/usr/bin/env python3
"""Генерирует site/rss.xml — RSS-ленту статей сайта.

В ленту попадают только статьи из /football/, /mma/ и /around/
(страницы-статьи глубиной два уровня), отсортированные по дате
публикации — свежие первыми, максимум MAX_ITEMS штук.

pubDate берётся из <meta property="article:published_time">,
заголовок — из og:title (иначе <title>), анонс — из meta description,
картинка — из og:image (как media:content).

Запуск: python3 scripts/gen-rss.py
"""

import datetime as dt
import email.utils
import html as htmllib
import pathlib
import re
import sys

SITE_URL = "https://dailysport.cc"
ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

SECTIONS = ("football", "mma", "around")
MAX_ITEMS = 30
FEED_TITLE = "Dailysport — футбол и ММА"
FEED_DESC = "Новости, разборы и факты о футболе и ММА с проверенными источниками."

OG_TITLE = re.compile(r'<meta\s+property=["\']og:title["\']\s+content=["\']([^"\']+)', re.I)
TITLE = re.compile(r'<title>(.*?)</title>', re.S | re.I)
DESC = re.compile(r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', re.I)
OG_IMAGE = re.compile(r'<meta\s+property=["\']og:image["\']\s+content=["\']([^"\']+)', re.I)
NOINDEX = re.compile(r'<meta\s+name=["\']robots["\']\s+content=["\'][^"\']*noindex', re.I)
PUBLISHED = re.compile(r'<meta\s+property=["\']article:published_time["\']\s+content=["\']([^"\']+)', re.I)


def esc(text: str) -> str:
    return htmllib.escape(text.strip(), quote=True)


def find(pattern: re.Pattern, html: str) -> str:
    m = pattern.search(html)
    return htmllib.unescape(m.group(1).strip()) if m else ""


def parse_date(value: str, path: pathlib.Path) -> dt.datetime:
    if value:
        try:
            return dt.datetime.fromisoformat(value)
        except ValueError:
            pass
    return dt.datetime.fromtimestamp(
        path.stat().st_mtime, dt.timezone(dt.timedelta(hours=3))
    )


def collect() -> list[dict]:
    items = []
    for path in sorted(SITE.rglob("index.html")):
        rel = path.parent.relative_to(SITE)
        parts = rel.parts
        # только статьи: /football/slug/, /mma/slug/, /around/slug/
        if len(parts) != 2 or parts[0] not in SECTIONS:
            continue

        html = path.read_text(encoding="utf-8", errors="replace")
        title = find(OG_TITLE, html) or find(TITLE, html)
        desc = find(DESC, html)
        published = find(PUBLISHED, html)
        image = find(OG_IMAGE, html)
        url = f"{SITE_URL}/{parts[0]}/{parts[1]}/"

        if not title or NOINDEX.search(html):
            continue
        items.append({
            "title": title,
            "desc": desc,
            "image": image,
            "url": url,
            "section": parts[0],
            "date": parse_date(published, path),
        })
    items.sort(key=lambda i: i["date"], reverse=True)
    return items[:MAX_ITEMS]


def build(items: list[dict]) -> str:
    now = email.utils.format_datetime(
        dt.datetime.now(dt.timezone(dt.timedelta(hours=3)))
    )
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/elements/1.1/">',
        "  <channel>",
        f"    <title>{esc(FEED_TITLE)}</title>",
        f"    <link>{SITE_URL}/</link>",
        f"    <description>{esc(FEED_DESC)}</description>",
        "    <language>ru</language>",
        f'    <atom:link href="{SITE_URL}/rss.xml" rel="self" type="application/rss+xml"/>',
        f"    <lastBuildDate>{now}</lastBuildDate>",
    ]
    for it in items:
        lines += [
            "    <item>",
            f"      <title>{esc(it['title'])}</title>",
            f"      <link>{esc(it['url'])}</link>",
            f'      <guid isPermaLink="true">{esc(it["url"])}</guid>',
            f"      <pubDate>{email.utils.format_datetime(it['date'])}</pubDate>",
            f"      <category>{esc(it['section'])}</category>",
            "      <dc:creator>Юрий Лютиков</dc:creator>",
        ]
        if it["desc"]:
            lines.append(f"      <description>{esc(it['desc'])}</description>")
        if it["image"]:
            lines.append(f'      <media:content url="{esc(it["image"])}" medium="image"/>')
        lines.append("    </item>")
    lines += ["  </channel>", "</rss>"]
    return "\n".join(lines) + "\n"


def main() -> int:
    if not SITE.is_dir():
        print(f"Не найдена папка {SITE}", file=sys.stderr)
        return 1
    items = collect()
    (SITE / "rss.xml").write_text(build(items), encoding="utf-8")
    print(f"rss.xml: {len(items)} материалов")
    for it in items[:5]:
        print(f"  {it['date'].date()}  {it['title'][:70]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
