#!/usr/bin/env python3
"""apply-identity.py — фирменный <head> на всех страницах: предзагрузка шрифтов, цвет темы, версия CSS.

Идемпотентен. Блок между маркерами identity заменяет обычный <link rel="stylesheet">, поэтому новую
статью верстают как раньше (со строкой stylesheet из эталона), а скрипт доводит её сам.
Версия CSS — хэш файла: после правки style.css браузеры не показывают старый кэш.
Счёт и рекорд в заголовках («24-3») оборачиваются в <span class="nb">, чтобы не рвались на две строки.
Визуальные правила — prompts/identity.md.

  python3 scripts/apply-identity.py
"""
import hashlib
import pathlib
import re
import sys

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
START, END = "<!-- identity:start -->", "<!-- identity:end -->"
BLOCK_RE = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
HEAD_RE = re.compile(r"<h([123])\b[^>]*>.*?</h\1>", re.S)
SCORE_RE = re.compile(r"(<[^>]*>)|(?<![\w-])(\d+[-–]\d+(?:-\d+)?)(?![\w-])")
LINK_RE = re.compile(r'<link rel="stylesheet" href="/assets/css/style\.css[^"]*">')


def keep_scores(m: re.Match) -> str:
    clean = re.sub(r'<span class="nb">([^<]*)</span>', r"\1", m.group(0))
    return SCORE_RE.sub(lambda s: s.group(1) or f'<span class="nb">{s.group(2)}</span>', clean)


def block(page: str, version: str) -> str:
    fonts = ["sofia-sans-extra-condensed", "sofia-sans"] + (["literata"] if 'class="article"' in page else [])
    preload = "\n".join(
        f'<link rel="preload" href="/assets/fonts/{f}.woff2" as="font" type="font/woff2" crossorigin>' for f in fonts
    )
    return (f'{START}\n<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">\n'
            f'<meta name="theme-color" content="#111214" media="(prefers-color-scheme: dark)">\n'
            f'{preload}\n<link rel="stylesheet" href="/assets/css/style.css?v={version}">\n{END}')


def main() -> int:
    version = hashlib.sha256((SITE / "assets/css/style.css").read_bytes()).hexdigest()[:8]
    changed, bad = 0, 0
    for p in sorted(SITE.rglob("*.html")):
        page = p.read_text(encoding="utf-8")
        target = BLOCK_RE if START in page else LINK_RE
        new, n = target.subn(lambda _: block(page, version), page, count=1)
        new = HEAD_RE.sub(keep_scores, new)
        if not n:
            print(f"  ПРОПУСК (нет stylesheet): {p.relative_to(SITE)}")
            bad += 1
        elif new != page:
            p.write_text(new, encoding="utf-8")
            changed += 1
    print(f"Айдентика: обновлено {changed}, версия CSS {version}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
