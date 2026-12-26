#!/usr/bin/env python3
"""Собирает реальные поисковые формулировки по сущности через Google Autocomplete.

Зачем: субагент-исследователь не видит поискового спроса и «близкие запросы»
сочиняет. Подсказки Google — то, что люди уже вводят. Бесплатно, без ключей,
ноль токенов. Результат идёт в промт статьи (Близкие запросы, FAQ дословно)
и в проверку заголовка.

Использование:
    python3 scripts/keywords.py "чимаев бернс"
    python3 scripts/keywords.py "ufc 331" --gl ru,kz,uz,by --soup
    python3 scripts/keywords.py "царукян" --csv data/keywords/carukyan.csv

Флаги:
    --gl        страны через запятую (по умолчанию ru,kz,by,uz)
    --soup      добавить alphabet-soup («чимаев а», «чимаев б»…) — длинный хвост
    --csv PATH  сохранить таблицу query,source,countries
    --plain     только список запросов, без группировки (для вставки в промт)
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request
from collections import OrderedDict

API = "https://suggestqueries.google.com/complete/search"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) dailysport.cc keywords/1.0"

# Префиксы и суффиксы — вопросные интенты, под которые пишем заголовки.
PREFIXES = ["когда", "во сколько", "где смотреть", "кто победил", "почему", "сколько"]
SUFFIXES = [
    "следующий бой", "результат", "кто победил", "когда", "во сколько", "где смотреть",
    "рекорд", "статистика", "состав", "расписание", "трансляция", "кард",
    "что дальше", "соперник", "почему", "гонорар", "рейтинг", "прогноз",
]
SOUP = list("абвгдежзиклмнопрстуфхчшэюя")


def suggest(q: str, gl: str) -> list[str]:
    url = f"{API}?{urllib.parse.urlencode({'client': 'firefox', 'hl': 'ru', 'gl': gl, 'q': q})}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        return [s for s in data[1] if isinstance(s, str)]
    except Exception as e:  # сеть/лимит — не валим весь сбор
        print(f"  ! {gl} «{q}»: {e}", file=sys.stderr)
        return []


def collect(entity: str, countries: list[str], soup: bool) -> "OrderedDict[str, dict]":
    seeds = [entity] + [f"{p} {entity}" for p in PREFIXES] + [f"{entity} {s}" for s in SUFFIXES]
    if soup:
        seeds += [f"{entity} {ch}" for ch in SOUP]
    found: "OrderedDict[str, dict]" = OrderedDict()
    for seed in seeds:
        for gl in countries:
            for s in suggest(seed, gl):
                s = s.strip().lower()
                if s == entity.lower():
                    continue
                row = found.setdefault(s, {"source": seed, "countries": set()})
                row["countries"].add(gl)
            time.sleep(0.15)
    return found


INTENT_GROUPS = OrderedDict([
    ("время / трансляция", ("во сколько", "когда", "где смотреть", "трансляция", "время", "дата", "матч тв", "прямой эфир", "онлайн")),
    ("результат", ("результат", "кто победил", "итог", "счет", "счёт", "записки", "полный бой", "обзор", "нокаут")),
    ("что дальше", ("следующий", "дальше", "соперник", "реванш", "титул")),
    ("справка", ("рекорд", "статистика", "рост", "вес", "возраст", "жена", "национальность", "откуда", "биография", "гонорар", "зарплата", "рейтинг")),
    ("состав / кард", ("состав", "кард", "расписание", "участники", "стартовый")),
])


def group(found: "OrderedDict[str, dict]") -> "OrderedDict[str, list[str]]":
    out: "OrderedDict[str, list[str]]" = OrderedDict((k, []) for k in INTENT_GROUPS)
    out["прочее"] = []
    for q in found:
        for name, keys in INTENT_GROUPS.items():
            if any(k in q for k in keys):
                out[name].append(q)
                break
        else:
            out["прочее"].append(q)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entity")
    ap.add_argument("--gl", default="ru,kz,by,uz")
    ap.add_argument("--soup", action="store_true")
    ap.add_argument("--csv")
    ap.add_argument("--plain", action="store_true")
    a = ap.parse_args()

    countries = [c.strip() for c in a.gl.split(",") if c.strip()]
    found = collect(a.entity, countries, a.soup)

    if a.csv:
        p = pathlib.Path(a.csv)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["query", "seed", "countries"])
            for q, row in found.items():
                w.writerow([q, row["source"], "+".join(sorted(row["countries"]))])
        print(f"→ {p} ({len(found)} запросов)", file=sys.stderr)

    if a.plain:
        print("\n".join(found))
        return

    print(f"# «{a.entity}» — {len(found)} формулировок, страны: {', '.join(countries)}\n")
    for name, qs in group(found).items():
        if not qs:
            continue
        print(f"## {name} ({len(qs)})")
        for q in qs:
            c = found[q]["countries"]
            mark = "" if len(c) == len(countries) else f"  [{'+'.join(sorted(c))}]"
            print(f"- {q}{mark}")
        print()


if __name__ == "__main__":
    main()
