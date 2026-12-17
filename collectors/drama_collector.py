"""드라마 시청률 (MBC·SBS·KBS·tvN·JTBC·TV조선·ENA 등) & OTT 드라마 순위 (국내·전세계) 수집기
- 국내 TV 주간/일간 드라마·예능 시청률: 다음(Daum) 닐슨코리아 공식 표 수집 (안정적 무차단)
- 국내 OTT 드라마 순위: 다음(Daum) 넷플릭스·디즈니+·티빙 순위 + Netflix Tudum 공식 보완
- 전세계 OTT 드라마 순위: Netflix Tudum 공식 글로벌 비영어/영어 TOP 10
- 화제성 프로그램 별도 노티: Google News RSS
"""
from __future__ import annotations

import html
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import Any

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8",
}

TARGET_CHANNELS = ("MBC", "SBS", "KBS1", "KBS2", "tvN", "JTBC", "TV조선", "ENA", "MBN", "채널A")


def _parse_rating_float(r_str: str) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)", r_str or "")
    return float(m.group(1)) if m else 0.0


def _collect_daum_rating_queries(queries: list[tuple[str, str]], limit: int = 12) -> list[dict[str, Any]]:
    """다음(Daum) 닐슨코리아 시청률 표 수집 (재방송/스페셜 제외)"""
    seen_titles: set[str] = set()
    rows_out: list[dict[str, Any]] = []

    for group_label, q in queries:
        try:
            r = requests.get(
                "https://search.daum.net/search",
                params={"w": "tot", "q": q},
                headers=HEADERS,
                timeout=8,
            )
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "lxml")
            for tr in soup.select("table tr"):
                cols = [c.get_text(" ", strip=True) for c in tr.select("td")]
                if len(cols) < 4:
                    continue
                title, channel, rating = cols[1], cols[2], cols[3]
                if not title or "%" not in rating:
                    continue
                if any(skip in title for skip in ("재방송", "스페셜", "프리미어", "하이라이트", "몰아보기", "재)")):
                    continue
                if not any(ch.lower() in channel.lower() for ch in TARGET_CHANNELS):
                    continue
                base_title = re.sub(r"\s*\d+부$", "", title).strip()
                norm = re.sub(r"\s+", "", base_title)
                if norm in seen_titles:
                    continue
                seen_titles.add(norm)
                rows_out.append({
                    "title": title,
                    "channel": channel,
                    "group": group_label,
                    "rating": rating,
                    "rating_val": _parse_rating_float(rating),
                    "url": f"https://search.daum.net/search?w=tot&q={urllib.parse.quote(base_title + ' 시청률')}",
                })
            time.sleep(0.35)
        except Exception as exc:
            print(f"[drama_collector] Daum rating fetch failed ({q}): {exc}")

    rows_out.sort(key=lambda x: x["rating_val"], reverse=True)
    return rows_out[:limit]


def _collect_tv_ratings() -> list[dict[str, Any]]:
    """닐슨코리아 주간 드라마 시청률 통합 수집 (지상파 + 케이블 + 종편 전 작품 포함)"""
    queries = [
        ("지상파 주간", "주간 드라마 시청률"),
        ("케이블 주간", "주간 케이블 드라마 시청률"),
        ("종편 주간", "주간 종편 드라마 시청률"),
        ("지상파 일간", "드라마 시청률"),
    ]
    return _collect_daum_rating_queries(queries, limit=14)


def _collect_daum_ott_domestic(query: str, platform: str, limit: int = 7) -> list[dict[str, Any]]:
    """다음(Daum) OTT 드라마 인기 순위 (국내: 넷플릭스·디즈니+·티빙)"""
    items: list[dict[str, Any]] = []
    try:
        r = requests.get(
            "https://search.daum.net/search",
            params={"w": "tot", "q": query},
            headers=HEADERS,
            timeout=8,
        )
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")
        names = [
            el.get_text(" ", strip=True)
            for el in soup.select(".item-title, .tit_main, .c-item-doc .tit-g")
            if 2 <= len(el.get_text(strip=True)) <= 35
        ]
        # 뉴스 제목이나 광고 문구 제외 필터
        filtered = []
        for n in dict.fromkeys(names):
            if any(bad in n for bad in ("시청률", "순위", "넷플릭스", "디즈니", "티빙", "쿠팡", "http")):
                continue
            filtered.append(n)
            if len(filtered) >= limit:
                break
        for rank, title in enumerate(filtered, start=1):
            items.append({
                "rank": rank,
                "title": title,
                "meta": f"{platform} 국내",
                "url": f"https://search.daum.net/search?w=tot&q={urllib.parse.quote(title + ' 드라마')}",
            })
        time.sleep(0.35)
    except Exception as exc:
        print(f"[drama_collector] Daum OTT domestic failed ({platform}): {exc}")
    return items


def _collect_netflix_tudum(path: str, label: str, limit: int = 7) -> list[dict[str, Any]]:
    """Netflix Tudum 공식 TV TOP 10 (국내 / 글로벌 비영어 / 글로벌 영어)"""
    items: list[dict[str, Any]] = []
    try:
        url = f"https://www.netflix.com/tudum/top10/{path}"
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")
        for idx, tr in enumerate(soup.select("table tbody tr")[:limit], start=1):
            cols = [c.get_text(" ", strip=True) for c in tr.select("td")]
            if not cols:
                continue
            raw_title = re.sub(r"^\d+\s*", "", cols[0]).strip()
            weeks = cols[1] if len(cols) > 1 else ""
            views = cols[2] if len(cols) > 2 else ""
            meta_parts = []
            if views:
                meta_parts.append(f"조회 {views}")
            if weeks:
                meta_parts.append(f"{weeks}주 연속")
            items.append({
                "rank": idx,
                "title": raw_title,
                "meta": " · ".join(meta_parts) if meta_parts else label,
                "url": f"https://search.daum.net/search?w=tot&q={urllib.parse.quote(raw_title + ' 넷플릭스')}",
            })
    except Exception as exc:
        print(f"[drama_collector] Tudum failed ({path}): {exc}")
    return items


def _collect_buzz_notifications(limit: int = 4) -> list[dict[str, Any]]:
    """화제성 있는 드라마·예능 프로그램 별도 노티 수집 (펀덱스·자체 최고 시청률·화제성 1위)"""
    q = '(펀덱스 화제성 OR 굿데이터 화제성 OR 자체 최고 시청률 OR 화제성 1위) (드라마 OR 예능) when:5d'
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=ko&gl=KR&ceid=KR:ko"
    notis: list[dict[str, Any]] = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=9)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        ch = root.find("channel")
        if ch is None:
            return []
        seen: set[str] = set()
        for item in ch.findall("item")[:12]:
            raw_t = html.unescape(item.findtext("title", ""))
            title = re.sub(r"\s*-\s*[^-]+$", "", raw_t).strip()
            link = item.findtext("link", "").strip()
            src_el = item.find("source")
            src = src_el.text.strip() if (src_el is not None and src_el.text) else "방송·엔터"
            norm = re.sub(r"[^0-9a-zA-Z가-힣]", "", title)[:28]
            if not norm or norm in seen:
                continue
            seen.add(norm)

            if "최고" in title or "경신" in title:
                tag = "최고 시청률"
            elif "1위" in title or "펀덱스" in title or "화제성" in title:
                tag = "화제성 TOP"
            else:
                tag = "화제 프로그램"

            notis.append({
                "tag": tag,
                "title": title,
                "source": src,
                "url": link,
            })
            if len(notis) >= limit:
                break
    except Exception as exc:
        print(f"[drama_collector] Buzz noti fetch failed: {exc}")
    return notis


def collect_yesterday_broadcast_and_buzz() -> dict[str, Any]:
    """전일(어제 요일) 방송된 주요 드라마·예능 시청률 + 화제성 프로그램 별도 노티"""
    yest = datetime.now() - timedelta(days=1)
    wd_kr = ["월", "화", "수", "목", "금", "토", "일"][yest.weekday()]
    yest_label = f"{yest.strftime('%Y.%m.%d')} ({wd_kr}) 방송분"

    dramas = _collect_daum_rating_queries(
        [("지상파", "드라마 시청률"), ("케이블", "케이블 드라마 시청률"), ("종편", "종편 드라마 시청률")],
        limit=8,
    )
    varieties = _collect_daum_rating_queries(
        [("지상파", "예능 시청률"), ("케이블", "케이블 예능 시청률"), ("종편", "종편 예능 시청률")],
        limit=8,
    )
    buzz_notis = _collect_buzz_notifications(limit=4)

    return {
        "broadcastLabel": yest_label,
        "updatedAt": datetime.now().strftime("%H:%M"),
        "dramas": dramas,
        "varieties": varieties,
        "buzzNotis": buzz_notis,
    }


def collect_drama_ratings_and_ott() -> dict[str, Any]:
    """TV 주요 드라마 시청률 + OTT 드라마 순위(국내/전세계) + 전일 드라마·예능 시청률 & 화제성 노티"""
    tv_ratings = _collect_tv_ratings()

    nf_dom = _collect_daum_ott_domestic("넷플릭스 드라마 순위", "넷플릭스")
    if not nf_dom:
        nf_dom = _collect_netflix_tudum("south-korea/tv", "넷플릭스 국내")

    ott_domestic = [
        {"platform": "Netflix (넷플릭스)", "color": "#E50914", "items": nf_dom},
        {"platform": "Disney+ (디즈니+)", "color": "#113CCF", "items": _collect_daum_ott_domestic("디즈니플러스 드라마 순위", "디즈니+")},
        {"platform": "TVING (티빙)", "color": "#FF153C", "items": _collect_daum_ott_domestic("티빙 드라마 순위", "티빙")},
    ]

    ott_global = [
        {"platform": "Netflix 글로벌 (비영어 · K-드라마)", "color": "#E50914", "items": _collect_netflix_tudum("tv-non-english", "글로벌 비영어")},
        {"platform": "Netflix 글로벌 (영어권 TV)", "color": "#15171C", "items": _collect_netflix_tudum("tv", "글로벌 영어")},
    ]

    yesterday_broadcast = collect_yesterday_broadcast_and_buzz()

    return {
        "tvRatings": tv_ratings,
        "ottDomestic": ott_domestic,
        "ottGlobal": ott_global,
        "yesterdayBroadcast": yesterday_broadcast,
    }
