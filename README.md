# Pre-Market Stock Screener — "At Yesterday's Low"

> **Disclaimer:** This project is for **educational and informational purposes
> only** and is **not financial advice**. Nothing it displays is a
> recommendation to buy or sell any security. Market data comes from a free
> feed and may be delayed or inaccurate. Do your own research and consult a
> licensed financial advisor before making investment decisions. Trading
> involves risk, including the possible loss of principal.

A small Flask web app that screens a list of stocks and highlights the ones whose
**current pre-market price** is at (or within a configurable tolerance of)
**yesterday's low**. Data comes from Yahoo Finance via [yfinance](https://github.com/ranaroussi/yfinance).

## Run

Works on macOS, Windows, and Linux — the only requirement is
[Python 3](https://www.python.org/downloads/).

**macOS**: double-click `run.command` in Finder (the first time, right-click it
and choose *Open* to get past Gatekeeper). It sets everything up, starts the
app, and opens your browser automatically.

**Windows**: double-click `run.bat`.

**Linux / terminal users**: `./run.sh`, or manually:

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000, pick a universe and settings, and hit
**Run screen**.

### Sharing it with others

The launchers run the app on each person's own computer. To give people access
with **just a link** — nothing to install — deploy the included `Dockerfile` to
any container host (Render, Railway, Fly.io, a VPS):

```bash
docker build -t stockscreener .
docker run -p 5000:5000 stockscreener
```

Note: Yahoo's free data feed is rate-limited per IP, so a single shared server
suits a handful of users; heavy public traffic would need a paid data API.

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

## The method this screener supports

This tool is built around a classic **support-retest setup**: yesterday's low
often acts as a support level, and how a stock behaves when it returns to that
level in pre-market can frame the day's trade. A typical workflow (educational
outline, not advice — see the disclaimer above):

1. **Run the screen 7:00–9:15 AM ET** with a tight tolerance (±0.5–1%) and a
   volume floor (e.g. ≥ 1M avg) so matches are liquid names sitting right at
   yesterday's low. Turn on auto-refresh and alerts and let it watch for you.
2. **Sort the matches into two groups** using the 7-day chart and the "vs close"
   chip: stocks *drifting down into* the low (potential support test) vs stocks
   that *gapped down through* it (the level may now act as resistance).
3. **Wait for the open to confirm.** The screen finds the level; the 9:30 AM
   reaction decides the idea. Holding the low on shrinking volume suggests
   support is being defended; a clean break below it invalidates the setup.
4. **Plan risk off the level itself** — the reference price is the line in the
   sand, which is what makes this setup definable: it's clear where the idea
   is wrong.

The other modes fit the same pattern at different levels: *yesterday's high*
for breakout watches, *yesterday's close* for gap screening, and the *52-week
low* for longer-term capitulation/support levels.

## Authorship & attribution

This application was created collaboratively by a human and an AI:

- **[@Illumisabr](https://github.com/Illumisabr) (project owner & director)** —
  conceived the product idea (screening stocks whose pre-market price sits at
  yesterday's low), directed every stage of development, chose which features
  to build, reviewed the results, and made all product decisions. Owns and is
  responsible for the project.
- **Claude (AI assistant, via [Claude Code](https://claude.com/claude-code))** —
  wrote all of the code (backend, frontend, launcher scripts, Dockerfile, and
  documentation), designed the technical architecture, and tested the app
  end-to-end, working under the owner's direction.

In short: the human provided the vision, direction, and judgment; the AI
provided the implementation. Every commit carries a `Co-Authored-By: Claude`
trailer reflecting this.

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
