# Pre-Market Stock Screener — "At Yesterday's Low"

A small Flask web app that screens a list of stocks and highlights the ones whose
**current pre-market price** is at (or within a configurable tolerance of)
**yesterday's low**. Data comes from Yahoo Finance via [yfinance](https://github.com/ranaroussi/yfinance).

## Run

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000, pick a universe and settings, and hit
**Run screen**.

## Features

- **Screen modes** — compare the pre-market price against yesterday's low
  (default), yesterday's high, yesterday's close (gap screen), or the 52-week low.
- **Universe presets** — one click loads Popular, S&P 100, Nasdaq 100, or a
  high-beta movers list (edit `PRESETS` in `screener.py` to customize); or type
  your own tickers, comma/newline separated, up to 150 per screen.
- **Tolerance** — how close (in %) the pre-market price must be to the reference
  level to count as a match. `1.0` means within ±1%.
- **Min avg volume filter** — hide thin tickers below an average-daily-volume floor.
- **Auto-refresh** — re-runs the screen every 60 seconds with a countdown.
- **Alerts** — optional browser notification + beep when a ticker *newly* enters
  the match band between refreshes; new matches pulse in the grid.
- **Ticker cards with 7-day sparklines** — hover for date/price; the dashed line
  marks the reference level. Matches glow green, sorted closest-first.
- **CSV export** of the latest results.
- **Saved settings** — ticker list, mode, tolerance, and toggles persist in the
  browser via localStorage.
- **Server-side caching** — daily OHLC bars are cached for 10 minutes, so
  auto-refreshes only re-fetch live quote data.

## Notes

- Pre-market prices are meaningful roughly 4:00–9:30 AM ET on trading days.
  Outside those hours yfinance falls back to the latest extended-hours price.
- Yahoo's free data can lag by a few minutes and occasionally miss a pre-market
  quote for thinly traded tickers; those rows show an error instead of stale data.

## Demo mode

If you want to try the UI without internet access to Yahoo Finance:

```bash
DEMO_MODE=1 python app.py
```

This serves deterministic simulated data (clearly labeled in the UI).

## API

`GET /api/screen?tickers=AAPL,MSFT&tolerance=1.5&mode=prev_low&min_avg_volume=1000000`
returns JSON with per-ticker results and the subset of matches. `mode` is one of
`prev_low`, `prev_high`, `prev_close`, `week52_low`.

`GET /api/presets/<name>` returns a preset universe (`popular`, `sp100`,
`ndx100`, `momentum`).
