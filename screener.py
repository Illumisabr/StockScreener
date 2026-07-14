"""Core screening logic: find stocks whose pre-market price is at (or near)
a reference level from recent trading.

Screen modes (the reference the pre-market price is compared against):
  - prev_low   : yesterday's low (the last completed regular session)
  - prev_high  : yesterday's high
  - prev_close : yesterday's close (gap up/down screen)
  - week52_low : the 52-week low

Uses yfinance for data. A stock "matches" when the pre-market price is within
`tolerance_pct` percent of the reference level. Daily OHLC history is cached
server-side (it doesn't change during a session), so refreshes only re-fetch
the live quote data.
"""

from __future__ import annotations

import datetime
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, asdict

MODES = {
    "prev_low": "yesterday's low",
    "prev_high": "yesterday's high",
    "prev_close": "yesterday's close",
    "week52_low": "52-week low",
}

HISTORY_CACHE_TTL = 600  # seconds; daily bars don't change intraday
_history_cache: dict[str, tuple[float, object]] = {}
_cache_lock = threading.Lock()


@dataclass
class ScreenResult:
    ticker: str
    name: str
    prev_low: float
    prev_high: float
    prev_close: float
    week52_low: float
    premarket_price: float
    ref_price: float          # the level selected by the screen mode
    distance_pct: float       # % of premarket price above (+) / below (-) ref
    change_from_close_pct: float
    avg_volume: int           # average daily volume (10-day)
    match: bool
    history: list | None = None  # last ~7 trading days of closes: [{date, close}]
    error: str | None = None

    def to_dict(self):
        return asdict(self)


DEFAULT_TICKERS = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "AMD",
    "NFLX", "INTC", "BA", "JPM", "V", "DIS", "PYPL", "UBER", "SHOP",
    "COIN", "PLTR", "SOFI", "F", "GM", "T", "XOM", "CVX",
]

# Static universe presets. Approximate memberships — index compositions drift
# a few names per year; edit freely.
PRESETS = {
    "popular": {"label": "Popular", "tickers": DEFAULT_TICKERS},
    "sp100": {"label": "S&P 100", "tickers": [
        "AAPL", "ABBV", "ABT", "ACN", "ADBE", "AIG", "AMD", "AMGN", "AMT", "AMZN",
        "AVGO", "AXP", "BA", "BAC", "BK", "BKNG", "BLK", "BMY", "BRK-B", "C",
        "CAT", "CHTR", "CL", "CMCSA", "COF", "COP", "COST", "CRM", "CSCO", "CVS",
        "CVX", "DE", "DHR", "DIS", "DUK", "EMR", "FDX", "GD", "GE", "GILD",
        "GM", "GOOG", "GOOGL", "GS", "HD", "HON", "IBM", "INTC", "INTU", "ISRG",
        "JNJ", "JPM", "KO", "LIN", "LLY", "LMT", "LOW", "MA", "MCD", "MDLZ",
        "MDT", "MET", "META", "MMM", "MO", "MRK", "MS", "MSFT", "NEE", "NFLX",
        "NKE", "NVDA", "ORCL", "PEP", "PFE", "PG", "PLTR", "PM", "PYPL", "QCOM",
        "RTX", "SBUX", "SCHW", "SO", "SPG", "T", "TGT", "TMO", "TMUS", "TSLA",
        "TXN", "UNH", "UNP", "UPS", "USB", "V", "VZ", "WFC", "WMT", "XOM",
    ]},
    "ndx100": {"label": "Nasdaq 100", "tickers": [
        "AAPL", "ABNB", "ADBE", "ADI", "ADP", "ADSK", "AEP", "AMAT", "AMD", "AMGN",
        "AMZN", "ANSS", "APP", "ARM", "ASML", "AVGO", "AXON", "AZN", "BIIB", "BKNG",
        "BKR", "CCEP", "CDNS", "CDW", "CEG", "CHTR", "CMCSA", "COST", "CPRT", "CRWD",
        "CSCO", "CSGP", "CSX", "CTAS", "CTSH", "DASH", "DDOG", "DXCM", "EA", "EXC",
        "FANG", "FAST", "FTNT", "GEHC", "GFS", "GILD", "GOOG", "GOOGL", "HON", "IDXX",
        "INTC", "INTU", "ISRG", "KDP", "KHC", "KLAC", "LIN", "LRCX", "LULU", "MAR",
        "MCHP", "MDLZ", "MELI", "META", "MNST", "MRVL", "MSFT", "MSTR", "MU", "NFLX",
        "NVDA", "NXPI", "ODFL", "ON", "ORLY", "PANW", "PAYX", "PCAR", "PDD", "PEP",
        "PLTR", "PYPL", "QCOM", "REGN", "ROP", "ROST", "SBUX", "SHOP", "SNPS", "TEAM",
        "TMUS", "TSLA", "TTD", "TTWO", "TXN", "VRSK", "VRTX", "WBD", "WDAY", "XEL",
    ]},
    "momentum": {"label": "High-beta movers", "tickers": [
        "TSLA", "NVDA", "AMD", "COIN", "PLTR", "MARA", "RIOT", "MSTR", "SOFI", "HOOD",
        "AFRM", "UPST", "RIVN", "LCID", "NIO", "SMCI", "ARM", "CVNA", "DKNG", "RBLX",
        "SNAP", "SQ", "SHOP", "ROKU", "NET", "CRWD", "DDOG", "SNOW", "U", "IONQ",
    ]},
}


def _get_daily_history(t, ticker: str):
    """10-day daily bars with a short TTL cache (daily OHLC is static intraday)."""
    now = time.time()
    with _cache_lock:
        hit = _history_cache.get(ticker)
        if hit and now - hit[0] < HISTORY_CACHE_TTL:
            return hit[1]
    hist = t.history(period="10d", interval="1d")
    if not hist.empty:
        with _cache_lock:
            _history_cache[ticker] = (now, hist)
    return hist


def _fetch_one(ticker: str, tolerance_pct: float, mode: str) -> ScreenResult:
    import yfinance as yf

    t = yf.Ticker(ticker)

    # Last two completed daily bars: [-1] may be today (partial) once the
    # session opens; before the open it is yesterday. Use the most recent
    # fully completed session as "yesterday".
    hist = _get_daily_history(t, ticker)
    if hist.empty:
        raise ValueError("no daily history returned")

    info = t.info or {}
    market_state = info.get("marketState", "")

    # If the market is open (REGULAR/POST), the last bar is today's; the
    # previous completed session is the bar before it. In PRE market the last
    # bar is still yesterday's.
    if market_state in ("REGULAR", "POST", "POSTPOST", "CLOSED") and len(hist) >= 2 \
            and hist.index[-1].date() == datetime.datetime.now(hist.index.tz).date():
        prev_bar = hist.iloc[-2]
    else:
        prev_bar = hist.iloc[-1]

    prev_low = float(prev_bar["Low"])
    prev_high = float(prev_bar["High"])
    prev_close = float(prev_bar["Close"])
    week52_low = float(info.get("fiftyTwoWeekLow") or 0.0)
    avg_volume = int(info.get("averageVolume") or hist["Volume"].mean() or 0)

    premarket = info.get("preMarketPrice")
    if premarket is None:
        # Fallback: latest extended-hours minute bar
        intraday = t.history(period="1d", interval="1m", prepost=True)
        if intraday.empty:
            raise ValueError("no pre-market price available")
        premarket = float(intraday["Close"].iloc[-1])
    premarket = float(premarket)

    ref_price = {
        "prev_low": prev_low,
        "prev_high": prev_high,
        "prev_close": prev_close,
        "week52_low": week52_low,
    }[mode]
    if ref_price <= 0:
        raise ValueError(f"no {MODES[mode]} available")

    distance_pct = (premarket - ref_price) / ref_price * 100.0
    change_pct = (premarket - prev_close) / prev_close * 100.0

    week = hist.tail(7)
    history = [
        {"date": idx.strftime("%Y-%m-%d"), "close": round(float(row["Close"]), 4)}
        for idx, row in week.iterrows()
    ]

    return ScreenResult(
        ticker=ticker,
        name=info.get("shortName") or ticker,
        prev_low=round(prev_low, 4),
        prev_high=round(prev_high, 4),
        prev_close=round(prev_close, 4),
        week52_low=round(week52_low, 4),
        premarket_price=round(premarket, 4),
        ref_price=round(ref_price, 4),
        distance_pct=round(distance_pct, 2),
        change_from_close_pct=round(change_pct, 2),
        avg_volume=avg_volume,
        match=abs(distance_pct) <= tolerance_pct,
        history=history,
    )


def _error_result(ticker: str, msg: str) -> ScreenResult:
    return ScreenResult(
        ticker=ticker, name=ticker, prev_low=0, prev_high=0, prev_close=0,
        week52_low=0, premarket_price=0, ref_price=0, distance_pct=0,
        change_from_close_pct=0, avg_volume=0, match=False, error=msg[:200],
    )


def _finalize(results: list[ScreenResult], min_avg_volume: int) -> list[dict]:
    ok = [r for r in results if r.error is None and r.avg_volume >= min_avg_volume]
    ok.sort(key=lambda r: abs(r.distance_pct))
    failed = [r for r in results if r.error is not None]
    return [r.to_dict() for r in ok + failed]


def screen(tickers: list[str], tolerance_pct: float = 1.0, mode: str = "prev_low",
           min_avg_volume: int = 0, max_workers: int = 8) -> list[dict]:
    """Screen tickers concurrently; returns results sorted by |distance to ref|."""
    results: list[ScreenResult] = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_fetch_one, tk, tolerance_pct, mode): tk for tk in tickers}
        for fut in as_completed(futures):
            tk = futures[fut]
            try:
                results.append(fut.result())
            except Exception as exc:  # noqa: BLE001 - report per-ticker failures
                results.append(_error_result(tk, str(exc)))
    return _finalize(results, min_avg_volume)


def screen_demo(tickers: list[str], tolerance_pct: float = 1.0, mode: str = "prev_low",
                min_avg_volume: int = 0) -> list[dict]:
    """Deterministic fake data for offline demos and tests."""
    results = []
    for tk in tickers:
        rng = random.Random(tk)
        prev_close = round(rng.uniform(10, 500), 2)
        prev_low = round(prev_close * rng.uniform(0.95, 0.995), 2)
        prev_high = round(prev_close * rng.uniform(1.005, 1.05), 2)
        week52_low = round(prev_low * rng.uniform(0.6, 0.98), 2)
        premarket = round(prev_low * rng.uniform(0.985, 1.04), 2)
        avg_volume = rng.randrange(200_000, 80_000_000)

        ref_price = {
            "prev_low": prev_low, "prev_high": prev_high,
            "prev_close": prev_close, "week52_low": week52_low,
        }[mode]
        distance_pct = round((premarket - ref_price) / ref_price * 100.0, 2)

        today = datetime.date.today()
        days = []
        d = today - datetime.timedelta(days=1)
        while len(days) < 7:
            if d.weekday() < 5:
                days.append(d)
            d -= datetime.timedelta(days=1)
        days.reverse()
        price = prev_close
        closes = [price]
        for _ in range(6):
            price = price / rng.uniform(0.97, 1.03)
            closes.append(price)
        closes.reverse()
        closes[-1] = prev_close
        history = [
            {"date": day.isoformat(), "close": round(c, 2)}
            for day, c in zip(days, closes)
        ]
        results.append(ScreenResult(
            ticker=tk, name=f"{tk} Inc. (demo)",
            prev_low=prev_low, prev_high=prev_high, prev_close=prev_close,
            week52_low=week52_low,
            premarket_price=premarket,
            ref_price=ref_price,
            distance_pct=distance_pct,
            change_from_close_pct=round((premarket - prev_close) / prev_close * 100.0, 2),
            avg_volume=avg_volume,
            match=abs(distance_pct) <= tolerance_pct,
            history=history,
        ))
    return _finalize(results, min_avg_volume)
