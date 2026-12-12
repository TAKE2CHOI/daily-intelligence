"""실시간 경제 주요 지표 수집기 (KOSPI, KOSDAQ, S&P500, NASDAQ, USD/KRW, JPY/KRW)"""
from __future__ import annotations

from typing import Any
import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    )
}

YAHOO_SYMBOLS = [
    {"symbol": "^KS11", "name": "KOSPI", "unit": "", "decimals": 2},
    {"symbol": "^KQ11", "name": "KOSDAQ", "unit": "", "decimals": 2},
    {"symbol": "^GSPC", "name": "S&P 500", "unit": "", "decimals": 2},
    {"symbol": "^IXIC", "name": "NASDAQ", "unit": "", "decimals": 2},
    {"symbol": "KRW=X", "name": "원/달러", "unit": "원", "decimals": 1},
    {"symbol": "JPYKRW=X", "name": "원/100엔", "unit": "원", "decimals": 1, "mult": 100},
]


def _fetch_yahoo_chart(sym: str) -> tuple[float, float] | None:
    """Yahoo Finance v8 chart API (무인증 공개 엔드포인트)"""
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=5d&interval=1d"
        r = requests.get(url, headers=HEADERS, timeout=8)
        r.raise_for_status()
        result = r.json().get("chart", {}).get("result", [])
        if not result:
            return None
        meta = result[0].get("meta", {})
        price = meta.get("regularMarketPrice")
        prev = meta.get("chartPreviousClose") or meta.get("previousClose")
        closes = [c for c in result[0].get("indicators", {}).get("quote", [{}])[0].get("close", []) if c is not None]
        if price is None and closes:
            price = closes[-1]
        if prev is None and len(closes) >= 2:
            prev = closes[-2]
        if price is None:
            return None
        pct = ((price - prev) / prev * 100.0) if (prev and prev != 0) else 0.0
        return float(price), float(pct)
    except Exception:
        return None


def collect_market_indicators() -> list[dict[str, Any]]:
    """주요 주가지수 및 환율 지표 수집"""
    indicators: list[dict[str, Any]] = []
    for cfg in YAHOO_SYMBOLS:
        res = _fetch_yahoo_chart(cfg["symbol"])
        if not res:
            continue
        price, pct = res
        mult = cfg.get("mult", 1)
        val = price * mult
        dec = cfg.get("decimals", 2)
        val_str = f"{val:,.{dec}f}{cfg.get('unit', '')}"
        sign = "+" if pct > 0 else ""
        direction = "up" if pct > 0.005 else ("down" if pct < -0.005 else "flat")
        indicators.append({
            "name": cfg["name"],
            "value": val_str,
            "change": f"{sign}{pct:.2f}%",
            "dir": direction,
        })
    return indicators
