"""텔레그램 봇 자동 발송기"""
from __future__ import annotations

import html
import os
from typing import Any

import requests


def send_telegram_briefing(
    date_iso: str,
    signals: list[dict[str, Any]],
    gov_bids: list[dict[str, Any]],
    advertisers_count: int,
    dashboard_url: str,
) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("[telegram_sender] TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID 미설정 — 발송 건너뜀")
        return False

    link_url = f"{dashboard_url.rstrip('/')}?date={date_iso}"
    lines = [
        f"☀️ <b>[{date_iso} 데일리 인텔리전스]</b>",
        "대표님, 오늘 오전 7시 핵심 브리핑입니다.\n",
        "📌 <b>오늘의 핵심 시그널</b>",
    ]
    for i, s in enumerate(signals[:4], start=1):
        lines.append(f"{i}. {html.escape(s['title'])}")

    if gov_bids:
        lines.append(f"\n🏛️ <b>신규 입찰·지원사업 ({len(gov_bids)}건)</b>")
        for b in gov_bids[:3]:
            lines.append(f"• [{html.escape(b['budget'])}] {html.escape(b['title'][:45])}")

    lines.append(f"\n🎯 앞광고 광고주 누적 DB: <b>{advertisers_count}개사</b>")
    lines.append(f'\n👉 <a href="{link_url}">전체 대시보드 바로 보기</a>')

    payload = {
        "chat_id": chat_id,
        "text": "\n".join(lines),
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
        "reply_markup": {
            "inline_keyboard": [[{"text": "📊 오늘의 대시보드 열기", "url": link_url}]]
        },
    }
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json=payload, timeout=10)
        if r.status_code == 200:
            print("[telegram_sender] 텔레그램 발송 성공!")
            return True
        print(f"[telegram_sender] 발송 실패: {r.status_code} {r.text}")
    except Exception as exc:
        print(f"[telegram_sender] 오류: {exc}")
    return False
