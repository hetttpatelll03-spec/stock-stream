"""Streaming version: update every metric as each bar arrives, O(1) work per tick.

- VWAP: running sum of price*volume and of volume.
- Moving average + std: a 20-slot deque and Welford's method over a sliding window
  (steadier than sum / sum-of-squares when prices are large and moves are small).
- High/low and opening range: running max/min.
"""
from collections import deque
from math import sqrt

from batch import FLAT, OR_SECONDS, WINDOW


class TickerStream:
    def __init__(self):
        self.pv = 0.0
        self.vol = 0.0
        self.win = deque()
        self.mean = 0.0
        self.m2 = 0.0   # sum of squared distances from the mean, over the window
        self.high = self.low = None
        self.or_end = None
        self.or_high = self.or_low = None

    def update(self, b):
        c = b["close"]
        self.pv += (b["high"] + b["low"] + c) / 3 * b["volume"]
        self.vol += b["volume"]

        if len(self.win) == WINDOW:
            # slide: drop the oldest close, add the new one, window size stays 20
            old = self.win.popleft()
            new_mean = self.mean + (c - old) / WINDOW
            self.m2 += (c - old) * (c - new_mean + old - self.mean)
            self.mean = new_mean
        else:
            # still filling: plain Welford add
            d = c - self.mean
            self.mean += d / (len(self.win) + 1)
            self.m2 += d * (c - self.mean)
        self.win.append(c)

        self.high = b["high"] if self.high is None else max(self.high, b["high"])
        self.low = b["low"] if self.low is None else min(self.low, b["low"])

        if self.or_end is None:
            self.or_end = b["ts"] + OR_SECONDS
        if b["ts"] < self.or_end:
            self.or_high = b["high"] if self.or_high is None else max(self.or_high, b["high"])
            self.or_low = b["low"] if self.or_low is None else min(self.or_low, b["low"])
            brk = None
        else:
            brk = "above" if c > self.or_high else "below" if c < self.or_low else "inside"

        full = len(self.win) == WINDOW
        sma = self.mean if full else None
        std = sqrt(max(self.m2, 0.0) / WINDOW) if full else None  # max(): float drift can dip below 0
        return {
            "ts": b["ts"],
            "close": c,
            "vwap": self.pv / self.vol if self.vol else None,
            "sma": sma,
            "std": std,
            "z": (c - sma) / std if full and std > FLAT else None,
            "high": self.high,
            "low": self.low,
            "or_high": self.or_high,
            "or_low": self.or_low,
            "or_break": brk,
        }


class Stream:
    """One TickerStream per ticker; feed it bars in any interleaved order."""

    def __init__(self):
        self.tickers = {}

    def update(self, bar):
        t = self.tickers.get(bar["ticker"])
        if t is None:
            t = self.tickers[bar["ticker"]] = TickerStream()
        return t.update(bar)
