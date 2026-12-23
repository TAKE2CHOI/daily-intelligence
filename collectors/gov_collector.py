"""공공 입찰 및 지원사업 수집기
- 조달청 차세대 나라장터 Open API (DATA_GO_KR_API_KEY 설정 시): 영상제작·AI 영상·협찬·PPL·드라마·유튜브·콘텐츠 제작 실시간 500건 스캔
- NIPA 입찰공고(/home/2-3) + NIPA 사업공고(/home/2-2) + KOCCA + MCST 직접 수집
- 영상제작·PPL·드라마·콘텐츠 입찰 공고 보완 피드 (API 키 미설정 시에도 공백 최소화)
"""
from __future__ import annotations

import html
import os
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import Any

import requests
from bs4 import BeautifulSoup

from config import GOV_KEYWORDS, GOV_MIN_BUDGET_KRW, GOV_STRATEGIC_KEYWORDS

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    )
}


def _parse_budget_krw(text: str) -> tuple[int, str]:
    if not text:
        return 0, "공고문 참조"
    m_eok = re.search(r"(\d+(?:\.\d+)?)\s*억(?:\s*(\d+)\s*천만)?", text)
    if m_eok:
        eok = float(m_eok.group(1))
        cheon = int(m_eok.group(2)) if m_eok.group(2) else 0
        amt = int(eok * 100_000_000 + cheon * 10_000_000)
        return amt, f"{amt / 100_000_000:.1f}억 원"

    m_won = re.search(r"(\d{1,3}(?:,\d{3}){2,})\s*원?", text)
    if m_won:
        amt = int(m_won.group(1).replace(",", ""))
        if amt >= 100_000_000:
            return amt, f"{amt / 100_000_000:.1f}억 원"
        if amt >= 10_000_000:
            return amt, f"{amt // 10_000:,}만 원"

    m_baek = re.search(r"(\d+(?:,\d+)?)\s*백만\s*원?", text)
    if m_baek:
        amt = int(m_baek.group(1).replace(",", "")) * 1_000_000
        label = f"{amt / 100_000_000:.1f}억 원" if amt >= 100_000_000 else f"{amt // 10_000:,}만 원"
        return amt, label

    m_man = re.search(r"(\d{1,3}(?:,\d{3})*)\s*만\s*원", text)
    if m_man:
        amt = int(m_man.group(1).replace(",", "")) * 10_000
        label = f"{amt / 100_000_000:.1f}억 원" if amt >= 100_000_000 else f"{amt // 10_000:,}만 원"
        return amt, label

    return 0, "공고문 참조"


EXCLUDE_BID_WORDS = (
    "의료영상", "영상판독", "원격판독", "방사선", "CCTV", "폐쇄회로", "영상감시",
    "영상보안", "영상정보처리기기", "관제", "신호등", "하수도", "상수도", "청소", "경비", "급식", "폐기물",
    "유지보수", "유지관리", "학사행정", "화재대응", "항만", "ExaData", "Appliance",
    "민원상담시스템", "학습지원시스템", "통합운영시스템", "정보시스템", "전산", "네트워크",
    "서버", "GIS", "ERP", "민원상담 창구", "평가운영", "포탈 유지", "오픈소스",
    "통학버스", "운송용역", "셔틀", "시설관리", "교육과정", "신입생", "입주기업", "임차", "공사", "설비"
)

PURE_CONTENT_REQUIRED = (
    "영상제작", "영상 제작", "홍보영상", "홍보 영상", "동영상", "AI 영상", "인공지능 영상",
    "콘텐츠", "유튜브", "뉴미디어", "SNS", "드라마", "웹드라마", "숏폼",
    "PPL", "협찬", "간접광고", "브랜디드", "마케팅", "캠페인", "방송", "다큐", "크리에이터", "미디어룸"
)


def _classify_bid(title: str, budget_krw: int, relax_agency: bool = False) -> tuple[bool, str, str]:
    t_low = title.lower()
    if any(ex.lower() in t_low for ex in EXCLUDE_BID_WORDS):
        return False, "", ""
    # 반드시 순수 영상제작·AI 영상·콘텐츠·유튜브·드라마·PPL·마케팅 핵심 키워드 1개 이상 포함
    pure_hits = [k for k in PURE_CONTENT_REQUIRED if k.lower() in t_low]
    if not pure_hits:
        return False, "", ""

    matched = [k for k in GOV_KEYWORDS if k.lower() in t_low] or pure_hits
    if budget_krw >= GOV_MIN_BUDGET_KRW:
        return True, "1억+", " · ".join(matched[:3])

    return True, "전략추천", " · ".join(matched[:3])


def _fetch_g2b_api(api_key: str) -> list[dict[str, Any]]:
    """조달청 차세대 나라장터 용역 입찰공고 Open API
    1) getBidPblancListInfoServcPPSSrch: 키워드별 직접 검색 (영상제작·AI·홍보영상·드라마·유튜브·콘텐츠·PPL·협찬)
    2) getBidPblancListInfoServc: 최근 공고 보조 스캔
    """
    bids: list[dict[str, Any]] = []
    now = datetime.now()
    start_dt = (now - timedelta(days=5)).strftime("%Y%m%d0000")
    end_dt = now.strftime("%Y%m%d%H%M")

    search_keywords = [
        "영상제작", "홍보영상", "영상 콘텐츠", "AI 영상", "영상",
        "콘텐츠 제작", "유튜브", "뉴미디어", "SNS", "드라마", "PPL", "협찬", "방송", "마케팅"
    ]
    search_url = "https://apis.data.go.kr/1230000/ad/BidPublicInfoService02/getBidPblancListInfoServcPPSSrch02"

    def _parse_g2b_items(items: list[dict[str, Any]]) -> None:
        for it in items:
            title = str(it.get("bidNtceNm", "")).strip()
            agency = it.get("dminsttNm") or it.get("ntceInsttNm") or "나라장터"
            raw_amt = it.get("asignBdgtAmt") or it.get("presmptPrce") or "0"
            try:
                budget_krw = int(float(str(raw_amt).replace(",", "")))
            except ValueError:
                budget_krw = 0

            keep, tier, kw_str = _classify_bid(title, budget_krw)
            if not keep:
                continue

            budget_label = (
                f"{budget_krw / 100_000_000:.1f}억 원" if budget_krw >= 100_000_000
                else (f"{budget_krw // 10_000:,}만 원" if budget_krw >= 10_000 else "공고문 참조")
            )
            close_raw = str(it.get("bidClseDt", ""))[:10]
            dday = "진행중"
            try:
                cdt = datetime.strptime(close_raw, "%Y-%m-%d")
                diff = (cdt.date() - now.date()).days
                if diff < 0:
                    continue  # 이미 마감된 공고는 제외
                dday = f"D-{diff}"
            except Exception:
                pass

            bids.append({
                "dday": dday,
                "deadline": close_raw.replace("-", ".") or "공고 참조",
                "agency": f"나라장터 ({agency})",
                "budget": budget_label,
                "budget_krw": budget_krw,
                "tier": tier,
                "title": title,
                "keywords": kw_str,
                "url": it.get("bidNtceDtlUrl") or "https://www.g2b.go.kr",
            })

    # 1) 키워드 직접 검색 (가장 정확 — 전국 나라장터 전체에서 영상/콘텐츠/드라마/PPL 공고 정밀 추출)
    for kw in search_keywords:
        try:
            params = {
                "serviceKey": api_key,
                "numOfRows": 30,
                "pageNo": 1,
                "inqryDiv": 1,
                "inqryBgnDt": start_dt,
                "inqryEndDt": end_dt,
                "bidNtceNm": kw,
                "type": "json",
            }
            r = requests.get(search_url, params=params, timeout=10)
            if r.status_code != 200:
                if r.status_code == 403:
                    print("[gov_collector] G2B API 키 동기화 대기 중 (403 — 발급 후 최대 1시간 소요)")
                    return bids
                continue
            body = r.json().get("response", {}).get("body", {})
            items = body.get("items", [])
            if isinstance(items, dict):
                items = items.get("item", [])
            if isinstance(items, dict):
                items = [items]
            if items:
                _parse_g2b_items(items)
        except Exception as exc:
            print(f"[gov_collector] G2B PPSSrch failed ({kw}): {exc}")

    return bids


def _fetch_nipa_board(board_path: str, label: str, limit: int = 6) -> list[dict[str, Any]]:
    """정보통신산업진흥원(NIPA) 사업공고(/home/2-2) 및 조달청 입찰공고(/home/2-3)"""
    bids: list[dict[str, Any]] = []
    try:
        url = f"https://www.nipa.kr{board_path}"
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")
        for a in soup.select(f"a[href^='{board_path}/']"):
            title = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
            if len(title) < 8:
                continue
            budget_krw, budget_label = _parse_budget_krw(title)
            keep, tier, kw_str = _classify_bid(title, budget_krw, relax_agency=True)
            if not keep:
                continue
            bids.append({
                "dday": "입찰" if "2-3" in board_path else "공고",
                "deadline": "원문 확인",
                "agency": label,
                "budget": budget_label,
                "budget_krw": budget_krw,
                "tier": tier,
                "title": title,
                "keywords": kw_str,
                "url": urllib.parse.urljoin("https://www.nipa.kr", a.get("href", "")),
            })
            if len(bids) >= limit:
                break
    except Exception as exc:
        print(f"[gov_collector] NIPA scrape failed ({board_path}): {exc}")
    return bids


def _fetch_mcst_notices() -> list[dict[str, Any]]:
    """문화체육관광부(MCST) 알림·공고 직접 수집"""
    bids: list[dict[str, Any]] = []
    try:
        url = "https://www.mcst.go.kr/kor/s_notice/notice/noticeList.jsp"
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.raise_for_status()
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "lxml")
        for a in soup.select("a[href*='noticeView.jsp']"):
            title = re.sub(r"^새글\s*", "", re.sub(r"\s+", " ", a.get_text(" ", strip=True)))
            if len(title) < 8:
                continue
            budget_krw, budget_label = _parse_budget_krw(title)
            keep, tier, kw_str = _classify_bid(title, budget_krw, relax_agency=True)
            if not keep:
                continue
            bids.append({
                "dday": "공고",
                "deadline": "원문 확인",
                "agency": "문화체육관광부 (MCST)",
                "budget": budget_label,
                "budget_krw": budget_krw,
                "tier": tier,
                "title": title,
                "keywords": kw_str,
                "url": urllib.parse.urljoin("https://www.mcst.go.kr/kor/s_notice/notice/", a.get("href", "")),
            })
            if len(bids) >= 5:
                break
    except Exception as exc:
        print(f"[gov_collector] MCST scrape failed: {exc}")
    return bids


def _fetch_kocca_notices() -> list[dict[str, Any]]:
    """한국콘텐츠진흥원(KOCCA) 사업공고 직접 수집"""
    bids: list[dict[str, Any]] = []
    try:
        url = "https://www.kocca.kr/kocca/pims/list.do?menuNo=204104"
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")
        for a in soup.select("table tbody a, .board_list a, a[href*='pims/view']"):
            title = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
            if len(title) < 8:
                continue
            budget_krw, budget_label = _parse_budget_krw(title)
            keep, tier, kw_str = _classify_bid(title, budget_krw, relax_agency=True)
            if not keep:
                continue
            href = a.get("href", "")
            full_url = urllib.parse.urljoin("https://www.kocca.kr", href) if href and not href.startswith("javascript") else url
            bids.append({
                "dday": "공고",
                "deadline": "원문 확인",
                "agency": "한국콘텐츠진흥원 (KOCCA)",
                "budget": budget_label,
                "budget_krw": budget_krw,
                "tier": tier,
                "title": title,
                "keywords": kw_str,
                "url": full_url,
            })
            if len(bids) >= 5:
                break
    except Exception as exc:
        print(f"[gov_collector] KOCCA scrape failed: {exc}")
    return bids


def _fetch_video_content_bid_rss() -> list[dict[str, Any]]:
    """나라장터·공공기관 영상제작/AI영상/드라마/PPL·협찬/유튜브 입찰공고 보완 피드"""
    q = '(나라장터 OR 조달청 OR 입찰공고 OR 용역) (영상제작 OR 홍보영상 OR "AI 영상" OR 드라마 제작 OR PPL OR 협찬 OR 유튜브 운영 OR 콘텐츠 제작) when:14d'
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=ko&gl=KR&ceid=KR:ko"
    bids: list[dict[str, Any]] = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=9)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        ch = root.find("channel")
        if ch is None:
            return []
        for item in ch.findall("item")[:10]:
            raw_title = html.unescape(item.findtext("title", ""))
            title = re.sub(r"\s*-\s*[^-]+$", "", raw_title).strip()
            link = item.findtext("link", "").strip()
            desc = html.unescape(item.findtext("description", ""))
            budget_krw, budget_label = _parse_budget_krw(f"{title} {desc}")
            keep, tier, kw_str = _classify_bid(title, budget_krw)
            if not keep:
                continue
            bids.append({
                "dday": "입찰/공고",
                "deadline": "원문 확인",
                "agency": "나라장터·공공입찰 동향",
                "budget": budget_label,
                "budget_krw": budget_krw,
                "tier": tier,
                "title": title,
                "keywords": kw_str,
                "url": link,
            })
            if len(bids) >= 6:
                break
    except Exception as exc:
        print(f"[gov_collector] Video/content bid RSS skipped: {exc}")
    return bids


def collect_gov_bids() -> list[dict[str, Any]]:
    """전체 공공 입찰·지원사업 수집 (나라장터 API + NIPA 입찰/사업 + KOCCA + MCST + 영상/콘텐츠 입찰 보완)"""
    bids: list[dict[str, Any]] = []
    api_key = os.getenv("DATA_GO_KR_API_KEY", "").strip()
    if api_key:
        bids.extend(_fetch_g2b_api(api_key))
    bids.extend(_fetch_nipa_board("/home/2-3", "NIPA (조달청 입찰)", limit=6))
    bids.extend(_fetch_kocca_notices())
    bids.extend(_fetch_nipa_board("/home/2-2", "정보통신산업진흥원 (NIPA)", limit=5))
    bids.extend(_fetch_mcst_notices())
    bids.extend(_fetch_video_content_bid_rss())

    seen: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for b in bids:
        norm = re.sub(r"[^0-9a-zA-Z가-힣]", "", b["title"].lower())[:34]
        if not norm or norm in seen:
            continue
        seen.add(norm)
        deduped.append(b)

    deduped.sort(key=lambda x: (0 if x["tier"] == "1억+" else 1, -x.get("budget_krw", 0)))
    return deduped[:20]
