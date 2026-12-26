#!/usr/bin/env python3
"""Архитектуры текста: выбор с ротацией и проверка (prompts/archetypes.md, editorial-standard.md).

python3 scripts/archetype.py pick --category mma --kind entity --sub fighter --slug roman-kopylov
python3 scripts/archetype.py check site/mma/roman-kopylov/index.html   # код 1 = переделать
python3 scripts/archetype.py stats

Разметка страницы:
  <meta name="ds-archetype" content="portret">  <meta name="ds-lead" content="scene">
  <meta name="ds-ending" content="checkpoint">
  data-role="thesis|own|counter|unknown|checkpoint" на <p>/<div>/<ul>/<table>
"""
from __future__ import annotations

import argparse
import difflib
import glob
import html
import random
import re
import sys

ROOT_GLOB = "site/{football,mma,around}/*/index.html"

ARCHETYPES = {
    "razbor": dict(title="Разбор боя или матча", kinds={"article"}, faq="no", callout="no", answer="opt",
                   min_tables=1, min_quotes=2, require=(), h2=(3, 8), leads=("moment", "paradox", "scene"),
                   needs="статистика по раундам/таймам, судейские карточки, 2+ цитаты участников"),
    "tezis": dict(title="Тезис и проверка", kinds={"article", "entity"}, faq="no", callout="no", answer="no",
                  min_tables=1, min_quotes=1, require=(), h2=(3, 8), leads=("contrast", "answer", "paradox"),
                  needs="спорный вопрос с данными и чужой тезис, который можно проверить"),
    "portret": dict(title="Портрет", kinds={"entity", "article"}, faq="opt", callout="no", answer="opt",
                    min_tables=1, min_quotes=2, require=(), h2=(4, 10), leads=("scene", "quote", "moment"),
                    needs="интервью героя в открытых источниках, биография из 2 источников, свежий повод"),
    "dosye": dict(title="Досье-справочник", kinds={"entity"}, faq="yes", callout="opt", answer="yes",
                  min_tables=2, min_quotes=0, require=(), h2=(4, 12), leads=("answer",),
                  needs=">=50 справочных подсказок keywords.py, нет свежего сюжета для портрета"),
    "data": dict(title="Цифровое досье", kinds={"article", "entity"}, faq="opt", callout="no", answer="opt",
                 min_tables=2, min_quotes=1, require=("method",), h2=(3, 9), leads=("paradox", "answer", "contrast"),
                 needs="полная серия данных (все бои/матчи/сделки) и вопрос, на который она отвечает"),
    "sverka": dict(title="Сверка", kinds={"article"}, faq="opt", callout="no", answer="yes",
                   min_tables=1, min_quotes=1, require=(), h2=(3, 8), leads=("contrast", "answer"),
                   needs=">=2 расхождения между L1/L2 по ключевому вопросу"),
    "scenarii": dict(title="Развилка", kinds={"article"}, faq="opt", callout="opt", answer="yes",
                     min_tables=1, min_quotes=1, require=(), h2=(3, 8), leads=("answer", "whatif", "contrast"),
                     needs=">=3 реальных варианта с опорой на рейтинг, контракты, заявления"),
    "hronika": dict(title="Реконструкция", kinds={"article"}, faq="no", callout="no", answer="opt",
                    min_tables=0, min_quotes=2, require=("timeline",), h2=(3, 7), leads=("moment", "scene"),
                    needs=">=6 датированных событий из источников"),
    "duel": dict(title="Сравнение", kinds={"article"}, faq="opt", callout="opt", answer="yes",
                 min_tables=1, min_quotes=1, require=(), h2=(3, 8), leads=("contrast", "answer"),
                 needs="сопоставимые данные по обоим и реальный повод сравнения"),
    "obyasnenie": dict(title="Объяснитель с нуля", kinds={"article"}, faq="opt", callout="no", answer="yes",
                       min_tables=1, min_quotes=0, require=(), h2=(3, 8), leads=("whatif", "scene", "answer"),
                       needs="официальный документ/описание механики (L1) и свежий случай"),
    "dengi": dict(title="Следуй за деньгами", kinds={"article"}, faq="opt", callout="opt", answer="yes",
                  min_tables=1, min_quotes=1, require=(), h2=(3, 8), leads=("answer", "paradox", "contrast"),
                  needs=">=1 официальная цифра и модели оценки с пометкой"),
    "golosa": dict(title="Голоса", kinds={"article"}, faq="no", callout="no", answer="no",
                   min_tables=0, min_quotes=5, require=(), h2=(4, 8), leads=("quote",),
                   needs=">=5 опубликованных цитат разных сторон"),
}

LEADS = ("answer", "scene", "paradox", "quote", "contrast", "moment", "whatif", "riddle")
ENDINGS = ("checkpoint", "question", "quote", "number", "next")
ROLES = ("thesis", "own", "counter", "unknown", "checkpoint")

LENS = {
    "mma": {"fight": ["razbor", "tezis", "hronika"], "fighter": ["portret", "data", "tezis", "dosye"],
            "event": ["hronika", "data", "razbor"], "ranking": ["scenarii", "obyasnenie", "sverka"],
            "scandal": ["sverka", "obyasnenie", "golosa"], "money": ["dengi", "data"]},
    "football": {"match": ["razbor", "tezis"], "player": ["portret", "data", "duel", "tezis"],
                 "club": ["data", "tezis", "dosye"], "national": ["data", "scenarii", "sverka"],
                 "transfer": ["dengi", "duel", "sverka"], "coach": ["tezis", "data", "portret"]},
    "around": {"money": ["dengi", "data", "obyasnenie"], "conflict": ["sverka", "hronika", "golosa"],
               "history": ["hronika", "tezis", "data"]},
}

SERVICE_H2 = re.compile(r"^(Источники|Читайте также|Частые вопросы|Вопросы и ответы)$")
TEMPLATE_H2 = re.compile(r"^(Что дальше|Путь|Ключевые сюжеты|Последствия|Реакция|Хронология|История|"
                         r"Неочевидная деталь|Ввод в контекст|Что стоит на кону|Расхождения в источниках|"
                         r"Мнение редакции|Итоги|Контекст|Биография|Карьера|Статистика|Выводы?)\b", re.I)
ATTRIB = re.compile(r"\b(по данным|по словам|сообщил|сообщает|сообщили|пишет|пишут|заявил|заявила|заявили|"
                    r"рассказал|отметил|передаёт|приводит слова|как пишет)\b", re.I)

RECENT = 12
MAX_SIMILARITY = 0.85  # калибровка 06.12: скопированный скелет (Волков/Батраков) 0.91, естественное сходство лонгридов 0.78-0.82
MAX_SHARED_SHINGLES = 0.04
SHINGLE = 8


def meta(s, name):
    m = re.search(r'<meta name="%s" content="([^"]*)"' % re.escape(name), s)
    return m.group(1).strip() if m else None


def strip_tags(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def parse(path):
    s = open(path, encoding="utf-8").read()
    m = re.search(r"<article class=\"article\".*?</article>", s, re.S)
    if not m:
        return None
    body = re.sub(r"<!-- (promo|engage):start -->.*?<!-- \1:end -->", " ", m.group(0), flags=re.S)
    body = re.sub(r'<section class="(sources|related|engage)".*?</section>', " ", body, flags=re.S)
    body = re.sub(r'<div class="brief">.*?</div>', " ", body, flags=re.S)
    pub = re.search(r'article:published_time" content="([^"]+)"', s)
    cat = path.replace("\\", "/").split("site/")[-1].split("/")[0]
    d = dict(path=path, category=cat, published=pub.group(1) if pub else "",
             archetype=meta(s, "ds-archetype"), lead=meta(s, "ds-lead"), ending=meta(s, "ds-ending"))
    d["faq"] = 'class="faq"' in body
    d["callout"] = 'class="callout"' in body
    d["answer"] = 'class="answer"' in body
    d["method"] = 'class="method"' in body
    d["timeline"] = 'class="timeline"' in body
    d["tables"] = len(re.findall(r"<table\b", body))
    quotes = len(re.findall(r"<blockquote\b", body))
    plain = strip_tags(re.sub(r"<table.*?</table>", " ", body, flags=re.S))
    quotes += len([q for q in re.findall(r"«([^«»]{40,})»", plain)])
    d["quotes"] = quotes
    d["roles"] = set(re.findall(r'data-role="([a-z]+)"', body))
    h2 = [strip_tags(x) for x in re.findall(r"<h2[^>]*>(.*?)</h2>", body, re.S)]
    d["h2"] = [x for x in h2 if not SERVICE_H2.match(x)]
    lead_ps = re.findall(r"<p(?![^>]*class=\"(?:standfirst|updated|meta|figcaption)\")[^>]*>.*?</p>",
                         re.sub(r"<(figure|table|div class=\"(?:answer|table-wrap|callout)\").*?</(figure|table|div)>",
                                " ", body, flags=re.S), re.S)
    d["thesis_pos"] = next((i for i, p in enumerate(lead_ps) if 'data-role="thesis"' in p), None)
    d["fingerprint"] = fingerprint(body)
    d["text"] = plain
    return d


def fingerprint(body):
    b = body
    for pat, tok in ((r'<section class="faq".*?</section>', " §FAQ§ "), (r"<figure.*?</figure>", " §F§ "),
                     (r"<blockquote.*?</blockquote>", " §Q§ "), (r"<ol class=\"timeline\".*?</ol>", " §TL§ "),
                     (r'<div class="table-wrap".*?</table>\s*</div>', " §T§ "), (r"<table.*?</table>", " §T§ "),
                     (r'<div class="answer".*?</div>', " §A§ "), (r'<div class="callout".*?</div>', " §C§ "),
                     (r'<(div|p) class="method".*?</\1>', " §M§ "), (r'<p class="standfirst".*?</p>', " §SF§ "),
                     (r'<p class="updated".*?</p>', " §U§ "), (r'<span class="status[^"]*".*?</span>', " §S§ "),
                     (r"<div class=\"byline\".*?</div>", " "), (r"<h1.*?</h1>", " "), (r"<a class=\"tag.*?</a>", " ")):
        b = re.sub(pat, tok, b, flags=re.S)
    toks = []
    for mm in re.finditer(r"§([A-Z]+)§|<(h2|h3|p|ul|ol)\b", b):
        t = mm.group(1) or {"h2": "H", "h3": "h", "p": "P", "ul": "L", "ol": "L"}[mm.group(2)]
        if t == "P" and toks and toks[-1] == "P":
            continue
        toks.append(t)
    return toks


def shingles(text):
    w = re.findall(r"[а-яёa-z0-9]+", text.lower())
    return {" ".join(w[i:i + SHINGLE]) for i in range(max(len(w) - SHINGLE + 1, 0))}


def corpus(exclude=None):
    out = []
    for f in glob.glob("site/football/*/index.html") + glob.glob("site/mma/*/index.html") + glob.glob("site/around/*/index.html"):
        if exclude and f.replace("\\", "/").endswith(exclude.replace("\\", "/").split("site/")[-1]):
            continue
        d = parse(f)
        if d:
            out.append(d)
    out.sort(key=lambda x: x["published"], reverse=True)
    return out


def labelled(pages):
    return [p for p in pages if p["archetype"] in ARCHETYPES]


def check(path):
    d = parse(path)
    if not d:
        return ["нет <article class=\"article\">"], []
    err, warn = [], []
    a = d["archetype"]
    spec = ARCHETYPES.get(a or "")
    if not spec:
        return [f'нет или неизвестен <meta name="ds-archetype">: {a!r}; допустимо: {", ".join(ARCHETYPES)}'], []
    if d["lead"] not in LEADS:
        err.append(f'ds-lead {d["lead"]!r} не из {LEADS}')
    if d["ending"] not in ENDINGS:
        err.append(f'ds-ending {d["ending"]!r} не из {ENDINGS}')
    for key, label in (("faq", "FAQ"), ("callout", "callout «Мнение редакции»"), ("answer", "блок answer")):
        rule, has = spec[key], d[key]
        if rule == "no" and has:
            err.append(f"{label} запрещён в архитектуре {a}")
        if rule == "yes" and not has:
            err.append(f"{label} обязателен в архитектуре {a}")
    if d["tables"] < spec["min_tables"]:
        err.append(f"таблиц {d['tables']}, нужно ≥{spec['min_tables']}")
    if d["quotes"] < spec["min_quotes"]:
        err.append(f"цитат {d['quotes']}, нужно ≥{spec['min_quotes']} (blockquote или «…» от 40 знаков)")
    for r in spec["require"]:
        if not d[r]:
            err.append(f"нет обязательного блока class=\"{r}\"")
    missing = [r for r in ROLES if r not in d["roles"]]
    if missing:
        err.append("нет элементов осмысления data-role: " + ", ".join(missing))
    if d["thesis_pos"] is None or d["thesis_pos"] > 2:
        err.append("тезис (data-role=\"thesis\") должен стоять в первых трёх абзацах")
    tpl = [h for h in d["h2"] if TEMPLATE_H2.match(h)]
    if len(tpl) > 1:
        err.append("шаблонных H2 больше одного: " + "; ".join(tpl))
    lo, hi = spec["h2"]
    if not lo <= len(d["h2"]) <= hi:
        err.append(f"H2 (без служебных) {len(d['h2'])}, для {a} нужно {lo}–{hi}")

    pages = corpus(exclude=path)
    lab = labelled(pages)
    same_cat = [p for p in lab if p["category"] == d["category"]][:2]
    if any(p["archetype"] == a for p in same_cat):
        err.append(f"архитектура {a} уже стоит в одном из двух последних текстов категории {d['category']}")
    last8 = [p["archetype"] for p in lab[:7]] + [a]
    if last8.count(a) > (1 if a == "dosye" else 2):
        err.append(f"архитектура {a} встречается {last8.count(a)} раз в последних 8 текстах")
    if d["lead"] in [p["lead"] for p in lab[:3]]:
        err.append(f"тип лида {d['lead']} уже был в последних трёх текстах")
    if d["ending"] == "next" and "next" in [p["ending"] for p in lab[:3]]:
        err.append("финал «Что дальше» (next) не чаще 1 на 4 текста")
    window = lab[:RECENT - 1] + [d]
    if len(window) >= 4:
        for key, cap in (("faq", 0.5), ("callout", 0.35), ("answer", 0.5)):
            share = sum(p[key] for p in window) / len(window)
            if share > cap:
                err.append(f"квота {key}: {share:.0%} в последних {len(window)} текстах, лимит {cap:.0%}")

    for p in pages[:RECENT]:
        r = difflib.SequenceMatcher(None, d["fingerprint"], p["fingerprint"]).ratio()
        if r > MAX_SIMILARITY:
            err.append(f"структура похожа на {p['path']} на {r:.0%} (лимит {MAX_SIMILARITY:.0%})")
    mine = shingles(d["text"])
    if mine:
        for p in pages:
            shared = len(mine & shingles(p["text"])) / len(mine)
            if shared > MAX_SHARED_SHINGLES:
                err.append(f"общие 8-словные фрагменты с {p['path']}: {shared:.1%} (лимит {MAX_SHARED_SHINGLES:.0%})")

    sents = [x for x in re.split(r"(?<=[.!?])\s+", d["text"]) if len(x) > 30]
    if sents:
        att = sum(bool(ATTRIB.search(x)) for x in sents) / len(sents)
        if att > 0.35:
            warn.append(f"{att:.0%} предложений с атрибуцией («сообщил», «по данным»): похоже на пересказ")
    return err, warn


def history_lines(lab, n=RECENT):
    for p in lab[:n]:
        flags = "".join(k[0].upper() if p[k] else "·" for k in ("faq", "callout", "answer"))
        yield f"  {p['published'][:10]}  {p['category']:<8} {p['archetype']:<11} lead={p['lead'] or '-':<9} end={p['ending'] or '-':<10} [{flags}]  {p['path']}"


def pick(args):
    pages = corpus()
    lab = labelled(pages)
    rnd = random.Random(args.slug or "")
    same_cat = [p["archetype"] for p in lab if p["category"] == args.category][:2]
    last8 = [p["archetype"] for p in lab[:7]]
    lens = LENS.get(args.category, {}).get(args.sub or "", [])
    cands = []
    for code, spec in ARCHETYPES.items():
        if args.kind not in spec["kinds"] or code in same_cat:
            continue
        if last8.count(code) >= (1 if code == "dosye" else 2):
            continue
        last_use = next((i for i, p in enumerate(lab) if p["archetype"] == code), 999)
        pref = lens.index(code) if code in lens else 10
        cands.append((pref, -last_use, rnd.random(), code))
    cands.sort()
    recent_leads = [p["lead"] for p in lab[:3]]
    recent_end = [p["ending"] for p in lab[:3]]
    window = lab[:RECENT - 1]
    share = {k: (sum(p[k] for p in window) / len(window) if window else 0) for k in ("faq", "callout", "answer")}
    print(f"История (последние {RECENT} размеченных; F=FAQ C=callout A=answer):")
    print("\n".join(history_lines(lab)) or "  размеченных текстов пока нет")
    print(f"\nКвоты в окне: FAQ {share['faq']:.0%}/50%, callout {share['callout']:.0%}/35%, answer {share['answer']:.0%}/50%")
    print(f"\nКандидаты для {args.category}/{args.sub or '-'} ({args.kind}); бери тот, под который ЕСТЬ материал:\n")
    for n, (_, _, _, code) in enumerate(cands[:3], 1):
        s = ARCHETYPES[code]
        leads = [x for x in s["leads"] if x not in recent_leads] or [x for x in LEADS if x not in recent_leads and x != "riddle"]
        ends = [x for x in ENDINGS if x not in recent_end and x != "next"]
        lead, end = rnd.choice(leads), rnd.choice(ends)
        callout = "можно" if s["callout"] == "opt" and share["callout"] < 0.35 else "нет"
        faq = {"yes": "да", "no": "нет", "opt": "можно" if share["faq"] < 0.5 else "нет (квота)"}[s["faq"]]
        print(f"{n}. {code} — {s['title']}")
        print(f"   бери, если есть: {s['needs']}")
        print(f"   лид: {lead}; финал: {end}; FAQ: {faq}; callout: {callout}; answer: {s['answer']}")
        print(f"   таблиц ≥{s['min_tables']}, цитат ≥{s['min_quotes']}, H2 {s['h2'][0]}–{s['h2'][1]}"
              + (f", обязательно: {', '.join(s['require'])}" if s["require"] else ""))
        print(f'   <meta name="ds-archetype" content="{code}"> <meta name="ds-lead" content="{lead}"> '
              f'<meta name="ds-ending" content="{end}">\n')
    print("Скелеты и правила — prompts/archetypes.md; слой осмысления (data-role) — prompts/editorial-standard.md, раздел 4.")


def stats(_args):
    pages = corpus()
    lab = labelled(pages)
    print(f"Страниц: {len(pages)}, с архитектурой: {len(lab)}, старых без разметки: {len(pages) - len(lab)}")
    for k in ("faq", "callout", "answer"):
        print(f"  {k}: {sum(p[k] for p in pages)}/{len(pages)} по сайту")
    print("\n".join(history_lines(lab)) or "  размеченных текстов пока нет")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("--category", required=True, choices=list(LENS))
    p.add_argument("--kind", default="article", choices=["article", "entity"])
    p.add_argument("--sub")
    p.add_argument("--slug")
    c = sub.add_parser("check")
    c.add_argument("files", nargs="+")
    sub.add_parser("stats")
    args = ap.parse_args()
    if args.cmd == "pick":
        return pick(args)
    if args.cmd == "stats":
        return stats(args)
    bad = 0
    for f in args.files:
        err, warn = check(f)
        print(("!! " if err else "OK ") + f)
        for e in err:
            print("   - " + e)
        for w in warn:
            print("   ~ " + w)
        bad += bool(err)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
