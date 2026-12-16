# TIMINGS

Measured durations for long jobs, so nobody starts one blind. `CLAUDE.md`
carries the headline budgets; the per-step tables, the regime notes, and the
history of every figure that turned out wrong live here.

**Read before trusting a number here.** A step has regimes, and one
measurement is one regime. Check `runs` for the distribution before quoting
or recording a figure. Every timing taken between 2026-08-24 and 2026-08-26
was measured with the [IPv6 `localhost`
bug](OPERATIONS.md#binding-the-container-ipv4-only-makes-localhost-cost-2-seconds)
live and is inflated.

Index:

- [`cscan backtest`, full universe](#cscan-backtest-full-universe)
- [`cscan nightly`, per step](#cscan-nightly-per-step)
- [How this table has been wrong](#how-this-table-has-been-wrong)
- [`cscan bars --daily --lookback`](#cscan-bars---daily---lookback)
- [`cscan indicators`](#cscan-indicators)
- [`cscan bars --hourly --backfill`](#cscan-bars---hourly---backfill)
- [`cscan universe --quarter`](#cscan-universe---quarter)
- [`cscan predict` (ADR 174)](#cscan-predict-adr-174)
- [`cscan predict`: fitting against loading (ADR 181)](#cscan-predict-fitting-against-loading-adr-181)
- [`cscan backtest --phase harness`](#cscan-backtest---phase-harness-2026-09-09)
- [`cscan sync`, full: five attempts](#cscan-sync-full-2026-09-09-five-attempts-and-2h48m55s)
- [Dropping a superseded config generation](#dropping-a-superseded-config-generation-2026-09-10)
- [The backtest was 70% single-threaded](#the-backtest-was-70-single-threaded-and-copy_upsert-fixed-it-2026-09-10)
- [The `wivie` cutover, end to end](#the-wivie-cutover-end-to-end-2026-09-10)
- [`cscan nightly` on `wivie`, the first two runs](#cscan-nightly-on-wivie-the-first-two-runs-2026-09-10)

---

## `cscan backtest`, full universe

`cscan backtest --workers 8`, full universe: **~2 hours**, measured end to
end on 2026-08-26 against **1,470 tickers / 1,365,000 events** under
`a38d3ca6b58295e8`, on a machine where `localhost` connects in 40ms.

| phase | wall clock | output |
|---|---|---|
| `compute` (59 chunks x 25 tickers, 8 workers) | **81.9 min** | 1,365,000 rows |
| `finalize` (cross-ticker cofire) | **3.6 min** | 1,365,000 rows |
| `harness` (8 workers, parallel) | ~~35.7 min~~ **9-13 min** | `harness passed` |

**`compute` after `resolve_exit` read columns (2026-11-18): ESTIMATE, not
measured.** `scripts/bench_resolve_exit.py` measured ~1,370 to ~330 us per
`resolve_exit` call on the workstation (4.05-4.28x over two runs, identical output), so
compute should lose ~1.06 ms of CPU per exit resolved: ~18 CPU-minutes per
million calls, ~2.2 wall-minutes per million at 8 workers, ~3.5x that on
`wivie`. Replace this with the first `backtest_compute` chunk durations from
`runs` after the change ships. -> `BACKLOG.md`

| phase | estimate | basis |
|---|---|---|
| `compute`, per million exits resolved | **~2.2 min less** at 8 workers (estimate) | microbenchmark only |

Compute averaged 83s per chunk. **The harness is the number that was most
wrong**: this file said 4h19m, which was single-threaded on 590 tickers.
It was then 35.7 min against 2.5x the tickers -- roughly the worker count,
which is what parallelising it was supposed to buy.

**It has been 9-13 minutes since 2026-08-28, and this line said 35.7 until
2026-09-01.** Fourteen consecutive runs in `runs` (2026-08-28 02:34 to
2026-08-30 03:16) sit in that band. Quote the band, not a point: the
spread inside it is real and tracks machine load, not a code change.

**The history is worth keeping, because it reads backwards from memory.**

| when | harness | |
|---|---|---|
| 2026-08-26 01:41 | 35m 42s | the figure this table used to quote |
| 2026-08-27 04:39 - 22:42 | **55-75 min**, six runs | slower, and nobody recorded why |
| 2026-08-28 02:34 onward | **9-13 min** | `scan_candidates` optimisation |

The `scan_candidates` commits are `6c04a50` (08-27 23:12), `cf8c05c`
(23:23) and `77cb5ee` (08-28 02:48), so **every slow run predates them** --
the last one started at 22:42, half an hour before the first commit. It
was already slow when that work began, and that work is what ended it.
The instrumentation agrees: `checks=4472s` on the last slow run against
`checks=628s` on the first fast one, while `load_bars` barely moved
(243s -> 141s). `checks` is the ladder, which calls `scan_candidates` six
times per chunk.

**What caused 36 -> 75 minutes is not recorded and was not measured.** The
universe grew 58% with the NYSE expansion on 2026-08-26, which fits a
superlinear per-bar loop and is the obvious candidate. It is written down
here as a candidate, not a finding, because nothing measured it at the
time and the runs in that window differ in more than one variable.

- **The harness is parallel now, and this line said otherwise until
  2026-08-25.** It read "the validation harness is single-threaded and takes
  the rest regardless of worker count". That was true between `78d1e38`
  (which reverted a parallel harness that deadlocked passing frames to
  workers) and `0b2cc00`, which re-parallelised it by spooling ticker slices
  to **parquet** instead of pickling frames through a pipe.
  `research/harness.py::_run_harness_parallel` runs whenever `max_workers > 1`.
- `--phase` splits the job into `compute` (resumable, checkpointed per
  `--chunk-size`, default 25), `finalize` (cross-ticker cofire) and
  `harness`. Use the phases for anything long: `_chunk_already_done` keys on
  `(config_hash, chunk, of)`, so **keep `--chunk-size` identical across
  restarts** or every chunk re-runs.
- **Each phase writes its own `runs` row** -- `backtest_compute` (one per
  chunk), `backtest_finalize`, `backtest_harness`. The harness writes no
  *event* rows, which is a different claim; it does record its run, and
  `notes` carries the result (`harness passed`, or the failing check). That
  is the cheapest way to watch a long run without polling processes.
- **`compute` warns on every chunk that `cofire_count` is only correct within
  the chunk**, and excludes it from that write's update columns. That is by
  design: cofire is cross-sectional and a 25-ticker slice cannot see the
  other 1,445. `finalize` is the whole-universe pass that corrects it, and it
  is only correct if `compute` finished for the config.
- **Superseded history.** 2026-08-13 measured 4h55m total (write 35m50s,
  harness ~4h19m) on 627,380 rows / 590 tickers under `697f3ae71428d392`,
  single-threaded harness. Kept only so an old `runs` row can be read
  correctly; do not quote it as an estimate.
- **`runs` measures this from 2026-08-18, and did not before.**
  `cli.py::backtest` used to close its `with ingest.run_job(...)` block
  before calling `run_harness`, so `finished_at - started_at` timed the write
  phase **only** -- 20-38 min against a 2h48m-to-4h55m job. A 2026-08-09
  session read those durations as the whole job and briefly "corrected" this
  line to ~36 min. It was wrong. Session 15 moved the harness inside the
  block, so new rows time the whole job and a failing harness now records
  `status='failed'`. **Rows written before 2026-08-18 are still
  write-phase-only** and must be read that way; check `started_at` before
  quoting one.
- `cscan weekly` genuinely is ~36 min: it calls `run_backtest` and
  deliberately skips the harness (`cli.py::weekly` docstring). Do not read a
  weekly duration as a `cscan backtest` duration. **Stale since the chunked
  compute (2026-09-13) and the weekly refit (ADR 184):** the 2026-09-26
  weekly on `wivie` took **12h22m**. See CLAUDE.md's budget table.
- **Never run `cscan universe --quarter` while a backtest is running.** Not
  locking -- MVCC handles that -- but determinism: workers resolving
  eligibility against a `universe` that changes mid-run produce different
  output for one config, violating ADR 060.

## `cscan nightly`, per step

**Budget 35-40 minutes for a cold nightly**, not 21. The `~21 min` total
below was never a cold total: `shares` at 0.7 min in the 08-26 column is a
cache read, and 10 minutes is its real cost at the current universe size.

**Every figure below is one measured run, 2026-08-26 evening**, on 1,470
tickers. Where a step has two regimes the normal one is given and the other
is named, because quoting the wrong regime is how this table has been wrong
three times.

| step | wall clock | rows |
|---|---|---|
| `bars_daily` (batched) | 5.0 min | 5,740 |
| `bars_hourly` (batched; loop fixed `4f97d8b`) | 5.4 min | 40,615 |
| `actions` (batched + dated key `9b008c9`) | 4.0 min | 349 |
| `market` | 0.0 min | 5 |
| `shares` | 0.7 min | 236,008 |
| `earnings` (bulk calendar `647ee25`) | **0.6 min** | 1,203 |
| `indicators` (5-day, `max_workers=1`) | 1.4 min | 5,574 |
| `events` (5-day) | 1.2 min | 3,119 |
| `path_capture` (incremental) | 1.2 min | 17,117 |
| `peak_labels` | 1.0 min | 484,929 |
| `sync` (**incremental**, COPY) | **0.4 min** | 104,669 |
| **total** | **~21 min** | |

**Measured end to end 2026-08-26 19:00 PT: 20.5 minutes**, on 1,470 tickers,
against ~4h35m two days earlier. What changed, in order of size:

| | before | after |
|---|---|---|
| `earnings` | 43.5 min | **0.6** -- the Finnhub calendar is bulk and was being asked per symbol |
| `sync` | 114.2 min | **0.4** -- incremental bound, then `COPY` instead of a dict per row |
| `bars_hourly` | 54.5 min | **5.4** -- batched fetch, then three per-ticker scans removed |
| `actions` | 21.3 min | **4.0** -- batched, and the cache key now carries a date |

**A second measured run, 2026-08-28 13:36 PT, totalling 36.8 minutes** -- the
first one Task Scheduler ran rather than a hand-typed command, on the same
1,470 tickers. Recorded beside the 08-26 column rather than replacing it,
because the two disagree on exactly two steps and only one of them is
understood:

| step | 08-26 | 08-28 | rows 08-28 |
|---|---|---|---|
| `bars_daily` | 5.0 | 3.4 | 7,192 |
| `bars_hourly` | 5.4 | 3.8 | 50,743 |
| `actions` | 4.0 | **13.0** | 348 |
| `market` | 0.0 | 0.0 | 5 |
| `shares` | **0.7** | **10.0** | 235,839 |
| `earnings` | 0.6 | 0.6 | 1,179 |
| `indicators` | 1.4 | 1.7 | 6,978 |
| `events` | 1.2 | 1.7 | 3,643 |
| `path_capture` | 1.2 | 1.0 | 20,693 |
| `peak_labels` | 1.0 | 1.0 | 490,436 |
| `sync` | 0.4 | 0.5 | 107,845 |
| **total** | **~21** | **36.8** | |

**`shares` at 0.7 min is a cache read, not a measurement.** 236,008 rows at
`RATE_LIMIT_PER_SEC = 0.5` cannot complete in 42 seconds -- that is the [cache-hit
test](OPERATIONS.md#the-fetch-cache-lies-when-you-change-what-a-key-means)
applied to a row in this table. The 10.0 min figure agrees with the note that
`shares` went to ten minutes when the universe reached 1,470, so **10 minutes
is the real cost.**

`actions` at 4.0 against 13.0 is *not* explained. Its recent history is
0.3 / 4.0 / 14.7 / 13.0, and 0.3 is the known dateless-cache-key bug. Treat
it as unresolved rather than quoting either end.

Other per-step notes:

- **`cscan sync` and nightly's sync are different commands now.** The bare
  command still copies everything; nightly passes `incremental=True`, bounded
  by the **serving store's own watermark** so a Pi that missed a night is
  caught up rather than left with a hole. A full pass is still ~7.4M rows --
  run it after a rebuild or a reflash.
- **`sync` writes via `COPY` into a TEMP staging table** (`bd8cbc5`).
  Measured 78,589 rows/s against ~1,090 for the dict path. Profiling said the
  obvious suspects were wrong: the Pi was 76% idle (load 1.11 of four cores,
  SD card 15% utilised) while the workstation held 894 MB and 53.8% of *one*
  core. It was `to_dict("records")` and SQLAlchemy re-binding, not the
  network and not the database.
- **`indicators` runs `max_workers=1` in nightly** (`cli.py`). Harmless at a
  5-day window; do not read 1.4 min as what the step costs on history.
- **`bars_hourly` at 5.4 min is `_back_adjust_hourly`, not fetching.** The
  fetch is ~15 batched requests, about 30 seconds. Predicting ~2 min was
  wrong and the remainder is real per-ticker computation.
- **Indicator chunking does not appear here and should not.** It fixed the
  full-history rebuild, where 1,462 tickers held 11 GB resident. Nightly's
  `indicators` step is a 5-day window and never touched that path.
- **Three fetchers still ask one ticker at a time.** `bars_hourly` was
  batched on 2026-08-26 (54.5 min -> ~1 min); `actions` and `earnings` are in
  `BACKLOG.md`. `bars_daily` does the whole universe in 4.9 minutes by
  batching, which is the comparison that makes the point.
- **Every per-step average recorded before 2026-08-26 was measured on ~929
  tickers.** The universe is now 1,470, so scale by ~1.6 before using an old
  figure -- `shares` went from a 2.2 min average to 10 minutes on exactly
  that change, and a stale threshold caused two false "this is stuck" alarms
  in one night.

## How this table has been wrong

Three separate ways, all on 2026-08-26. Read the failure modes before
trusting a figure.

1. **The sum was never re-added.** `bars_hourly` was batched, the row was
   updated, the total stayed at ~4h35m. A session quoted it back as fact.
   **Re-add the column when you change a row.**
2. **`actions` 21.3 min was a cache miss, and 0.3 min was the bug.**
   `fetch_actions` keyed on the bare ticker with no date, so it always hit
   and fetched nothing -- 640 tickers had zero corporate actions after
   2026-07-31. Neither number described a working step. See `BACKLOG.md`.
3. **`path_capture` 41.2 min / 6.5M rows was a post-rebuild catch-up, not a
   nightly.** The `runs` history is unambiguous: normal nights are **1-3 min
   / 10-25k rows**, and the ~41 min runs follow a full backtest, which
   creates millions of events with incomplete forward windows. Throughput is
   *higher* on those (2,627/s against 285/s), so the short runs are fixed
   overhead rather than slow work. Nothing is wrong with the step.

The shared lesson: **a step has regimes, and one measurement is one regime.**
Check `runs` for the distribution before recording a number here.

## `cscan bars --daily --lookback`

`cscan bars --daily --lookback 8000`: **11 minutes for 521 tickers /
2,002,797 rows** (measured 2026-08-25). Do **not** extrapolate from a small
sample: 10 tickers took 2m37s, which predicts 2h20m and is wrong by an order
of magnitude, because `_batch_key` puts every ticker in one `yf.download`
rather than one request each. Per-ticker timing does not scale here.

## `cscan indicators`

The slow one, and **it writes nothing until it finishes** -- results are
collected across all tickers then upserted once. Querying `indicators`
mid-run returns the pre-run count, which looks exactly like a hang. Two
working runs were killed on 2026-08-25 for that reason. Pass `--workers 8`;
it defaults to 1.

## `cscan bars --hourly --backfill`

All tickers: **~4.5-5.5 hours**. Yahoo caps hourly at 60 days per request, so
backfill walks 13 sequential windows per ticker at 0.5 req/s. No incremental
path -- already-stored data does not reduce the cost.

## `cscan universe --quarter`

One quarter: **~18 seconds** on the 1,563-ticker universe, so a full
66-quarter backfill is **~20 minutes** (measured 2026-08-26, all 66 quarters
`ok`, zero failures).

**On `wivie`, 2026-11-03: 20 s** for one quarter (2026Q3, 1,431 tickers,
`runs` 08:22:49 to 08:23:09 PST). The re-stamp that followed,
`cscan events --lookback 35 --workers 3`, took **3m26s** for 21,168 rows.

- This line has been wrong twice. It said ~10s, true at an earlier universe
  size. It was then "corrected" to ~2.6 min on 2026-08-25 -- a figure taken
  while every `localhost` connect cost 130 seconds, so it measured the IPv6
  bug rather than the job.
- Use `scripts/universe_backfill.ps1` rather than a hand-rolled loop. It
  resumes (`-StartFrom 2017Q3`), times each quarter, and collects failures
  instead of dying on one bad quarter.
- **Never run it while a backtest is running** (ADR 060, see above).

## `cscan predict` (ADR 174)

**One regime, three runs, all on the workstation 2026-09-05.** Read `runs`
before quoting this: a step has regimes and one measurement is one regime.

| run | outcome | duration |
|---|---|---|
| first | failed — torch absent from the rebuilt 3.13 venv | 32s |
| second | failed — `CardinalityViolation` on the `(ticker, as_of)` key | 10m26s |
| third | ok — 3,604 rows, 242 tickers | **9m41s** |
| fourth (ADR 175, six heads) | ok — 4,264 rows, 242 tickers | **10m46s** |

The two completed runs agree at ~10 minutes, and the failure in the second
happened at the very end (the write), so both figures time essentially the
same work: two frame builds, a three-seed fit with the fold ladder, four
reliability tables, and 3,604 rows of inference.

**Almost all of it is the fit.** The job refits every run rather than
loading a pickle (ADR 174), which is what makes a fit unable to outlive the
feature code that produced it.

**Two more heads cost about a minute.** ADR 175 took the architecture from
four heads to six and the run from 9m41s to 10m46s, +11%. The trunk is
shared and unchanged, so the added work is two 192x32 output layers and
two more CRPS terms in the summed objective -- the forward pass over the
trunk, which dominates, is paid once either way.

**The `trough_ret_*` backfill is separate and cheap.** One set-based
`UPDATE ... FROM` aggregating 52.8M `path` rows onto 489,914 events: **67s**,
measured 2026-09-05. It is idempotent and only needs re-running as forward
windows close.

**An earlier draft of `CLAUDE.md` said ~50 min.** That was wrong and never
measured — it came from reading wall-clock across two overlapping
background jobs rather than from `runs`. Corrected 2026-09-05, and it is
exactly the mistake the header of this file warns about.

**`wivie` is now measured: 3.41x the workstation on this hot path**
(`scripts/cpu_bench.py`, 8 workers, ten minutes, 2026-09-08 -- steady
**0.627 units/s** against the workstation's 2.138). So `predict`'s 10m46s
projects to roughly **37 minutes** there.

**Do not apply `BACKLOG.md`'s 1.58x to `wivie`.** That figure is the Flow
X13, an 8-core 5950HS. `wivie` is an i5-7200U with **two** physical cores,
and 1.58x understates it by better than a factor of two.

The projection is arithmetic, not a measurement, and `predict` is the least
likely job to obey it: it is the one step that would use the `neural`
extra's 2GB torch wheel, whose threading does not scale the way the pandas
hot path `cpu_bench` drives does. Run the job before quoting 37 minutes.
This job is still not scheduled anywhere and stays on the workstation.
→ `BACKLOG.md`

## `cscan predict`: fitting against loading (ADR 181)

Measured 2026-09-09 on the workstation, live database, six heads:

| | wall clock | output |
|---|---:|---|
| `cscan predict` (fits) | **11m38s** | 2,074 predictions, 242 tickers |
| `cscan predict --from-artifact` | **22.8s** | 2,074 predictions, 242 tickers |

**31x.** The artifact is 3.4 MB.

The eleven minutes is training, not inference: 24 model fits per run (three
seeds, each a seven-fold inner ladder plus a final fit). The forward pass
was always milliseconds.

**Verified row by row, not by counts.** Predictions written from the
artifact were snapshotted, a full refit was run over the same events, and
the two compared across all 8,699 rows of the generation:

```
p_touch_3, p_adverse_3, ci_low, calib_n_eff   0 rows differ
max |Δ p_touch_3|                              0.000000000000000
max |Δ q50|                                    0.000000041331645
```

Every published probability is **exactly** equal. The 4e-8 on `q50` is
float32-versus-float64 rounding inside the quantile interpolation, five
orders of magnitude below the `numeric(12,6)` the column stores.

Matching counts would not have shown this. The first check was "2,074 both
times", which is satisfied by a scorer that returns the wrong numbers for
the right events.


## `cscan backtest --phase harness` (2026-09-09)

Three fixes in one morning, from unrunnable to under its historical time.

| | 2026-08-30 | before the fixes | after |
|---|---|---|---|
| events | 1,379,144 | 10,824,053 | 1,898,575 |
| workers | 8 | 2 (8 was killed) | 8 |
| load_bars | 172s | 235s | **141s** |
| load_hourly | 33s | 35s | **29s** |
| checks | 671s | 1,199s | **620s** |
| total | 11m11s | 19m58s (FAILED) | **10m19s** |
| verdict | passed | entry 2, exit 7, overlap 328 | **passed** |

**It was killed three times before any of this**, at 8 workers, then 4,
then 1 — which is where worker count stopped being the variable.

**1. `SELECT *` fetched 85 columns to satisfy 12.** Derived by reading
every `events["..."]` and `row.get("...")` in `harness.py`. Measured on a
200k sample and extrapolated: 12.3 GB wide, 2.2 GB narrow, 1.5 GB with the
text columns as categories. `test_harness_columns.py` re-derives the list
from source so the two cannot drift.

**2. Chunk size was `len(tickers) / max_workers`.** So two workers each
held *half the universe*, and raising the count shrank chunks while
multiplying concurrent copies — the effects cancelled and memory stayed
binding at any setting. Fixed at 40 tickers per chunk, which made worker
count a throughput dial: per-worker memory went 4.8 GB → 1.56 GB, and
commit free went 0.7 GB → 27.3 GB at four times the workers.

**3. Scope (ADR 187).** Proven per slice before changing anything:
`in_trade` passes all five, `in_watch` passes all five, the full table
fails. All 337 violations were in the 8.9M out-of-universe rows the
cosmetic backfill priced. Scoping also cut `load_bars` from 235s to 141s,
because the universe slices share tickers.

**The failure presented as "system is running low on memory" and was
commit exhaustion, not RAM** — 2.9 GB resident against a 70.7 GB
reservation. → `OPERATIONS.md`


## 2026-09-09, measured end to end

Everything below came off `runs` or a `time` on the command. The sync is
absent because it had not finished when this was written; quoting it from
the 2026-09-08 figure would be exactly the guess this file exists to stop.

| step | duration | note |
|---|---|---|
| `nightly`, full chain | **41m34s** | 13:15:13 -> 13:56:47 |
| ├ `bars_daily` | 3m31s | |
| ├ `bars_hourly` | 3m29s | |
| ├ `actions` | 12m53s | the longest single step |
| ├ `shares` | 10m06s | 151 of 1,463 tickers had no SEC rows |
| ├ `indicators` | 1m24s | |
| ├ `events` | 1m22s | |
| ├ `path_capture` | **2m36s** | was 1h53m on 2026-09-08 |
| ├ `peak_labels` | 4m01s | |
| ├ `predict` | 13s, **failed** | v1 artifact refused; chain continued |
| └ `sync` (incremental) | 1m20s | |
| `cscan predict --universe all` | **12m54s** | 13,090 predictions, 1,391 tickers |
| `cscan predict --universe all` (earlier) | 14m55s | 12,561 predictions |
| `cscan predict --serving` **on the Pi** | **12.7s** | 498 events, numpy only, no torch |
| `backtest --phase harness` | **10m19s** | passed; 1,898,575 events, 773 tickers |
| `pg_dump -Fc` (in container) | **8m00s** | 33 GB -> 3.57 GB |
| `VACUUM (PARALLEL 0, ANALYZE) events` | 50s | `n_live_tup` 874 -> 22,794,821 |

**`path_capture` at 2m36s is the checkpoint working.** It ran 1h53m on
2026-09-08 and was killed; those rows now carry `fwd_window_days`, so the
per-ticker checkpoint skips them. The same job, an order of magnitude
apart, purely on what was already done.

**`predict` failing for 13 seconds is the designed behaviour**, not an
incident. ADR 184 makes a stale artifact reported-and-skipped rather than
fatal, and this was its first production exercise: the guard refused a
version-1 artifact, `nightly` printed why, and the remaining steps ran.

**The Pi number is the one worth keeping.** 12.7 seconds on a Raspberry Pi
with no torch installed, having fetched a 3.5 MB artifact out of the
serving database because the local copy had been deleted. Against ~13
minutes to refit. That ratio is what ADR 181/184/185 exist for.

---

## `cscan sync`, full, 2026-09-09: five attempts and 2h48m55s

The measured number first, because the four failures are the interesting
part and it is easy to lose the answer in them.

| | |
|---|---|
| **full sync, research -> serving** | **2h48m55s**, 12,551,450 rows |
| throughput | ~1,240 rows/s end to end |

Per table, from the run's own output:

```
indicators       3,516,673
events           5,413,082
predictions         19,705
outcomes             5,986
signal_reports       3,230
benchmarks             818
cell_stats             512
runs                    66
positions                0
```

**This is the first full sync that finished since the COPY rewrite.** The
1,090 rows/s figure in the ADR is the pre-COPY parameter path and is not
comparable; the 78,589 rows/s is a single-table COPY microbenchmark and is
not comparable either. **2h48m55s over 12.5M rows across nine tables is the
number to quote** for the whole job.

### The four failures, and what each wrong diagnosis was

Worth recording in full, because the failure was the same every time and
the diagnosis was different and wrong every time.

| # | started | what happened | what I concluded | why that was wrong |
|---|---|---|---|---|
| 1 | 12:0x | killed | "the 3.5 GB scp was competing for I/O" | I had *asserted in the same message* that the transfer "didn't compete". Both cannot be true. Never measured either. |
| 2 | 13:0x | killed, alone | "so it is not the transfer -- must be RAM" | Correct that it was not the transfer. Wrong about RAM: resident was **2.9 GB** against 32 GB installed. |
| 3 | 14:31 | killed, with `chunksize=` | "the streaming fix is holding" — **said 96 seconds in** | `pd.read_sql(chunksize=)` chunks *DataFrame construction*, not the fetch. psycopg buffers the entire result set without a server-side cursor. Nothing was streaming. |
| 4 | 14:47 | killed | (same) | (same) |
| 5 | 15:19 | `DECLARE ... CURSOR FOR SET TRANSACTION READ ONLY` | syntax error, 0.07s | `stream_results` was applied to the *connection*, so it wrapped the next statement — which was the READ ONLY pragma, not the SELECT. |
| 6 | **15:22** | **ok, 2h48m55s** | | `stream_results` applied to the snapshot **after** the READ ONLY pragma. |

**The actual cause was Windows commit charge, not physical RAM.** 70.7 GB
committed against 2.9 GB resident. `FreeVirtualMemory` is the counter that
says so and I read it fifth, after spending two `wsl --shutdown` cycles on
a theory that predicted nothing.

### The pattern worth keeping

**Attempt 3 is the one to remember.** I declared the fix holding after 96
seconds of a job whose previous failures took 20+ minutes to arrive. The
observation was real and the inference was unsupported: 96 seconds of not
dying is not evidence about a memory ceiling reached at minute 20.

It then got worse. I merged that version to `main` as PR #61 — the version
I had already proven does not work — because the `stream_results` half was
still uncommitted in the working tree. Nothing caught it except `git
checkout` refusing to switch branches over a dirty file. PR #62 carries the
half that works.

Two smaller instruments lied in the same session and both are fixed:
`dump_exit=$?` captured `tail`'s exit code and reported 0 for a failed
`pg_dump`, and an earlier `scp` left 582 MB of 3.57 GB on `wivie` and
reported nothing wrong — caught only by comparing byte counts.

---

## Dropping a superseded config generation, 2026-09-10

| | |
|---|---|
| **11,954,433 events across 10 generations** | **12.6 min**, ~19,000 events/s |
| path rows cascaded | 46,228,766 (72M -> 25.9M) |
| `universe` | 1,329,446 |
| `cell_stats` / `benchmarks` / `rho_era` | 3,584 / 11,452 / 32 |

Batched at 200,000 events per transaction, run **concurrently with a torch
fit** that was reading the surviving generation. Neither job noticed the
other: the delete touched only non-live rows, and under MVCC readers never
block writers. The rate held between 17,000 and 21,000 events/s throughout.

**Two indexes are what made this 12 minutes instead of hours**, and both
were checked before starting rather than discovered afterwards:

- `path_pkey` is `(event_id, day_offset)`, so `event_id` leads and each
  cascade is an index lookup. Postgres does **not** index the referencing
  side of a foreign key automatically; without this, every deleted event
  would sequential-scan 72M path rows.
- `events` has a composite index leading with `config_hash`, so the batch
  selector seeks rather than scans.

**Deleting returns no disk.** Immediately afterwards `events` still measured
18 GB with 7.7M dead tuples and `path` 11 GB with 24.8M. `VACUUM FULL` is
the step that returns it, needs roughly the table size again in temp space,
and holds ACCESS EXCLUSIVE — so it cannot overlap the reads that the delete
itself tolerated fine.

**Budget the whole operation as delete + vacuum, not delete.** The 12.6
minutes is the cheap half.

**`wivie` is deliberately not cleaned the same way, and the Pi needs no
cleaning at all.** Serving holds only the live generation by construction
(5,413,083 events, checked 2026-09-10), so nothing superseded ever reaches
the Pi. `wivie` does hold all eleven, because its copy predates the delete
-- but the cutover re-dumps the workstation onto it, and that dump no
longer contains them. Running the delete there would be twelve minutes
spent on rows a `pg_restore` is about to replace, which is the same mistake
the migration-gap entry in `BACKLOG.md` warns about in the schema
direction.

The delete also makes that dump smaller: the 3.57 GB transferred on
2026-09-09 carried 22.8M events, and the next one carries 10.8M.

---

## The backtest was 70% single-threaded, and `copy_upsert` fixed it (2026-09-10)

**Measured on the cosmetic rebuild, like-for-like on row count:**

| chunk | writer | duration | rows |
|---|---|---:|---:|
| 6 | `upsert` | 524s | 183,308 |
| 7 | `upsert` | 586s | 190,236 |
| 8 | `upsert` | 568s | 176,760 |
| 9 | `upsert` | 608s | 183,920 |
| **10** | **`copy_upsert`** | **212s** | 184,280 |
| **11** | **`copy_upsert`** | **~224s** | — |

**2.7x, from a one-line change** to a function that already existed.

### How the bottleneck was found, since the obvious answers were wrong

More workers did nothing: 5 workers and 8 workers both produced ~9.3
min/chunk. The disk sat at **2% busy** on an NVMe, so I/O was not it
either.

Sampling the Python process count every 6 seconds showed it plainly:

```
12 12 12 12 12 12 12 12 12 | 4 4 4 4 4 4 4 4 4 4 4 4 4 4 4 ...
└──── parallel, ~54s ─────┘ └──────── serial, 8+ minutes ────────┘
```

**~30% of a chunk is parallel and ~70% is one core.** `ProcessPoolExecutor`
is created and torn down *per chunk*, so between chunks only the parent
exists -- which is also why a single CPU sample can look like a stall when
it is really the serial tail.

Amdahl's law then explains the worker result exactly: with 70% serial,
adding cores cannot help, and the NVMe was never the constraint.

### The serial tail

```text
events = pd.concat(frames)
events = add_cofire_count(events)
events = events.sort_values([...])
db_io.upsert(...)                      # <- ~370s of the ~560s
db_io.fill_event_sector_and_mcap(...)
db_io.fill_event_derived_state(...)
```

`upsert` builds a dict per row and re-binds each as parameters --
**1,090 rows/s**, profiled during the 2026-08-26 sync work, against
**78,589 rows/s** for `COPY` into a staging table. `sync` was migrated
then; `run_backtest` was not, and nobody noticed because a trade-only
chunk is ~14k rows. `--cosmetic` takes it to ~145k and the tail becomes
the job.

### Budget

| | |
|---|---|
| cosmetic full rebuild, `upsert` | ~9 hours |
| cosmetic full rebuild, `copy_upsert` | **~3 hours** |
| trade+watch only (no `--cosmetic`) | ~2h15m |

**Judge a long job by its per-chunk duration in `runs`, not by wall clock
since launch.** Dividing elapsed time by chunks completed includes startup
and ticker resolution, and it produced a 7.5 min/chunk estimate against an
actual 2 min early in this same session.

---

## The `wivie` cutover, end to end (2026-09-10)

Moving the rebuilt research generation from the workstation to `wivie`.
**~24 minutes total**, against a `SETUP.md` note that said to expect
"hours rather than minutes".

| step | measured | notes |
|---|---|---|
| `pg_dump -Fc -Z 6` | **6m24s** | run *inside* the PG16 container; 26 GB -> **2.67 GB** archive |
| `scp` to `wivie` | **3m58s** | over the workstation's Wi-Fi, concurrent with a live sync to the Pi |
| `pg_restore -j 2` | **13m26s** | exit 0, **zero error lines**, 21,649,682 events |
| `ANALYZE VERBOSE` | **7s** | all six large tables |

Measured while `cscan sync` was streaming to the Pi over the same Wi-Fi,
so these are contended numbers, not best case.

### Why the old estimate was wrong, and why the new ones are shaped oddly

**`SETUP.md` inferred "hours" from wivie's two physical cores and a 33 GB
database. Neither input held.** Research is **26 GB** after the sweep
cleanup took `path` from 11 GB to 4.7 GB, and `-j 2` against a 2.67 GB
archive is not core-bound in the way the guess assumed. The figure had
never been measured.

**`ANALYZE` does not scale with table size.** Seven seconds across
34.9M `path` rows and 21.7M `events` rows is not a fluke: it samples
30,000 rows per table at the default statistics target. Budgeting it like
`VACUUM FULL` -- which *does* scale -- overestimates it by two orders of
magnitude. **Never skip it after a restore**, though: a PG16 dump carries
no statistics and `pg_restore` does not analyze, so the machine comes up
with none at all. -> `OPERATIONS.md`

**Compress on the side that holds the data, not the side that wants it.**
With `-Fc`, `pg_dump` compresses *client-side*. Running it on `wivie`
against the workstation would have pulled the full uncompressed 26 GB
across Wi-Fi; running it in the container and copying the archive moved
**2.67 GB**, about a tenth. The version constraint pointed the same way:
the archive must be written by **pg_dump 16** for `wivie`'s
**pg_restore 17** to read it, and the reverse does not work (ADR 164).

### A fourth way this table has been wrong

The three failure modes above are about recorded numbers. This one is
about predicted ones. Three estimates made on 2026-09-10 all ran high:

| predicted | actual | what it was extrapolated from |
|---|---|---|
| scp ~35 min | **3m58s** | a throughput sample taken before the transfer ramped |
| restore "hours" | **13m26s** | a core count |
| `ANALYZE` 10-20 min | **7s** | a table size |

**Each substituted a proxy for a measurement of the operation itself.**
The shared lesson from the other three entries applies unchanged: one
measurement is one regime, and a proxy is not even that.

---

## `cscan nightly` on `wivie`, the first two runs (2026-09-10)

The cutover run. **Run 1 failed; run 2 completed in 27m27s.** Both are
recorded because they are different regimes and quoting either alone
misleads.

| step | run 1 (cold) | run 2 (warm) | rows (run 2) |
|---|---:|---:|---:|
| `tickers` | 1s | 0s | 503 |
| `bars_daily` | 428s | **254s** | 4,360 |
| `bars_hourly` | 275s | 276s | 30,431 |
| `market` | 3s | 0s | 5 |
| `actions` | 820s | **192s** | 449 |
| `shares` | 1,591s | **54s** | 237,708 |
| `earnings` | 30s | 30s | 1,190 |
| `indicators` | 92s | 87s | 4,231 |
| `events` | **failed 3s** | **158s** | 2,266 |
| `path_capture` | — | 112s | 28,938 |
| `peak_labels` | — | 199s | 986,410 |
| `predict` | — | failed 23s | 0 |
| `sync` | — | 260s | 148,647 |
| **total** | died at 54m | **27m27s** | |

### The cold/warm split is the whole story, and it is not the machine

`wivie` has two physical cores against the workstation's many, so the
obvious reading of run 1 is "the laptop is slow". **That reading is
wrong**, and run 2 is the refutation: `shares` fell **1,591s -> 54s** and
`actions` **820s -> 192s**, 29x and 4.3x, with no code or hardware change
between them. Only the fetch cache differed -- `data/cache` was 3.5 MB at
the start of run 1 and is not carried by a database dump, so every
fetcher was a cold miss.

Steady-state `wivie` is close to the workstation. Quote **run 2**.

This also re-frames the workstation's own figures. `CLAUDE.md` budgets
`actions` at 4 min and already warns that `shares` at 0.7 min "is a cache
read, and 10 minutes is its real cost". Run 1's `shares` at 26.5 min is
the honest **fully cold** number that nothing had measured before.

### `predict` did not run, and the reason is a gap not a slowdown

`skip predict: no artifact at data/model/predictor.npz`. A database dump
carries no files, so a cut-over machine has no artifact -- and nothing on
the nightly path calls `artifact.fetch()` to pull the published one out
of serving's `model_artifact`. Copying the file by hand fixed it; the
artifact then loaded at a *different* HEAD (`fda17f9` fit, `90e8dc7`
running) because ADR 186 keys staleness on a design fingerprint rather
than the sha. → `BACKLOG.md`

### Budget

**~27-30 min warm, ~55 min on a machine with no fetch cache.** The first
run on any new box pays the cold penalty once.

## `cscan sync` — the predictions read now joins `events` (2026-09-20)

Slot-keyed adoption (ADR 197) resolves each prediction's serving `event_id`
through the research event it links to, so the predictions `SyncTable`
left-joins `events` on `e.id = p.event_id`. `events` is millions of rows, and
a full sync was killed once by the Windows low-memory reaper for reading
`events` whole, so the plan was measured before the first full sync.

`EXPLAIN (ANALYZE, BUFFERS)` against `wivie`'s research store, read-only,
with `cursor_tuple_fraction = 0.1` to match the named cursor `run_sync`
streams through:

| | value |
|---|---|
| plan | Nested Loop Left Join, Index Scan on `events_pkey` |
| rows | 36,303 predictions, 36,303 index probes |
| buffers | 125,506 hit, 31,639 read |
| execution | **186 ms** |

No sequential scan of `events`, and the result streams in chunks as before,
so the join adds neither client memory nor meaningful time.

## `cscan events`, 8.6x serial and 16.6x parallel (2026-09-22)

Measured on `capitalscan_hist` with `scripts/hist/rerun-2026-09-22/events_bench.py`, which
times the command **and** fingerprints what it wrote: every column a change
could plausibly alter except provenance (`run_id`, `git_sha`,
`created_at`). A speedup that moves one number fails there instead of
passing on wall clock alone.

**20 tickers, 2002–2026, 52,683 rows, sha `bafaf852fc869334` every run:**

| | seconds | vs original |
|---|---:|---:|
| original | 337.9 | — |
| serial | 39.4 | **8.6x** |
| `--workers 8` | 20.3 | **16.6x** |

**5 tickers, 19,850 rows, sha `e6c4958fb12ee9bf` every run:**

| | seconds |
|---|---:|
| original | 120.9 |
| serial | 15.9 |
| `--workers 4` | 13.3 |

**Parallelism does nothing at five tickers** (13.3 s against 15.9 s): spawn
startup and each worker's own reads are most of the run at that size. The
gain appears at twenty. This is why `--workers` defaults to 1 — the
nightly's five-day window over a few hundred tickers is the small case, not
the large one.

**The three serial wins, from `py-spy`, in order of size.** The worker sat
at 105% of one core with no active Postgres query in 60 samples over five
minutes, so this was never an IO problem:

1. `in_trade`/`in_watch` masked and sorted the whole `universe` frame per
   bar — 106,275 rows scanned twice for every bar. Now one bisect index per
   ticker (`core.universe.membership_for`).
2. `bar[field] = ...` on a new label took pandas' missing-key insert path:
   **17.0 s of a 48.6 s two-ticker profile across 24,832 calls.** Now one
   vectorised pass per ticker.
3. The prior indicator row was found by scanning every indicator date per
   bar. The dates are sorted, so it is a bisect.

**The parallel path needed the parent's reads moved.** Workers read their
own slices; leaving the parent's full-window reads in place paid for the
window twice and held 8 workers to **1.3x**. They now live inside the
serial branch.

A wrong lead, so nobody re-runs it: an `events.run_id` index built on the
hist store (18 s) changed nothing — the chunks after it took 1,128 s and
1,180 s.

## `cscan nightly` on `wivie`, eight consecutive nights (2026-09-23)

The budget in `CLAUDE.md` read **42m27s** from a single 2026-09-15 run.
That figure was one night and one shape. Measured from `runs` across the
eight nights to 2026-09-23, span from the first step's `started_at` to the
last step's `finished_at`:

| day | steps | first start | last end | total |
|---|---:|---|---|---:|
| 2026-09-23 | 16 | 13:15:16 | 14:05:07 | **49.9 min** |
| 2026-09-22 | 16 | 13:15:16 | 14:06:06 | 50.8 |
| 2026-09-21 | 16 | 13:15:41 | 14:06:40 | 51.0 |
| 2026-09-20 | 13 | 13:15:17 | 13:58:09 | 42.9 |
| 2026-09-19 | 13 | 13:15:17 | 13:56:41 | 41.4 |
| 2026-09-18 | 15 | 13:15:46 | 14:04:52 | 49.1 |
| 2026-09-17 | 15 | 13:15:46 | 14:04:44 | 49.0 |
| 2026-09-16 | 15 | 13:15:27 | 14:04:28 | 49.0 |

**The two short nights are a different shape, not a faster run.** They
carry 13 steps against 16. Compare within a step count or the number means
nothing -- which is exactly how the 42-minute budget came to describe a
50-minute job.

**Steady state at 16 steps is 49.9-51.0 min**, a 1.1-minute spread across
three nights, so this one is unusually well behaved for a figure in this
file.

**Where the time actually goes** (2026-09-23, minutes):

| step | min | | step | min |
|---|---:|---|---|---:|
| `actions` | **13.7** | | `backtest` | 2.9 |
| `shares` | **10.1** | | `path_capture` | 2.1 |
| `bars_hourly` | 4.6 | | `events` | 2.0 |
| `bars_daily` | 4.3 | | `predict` (score) | 1.5 |
| `sync` | 3.1 | | `indicators` | 1.4 |
| `peak_labels` | 3.0 | | `earnings` | 0.5 |

`actions` and `shares` are **47% of the run between them**, and neither has
ever been optimised. Every step anyone has tuned is in the bottom half.

**Two changes land on this baseline:**

- `events` 3.5 -> 2.0 min, the 2026-09-22 speedup arriving on the schedule.
- `peak_labels` 3.0 -> **~8 min** from 2026-09-23 (ADR 200): the population
  widened from 495,730 to 828,627 events, and the run that did it took
  **8m22s for 1,657,254 rows** -- though that one also swept history in a
  single pass, so steady state should sit under it. **Unmeasured at time of
  writing**; the 13:15 run on 2026-09-24 is the first clean measurement.

So expect **~55 min** and confirm rather than quote it.

---

## `actions` and `shares` after `fetch_ledger` (2026-09-28)

The two steps that were 47% of the nightly (above) were measured, fixed and
re-measured. Cause and fix: BACKLOG "`actions` and `shares` stop repeating
per-ticker fetches", migration `c3e7a9d15f40`.

| step | 2026-09-27 (ledger filling) | 2026-09-28, four runs |
|---|---:|---:|
| `actions` | 13m40s | **3m28s to 3m58s** |
| `shares` | 10m09s | **16.9 s to 18.9 s** |

About **20 minutes off every run** of the chain. ADR 203 runs it twice a
day, so roughly 40 minutes of daily machine time. The first night after
deploy pays the old cost once, because that is the run that fills the
ledger; do not read it as the new baseline.

**Refit on `wivie`, second measurement:** 27 min for `cscan predict
--publish` (ADR 204, 2026-09-28, 21:34 to 22:01 PT, 149,380 training rows),
against 30m54s inside the 2026-09-26 weekly.

## `cscan nightly` on `wivie`, the weekly rhythm (2026-10-03 to 2026-11-02)

Two steps follow the week, not the day. Measured from `runs`.

**The `next_open` backtest peaks on Fridays.** The 13:15 run's backtest step
resolves `next_open` positions that have reached their hold limit, capped at
`_NEXT_OPEN_BACKTEST_TICKER_CAP = 40` tickers (OPERATIONS 2026-09-15). Only
`cscan backtest` writes those rows, so the positions the Saturday weekly
leaves open all reach their limit the following Thursday and Friday:

| day | tickers | minutes | rows |
|---|---:|---:|---:|
| Friday (10-02, 10-09, 10-16, 10-23, 10-30) | 40, the cap | 24 to 26 | 116,508 to 132,208 |
| Thursday (10-08, 10-15, 10-22, 10-29) | 5 to 10 | 5 to 7 | 16,516 to 27,288 |
| other days | 1 or 2 | 3 | ~5,000 |

Each selected ticker's whole history is re-backtested, about 2,900 rows and
36 s per ticker. The 23-minute step on 2026-10-02 that looked like a fault
was the first of these. Tickers past the cap wait one more night or for the
weekly.

**The Sunday sync carries the weekly.** The weekly relabels most of the
generation and does not sync, so the next 13:15 nightly ships it:

| weekly | Sunday sync | rows |
|---|---:|---:|
| 2026-10-03 | 124 min | 1,440,167 |
| 2026-10-10 | 42 min | 528,000 |
| 2026-10-17 | killed at the 4 h cap, then 148 min on Monday | 2,449,227 |
| 2026-10-31 | 188 min | 1,482,213 |

On 2026-11-01 the whole chain took 3h36m against `RuntimeMaxSec=4h`. The
2026-10-18 kill and why its retry was skipped are in OPERATIONS.md.

## `VACUUM FULL` after the skip-unchanged fix (2026-11-18)

One pass per table, `VACUUM (FULL, ANALYZE)`, after PR #170 stopped the
rewrites that made the bloat.

| table | Pi | `wivie` | workstation |
|---|---|---|---|
| `events` | 10 GB -> 7.6 GB, 58m15s | 22 GB -> 13 GB, 7m58s | 15 GB -> 13 GB, 6m01s |
| `indicators` | 2.4 GB -> 1.9 GB, 7m52s | 1.9 GB -> 1.9 GB, 37s | 31s |
| `bars` | 1.8 GB -> 1.2 GB, 4m44s | 2.0 GB -> 1.7 GB, 34s | 27s |
| `path` | not on serving | 4.9 GB -> 4.7 GB, 68s | 44s |
| whole store | 15 -> 11 GB, 71 min | 31 -> 22 GB, 10.5 min | 23 -> 22 GB, 7.8 min |

The Pi's SD card runs `events` about 7x slower than `wivie`'s SSD.

## Workstation refresh from `wivie` (ADR 217)

**The fifth hand run, 2026-12-13: about 41 minutes.** Dump on `wivie` 4m11s
(4.1 GB, gzip level 1, `-j 4`), copy 28m35s, restore 7m58s (`-j 4`),
`VACUUM (PARALLEL 0, ANALYZE)` 38 s. The four before it took 35 to 45
minutes, the copy 27 to 30 of them every time (OPERATIONS).

**The copy is bound by Cerritos's upload**, about 20 Mbit/s: the workstation
in San Jose reaches `wivie` through Tailscale, so neither SSD nor either
machine's Wi-Fi (wivie sends at 234 Mbit/s, the workstation 780) sets it.
Fewer bytes is the only lever. On `events`, `path` and `bars` together,
2026-12-13: gzip level 1 3,735,773,245 bytes in 222 s, zstd level 3
3,066,233,829 bytes in 221 s, 18% smaller for the same dump time. zstd
level 9: 2,665,946,778 bytes in 512 s, 400 MB less than level 3 for 291 s
more of dumping, which saves only about 167 s of copying at 2.4 MB/s. The
automated refresh uses zstd level 3.

**The first automated run, 2026-12-13** (interrupted on purpose, OPERATIONS):
dump on `wivie` 250 s for 3,585,532,369 bytes (zstd level 3, 17% under the
manual run's 4.32 GB), copy about 25 minutes over three attempts (the last
1,237 s for 28 of 36 files), restore 454 s, verify 11 s, compare 28 s,
vacuum 34 s, swap and grants under a second, headless review 87 s. About 45
minutes of work without the interruptions.

## `cscan vendor-audit` (ADR 216)

**First full run through the command on `wivie`, 2026-12-09: 7m31s**
(`runs`, 13:47:01 to 13:54:32 PST, by hand after the 13:15 nightly): 1,462
tickers in 15 batches of 100, 6,118,018 stored closes. Memory stays at one
batch. The 2026-12-08 hand audit took about the same, 7 minutes of
fetching and 40 seconds of comparison, holding all 6,360,510 vendor rows at
once (OPERATIONS). Six tickers on the workstation, 2026-12-09: 9.2 s end to
end. The scheduled slot is the first Sunday of each month at 03:00 PT.

## `cscan bars --5m` and the nightly `bars_5m` step (ADR 218)

**The backfill on `wivie`, 2026-12-13: 24m47s** (`runs`, 05:24:40 to
05:49:27 PST): 1,441 tickers, Yahoo's whole 59 days, 4,474,645 rows written
100 tickers at a time. About one ticker a second, one core, 1.6 GB of
`wivie`'s 7.8 GB in use. The table came to 672 MB, 157 bytes a row with its
key: about 109,000 rows and 17 MB a session, so about 4.3 GB a year.

**A run with nothing new to fetch: 26.5 s**, the same morning, for the ten
tickers still incomplete (OPERATIONS), with the other 1,431 skipped.

**The nightly's daily fetch, measured** (`runs`, 13:15 PT chains): **5m02s**
for 110,266 rows on 2026-12-14 and **4m55s** for 110,362 on 12-15, 1,434
tickers a session, against the 3 minutes estimated from 200 tickers on the
workstation. The premarket chain tops up the few late bars in 25 to 28 s.
The 19:00 chain skips it.

## The nightly listing check (2026-12-15)

**35 s for 1,432 active tickers**, measured from the workstation the day it
was built: 15 batch quote requests paced at `RATE_LIMIT_PER_SEC` (0.5), so
the limiter is nearly all of it. Expect about the same on `wivie`, where
the network is the same.

## `cscan backup` (ADR 206)

**On `wivie`, 2026-11-04: 1m20s**, the first run, started by hand at 03:24
PST: a 27.0 MB dump of the seven tables and 54.1 MB of hourly bars
(2,696,165 rows), both copied to the Pi over the LAN and checked by size.
The scheduled slot is 16:30 PT daily.
