"""Time and memory for both versions on the same day of bars.

    python bench.py

Three numbers matter:
  batch once       - run the batch job one time over the whole day (the old daily job)
  batch per tick   - to have a fresh answer after every bar, batch must re-run on the day so far
  stream per tick  - the streaming update for one bar
Timing runs without tracemalloc; memory is measured in a separate pass.
"""
import statistics
import time
import tracemalloc

import bars as barsio
import batch
from stream import Stream


def peak_kib(fn):
    tracemalloc.start()
    fn()
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak / 1024


def main():
    path = barsio.default_path()
    feed = barsio.load(path)
    per = barsio.by_ticker(feed)
    n = len(feed)

    t0 = time.perf_counter()
    for rows in per.values():
        batch.compute(rows)
    batch_once = time.perf_counter() - t0

    # Fresh answer after every bar the batch way: recompute the day so far (keep only the last row).
    t0 = time.perf_counter()
    for rows in per.values():
        for i in range(1, len(rows) + 1):
            batch.compute(rows[:i])[-1]
    batch_rerun = (time.perf_counter() - t0) / n

    s = Stream()
    lat = []
    for bar in feed:
        a = time.perf_counter_ns()
        s.update(bar)
        lat.append(time.perf_counter_ns() - a)
    lat.sort()

    batch_mem = peak_kib(lambda: [batch.compute(rows) for rows in per.values()])

    def run_stream():
        st = Stream()
        for bar in feed:
            st.update(bar)
    stream_mem = peak_kib(run_stream)

    print(f"data: {path}  ({n} bars, {len(per)} tickers)\n")
    print("| version | time | peak extra memory |")
    print("|---|---|---|")
    print(f"| batch, once over the whole day | {batch_once * 1e3:.1f} ms total ({batch_once / n * 1e6:.1f} us per bar) | {batch_mem:.0f} KiB |")
    print(f"| batch, re-run after every bar | {batch_rerun * 1e3:.2f} ms per tick (mean) | (same job, run {n} times) |")
    print(f"| stream, one update per bar | {statistics.fmean(lat) / 1e3:.1f} us per tick (median {lat[n // 2] / 1e3:.1f}, p99 {lat[int(n * 0.99)] / 1e3:.1f}) | {stream_mem:.0f} KiB |")


if __name__ == "__main__":
    main()
