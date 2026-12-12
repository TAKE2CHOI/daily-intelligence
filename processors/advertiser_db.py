"""유튜브 프로그램별 광고(PPL / 커머스) 누적 DB 관리"""
from __future__ import annotations

import json
from typing import Any

from config import ADVERTISER_DB_PATH


def load_advertiser_db() -> dict[str, Any]:
    if ADVERTISER_DB_PATH.exists():
        try:
            data = json.loads(ADVERTISER_DB_PATH.read_text(encoding="utf-8"))
            if "records" in data:
                return data
            # 구버전(brands dict) 마이그레이션 호환
            if "brands" in data:
                migrated = []
                for b in data["brands"].values():
                    migrated.append({
                        "key": f"{b.get('channel','')}::{b.get('brand','')}",
                        "program": b.get("channel", ""),
                        "channel_url": b.get("channel_url", ""),
                        "tier": b.get("tier", "경쟁"),
                        "ad_type": b.get("ad_type", "PPL"),
                        "brand": b.get("brand", ""),
                        "industry": b.get("industry", "브랜드/소비재"),
                        "guest": b.get("guest", "-"),
                        "count": int(b.get("count", 1)),
                        "date": b.get("date", ""),
                        "video": b.get("video", ""),
                        "url": b.get("url", ""),
                    })
                return {"records": migrated, "seen_video_ids": data.get("seen_video_ids", [])}
        except Exception:
            pass
    return {"records": [], "seen_video_ids": []}


def update_advertiser_db(new_ads: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """프로그램별 PPL·커머스 광고 내역을 누적 DB에 병합 저장"""
    db = load_advertiser_db()
    records: list[dict[str, Any]] = db.setdefault("records", [])
    seen_vids: set[str] = set(db.get("seen_video_ids", []))
    by_key = {r["key"]: r for r in records if "key" in r}
    added_today = 0

    for ad in new_ads:
        vid = ad.get("video_id", "")
        if vid and vid in seen_vids:
            continue
        if vid:
            seen_vids.add(vid)

        program = ad.get("program", "유튜브 채널").strip()
        brand = ad.get("brand", "광고주 확인").strip()
        ad_type = ad.get("ad_type", "PPL")
        key = f"{program}::{brand}"
        added_today += 1

        if key not in by_key:
            rec = {
                "key": key,
                "program": program,
                "channel_url": ad.get("channel_url", ""),
                "tier": ad.get("tier", "경쟁"),
                "ad_type": ad_type,
                "brand": brand,
                "industry": ad.get("industry", "브랜드/소비재"),
                "guest": ad.get("guest", "-"),
                "count": 1,
                "date": ad.get("date", ""),
                "video": ad.get("video", ""),
                "url": ad.get("url", ""),
            }
            by_key[key] = rec
            records.append(rec)
        else:
            rec = by_key[key]
            rec["count"] = int(rec.get("count", 1)) + 1
            rec["ad_type"] = ad_type
            rec["guest"] = ad.get("guest", rec.get("guest", "-"))
            rec["date"] = ad.get("date", rec.get("date", ""))
            rec["video"] = ad.get("video", rec.get("video", ""))
            rec["url"] = ad.get("url", rec.get("url", ""))

    db["seen_video_ids"] = sorted(seen_vids)[-5000:]
    records.sort(key=lambda x: (x.get("date", ""), x.get("count", 0)), reverse=True)
    db["records"] = records

    ADVERTISER_DB_PATH.write_text(
        json.dumps(db, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return records, added_today
