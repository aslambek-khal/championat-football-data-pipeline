#!/usr/bin/env python3
"""
После parse_championat_football.py: enriched csv, summary.json и png в figures/.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from championat_eda import enrich, load_feed_csv, save_summary, summary_stats

plt.rcParams["figure.figsize"] = (9, 5)
plt.rcParams["axes.titlesize"] = 13
plt.rcParams["axes.labelsize"] = 11
plt.rcParams["font.family"] = "sans-serif"


def _ensure_dirs(*dirs: Path) -> None:
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)


def plot_rubric_counts(df: pd.DataFrame, out: Path, top_n: int = 12) -> None:
    s = df["rubric"].fillna("").replace("", "(без рубрики)").value_counts().head(top_n)
    fig, ax = plt.subplots()
    s.sort_values().plot(kind="barh", ax=ax, color="#1f77b4")
    ax.set_title("Топ рубрик по числу материалов на странице ленты")
    ax.set_xlabel("Количество")
    ax.set_ylabel("Рубрика")
    fig.tight_layout()
    fig.savefig(out, dpi=120, bbox_inches="tight")
    plt.close(fig)


def plot_hour_distribution(df: pd.DataFrame, out: Path) -> None:
    sub = df[df["published_at"].notna()].copy()
    fig, ax = plt.subplots()
    if sub.empty:
        ax.text(0.5, 0.5, "Нет строк с распознанным временем", ha="center", va="center")
        ax.set_axis_off()
    else:
        hours = sub["pub_hour"].dropna().astype(int)
        hours.value_counts().reindex(range(24), fill_value=0).plot(
            kind="bar", ax=ax, color="#2ca02c", width=0.85
        )
        ax.set_title("Распределение публикаций по часу (локальное время на сайте)")
        ax.set_xlabel("Час")
        ax.set_ylabel("Количество материалов")
        ax.set_xticklabels(ax.get_xticklabels(), rotation=0, fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=120, bbox_inches="tight")
    plt.close(fig)


def plot_weekday_counts(df: pd.DataFrame, out: Path) -> None:
    sub = df[df["pub_weekday"].astype(str).str.len() > 0]
    order = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    fig, ax = plt.subplots()
    if sub.empty:
        ax.text(0.5, 0.5, "Нет данных по дню недели", ha="center", va="center")
        ax.set_axis_off()
    else:
        c = sub["pub_weekday"].value_counts().reindex(order, fill_value=0)
        c.plot(kind="bar", ax=ax, color="#ff7f0e")
        ax.set_title("Материалы по дню недели (по распознанной дате)")
        ax.set_xlabel("День")
        ax.set_ylabel("Количество")
        ax.set_xticklabels(ax.get_xticklabels(), rotation=0)
    fig.tight_layout()
    fig.savefig(out, dpi=120, bbox_inches="tight")
    plt.close(fig)


def plot_title_len_hist(df: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots()
    ax.hist(df["title_len"].clip(upper=200), bins=20, color="#9467bd", edgecolor="white")
    ax.set_title("Длина заголовка (символов), обрезка по 200 для оси X")
    ax.set_xlabel("Длина заголовка")
    ax.set_ylabel("Число материалов")
    fig.tight_layout()
    fig.savefig(out, dpi=120, bbox_inches="tight")
    plt.close(fig)


def plot_subtitle_len_hist(df: pd.DataFrame, out: Path) -> None:
    sub = df[df["subtitle_len"] > 0]
    fig, ax = plt.subplots()
    if sub.empty:
        ax.text(0.5, 0.5, "Нет непустых подзаголовков", ha="center", va="center")
        ax.set_axis_off()
    else:
        ax.hist(sub["subtitle_len"].clip(upper=400), bins=20, color="#8c564b", edgecolor="white")
        ax.set_title("Длина подзаголовка (только непустые), обрезка по 400")
        ax.set_xlabel("Длина подзаголовка")
        ax.set_ylabel("Число материалов")
    fig.tight_layout()
    fig.savefig(out, dpi=120, bbox_inches="tight")
    plt.close(fig)


def plot_subtitle_presence(df: pd.DataFrame, out: Path) -> None:
    counts = df["has_subtitle"].value_counts().rename({True: "С подзаголовком", False: "Без"})
    fig, ax = plt.subplots()
    counts.plot(kind="pie", ax=ax, autopct="%1.0f%%", startangle=90, counterclock=False)
    ax.set_ylabel("")
    ax.set_title("Доля материалов с подзаголовком")
    fig.tight_layout()
    fig.savefig(out, dpi=120, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    p = argparse.ArgumentParser(description="EDA и графики по CSV парсера.")
    p.add_argument("--input", default="championat_football_feed.csv", help="Входной CSV")
    p.add_argument(
        "--year",
        type=int,
        default=None,
        help="Год для разбора даты без года в date_text (по умолчанию — текущий)",
    )
    args = p.parse_args()
    year = args.year if args.year is not None else datetime.now().year

    in_path = Path(args.input)
    if not in_path.is_file():
        print(f"Файл не найден: {in_path}", file=sys.stderr)
        print("Сначала запустите: python parse_championat_football.py", file=sys.stderr)
        return 1

    df = load_feed_csv(in_path)
    df = enrich(df, year=year)
    # на ленте иногда дубли по url
    df = df.drop_duplicates(subset=["url"], keep="first")

    data_dir = Path("data")
    fig_dir = Path("figures")
    _ensure_dirs(data_dir, fig_dir)

    enriched_path = data_dir / "championat_enriched.csv"
    df.to_csv(enriched_path, index=False)

    stats = summary_stats(df)
    save_summary(data_dir / "summary.json", stats)

    plot_rubric_counts(df, fig_dir / "01_rubric_top.png")
    plot_hour_distribution(df, fig_dir / "02_hour_distribution.png")
    plot_weekday_counts(df, fig_dir / "03_weekday_distribution.png")
    plot_title_len_hist(df, fig_dir / "04_title_length_hist.png")
    plot_subtitle_len_hist(df, fig_dir / "05_subtitle_length_hist.png")
    plot_subtitle_presence(df, fig_dir / "06_subtitle_presence_pie.png")

    print(f"Обогащённый CSV: {enriched_path}")
    print(f"Сводка JSON:     {data_dir / 'summary.json'}")
    print(f"Графики:         {fig_dir}/ (6 файлов PNG)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
