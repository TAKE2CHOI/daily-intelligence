"""신뢰도 높은 언론기사 수집기 — 4대 카테고리 (드라마 / AI / YOUTUBE / 기타+서울랜드 필수)"""
from __future__ import annotations

import html
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Any

import requests

from config import DIRECT_RSS_FEEDS, NEWS_QUERIES, TRUSTED_MEDIA_DOMAINS

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    )
}


def _clean_html(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_pubdate(pub_str: str) -> str:
    if not pub_str:
        return datetime.now().strftime("%Y.%m.%d")
    try:
        return parsedate_to_datetime(pub_str).strftime("%Y.%m.%d")
    except Exception:
        return datetime.now().strftime("%Y.%m.%d")


def _is_trusted(source_url: str, source_name: str) -> bool:
    hay = f"{source_url} {source_name}".lower()
    if any(dom in hay for dom in TRUSTED_MEDIA_DOMAINS):
        return True
    trusted_kr = [
        "매일경제", "한국경제", "조선", "중앙", "동아", "연합뉴스", "뉴시스",
        "이데일리", "서울경제", "전자신문", "블로터", "지디넷", "AI타임스",
        "테크M", "플래텀", "미디어오늘", "매드타임스", "브랜드브리프", "아이보스",
        "디지털데일리", "머니투데이", "헤럴드경제", "아시아경제", "SBS", "KBS", "MBC"
    ]
    return any(k in source_name for k in trusted_kr)


def _fetch_google_news(q_cfg: dict[str, Any]) -> list[dict[str, Any]]:
    encoded = urllib.parse.quote(q_cfg["query"])
    url = f"https://news.google.com/rss/search?q={encoded}&hl=ko&gl=KR&ceid=KR:ko"
    items: list[dict[str, Any]] = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        channel = root.find("channel")
        if channel is None:
            return []

        raw_entries = []
        for item in channel.findall("item")[: q_cfg["limit"] * 3]:
            title_full = _clean_html(item.findtext("title", ""))
            link = item.findtext("link", "").strip()
            pub_date = _parse_pubdate(item.findtext("pubDate", ""))
            desc = _clean_html(item.findtext("description", ""))
            source_el = item.find("source")
            source_name = source_el.text.strip() if (source_el is not None and source_el.text) else "주요 언론"
            source_url = source_el.attrib.get("url", "") if source_el is not None else ""

            title = re.sub(r"\s*-\s*[^-]+$", "", title_full).strip() or title_full
            trusted = _is_trusted(source_url, source_name)
            raw_entries.append({
                "group": q_cfg["group"],
                "cat": q_cfg["cat"],
                "media": q_cfg["media"],
                "must_include": bool(q_cfg.get("must_include", False)),
                "source": source_name,
                "trusted": trusted,
                "date": pub_date,
                "title": title,
                "url": link,
                "raw_summary": desc,
            })

        raw_entries.sort(key=lambda x: (not x["trusted"], x["date"]), reverse=False)
        items.extend(raw_entries[: q_cfg["limit"]])
    except Exception as exc:
        print(f"[news_collector] Google News fetch failed ({q_cfg['cat']}): {exc}")
    return items


def _fetch_direct_rss(feed_cfg: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    try:
        resp = requests.get(feed_cfg["url"], headers=HEADERS, timeout=10)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        channel = root.find("channel")
        if channel is None:
            return []
        for item in channel.findall("item")[: feed_cfg["limit"]]:
            title = _clean_html(item.findtext("title", ""))
            link = item.findtext("link", "").strip()
            pub_date = _parse_pubdate(item.findtext("pubDate", ""))
            desc = _clean_html(item.findtext("description", ""))[:400]
            if not title or not link:
                continue
            items.append({
                "group": feed_cfg["group"],
                "cat": feed_cfg["cat"],
                "media": feed_cfg["media"],
                "must_include": False,
                "source": feed_cfg["name"],
                "trusted": True,
                "date": pub_date,
                "title": title,
                "url": link,
                "raw_summary": desc,
            })
    except Exception as exc:
        print(f"[news_collector] Direct RSS failed ({feed_cfg['name']}): {exc}")
    return items


def collect_news() -> list[dict[str, Any]]:
    """4대 카테고리 뉴스 수집 (드라마 / AI / YOUTUBE / 기타+서울랜드 필수)"""
    collected: list[dict[str, Any]] = []
    for q_cfg in NEWS_QUERIES:
        collected.extend(_fetch_google_news(q_cfg))
        time.sleep(0.35)
    for f_cfg in DIRECT_RSS_FEEDS:
        collected.extend(_fetch_direct_rss(f_cfg))

    seen_titles: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for item in collected:
        norm = re.sub(r"[^0-9a-zA-Z가-힣]", "", item["title"].lower())[:36]
        if not norm or norm in seen_titles:
            continue
        seen_titles.add(norm)
        deduped.append(item)
    return deduped
