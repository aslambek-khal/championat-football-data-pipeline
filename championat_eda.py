"""Доработка csv после парсера: даты, длины текстов, фичи для графиков."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd

WD_RU_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

RU_MONTHS = {
    "января": 1,
    "февраля": 2,
    "марта": 3,
    "апреля": 4,
    "мая": 5,
    "июня": 6,
    "июля": 7,
    "августа": 8,
    "сентября": 9,
    "октября": 10,
    "ноября": 11,
    "декабря": 12,
}

_DATE_RE = re.compile(
    r"^(?P<day>\d{1,2})\s+(?P<mon>\S+),\s*(?P<h>\d{1,2}):(?P<m>\d{2})\s*$",
    re.UNICODE,
)


def parse_championat_datetime(date_text: str, year: int) -> pd.Timestamp:
    # на сайте год не пишут, подставляю сам (флаг --year)
    if not date_text or not isinstance(date_text, str):
        return pd.NaT
    m = _DATE_RE.match(date_text.strip())
    if not m:
        return pd.NaT
    day = int(m.group("day"))
    mon_word = m.group("mon").lower().strip(" ,")
    month = RU_MONTHS.get(mon_word)
    if not month:
        return pd.NaT
    hour = int(m.group("h"))
    minute = int(m.group("m"))
    try:
        return pd.Timestamp(year=year, month=month, day=day, hour=hour, minute=minute)
    except ValueError:
        return pd.NaT


def sport_from_list_url(list_url: str) -> str:
    try:
        parts = [p for p in urlparse(list_url).path.split("/") if p]
        return parts[0] if parts else ""
    except Exception:
        return ""


def rubric_slug_from_url(rubric_url: str) -> str:
    if not rubric_url:
        return ""
    base = Path(urlparse(rubric_url).path).name
    return base.replace(".html", "") if base else ""


def load_feed_csv(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    return df


def enrich(df: pd.DataFrame, year: int) -> pd.DataFrame:
    out = df.copy()
    # нормальная дата + признаки под отчёт
    out["published_at"] = out["date_text"].apply(lambda s: parse_championat_datetime(str(s), year))
    out["sport_section"] = out["list_url"].apply(sport_from_list_url)
    out["rubric_slug"] = out["rubric_url"].apply(rubric_slug_from_url)
    out["title_len"] = out["title"].astype(str).str.len()
    out["subtitle_len"] = out["subtitle"].astype(str).str.len()
    out["has_subtitle"] = out["subtitle_len"] > 0
    out["pub_hour"] = out["published_at"].dt.hour
    dow = out["published_at"].dt.dayofweek
    out["pub_weekday"] = dow.map(
        lambda d: WD_RU_SHORT[int(d)] if pd.notna(d) else ""
    )
    return out


def summary_stats(df: pd.DataFrame) -> dict:
    total = len(df)
    with_time = int(df["published_at"].notna().sum())
    rubric_top = (
        df["rubric"].value_counts().head(5).rename_axis("rubric").reset_index(name="count")
        if total
        else pd.DataFrame()
    )
    return {
        "rows": total,
        "rows_with_parsed_time": with_time,
        "share_with_subtitle": float(df["has_subtitle"].mean()) if total else 0.0,
        "median_title_len": float(df["title_len"].median()) if total else 0.0,
        "median_subtitle_len": float(df["subtitle_len"].median()) if total else 0.0,
        "top_rubrics": rubric_top.to_dict(orient="records"),
    }


def save_summary(path: str | Path, stats: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
