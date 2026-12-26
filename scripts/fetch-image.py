#!/usr/bin/env python3
"""Скачивает изображение с Wikimedia Commons, сжимает в JPEG и печатает
готовую атрибуцию для подписи под фото.

Используются только файлы со свободными лицензиями (CC BY, CC BY-SA, CC0, PD).
Файлы с несвободной лицензией скрипт отклоняет — это защита от случайного
использования агентских фото.

Использование:
    python3 scripts/fetch-image.py "Lionel Messi Inter Miami" messi-poker-mls
    python3 scripts/fetch-image.py --file "File:PetrYan.jpg" petr-yan

Результат: site/assets/img/{slug}.jpg + строка атрибуции в stdout.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = "dailysport.cc image fetcher/1.0 (editorial use, attribution preserved)"
OUT_DIR = pathlib.Path(__file__).resolve().parent.parent / "site" / "assets" / "img"
TARGET_WIDTH = 1200  # минимум для Google Discover
MAX_KB = 150

ALLOWED = ("cc0", "cc by", "cc-by", "public domain", "pd-", "attribution")
FORBIDDEN = ("fair use", "non-free", "nc", "nd")


def api(params: dict) -> dict:
    url = f"{API}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def pick(query: str | None, exact_file: str | None) -> dict:
    common = {
        "action": "query", "format": "json", "prop": "imageinfo",
        "iiprop": "url|extmetadata|size", "iiurlwidth": TARGET_WIDTH,
    }
    if exact_file:
        data = api({**common, "titles": exact_file})
    else:
        data = api({**common, "generator": "search", "gsrnamespace": 6,
                    "gsrlimit": 8, "gsrsearch": f"{query} filetype:bitmap"})
    pages = (data.get("query") or {}).get("pages") or {}
    candidates = [p for p in pages.values() if p.get("imageinfo")]
    if not candidates:
        sys.exit(f"Ничего не найдено: {exact_file or query}")
    # предпочитаем горизонтальные снимки — под обложку 16:9
    candidates.sort(key=lambda p: (p["imageinfo"][0]["height"] > p["imageinfo"][0]["width"],
                                  -p["imageinfo"][0]["width"]))
    return candidates[0]


def check_license(meta: dict) -> tuple[str, str, str]:
    lic = strip_html(meta.get("LicenseShortName", {}).get("value", ""))
    author = strip_html(meta.get("Artist", {}).get("value", "")) or "неизвестный автор"
    url = strip_html(meta.get("LicenseUrl", {}).get("value", ""))
    low = lic.lower()
    if any(bad in low.split() for bad in FORBIDDEN) or not any(a in low for a in ALLOWED):
        sys.exit(f"ОТКЛОНЕНО: лицензия «{lic}» не является свободной. Файл не скачан.")
    return lic, author, url


def convert(src: pathlib.Path, dst: pathlib.Path) -> None:
    """JPEG, а не WebP: системный sips умеет WebP только читать, а тянуть
    cwebp через brew ради этого не стоит. Качество подбирается автоматически,
    пока файл не уложится в MAX_KB."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    for quality in (68, 55, 45, 35, 28):
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(quality),
                        "-Z", str(TARGET_WIDTH), str(src), "--out", str(dst)],
                       check=True, capture_output=True)
        if dst.stat().st_size / 1024 <= MAX_KB:
            return


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("query", help="поисковый запрос или, с --file, произвольная строка")
    ap.add_argument("slug", help="имя файла без расширения")
    ap.add_argument("--file", dest="exact", help='точное имя, например "File:PetrYan.jpg"')
    args = ap.parse_args()

    page = pick(args.query, args.exact)
    info = page["imageinfo"][0]
    lic, author, lic_url = check_license(info.get("extmetadata", {}))

    src_url = info.get("thumburl") or info["url"]
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        req = urllib.request.Request(src_url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            tmp.write(r.read())
        tmp_path = pathlib.Path(tmp.name)

    out = OUT_DIR / f"{args.slug}.jpg"
    convert(tmp_path, out)
    tmp_path.unlink(missing_ok=True)

    size_kb = out.stat().st_size / 1024
    descr = strip_html(info.get("extmetadata", {}).get("ImageDescription", {}).get("value", ""))[:120]
    file_page = f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(page['title'].replace(' ', '_'))}"

    print(f"Файл:      site/assets/img/{args.slug}.jpg ({size_kb:.0f} КБ)")
    print(f"Источник:  {page['title']}")
    print(f"Описание:  {descr or '—'}")
    print(f"Лицензия:  {lic}")
    print(f"Автор:     {author}")
    print("\nГотовая подпись для <figcaption>:")
    print(f'Фото: {author} / <a href="{file_page}" rel="nofollow noopener" target="_blank">Wikimedia Commons</a>, {lic}')
    if size_kb > 150:
        print(f"\nВНИМАНИЕ: {size_kb:.0f} КБ — больше лимита 150 КБ, сожми сильнее.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
