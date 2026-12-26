#!/bin/bash
# check-seo.sh — локальный SEO-аудит папки site/ через jev-seo перед деплоем.
# Бинарь: ~/.local/bin/jev-seo (установка: релиз v0.4.0+ с github.com/AkashPriyadarshii/jev-seo/releases,
# сверить sha256 из .sha256-файла релиза).
#
# Запуск: bash scripts/check-seo.sh
# Выход 0 — нет НОВЫХ блокирующих находок кроме известных ложных срабатываний на 404.html
# (R11/R31/R36 на странице ошибки — не баги: 404 отдаётся с HTTP-статусом 404 и не индексируется).
#
# Ключевые правила и наши стандарты:
#   R10 title 30-60 знаков — совпадает с нашим стандартом ≤60 (prompts/article.md)
#   R12 description 120-160 — совпадает (≤160)
#   R19/R20 AI-slob/em-dash — эвристика пересекается с human-style.md (тире ≤2 на 1000 знаков)
#   R55/R41 цитируемость — advisory, учитывать при написании новых статей
#   R24 «нет ответа в начале» — на хабах/служебных страницах ложное срабатывание по дизайну
set -euo pipefail
JEV="${JEV_SEO:-$HOME/.local/bin/jev-seo}"
if [ ! -x "$JEV" ]; then
  echo "jev-seo не найден: $JEV — установи по инструкции в шапке скрипта" >&2
  exit 1
fi
"$JEV" audit site/ --json > /tmp/jev_audit.json 2>/dev/null || true
python3 - <<'PY'
# -*- coding: utf-8 -*-
import json,sys
d=json.load(open('/tmp/jev_audit.json'))
print(f'pass_rate: {d["pass_rate"]:.1f}%  страниц: {d["total_files"]}')
fp_404={'R11','R18','R31','R36','R35','R25'}
blocking=[f for f in d['findings']
          if f['rule_id'] in ('R11','R31','R36') and f['scope']!='site/404.html']
titles=[f for f in d['findings'] if f['rule_id'] in ('R10','R12')]
if titles:
 print('Нарушения title/description (наш стандарт ≤60/≤160):')
 for f in titles: print(f'  {f["rule_id"]} {f["scope"]}: {f["evidence"]}')
if blocking:
 print('БЛОКИРУЮЩИЕ находки вне 404.html:')
 for f in blocking: print(f'  {f["rule_id"]} {f["scope"]}: {f["evidence"]}')
 sys.exit(1)
print('Блокирующих находок вне 404.html нет — чисто.')
if d.get('keyword_cannibalization'):
 print('Каннибализация (advisory):', json.dumps(d['keyword_cannibalization'],ensure_ascii=False)[:200])
PY
