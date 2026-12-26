"""The streaming version must give the batch version's answer at every single tick."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bars as barsio  # noqa: E402
import batch  # noqa: E402
from stream import Stream  # noqa: E402

KEYS = ("ts", "close", "vwap", "sma", "std", "z", "high", "low", "or_high", "or_low", "or_break")


def bar(minute, close, ticker="T", volume=100.0, spread=0.5):
    return {"ts": 1_700_000_000 + 60 * minute, "ticker": ticker, "open": close,
            "high": close + spread, "low": close - spread, "close": close, "volume": volume}


def replay(feed):
    """Run the stream over an interleaved feed, collect its output per ticker."""
    s, out = Stream(), {}
    for b in feed:
        out.setdefault(b["ticker"], []).append(s.update(b))
    return out


class Equivalence(unittest.TestCase):
    def assertSameTick(self, got, want, where):
        for k in KEYS:
            g, w = got[k], want[k]
            if g is None or w is None or isinstance(w, str):
                self.assertEqual(g, w, f"{where} {k}")
            else:
                # z divides by a small std, so it gets a looser absolute tolerance
                tol = 1e-6 if k == "z" else 1e-9
                self.assertTrue(math.isclose(g, w, rel_tol=1e-9, abs_tol=tol), f"{where} {k}: stream {g} vs batch {w}")

    def check_feed(self, feed):
        streamed = replay(feed)
        for ticker, rows in barsio.by_ticker(feed).items():
            want = batch.compute(rows)
            self.assertEqual(len(streamed[ticker]), len(want))
            for i, (g, w) in enumerate(zip(streamed[ticker], want)):
                self.assertSameTick(g, w, f"{ticker} bar {i}")

    def test_sample_file_every_tick(self):
        self.check_feed(barsio.load(barsio.SAMPLE))

    def test_full_day_every_tick(self):
        if not os.path.exists(barsio.FULL_DAY):
            self.skipTest("run fetch.py first for the full day")
        self.check_feed(barsio.load(barsio.FULL_DAY))

    def test_first_bar(self):
        m = Stream().update(bar(0, 100.0, spread=1.0))
        self.assertAlmostEqual(m["vwap"], 100.0)  # (101 + 99 + 100) / 3
        self.assertEqual((m["high"], m["low"]), (101.0, 99.0))
        self.assertEqual((m["or_high"], m["or_low"]), (101.0, 99.0))
        self.assertIsNone(m["sma"])
        self.assertIsNone(m["z"])
        self.assertIsNone(m["or_break"])  # range still forming

    def test_window_not_full_then_full(self):
        feed = [bar(i, 100.0 + i) for i in range(batch.WINDOW)]
        out = replay(feed)["T"]
        self.assertIsNone(out[batch.WINDOW - 2]["sma"])  # 19 bars: not enough yet
        self.assertAlmostEqual(out[batch.WINDOW - 1]["sma"], 100.0 + (batch.WINDOW - 1) / 2)
        self.check_feed(feed)

    def test_gap_in_ticker(self):
        # minutes 3-9 and 14-16 are missing; the second gap straddles the 15-minute opening range
        minutes = [0, 1, 2, 10, 11, 12, 13, 17, 18] + list(range(19, 45))
        feed = [bar(m, 50 + (m % 7) * 0.3) for m in minutes]
        out = replay(feed)["T"]
        self.assertIsNone(out[6]["or_break"])       # minute 13: still inside the first 15 minutes
        self.assertIsNotNone(out[7]["or_break"])    # minute 17: range is now fixed
        self.check_feed(feed)

    def test_interleaved_tickers_do_not_mix(self):
        feed = []
        for m in range(30):
            feed.append(bar(m, 10 + m * 0.1, ticker="AAA"))
            if m % 3:
                feed.append(bar(m, 500 - m, ticker="BBB", volume=7.0))
        self.check_feed(feed)

    def test_zero_volume_and_flat_prices(self):
        feed = [bar(i, 42.0, volume=0.0 if i < 3 else 10.0) for i in range(25)]
        out = replay(feed)["T"]
        self.assertIsNone(out[0]["vwap"])  # no volume yet, VWAP undefined
        self.assertIsNone(out[-1]["z"])     # flat window: std is 0, z undefined
        self.check_feed(feed)


if __name__ == "__main__":
    unittest.main()
