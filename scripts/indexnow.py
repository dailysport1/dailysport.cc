#!/usr/bin/env python3
"""indexnow.py — уведомляет Яндекс и Bing (протокол IndexNow) об изменённых страницах.

Google IndexNow не поддерживает — для него остаются sitemap и «Проверка URL» в Search Console.

Ключ — файл site/<32 hex>.txt (содержимое = имя файла), лежит в корне сайта.
Перед отправкой скрипт ждёт, пока GitHub Pages начнёт отдавать ключ (до 10 минут),
иначе поисковик не подтвердит владение.

Какие URL отправляются:
  python3 scripts/indexnow.py                 — HTML из site/, изменённые за последние 24 часа
  python3 scripts/indexnow.py --hours 6       — за последние 6 часов
  python3 scripts/indexnow.py --all           — все страницы из sitemap.xml
  python3 scripts/indexnow.py /mma/ufc-333/   — конкретные пути или полные URL

noindex-страницы тоже отправляются: поисковику нужно перекраулить их, чтобы увидеть noindex.
Вызывается из deploy.sh после заливки всей папки site/.
"""
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

SITE_URL = "https://dailysport.cc"
SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
ENDPOINTS = ("https://yandex.com/indexnow", "https://api.indexnow.org/indexnow")
UA = "dailysport-indexnow/1.0"


def find_key() -> str:
    for p in SITE.glob("*.txt"):
        if re.fullmatch(r"[0-9a-f]{32}", p.stem) and p.read_text().strip() == p.stem:
            return p.stem
    sys.exit("Нет ключа IndexNow: site/<32 hex>.txt")


def url_of(path: pathlib.Path) -> str:
    rel = path.relative_to(SITE).as_posix()
    return f"{SITE_URL}/{rel[: -len('index.html')] if rel.endswith('index.html') else rel}"


def changed_urls(hours: float) -> list[str]:
    cutoff = time.time() - hours * 3600
    return sorted(url_of(p) for p in SITE.rglob("*.html") if p.name != "404.html" and p.stat().st_mtime >= cutoff)


def sitemap_urls() -> list[str]:
    return re.findall(r"<loc>(.*?)</loc>", (SITE / "sitemap.xml").read_text(encoding="utf-8"))


def wait_for_key(key: str, timeout: int = 600) -> bool:
    url = f"{SITE_URL}/{key}.txt"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            req = urllib.request.Request(f"{url}?t={int(time.time())}", headers={"User-Agent": UA})
            if urllib.request.urlopen(req, timeout=15).read().decode().strip() == key:
                return True
        except (urllib.error.URLError, TimeoutError):
            pass
        print("  ключ ещё не опубликован, жду 20 с…")
        time.sleep(20)
    return False


def main() -> int:
    args = sys.argv[1:]
    if "--all" in args:
        urls = sitemap_urls()
    elif "--hours" in args:
        urls = changed_urls(float(args[args.index("--hours") + 1]))
    elif args:
        urls = [a if a.startswith("http") else SITE_URL + a for a in args]
    else:
        urls = changed_urls(24)
    if not urls:
        print("IndexNow: изменённых страниц нет")
        return 0
    key = find_key()
    if not wait_for_key(key):
        print(f"IndexNow: {SITE_URL}/{key}.txt не отвечает — повторите позже: python3 scripts/indexnow.py")
        return 1
    payload = json.dumps({"host": SITE_URL.split("//")[1], "key": key,
                          "keyLocation": f"{SITE_URL}/{key}.txt", "urlList": urls[:10000]}).encode()
    ok = True
    for ep in ENDPOINTS:
        req = urllib.request.Request(ep, data=payload, method="POST",
                                     headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA})
        try:
            code = urllib.request.urlopen(req, timeout=30).status
        except urllib.error.HTTPError as e:
            code = e.code
        except urllib.error.URLError as e:
            code = str(e.reason)
        ok &= code in (200, 202)
        print(f"IndexNow {ep}: {code} ({len(urls)} URL)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
