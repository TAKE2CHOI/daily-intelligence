"""AI 요약기 (4대 카테고리 컴팩트 요약 + 유튜브 채널 특이점/게스트/PPL·커머스 정밀 분석)"""
from __future__ import annotations

import json
import os
import re
from typing import Any


def _call_claude_json(prompt: str, api_key: str) -> Any | None:
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        for model_name in ("claude-haiku-4-5-20251001", "claude-sonnet-4-5-20250929", "claude-sonnet-4-20250514"):
            try:
                msg = client.messages.create(
                    model=model_name,
                    max_tokens=3000,
                    messages=[{"role": "user", "content": prompt}],
                )
                text = msg.content[0].text
                m = re.search(r"\[.*\]", text, re.S)
                if m:
                    return json.loads(m.group(0))
            except Exception as err:
                if "not_found" in str(err):
                    continue
                print(f"[summarizer] Claude batch error ({model_name}): {err}")
                return None
    except Exception as exc:
        print(f"[summarizer] Claude client error: {exc}")
    return None


def summarize_news_compact(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """4대 카테고리 뉴스 항목을 '타이틀 + 주요 내용 1~2줄' 형태로 컴팩트 요약"""
    if not items:
        return []
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    by_idx: dict[int, dict[str, Any]] = {}

    if api_key:
        batch_size = 7
        for start in range(0, len(items), batch_size):
            chunk = items[start : start + batch_size]
            payload = [
                {
                    "idx": start + j + 1,
                    "cat": it["cat"],
                    "title": it["title"],
                    "raw": it.get("raw_summary", "")[:280],
                }
                for j, it in enumerate(chunk)
            ]
            prompt = (
                "대표님 아침 브리핑용으로 아래 뉴스 항목들을 아주 간결하게 정리하세요.\n"
                "각 항목마다 한국어 제목(영문이면 번역)과 핵심 내용 summary(1~2문장, 95자 이내)를 "
                "유효한 JSON 배열로만 출력하세요. 문자열 안 큰따옴표는 작은따옴표로 바꾸세요.\n"
                "형식: [{\"idx\":1,\"title_ko\":\"...\",\"summary\":\"...\"}]\n\n"
                f"{json.dumps(payload, ensure_ascii=False)}"
            )
            parsed = _call_claude_json(prompt, api_key)
            if isinstance(parsed, list):
                for x in parsed:
                    if "idx" in x:
                        by_idx[int(x["idx"])] = x
        print(f"[summarizer] 뉴스 Claude AI 요약: {len(by_idx)}/{len(items)}건 완료")

    out = []
    for i, it in enumerate(items, start=1):
        ai = by_idx.get(i, {})
        raw = re.sub(r"\s+", " ", it.get("raw_summary", "")).strip()
        fallback_sum = raw[:115] + ("…" if len(raw) > 115 else "") if raw else f"{it['source']} 보도 — 클릭 시 원문 확인"
        out.append({
            **it,
            "id": i,
            "title": ai.get("title_ko") or it["title"],
            "summary": ai.get("summary") or fallback_sum,
        })
    return out


def enrich_youtube_channels(channels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """유튜브 채널별 게스트·신규 콘텐츠 특이점·광고(PPL/커머스)·광고주명을 Claude AI로 정밀 추출"""
    if not channels:
        return []
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        return channels

    payload = [
        {
            "idx": i + 1,
            "tier": ch["tier"],
            "channel": ch["channel"],
            "title": ch["video_title"],
            "views": ch["views"],
            "desc": ch.get("description", "")[:450],
            "detected_ad": ch.get("ad_type", "없음"),
        }
        for i, ch in enumerate(channels)
    ]
    prompt = (
        "당신은 유튜브 콘텐츠·광고 시장 애널리스트입니다.\n"
        "아래 유튜브 영상 목록에서 각 항목마다 다음 4가지를 추출해 유효한 JSON 배열로만 출력하세요.\n"
        "1) guest: 출연 게스트 이름 (없거나 단독 진행이면 '단독 진행')\n"
        "2) feature: 신규 콘텐츠 특이점·기획 포인트 (한국어 1줄, 55자 이내)\n"
        "3) ad_type: 설명/제목에 PPL·협찬·유료광고가 있으면 'PPL', 공구/쇼핑/구매링크/할인코드면 '커머스', 둘 다면 'PPL+커머스', 없으면 '없음'\n"
        "4) ad_brand: ad_type이 '없음'이 아닐 때 광고주/브랜드명 (없으면 '')\n"
        "문자열 내부 큰따옴표는 작은따옴표로 바꾸세요.\n"
        "형식: [{\"idx\":1,\"guest\":\"...\",\"feature\":\"...\",\"ad_type\":\"없음\",\"ad_brand\":\"\"}]\n\n"
        f"{json.dumps(payload, ensure_ascii=False)}"
    )
    parsed = _call_claude_json(prompt, api_key)
    if not isinstance(parsed, list):
        return channels

    by_idx = {int(x["idx"]): x for x in parsed if "idx" in x}
    print(f"[summarizer] 유튜브 채널 분석 AI 보강: {len(by_idx)}/{len(channels)}건 완료")

    enriched = []
    for i, ch in enumerate(channels, start=1):
        ai = by_idx.get(i, {})
        ad_type = ai.get("ad_type") or ch.get("ad_type", "없음")
        ad_brand = ai.get("ad_brand") or ch.get("ad_brand", "")
        if ad_type == "없음" and ch.get("ad_type", "없음") != "없음":
            ad_type = ch["ad_type"]
            ad_brand = ch.get("ad_brand", "")
        enriched.append({
            **ch,
            "guest": ai.get("guest") or ch.get("guest", "단독 진행"),
            "feature": ai.get("feature") or ch.get("feature", ""),
            "ad_type": ad_type,
            "ad_brand": ad_brand,
        })
    return enriched


def build_top_signals(
    articles: list[dict[str, Any]],
    channels: list[dict[str, Any]],
    gov_bids: list[dict[str, Any]],
    advertisers: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """오늘의 핵심 시그널 TOP 4 (드라마 / AI / 서울랜드·유튜브 / 입찰)"""
    signals: list[dict[str, Any]] = []
    for grp, label, color in (("drama", "드라마", "var(--purple)"), ("ai", "AI", "var(--blue)"), ("youtube", "YT", "var(--rose)")):
        match = next((a for a in articles if a.get("group") == grp), None)
        if match:
            signals.append({
                "badge": label,
                "color": color,
                "href": f"#article-{match['id']}",
                "title": match["title"],
                "desc": match["summary"],
            })

    sl = next((a for a in articles if a.get("must_include")), None)
    if sl:
        signals.append({
            "badge": "서울랜드",
            "color": "var(--amber)",
            "href": f"#article-{sl['id']}",
            "title": sl["title"],
            "desc": sl["summary"],
        })
    else:
        signals.append({
            "badge": "입찰",
            "color": "var(--teal)",
            "href": "#govSection",
            "title": f"공공 입찰·지원사업 {len(gov_bids)}건 · 유튜브 분석 {len(channels)}개 채널 · 광고 DB {len(advertisers)}건",
            "desc": gov_bids[0]["title"] if gov_bids else "하단 유튜브 채널 분석 및 입찰 공고 테이블을 확인하세요.",
        })
    return signals
