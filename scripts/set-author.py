#!/usr/bin/env python3
"""set-author.py — автор материалов на всех статьях site/ и страница автора.

Идемпотентен, запускать после каждой новой статьи (до gen-sitemap.py).

Что делает:
  - в JSON-LD Article / NewsArticle поле "author" заменяется на Person (AUTHOR ниже);
  - в байлайне <div class="byline"> первая строка — ссылка на страницу автора (rel="author");
  - на странице автора (AUTHOR_PAGE) пересобирается список материалов между маркерами
    <!-- author-articles:start/end --> — все индексируемые статьи, новые сверху.

Использование:
  python3 scripts/set-author.py
"""
from __future__ import annotations

import html as htmllib
import json
import pathlib
import re
import sys

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
SITE_URL = "https://dailysport.cc"
NAME = "Юрий Лютиков"
SLUG = "/author/yuriy-lyutikov/"
AUTHOR = {"@type": "Person", "name": NAME, "url": SITE_URL + SLUG}
AUTHOR_JSON = '"author": { ' + ", ".join(f'"{k}": "{v}"' for k, v in AUTHOR.items()) + " }"
AUTHOR_PAGE = SITE / SLUG.strip("/") / "index.html"
SECTIONS = {"football": "Футбол", "mma": "ММА", "around": "Около спорта"}
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
          "сентября", "октября", "ноября", "декабря"]

LD_RE = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)
AUTHOR_RE = re.compile(r'"author"\s*:\s*\{[^{}]*\}')
BYLINE_RE = re.compile(r'(<div class="byline">\s*)(<strong>[^<]*</strong>|<a [^>]*rel="author"[^>]*>[^<]*</a>)')
BYLINE = f'<a href="{SLUG}" rel="author">{NAME}</a>'
LIST_RE = re.compile(r"(<!-- author-articles:start -->).*?(<!-- author-articles:end -->)", re.S)
NOINDEX_RE = re.compile(r'<meta name="robots" content="[^"]*noindex')


def fix_ld(m: re.Match) -> str:
    body = m.group(2)
    if not re.search(r'"@type"\s*:\s*"(News)?Article"', body):
        return m.group(0)
    body = AUTHOR_RE.sub(AUTHOR_JSON, body, count=1)
    json.loads(body)
    return m.group(1) + body + m.group(3)


def article_info(path: pathlib.Path, html: str) -> dict | None:
    rel = path.relative_to(SITE).parts
    if len(rel) != 3 or rel[0] not in SECTIONS or NOINDEX_RE.search(html):
        return None
    t = re.search(r"<h1>(.*?)</h1>", html, re.S)
    d = re.search(r'<meta property="article:published_time" content="(\d{4})-(\d{2})-(\d{2})', html)
    if not t or not d:
        return None
    return {"url": "/" + "/".join(rel[:2]) + "/", "title": re.sub(r"<[^>]+>", "", t.group(1)).strip(),
            "date": "-".join(d.groups()), "human": f"{int(d.group(3))} {MONTHS[int(d.group(2)) - 1]} {d.group(1)}",
            "section": SECTIONS[rel[0]]}


def main() -> int:
    changed, items = 0, []
    for p in sorted(SITE.rglob("*.html")):
        html = p.read_text(encoding="utf-8")
        new = LD_RE.sub(fix_ld, html)
        new = BYLINE_RE.sub(lambda m: m.group(1) + BYLINE, new)
        if new != html:
            p.write_text(new, encoding="utf-8")
            changed += 1
        info = article_info(p, new)
        if info:
            items.append(info)
    items.sort(key=lambda i: (i["date"], i["url"]), reverse=True)
    if AUTHOR_PAGE.exists():
        lines = ["<!-- author-articles:start -->", '    <ul class="author-list">']
        for i in items:
            lines.append(f'      <li><time datetime="{i["date"]}">{i["human"]}</time> · {i["section"]} · '
                         f'<a href="{i["url"]}">{htmllib.escape(i["title"], quote=False)}</a></li>')
        lines += ["    </ul>", "    <!-- author-articles:end -->"]
        page = AUTHOR_PAGE.read_text(encoding="utf-8")
        new = LIST_RE.sub(lambda m: "\n".join(lines), page)
        if new != page:
            AUTHOR_PAGE.write_text(new, encoding="utf-8")
            changed += 1
    print(f"Автор: обновлено файлов — {changed}, материалов на странице автора — {len(items)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
