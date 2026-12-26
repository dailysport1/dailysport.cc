# dailysport.cc

Статический сайт о футболе и ММА на GitHub Pages с кастомным доменом.

> **Начинаете новую сессию — читайте <a href="AGENTS.md">AGENTS.md</a>.** Там полный контекст: состояние инфраструктуры, список опубликованного, принятые решения с обоснованием, рабочий процесс и отложенные задачи.

| Параметр | Значение |
|---|---|
| Сайт | https://dailysport.cc (HTTPS enforced) |
| Домен | dailysport.cc (регистратор: Namecheap) |
| GitHub | https://github.com/dailysport1/dailysport.cc |
| Ветка публикации | main, root |
| Тематика | футбол / ММА / около спорта, русский язык, CIS |

## Структура папки

```
dailysport.cc/
├── AGENTS.md                  — база контекста для новой сессии, читать первым
├── README.md                  — этот файл
├── SETUP.md                   — домен, DNS, GitHub Pages, получение токена
├── architecture/
│   └── site-architecture.md   — URL-схема, дизайн-система, шаблон, стиль, процесс
├── prompts/
│   ├── content-plan.md        — недельный контент-план: партия от сущности + новости её кластера
│   ├── article.md             — генерация и обновление статьи в готовый HTML
│   ├── geo.md                 — блок «Коротко» и правила для ИИ-выдачи
│   ├── identity.md            — айдентика: шрифты, цвет, цитаты, разделы, фото
│   └── entity.md              — страница-сущность (боец, клуб, турнир) — ядро кластера
├── site/                      — то, что публикуется (единственный источник правды)
│   ├── index.html             — главная
│   ├── football/ mma/ around/ — хабы категорий и статьи внутри
│   ├── about/ privacy/        — служебные страницы (E-E-A-T)
│   ├── assets/css/style.css   — вся стилизация, без внешних зависимостей
│   ├── CNAME, robots.txt, sitemap.xml, 404.html, .nojekyll
└── scripts/
    ├── config.sh              — токен, локальный, в .gitignore
    ├── config.sh.example      — шаблон
    ├── deploy.sh              — публикация site/ в репозиторий через GitHub API
    ├── gen-sitemap.py         — генерация sitemap.xml по факту содержимого
    ├── gen-schedule.py        — раздел /schedule/ из data/schedule/*.json
    └── fetch-image.py         — фото с Wikimedia Commons: проверка лицензии, сжатие, атрибуция
```

## Команды

```bash
cd ~/Desktop/1win/dailysport.cc

python3 scripts/fetch-image.py "Имя героя" имя-файла   # фото с Commons
python3 scripts/gen-schedule.py                         # пересобрать /schedule/ из data/schedule/*.json
python3 scripts/add-metrika.py                          # счётчик Яндекс Метрики на все страницы (обязательно после новых страниц)
python3 scripts/add-social.py                           # ссылки на соцсети (футер, /about/, sameAs)
python3 scripts/add-engage.py                           # оценка 1–5 + «Поделиться» на всех статьях (обязательно после новых статей)
python3 scripts/add-banner.py                           # баннер 1win; сейчас ENABLED = False — снимает его отовсюду
python3 scripts/gen-home.py                             # раскладка главной
python3 scripts/apply-identity.py                       # шрифты и версия CSS на всех страницах
python3 scripts/check-geo.py                            # проверка блока «Коротко»
python3 scripts/gen-sitemap.py                          # пересобрать sitemap.xml
python3 scripts/indexnow.py                             # пинг Яндекса/Bing (deploy.sh вызывает сам)
bash scripts/deploy.sh site/                            # опубликовать всё
bash scripts/deploy.sh site/index.html                  # опубликовать один файл

cd site && python3 -m http.server 8787                  # локальный просмотр до деплоя
```

## Правила работы

1. Всё, что попадает на сайт, лежит **только** в `site/`.
2. `scripts/config.sh` с токеном не коммитится; `deploy.sh` принудительно его пропускает.
3. Перед деплоем: пересобрать sitemap, проверить внутренние ссылки и JSON-LD.
4. Canonical, sitemap и robots всегда абсолютные, на `https://dailysport.cc`.
5. Чужие фотографии не используются. Обложки — генерируемые CSS-блоки; реальные фото только со свободной лицензией и локально в `assets/img/`.
6. `aggregateRating` / `Review` на свои материалы не добавляем — риск ручных санкций Google.
7. Пустые хабы стоят под `noindex` и не попадают в sitemap до появления материалов.

Подробности решений и обоснования — в <a href="architecture/site-architecture.md">architecture/site-architecture.md</a>.
