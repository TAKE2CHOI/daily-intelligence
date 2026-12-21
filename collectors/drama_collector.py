"""드라마 시청률 (MBC·SBS·KBS·tvN·JTBC·TV조선·ENA·MBN·채널A) & OTT 드라마 순위 (국내·전세계) 수집기
- 지상파 + 종편(JTBC·TV조선·MBN·채널A) + 케이블(tvN·ENA) 모두 포함!
- 국내 TV 주간/일간 드라마·예능 시청률: 다음(Daum) 닐슨코리아 공식 표 수집
- 국내/전세계 OTT 드라마 순위: 다음(Daum) + Netflix Tudum 공식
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

TARGET_CHANNELS = (
    "MBC", "SBS", "KBS1", "KBS2", "tvN", "JTBC", "TV조선", "TV CHOSUN", "ENA", "MBN", "채널A"
)

RERUN_AND_NEWS_SKIP = (
    "재방송", "<재>", "(재)", "재)", "스페셜", "프리미어", "하이라이트", "몰아보기",
    "뉴스", "사건반장", "정치부회의", "아침&", "와이드", "브리핑", "시사", "특보",
    "다큐", "인간극장", "6시내고향", "생생정보", "생활의달인", "명의", "그것이알고싶다"
)

VARIETY_HINTS = (
    "트롯", "유퀴즈", "무쇠소녀", "보검매직", "지구마불", "냉장고", "불타는",
    "나는SOLO", "나솔", "이혼숙려", "이제만나러", "아는형님", "동치미", "알토란",
    "놀라운토요일", "런닝맨", "나혼자산다", "미운우리새끼", "라디오스타", "편스토랑",
    "홈즈", "최강야구", "뭉쳐야", "1박2일", "전참시", "복면가왕", "불후의명곡",
    "아침마당", "같이삽시다", "한블리", "톡파원", "벌거벗은", "어쩌다어른", "식객", "허영만"
)


def _parse_rating_float(r_str: str) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)", r_str or "")
    return float(m.group(1)) if m else 0.0


def _normalize_channel(ch: str) -> str:
    if "TV CHOSUN" in ch.upper():
        return "TV조선"
    return ch


def _clean_title(title: str) -> str:
    # 예: "TVN토일드라마(기프트)" → "기프트", "미스터트롯4-2부" → "미스터트롯4"
    t = title.strip()
    m_wrap = re.match(r"^(?:TVN|ENA|JTBC|MBC|SBS|KBS\d?|MBN|채널A|TV조선)?\s*(?:토일|월화|수목|금토|일일|주말)?드라마\(([^)]+)\)$", t, re.IGNORECASE)
    if m_wrap:
        t = m_wrap.group(1).strip()
    t = re.sub(r"[\s\-]*\d+부$", "", t).strip()
    return t


def _collect_daum_rating_queries(
    queries: list[tuple[str, str]],
    limit: int = 14,
    mode: str = "all",
    exclude_norms: set[str] | None = None,
) -> list[dict[str, Any]]:
    """다음(Daum) 닐슨코리아 시청률 표 수집 (지상파·종편·케이블 통합, 재방송/뉴스 제외)"""
    seen_titles: set[str] = set()
    rows_out: list[dict[str, Any]] = []
    ex_set = exclude_norms or set()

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
                raw_title, raw_channel, rating = cols[1], cols[2], cols[3]
                if not raw_title or "%" not in rating:
                    continue
                if any(skip in raw_title for skip in RERUN_AND_NEWS_SKIP):
                    continue
                if not any(ch.lower() in raw_channel.lower() for ch in TARGET_CHANNELS):
                    continue

                title = _clean_title(raw_title)
                channel = _normalize_channel(raw_channel)
                norm = re.sub(r"[^0-9a-zA-Z가-힣]", "", title.lower())
                if not norm or norm in seen_titles or norm in ex_set:
                    continue

                is_var = any(vh.lower() in title.lower() for vh in VARIETY_HINTS)
                if mode == "drama" and is_var:
                    continue

                seen_titles.add(norm)
                rows_out.append({
                    "title": title,
                    "channel": channel,
                    "group": group_label,
                    "rating": rating,
                    "rating_val": _parse_rating_float(rating),
                    "url": f"https://search.daum.net/search?w=tot&q={urllib.parse.quote(title + ' 시청률')}",
                })
            time.sleep(0.3)
        except Exception as exc:
            print(f"[drama_collector] Daum rating fetch failed ({q}): {exc}")

    rows_out.sort(key=lambda x: x["rating_val"], reverse=True)
    return rows_out[:limit]


def _collect_tv_ratings() -> list[dict[str, Any]]:
    """닐슨코리아 주간 통합 드라마 시청률 (지상파 + 케이블 tvN·ENA + 종편 JTBC·TV조선·MBN·채널A)"""
    # 먼저 케이블/종편 예능 제목을 확보해 주간 종합표에서 드라마만 깨끗하게 분리
    var_rows = _collect_daum_rating_queries(
        [("케이블 예능", "케이블 예능 시청률"), ("종편 예능", "종편 예능 시청률")],
        limit=30,
        mode="all",
    )
    var_norms = {re.sub(r"[^0-9a-zA-Z가-힣]", "", v["title"].lower()) for v in var_rows}

    queries = [
        ("지상파 주간", "주간 드라마 시청률"),
        ("케이블 주간", "주간 케이블 시청률"),
        ("종편 주간", "주간 종편 시청률"),
        ("지상파 일간", "드라마 시청률"),
    ]
    return _collect_daum_rating_queries(queries, limit=16, mode="drama", exclude_norms=var_norms)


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
        time.sleep(0.3)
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
    """전일(어제 요일) 방송된 주요 드라마·예능 시청률 (지상파 + 케이블 tvN·ENA + 종편 JTBC·TV조선·MBN·채널A)"""
    yest = datetime.now() - timedelta(days=1)
    wd_kr = ["월", "화", "수", "목", "금", "토", "일"][yest.weekday()]
    yest_label = f"{yest.strftime('%Y.%m.%d')} ({wd_kr}) 방송분"

    # 1) 전일 예능 (지상파 + 케이블 + 종편)
    varieties = _collect_daum_rating_queries(
        [("지상파", "예능 시청률"), ("케이블", "케이블 예능 시청률"), ("종편", "종편 예능 시청률")],
        limit=10,
        mode="all",
    )
    var_norms = {re.sub(r"[^0-9a-zA-Z가-힣]", "", v["title"].lower()) for v in varieties}

    # 2) 전일 드라마 (지상파 + 케이블 시청률에서 예능 제외 + 종편 시청률에서 예능 제외)
    dramas = _collect_daum_rating_queries(
        [("지상파", "드라마 시청률"), ("케이블", "케이블 시청률"), ("종편", "종편 시청률")],
        limit=10,
        mode="drama",
        exclude_norms=var_norms,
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
