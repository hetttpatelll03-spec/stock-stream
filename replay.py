"""Replay a day bar by bar through the streaming version and draw a live terminal view.

    python replay.py                 # data/bars.csv if fetched, else the sample
    python replay.py --delay 0.05    # slower, easier to watch
    python replay.py --delay 0       # as fast as it can go

Research and learning only. Not trading advice, and it places no orders.
"""
import argparse
import os
import sys
import time
from datetime import datetime

import bars as barsio
from stream import Stream

LABEL = {None: "forming", "above": "above range", "below": "below range", "inside": "inside range"}


def fmt(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def view(latest, tick, total):
    lines = [f"stock-stream replay   tick {tick}/{total}   "
             f"{datetime.fromtimestamp(max(m['ts'] for m in latest.values())):%Y-%m-%d %H:%M}",
             "",
             f"{'ticker':<7}{'close':>10}{'vwap':>10}{'sma20':>10}{'z':>7}{'day hi':>10}{'day lo':>10}"
             f"{'OR hi':>10}{'OR lo':>10}  opening range"]
    for t in sorted(latest):
        m = latest[t]
        lines.append(f"{t:<7}{fmt(m['close']):>10}{fmt(m['vwap']):>10}{fmt(m['sma']):>10}{fmt(m['z']):>7}"
                     f"{fmt(m['high']):>10}{fmt(m['low']):>10}{fmt(m['or_high']):>10}{fmt(m['or_low']):>10}"
                     f"  {LABEL[m['or_break']]}")
    lines += ["", "Research and learning only. Not trading advice, and it places no orders."]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=barsio.default_path())
    ap.add_argument("--delay", type=float, default=0.01, help="seconds to wait between ticks")
    args = ap.parse_args()

    feed = barsio.load(args.path)
    live = sys.stdout.isatty()
    if live and os.name == "nt":
        os.system("")  # switches the Windows console into ANSI mode so the screen can redraw
    s, latest = Stream(), {}
    for i, bar in enumerate(feed, 1):
        latest[bar["ticker"]] = s.update(bar)
        if live:
            sys.stdout.write("\x1b[H\x1b[J" + view(latest, i, len(feed)) + "\n")
            sys.stdout.flush()
            time.sleep(args.delay)
        elif i % 200 == 0:
            print(view(latest, i, len(feed)).splitlines()[0])  # piped: just progress lines
    if not live:
        print(view(latest, len(feed), len(feed)))


if __name__ == "__main__":
    main()
