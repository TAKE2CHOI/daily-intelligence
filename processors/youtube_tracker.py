"""유튜브 영상 1주일 후(D+7) 최종 수치 지표 추적 DB 관리"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from typing import Any

import requests

from config import YOUTUBE_TRACKING_DB_PATH

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9",
}


def _parse_views_int(views_text: str) -> int:
    """'조회수 123,456회' 또는 '조회수 45만회' → 정수 근사치 변환"""
    if not views_text:
        return 0
    s = views_text.replace(",", "").replace(" ", "")
    m_man = re.search(r"(\d+(?:\.\d+)?)만", s)
    if m_man:
        return int(float(m_man.group(1)) * 10_000)
    m_cheon = re.search(r"(\d+(?:\.\d+)?)천", s)
    if m_cheon:
        return int(float(m_cheon.group(1)) * 1_000)
    m_num = re.search(r"(\d+)", s)
    return int(m_num.group(1)) if m_num else 0


def _fmt_views_kr(n: int) -> str:
    if n >= 10_000:
        return f"{n / 10_000:.1f}만회"
    if n > 0:
        return f"{n:,}회"
    return "집계중"


def _fetch_current_views(video_id: str) -> int:
    """영상 watch 페이지에서 현재 실시간 조회수(viewCount) 정밀 재조회"""
    try:
        r = requests.get(f"https://www.youtube.com/watch?v={video_id}", headers=HEADERS, timeout=7)
        if r.status_code != 200:
            return 0
        m = re.search(r'"viewCount":"(\d+)"', r.text)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    return 0


def update_and_check_week1_tracking(
    today_iso: str,
    today_channels: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    1) 오늘 수집된 채널들의 단기(D+1) 지표를 youtube_tracking_db.json에 누적 기록
    2) 7일 전(D+7) 기록된 영상들의 현재 조회수를 자동 재조회해 1주일 성장 요약 생성
    """
    if YOUTUBE_TRACKING_DB_PATH.exists():
        try:
            db = json.loads(YOUTUBE_TRACKING_DB_PATH.read_text(encoding="utf-8"))
        except Exception:
            db = {"videos": {}}
    else:
        db = {"videos": {}}

    videos: dict[str, Any] = db.setdefault("videos", {})
    today_dt = datetime.strptime(today_iso, "%Y-%m-%d").date()

    # 1. 오늘 수집된 최신 영상들 단기 지표 등록
    for ch in today_channels:
        vid = ch.get("video_id")
        if not vid:
            continue
        if vid not in videos:
            init_v = _parse_views_int(ch.get("views", ""))
            videos[vid] = {
                "video_id": vid,
                "channel": ch.get("channel", ""),
                "channel_url": ch.get("channel_url", ""),
                "tier": ch.get("tier", "메가"),
                "video_title": ch.get("video_title", ""),
                "video_url": ch.get("video_url", ""),
                "tracked_date": today_iso,
                "check_due_date": (today_dt + timedelta(days=7)).isoformat(),
                "initial_views": init_v,
                "initial_views_text": ch.get("views", _fmt_views_kr(init_v)),
                "week1_views": None,
                "week1_checked_date": None,
            }

    # 2. 7일 경과(D+7) 도래 영상 재조회
    completed_week1: list[dict[str, Any]] = []
    upcoming_queue: list[dict[str, Any]] = []

    for vid, rec in list(videos.items()):
        due_dt = datetime.strptime(rec["check_due_date"], "%Y-%m-%d").date()
        if rec.get("week1_views") is None and today_dt >= due_dt:
            cur_v = _fetch_current_views(vid)
            if cur_v > 0:
                rec["week1_views"] = cur_v
                rec["week1_checked_date"] = today_iso

        if rec.get("week1_views") is not None:
            init_v = int(rec.get("initial_views") or 0)
            w1_v = int(rec["week1_views"])
            delta = max(0, w1_v - init_v)
            mult = f"{(w1_v / init_v):.1f}배" if init_v > 0 else "-"
            completed_week1.append({
                "channel": rec["channel"],
                "tier": rec["tier"],
                "video_title": rec["video_title"],
                "video_url": rec["video_url"],
                "tracked_date": rec["tracked_date"],
                "checked_date": rec.get("week1_checked_date", today_iso),
                "initial_text": _fmt_views_kr(init_v),
                "week1_text": _fmt_views_kr(w1_v),
                "delta_text": f"+{_fmt_views_kr(delta)} ({mult})",
            })
        else:
            days_left = max(1, (due_dt - today_dt).days)
            upcoming_queue.append({
                "channel": rec["channel"],
                "tier": rec["tier"],
                "video_title": rec["video_title"],
                "video_url": rec["video_url"],
                "tracked_date": rec["tracked_date"],
                "due_date": rec["check_due_date"],
                "days_left": f"D-{days_left}",
                "initial_text": rec.get("initial_views_text", "-"),
            })

    # 최근 300개 유지 저장
    if len(videos) > 300:
        keep_keys = sorted(videos.keys(), key=lambda k: videos[k].get("tracked_date", ""), reverse=True)[:300]
        db["videos"] = {k: videos[k] for k in keep_keys}

    YOUTUBE_TRACKING_DB_PATH.write_text(
        json.dumps(db, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    completed_week1.sort(key=lambda x: x["checked_date"], reverse=True)
    upcoming_queue.sort(key=lambda x: x["due_date"])

    return {
        "completed": completed_week1[:12],
        "upcoming": upcoming_queue[:8],
        "totalTracked": len(db["videos"]),
    }
