"""Core screening logic: find stocks whose pre-market price is at (or near)
yesterday's low.

Uses yfinance for data. For each ticker we fetch:
  - yesterday's daily low (the last *completed* regular trading session)
  - the current pre-market price (falls back to the latest extended-hours
    price from 1-minute prepost data when the quote field is missing)

A stock "matches" when the pre-market price is within `tolerance_pct` percent
of yesterday's low.
"""

from __future__ import annotations

import datetime
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, asdict


@dataclass
class ScreenResult:
    ticker: str
    name: str
    prev_low: float
    prev_close: float
    premarket_price: float
    distance_pct: float  # % of premarket price above (+) / below (-) yesterday's low
    change_from_close_pct: float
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


def _fetch_one(ticker: str, tolerance_pct: float) -> ScreenResult:
    import yfinance as yf

    t = yf.Ticker(ticker)

    # Last two completed daily bars: [-1] may be today (partial) once the
    # session opens; before the open it is yesterday. Use the most recent
    # fully completed session as "yesterday".
    hist = t.history(period="10d", interval="1d")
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
    prev_close = float(prev_bar["Close"])

    premarket = info.get("preMarketPrice")
    if premarket is None:
        # Fallback: latest extended-hours minute bar
        intraday = t.history(period="1d", interval="1m", prepost=True)
        if intraday.empty:
            raise ValueError("no pre-market price available")
        premarket = float(intraday["Close"].iloc[-1])
    premarket = float(premarket)

    distance_pct = (premarket - prev_low) / prev_low * 100.0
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
        prev_close=round(prev_close, 4),
        premarket_price=round(premarket, 4),
        distance_pct=round(distance_pct, 2),
        change_from_close_pct=round(change_pct, 2),
        match=abs(distance_pct) <= tolerance_pct,
        history=history,
    )


def screen(tickers: list[str], tolerance_pct: float = 1.0, max_workers: int = 8) -> list[dict]:
    """Screen tickers concurrently; returns results sorted by |distance to low|."""
    results: list[ScreenResult] = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_fetch_one, tk, tolerance_pct): tk for tk in tickers}
        for fut in as_completed(futures):
            tk = futures[fut]
            try:
                results.append(fut.result())
            except Exception as exc:  # noqa: BLE001 - report per-ticker failures
                results.append(ScreenResult(
                    ticker=tk, name=tk, prev_low=0, prev_close=0,
                    premarket_price=0, distance_pct=0,
                    change_from_close_pct=0, match=False, error=str(exc)[:200],
                ))

    ok = sorted((r for r in results if r.error is None), key=lambda r: abs(r.distance_pct))
    failed = [r for r in results if r.error is not None]
    return [r.to_dict() for r in ok + failed]


def screen_demo(tickers: list[str], tolerance_pct: float = 1.0) -> list[dict]:
    """Deterministic fake data for offline demos and tests."""
    results = []
    for tk in tickers:
        rng = random.Random(tk)
        prev_close = round(rng.uniform(10, 500), 2)
        prev_low = round(prev_close * rng.uniform(0.95, 0.995), 2)
        premarket = round(prev_low * rng.uniform(0.985, 1.04), 2)
        distance_pct = round((premarket - prev_low) / prev_low * 100.0, 2)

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
            prev_low=prev_low, prev_close=prev_close,
            premarket_price=premarket,
            distance_pct=distance_pct,
            change_from_close_pct=round((premarket - prev_close) / prev_close * 100.0, 2),
            match=abs(distance_pct) <= tolerance_pct,
            history=history,
        ))
    results.sort(key=lambda r: abs(r.distance_pct))
    return [r.to_dict() for r in results]
