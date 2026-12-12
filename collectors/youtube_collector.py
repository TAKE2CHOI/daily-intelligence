"""유튜브 채널 분석 수집기 (v2)
1) 메가 채널: 총 35개 풀에서 전일((today-1)%7) 요일 배정 5개 채널의 '최신 업로드' 단기 지표 분석
2) 타사 경쟁 채널: 우리 회사 IP(일루황·살찐삼촌·뭐먹사)와 경쟁하는 타사 채널 풀에서 매일 4개 최신 업로드 분석
3) 화제/급상승 신규·역주행 채널: 최신 급상승 2개 분석
→ 조회수, 구독자, 신규 콘텐츠 특이점, 게스트, 광고(PPL/커머스) 추출
"""
from __future__ import annotations

import json
import re
import urllib.parse
from datetime import datetime
from typing import Any

import requests

from config import (
    COMMERCE_MARKERS,
    COMPETITOR_CHANNELS_POOL,
    MEGA_CHANNELS_BY_WEEKDAY,
    OUR_OWN_CHANNELS,
    PPL_MARKERS,
    RISING_QUERIES,
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8",
}

KNOWN_BRANDS = {
    "하림": "식품/HMR", "더미식": "식품/HMR", "오뚜기": "식품/HMR", "농심": "식품/HMR",
    "CJ": "식품/HMR", "비비고": "식품/HMR", "풀무원": "식품/HMR", "동원": "식품/HMR",
    "삼양": "식품/HMR", "배달의민족": "플랫폼/배달", "쿠팡이츠": "플랫폼/배달",
    "쿠팡": "이커머스", "컬리": "이커머스", "올리브영": "뷰티/유통", "무신사": "패션/커머스",
    "닌자": "생활/주방가전", "쿠쿠": "생활/주방가전", "삼성": "가전/테크", "LG": "가전/테크",
    "현대": "자동차/모빌리티", "기아": "자동차/모빌리티", "KB": "금융/카드", "신한": "금융/카드",
    "토스": "핀테크/금융", "카카오": "플랫폼/IT", "네이버": "플랫폼/IT", "하이트": "주류/음료",
    "카스": "주류/음료", "켈리": "주류/음료", "테라": "주류/음료", "참이슬": "주류/음료",
    "새로": "주류/음료", "코카콜라": "주류/음료", "CU": "유통/편의점", "GS25": "유통/편의점",
    "세븐일레븐": "유통/편의점", "BBQ": "프랜차이즈/외식", "BHC": "프랜차이즈/외식",
    "교촌": "프랜차이즈/외식", "맥도날드": "프랜차이즈/외식", "버거킹": "프랜차이즈/외식",
    "도미노": "프랜차이즈/외식", "스타벅스": "카페/음료", "정관장": "건강기능식품",
}


def _extract_ad_info(title: str, description: str, paid_flag: bool) -> dict[str, Any]:
    combined = f"{title}\n{description}"
    has_ppl = paid_flag or any(m.lower() in combined.lower() for m in PPL_MARKERS)
    has_commerce = any(m.lower() in combined.lower() for m in COMMERCE_MARKERS)

    if has_ppl and has_commerce:
        ad_type = "PPL+커머스"
    elif has_commerce:
        ad_type = "커머스"
    elif has_ppl:
        ad_type = "PPL"
    else:
        ad_type = "없음"

    brand = ""
    industry = "브랜드/소비재"
    if ad_type != "없음":
        for b, ind in KNOWN_BRANDS.items():
            if b.lower() in combined.lower():
                brand, industry = b, ind
                break
        if not brand:
            patterns = [
                r"(?:유료광고|협찬|제작지원|제공|광고)\s*[:：\-]\s*([가-힣A-Za-z0-9&\s]{2,18})",
                r"(?:with|X|×)\s*([가-힣A-Za-z0-9]{2,14})",
                r"\[([가-힣A-Za-z0-9]{2,14})\s*(?:협찬|광고|공구|특가)\]",
            ]
            for pat in patterns:
                m = re.search(pat, combined, re.IGNORECASE)
                if m and len(m.group(1).strip()) >= 2:
                    brand = m.group(1).strip()
                    break
        if not brand:
            brand = "유료광고/커머스 감지 (영상 더보기 확인)"

    return {"ad_type": ad_type, "brand": brand, "industry": industry}


def _fetch_video_watch_meta(video_id: str) -> tuple[str, bool, str]:
    """영상 상세 페이지에서 전체 설명란, 유료광고 플래그, 정확한 실시간 조회수 추출"""
    try:
        r = requests.get(f"https://www.youtube.com/watch?v={video_id}", headers=HEADERS, timeout=7)
        if r.status_code != 200:
            return "", False, ""
        desc = ""
        m = re.search(r'"shortDescription":"((?:\\.|[^"\\])*)"', r.text)
        if m:
            desc = json.loads(f'"{m.group(1)}"')[:1200]
        paid = ("paidContentOverlay" in r.text) or ("유료 프로모션" in r.text) or ("유료 광고" in desc)
        views_exact = ""
        mv = re.search(r'"viewCount":"(\d+)"', r.text)
        if mv:
            cnt = int(mv.group(1))
            views_exact = f"조회수 {cnt / 10_000:.1f}만회" if cnt >= 10_000 else f"조회수 {cnt:,}회"
        return desc, paid, views_exact
    except Exception:
        return "", False, ""


def _search_channel_latest(keyword: str, sort_recent: bool = True) -> dict[str, Any] | None:
    """채널 구독자수 + 최신 업로드 영상(이번 주 기준) 수집"""
    try:
        q = urllib.parse.quote(keyword)
        # 1차: 기본 검색에서 채널 구독자수 확보 + 최신 영상 탐색 (이번 주 필터 sp=EgIIAw%253D%253D 활용)
        base_url = f"https://www.youtube.com/results?search_query={q}"
        r_base = requests.get(base_url, headers=HEADERS, timeout=9)
        r_base.raise_for_status()
        m_base = re.search(r"var ytInitialData = (\{.*?\});</script>", r_base.text)

        subscribers = "집계중"
        ch_title_found = ""
        ch_url_found = ""
        fallback_video = None

        def _parse_sections(html_text: str):
            m = re.search(r"var ytInitialData = (\{.*?\});</script>", html_text)
            if not m:
                return []
            d = json.loads(m.group(1))
            return (
                d.get("contents", {})
                .get("twoColumnSearchResultsRenderer", {})
                .get("primaryContents", {})
                .get("sectionListRenderer", {})
                .get("contents", [])
            )

        if m_base:
            for sec in _parse_sections(r_base.text):
                for it in sec.get("itemSectionRenderer", {}).get("contents", []):
                    if "channelRenderer" in it and subscribers == "집계중":
                        cr = it["channelRenderer"]
                        ch_title_found = cr.get("title", {}).get("simpleText", "")
                        sub_txt = cr.get("videoCountText", {}).get("simpleText", "")
                        sub_alt = cr.get("subscriberCountText", {}).get("simpleText", "")
                        subscribers = sub_txt if "구독자" in sub_txt else (sub_alt or sub_txt or "집계중")
                        nav = cr.get("navigationEndpoint", {}).get("commandMetadata", {}).get("webCommandMetadata", {}).get("url", "")
                        if nav:
                            ch_url_found = f"https://www.youtube.com{nav}"
                    if "videoRenderer" in it and fallback_video is None:
                        fallback_video = it["videoRenderer"]

        # 2차: 최신 업로드 우선 (이번 주 업로드 필터 EgIIAw%3D%3D)
        chosen_vr = None
        if sort_recent:
            try:
                r_new = requests.get(f"{base_url}&sp=EgIIAw%253D%253D", headers=HEADERS, timeout=8)
                if r_new.status_code == 200:
                    for sec in _parse_sections(r_new.text):
                        for it in sec.get("itemSectionRenderer", {}).get("contents", []):
                            if "videoRenderer" in it:
                                chosen_vr = it["videoRenderer"]
                                break
                        if chosen_vr:
                            break
            except Exception:
                pass

        vr = chosen_vr or fallback_video
        if not vr:
            return None

        vid = vr.get("videoId", "")
        if not vid:
            return None
        v_title = "".join(x.get("text", "") for x in vr.get("title", {}).get("runs", []))
        owner = "".join(x.get("text", "") for x in vr.get("ownerText", {}).get("runs", []))
        nav = (
            vr.get("ownerText", {})
            .get("runs", [{}])[0]
            .get("navigationEndpoint", {})
            .get("commandMetadata", {})
            .get("webCommandMetadata", {})
            .get("url", "")
        )
        views_text = vr.get("viewCountText", {}).get("simpleText", "조회수 집계중")
        pub_text = vr.get("publishedTimeText", {}).get("simpleText", "최신 업로드")
        snippet_runs = vr.get("detailedMetadataSnippets", [{}])[0].get("snippetText", {}).get("runs", [])
        snippet = "".join(x.get("text", "") for x in snippet_runs)
        badge_str = json.dumps(vr.get("badges", []), ensure_ascii=False)
        paid_badge = ("유료" in badge_str) or ("Paid" in badge_str)

        full_desc, paid_watch, views_exact = _fetch_video_watch_meta(vid)
        desc_merged = full_desc or snippet
        ad_info = _extract_ad_info(v_title, desc_merged, paid_badge or paid_watch)

        return {
            "video_id": vid,
            "video_title": v_title,
            "channel": owner or ch_title_found or keyword,
            "channel_url": ch_url_found or (f"https://www.youtube.com{nav}" if nav else f"https://www.youtube.com/watch?v={vid}"),
            "video_url": f"https://www.youtube.com/watch?v={vid}",
            "views_text": views_exact or views_text,
            "published": pub_text,
            "subscribers": subscribers,
            "snippet": snippet,
            "description": desc_merged[:600],
            "ad_type": ad_info["ad_type"],
            "ad_brand": ad_info["brand"],
            "ad_industry": ad_info["industry"],
        }
    except Exception as exc:
        print(f"[youtube_collector] fetch failed ({keyword}): {exc}")
        return None


def collect_youtube_channels() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """전일 업로드 기준 메가 5개(35개 순환) + 타사 경쟁 채널 4개(vs 일루황·살찐삼촌·뭐먹사) + 화제/급상승 2개"""
    today_wd = datetime.now().weekday()
    # 전일 업로드된 채널을 오늘 리포트(단기 D+1 지표)로 분석!
    upload_wd = (today_wd - 1) % 7
    wd_names = ["월", "화", "수", "목", "금", "토", "일"]
    today_str = datetime.now().strftime("%Y.%m.%d")

    targets: list[tuple[str, str, str]] = []
    # 1) 메가 채널: 전일 요일 배정 5개 (월~일 총 35개 순환)
    for ch_kw in MEGA_CHANNELS_BY_WEEKDAY.get(upload_wd, MEGA_CHANNELS_BY_WEEKDAY[0]):
        targets.append(("메가", ch_kw, f"메가 ({wd_names[upload_wd]}업로드→{wd_names[today_wd]}리포트)"))

    # 2) 타사 경쟁 채널: 우리 회사 IP(일루황·살찐삼촌·뭐먹사) 경쟁군 풀에서 매일 4개 로테이션
    pool_len = len(COMPETITOR_CHANNELS_POOL)
    start_idx = (today_wd * 4) % pool_len
    for offset in range(4):
        comp = COMPETITOR_CHANNELS_POOL[(start_idx + offset) % pool_len]
        targets.append(("경쟁", comp["keyword"], comp["vs"]))

    # 3) 화제/급상승 신규·역주행 2개
    for rq in RISING_QUERIES:
        targets.append(("급상승", rq["keyword"], rq["label"]))

    channels_out: list[dict[str, Any]] = []
    detected_ads: list[dict[str, Any]] = []
    seen_vids: set[str] = set()

    for tier, kw, label in targets:
        rec = _search_channel_latest(kw, sort_recent=True)
        if not rec or rec["video_id"] in seen_vids:
            continue
        # 경쟁 채널 섹션에 우리 회사 자체 채널이 섞이지 않도록 보호
        if tier == "경쟁" and any(own in rec["channel"] for own in OUR_OWN_CHANNELS):
            continue
        seen_vids.add(rec["video_id"])

        ch_entry = {
            "tier": tier,
            "tierLabel": label,
            "channel": rec["channel"],
            "channel_url": rec["channel_url"],
            "subscribers": rec["subscribers"],
            "views": rec["views_text"],
            "published": rec["published"],
            "video_id": rec["video_id"],
            "video_title": rec["video_title"],
            "video_url": rec["video_url"],
            "guest": "단독 진행",
            "feature": rec["snippet"][:110] or "최신 업로드 콘텐츠 (원문 확인)",
            "ad_type": rec["ad_type"],
            "ad_brand": rec["ad_brand"],
            "ad_industry": rec["ad_industry"],
            "description": rec["description"],
        }
        channels_out.append(ch_entry)

        if rec["ad_type"] != "없음":
            detected_ads.append({
                "program": rec["channel"],
                "channel_url": rec["channel_url"],
                "tier": tier,
                "ad_type": rec["ad_type"],
                "brand": rec["ad_brand"],
                "industry": rec["ad_industry"],
                "guest": "단독 진행",
                "date": today_str,
                "video": rec["video_title"],
                "url": rec["video_url"],
                "video_id": rec["video_id"],
            })

    return channels_out, detected_ads
