#!/usr/bin/env python3
"""add-social.py — ссылки на профили Dailysport в соцсетях на всех страницах site/.

Идемпотентен: блоки между маркерами пересобираются при каждом запуске.
Новый профиль = одна строка в PROFILES + перезапуск.

Что делает:
  - футер всех страниц — ссылки после «Конфиденциальность» (rel="me" — сигнал владения профилем);
  - /about/ — абзац «Мы в соцсетях» после блока «Обратная связь»;
  - главная — "sameAs" в JSON-LD Organization (Google связывает профили с сайтом как с одним брендом).

Использование:
  python3 scripts/add-social.py
"""
import json
import pathlib
import re
import sys

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"

# (название в футере, URL, подпись на /about/)
PROFILES = [
    ("X", "https://x.com/dailysportcc", "X — @dailysportcc"),
]

START, END = "<!-- social:start -->", "<!-- social:end -->"
ABOUT_START, ABOUT_END = "<!-- social-about:start -->", "<!-- social-about:end -->"
BLOCK_RE = re.compile(r"\n?[ \t]*" + re.escape(START) + r".*?" + re.escape(END), re.S)
ABOUT_RE = re.compile(r"[ \t]*" + re.escape(ABOUT_START) + r".*?" + re.escape(ABOUT_END) + r"\n\n", re.S)
FOOTER_ANCHOR = '<a href="/privacy/">Конфиденциальность</a>'
ABOUT_ANCHOR = '<div class="callout">'


def link(name: str, url: str) -> str:
    return f'<a href="{url}" rel="me noopener" target="_blank">{name}</a>'


def footer_block() -> str:
    return f"\n        {START}" + "".join(f"\n        {link(n, u)}" for n, u, _ in PROFILES) + f"\n        {END}"


def about_block() -> str:
    items = ", ".join(link(label, u) for _, u, label in PROFILES)
    return f"    {ABOUT_START}\n    <p>Мы в соцсетях: {items}. Там выходят анонсы новых материалов.</p>\n    {ABOUT_END}\n\n"


def set_same_as(html: str) -> str:
    def fix(m: re.Match) -> str:
        d = json.loads(m.group(2))
        if d.get("@type") not in ("Organization", "NewsMediaOrganization"):
            return m.group(0)
        d.pop("sameAs", None)
        if PROFILES:
            d["sameAs"] = [u for _, u, _ in PROFILES]
        return m.group(1) + "\n" + json.dumps(d, ensure_ascii=False, indent=2) + "\n" + m.group(3)
    return re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)', fix, html, flags=re.S)


def process(path: pathlib.Path) -> str:
    html = path.read_text(encoding="utf-8")
    new = ABOUT_RE.sub("", BLOCK_RE.sub("", html))
    if PROFILES:
        if new.count(FOOTER_ANCHOR) != 1:
            return "ПРОПУСК (нет футера)"
        new = new.replace(FOOTER_ANCHOR, FOOTER_ANCHOR + footer_block(), 1)
        if path == SITE / "about" / "index.html":
            if ABOUT_ANCHOR not in new:
                return "ПРОПУСК (нет якоря на /about/)"
            new = new.replace("    " + ABOUT_ANCHOR, about_block() + "    " + ABOUT_ANCHOR, 1)
    if path == SITE / "index.html":
        new = set_same_as(new)
    if new != html:
        path.write_text(new, encoding="utf-8")
        return "обновлён"
    return "без изменений"


def main() -> int:
    stats: dict[str, int] = {}
    for p in sorted(SITE.rglob("*.html")):
        r = process(p)
        stats[r] = stats.get(r, 0) + 1
        if r.startswith("ПРОПУСК"):
            print(f"  {r}: {p.relative_to(SITE)}")
    print("Соцсети:", ", ".join(f"{k} — {v}" for k, v in stats.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
