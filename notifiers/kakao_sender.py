"""카카오톡 '나에게 보내기' 자동 발송기 (Refresh Token 자동 갱신 포함)"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import requests

from config import BASE_DIR


def _update_env_var(key: str, value: str) -> None:
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    content = env_path.read_text(encoding="utf-8")
    if re.search(rf"^{key}=", content, flags=re.M):
        content = re.sub(rf"^{key}=.*$", f"{key}={value}", content, flags=re.M)
    else:
        content += f"\n{key}={value}\n"
    env_path.write_text(content, encoding="utf-8")


def _refresh_access_token() -> str:
    rest_key = os.getenv("KAKAO_REST_API_KEY", "").strip()
    refresh_token = os.getenv("KAKAO_REFRESH_TOKEN", "").strip()
    client_secret = os.getenv("KAKAO_CLIENT_SECRET", "").strip()
    if not rest_key or not refresh_token:
        return ""
    data = {
        "grant_type": "refresh_token",
        "client_id": rest_key,
        "refresh_token": refresh_token,
    }
    if client_secret:
        data["client_secret"] = client_secret
    r = requests.post("https://kauth.kakao.com/oauth/token", data=data, timeout=10)
    if r.status_code != 200:
        print(f"[kakao_sender] Token refresh failed: {r.text}")
        return ""
    res = r.json()
    new_access = res.get("access_token", "")
    if new_access:
        os.environ["KAKAO_ACCESS_TOKEN"] = new_access
        _update_env_var("KAKAO_ACCESS_TOKEN", new_access)
    if res.get("refresh_token"):
        os.environ["KAKAO_REFRESH_TOKEN"] = res["refresh_token"]
        _update_env_var("KAKAO_REFRESH_TOKEN", res["refresh_token"])
    return new_access


def send_kakao_briefing(
    date_iso: str,
    signals: list[dict[str, Any]],
    gov_bids: list[dict[str, Any]],
    dashboard_url: str,
    market: list[dict[str, Any]] | None = None,
    drama_metrics: dict[str, Any] | None = None,
) -> bool:
    access_token = os.getenv("KAKAO_ACCESS_TOKEN", "").strip()
    if not access_token:
        access_token = _refresh_access_token()
    if not access_token:
        print("[kakao_sender] KAKAO_ACCESS_TOKEN 미설정 — 발송 건너뜀 (.env 설정 후 자동 발송)")
        return False

    link_url = f"{dashboard_url.rstrip('/')}?date={date_iso}" if dashboard_url.startswith("http") else "https://developers.kakao.com"
    lines = [f"☀️ [{date_iso} 10:00 데일리 인텔리전스]", "대표님, 오늘의 통합 브리핑 요약본입니다.", ""]

    if market:
        mkt_str = " | ".join(f"{m['name']} {m['value']}({m['change']})" for m in market[:3])
        lines.append(f"📈 {mkt_str}")
        lines.append("")

    lines.append("📌 핵심 시그널")
    for i, s in enumerate(signals[:3], start=1):
        lines.append(f"{i}. {s['title'][:46]}")

    yb = (drama_metrics or {}).get("yesterdayBroadcast", {})
    y_dramas = yb.get("dramas", [])
    y_vars = yb.get("varieties", [])
    if y_dramas or y_vars:
        lines.append("")
        lines.append(f"📺 {yb.get('broadcastLabel', '전일 방송')} 시청률 TOP")
        if y_dramas:
            d0 = y_dramas[0]
            lines.append(f"• 드라마: {d0['title']} ({d0['channel']} {d0['rating']})")
        if y_vars:
            v0 = y_vars[0]
            lines.append(f"• 예능: {v0['title']} ({v0['channel']} {v0['rating']})")

    if gov_bids:
        lines.append("")
        lines.append(f"🏛️ 공공 입찰·지원공고 ({len(gov_bids)}건)")
        for b in gov_bids[:2]:
            lines.append(f"• [{b['budget']}] {b['title'][:34]}")

    lines.append("")
    if dashboard_url.startswith("http"):
        lines.append(f"🔗 웹 대시보드: {link_url}")
    lines.append("🔒 임원 전용 비밀번호: 0719")

    text = "\n".join(lines)[:950]

    template_obj = {
        "object_type": "text",
        "text": text,
        "link": {"web_url": link_url, "mobile_web_url": link_url},
        "button_title": "대시보드 전체 보기",
    }

    def _post(tok: str) -> requests.Response:
        return requests.post(
            "https://kapi.kakao.com/v2/api/talk/memo/default/send",
            headers={"Authorization": f"Bearer {tok}"},
            data={"template_object": json.dumps(template_obj, ensure_ascii=False)},
            timeout=10,
        )

    r = _post(access_token)
    if r.status_code == 401:
        new_tok = _refresh_access_token()
        if new_tok:
            r = _post(new_tok)

    if r.status_code == 200:
        print("[kakao_sender] 카카오톡 발송 성공!")
        return True
    print(f"[kakao_sender] 카카오톡 발송 실패: {r.status_code} {r.text}")
    return False
