#!/usr/bin/env python3
"""add-banner.py — вставляет рекламный баннер на все HTML-страницы site/.

Идемпотентен: старый блок между маркерами удаляется и вставляется заново,
поэтому после смены ссылки или картинки достаточно поправить константы и перезапустить.

Куда ставится (с 15.11.2026 только статьи и расписание):
  - не ставится на главную, хабы разделов, /about/, /privacy/, /author/ и 404 (EXCLUDE ниже) —
    на служебных страницах реклама беттинга противоречит тексту «не даём советов по ставкам»;
  - статьи и /schedule/ — после первого абзаца текста <p> под </h1> (с 03.11.2026;
    если абзаца в пределах 3000 символов нет — сразу после </h1>).

Индексация: ссылка rel="sponsored nofollow", блок data-nosnippet (не попадает в сниппеты),
картинки лежат в /assets/promo/, закрытой в robots.txt.

Выключатель ENABLED (с 22.11.2026 = False — баннеры скрыты): при False скрипт работает
как --remove и снимает блок со всех страниц, поэтому его можно спокойно оставлять
в пайплайне и в gen-schedule.py. Включить обратно: ENABLED = True + перезапуск + деплой.

Использование:
  python3 scripts/add-banner.py            — проставить на всех страницах (если ENABLED)
  python3 scripts/add-banner.py --remove   — убрать со всех страниц
"""
import pathlib
import re
import sys

ENABLED = False
SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
LINK = "https://lknt.pro/8eeeae"
START, END = "<!-- promo:start -->", "<!-- promo:end -->"

BANNER = f"""{START}
<aside class="promo" data-nosnippet aria-label="Реклама">
  <a class="promo-link" href="{LINK}" target="_blank" rel="sponsored nofollow noopener noreferrer" aria-label="Рекламный баннер">
    <img class="promo-img" src="/assets/promo/banner-1200.jpg" srcset="/assets/promo/banner-720.jpg 720w, /assets/promo/banner-1200.jpg 1200w" sizes="(max-width: 760px) calc(100vw - 32px), 720px" width="1200" height="400" alt="" decoding="async">
  </a>
  <span class="promo-label">Реклама · 18+</span>
</aside>
{END}"""

EXCLUDE = {"index.html", "404.html", "football/index.html", "mma/index.html", "around/index.html"}
EXCLUDE_PREFIX = ("about/", "privacy/", "author/")

BLOCK_RE = re.compile(r"\n?" + re.escape(START) + r".*?" + re.escape(END), re.S)


def process(path: pathlib.Path, remove: bool) -> str:
    html = path.read_text(encoding="utf-8")
    clean = BLOCK_RE.sub("", html)
    rel = path.relative_to(SITE).as_posix()
    if remove or rel in EXCLUDE or rel.startswith(EXCLUDE_PREFIX):
        new = clean
    else:
        if clean.count("</h1>") != 1:
            return f"ПРОПУСК ({clean.count('</h1>')} h1)"
        i = clean.index("</h1>") + len("</h1>")
        m = re.compile(r"<p>.*?</p>", re.S).search(clean, i)
        if m and m.start() - i < 3000:
            i = m.end()
        new = clean[:i] + "\n" + BANNER + clean[i:]
    if new != html:
        path.write_text(new, encoding="utf-8")
        return "обновлён"
    return "без изменений"


def main() -> int:
    remove = "--remove" in sys.argv or not ENABLED
    stats: dict[str, int] = {}
    for p in sorted(SITE.rglob("*.html")):
        r = process(p, remove)
        stats[r] = stats.get(r, 0) + 1
        if r.startswith(("ПРОПУСК", "НЕТ")):
            print(f"  {r}: {p.relative_to(SITE)}")
    print("Баннер" + ("" if ENABLED else " (ВЫКЛЮЧЕН, снимается)") + ":", ", ".join(f"{k} — {v}" for k, v in stats.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
