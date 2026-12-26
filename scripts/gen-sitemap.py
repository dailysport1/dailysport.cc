#!/usr/bin/env python3
"""Генерирует site/sitemap.xml по фактическому содержимому site/.

Страницы с <meta name="robots" content="noindex"> в sitemap не попадают —
иначе Search Console будет ругаться на противоречие.

lastmod берётся из <meta property="article:modified_time"> или
<meta property="article:published_time">, иначе — из mtime файла.

Запуск: python3 scripts/gen-sitemap.py
"""

import datetime as dt
import pathlib
import re
import sys

SITE_URL = "https://dailysport.cc"
ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

PRIORITY = {"": "1.0"}          # главная
DEFAULT_HUB_PRIORITY = "0.8"    # /football/, /mma/, /around/
DEFAULT_PAGE_PRIORITY = "0.7"   # статьи
SERVICE_PRIORITY = "0.3"        # about, privacy
SERVICE_PAGES = {"about", "privacy"}

NOINDEX = re.compile(r'<meta\s+name=["\']robots["\']\s+content=["\'][^"\']*noindex', re.I)
MODIFIED = re.compile(r'<meta\s+property=["\']article:modified_time["\']\s+content=["\']([^"\']+)', re.I)
PUBLISHED = re.compile(r'<meta\s+property=["\']article:published_time["\']\s+content=["\']([^"\']+)', re.I)


def lastmod(path: pathlib.Path, html: str) -> str:
    for pattern in (MODIFIED, PUBLISHED):
        m = pattern.search(html)
        if m:
            return m.group(1)[:10]
    return dt.date.fromtimestamp(path.stat().st_mtime).isoformat()


def priority(rel: str) -> str:
    if rel == "":
        return PRIORITY[""]
    parts = rel.strip("/").split("/")
    if parts[0] in SERVICE_PAGES:
        return SERVICE_PRIORITY
    return DEFAULT_HUB_PRIORITY if len(parts) == 1 else DEFAULT_PAGE_PRIORITY


def main() -> int:
    if not SITE.is_dir():
        print(f"Не найдена папка {SITE}", file=sys.stderr)
        return 1

    entries, skipped = [], []
    for path in sorted(SITE.rglob("index.html")):
        html = path.read_text(encoding="utf-8", errors="replace")
        rel = str(path.parent.relative_to(SITE)).replace("\\", "/")
        rel = "" if rel == "." else f"{rel}/"

        if NOINDEX.search(html):
            skipped.append(rel or "/")
            continue

        entries.append((f"{SITE_URL}/{rel}", lastmod(path, html), priority(rel)))

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, mod, prio in entries:
        lines += ["  <url>",
                  f"    <loc>{loc}</loc>",
                  f"    <lastmod>{mod}</lastmod>",
                  f"    <priority>{prio}</priority>",
                  "  </url>"]
    lines.append("</urlset>")

    (SITE / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # индекс сайтмапов — второй URL для отправки в GSC (sitemap.xml с 12.10 висит «Не получено»)
    newest = max(mod for _, mod, _ in entries)
    (SITE / "sitemap_index.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <sitemap>\n    <loc>{SITE_URL}/sitemap.xml</loc>\n    <lastmod>{newest}</lastmod>\n  </sitemap>\n"
        "</sitemapindex>\n", encoding="utf-8")

    print(f"sitemap.xml: {len(entries)} URL")
    for loc, mod, prio in entries:
        print(f"  {prio}  {mod}  {loc}")
    if skipped:
        print(f"пропущено по noindex: {', '.join(skipped)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
