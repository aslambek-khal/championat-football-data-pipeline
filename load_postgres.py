#!/usr/bin/env python3
"""
Заливает data/championat_enriched.csv в postgres.
Нужен DATABASE_URL, пример в .env.example.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import pandas as pd
import psycopg

ROOT = Path(__file__).resolve().parent
SCHEMA_PATH = ROOT / "sql" / "postgres_schema.sql"

INSERT_ART = """
INSERT INTO articles (
    scrape_run_id, article_id, title, subtitle, date_text, rubric, rubric_url,
    url, list_url, published_at, sport_section, rubric_slug, title_len,
    subtitle_len, has_subtitle, pub_hour, pub_weekday
) VALUES (
    %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s
)
"""


def load_schema_sql() -> str:
    return SCHEMA_PATH.read_text(encoding="utf-8")


def clean_article_id(v) -> str | None:
    # из csv иногда прилетает float
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip()
    if s == "" or s.lower() == "nan":
        return None
    try:
        return str(int(float(s)))
    except (ValueError, TypeError):
        return s or None


def to_bool(v) -> bool | None:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no"):
        return False
    return bool(v)


def to_ts(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if str(v).strip() == "":
        return None
    ts = pd.to_datetime(v, utc=True)
    if pd.isna(ts):
        return None
    return ts.to_pydatetime()


def to_int_hour(v) -> int | None:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    try:
        return int(float(v))
    except (ValueError, TypeError):
        return None


def rows_for_psycopg(df: pd.DataFrame, run_id: int) -> list[tuple]:
    out: list[tuple] = []
    for _, row in df.iterrows():
        title = str(row.get("title") or "")
        url = str(row.get("url") or "")
        if not url:
            continue
        out.append(
            (
                run_id,
                clean_article_id(row.get("article_id")),
                title,
                None if pd.isna(row.get("subtitle")) else str(row.get("subtitle")),
                None if pd.isna(row.get("date_text")) else str(row.get("date_text")),
                None if pd.isna(row.get("rubric")) else str(row.get("rubric")),
                None if pd.isna(row.get("rubric_url")) else str(row.get("rubric_url")),
                url,
                None if pd.isna(row.get("list_url")) else str(row.get("list_url")),
                to_ts(row.get("published_at")),
                None if pd.isna(row.get("sport_section")) else str(row.get("sport_section")),
                None if pd.isna(row.get("rubric_slug")) else str(row.get("rubric_slug")),
                int(row["title_len"]) if pd.notna(row.get("title_len")) else None,
                int(row["subtitle_len"]) if pd.notna(row.get("subtitle_len")) else None,
                to_bool(row.get("has_subtitle")),
                to_int_hour(row.get("pub_hour")),
                None if pd.isna(row.get("pub_weekday")) else str(row.get("pub_weekday")),
            )
        )
    return out


def apply_schema(conn: psycopg.Connection) -> None:
    # ddl из файла, режу по ; (комментарии в sql отбрасываю)
    raw = load_schema_sql()
    parts: list[str] = []
    for chunk in raw.split(";"):
        stmt = chunk.strip()
        if not stmt:
            continue
        lines = [ln for ln in stmt.splitlines() if ln.strip() and not ln.strip().startswith("--")]
        if not lines:
            continue
        parts.append("\n".join(lines))
    with conn.cursor() as cur:
        for stmt in parts:
            cur.execute(stmt + ";")
    conn.commit()


def main() -> int:
    p = argparse.ArgumentParser(description="Загрузка enriched CSV в PostgreSQL.")
    p.add_argument("--csv", default="data/championat_enriched.csv")
    p.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    p.add_argument("--init", action="store_true", help="Создать таблицы из sql/postgres_schema.sql")
    args = p.parse_args()

    if not args.database_url:
        print("Укажите DATABASE_URL (см. .env.example) или --database-url", file=sys.stderr)
        return 1

    csv_path = Path(args.csv)
    if not csv_path.is_file():
        print(f"Нет файла {csv_path}. Сначала: python make_report.py --year ГГГГ", file=sys.stderr)
        return 1

    df = pd.read_csv(csv_path)
    list_url = ""
    if len(df) and "list_url" in df.columns:
        s = df["list_url"].dropna().astype(str)
        if len(s):
            list_url = str(s.mode().iloc[0]) if len(s.mode()) else str(s.iloc[0])

    run_id: int | None = None
    try:
        with psycopg.connect(args.database_url, autocommit=False) as conn:
            if args.init:
                apply_schema(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO scrape_runs (list_url, source_file, row_count)
                    VALUES (%s, %s, %s)
                    RETURNING id
                    """,
                    (list_url, str(csv_path), int(len(df))),
                )
                row = cur.fetchone()
                assert row is not None
                run_id = int(row[0])
                recs = rows_for_psycopg(df, run_id)
                if recs:
                    cur.executemany(INSERT_ART, recs)
            conn.commit()
    except psycopg.Error as e:
        print(f"Ошибка PostgreSQL: {e}", file=sys.stderr)
        return 1

    print(f"Загружено: scrape_run_id={run_id}, статей={len(df)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
