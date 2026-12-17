"""대표님 전용 데일리 인텔리전스 대시보드 메인 실행 스크립트 (v2)"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime

from dotenv import load_dotenv

from config import ARCHIVE_DIR, BASE_DIR
from collectors.drama_collector import collect_drama_ratings_and_ott
from collectors.gov_collector import collect_gov_bids
from collectors.market_collector import collect_market_indicators
from collectors.news_collector import collect_news
from collectors.youtube_collector import collect_youtube_channels
from processors.advertiser_db import update_advertiser_db
from processors.youtube_tracker import update_and_check_week1_tracking
from processors.summarizer import (
    build_top_signals,
    enrich_youtube_channels,
    summarize_news_compact,
)
from builder.html_builder import build_dashboard
from notifiers.kakao_sender import send_kakao_briefing
from notifiers.telegram_sender import send_telegram_briefing

if sys.stdout is None:
    log_dir = BASE_DIR / "data" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = open(log_dir / "daily_run.log", "a", encoding="utf-8")
    sys.stdout = log_file
    sys.stderr = log_file
elif hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def _auto_git_push(today_iso: str) -> None:
    """GitHub 원격 저장소(origin)가 연결되어 있으면 docs/ 변경분을 자동 푸시해 웹 대시보드 최신화"""
    try:
        chk = subprocess.run(["git", "remote", "get-url", "origin"], cwd=BASE_DIR, capture_output=True, text=True)
        if chk.returncode != 0 or not chk.stdout.strip():
            return
        subprocess.run(["git", "add", "docs/"], cwd=BASE_DIR, check=False, capture_output=True)
        diff = subprocess.run(["git", "diff", "--staged", "--quiet"], cwd=BASE_DIR)
        if diff.returncode != 0:
            subprocess.run(["git", "commit", "-m", f"update: daily briefing {today_iso}"], cwd=BASE_DIR, check=False, capture_output=True)
        subprocess.run(["git", "pull", "--rebase", "-X", "theirs", "origin", "main"], cwd=BASE_DIR, check=False, capture_output=True)
        subprocess.run(["git", "fetch", "origin", "main"], cwd=BASE_DIR, check=False, capture_output=True)
        res = subprocess.run(["git", "push", "origin", "main"], cwd=BASE_DIR, capture_output=True, text=True)
        if res.returncode == 0:
            print("[git] GitHub Pages 자동 배포 완료!")
        else:
            res2 = subprocess.run(["git", "push", "--force-with-lease", "origin", "main"], cwd=BASE_DIR, capture_output=True, text=True)
            if res2.returncode == 0:
                print("[git] GitHub Pages 동기화 배포 완료!")
            else:
                print(f"[git] 푸시 스킵: {res2.stderr.strip()[:120]}")
    except Exception as exc:
        print(f"[git] 자동 배포 건너뜀: {exc}")


def run_ratings_only_update(today_iso: str) -> bool:
    """오전 9시 이후 시청률 발표 시 전일 드라마·예능 시청률 & 화제성 노티만 빠르게 갱신"""
    archive_file = ARCHIVE_DIR / f"{today_iso}.json"
    if not archive_file.exists():
        print("[ratings-only] 오늘 아카이브가 없어 전체 파이프라인을 실행합니다.")
        return False

    print(f"=== [{today_iso}] 09:15 시청률·화제성 단독 업데이트 시작 ===")
    data = json.loads(archive_file.read_text(encoding="utf-8"))
    drama_metrics = collect_drama_ratings_and_ott()
    yb = drama_metrics.get("yesterdayBroadcast", {})
    print(
        f"      -> 전일 드라마 {len(yb.get('dramas', []))}건, 예능 {len(yb.get('varieties', []))}건, "
        f"화제성 노티 {len(yb.get('buzzNotis', []))}건 갱신 완료"
    )
    out_html = build_dashboard(
        date_iso=today_iso,
        articles=data.get("articles", []),
        channels=data.get("channels", []),
        week1_tracking=data.get("week1Tracking", {}),
        advertisers=data.get("advertisers", []),
        gov_bids=data.get("govBids", []),
        market=data.get("market", []),
        drama_metrics=drama_metrics,
        signals=data.get("signals", []),
        added_ads_today=int(data.get("addedAdsToday", 0)),
    )
    print(f"      -> 대시보드 즉시 반영 완료: {out_html}")
    _auto_git_push(today_iso)
    return True


def run_send_only(today_iso: str) -> bool:
    """매일 오전 10:00 완성된 브리핑(07:00 수집 + 09:15 시청률 반영본) 요약 모바일 발송"""
    archive_file = ARCHIVE_DIR / f"{today_iso}.json"
    if not archive_file.exists():
        print("[send-only] 오늘 아카이브가 없어 전체 파이프라인을 먼저 실행합니다.")
        return False
    print(f"=== [{today_iso}] 10:00 모바일 요약본(카카오톡·텔레그램) 발송 시작 ===")
    data = json.loads(archive_file.read_text(encoding="utf-8"))
    public_url = os.getenv("DASHBOARD_PUBLIC_URL", "")
    send_kakao_briefing(
        today_iso,
        data.get("signals", []),
        data.get("govBids", []),
        public_url,
        market=data.get("market", []),
        drama_metrics=data.get("dramaMetrics", {}),
    )
    send_telegram_briefing(
        today_iso,
        data.get("signals", []),
        data.get("govBids", []),
        len(data.get("advertisers", [])),
        public_url,
    )
    return True


def main() -> None:
    load_dotenv(BASE_DIR / ".env")
    today_iso = datetime.now().strftime("%Y-%m-%d")

    if "--ratings-only" in sys.argv:
        if run_ratings_only_update(today_iso):
            return
    if "--send-only" in sys.argv:
        if run_send_only(today_iso):
            return

    print(f"=== [{today_iso}] 데일리 인텔리전스 파이프라인 v2 시작 ===")

    # 1. 경제 주요 지표 (KOSPI, KOSDAQ, S&P500, NASDAQ, 원/달러, 원/100엔)
    print("[1/7] 경제 주요 지표(주가·환율) 수집 중...")
    market = collect_market_indicators()
    print(f"      -> 경제 지표 {len(market)}종 수집 완료")

    # 2. 드라마 TV 시청률 & OTT 순위 (국내·전세계)
    print("[2/7] 드라마 시청률(MBC·SBS·KBS·tvN·JTBC·TV조선·ENA) 및 OTT 순위(국내·글로벌) 수집 중...")
    drama_metrics = collect_drama_ratings_and_ott()
    print(f"      -> TV 시청률 {len(drama_metrics.get('tvRatings', []))}건, 국내 OTT 3사, 글로벌 OTT 2개 차트 수집 완료")

    # 2. 4대 카테고리 브리핑 뉴스 (드라마 / AI / YOUTUBE / 기타+서울랜드 필수)
    print("[2/6] 4대 카테고리 브리핑(드라마·AI·YOUTUBE·기타/서울랜드) 수집 중...")
    raw_news = collect_news()
    print(f"      -> 뉴스 {len(raw_news)}건 수집 완료")

    # 3. 유튜브 채널 분석 (메가 요일별 5개 + 경쟁 일루황/살찐삼촌/뭐먹사 + 급상승)
    print("[3/6] 유튜브 주요 채널 분석(메가 5·경쟁·급상승) 수집 중...")
    raw_channels, detected_ads = collect_youtube_channels()
    print(f"      -> 유튜브 채널 {len(raw_channels)}개 수집, 1차 광고 감지 {len(detected_ads)}건")

    # 4. 공공 입찰 & 지원사업 수집 (1억+ 우선)
    print("[4/6] 공공 입찰·지원사업(KOCCA·문체부·NIPA·나라장터) 수집 중...")
    gov_bids = collect_gov_bids()
    print(f"      -> 공공 입찰/지원사업 {len(gov_bids)}건 수집")

    # 5. Claude AI 컴팩트 요약 & 유튜브 채널 특이점/게스트/PPL·커머스 정밀 분석
    print("[5/6] AI 요약 및 유튜브 채널·광고 분석 중...")
    articles = summarize_news_compact(raw_news)
    channels = enrich_youtube_channels(raw_channels)

    # AI가 추가로 판별한 PPL/커머스 내역까지 프로그램별 누적 DB에 반영
    today_dot = datetime.now().strftime("%Y.%m.%d")
    ai_ads = []
    for ch in channels:
        if ch.get("ad_type") and ch["ad_type"] != "없음":
            ai_ads.append({
                "program": ch["channel"],
                "channel_url": ch["channel_url"],
                "tier": ch["tier"],
                "ad_type": ch["ad_type"],
                "brand": ch.get("ad_brand") or "유료광고/커머스 (영상 확인)",
                "industry": ch.get("ad_industry", "브랜드/소비재"),
                "guest": ch.get("guest", "-"),
                "date": today_dot,
                "video": ch["video_title"],
                "url": ch["video_url"],
                "video_id": ch["video_id"],
            })
    advertisers, added_ads_today = update_advertiser_db(ai_ads or detected_ads)
    print(f"      -> 프로그램별 PPL·커머스 누적 DB: 총 {len(advertisers)}건 (오늘 신규 +{added_ads_today}건)")

    # 1주일 후(D+7) 최종 성과 추적 DB 업데이트 및 7일 경과 영상 자동 재측정
    week1_tracking = update_and_check_week1_tracking(today_iso, channels)
    print(f"      -> 유튜브 D+7 추적 DB: 누적 {week1_tracking['totalTracked']}편 (7일 완료 {len(week1_tracking['completed'])}편)")

    signals = build_top_signals(articles, channels, gov_bids, advertisers)

    # 6. 대시보드 HTML 빌드
    print("[6/6] 정적 웹 대시보드(docs/index.html) 빌드 중...")
    out_html = build_dashboard(
        date_iso=today_iso,
        articles=articles,
        channels=channels,
        week1_tracking=week1_tracking,
        advertisers=advertisers,
        gov_bids=gov_bids,
        market=market,
        drama_metrics=drama_metrics,
        signals=signals,
        added_ads_today=added_ads_today,
    )
    print(f"      -> 대시보드 생성 완료: {out_html}")
    _auto_git_push(today_iso)

    # 7. 카카오톡 & 텔레그램 발송 (--no-send 옵션이 없을 때만 실행; 10:00 전용 스케줄러가 요약본 발송)
    if "--no-send" not in sys.argv:
        public_url = os.getenv("DASHBOARD_PUBLIC_URL", str(out_html))
        send_kakao_briefing(
            today_iso,
            signals,
            gov_bids,
            public_url,
            market=market,
            drama_metrics=drama_metrics,
        )
        send_telegram_briefing(today_iso, signals, gov_bids, len(advertisers), public_url)

    print("=== 파이프라인 v2 완료! ===")


if __name__ == "__main__":
    main()
