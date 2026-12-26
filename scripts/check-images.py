#!/usr/bin/env python3
"""Проверка повторов обложек перед деплоем.

Ловит:
1. Один и тот же файл og:image у двух и более статей.
2. Один и тот же исходник с Commons (File:… в figcaption) у разных статей.
3. Тот же снимок под другим именем — другой кроп или пересжатие
   (перцептивный pHash по DCT; порог PHASH_MAX: одинаковый кадр с иным кропом
   даёт ~12, разные снимки на сайте — от 14).
4. Повтор картинки внутри одного грида карточек (главная, хабы).

Использование:
  python3 scripts/check-images.py                             # весь сайт
  python3 scripts/check-images.py mma/ufc-333/index.html ...  # только новые страницы
  python3 scripts/check-images.py --file assets/img/x.jpg     # кандидат до вставки в статью
Код выхода 1, если по проверяемым страницам/файлу есть повтор.
"""
import collections
import glob
import math
import os
import re
import sys

from PIL import Image

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")
HUBS = {"index.html", "mma/index.html", "football/index.html", "around/index.html"}
SKIP_PREFIX = ("schedule/", "about/", "privacy/")
PHASH_MAX = 12
SKIP_IMG = ("favicon", "apple-touch", "og-default")


def phash(path):
    img = Image.open(path).convert("L").resize((32, 32), Image.LANCZOS)
    px = list(img.getdata())
    cos = [[math.cos((2 * x + 1) * u * math.pi / 64) for x in range(32)] for u in range(8)]
    coef = []
    for u in range(8):
        for v in range(8):
            coef.append(sum(px[x * 32 + y] * cos[u][x] * cos[v][y] for x in range(32) for y in range(32)))
    coef = coef[1:]
    med = sorted(coef)[len(coef) // 2]
    return sum(1 << i for i, c in enumerate(coef) if c > med)


def dist(a, b):
    return bin(a ^ b).count("1")


def main():
    os.chdir(SITE)
    args = sys.argv[1:]
    candidate = None
    if args and args[0] == "--file":
        candidate = args[1].replace("site/", "", 1)
        args = []
    targets = set(a.replace("site/", "", 1) for a in args)

    pages = [f for f in glob.glob("**/index.html", recursive=True)
             if f not in HUBS and not f.startswith(SKIP_PREFIX)]
    cover, source = {}, {}
    for f in pages:
        t = open(f).read()
        m = re.search(r'og:image" content="https://dailysport\.cc/(assets/img/[^"]+)"', t)
        if m and os.path.exists(m.group(1)):
            cover[f] = m.group(1)
        fig = re.search(r'<figure class="figure">(.*?)</figure>', t, re.S)
        if fig:
            s = re.search(r'commons\.wikimedia\.org/wiki/(File[^"]+)"', fig.group(1))
            if s:
                source[f] = s.group(1)

    imgs = sorted(p for p in glob.glob("assets/img/*.jpg") if not any(k in p for k in SKIP_IMG))
    hashes = {p: phash(p) for p in imgs}
    used_by = collections.defaultdict(list)
    for f, img in cover.items():
        used_by[img].append(f)

    if candidate:
        h = phash(candidate)
        bad = [(dist(h, hashes[p]), p) for p in imgs if p != candidate and dist(h, hashes[p]) <= PHASH_MAX]
        for d, p in sorted(bad):
            print(f"!! {candidate} похож на {p} (dist {d}); используется: {', '.join(used_by[p]) or 'в теле статей'}")
        print("OK — уникальный снимок" if not bad else f"\nПовторов: {len(bad)}")
        sys.exit(1 if bad else 0)

    problems = []
    for img, fs in used_by.items():
        if len(fs) > 1:
            problems.append((set(fs), f"один файл {img}: " + ", ".join(sorted(fs))))
    by_src = collections.defaultdict(list)
    for f, s in source.items():
        by_src[s].append(f)
    for s, fs in by_src.items():
        if len(fs) > 1 and len({cover.get(f) for f in fs}) > 1:
            problems.append((set(fs), f"один исходник {s}: " + ", ".join(sorted(fs))))
    covers = sorted(set(cover.values()))
    for i, a in enumerate(covers):
        for b in covers[i + 1:]:
            d = dist(hashes[a], hashes[b]) if a in hashes and b in hashes else 99
            if d <= PHASH_MAX:
                fs = set(used_by[a]) | set(used_by[b])
                problems.append((fs, f"тот же снимок (dist {d}) {a} ~ {b}: " + ", ".join(sorted(fs))))
    for hub in HUBS:
        if os.path.exists(hub):
            srcs = re.findall(r'class="cover-img" src="/([^"]+)"', open(hub).read())
            for img, n in collections.Counter(srcs).items():
                if n > 1:
                    problems.append(({hub}, f"грид {hub}: {img} повторяется {n} раз"))
                for other in set(srcs) - {img}:
                    if img < other and img in hashes and other in hashes and dist(hashes[img], hashes[other]) <= PHASH_MAX:
                        problems.append(({hub}, f"грид {hub}: {img} и {other} — один снимок"))

    relevant = [msg for fs, msg in problems if not targets or fs & targets]
    for _, msg in problems:
        print(("!! " if msg in relevant else "   ") + msg)
    print(f"\nПроблем: {len(problems)}, по проверяемым страницам: {len(relevant)}")
    sys.exit(1 if relevant else 0)


if __name__ == "__main__":
    main()
