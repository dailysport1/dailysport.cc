#!/usr/bin/env python3
"""Генерирует раздел «Расписание» из data/schedule/*.json.

Выход:
    site/schedule/index.html            хаб: ближайшие события обоих видов спорта
    site/schedule/football/index.html   матчи по турнирам
    site/schedule/mma/index.html        турниры ММА по сегментам карда

Зачем генератор: таблица «пять часовых поясов × десятки матчей» руками не
обновляется без ошибок. Правишь JSON → запускаешь скрипт → deploy.sh site/.

Правила, зашитые в шаблон (см. AGENTS.md, раздел 6):
- время хранится по МСК, остальные пояса считаются (Минск = МСК, Алматы/Ташкент = +2, Бишкек = +3);
- SportsEvent только полный: name, startDate с поясом, endDate, location с адресом,
  eventStatus, eventAttendanceMode, organizer, homeTeam/awayTeam или performer;
- «где смотреть» выводится ровно как записано в JSON — только официальные вещатели
  или «не объявлен»; никаких стримов, зеркал и букмекеров;
- плашка статуса под standfirst: official / media / unconfirmed — худший статус среди событий;
- «Итоги» (results), «Главное на неделе» (highlight у матча/турнира) и ссылки на страницы-сущности
  (ENTITIES) — чтобы расписание питало кластеры, а не жило отдельно.

Запуск: python3 scripts/gen-schedule.py
"""

from __future__ import annotations

import datetime as dt
import html
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "schedule"
SITE = ROOT / "site"
BASE = "https://dailysport.cc"
OG_IMAGE = f"{BASE}/assets/img/og-default.jpg"

MSK = dt.timezone(dt.timedelta(hours=3))
ZONES = [("Москва, Минск", 0), ("Алматы, Ташкент", 2), ("Бишкек", 3)]

WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
MONTHS_GEN = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля",
              "августа", "сентября", "октября", "ноября", "декабря"]

STATUS_LABEL = {
    "official": ("status--official", "Подтверждено официально — время и площадки по данным лиг и промоушенов"),
    "media": ("status--media", "Частично по данным СМИ — у отмеченных событий официальное время ещё не опубликовано"),
    "unconfirmed": ("status--unconfirmed", "Не подтверждено — есть события с неподтверждённой датой или временем"),
}
STATUS_RANK = {"official": 0, "media": 1, "unconfirmed": 2}
STATUS_SHORT = {"official": "официально", "media": "по данным СМИ", "unconfirmed": "не подтверждено"}

ORGANIZER_URL = {
    "UFC": "https://www.ufc.com/", "ACA": "https://aca-mma.com/", "PFL": "https://pflmma.com/",
    "ONE Championship": "https://www.onefc.com/", "RAF": "https://www.realamericanfreestyle.com/",
}

# Организаторы футбольных турниров по ключу competitions[].key в football.json:
# официальное название организации + официальный сайт (поле organizer.url в SportsEvent).
FOOTBALL_ORGANIZER = {
    "rpl": ("Российская премьер-лига", "https://premierliga.ru/"),
    "ucl": ("UEFA", "https://www.uefa.com/"),
    "uclw": ("UEFA", "https://www.uefa.com/"),
    "uel": ("UEFA", "https://www.uefa.com/"),
    "uecl": ("UEFA", "https://www.uefa.com/"),
    "kairat": ("UEFA", "https://www.uefa.com/"),
}


# Страницы-сущности: имя в расписании → URL справки. Ссылка ставится автоматически
# на команду/бойца в таблицах и в блоке «Справочник». Новую сущность — добавить сюда.
ENTITIES = {
    "«Зенит»": ("/football/zenit/", "«Зенит»: трофеи, состав, таблица и календарь"),
    "Россия": ("/football/sbornaya-rossii/", "Сборная России: состав, результаты, ближайшие матчи"),
    "Хамзат Чимаев": ("/mma/khamzat-chimaev/", "Хамзат Чимаев: рекорд, следующий бой, RAF"),
    "Арман Царукян": ("/mma/arman-tsarukyan/", "Арман Царукян: рекорд и следующий бой"),
    "Валентина Шевченко": ("/mma/valentina-shevchenko/", "Валентина Шевченко: титул, рекорд, возвращение"),
    "«Спартак»": ("/football/spartak/", "«Спартак»: сколько раз чемпион, состав и таблица"),
    "Умар Нурмагомедов": ("/mma/umar-nurmagomedov/", "Умар Нурмагомедов: рекорд и следующий бой"),
    "Пётр Ян": ("/mma/petr-yan/", "Пётр Ян: рекорд, все бои в UFC и кто следующий"),
    "Мераб Двалишвили": ("/mma/petr-yan/", "Пётр Ян: рекорд, все бои в UFC и кто следующий"),
    "Алексей Батраков": ("/football/aleksey-batrakov/", "Алексей Батраков: статистика и зарплата в «Галатасарае»"),
    "Матвей Сафонов": ("/football/matvei-safonov/", "Матвей Сафонов: статистика и зарплата в ПСЖ"),
}


def plural(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    return few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def team_html(name: str) -> str:
    e = ENTITIES.get(name)
    return f'<a href="{e[0]}">{esc(name)}</a>' if e else esc(name)


def entity_refs(names) -> list[tuple[str, str]]:
    seen, out = set(), []
    for n in names:
        for key, (href, title) in ENTITIES.items():
            if key in n and href not in seen:
                seen.add(href)
                out.append((href, title))
    return out


def results_html(results: list[dict], title: str = "Итоги прошлой недели") -> str:
    if not results:
        return ""
    lis = []
    for r in sorted(results, key=lambda r: r["date"]):
        d = dt.date.fromisoformat(r["date"])
        more = f' <a href="{r["link"]}">Подробнее</a>' if r.get("link") else ""
        lis.append(f'\n        <li><strong>{ru_date(d, False)}.</strong> {esc(r["text"])}{more}</li>')
    return f'\n    <section class="schedule-results">\n      <h2>{esc(title)}</h2>\n      <ul>{"".join(lis)}\n      </ul>\n    </section>\n'


def refs_html(refs: list[tuple[str, str]]) -> str:
    if not refs:
        return ""
    lis = "".join(f'<li><a href="{h}">{esc(t)}</a></li>' for h, t in refs)
    return f'\n    <nav class="schedule-refs" aria-label="Справочник"><h2>Справочник: клубы и бойцы из расписания</h2><ul>{lis}</ul></nav>\n'


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def ru_date(d: dt.date, weekday: bool = True) -> str:
    s = f"{d.day} {MONTHS_GEN[d.month - 1]}"
    return f"{WEEKDAYS[d.weekday()]}, {s}" if weekday else s


def ru_date_full(d: dt.date) -> str:
    return f"{d.day} {MONTHS_GEN[d.month - 1]} {d.year}"


def parse_msk(date: str, time: str | None = None) -> dt.datetime:
    iso = date if time is None else f"{date}T{time}"
    return dt.datetime.fromisoformat(iso).replace(tzinfo=MSK)


def shifted(t: dt.datetime, hours: int) -> str:
    s = t + dt.timedelta(hours=hours)
    return s.strftime("%H:%M") + (f" ({s.day:02d}.{s.month:02d})" if s.date() != t.date() else "")


def worst_status(items) -> str:
    return max((i.get("status", "official") for i in items), key=lambda s: STATUS_RANK[s], default="official")


def load(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


# --- Куски шаблона (копируются со статей, меняется только aria-current) -----

def head(title: str, description: str, url: str, jsonld: list[dict], updated: str) -> str:
    ld = "\n".join(
        f'<script type="application/ld+json">\n{json.dumps(b, ensure_ascii=False, indent=2)}\n</script>' for b in jsonld
    )
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="/assets/img/favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png">
<link rel="icon" type="image/png" sizes="16x16" href="/assets/img/favicon-16.png">
<link rel="apple-touch-icon" sizes="180x180" href="/assets/img/apple-touch-icon.png">
<link rel="icon" type="image/png" sizes="512x512" href="/assets/img/favicon.png">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Dailysport">
<meta property="og:locale" content="ru_RU">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{OG_IMAGE}">
<meta property="og:updated_time" content="{updated}T12:00:00+03:00">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/assets/css/style.css">
{ld}
</head>
<body>

<header class="site-header">
  <div class="wrap header-row">
    <a class="logo" href="/">daily<span>sport</span></a>
    <nav class="nav" aria-label="Основные разделы">
      <a href="/football/">Футбол</a>
      <a href="/mma/">ММА</a>
      <a href="/schedule/" aria-current="page">Расписание</a>
      <a href="/around/">Около спорта</a>
    </nav>
  </div>
</header>

<main class="wrap">
"""


FOOTER = """
</main>

<footer class="site-footer">
  <div class="wrap">
    <div class="footer-row">
      <div>© 2026 Dailysport — статьи, факты и мнения о футболе и ММА</div>
      <nav aria-label="Служебные страницы">
        <a href="/about/">О сайте</a>
        <a href="/privacy/">Конфиденциальность</a>
      </nav>
    </div>
    <p class="disclaimer">Dailysport — независимое издание. Мы не связаны с UFC, РФС, УЕФА, ФИФА и клубами, о которых пишем. Все утверждения о фактах сопровождаются ссылками на источники.</p>
  </div>
</footer>

</body>
</html>
"""


def crumbs(*items: tuple[str, str | None]) -> str:
    lis = "".join(
        f'<li><a href="{href}">{esc(name)}</a></li>' if href else f'<li aria-current="page">{esc(name)}</li>'
        for name, href in items
    )
    return f'\n  <nav class="crumbs" aria-label="Хлебные крошки">\n    <ol>{lis}</ol>\n  </nav>\n'


def breadcrumb_ld(*items: tuple[str, str | None]) -> dict:
    return {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, **({"item": f"{BASE}{href}"} if href else {})}
            for i, (name, href) in enumerate(items)
        ],
    }


def faq_ld(faq: list[dict]) -> dict:
    return {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faq
        ],
    }


def faq_html(faq: list[dict]) -> str:
    items = "".join(f'\n      <details>\n        <summary>{esc(f["q"])}</summary>\n        <p>{esc(f["a"])}</p>\n      </details>' for f in faq)
    return f'\n    <section class="faq" aria-labelledby="faq-title">\n      <h2 id="faq-title">Частые вопросы</h2>{items}\n    </section>\n'


def sources_html(sources: list[dict]) -> str:
    seen, lis = set(), []
    for s in sorted(sources, key=lambda s: s.get("level", 3)):
        if s["url"] in seen:
            continue
        seen.add(s["url"])
        rel = ' rel="noopener"' if s.get("level") == 1 else ' rel="nofollow noopener"'
        lis.append(f'\n        <li><a href="{esc(s["url"])}"{rel} target="_blank">{esc(s["title"])}</a></li>')
    return f'\n    <section class="sources">\n      <h2>Источники</h2>\n      <ol>{"".join(lis)}\n      </ol>\n    </section>\n'


def discrepancies_html(items: list[str]) -> str:
    if not items:
        return ""
    lis = "".join(f"\n      <li>{esc(i)}</li>" for i in items)
    return f'\n    <h2>Расхождения в источниках</h2>\n    <ul>{lis}\n    </ul>\n'


def status_html(status: str) -> str:
    cls, text = STATUS_LABEL[status]
    return f'    <span class="status {cls}">{text}</span>\n'


def updated_html(updated: str, period: dict) -> str:
    u = dt.date.fromisoformat(updated)
    a, b = dt.date.fromisoformat(period["from"]), dt.date.fromisoformat(period["to"])
    return (f'    <p class="updated"><strong>Обновлено {ru_date_full(u)}.</strong> Период: {ru_date(a, False)} — '
            f'{ru_date(b, False)}. Время по МСК; Минск совпадает с Москвой, Алматы и Ташкент +2 часа, Бишкек +3. '
            f'Следующее плановое обновление — в воскресенье.</p>\n')


def broadcast_html(b: dict, note: str | None = None) -> str:
    rows = "".join(f'<tr><th scope="row">{esc(k)}</th><td>{esc(v)}</td></tr>' for k, v in b.items())
    n = f'\n      <p class="broadcast-note">{esc(note)}</p>' if note else ""
    return (f'\n      <div class="table-wrap broadcast"><table><caption>Где смотреть — только официальные вещатели</caption>'
            f'<tbody>{rows}</tbody></table></div>{n}\n')


# --- Футбол -------------------------------------------------------------------

def match_start(m: dict) -> dt.datetime:
    return parse_msk(m["date"], m["time_msk"])


def football_organizer(comp: dict) -> dict:
    name, url = FOOTBALL_ORGANIZER.get(comp.get("key", ""), (comp["name"].split(",")[0], None))
    org = {"@type": "SportsOrganization", "name": name}
    if url:
        org["url"] = url
    return org


def match_event_ld(m: dict, comp: dict) -> dict:
    start = match_start(m)
    name = f'{m["home"]} — {m["away"]}'.replace("«", "").replace("»", "")
    place = {"@type": "Place", "name": m.get("venue") or m["city"],
             "address": {"@type": "PostalAddress", "addressLocality": m["city"], "addressCountry": m["country"]}}
    ev = {
        "@type": "SportsEvent", "name": f"{name} — {m['round']}", "sport": "Football",
        "startDate": start.isoformat(), "endDate": (start + dt.timedelta(hours=2)).isoformat(),
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "location": place,
        "homeTeam": {"@type": "SportsTeam", "name": m["home"].replace("«", "").replace("»", "")},
        "awayTeam": {"@type": "SportsTeam", "name": m["away"].replace("«", "").replace("»", "")},
        "performer": [
            {"@type": "SportsTeam", "name": m["home"].replace("«", "").replace("»", "")},
            {"@type": "SportsTeam", "name": m["away"].replace("«", "").replace("»", "")},
        ],
        "organizer": football_organizer(comp),
        "image": OG_IMAGE,
        "description": f'{m["home"]} — {m["away"]}, {m["round"]}, {ru_date_full(start.date())}, {m["time_msk"]} МСК, {m["city"]}.',
    }
    if m.get("link"):
        ev["url"] = f"{BASE}{m['link']}"
    return ev


def football_table(comp: dict) -> str:
    rows, last_date = [], None
    for m in sorted(comp["matches"], key=match_start):
        t = match_start(m)
        date_cell = ru_date(t.date()) if m["date"] != last_date else ""
        last_date = m["date"]
        zones = "".join(f"<td>{shifted(t, h)}</td>" for _, h in ZONES)
        where = f'{m["city"]}' + (f', {m["venue"]}' if m.get("venue") else "")
        pair = f'<strong>{team_html(m["home"])} — {team_html(m["away"])}</strong>'
        flags = []
        if m.get("status", "official") != "official":
            flags.append(STATUS_SHORT[m["status"]])
        if m.get("note"):
            flags.append(m["note"])
        extra = f'<br><small>{esc("; ".join(flags))}</small>' if flags else ""
        if m.get("link"):
            extra += f'<br><small><a href="{m["link"]}">разбор матча</a></small>'
        rows.append(f'<tr><td>{date_cell}</td><td>{pair}{extra}</td>{zones}<td>{esc(where)}</td></tr>')
    heads = "".join(f"<th>{z}</th>" for z, _ in ZONES)
    return (f'\n      <div class="table-wrap"><table>\n        <caption>{esc(comp["name"])}: время начала по городам</caption>'
            f'\n        <thead><tr><th>Дата</th><th>Матч</th>{heads}<th>Где играют</th></tr></thead>'
            f'\n        <tbody>{"".join(rows)}</tbody>\n      </table></div>\n')


def render_football(d: dict) -> tuple[str, list[dict]]:
    url = f"{BASE}/schedule/football/"
    all_matches = [(m, c) for c in d["competitions"] for m in c["matches"]]
    all_matches.sort(key=lambda mc: match_start(mc[0]))
    status = worst_status([m for m, _ in all_matches])
    events = [match_event_ld(m, c) for m, c in all_matches]

    jsonld = [
        {"@context": "https://schema.org", "@type": "CollectionPage", "name": d["h1"], "url": url,
         "inLanguage": "ru-RU", "description": d["description"], "dateModified": d["updated"],
         "publisher": {"@type": "Organization", "name": "Dailysport", "url": f"{BASE}/", "logo": {"@type": "ImageObject", "url": f"{BASE}/assets/img/favicon.png", "width": 512, "height": 512}},
         "mainEntity": {"@type": "ItemList", "numberOfItems": len(events),
                        "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": e} for i, e in enumerate(events)]}},
        breadcrumb_ld(("Главная", "/"), ("Расписание", "/schedule/"), ("Футбол", None)),
        faq_ld(d["faq"]),
    ]

    out = [head(d["title"], d["description"], url, jsonld, d["updated"])]
    out.append(crumbs(("Главная", "/"), ("Расписание", "/schedule/"), ("Футбол", None)))
    out.append('\n  <article class="article schedule">\n    <a class="tag tag--football" href="/football/">Футбол</a>\n')
    out.append(f'    <h1>{esc(d["h1"])}</h1>\n    <p class="standfirst">{esc(d["standfirst"])}</p>\n')
    out.append(status_html(status))
    out.append(updated_html(d["updated"], d["period"]))

    if all_matches:
        m, c = all_matches[0]
        t = match_start(m)
        zones = "".join(f'<tr><td>{z}</td><td>{shifted(t, h)}</td></tr>' for z, h in ZONES)
        out.append(f'\n    <div class="answer">\n      <p><strong>Ближайший матч:</strong> {esc(m["home"])} — {esc(m["away"])}, '
                   f'{esc(m["round"].lower())}, {ru_date(t.date())}, {esc(m["city"])}. Где смотреть: {esc(c["broadcast"].get("Россия", "не объявлен"))}.</p>'
                   f'\n      <div class="table-wrap"><table><tbody>{zones}</tbody></table></div>\n    </div>\n')

    out.append(f'\n    <p>{esc(d["intro"])}</p>\n')
    out.append(results_html(d.get("results", [])))

    out.append('\n    <nav class="schedule-toc" aria-label="Турниры"><ul>')
    for c in d["competitions"]:
        n = len(c["matches"])
        out.append(f'<li><a href="#{c["key"]}">{esc(c["name"])}</a> <small>{n} {plural(n, "матч", "матча", "матчей")}</small></li>' if n
                   else f'<li><a href="#{c["key"]}">{esc(c["name"])}</a> <small>пауза</small></li>')
    out.append('</ul></nav>\n')

    sources = []
    for c in d["competitions"]:
        out.append(f'\n    <section class="schedule-block" id="{c["key"]}">\n      <h2>{esc(c["name"])}</h2>\n')
        if c.get("next_note"):
            out.append(f'      <p>{esc(c["next_note"])}</p>\n')
        if c["matches"]:
            out.append(football_table(c))
        out.append(broadcast_html(c["broadcast"], c.get("broadcast_note")))
        out.append('    </section>\n')
        sources += c.get("sources", [])

    out.append(refs_html(entity_refs([m["home"] for m, _ in all_matches] + [m["away"] for m, _ in all_matches])))
    out.append(discrepancies_html(d.get("discrepancies", [])))
    out.append(faq_html(d["faq"]))
    out.append(sources_html(sources))
    out.append(related_html([("/schedule/mma/", "Ближайшие бои UFC и ММА: расписание турниров по МСК")] + d.get("related", [])))
    out.append('  </article>\n')
    out.append(FOOTER)
    return "".join(out), events


# --- ММА ----------------------------------------------------------------------

def seg_time(s: dict) -> dt.datetime:
    return dt.datetime.fromisoformat(s["msk"]).replace(tzinfo=MSK)


def event_start(e: dict) -> dt.datetime:
    return min(seg_time(s) for s in e["segments"])


def mma_event_ld(e: dict) -> dict:
    start, end = event_start(e), max(seg_time(s) for s in e["segments"]) + dt.timedelta(hours=3)
    performers = [{"@type": "Person", "name": e["main"]["a"]}, {"@type": "Person", "name": e["main"]["b"]}]
    ev = {
        "@type": "SportsEvent", "name": e["name"], "sport": "Mixed martial arts",
        "startDate": start.isoformat(), "endDate": end.isoformat(),
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "location": {"@type": "Place", "name": e["venue"],
                     "address": {"@type": "PostalAddress", "addressLocality": e["city"], "addressCountry": e["country"]}},
        "performer": performers,
        "organizer": {"@type": "SportsOrganization", "name": e["org"], **({"url": ORGANIZER_URL[e["org"]]} if e["org"] in ORGANIZER_URL else {})},
        "image": OG_IMAGE,
        "description": f'{e["name"]}: {e["main"]["a"]} — {e["main"]["b"]}, {e["main"]["what"]}. {e["city"]}, {ru_date_full(dt.date.fromisoformat(e["date_local"]))}.',
    }
    if e.get("link"):
        ev["url"] = f"{BASE}{e['link']}"
    return ev


def mma_event_html(e: dict) -> str:
    start = event_start(e)
    rows = []
    for s in e["segments"]:
        t = seg_time(s)
        flag = " <small>(не подтверждено)</small>" if s.get("unconfirmed") else ""
        rows.append(f'<tr><th scope="row">{esc(s["name"])}{flag}</th>' + "".join(f"<td>{shifted(t, h)}</td>" for _, h in ZONES) + "</tr>")
    heads = "".join(f"<th>{z}</th>" for z, _ in ZONES)
    title = f'<a href="{e["link"]}">{esc(e["name"])}</a>' if e.get("link") else esc(e["name"])
    status = f' <span class="status status--{e["status"]} status--inline">{STATUS_SHORT[e["status"]]}</span>' if e["status"] != "official" else ""
    parts = [f'\n    <section class="schedule-block" id="{e["key"]}">\n      <h2>{title}{status}</h2>\n',
             f'      <p class="meta">{ru_date(start.date())} по МСК · {esc(e["venue"])}, {esc(e["city"])}, {esc(e["country"])} · {esc(e["org"])}</p>\n',
             f'      <p><strong>Главный бой:</strong> {team_html(e["main"]["a"])} — {team_html(e["main"]["b"])}, {esc(e["main"]["what"])}.']
    if e.get("comain"):
        parts.append(f' <strong>Со-главный:</strong> {team_html(e["comain"]["a"])} — {team_html(e["comain"]["b"])}, {esc(e["comain"]["what"])}.')
    parts.append('</p>\n')
    parts.append(f'\n      <div class="table-wrap"><table>\n        <caption>{esc(e["name"])}: время по городам</caption>'
                 f'\n        <thead><tr><th>Сегмент</th>{heads}</tr></thead><tbody>{"".join(rows)}</tbody>\n      </table></div>\n')
    if e.get("cis"):
        parts.append('      <p><strong>Бойцы из России и СНГ:</strong></p>\n      <ul>' + "".join(f"<li>{esc(c)}</li>" for c in e["cis"]) + "</ul>\n")
    parts.append(broadcast_html(e["broadcast"]))
    if e.get("note"):
        parts.append(f'      <p><small>{esc(e["note"])}</small></p>\n')
    parts.append('    </section>\n')
    return "".join(parts)


def render_mma(d: dict) -> tuple[str, list[dict]]:
    url = f"{BASE}/schedule/mma/"
    events_sorted = sorted(d["events"], key=event_start)
    status = worst_status(events_sorted)
    events = [mma_event_ld(e) for e in events_sorted]

    jsonld = [
        {"@context": "https://schema.org", "@type": "CollectionPage", "name": d["h1"], "url": url,
         "inLanguage": "ru-RU", "description": d["description"], "dateModified": d["updated"],
         "publisher": {"@type": "Organization", "name": "Dailysport", "url": f"{BASE}/", "logo": {"@type": "ImageObject", "url": f"{BASE}/assets/img/favicon.png", "width": 512, "height": 512}},
         "mainEntity": {"@type": "ItemList", "numberOfItems": len(events),
                        "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": e} for i, e in enumerate(events)]}},
        breadcrumb_ld(("Главная", "/"), ("Расписание", "/schedule/"), ("ММА", None)),
        faq_ld(d["faq"]),
    ]

    out = [head(d["title"], d["description"], url, jsonld, d["updated"])]
    out.append(crumbs(("Главная", "/"), ("Расписание", "/schedule/"), ("ММА", None)))
    out.append('\n  <article class="article schedule">\n    <a class="tag tag--mma" href="/mma/">ММА</a>\n')
    out.append(f'    <h1>{esc(d["h1"])}</h1>\n    <p class="standfirst">{esc(d["standfirst"])}</p>\n')
    out.append(status_html(status))
    out.append(updated_html(d["updated"], d["period"]))

    main_ufc = next((e for e in events_sorted if e["org"] == "UFC"), events_sorted[0])
    seg = max(main_ufc["segments"], key=seg_time)
    t = seg_time(seg)
    zones = "".join(f'<tr><td>{z}</td><td>{shifted(t, h)}</td></tr>' for z, h in ZONES)
    out.append(f'\n    <div class="answer">\n      <p><strong>Ближайший турнир UFC:</strong> {esc(main_ufc["name"])}, {esc(seg["name"].lower())} — '
               f'{ru_date(t.date())}. Где смотреть: {esc(main_ufc["broadcast"].get("Официально", "не объявлен"))}.</p>'
               f'\n      <div class="table-wrap"><table><tbody>{zones}</tbody></table></div>\n    </div>\n')
    out.append(f'\n    <p>{esc(d["intro"])}</p>\n')
    out.append(results_html(d.get("results", []), "Итоги прошлых выходных"))

    out.append('\n    <nav class="schedule-toc" aria-label="Турниры"><ul>')
    for e in events_sorted:
        out.append(f'<li><a href="#{e["key"]}">{esc(e["name"])}</a> <small>{ru_date(event_start(e).date(), False)}</small></li>')
    out.append('</ul></nav>\n')

    for e in events_sorted:
        out.append(mma_event_html(e))

    if d.get("next"):
        def next_li(n) -> str:
            n = n if isinstance(n, dict) else {"text": n}
            more = f' <a href="{n["link"]}">Подробнее</a>' if n.get("link") else ""
            return f"<li>{esc(n['text'])}{more}</li>"
        out.append('\n    <h2>Дальше в календаре</h2>\n    <ul>' + "".join(next_li(n) for n in d["next"]) + "</ul>\n")

    names = [x for e in events_sorted for k in ("main", "comain") if e.get(k) for x in (e[k]["a"], e[k]["b"])]
    names += [n["text"] if isinstance(n, dict) else n for n in d.get("next", [])]
    out.append(refs_html(entity_refs(names)))

    out.append(discrepancies_html(d.get("discrepancies", [])))
    out.append(faq_html(d["faq"]))
    out.append(sources_html([s for e in events_sorted for s in e.get("sources", [])]))
    out.append(related_html([("/schedule/football/", "Расписание матчей по футболу на неделю: во сколько по МСК")] + d.get("related", [])))
    out.append('  </article>\n')
    out.append(FOOTER)
    return "".join(out), events


# --- Хаб ----------------------------------------------------------------------

def related_html(links: list[tuple[str, str]]) -> str:
    lis = "".join(f'\n        <li><a href="{h}">{esc(t)}</a></li>' for h, t in links)
    return f'\n    <section class="related">\n      <h2>Читайте также</h2>\n      <ul>{lis}\n      </ul>\n    </section>\n'


def render_hub(fb: dict, mma: dict, fb_events: list[dict], mma_events: list[dict]) -> str:
    url = f"{BASE}/schedule/"
    updated = max(fb["updated"], mma["updated"])
    period = {"from": min(fb["period"]["from"], mma["period"]["from"]), "to": max(fb["period"]["to"], mma["period"]["to"])}
    p_from, p_to = dt.date.fromisoformat(period["from"]), dt.date.fromisoformat(period["to"])
    title = "Расписание матчей и боёв на неделю: футбол и ММА по МСК"
    comps = [c["name"].split(" — ")[0] for c in fb["competitions"] if c["matches"]]
    orgs = list(dict.fromkeys(e["org"].replace(" Championship", "") for e in mma["events"]))
    description = (f"Футбол и ММА по МСК и Алматы с {ru_date(p_from, False)} по {ru_date(p_to, False)}: "
                   f"{', '.join(comps[:4])}, {', '.join(orgs[:3])}. Только официальные вещатели.")
    if len(description) > 160:
        description = description[:157].rsplit(" ", 1)[0] + "…"

    items: list[tuple[dt.datetime, str, str, str, str | None]] = []
    picks: list[tuple[dt.datetime, str, str, str, str]] = []
    for c in fb["competitions"]:
        for m in c["matches"]:
            t = match_start(m)
            link = m.get("link") or "/schedule/football/"
            items.append((t, "football", f'{m["home"]} — {m["away"]}', f'{m["round"]} · {m["city"]}', link))
            if m.get("highlight"):
                picks.append((t, "football", f'{m["home"]} — {m["away"]}', m["highlight"], link))
    for e in mma["events"]:
        seg = max(e["segments"], key=seg_time)
        link = e.get("link") or f'/schedule/mma/#{e["key"]}'
        items.append((seg_time(seg), "mma", e["name"], f'{seg["name"]} · {e["main"]["a"]} — {e["main"]["b"]} · {e["city"]}', link))
        if e.get("highlight") or e["org"] == "UFC":
            picks.append((seg_time(seg), "mma", e["name"], e.get("highlight") or f'{e["main"]["a"]} — {e["main"]["b"]}, {e["main"]["what"]}.', link))
    items.sort(key=lambda i: i[0])
    picks.sort(key=lambda i: i[0])

    def week_table(rows_items, caption: str) -> str:
        rows, last = [], None
        for t, kind, name, sub, link in rows_items:
            date_cell = ru_date(t.date()) if t.date() != last else ""
            last = t.date()
            tag = f'<a class="tag tag--{kind}" href="/schedule/{kind}/">{"Футбол" if kind == "football" else "ММА"}</a>'
            rows.append(f'<tr><td>{date_cell}</td><td>{shifted(t, 0)}</td><td>{shifted(t, 2)}</td>'
                        f'<td>{tag} <a href="{link}"><strong>{esc(name)}</strong></a><br><small>{esc(sub)}</small></td></tr>')
        return ('\n    <div class="table-wrap"><table>\n      <caption>' + esc(caption) + '</caption>'
                '\n      <thead><tr><th>Дата</th><th>МСК</th><th>Алматы</th><th>Событие</th></tr></thead>'
                f'\n      <tbody>{"".join(rows)}</tbody>\n    </table></div>\n')

    faq = [
        {"q": "Что это за страница?", "a": "Сводное расписание: все футбольные матчи и турниры ММА, которые мы отслеживаем на ближайшие две недели, в одной хронологической ленте по московскому времени. Подробности по турнирам — на страницах «Футбол» и «ММА» раздела."},
        {"q": "Во сколько по Алматы и Ташкенту?", "a": "Прибавляйте два часа к московскому времени; в таблице колонка «Алматы» уже пересчитана. Бишкек — плюс три часа, Минск совпадает с Москвой."},
        {"q": "Где смотреть матчи и бои?", "a": "Указываем только официальных вещателей по странам — их список стоит под каждым турниром на страницах футбола и ММА. Если правообладатель не объявлен, так и пишем; ссылок на неофициальные трансляции на сайте нет."},
        {"q": "Какие главные матчи и бои на этой неделе?", "a": "Список «Главное на две недели» стоит в начале страницы: матчи и турниры, ради которых стоит поставить будильник, с коротким объяснением, почему они важны."},
    ]
    jsonld = [
        {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": url, "inLanguage": "ru-RU",
         "description": description, "dateModified": updated,
         "publisher": {"@type": "Organization", "name": "Dailysport", "url": f"{BASE}/", "logo": {"@type": "ImageObject", "url": f"{BASE}/assets/img/favicon.png", "width": 512, "height": 512}},
         "hasPart": [{"@type": "CollectionPage", "name": fb["h1"], "url": f"{BASE}/schedule/football/"},
                     {"@type": "CollectionPage", "name": mma["h1"], "url": f"{BASE}/schedule/mma/"}]},
        breadcrumb_ld(("Главная", "/"), ("Расписание", None)),
        faq_ld(faq),
    ]

    out = [head(title, description, url, jsonld, updated)]
    out.append(crumbs(("Главная", "/"), ("Расписание", None)))
    out.append('\n  <article class="article schedule">\n')
    out.append('    <h1>Расписание матчей и боёв на неделю: футбол и ММА по московскому времени</h1>\n')
    out.append('    <p class="standfirst">Одна лента на два вида спорта: когда играет сборная и РПЛ, когда следующий UFC и во сколько это по вашему городу. Ниже — главное, итоги прошлой недели и полная лента по дням; по турнирам с вещателями и кардами — на страницах футбола и ММА.</p>\n')
    out.append(updated_html(updated, period))

    if picks:
        lis = "".join(
            f'\n        <li><span class="tag tag--{k}">{"Футбол" if k == "football" else "ММА"}</span> '
            f'<strong>{ru_date(t.date())}, {shifted(t, 0)} МСК</strong> — <a href="{link}">{esc(name)}</a>. {esc(why)}</li>'
            for t, k, name, why, link in picks[:8])
        out.append(f'\n    <section class="schedule-picks">\n      <h2>Главное на две недели</h2>\n      <ul>{lis}\n      </ul>\n    </section>\n')

    out.append('\n    <div class="grid grid--2 schedule-cards">\n'
               f'      <article class="card"><p class="meta"><a class="tag tag--football" href="/schedule/football/">Футбол</a></p><h2><a href="/schedule/football/">{esc(fb["h1"])}</a></h2><p>{esc(fb["intro"])}</p></article>\n'
               f'      <article class="card"><p class="meta"><a class="tag tag--mma" href="/schedule/mma/">ММА</a></p><h2><a href="/schedule/mma/">{esc(mma["h1"])}</a></h2><p>{esc(mma["intro"])}</p></article>\n'
               '    </div>\n')

    out.append(results_html(fb.get("results", []) + mma.get("results", [])))

    week2_start = p_from + dt.timedelta(days=7)
    w1 = [i for i in items if i[0].date() < week2_start]
    w2 = [i for i in items if i[0].date() >= week2_start]
    out.append('\n    <h2>Все события по дням</h2>\n')
    if w1:
        out.append(f'\n    <h3>{ru_date(p_from, False)} — {ru_date(week2_start - dt.timedelta(days=1), False)}</h3>\n')
        out.append(week_table(w1, f"Футбол и ММА: {ru_date(p_from, False)} — {ru_date(week2_start - dt.timedelta(days=1), False)}, МСК и Алматы"))
    if w2:
        last_day = max(i[0].date() for i in w2)
        out.append(f'\n    <h3>{ru_date(week2_start, False)} — {ru_date(last_day, False)}</h3>\n')
        out.append(week_table(w2, f"Футбол и ММА: {ru_date(week2_start, False)} — {ru_date(last_day, False)}, МСК и Алматы"))

    names = [x for c in fb["competitions"] for m in c["matches"] for x in (m["home"], m["away"])]
    names += [x for e in mma["events"] for k in ("main", "comain") if e.get(k) for x in (e[k]["a"], e[k]["b"])]
    names += [n["text"] if isinstance(n, dict) else n for n in mma.get("next", [])]
    out.append(refs_html(entity_refs(names)))
    out.append(faq_html(faq))
    out.append('  </article>\n')
    out.append(FOOTER)
    return "".join(out)


# --- Валидация SportsEvent ----------------------------------------------------

REQUIRED = ["name", "startDate", "endDate", "location", "eventStatus", "eventAttendanceMode", "organizer", "image"]


def validate(events: list[dict]) -> list[str]:
    errors = []
    for e in events:
        for k in REQUIRED:
            if k not in e:
                errors.append(f'{e.get("name")}: нет {k}')
        if "performer" not in e:
            errors.append(f'{e.get("name")}: нет performer')
        if "homeTeam" not in e and "performer" not in e:
            errors.append(f'{e.get("name")}: нет homeTeam/awayTeam или performer')
        if "+03:00" not in e.get("startDate", ""):
            errors.append(f'{e.get("name")}: startDate без часового пояса')
        loc = e.get("location", {})
        if not loc.get("address", {}).get("addressLocality"):
            errors.append(f'{e.get("name")}: location без addressLocality')
    return errors


def main() -> int:
    fb, mma = load("football"), load("mma")
    fb_html, fb_events = render_football(fb)
    mma_html, mma_events = render_mma(mma)
    errors = validate(fb_events + mma_events)
    if errors:
        print("Ошибки SportsEvent:\n  " + "\n  ".join(errors), file=sys.stderr)
        return 1
    hub_html = render_hub(fb, mma, fb_events, mma_events)
    for rel, content in [("schedule/index.html", hub_html), ("schedule/football/index.html", fb_html), ("schedule/mma/index.html", mma_html)]:
        path = SITE / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print(f"{rel}: {len(content) // 1024} КБ")
    print(f"SportsEvent: {len(fb_events)} футбол, {len(mma_events)} ММА — все поля на месте")
    import subprocess
    for script in ("add-banner.py", "add-metrika.py", "add-social.py", "apply-identity.py"):
        subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name(script))], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
