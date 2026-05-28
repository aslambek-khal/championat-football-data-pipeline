#!/usr/bin/env python3
"""
Снимает ленту футбола с championat.com (одна страница раздела).
Сохраняю url, заголовок, подзаголовок, дату как на сайте, рубрику.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from typing import Any
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE = "https://www.championat.com"
DEFAULT_URL = f"{BASE}/football/"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def fetch_html(url: str, delay_sec: float) -> str:
    # пауза чтобы не долбить сайт подряд
    time.sleep(delay_sec)
    r = requests.get(
        url,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "ru-RU,ru;q=0.9"},
        timeout=30,
    )
    r.raise_for_status()
    r.encoding = r.apparent_encoding or "utf-8"
    return r.text


def absolutize(href: str | None) -> str | None:
    if not href:
        return None
    return urljoin(BASE, href)


def parse_article_previews(html: str, list_url: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    out: list[dict[str, Any]] = []
    # карточки на ленте
    for block in soup.select("div.article-preview"):
        a_title = block.select_one("a.article-preview__title")
        a_sub = block.select_one("a.article-preview__subtitle")
        date_el = block.select_one(".article-preview__date")
        tag_el = block.select_one("a.article-preview__tag")

        url = absolutize(a_title.get("href") if a_title else None)
        title = (a_title.get_text(strip=True) if a_title else None) or ""
        subtitle = (a_sub.get_text(strip=True) if a_sub else "") or ""
        date_text = (date_el.get_text(strip=True) if date_el else "") or ""
        rubric = (tag_el.get_text(strip=True) if tag_el else "") or ""
        rubric_href = absolutize(tag_el.get("href") if tag_el else None)

        if not url or not title:
            continue

        # id из ссылки вида .../article-12345-...
        m = re.search(r"article-(\d+)-", url)
        article_id = m.group(1) if m else ""

        out.append(
            {
                "article_id": article_id,
                "title": title,
                "subtitle": subtitle,
                "date_text": date_text,
                "rubric": rubric,
                "rubric_url": rubric_href or "",
                "url": url,
                "list_url": list_url,
            }
        )
    return out


def write_csv(rows: list[dict[str, Any]], path: str) -> None:
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    p = argparse.ArgumentParser(description="Парсер ленты championat.com (футбол).")
    p.add_argument("--url", default=DEFAULT_URL, help="Страница раздела для парсинга")
    p.add_argument("--delay", type=float, default=1.0, help="Пауза перед HTTP-запросом, сек")
    p.add_argument("--out-csv", default="championat_football_feed.csv")
    p.add_argument("--out-json", default="championat_football_feed.json")
    args = p.parse_args()

    try:
        html = fetch_html(args.url, delay_sec=args.delay)
    except requests.RequestException as e:
        print(f"Ошибка запроса: {e}", file=sys.stderr)
        return 1

    rows = parse_article_previews(html, list_url=args.url)
    write_csv(rows, args.out_csv)
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

    print(f"Сохранено записей: {len(rows)}")
    print(f"CSV:  {args.out_csv}")
    print(f"JSON: {args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
