#!/usr/bin/env python3
"""add-engage.py — блок «Оцените материал (1–5) + Поделиться» на всех статьях site/.

Идемпотентен: блоки между маркерами пересобираются при каждом запуске.

Куда ставится: только статьи и сущности — site/{football,mma,around}/{slug}/index.html.
Хабы, главная, расписание, служебные страницы не трогаются.
  - <section class="engage"> — перед <section class="sources"> (если его нет — перед
    «Читайте также», иначе перед </article>);
  - <script src="/assets/js/engage.js" defer> — перед </head>.

Ссылки «Поделиться» собираются из canonical и og:title на этапе сборки, поэтому работают
и без JS. Рейтинг — чистый UI: оценка хранится в localStorage посетителя и уходит
в Яндекс Метрику (цель article_rating, параметры рейтинга по URL).
В JSON-LD рейтинг НЕ попадает: aggregateRating/Review на свои статьи запрещены
(self-serving reviews, гайдлайны Google, architecture/site-architecture.md).

Использование:
  python3 scripts/add-engage.py            — проставить на всех статьях
  python3 scripts/add-engage.py --remove   — убрать отовсюду
"""
import html as htmlmod
import pathlib
import re
import sys
from urllib.parse import quote

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
SECTIONS = ("football", "mma", "around")
START, END = "<!-- engage:start -->", "<!-- engage:end -->"
JS_START, JS_END = "<!-- engage-js:start -->", "<!-- engage-js:end -->"
JS_TAG = f'{JS_START}\n<script src="/assets/js/engage.js" defer></script>\n{JS_END}\n'
BLOCK_RE = re.compile(r"[ \t]*" + re.escape(START) + r".*?" + re.escape(END) + r"\n*", re.S)
JS_RE = re.compile(re.escape(JS_START) + r".*?" + re.escape(JS_END) + r"\n?", re.S)


def block(url: str, title: str) -> str:
    u, t = quote(url, safe=""), quote(title, safe="")
    links = [
        ("tg", "Telegram", f"https://t.me/share/url?url={u}&amp;text={t}"),
        ("vk", "ВКонтакте", f"https://vk.com/share.php?url={u}&amp;title={t}"),
        ("wa", "WhatsApp", f"https://wa.me/?text={t}%20{u}"),
        ("ok", "Одноклассники", f"https://connect.ok.ru/offer?url={u}&amp;title={t}"),
        ("x", "X", f"https://x.com/intent/tweet?url={u}&amp;text={t}"),
    ]
    stars = "\n".join(
        f'          <button type="button" class="rate-star" data-value="{i}" role="radio" aria-checked="false" aria-label="{i} из 5">★</button>'
        for i in range(1, 6)
    )
    shares = "\n".join(
        f'          <a class="share-btn share-btn--{k}" href="{h}" target="_blank" rel="nofollow noopener" data-share="{k}">{n}</a>'
        for k, n, h in links
    )
    return f"""    {START}
    <section class="engage" data-nosnippet aria-label="Оценка и поделиться">
      <div class="rate" data-rate hidden>
        <p class="engage-title" id="rate-title">Оцените материал</p>
        <div class="rate-stars" role="radiogroup" aria-labelledby="rate-title">
{stars}
        </div>
        <p class="rate-msg" aria-live="polite"></p>
      </div>
      <div class="share">
        <p class="engage-title">Поделиться</p>
        <div class="share-links">
{shares}
          <button type="button" class="share-btn" data-copy="{htmlmod.escape(url)}" hidden>Скопировать ссылку</button>
          <button type="button" class="share-btn" data-native hidden>Ещё…</button>
        </div>
      </div>
    </section>
    {END}
"""


def meta(page: str, pattern: str):
    m = re.search(pattern, page)
    return htmlmod.unescape(m.group(1)) if m else None


def process(path: pathlib.Path, remove: bool) -> str:
    page = path.read_text(encoding="utf-8")
    new = JS_RE.sub("", BLOCK_RE.sub("", page))
    if not remove:
        url = meta(new, r'<link rel="canonical" href="([^"]+)"')
        title = meta(new, r'<meta property="og:title" content="([^"]+)"') or meta(new, r"<title>(.*?)</title>")
        if not url or not title:
            return "ПРОПУСК (нет canonical/title)"
        m = (re.search(r'[ \t]*<section class="sources"', new) or re.search(r'[ \t]*<section class="related"', new)
             or re.search(r"[ \t]*</article>", new))
        if not m:
            return "ПРОПУСК (нет якоря)"
        new = new[:m.start()] + block(url, title) + "\n" + new[m.start():]
        new = new.replace("</head>", JS_TAG + "</head>", 1)
    if new != page:
        path.write_text(new, encoding="utf-8")
        return "обновлён"
    return "без изменений"


def main() -> int:
    remove = "--remove" in sys.argv
    stats: dict[str, int] = {}
    for sec in SECTIONS:
        for p in sorted((SITE / sec).glob("*/index.html")):
            r = process(p, remove)
            stats[r] = stats.get(r, 0) + 1
            if r.startswith("ПРОПУСК"):
                print(f"  {r}: {p.relative_to(SITE)}")
    print("Оценка/поделиться:", ", ".join(f"{k} — {v}" for k, v in stats.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
