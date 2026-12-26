"""Batch version: look at the whole day at once and compute every metric for every bar.

Written the plain, obvious way (slices, sum, statistics.pstdev) on purpose: it is the
reference the streaming version has to match, so it shares no running state with it.
"""
from statistics import fmean, pstdev

WINDOW = 20             # bars in the moving average / std window
OR_SECONDS = 15 * 60    # opening range = first 15 minutes after the ticker's first bar
FLAT = 1e-8             # a std below this counts as zero, so the z-score is undefined


def compute(bars):
    """bars: one ticker's bars in time order. Returns one metrics dict per bar."""
    ts = [b["ts"] for b in bars]
    closes = [b["close"] for b in bars]
    highs = [b["high"] for b in bars]
    lows = [b["low"] for b in bars]
    vols = [b["volume"] for b in bars]
    pv = [(b["high"] + b["low"] + b["close"]) / 3 * b["volume"] for b in bars]
    or_end = ts[0] + OR_SECONDS if bars else 0

    out = []
    for i in range(len(bars)):
        cum_v = sum(vols[: i + 1])
        win = closes[i - WINDOW + 1: i + 1] if i + 1 >= WINDOW else None
        sma = fmean(win) if win else None
        std = pstdev(win) if win else None
        or_bars = [j for j in range(i + 1) if ts[j] < or_end]
        or_high = max(highs[j] for j in or_bars)
        or_low = min(lows[j] for j in or_bars)
        if ts[i] < or_end:
            brk = None  # range still forming
        else:
            brk = "above" if closes[i] > or_high else "below" if closes[i] < or_low else "inside"
        out.append({
            "ts": ts[i],
            "close": closes[i],
            "vwap": sum(pv[: i + 1]) / cum_v if cum_v else None,
            "sma": sma,
            "std": std,
            "z": (closes[i] - sma) / std if std is not None and std > FLAT else None,
            "high": max(highs[: i + 1]),
            "low": min(lows[: i + 1]),
            "or_high": or_high,
            "or_low": or_low,
            "or_break": brk,
        })
    return out
