"""Flask app serving the pre-market stock screener."""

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
        presets={k: v["label"] for k, v in screener.PRESETS.items()},
        modes=screener.MODES,
    )


@app.route("/api/presets/<name>")
def api_preset(name):
    preset = screener.PRESETS.get(name)
    if not preset:
        return jsonify({"error": "unknown preset"}), 404
    return jsonify({"label": preset["label"], "tickers": preset["tickers"]})


@app.route("/api/screen")
def api_screen():
    raw = request.args.get("tickers", "")
    tickers = [t.strip().upper() for t in raw.replace("\n", ",").split(",") if t.strip()]
    if not tickers:
        tickers = screener.DEFAULT_TICKERS
    if len(tickers) > 150:
        return jsonify({"error": "Maximum 150 tickers per screen."}), 400

    mode = request.args.get("mode", "prev_low")
    if mode not in screener.MODES:
        return jsonify({"error": f"mode must be one of: {', '.join(screener.MODES)}"}), 400

    try:
        tolerance = float(request.args.get("tolerance", "1.0"))
        min_avg_volume = int(float(request.args.get("min_avg_volume", "0")))
    except ValueError:
        return jsonify({"error": "tolerance and min_avg_volume must be numbers"}), 400
    tolerance = max(0.0, min(tolerance, 25.0))
    min_avg_volume = max(0, min_avg_volume)

    if DEMO_MODE:
        results = screener.screen_demo(tickers, tolerance, mode, min_avg_volume)
    else:
        results = screener.screen(tickers, tolerance, mode, min_avg_volume)

    return jsonify({
        "demo": DEMO_MODE,
        "mode": mode,
        "mode_label": screener.MODES[mode],
        "tolerance_pct": tolerance,
        "min_avg_volume": min_avg_volume,
        "results": results,
        "matches": [r for r in results if r["match"]],
    })


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"),
            port=int(os.environ.get("PORT", 5000)), debug=False)
