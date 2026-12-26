#!/usr/bin/env python3
"""gen-home.py — раскладка главной: 6 свежих карточек, остальное по рубрикам компактным списком.

Идемпотентен. Новую карточку добавляют руками первой в «Свежие материалы», скрипт сам переносит
вытесненные карточки в начало их рубрики. Порядок — как в файле, повторы ссылок убираются.

  python3 scripts/gen-home.py
"""
import pathlib
import re

HOME = pathlib.Path(__file__).resolve().parent.parent / "site" / "index.html"
FRESH = 6
RUBRICS = (("mma", "ММА"), ("football", "Футбол"), ("around", "Около спорта"))
CARD_RE = re.compile(r'<article class="card">.*?</article>', re.S)
AREA_RE = re.compile(r'  <h2 class="section-title">Свежие материалы</h2>.*?(?=\n  <section class="about-strip">|\n</main>)', re.S)


def grid(cards: list[str], cls: str = "grid") -> str:
    return f'  <div class="{cls}">\n\n' + "\n\n".join("    " + c for c in cards) + "\n\n  </div>\n"


def compact(card: str) -> str:
    card = re.sub(r'\n\s*<p>.*?</p>', "", card, flags=re.S)
    return re.sub(r'<a class="tag[^>]*>.*?</a> ?', "", card)


def main() -> None:
    page = HOME.read_text(encoding="utf-8")
    area = AREA_RE.search(page).group(0)
    cards: dict[str, str] = {}
    for c in CARD_RE.findall(area):
        cards.setdefault(re.search(r'href="(/[^"]+)"', c).group(1), c)
    urls = list(cards)
    out = '  <h2 class="section-title">Свежие материалы</h2>\n\n' + grid([cards[u] for u in urls[:FRESH]])
    for key, name in RUBRICS:
        rest = [compact(cards[u]) for u in urls[FRESH:] if u.startswith(f"/{key}/")]
        if rest:
            out += f'\n  <h2 class="section-title"><a href="/{key}/">{name}</a></h2>\n\n' + grid(rest, "grid grid--compact")
    HOME.write_text(page.replace(area, out), encoding="utf-8")
    print(f"Главная: карточек {len(cards)}, свежих {min(FRESH, len(cards))}")


if __name__ == "__main__":
    main()
