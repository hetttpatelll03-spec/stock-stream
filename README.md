# stock-stream

**Research and learning only. Not trading advice, and it places no orders.**

This project takes a once-a-day stock calculation and makes it update on every price tick. Then it proves the new version gives the same answers as the old one, at every tick.

Inspired by Meta's engineering post "From Batch to Streaming: Reusing a Migration Methodology at Meta Scale". This is my own small version.

## The idea

A **batch** job waits for the day to end, reads every bar, and computes the numbers. It is simple and easy to trust, but its answer is only fresh once a day. To get a fresh answer after every new bar, you would have to run the whole job again each time.

A **streaming** job keeps a little running state per ticker and updates it as each bar arrives. Each update costs the same small amount of work no matter how far into the day you are (O(1) per tick).

The risky part of a migration like this is not the speed. It is making sure the new system still gives the right answers. So the batch version stays as the reference, and the tests replay real bars through the streaming version and compare the two at every tick.

Metrics, per ticker, after every 1-minute bar:

| metric | batch (reference) | streaming (O(1) per tick) |
|---|---|---|
| VWAP (typical price × volume) | sum over the day so far | running sums |
| 20-bar moving average | mean of the last 20 closes | 20-slot deque, sliding mean |
| 20-bar std and z-score | `statistics.pstdev` of the window | Welford's method over a sliding window |
| day high / low | max / min so far | running max / min |
| opening range (first 15 minutes) and whether the close is above, below or inside it | max / min of the first 15 minutes | running max / min, frozen after 15 minutes |

"Above range" only describes where the price is. It is not a signal to do anything.

## How to run it

You only need Python 3.12. No packages to install, no API keys.

Open PowerShell in this folder, then:

```powershell
py -3.12 -m unittest discover -s tests -v
```

```powershell
py -3.12 fetch.py
```

```powershell
py -3.12 replay.py
```

```powershell
py -3.12 bench.py
```

1. The tests run offline on the small sample in `sample/`. If you have fetched a full day, they also check that day.
2. `fetch.py` downloads the latest complete trading day of free Yahoo 1-minute bars for SPY, AAPL and NVDA into `data/bars.csv`. That file is not committed. You can pass your own tickers: `py -3.12 fetch.py MSFT TSLA`.
3. `replay.py` feeds the day bar by bar through the streaming version and redraws a live table in the terminal. Use `--delay 0.05` to slow it down or `--delay 0` to go full speed.
4. `bench.py` measures time and memory for both versions.

## Files

- `batch.py`: the batch version. It is written the plain way on purpose, so it shares no code with the streaming math.
- `stream.py`: the streaming version.
- `bars.py`: reads and writes the bar CSV.
- `fetch.py`, `replay.py`, `bench.py`: the scripts above.
- `tests/test_equivalence.py`: stream equals batch at every tick. Also covers edge cases: the first bar, a window that is not full yet, a ticker with missing minutes (including a gap across the 15-minute mark), mixed tickers in one feed, zero volume, and flat prices.

## Results

Day: 2026-12-18, 1,173 bars (391 each for SPY, AAPL, NVDA), on a Windows 11 laptop with Python 3.12.

- **Correctness:** the streaming output matched the batch output on every one of the 1,173 ticks, within a 1e-9 relative tolerance (1e-6 absolute for the z-score).
- **Speed and memory:**

| version | time | peak extra memory |
|---|---|---|
| batch, once over the whole day | 96.2 ms total (82.0 µs per bar) | 673 KiB |
| batch, re-run after every bar | 17.14 ms per tick (mean) | (same job, run 1,173 times) |
| stream, one update per bar | 1.6 µs per tick (median 1.6, p99 2.9) | 5 KiB |

To have an up-to-date answer after each bar, streaming is about 10,000× cheaper than re-running the batch job, and it holds about 5 KiB of state instead of the whole day. Your numbers will differ by machine. Memory is the peak measured by `tracemalloc` while computing, not counting the bars already loaded.

## Choices and limits

- The opening range starts at each ticker's first bar of the day, not at a fixed 9:30. If a ticker's first minutes are missing, its range starts later.
- The moving-average window is 20 **bars**, not 20 minutes, so a gap does not shrink the window.
- If the 20-bar std is effectively zero (below 1e-8), the z-score is left blank instead of dividing by zero.
- Yahoo's free data can have missing minutes and can change or rate-limit without notice. It is fine for learning, not for anything real.
- The batch version is deliberately slow (it re-sums prefixes). That is fine for a reference; it is not how you would write a production batch job.
