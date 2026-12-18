import os
import requests
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="GOLD AI LIVE")
app.mount("/static", StaticFiles(directory="static"), name="static")

API_KEY = os.getenv("TWELVE_DATA_API_KEY", "")

def fetch_candles(interval, outputsize=120):
    if not API_KEY:
        raise RuntimeError("Missing TWELVE_DATA_API_KEY")
    response = requests.get(
        "https://api.twelvedata.com/time_series",
        params={
            "symbol": "XAU/USD",
            "interval": interval,
            "outputsize": outputsize,
            "apikey": API_KEY,
            "format": "JSON",
        },
        timeout=20,
    )
    response.raise_for_status()
    data = response.json()
    if "values" not in data:
        raise RuntimeError(data.get("message", "Market data unavailable"))
    return list(reversed(data["values"]))

def ema(values, period):
    if len(values) < period:
        return None
    alpha = 2 / (period + 1)
    result = float(values[0])
    for value in values[1:]:
        result = alpha * float(value) + (1 - alpha) * result
    return result

def analyze_timeframe(interval):
    candles = fetch_candles(interval)
    closes = [float(c["close"]) for c in candles]
    last = closes[-1]
    fast = ema(closes[-50:], 9)
    slow = ema(closes[-50:], 21)
    change = closes[-1] - closes[-2]
    if fast is None or slow is None:
        return {"signal": "WAIT", "price": last, "reason": "Not enough candles"}
    if fast > slow and change > 0:
        signal = "BUY"
    elif fast < slow and change < 0:
        signal = "SELL"
    else:
        signal = "WAIT"
    return {
        "signal": signal,
        "price": round(last, 2),
        "ema_fast": round(fast, 2),
        "ema_slow": round(slow, 2),
        "reason": "EMA 9/21 trend and latest candle direction",
    }

@app.get("/")
def home():
    return FileResponse("static/index.html")

@app.get("/api/analyze")
def analyze():
    timeframes = {"M1": "1min", "M5": "5min", "M15": "15min",
                  "H1": "1h", "H4": "4h", "D1": "1day"}
    results = {}
    errors = []
    for label, interval in timeframes.items():
        try:
            results[label] = analyze_timeframe(interval)
        except Exception as exc:
            errors.append(f"{label}: {str(exc)}")
    votes = [v["signal"] for v in results.values()]
    buys, sells = votes.count("BUY"), votes.count("SELL")
    if buys >= 4 and buys > sells:
        overall = "BUY"
    elif sells >= 4 and sells > buys:
        overall = "SELL"
    else:
        overall = "WAIT"
    price = results.get("M5", {}).get("price")
    return {"symbol": "XAU/USD", "signal": overall, "price": price,
            "timeframes": results, "errors": errors,
            "note": "Prototype signal logic. Demo testing only; not financial advice."}
