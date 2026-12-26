#!/usr/bin/env python3
"""add-metrika.py — вставляет счётчик Яндекс Метрики (113806735) на все HTML-страницы site/.

Идемпотентен: старые блоки между маркерами удаляются и вставляются заново,
поэтому после смены кода счётчика достаточно поправить константы и перезапустить.

Куда ставится (как можно ближе к началу страницы):
  - <script> — в <head> сразу после <meta charset="utf-8"> (charset должен остаться первым);
  - <noscript> — сразу после <body> (в <head> блок <div><img> внутри <noscript> невалиден).

Использование:
  python3 scripts/add-metrika.py            — проставить на всех страницах
  python3 scripts/add-metrika.py --remove   — убрать со всех страниц
"""
import pathlib
import re
import sys

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
COUNTER_ID = 113806735
START, END = "<!-- Yandex.Metrika counter -->", "<!-- /Yandex.Metrika counter -->"
NS_START, NS_END = "<!-- Yandex.Metrika noscript -->", "<!-- /Yandex.Metrika noscript -->"

SCRIPT = f"""{START}
<script type="text/javascript">
    (function(m,e,t,r,i,k,a){{
        m[i]=m[i]||function(){{(m[i].a=m[i].a||[]).push(arguments)}};
        m[i].l=1*new Date();
        for (var j = 0; j < document.scripts.length; j++) {{if (document.scripts[j].src === r) {{ return; }}}}
        k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)
    }})(window, document,'script','https://mc.yandex.ru/metrika/tag.js?id={COUNTER_ID}', 'ym');

    ym({COUNTER_ID}, 'init', {{ssr:true, webvisor:true, clickmap:true, ecommerce:"dataLayer", referrer: document.referrer, url: location.href, accurateTrackBounce:true, trackLinks:true}});
</script>
{END}"""

NOSCRIPT = f"""{NS_START}
<noscript><div><img src="https://mc.yandex.ru/watch/{COUNTER_ID}" style="position:absolute; left:-9999px;" alt="" /></div></noscript>
{NS_END}"""

BLOCK_RES = [re.compile(r"\n?" + re.escape(s) + r".*?" + re.escape(e), re.S) for s, e in ((START, END), (NS_START, NS_END))]
CHARSET = '<meta charset="utf-8">'


def process(path: pathlib.Path, remove: bool) -> str:
    html = path.read_text(encoding="utf-8")
    clean = html
    for r in BLOCK_RES:
        clean = r.sub("", clean)
    if remove:
        new = clean
    else:
        if clean.count(CHARSET) != 1 or clean.count("<body>") != 1:
            return "ПРОПУСК (нет charset или <body>)"
        new = clean.replace(CHARSET, CHARSET + "\n" + SCRIPT, 1).replace("<body>", "<body>\n" + NOSCRIPT, 1)
    if new != html:
        path.write_text(new, encoding="utf-8")
        return "обновлён"
    return "без изменений"


def main() -> int:
    remove = "--remove" in sys.argv
    stats: dict[str, int] = {}
    for p in sorted(SITE.rglob("*.html")):
        r = process(p, remove)
        stats[r] = stats.get(r, 0) + 1
        if r.startswith("ПРОПУСК"):
            print(f"  {r}: {p.relative_to(SITE)}")
    print("Метрика:", ", ".join(f"{k} — {v}" for k, v in stats.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
