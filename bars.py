"""Load and save 1-minute bars as CSV: ts (unix seconds), ticker, open, high, low, close, volume."""
import csv
import os

FIELDS = ("ts", "ticker", "open", "high", "low", "close", "volume")
HERE = os.path.dirname(os.path.abspath(__file__))
FULL_DAY = os.path.join(HERE, "data", "bars.csv")
SAMPLE = os.path.join(HERE, "sample", "sample_bars.csv")


def default_path():
    """The fetched day if there is one, else the small committed sample."""
    return FULL_DAY if os.path.exists(FULL_DAY) else SAMPLE


def load(path):
    """All bars in feed order (time, then ticker), the way a live feed would deliver them."""
    with open(path, newline="") as f:
        bars = [
            {"ts": int(r["ts"]), "ticker": r["ticker"],
             **{k: float(r[k]) for k in ("open", "high", "low", "close", "volume")}}
            for r in csv.DictReader(f)
        ]
    bars.sort(key=lambda b: (b["ts"], b["ticker"]))
    return bars


def save(path, bars):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(bars)


def by_ticker(bars):
    out = {}
    for b in bars:
        out.setdefault(b["ticker"], []).append(b)
    return out
