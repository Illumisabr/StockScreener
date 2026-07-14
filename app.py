"""Flask app serving the pre-market "at yesterday's low" stock screener."""

import os

from flask import Flask, jsonify, render_template, request

import screener

app = Flask(__name__)

DEMO_MODE = os.environ.get("DEMO_MODE", "").lower() in ("1", "true", "yes")


@app.route("/")
def index():
    return render_template(
        "index.html",
        default_tickers=", ".join(screener.DEFAULT_TICKERS),
        demo_mode=DEMO_MODE,
    )


@app.route("/api/screen")
def api_screen():
    raw = request.args.get("tickers", "")
    tickers = [t.strip().upper() for t in raw.replace("\n", ",").split(",") if t.strip()]
    if not tickers:
        tickers = screener.DEFAULT_TICKERS
    if len(tickers) > 100:
        return jsonify({"error": "Maximum 100 tickers per screen."}), 400

    try:
        tolerance = float(request.args.get("tolerance", "1.0"))
    except ValueError:
        return jsonify({"error": "tolerance must be a number"}), 400
    tolerance = max(0.0, min(tolerance, 25.0))

    if DEMO_MODE:
        results = screener.screen_demo(tickers, tolerance)
    else:
        results = screener.screen(tickers, tolerance)

    return jsonify({
        "demo": DEMO_MODE,
        "tolerance_pct": tolerance,
        "results": results,
        "matches": [r for r in results if r["match"]],
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
