"""Download one recent full trading day of free Yahoo 1-minute bars into data/bars.csv.

    python fetch.py              # SPY AAPL NVDA
    python fetch.py MSFT TSLA    # your own tickers

No key, no account. Read-only price data.
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request

import bars as barsio

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}?interval=1m&range=5d"
CLOSE_MINUTE = 15 * 60 + 59  # last regular-session bar starts at 15:59 exchange time


def fetch(ticker):
    req = urllib.request.Request(URL.format(urllib.parse.quote(ticker)), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        res = json.load(r)["chart"]["result"][0]
    off = res["meta"]["gmtoffset"]
    q = res["indicators"]["quote"][0]
    out = []
    for i, ts in enumerate(res.get("timestamp") or []):
        row = {k: q[k][i] for k in ("open", "high", "low", "close", "volume")}
        if None in row.values():
            continue  # Yahoo leaves empty minutes as nulls; a real gap, so keep it a gap
        local = time.gmtime(ts + off)
        out.append({"ts": ts, "ticker": ticker, **row,
                    "day": time.strftime("%Y-%m-%d", local), "minute": local.tm_hour * 60 + local.tm_min})
    return out


def last_full_day(rows):
    """Latest date whose bars reach the 15:59 close, so a half-finished today is skipped."""
    days = sorted({r["day"] for r in rows if r["minute"] >= CLOSE_MINUTE})
    return days[-1] if days else None


def main(tickers):
    for t in tickers:
        if not re.fullmatch(r"[A-Z0-9.^=-]{1,12}", t):
            sys.exit(f"Not a ticker symbol: {t!r}")
    per = {t: fetch(t) for t in tickers}
    day = last_full_day(per[tickers[0]])
    if day is None:
        sys.exit("No complete trading day in Yahoo's last 5 days of 1-minute data.")
    rows = [r for t in tickers for r in per[t] if r["day"] == day]
    barsio.save(barsio.FULL_DAY, rows)
    counts = ", ".join(f"{t} {sum(r['ticker'] == t for r in rows)}" for t in tickers)
    print(f"Saved {len(rows)} bars for {day} ({counts}) to {barsio.FULL_DAY}")


if __name__ == "__main__":
    main([t.upper() for t in sys.argv[1:]] or ["SPY", "AAPL", "NVDA"])
