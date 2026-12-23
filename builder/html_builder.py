"""정적 HTML 대시보드(docs/index.html) 및 날짜별 JSON 아카이브 빌더 (v2)
- 오늘의 주요 브리핑 4대 카테고리 분리 (1. 드라마 / 2. AI / 3. YOUTUBE / 4. 기타·서울랜드 필수)
- 유튜브 채널 분석 (① 주요 채널 분석: 메가 요일별 5개 + 경쟁 + 급상승 / ② 프로그램별 PPL·커머스 누적 DB)
- 우측 사이드바: 실시간 경제 주요지표(주가·환율) + 인터랙티브 월간 캘린더
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from config import ARCHIVE_DIR, DOCS_DATA_DIR, DOCS_DIR


def _weekday_kr(dt: datetime) -> str:
    return ["월", "화", "수", "목", "금", "토", "일"][dt.weekday()]


def build_dashboard(
    date_iso: str,
    articles: list[dict[str, Any]],
    channels: list[dict[str, Any]],
    week1_tracking: dict[str, Any],
    advertisers: list[dict[str, Any]],
    gov_bids: list[dict[str, Any]],
    market: list[dict[str, Any]],
    drama_metrics: dict[str, Any],
    signals: list[dict[str, Any]],
    added_ads_today: int,
) -> Path:
    dt = datetime.strptime(date_iso, "%Y-%m-%d")
    wd = _weekday_kr(dt)
    date_label = f"{dt.strftime('%Y.%m.%d')} ({wd}) · 07:00 업데이트"

    daily_payload = {
        "date": date_iso,
        "weekday": wd,
        "dateLabel": date_label,
        "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "addedAdsToday": added_ads_today,
        "signals": signals,
        "dramaMetrics": drama_metrics,
        "articles": articles,
        "channels": channels,
        "week1Tracking": week1_tracking,
        "advertisers": advertisers,
        "govBids": gov_bids,
        "market": market,
    }

    payload_str = json.dumps(daily_payload, ensure_ascii=False, indent=2)
    (ARCHIVE_DIR / f"{date_iso}.json").write_text(payload_str, encoding="utf-8")
    (DOCS_DATA_DIR / f"{date_iso}.json").write_text(payload_str, encoding="utf-8")

    dates_index = []
    for p in sorted(DOCS_DATA_DIR.glob("20??-??-??.json"), reverse=True)[:90]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            dates_index.append({
                "date": p.stem,
                "label": d.get("dateLabel", p.stem).split("·")[0].strip(),
                "count": len(d.get("articles", [])),
            })
        except Exception:
            pass
    (DOCS_DATA_DIR / "dates.json").write_text(
        json.dumps(dates_index, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 3. 정적 HTML 생성 (최근 30일 아카이브를 인라인 내장 → file:// 로컬 바로가기에서도 캘린더 날짜 클릭 즉시 전환!)
    archive_store: dict[str, Any] = {}
    for p in sorted(DOCS_DATA_DIR.glob("20??-??-??.json"), reverse=True)[:30]:
        try:
            archive_store[p.stem] = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    archive_store[date_iso] = daily_payload

    out_path = DOCS_DIR / "index.html"
    out_path.write_text(_render_html(daily_payload, dates_index, archive_store), encoding="utf-8")
    return out_path


def _render_html(
    payload: dict[str, Any],
    dates_index: list[dict[str, Any]],
    archive_store: dict[str, Any],
) -> str:
    safe_payload = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    safe_dates = json.dumps(dates_index, ensure_ascii=False).replace("</", "<\\/")
    safe_store = json.dumps(archive_store, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>오늘의 인텔리전스 · 드라마 · AI · YOUTUBE · 채널분석 · 입찰</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable.min.css">
<style>
:root {{
  --bg: #EEEFEF; --paper: #FAFAF8; --ink: #15171C; --ink-sub: #565C68; --ink-muted: #8C93A0;
  --line: rgba(21,23,28,.12); --line-strong: #15171C;
  --blue: #2E5FE0; --amber: #C1590A; --teal: #0E7A6A; --rose: #C8284D; --purple: #6A38C2;
  --up: #D62839; --down: #1D63DC;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html {{ scroll-behavior: smooth; }}
body {{
  background: var(--bg);
  font-family: "Pretendard Variable", Pretendard, -apple-system, BlinkMacSystemFont, system-ui, sans-serif;
  line-height: 1.58; color: var(--ink); -webkit-font-smoothing: antialiased;
}}
a {{ color: inherit; text-decoration: none; }}
button {{ font-family: inherit; cursor: pointer; }}
.shell {{ max-width: 1180px; margin: 0 auto; background: var(--paper); min-height: 100vh; box-shadow: 0 0 0 1px rgba(21,23,28,.06); }}

/* Header */
header.topbar {{
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 16px 28px 14px; border-bottom: 1.5px solid var(--line-strong); flex-wrap: wrap;
  position: sticky; top: 0; z-index: 30; background: rgba(250,250,248,.96); backdrop-filter: blur(8px);
}}
.brand {{ display: flex; align-items: baseline; gap: 8px; }}
.brand-title {{ font-size: 18.5px; font-weight: 850; letter-spacing: -.025em; }}
.brand-title span {{ color: var(--blue); }}
.brand-sub {{ font-size: 11.5px; font-weight: 700; color: var(--ink-sub); }}
nav.tabs {{ display: flex; gap: 5px; flex-wrap: wrap; align-items: center; }}
nav.tabs button {{
  background: transparent; border: 1px solid transparent; padding: 5px 10px;
  border-radius: 7px; font-size: 12px; font-weight: 700; color: var(--ink-sub); transition: all .15s;
}}
nav.tabs button:hover {{ background: rgba(21,23,28,.05); color: var(--ink); }}
nav.tabs button.active {{ background: var(--ink); color: #fff; }}
.btn-update {{
  display: inline-flex; align-items: center; gap: 5px;
  padding: 5px 11px; border-radius: 7px; border: 1px solid var(--teal);
  background: rgba(14,122,106,.09); color: var(--teal);
  font-size: 12px; font-weight: 800; transition: all .15s;
}}
.btn-update:hover {{ background: var(--teal); color: #fff; }}
.btn-update:disabled {{ opacity: .65; cursor: wait; }}
.update-toast {{
  position: fixed; right: 20px; bottom: 20px; z-index: 999;
  background: var(--ink); color: #fff; padding: 11px 16px; border-radius: 10px;
  font-size: 12.5px; font-weight: 700; box-shadow: 0 10px 28px rgba(0,0,0,.22);
  display: none; align-items: center; gap: 8px;
}}
.update-toast.show {{ display: inline-flex; }}

/* Layout */
.layout {{ display: flex; flex-wrap: wrap; gap: 28px; align-items: flex-start; padding: 22px 28px 56px; }}
.main-col {{ flex: 1 1 700px; min-width: 300px; }}
.rail {{ flex: 0 0 284px; position: sticky; top: 72px; }}

/* Search */
.search-bar {{ display: flex; align-items: center; gap: 10px; border-bottom: 1.5px solid var(--line-strong); padding: 5px 2px 9px; }}
.search-bar input {{ flex: 1; border: 0; outline: 0; background: transparent; font-family: inherit; font-size: 14.5px; font-weight: 500; color: var(--ink); }}
.search-bar input::placeholder {{ color: var(--ink-muted); font-weight: 400; }}
.btn-clear {{ display: none; font-size: 11px; color: var(--ink-sub); padding: 3px 8px; border-radius: 6px; border: 1px solid var(--line); background: #fff; }}

.eyebrow {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-top: 16px; }}
.eyebrow-tag {{ font-size: 11px; color: var(--blue); letter-spacing: .13em; font-weight: 800; }}
.eyebrow-date {{ font-size: 13px; font-weight: 750; color: var(--ink-sub); }}
.live-pill {{ margin-left: auto; font-size: 11px; font-weight: 700; color: var(--teal); background: rgba(14,122,106,.1); padding: 2px 9px; border-radius: 99px; }}

/* Signals */
.signals-box {{ margin-top: 16px; padding: 15px 18px; background: #fff; border: 1px solid var(--line); border-radius: 12px; }}

/* Drama TV Ratings & OTT Rankings */
.drama-metrics-box {{ margin-top: 16px; padding: 16px 18px; background: #fff; border: 1px solid var(--line); border-radius: 12px; }}
.dm-top {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }}
.dm-top h2 {{ font-size: 14.5px; font-weight: 850; letter-spacing: -.015em; }}
.dm-tabs {{ display: flex; gap: 5px; flex-wrap: wrap; }}
.dm-tabs button {{
  padding: 4px 10px; border-radius: 99px; font-size: 11.5px; font-weight: 750;
  border: 1px solid var(--line); background: var(--paper); color: var(--ink-sub);
}}
.dm-tabs button.active {{ background: var(--ink); color: #fff; border-color: var(--ink); }}

.tv-rate-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 7px 14px; }}
.tv-rate-row {{
  display: flex; align-items: center; gap: 8px; padding: 7px 9px;
  background: var(--paper); border: 1px solid var(--line); border-radius: 8px; font-size: 12.2px;
}}
.tv-rank {{ font-size: 11px; font-weight: 850; color: var(--ink-muted); width: 16px; text-align: center; flex: none; }}
.tv-ch {{
  font-size: 10.5px; font-weight: 800; padding: 1.5px 6px; border-radius: 4px;
  background: rgba(106,56,194,.11); color: var(--purple); white-space: nowrap; flex: none;
}}
.tv-title {{ flex: 1; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.tv-title:hover {{ color: var(--blue); text-decoration: underline; }}
.tv-pct {{ font-size: 13px; font-weight: 850; color: var(--rose); font-variant-numeric: tabular-nums; white-space: nowrap; }}

.ott-grid {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }}
.ott-grid.two {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
.ott-col {{ background: var(--paper); border: 1px solid var(--line); border-radius: 9px; padding: 11px 12px; }}
.ott-col-head {{ font-size: 12px; font-weight: 850; padding-bottom: 6px; margin-bottom: 7px; border-bottom: 2px solid var(--ink); display: flex; justify-content: space-between; }}
.ott-list {{ list-style: none; display: grid; gap: 6px; }}
.ott-list li {{ display: flex; align-items: baseline; gap: 6px; font-size: 12px; line-height: 1.38; }}
.ott-rk {{ font-size: 11px; font-weight: 850; color: var(--blue); width: 15px; flex: none; }}
.ott-name {{ font-weight: 750; flex: 1; }}
.ott-name:hover {{ color: var(--blue); text-decoration: underline; }}
.ott-meta {{ font-size: 10.5px; color: var(--ink-muted); display: block; }}
@media (max-width: 780px) {{ .tv-rate-grid, .ott-grid, .ott-grid.two {{ grid-template-columns: 1fr; }} }}

/* Yesterday Broadcast (Drama + Variety) & Buzz Noti */
.yest-box {{ margin-top: 16px; padding: 16px 18px; background: #fff; border: 1px solid var(--line); border-radius: 12px; }}
.yest-split {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }}
.yest-col-title {{ font-size: 12.5px; font-weight: 850; margin-bottom: 8px; padding-bottom: 6px; border-bottom: 2px solid var(--line-strong); display: flex; justify-content: space-between; align-items: center; }}
.yest-list {{ display: grid; gap: 6px; }}
.buzz-strip {{
  margin-top: 14px; padding: 11px 14px; border-radius: 9px;
  background: rgba(200, 40, 77, .055); border: 1px solid rgba(200, 40, 77, .22);
}}
.buzz-head {{ font-size: 12px; font-weight: 850; color: var(--rose); margin-bottom: 7px; display: flex; align-items: center; justify-content: space-between; }}
.buzz-items {{ display: grid; gap: 6px; }}
.buzz-row {{ display: flex; align-items: baseline; gap: 7px; font-size: 12.2px; line-height: 1.45; }}
.buzz-tag {{ font-size: 10px; font-weight: 850; padding: 1.5px 6px; border-radius: 4px; background: var(--rose); color: #fff; white-space: nowrap; flex: none; }}
.buzz-row a {{ font-weight: 750; color: var(--ink); }}
.buzz-row a:hover {{ color: var(--blue); text-decoration: underline; }}
.buzz-src {{ font-size: 10.5px; color: var(--ink-muted); white-space: nowrap; margin-left: auto; }}
@media (max-width: 780px) {{ .yest-split {{ grid-template-columns: 1fr; }} }}
.section-kicker {{ font-size: 12.5px; font-weight: 850; margin-bottom: 8px; display: flex; align-items: center; justify-content: space-between; }}
.daily-signals {{ list-style: none; display: grid; gap: 9px; }}
.daily-signals li {{ display: grid; grid-template-columns: 54px minmax(0,1fr); gap: 8px; align-items: start; }}
.sig-num {{ display: inline-flex; align-items: center; justify-content: center; height: 24px; padding: 0 6px; border-radius: 5px; font-size: 10.5px; font-weight: 800; border: 1px solid currentColor; white-space: nowrap; }}
.daily-signals strong {{ font-size: 13px; line-height: 1.42; display: block; }}
.daily-signals strong a:hover {{ text-decoration: underline; }}
.daily-signals p {{ font-size: 12px; color: var(--ink-sub); margin-top: 1px; }}

/* 4-Category Briefing Grid */
.cat-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin-top: 20px;
}}
.cat-grid.single {{ grid-template-columns: 1fr; }}
.cat-panel {{
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 16px 18px;
}}
.cat-panel-head {{
  display: flex; align-items: center; justify-content: space-between;
  padding-bottom: 9px; margin-bottom: 10px;
  border-bottom: 2px solid var(--line-strong);
}}
.cat-panel-head h3 {{ font-size: 14.5px; font-weight: 850; letter-spacing: -.015em; display: flex; align-items: center; gap: 7px; }}
.cat-panel-head small {{ font-size: 11px; color: var(--ink-muted); font-weight: 700; }}
.cat-dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}

.brief-item {{
  padding: 10px 0;
  border-bottom: 1px solid var(--line);
  scroll-margin-top: 86px;
}}
.brief-item:last-child {{ border-bottom: 0; padding-bottom: 2px; }}
.brief-item.must {{ background: rgba(193,89,10,.05); margin: 0 -8px; padding: 10px 8px; border-radius: 8px; border-bottom-color: rgba(193,89,10,.15); }}
.brief-meta {{ display: flex; align-items: center; gap: 6px; font-size: 11px; color: var(--ink-muted); margin-bottom: 3px; flex-wrap: wrap; }}
.brief-title {{ font-size: 13.5px; font-weight: 800; line-height: 1.44; display: block; color: var(--ink); }}
.brief-title:hover {{ color: var(--blue); text-decoration: underline; text-underline-offset: 2px; }}
.brief-desc {{ font-size: 12.2px; color: var(--ink-sub); margin-top: 4px; line-height: 1.55; }}

.badge {{ display: inline-flex; align-items: center; padding: 1.5px 6px; border-radius: 4px; font-size: 10.5px; font-weight: 800; white-space: nowrap; }}
.b-must {{ background: rgba(193,89,10,.15); color: var(--amber); }}
.b-mega {{ background: rgba(106,56,194,.12); color: var(--purple); }}
.b-comp {{ background: rgba(200,40,77,.12); color: var(--rose); }}
.b-rise {{ background: rgba(14,122,106,.12); color: var(--teal); }}
.b-ppl {{ background: rgba(193,89,10,.14); color: var(--amber); }}
.b-comm {{ background: rgba(46,95,224,.12); color: var(--blue); }}
.b-none {{ background: rgba(21,23,28,.06); color: var(--ink-muted); font-weight: 600; }}

/* Section Headers */
.sec-head {{
  margin-top: 30px; padding-bottom: 9px; border-bottom: 1.5px solid var(--line-strong);
  display: flex; align-items: baseline; justify-content: space-between; gap: 10px; flex-wrap: wrap;
}}
.sec-head h2 {{ font-size: 16px; font-weight: 850; letter-spacing: -.02em; }}
.sec-head small {{ font-size: 11.5px; color: var(--ink-muted); font-weight: 600; }}
.sub-head {{ margin-top: 18px; font-size: 13.5px; font-weight: 800; color: var(--ink); display: flex; align-items: center; justify-content: space-between; }}

.filter-bar {{ display: flex; gap: 6px; flex-wrap: wrap; margin-top: 10px; align-items: center; }}
.pill {{ padding: 4px 10px; border-radius: 99px; font-size: 11.5px; font-weight: 700; border: 1px solid var(--line); background: #fff; color: var(--ink-sub); }}
.pill.active {{ background: var(--ink); color: #fff; border-color: var(--ink); }}
.pill-export {{ margin-left: auto; padding: 4px 10px; border-radius: 7px; font-size: 11.5px; font-weight: 700; border: 1px solid var(--teal); color: var(--teal); background: #fff; }}

/* Tables */
.table-wrap {{ width: 100%; overflow-x: auto; margin-top: 10px; background: #fff; border: 1px solid var(--line); border-radius: 10px; }}
table.data-table {{ width: 100%; min-width: 650px; border-collapse: collapse; font-size: 12.3px; text-align: left; }}
table.data-table th, table.data-table td {{ padding: 10px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }}
table.data-table th {{ font-size: 11px; font-weight: 800; color: var(--ink-sub); background: rgba(21,23,28,.025); white-space: nowrap; }}
table.data-table tr:last-child td {{ border-bottom: 0; }}
table.data-table td a {{ color: var(--blue); font-weight: 700; text-decoration: underline; text-underline-offset: 2px; }}
.sub-muted {{ font-size: 11px; color: var(--ink-muted); margin-top: 2px; }}
.budget-big {{ display: inline-block; padding: 2px 7px; border-radius: 5px; background: rgba(14,122,106,.12); color: var(--teal); font-weight: 800; font-size: 11px; white-space: nowrap; }}
.budget-pick {{ display: inline-block; padding: 2px 7px; border-radius: 5px; background: rgba(193,89,10,.12); color: var(--amber); font-weight: 800; font-size: 11px; white-space: nowrap; }}
.dday {{ font-weight: 800; color: var(--rose); white-space: nowrap; }}
.count-pill {{ display: inline-block; padding: 2px 7px; border-radius: 99px; background: rgba(46,95,224,.1); color: var(--blue); font-weight: 800; font-size: 11px; white-space: nowrap; }}

/* Right Rail: Market + Calendar + Stats */
.rail-card {{ background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 14px 15px; margin-bottom: 14px; }}
.rail-title {{ font-size: 12px; font-weight: 850; margin-bottom: 10px; display: flex; justify-content: space-between; align-items: center; }}

.market-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 7px; }}
.mkt-item {{ background: var(--paper); border: 1px solid var(--line); border-radius: 8px; padding: 8px 9px; }}
.mkt-name {{ font-size: 10.5px; font-weight: 700; color: var(--ink-muted); }}
.mkt-val {{ font-size: 13.5px; font-weight: 850; font-variant-numeric: tabular-nums; margin-top: 1px; }}
.mkt-chg {{ font-size: 11px; font-weight: 800; font-variant-numeric: tabular-nums; }}
.mkt-chg.up {{ color: var(--up); }}
.mkt-chg.down {{ color: var(--down); }}
.mkt-chg.flat {{ color: var(--ink-muted); }}

/* Calendar Widget */
.cal-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
.cal-head button {{ background: var(--paper); border: 1px solid var(--line); border-radius: 5px; width: 24px; height: 24px; font-size: 12px; font-weight: 800; }}
.cal-month {{ font-size: 12.5px; font-weight: 800; }}
.cal-grid {{ display: grid; grid-template-columns: repeat(7, 1fr); gap: 3px; text-align: center; font-size: 11px; }}
.cal-dow {{ font-size: 10px; font-weight: 700; color: var(--ink-muted); padding-bottom: 4px; }}
.cal-dow.sun {{ color: var(--rose); }}
.cal-dow.sat {{ color: var(--blue); }}
.cal-day {{
  height: 28px; border-radius: 6px; border: 1px solid transparent; background: transparent;
  font-size: 11.5px; font-weight: 600; color: var(--ink-muted); position: relative;
}}
.cal-day.has-data {{ color: var(--ink); font-weight: 800; background: rgba(46,95,224,.08); cursor: pointer; }}
.cal-day.has-data:hover {{ background: rgba(46,95,224,.18); }}
.cal-day.selected {{ background: var(--blue); color: #fff; font-weight: 850; }}
.cal-day.has-data::after {{
  content: ""; position: absolute; bottom: 3px; left: 50%; transform: translateX(-50%);
  width: 4px; height: 4px; border-radius: 50%; background: var(--blue);
}}
.cal-day.selected::after {{ background: #fff; }}

.stat-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 7px; }}
.stat-item {{ background: var(--paper); border: 1px solid var(--line); border-radius: 8px; padding: 8px 9px; }}
.stat-item b {{ display: block; font-size: 15.5px; font-weight: 850; }}
.stat-item span {{ font-size: 10.5px; color: var(--ink-muted); font-weight: 600; }}

.hidden {{ display: none !important; }}
mark {{ background: #FFF2A8; padding: 0 2px; border-radius: 2px; }}

/* Executive Password Lock Overlay */
.lock-overlay {{
  position: fixed; inset: 0; z-index: 9999;
  background: rgba(21, 23, 28, .92); backdrop-filter: blur(10px);
  display: flex; align-items: center; justify-content: center; padding: 20px;
}}
.lock-card {{
  width: 100%; max-width: 360px; background: #FAFAF8; border-radius: 16px;
  padding: 28px 24px; text-align: center; box-shadow: 0 20px 50px rgba(0,0,0,.35);
}}
.lock-card h2 {{ font-size: 18px; font-weight: 850; margin-bottom: 6px; }}
.lock-card p {{ font-size: 12.5px; color: var(--ink-sub); margin-bottom: 18px; }}
.lock-card input {{
  width: 100%; padding: 12px 14px; border: 1.5px solid var(--line-strong);
  border-radius: 10px; font-size: 18px; font-weight: 800; text-align: center;
  letter-spacing: .3em; outline: 0; background: #fff;
}}
.lock-card button {{
  width: 100%; margin-top: 10px; padding: 11px; border: 0; border-radius: 10px;
  background: var(--blue); color: #fff; font-size: 14px; font-weight: 800;
}}
.lock-err {{ color: var(--rose); font-size: 12px; font-weight: 700; margin-top: 8px; min-height: 18px; }}

@media (max-width: 920px) {{
  header.topbar {{ padding: 14px 16px; }}
  .layout {{ padding: 16px 16px 40px; }}
  .cat-grid {{ grid-template-columns: 1fr; }}
  .rail {{ flex: 1 1 100%; position: static; }}
}}
</style>
</head>
<body>
<div class="lock-overlay hidden" id="lockOverlay">
  <div class="lock-card">
    <div style="font-size:26px;margin-bottom:8px">🔒</div>
    <h2>임원 전용 데일리 인텔리전스</h2>
    <p>접근 비밀번호를 입력해 주세요.</p>
    <form id="lockForm">
      <input id="lockInput" type="password" inputmode="numeric" maxlength="10" placeholder="••••" autocomplete="off">
      <button type="submit">입장하기</button>
    </form>
    <div class="lock-err" id="lockErr"></div>
  </div>
</div>
<div class="shell">
  <header class="topbar">
    <div class="brand">
      <span class="brand-title">오늘의 <span>인텔리전스</span></span>
      <span class="brand-sub">· 드라마 · AI · YOUTUBE · 채널분석 · 입찰</span>
    </div>
    <nav class="tabs" id="mainTabs">
      <button class="active" data-tab="all">전체 브리핑</button>
      <button data-tab="drama">1. 드라마</button>
      <button data-tab="ai">2. AI</button>
      <button data-tab="youtube">3. YOUTUBE</button>
      <button data-tab="etc">4. 기타·서울랜드</button>
      <button data-tab="yt_analysis">유튜브 채널 분석</button>
      <button data-tab="gov">공공 입찰 (1억+)</button>
      <button id="btnAutoUpdate" class="btn-update" title="최신 뉴스·시청률·유튜브·입찰 즉시 수집 및 새로고침">🔄 지금 업데이트</button>
    </nav>
  </header>
  <div id="updateToast" class="update-toast"></div>

  <div class="layout">
    <main class="main-col">
      <div class="search-bar">
        <span style="opacity:.45;font-size:15px">⌕</span>
        <input id="searchInput" type="text" placeholder="통합 검색 — 드라마, AI, 서울랜드, 짠한형, 일루황, 살찐삼촌, PPL, KOCCA…">
        <button class="btn-clear" id="clearSearch">지우기</button>
      </div>

      <div class="eyebrow">
        <span class="eyebrow-tag">DAILY EXECUTIVE BRIEFING</span>
        <span class="eyebrow-date" id="dateLabel"></span>
        <span class="live-pill">실시간 자동 업데이트</span>
      </div>

      <!-- Top Signals -->
      <section class="signals-box" id="signalsSection">
        <div class="section-kicker">
          <span>📌 오늘의 핵심 시그널</span>
          <span style="font-size:11px;color:var(--ink-muted)">1분 컷 요약</span>
        </div>
        <ul class="daily-signals" id="signalsList"></ul>
      </section>

      <!-- Drama TV Ratings & OTT Rankings -->
      <section class="drama-metrics-box" id="dramaMetricsSection">
        <div class="dm-top">
          <h2>📺 드라마 시청률 &amp; OTT 순위</h2>
          <div class="dm-tabs" id="dmTabs">
            <button class="active" data-dm="tv">국내 TV 시청률</button>
            <button data-dm="ott_kr">국내 OTT (넷플·디즈니·티빙)</button>
            <button data-dm="ott_glb">전세계 OTT (글로벌 TOP)</button>
          </div>
        </div>
        <div id="dmContent"></div>
      </section>

      <!-- Yesterday Broadcast (Drama + Variety) & Buzz Notification (09:15 Auto Update) -->
      <section class="yest-box" id="yesterdayBroadcastSection">
        <div class="dm-top">
          <h2>🎬 전일 방송 드라마·예능 시청률 &amp; 화제성 노티</h2>
          <span id="yestMetaLabel" style="font-size:11.5px;font-weight:750;color:var(--teal);background:rgba(14,122,106,.1);padding:3px 9px;border-radius:99px"></span>
        </div>
        <div class="yest-split">
          <div>
            <div class="yest-col-title" style="border-bottom-color:var(--purple)">
              <span>전일 주요 드라마 시청률</span>
              <span style="font-size:10.5px;color:var(--ink-muted);font-weight:600">닐슨 본방송</span>
            </div>
            <div class="yest-list" id="yestDramaList"></div>
          </div>
          <div>
            <div class="yest-col-title" style="border-bottom-color:var(--amber)">
              <span>전일 주요 예능 시청률</span>
              <span style="font-size:10.5px;color:var(--ink-muted);font-weight:600">닐슨 본방송</span>
            </div>
            <div class="yest-list" id="yestVarietyList"></div>
          </div>
        </div>
        <div class="buzz-strip">
          <div class="buzz-head">
            <span>🔥 화제성 프로그램 별도 노티 (펀덱스 · 자체 최고 시청률 · 화제성 TOP)</span>
            <span style="font-size:10.5px;font-weight:600;color:var(--ink-muted)">09:15 자동 갱신</span>
          </div>
          <div class="buzz-items" id="buzzNotiList"></div>
        </div>
      </section>

      <!-- 1~4 Category Briefing -->
      <section id="briefingSection">
        <div class="sec-head">
          <h2>📰 오늘의 주요 브리핑 (4대 카테고리 요약)</h2>
          <small>1. 드라마 · 2. AI · 3. YOUTUBE · 4. 기타(문화·서울랜드 필수)</small>
        </div>
        <div class="cat-grid" id="catGrid"></div>
      </section>

      <!-- YouTube Channel Analysis (① Latest Upload Analysis + ② D+7 1-Week Tracking + ③ PPL/Commerce DB) -->
      <section id="ytAnalysisSection">
        <div class="sec-head">
          <h2>🎬 유튜브 채널 분석</h2>
          <small id="ytSubLabel">① 전일 업로드 단기 지표 (메가 35개 순환 · 타사 경쟁 · 급상승) &nbsp;|&nbsp; ② 1주일 후(D+7) 최종 성과 &nbsp;|&nbsp; ③ PPL·커머스 누적 DB</small>
        </div>

        <div class="sub-head">
          <span>1) 최신 업로드 채널 분석 (전일 업로드 단기 지표 · 조회수 · 구독자 · 특이점 · 게스트 · 광고)</span>
        </div>
        <div class="filter-bar" id="chFilterBar">
          <button class="pill active" data-ch="all">전체</button>
          <button class="pill" data-ch="메가">메가 채널 (35개 요일 순환 · 5개/일)</button>
          <button class="pill" data-ch="경쟁">타사 경쟁 채널 (vs 일루황·살찐삼촌·뭐먹사)</button>
          <button class="pill" data-ch="급상승">화제·급상승·역주행</button>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>구분 / 비교군</th>
                <th>채널 (구독자)</th>
                <th>최신 업로드 / 단기 조회수</th>
                <th>게스트</th>
                <th>신규 콘텐츠 특이점</th>
                <th>광고 (PPL·커머스)</th>
              </tr>
            </thead>
            <tbody id="chTableBody"></tbody>
          </table>
        </div>

        <div class="sub-head" style="margin-top:22px">
          <span>2) 📈 1주일 후(D+7) 최종 수치 지표 추적 요약</span>
          <small id="w1SummaryLabel" style="font-size:11px;color:var(--ink-muted);font-weight:600"></small>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>상태</th>
                <th>채널 (구분)</th>
                <th>추적 영상</th>
                <th>단기(D+1) 조회수</th>
                <th>1주일 후(D+7) 최종 / 예정일</th>
              </tr>
            </thead>
            <tbody id="w1TableBody"></tbody>
          </table>
        </div>

        <div class="sub-head" style="margin-top:22px">
          <span>3) 프로그램별 광고(PPL · 커머스) 누적 DB</span>
        </div>
        <div class="filter-bar" id="advFilterBar">
          <button class="pill active" data-adv="all">전체</button>
          <button class="pill" data-adv="PPL">PPL</button>
          <button class="pill" data-adv="커머스">커머스</button>
          <button class="pill" data-adv="메가">메가</button>
          <button class="pill" data-adv="경쟁">경쟁</button>
          <button class="pill-export" id="exportCsvBtn">↓ 누적 DB CSV 저장</button>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>프로그램 (채널)</th>
                <th>유형</th>
                <th>광고주 / 브랜드</th>
                <th>게스트 · 영상 바로가기</th>
                <th>누적</th>
                <th>최근 집행일</th>
              </tr>
            </thead>
            <tbody id="advTableBody"></tbody>
          </table>
        </div>
      </section>

      <!-- Gov Bids -->
      <section id="govSection">
        <div class="sec-head">
          <h2>🏛️ 공공 입찰 및 지원사업 동향 (1억 원 이상 우선)</h2>
          <small>나라장터 · KOCCA · 문체부 · NIPA · RAPA · SBA — 영상제작 · AI 영상 · PPL/협찬 · 드라마·콘텐츠 제작 포함</small>
        </div>
        <div class="filter-bar" id="govFilterBar">
          <button class="pill active" data-gov="all">전체</button>
          <button class="pill" data-gov="1억+">1억 원 이상</button>
          <button class="pill" data-gov="전략추천">전략 추천</button>
          <button class="pill" data-gov="영상콘텐츠">영상·AI·드라마·PPL</button>
          <a href="https://www.g2b.go.kr" target="_blank" rel="noopener" class="pill-export" style="text-decoration:none">나라장터 바로가기 ↗</a>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>상태/마감</th>
                <th>기관</th>
                <th>예산 규모</th>
                <th>공고명 (클릭 시 원문)</th>
                <th>키워드</th>
              </tr>
            </thead>
            <tbody id="govTableBody"></tbody>
          </table>
        </div>
      </section>
    </main>

    <!-- Right Rail -->
    <aside class="rail">
      <!-- Market Indicators -->
      <div class="rail-card">
        <div class="rail-title">
          <span>📈 경제 주요 지표</span>
          <span style="font-size:10.5px;color:var(--ink-muted)">주가 · 환율</span>
        </div>
        <div class="market-grid" id="marketGrid"></div>
      </div>

      <!-- Interactive Calendar -->
      <div class="rail-card">
        <div class="rail-title">
          <span>📅 브리핑 캘린더</span>
          <span style="font-size:10.5px;color:var(--ink-muted)">날짜 클릭 이동</span>
        </div>
        <div class="cal-head">
          <button id="calPrev" title="이전 달">‹</button>
          <span class="cal-month" id="calMonthLabel"></span>
          <button id="calNext" title="다음 달">›</button>
        </div>
        <div class="cal-grid" id="calGrid"></div>
      </div>

      <!-- Summary Stats -->
      <div class="rail-card">
        <div class="rail-title">
          <span>오늘의 브리핑 요약</span>
          <span style="color:var(--teal);font-size:10.5px">07:00 AUTO</span>
        </div>
        <div class="stat-grid" id="statGrid"></div>
      </div>
    </aside>
  </div>
</div>

<script>
let DATA = {safe_payload};
const DATES = {safe_dates};
const ARCHIVE_STORE = {safe_store};
const DATE_SET = new Set(DATES.map(d => d.date));

let activeTab = "all";
let dmTab = "tv";
let chFilter = "all";
let advFilter = "all";
let govFilter = "all";
let searchQuery = "";
let calYear = parseInt(DATA.date.slice(0, 4), 10);
let calMonth = parseInt(DATA.date.slice(5, 7), 10) - 1;

const CATEGORIES = [
  {{ key: "drama", title: "1. 드라마", dot: "var(--purple)" }},
  {{ key: "ai", title: "2. AI", dot: "var(--blue)" }},
  {{ key: "youtube", title: "3. YOUTUBE", dot: "var(--rose)" }},
  {{ key: "etc", title: "4. 기타 (문화 · 서울랜드 필수)", dot: "var(--amber)" }}
];

function esc(s) {{
  return String(s || "").replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;"}}[c]));
}}
function hl(text) {{
  const safe = esc(text);
  const q = searchQuery.trim();
  if (!q) return safe;
  const escaped = q.replace(/[.*+?^${{}}()|[\\]\\\\]/g, '\\\\$&');
  return safe.replace(new RegExp(`(${{escaped}})`, 'gi'), '<mark>$1</mark>');
}}

function renderSignals() {{
  document.getElementById("signalsList").innerHTML = (DATA.signals || []).map(s => `
    <li>
      <a href="${{esc(s.href)}}" class="sig-num" style="color:${{esc(s.color)}}">${{esc(s.badge)}}</a>
      <div>
        <strong><a href="${{esc(s.href)}}">${{esc(s.title)}}</a></strong>
        <p>${{esc(s.desc)}}</p>
      </div>
    </li>
  `).join("");
}}

function renderDramaMetrics() {{
  const box = document.getElementById("dmContent");
  const dm = DATA.dramaMetrics || {{}};
  if (dmTab === "tv") {{
    const rows = dm.tvRatings || [];
    box.innerHTML = rows.length ? `
      <div class="tv-rate-grid">
        ${{rows.map((r, i) => `
          <div class="tv-rate-row">
            <span class="tv-rank">${{i + 1}}</span>
            <span class="tv-ch">${{esc(r.channel)}}</span>
            <a class="tv-title" href="${{esc(r.url)}}" target="_blank" rel="noopener">${{hl(r.title)}}</a>
            <span class="tv-pct">${{esc(r.rating)}}</span>
          </div>
        `).join("")}}
      </div>
      <div style="margin-top:8px;font-size:11px;color:var(--ink-muted)">※ 닐슨코리아 주간 통합 기준 (MBC·SBS·KBS·tvN·JTBC·TV조선·ENA·MBN 월화·수목·금토·토일 전 작품 포함, 재방송 제외)</div>
    ` : `<div style="font-size:12px;color:var(--ink-muted)">시청률 데이터 집계 중입니다.</div>`;
  }} else if (dmTab === "ott_kr") {{
    const cols = dm.ottDomestic || [];
    box.innerHTML = `<div class="ott-grid">${{cols.map(c => `
      <div class="ott-col">
        <div class="ott-col-head" style="border-bottom-color:${{esc(c.color)}}">
          <span>${{esc(c.platform)}}</span><span style="font-size:10.5px;color:var(--ink-muted)">국내 TOP</span>
        </div>
        <ol class="ott-list">
          ${{(c.items || []).map(it => `
            <li>
              <span class="ott-rk">${{it.rank}}</span>
              <a class="ott-name" href="${{esc(it.url)}}" target="_blank" rel="noopener">${{hl(it.title)}}</a>
            </li>
          `).join("") || '<li style="color:var(--ink-muted)">데이터 없음</li>'}}
        </ol>
      </div>
    `).join("")}}</div>`;
  }} else {{
    const cols = dm.ottGlobal || [];
    box.innerHTML = `<div class="ott-grid two">${{cols.map(c => `
      <div class="ott-col">
        <div class="ott-col-head" style="border-bottom-color:${{esc(c.color)}}">
          <span>${{esc(c.platform)}}</span><span style="font-size:10.5px;color:var(--ink-muted)">GLOBAL</span>
        </div>
        <ol class="ott-list">
          ${{(c.items || []).map(it => `
            <li>
              <span class="ott-rk">${{it.rank}}</span>
              <div style="flex:1">
                <a class="ott-name" href="${{esc(it.url)}}" target="_blank" rel="noopener">${{hl(it.title)}}</a>
                <span class="ott-meta">${{esc(it.meta)}}</span>
              </div>
            </li>
          `).join("") || '<li style="color:var(--ink-muted)">데이터 없음</li>'}}
        </ol>
      </div>
    `).join("")}}</div>`;
  }}
}}

function renderBriefingCategories() {{
  const grid = document.getElementById("catGrid");
  const q = searchQuery.trim().toLowerCase();
  const visibleCats = ["drama","ai","youtube","etc"].includes(activeTab)
    ? CATEGORIES.filter(c => c.key === activeTab)
    : CATEGORIES;

  grid.classList.toggle("single", visibleCats.length === 1);

  grid.innerHTML = visibleCats.map(cat => {{
    const items = (DATA.articles || []).filter(a => {{
      if (a.group !== cat.key) return false;
      if (!q) return true;
      return (a.title + a.summary + a.source + a.cat).toLowerCase().includes(q);
    }});
    const body = items.length ? items.map(a => `
      <div class="brief-item ${{a.must_include ? 'must' : ''}}" id="article-${{a.id}}">
        <div class="brief-meta">
          ${{a.must_include ? '<span class="badge b-must">서울랜드 필수</span>' : ''}}
          <span>${{hl(a.source)}}</span>
          <span>· ${{esc(a.date)}}</span>
        </div>
        <a class="brief-title" href="${{esc(a.url)}}" target="_blank" rel="noopener">${{hl(a.title)}} ↗</a>
        <div class="brief-desc">${{hl(a.summary)}}</div>
      </div>
    `).join("") : `<div style="padding:14px 0;font-size:12px;color:var(--ink-muted)">해당 항목이 없습니다.</div>`;

    return `
      <div class="cat-panel">
        <div class="cat-panel-head" style="border-bottom-color:${{cat.dot}}">
          <h3><span class="cat-dot" style="background:${{cat.dot}}"></span>${{cat.title}}</h3>
          <small>${{items.length}}건</small>
        </div>
        ${{body}}
      </div>
    `;
  }}).join("");
}}

function renderChannels() {{
  const tbody = document.getElementById("chTableBody");
  const q = searchQuery.trim().toLowerCase();
  const filtered = (DATA.channels || []).filter(ch => {{
    const fOk = chFilter === "all" || ch.tier === chFilter;
    const text = (ch.channel + ch.video_title + ch.guest + ch.feature + ch.ad_brand + ch.ad_type).toLowerCase();
    return fOk && (!q || text.includes(q));
  }});

  const tierClass = t => t === "메가" ? "b-mega" : (t === "경쟁" ? "b-comp" : "b-rise");
  const adBadge = ch => {{
    if (!ch.ad_type || ch.ad_type === "없음") return `<span class="badge b-none">없음</span>`;
    const cls = ch.ad_type.includes("커머스") && !ch.ad_type.includes("PPL") ? "b-comm" : "b-ppl";
    return `<span class="badge ${{cls}}">${{esc(ch.ad_type)}}</span><div class="sub-muted">${{hl(ch.ad_brand || '')}}</div>`;
  }};

  tbody.innerHTML = filtered.map(ch => `
    <tr>
      <td>
        <span class="badge ${{tierClass(ch.tier)}}">${{esc(ch.tier)}}</span>
        <div class="sub-muted">${{esc(ch.tierLabel || '')}}</div>
      </td>
      <td>
        <a href="${{esc(ch.channel_url)}}" target="_blank" rel="noopener">${{hl(ch.channel)}}</a>
        <div class="sub-muted">${{esc(ch.subscribers)}}</div>
      </td>
      <td>
        <a href="${{esc(ch.video_url)}}" target="_blank" rel="noopener">${{hl(ch.video_title)}} ↗</a>
        <div class="sub-muted">${{esc(ch.views)}} · ${{esc(ch.published)}}</div>
      </td>
      <td style="font-weight:700;white-space:nowrap">${{hl(ch.guest)}}</td>
      <td style="color:var(--ink-sub)">${{hl(ch.feature)}}</td>
      <td>${{adBadge(ch)}}</td>
    </tr>
  `).join("") || `<tr><td colspan="6" style="color:var(--ink-muted)">조건에 맞는 채널이 없습니다.</td></tr>`;
}}

function renderWeek1Tracking() {{
  const w1 = DATA.week1Tracking || {{ completed: [], upcoming: [], totalTracked: 0 }};
  document.getElementById("w1SummaryLabel").textContent = `누적 추적 영상 ${{w1.totalTracked || 0}}편 · 7일 경과 시 최종 조회수 자동 비교`;
  const tbody = document.getElementById("w1TableBody");
  const rows = [];
  (w1.completed || []).forEach(it => {{
    rows.push(`
      <tr>
        <td><span class="badge b-rise">D+7 완료</span></td>
        <td><strong>${{esc(it.channel)}}</strong> <span class="badge b-none">${{esc(it.tier)}}</span></td>
        <td><a href="${{esc(it.video_url)}}" target="_blank" rel="noopener">${{esc(it.video_title)}} ↗</a></td>
        <td>${{esc(it.initial_text)}}<div class="sub-muted">${{esc(it.tracked_date)}}</div></td>
        <td><strong style="color:var(--teal)">${{esc(it.week1_text)}}</strong><div class="sub-muted">${{esc(it.delta_text)}}</div></td>
      </tr>
    `);
  }});
  (w1.upcoming || []).slice(0, 6).forEach(it => {{
    rows.push(`
      <tr>
        <td><span class="badge b-comm">${{esc(it.days_left)}} 추적중</span></td>
        <td><strong>${{esc(it.channel)}}</strong> <span class="badge b-none">${{esc(it.tier)}}</span></td>
        <td><a href="${{esc(it.video_url)}}" target="_blank" rel="noopener">${{esc(it.video_title)}} ↗</a></td>
        <td>${{esc(it.initial_text)}}<div class="sub-muted">${{esc(it.tracked_date)}} 등록</div></td>
        <td style="color:var(--ink-muted)">${{esc(it.due_date)}} 자동 재측정 예정</td>
      </tr>
    `);
  }});
  tbody.innerHTML = rows.join("") || `<tr><td colspan="5" style="color:var(--ink-muted)">추적 중인 영상이 아직 없습니다.</td></tr>`;
}}

function renderAdvertisers() {{
  const tbody = document.getElementById("advTableBody");
  const q = searchQuery.trim().toLowerCase();
  const filtered = (DATA.advertisers || []).filter(item => {{
    let fOk = true;
    if (advFilter === "PPL") fOk = (item.ad_type || "").includes("PPL");
    else if (advFilter === "커머스") fOk = (item.ad_type || "").includes("커머스");
    else if (advFilter !== "all") fOk = item.tier === advFilter;
    const text = (item.program + item.brand + item.industry + item.video + (item.guest || "")).toLowerCase();
    return fOk && (!q || text.includes(q));
  }});

  tbody.innerHTML = filtered.map(item => `
    <tr>
      <td>
        <strong>${{hl(item.program)}}</strong>
        <div class="sub-muted">${{esc(item.tier)}}</div>
      </td>
      <td><span class="badge ${{(item.ad_type||'').includes('커머스') ? 'b-comm' : 'b-ppl'}}">${{esc(item.ad_type || 'PPL')}}</span></td>
      <td>
        <strong>${{hl(item.brand)}}</strong>
        <div class="sub-muted">${{esc(item.industry || '')}}</div>
      </td>
      <td>
        <a href="${{esc(item.url)}}" target="_blank" rel="noopener">${{hl(item.video)}} ↗</a>
        <div class="sub-muted">게스트: ${{hl(item.guest || '-')}}</div>
      </td>
      <td><span class="count-pill">누적 ${{item.count}}회</span></td>
      <td style="white-space:nowrap;color:var(--ink-sub)">${{esc(item.date)}}</td>
    </tr>
  `).join("") || `<tr><td colspan="6" style="color:var(--ink-muted)">누적된 PPL·커머스 광고 내역이 없거나 검색 결과가 없습니다. 매일 자동 누적됩니다.</td></tr>`;
}}

function renderGov() {{
  const tbody = document.getElementById("govTableBody");
  const q = searchQuery.trim().toLowerCase();
  const filtered = (DATA.govBids || []).filter(item => {{
    let fOk = true;
    if (govFilter === "영상콘텐츠") {{
      const hay = (item.title + item.keywords).toLowerCase();
      fOk = ["영상","콘텐츠","드라마","유튜브","ppl","협찬","홍보","ai","방송","미디어"].some(k => hay.includes(k));
    }} else if (govFilter !== "all") {{
      fOk = item.tier === govFilter;
    }}
    const text = (item.agency + item.title + item.keywords + item.budget).toLowerCase();
    return fOk && (!q || text.includes(q));
  }});
  tbody.innerHTML = filtered.map(item => `
    <tr>
      <td><span class="dday">${{esc(item.dday)}}</span><div class="sub-muted">${{esc(item.deadline)}}</div></td>
      <td style="font-weight:700">${{hl(item.agency)}}</td>
      <td><span class="${{item.tier === '1억+' ? 'budget-big' : 'budget-pick'}}">${{esc(item.budget)}}</span></td>
      <td><a href="${{esc(item.url)}}" target="_blank" rel="noopener">${{hl(item.title)}} ↗</a></td>
      <td style="font-size:11.5px;color:var(--ink-sub)">${{hl(item.keywords)}}</td>
    </tr>
  `).join("") || `<tr><td colspan="5" style="color:var(--ink-muted)">해당 조건의 공고가 없습니다.</td></tr>`;
}}

function renderMarket() {{
  const mkt = DATA.market || [];
  document.getElementById("marketGrid").innerHTML = mkt.length ? mkt.map(m => `
    <div class="mkt-item">
      <div class="mkt-name">${{esc(m.name)}}</div>
      <div class="mkt-val">${{esc(m.value)}}</div>
      <div class="mkt-chg ${{esc(m.dir)}}">${{m.dir === 'up' ? '▲' : (m.dir === 'down' ? '▼' : '–')}} ${{esc(m.change)}}</div>
    </div>
  `).join("") : `<div style="grid-column:1/-1;font-size:12px;color:var(--ink-muted)">시장 지표 수집 대기 중</div>`;
}}

function renderCalendar() {{
  document.getElementById("calMonthLabel").textContent = `${{calYear}}년 ${{calMonth + 1}}월`;
  const grid = document.getElementById("calGrid");
  const dows = ["일","월","화","수","목","금","토"];
  let html = dows.map((d, idx) => `<div class="cal-dow ${{idx===0?'sun':(idx===6?'sat':'')}}">${{d}}</div>`).join("");

  const firstDow = new Date(calYear, calMonth, 1).getDay();
  const daysInMonth = new Date(calYear, calMonth + 1, 0).getDate();
  for (let i = 0; i < firstDow; i++) html += `<div></div>`;
  for (let day = 1; day <= daysInMonth; day++) {{
    const iso = `${{calYear}}-${{String(calMonth + 1).padStart(2, '0')}}-${{String(day).padStart(2, '0')}}`;
    const hasData = DATE_SET.has(iso) || iso === DATA.date;
    const isSel = iso === DATA.date;
    html += `<button class="cal-day ${{hasData ? 'has-data' : ''}} ${{isSel ? 'selected' : ''}}" ${{hasData ? `data-date="${{iso}}"` : 'disabled'}}>${{day}}</button>`;
  }}
  grid.innerHTML = html;
}}

function renderStats() {{
  document.getElementById("dateLabel").textContent = DATA.dateLabel || DATA.date;
  document.getElementById("statGrid").innerHTML = `
    <div class="stat-item"><b>${{(DATA.articles || []).length}}건</b><span>4대 카테고리 브리핑</span></div>
    <div class="stat-item"><b>${{(DATA.channels || []).length}}개</b><span>유튜브 분석 채널</span></div>
    <div class="stat-item"><b>${{(DATA.advertisers || []).length}}건</b><span>누적 PPL·커머스 DB</span></div>
    <div class="stat-item"><b>${{(DATA.govBids || []).length}}건</b><span>공공 입찰·지원공고</span></div>
  `;
}}

function renderYesterdayBroadcast() {{
  const yb = (DATA.dramaMetrics || {{}}).yesterdayBroadcast || {{}};
  document.getElementById("yestMetaLabel").textContent =
    `${{yb.broadcastLabel || '전일 방송분'}} · ${{yb.updatedAt || '09:15'}} 기준`;

  const rowHtml = (list, chBg, chColor) => (list || []).length ? list.map((r, i) => `
    <div class="tv-rate-row">
      <span class="tv-rank">${{i + 1}}</span>
      <span class="tv-ch" style="background:${{chBg}};color:${{chColor}}">${{esc(r.channel)}}</span>
      <a class="tv-title" href="${{esc(r.url)}}" target="_blank" rel="noopener">${{hl(r.title)}}</a>
      <span class="tv-pct">${{esc(r.rating)}}</span>
    </div>
  `).join("") : `<div style="font-size:12px;color:var(--ink-muted);padding:8px 0">전일 집계된 본방송 데이터가 없습니다.</div>`;

  document.getElementById("yestDramaList").innerHTML = rowHtml(yb.dramas, "rgba(106,56,194,.11)", "var(--purple)");
  document.getElementById("yestVarietyList").innerHTML = rowHtml(yb.varieties, "rgba(193,89,10,.12)", "var(--amber)");

  const notis = yb.buzzNotis || [];
  document.getElementById("buzzNotiList").innerHTML = notis.length ? notis.map(n => `
    <div class="buzz-row">
      <span class="buzz-tag">${{esc(n.tag)}}</span>
      <a href="${{esc(n.url)}}" target="_blank" rel="noopener">${{hl(n.title)}} ↗</a>
      <span class="buzz-src">${{esc(n.source)}}</span>
    </div>
  `).join("") : `<div style="font-size:12px;color:var(--ink-muted)">현재 감지된 화제성 노티가 없습니다.</div>`;
}}

function updateVisibility() {{
  const isBriefTab = ["all","drama","ai","youtube","etc"].includes(activeTab);
  document.getElementById("signalsSection").classList.toggle("hidden", activeTab !== "all" || !!searchQuery.trim());
  document.getElementById("dramaMetricsSection").classList.toggle("hidden", !(activeTab === "all" || activeTab === "drama"));
  document.getElementById("yesterdayBroadcastSection").classList.toggle("hidden", !(activeTab === "all" || activeTab === "drama"));
  document.getElementById("briefingSection").classList.toggle("hidden", !isBriefTab);
  document.getElementById("ytAnalysisSection").classList.toggle("hidden", !(activeTab === "all" || activeTab === "yt_analysis"));
  document.getElementById("govSection").classList.toggle("hidden", !(activeTab === "all" || activeTab === "gov"));
}}

function renderAll() {{
  updateVisibility();
  renderSignals();
  renderDramaMetrics();
  renderYesterdayBroadcast();
  renderBriefingCategories();
  renderChannels();
  renderWeek1Tracking();
  renderAdvertisers();
  renderGov();
  renderMarket();
  renderCalendar();
  renderStats();
}}

// Events
document.getElementById("mainTabs").addEventListener("click", e => {{
  if (e.target.tagName !== "BUTTON" || !e.target.dataset.tab) return;
  document.querySelectorAll("#mainTabs button[data-tab]").forEach(b => b.classList.remove("active"));
  e.target.classList.add("active");
  activeTab = e.target.dataset.tab;
  renderAll();
}});

// 대시보드 내부 '지금 업데이트' 버튼 (대표님 PC 로컬 서버 연동 + 모바일/웹 최신 JSON 즉시 리로드)
(function initAutoUpdateButton() {{
  const btn = document.getElementById("btnAutoUpdate");
  const toast = document.getElementById("updateToast");
  if (!btn || !toast) return;
  const showToast = (msg, autoHideMs = 0) => {{
    toast.textContent = msg;
    toast.classList.add("show");
    if (autoHideMs > 0) setTimeout(() => toast.classList.remove("show"), autoHideMs);
  }};

  btn.addEventListener("click", async () => {{
    if (btn.disabled) return;
    btn.disabled = true;
    btn.textContent = "⏳ 업데이트 중…";
    showToast("🔄 최신 인텔리전스(뉴스·시청률·유튜브·입찰) 수집 중입니다… (약 40초 소요)");

    try {{
      const res = await fetch("http://127.0.0.1:8765/api/update", {{ method: "POST" }});
      if (!res.ok) throw new Error("local updater unavailable");

      // 완료까지 폴링
      const poll = setInterval(async () => {{
        try {{
          const sr = await fetch("http://127.0.0.1:8765/api/status");
          const st = await sr.json();
          if (!st.running) {{
            clearInterval(poll);
            if (st.status === "done") {{
              showToast("✅ 업데이트 완료! 최신 화면을 불러옵니다…");
              setTimeout(() => location.reload(), 900);
            }} else {{
              btn.disabled = false;
              btn.textContent = "🔄 지금 업데이트";
              showToast("⚠️ " + (st.message || "업데이트 중 오류가 발생했습니다."), 5000);
            }}
          }}
        }} catch (_) {{
          clearInterval(poll);
          btn.disabled = false;
          btn.textContent = "🔄 지금 업데이트";
        }}
      }}, 2000);
    }} catch (_) {{
      // 모바일/외부 웹 접속 시: GitHub Pages에서 최신 날짜 JSON 캐시 무시하고 즉시 재로딩
      try {{
        const dr = await fetch(`data/dates.json?t=${{Date.now()}}`);
        if (dr.ok) {{
          const list = await dr.json();
          if (list.length) {{
            const latest = list[0].date;
            const jr = await fetch(`data/${{latest}}.json?t=${{Date.now()}}`);
            if (jr.ok) {{
              DATA = await jr.json();
              ARCHIVE_STORE[latest] = DATA;
              renderAll();
              showToast(`✅ 최신 배포 데이터(${{latest}})로 새로고침 완료!`, 3500);
              btn.disabled = false;
              btn.textContent = "🔄 지금 업데이트";
              return;
            }}
          }}
        }}
      }} catch (_) {{}}
      location.reload();
    }}
  }});
}})();
document.getElementById("dmTabs").addEventListener("click", e => {{
  if (!e.target.dataset.dm) return;
  document.querySelectorAll("#dmTabs button").forEach(b => b.classList.remove("active"));
  e.target.classList.add("active");
  dmTab = e.target.dataset.dm;
  renderDramaMetrics();
}});
document.getElementById("chFilterBar").addEventListener("click", e => {{
  if (!e.target.dataset.ch) return;
  document.querySelectorAll("#chFilterBar .pill").forEach(b => b.classList.remove("active"));
  e.target.classList.add("active");
  chFilter = e.target.dataset.ch;
  renderChannels();
}});
document.getElementById("advFilterBar").addEventListener("click", e => {{
  if (!e.target.dataset.adv) return;
  document.querySelectorAll("#advFilterBar .pill").forEach(b => b.classList.remove("active"));
  e.target.classList.add("active");
  advFilter = e.target.dataset.adv;
  renderAdvertisers();
}});
document.getElementById("govFilterBar").addEventListener("click", e => {{
  if (!e.target.dataset.gov) return;
  document.querySelectorAll("#govFilterBar .pill").forEach(b => b.classList.remove("active"));
  e.target.classList.add("active");
  govFilter = e.target.dataset.gov;
  renderGov();
}});
document.getElementById("searchInput").addEventListener("input", e => {{
  searchQuery = e.target.value;
  document.getElementById("clearSearch").style.display = searchQuery ? "inline-block" : "none";
  renderAll();
}});
document.getElementById("clearSearch").addEventListener("click", () => {{
  document.getElementById("searchInput").value = "";
  searchQuery = "";
  document.getElementById("clearSearch").style.display = "none";
  renderAll();
}});
document.getElementById("calPrev").addEventListener("click", () => {{
  calMonth--; if (calMonth < 0) {{ calMonth = 11; calYear--; }} renderCalendar();
}});
document.getElementById("calNext").addEventListener("click", () => {{
  calMonth++; if (calMonth > 11) {{ calMonth = 0; calYear++; }} renderCalendar();
}});
async function loadDateData(targetDate) {{
  if (ARCHIVE_STORE[targetDate]) {{
    DATA = ARCHIVE_STORE[targetDate];
    try {{ history.replaceState(null, "", `?date=${{targetDate}}`); }} catch (_) {{}}
    calYear = parseInt(targetDate.slice(0, 4), 10);
    calMonth = parseInt(targetDate.slice(5, 7), 10) - 1;
    renderAll();
    window.scrollTo({{ top: 0, behavior: "smooth" }});
    return;
  }}
  try {{
    const r = await fetch(`data/${{targetDate}}.json`);
    if (r.ok) {{
      DATA = await r.json();
      ARCHIVE_STORE[targetDate] = DATA;
      try {{ history.replaceState(null, "", `?date=${{targetDate}}`); }} catch (_) {{}}
      renderAll();
      window.scrollTo({{ top: 0, behavior: "smooth" }});
    }}
  }} catch (_) {{}}
}}

document.getElementById("calGrid").addEventListener("click", async e => {{
  const btn = e.target.closest("button[data-date]");
  if (!btn) return;
  await loadDateData(btn.dataset.date);
}});
document.getElementById("exportCsvBtn").addEventListener("click", () => {{
  const header = "프로그램,구분,광고유형,광고주,업종,게스트,누적집행,최근집행일,영상제목,URL\\n";
  const rows = (DATA.advertisers || []).map(a =>
    `"${{a.program}}","${{a.tier}}","${{a.ad_type}}","${{a.brand}}","${{a.industry}}","${{a.guest||''}}",${{a.count}},"${{a.date}}","${{a.video}}","${{a.url}}"`
  ).join("\\n");
  const blob = new Blob(["\\uFEFF" + header + rows], {{ type: "text/csv;charset=utf-8;" }});
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `youtube_ppl_commerce_db_${{DATA.date}}.csv`;
  link.click();
}});

// 임원 전용 비밀번호 잠금 (웹 접속 시 0719 요구, 대표님 PC 로컬 file://은 자동 통과)
(function initLock() {{
  const isWeb = location.protocol === "http:" || location.protocol === "https:";
  const unlocked = sessionStorage.getItem("exec_briefing_unlocked") === "1";
  if (!isWeb || unlocked) return;
  const overlay = document.getElementById("lockOverlay");
  const input = document.getElementById("lockInput");
  const err = document.getElementById("lockErr");
  overlay.classList.remove("hidden");
  setTimeout(() => input.focus(), 100);
  document.getElementById("lockForm").addEventListener("submit", e => {{
    e.preventDefault();
    if (input.value.trim() === "0719") {{
      sessionStorage.setItem("exec_briefing_unlocked", "1");
      overlay.classList.add("hidden");
    }} else {{
      err.textContent = "비밀번호가 올바르지 않습니다.";
      input.value = "";
      input.focus();
    }}
  }});
}})();

(async function init() {{
  const qDate = new URLSearchParams(location.search).get("date");
  if (qDate && qDate !== DATA.date) {{
    await loadDateData(qDate);
    return;
  }}
  renderAll();
}})();
</script>
</body>
</html>
"""
