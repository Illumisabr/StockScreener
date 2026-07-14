# Pre-Market Stock Screener — "At Yesterday's Low"

A small Flask web app that screens a list of stocks and highlights the ones whose
**current pre-market price** is at (or within a configurable tolerance of)
**yesterday's low**. Data comes from Yahoo Finance via [yfinance](https://github.com/ranaroussi/yfinance).

## Run

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000, adjust the ticker list and tolerance, and hit
**Run screen**.

- **Tickers** — comma or newline separated (defaults to a set of popular US stocks; max 100 per screen).
- **Tolerance** — how close (in %) the pre-market price must be to yesterday's low to count as a match. `1.0` means within ±1% of the low.

Matches are highlighted, and all rows are sorted by distance to yesterday's low.
The table also shows yesterday's low/close, the pre-market price, and % change vs. both.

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

`GET /api/screen?tickers=AAPL,MSFT&tolerance=1.5` returns JSON with per-ticker
results and the subset of matches.
