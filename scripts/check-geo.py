#!/usr/bin/env python3
"""check-geo.py — готовность статей к выдаче ИИ (правила — prompts/geo.md).

  python3 scripts/check-geo.py                      # все статьи и сущности
  python3 scripts/check-geo.py site/mma/x/index.html
Код 1 — есть ошибки. С 26.12.2026 блок .brief обязателен; у более старых страниц его может заменять .answer.
"""
import glob
import html
import re
import sys

SINCE = "2026-12-26"
MIN_LEN, MAX_LEN = 180, 420
VAGUE = re.compile(r"^(Он|Она|Они|Это|Этот|Эта|Здесь|Такой|Мы|В этой статье|В статье|Разбираем|Рассказываем)\b")
BLOCKED = re.compile(r'<meta name="(?:robots|googlebot)" content="[^"]*(?:nosnippet|noindex|max-snippet:\s*0)')


def text(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def check(path):
    s = open(path, encoding="utf-8").read()
    m = re.search(r'<article class="article".*?</article>', s, re.S)
    if not m:
        return ['нет <article class="article">']
    a, err = m.group(0), []
    pub = re.search(r'article:published_time" content="([\d-]{10})', s)
    briefs = re.findall(r'<div class="brief">(.*?)</div>', a, re.S)
    if len(briefs) > 1:
        err.append("блоков .brief больше одного")
    if not briefs and (not pub or pub.group(1) >= SINCE or 'class="answer"' not in a):
        err.append("нет блока .brief «Коротко»")
    if briefs:
        b = text(re.sub(r'<p class="brief-label">.*?</p>', "", briefs[0], flags=re.S))
        if not MIN_LEN <= len(b) <= MAX_LEN:
            err.append(f".brief {len(b)} знаков, нужно {MIN_LEN}–{MAX_LEN}")
        if VAGUE.match(b):
            err.append(f".brief начинается не с имени или события: «{b[:40]}»")
        if not re.search(r"\d", b):
            err.append(".brief без единой цифры или даты")
        first_h2 = a.find("<h2")
        if a.find('class="brief"') > (first_h2 if first_h2 > 0 else len(a)):
            err.append(".brief стоит ниже первого H2")
    for label, ok in (("источников с внешними ссылками", re.search(r'class="sources".*?href="https?://', a, re.S)),
                      ("автора в подписи", 'rel="author"' in a), ("видимой даты", "<time datetime=" in a),
                      ("meta description", re.search(r'name="description" content="[^"]{50,}', s))):
        if not ok:
            err.append(f"нет {label}")
    if BLOCKED.search(s):
        err.append("страница закрыта от сниппетов или индекса")
    if any("<cite" not in q for q in re.findall(r"<blockquote.*?</blockquote>", a, re.S)) and pub and pub.group(1) >= SINCE:
        err.append("цитата blockquote без <cite>")
    return err


def main():
    files = sys.argv[1:] or [f for c in ("football", "mma", "around") for f in glob.glob(f"site/{c}/*/index.html")]
    bad = 0
    for f in sorted(files):
        err = check(f)
        if err:
            bad += 1
            print("!! " + f)
            print("\n".join("   - " + e for e in err))
    print(f"\nGEO: страниц {len(files)}, с ошибками {bad}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
