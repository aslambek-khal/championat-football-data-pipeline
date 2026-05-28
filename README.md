# парсер ленты чемпионат (футбол)

делал под портфолио на junior data analyst — спарсить ленту, почистить, посчитать базовое и накидать графики.

## откуда данные

по дефолту тяну футбольную ленту. из карточек `article-preview` вытаскиваю:

- `article_id` — из url
- `title`, `subtitle`
- `date_text` — как на сайте, ну типа «14 мая, 00:49»
- `rubric` — тег («Испания» и тд)
- ссылки: `url`, `rubric_url`, `list_url`

комменты на сайте через js подгружаются, в html их нет — не трогал, только лента.

## запуск

```bash
cd "парсер спорт"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python parse_championat_football.py --delay 1
python make_report.py --year 2026
```

`--year` — потому что в дате года нет, подставляю сам при разборе. в csv время без таймзоны, в postgres кидаю как utc (если дойдёшь до postgres).

на выходе:

- `championat_football_feed.csv` / `.json` — сырьё после парсера
- `data/championat_enriched.csv` — дубли по url снял, длины текста, час, день недели, `published_at`
- `data/summary.json` — цифры под резюме
- `figures/` — png

## postgres (опционально, для sql в портфолио)

```bash
docker compose up -d
```

`.env.example` → `.env`, `DATABASE_URL` например:

`postgresql://postgres:postgres@localhost:5432/championat`

```bash
pip install -r requirements.txt
export DATABASE_URL="postgresql://postgres:postgres@localhost:5432/championat"

python load_postgres.py --init
python load_postgres.py
```

`--init` один раз — таблицы из `sql/postgres_schema.sql`. дальше каждый `load_postgres.py` = новый `scrape_runs` + строки в `articles`. в одном прогоне одна url не дублируется (`scrape_run_id` + `url`).

запросы для примера — `sql/example_queries.sql`, открывал в dbeaver.

## графики

6 файлов в `figures/`:

- `01_rubric_top.png` — топ рубрик на этой странице ленты
- `02_hour_distribution.png` — по часам (из `published_at`)
- `03_weekday_distribution.png` — дни недели
- `04_title_length_hist.png` — длина заголовков
- `05_subtitle_length_hist.png` — длина подзаголовка где он есть
- `06_subtitle_presence_pie.png` — с лидом / без

на слайдах обычно пишу: какая рубрика доминирует, есть ли часы когда чаще постят, длинные ли заголовки, много ли без подзаголовка. разбор подробнее в `ВЫВОДЫ.md`.

## этика

между запросами `--delay`, без логина и без обхода защиты. если планируешь много страниц — глянь robots.txt, я гонял одну ленту для учебки.

## что где лежит

- `parse_championat_football.py` — парсер
- `championat_eda.py` — даты, фичи
- `make_report.py` — csv + summary + картинки
- `load_postgres.py` — заливка в postgres
- `sql/` — ddl и примеры
- `docker-compose.yml` — postgres локально
- `ВЫВОДЫ.md` — что увидел на графиках и где данные кривые
