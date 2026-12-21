# RESULTS.md

Every result gets recorded here with its `run_id`, **including null results** (ADR 033).

This file exists so that a null result is a recorded finding rather than a conversation that never happens. A project reporting "I tested this rigorously and found no edge, here is the infrastructure that proved it" is stronger than a suspiciously profitable backtest.

**Rules for this file**

- Append, never edit a past entry. Corrections go in a new entry referencing the old one.
- Every quantitative claim cites a `run_id`.
- Every reported rate carries `n_eff` and a confidence interval.
- Negative and inconclusive results are recorded with the same detail as positive ones.
- Holdout is evaluated **once**, at the end, and the result is published whatever it says.

---

## Template

```markdown
### <YYYY-MM-DD> — <short title>

- run_id:       <run_id>
- git_sha:      <sha>
- config_hash:  <hash>
- split:        train | validate | holdout
- universe:     <n tickers>, <date range>

**Question**

<what this run was meant to answer, in one sentence>

**Method**

<config in one paragraph: signal, entry kind, exits, target, stop>

**Result**

| Cell | n | n_eff | p_hit | baseline | edge | CI | q |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

**Benchmarks**

| Arm | Total ret | Sharpe | Max DD | Deployed | Cap. eff. |
|---|---|---|---|---|---|
| Buy and hold | | | | 100% | |
| Random entry (200 reps, mean) | | | | | |
| Signal entry | | | | | |

**Interpretation**

<what this does and does not support>

**Follow-up**

<what to run next, or none>
```

---

## Phase 1 — Data and detection

### Phase 1 gate — 2 of 4 criteria PASS, 1 does not reproduce, 1 not implemented

**Measured 2026-08-06** against the live research database. Written for the
first time on that date: Phase 1 was asserted passed in `BUILD.md` (Session 6)
with no gate table behind it, and this table is what that assertion looks like
when checked. Criteria are `TESTS.md` §10, Phase 1, verbatim.

| Criterion | Result | Evidence |
|---|---|---|
| `cscan scan --ticker TSM --start 2026-07-01 --end 2026-07-30` returns the 2026-07-29 event with correct %B and %K | **DOES NOT REPRODUCE** — see below | Command prints `no events found`. The event itself is correct in `events`: `confluence_low`, `bb_pctb = 0.110081`, `k_full = 21.991916` |
| All golden fixtures pass | PASS | `uv run pytest capitalscan/tests/golden` — 3 passed, 1 skipped (`test_external_reference.py`, awaiting the hand-filled CSV per ADR 086) |
| Zero nulls in indicators after 2010-01-01 | PASS as qualified by ADR 040 | 929 null-bearing rows past the 272-bar warmup out of 2,380,441; all in AMCR and SW, all frozen-price runs |
| Random-walk null test passes | PASS at the label layer; cell layer awaits Phase 4 | `capitalscan/tests/unit/test_random_walk_null.py`, 9 tests, written 2026-08-06. Numbers below |

**Why the scan gate does not reproduce.** `compute.scan` filters on the
`capitalscan.default_config_hash` GUC (the same one `v_events` reads —
invariant 5b forbids a second config-selection mechanism). The GUC is set at
the database level to `1835688bf7d760ba`, correctly: that is
`config_hash(Config())` for today's defaults, pinned by
`test_default_config_hash_is_pinned`.

The gap is history, not wiring. The default config changed on 2026-08-05 —
`UniverseParams.min_mcap_usd` 100e9 → 30e9 and the new
`SignalParams.stoch_source` field — which moved the default hash from
`3e598c59e7d71eae` to `1835688bf7d760ba`. No backtest has run under the new
hash, so `1835688bf7d760ba` holds only what the live `events` and `poll` jobs
have written since: **109 events, 2026-07-31 to 2026-08-06**. Everything
older, including the entire Phase 3 run of record, sits under the previous
hash and is invisible to `cscan scan`.

So the criterion is unmet for a mundane reason (no backtest since the config
moved), not a detection defect. Two consequences worth stating:

**`3e598c59e7d71eae` is no longer reachable from any config.** Reverting
`min_mcap_usd` to 100e9 yields `a6c54c878368cd29`, not the old hash, because
`stoch_source` is now part of the hashed dataclass shape and cannot be removed
without deleting the field. Any plan that says "re-run the backtest for
`config_hash=3e598c59e7d71eae`" cannot be executed as written — a full backtest
today writes `1835688bf7d760ba`. The Phase 3 run of record is frozen evidence
from here on, not a target you can append to.

**`cscan scan` recovers as soon as a full backtest runs under the current
config**, which is also what the Phase 4 statistics need. No code change is
required for this criterion; a run is.

**Resolved 2026-08-08 (measured 2026-08-09).** The run this section was
waiting for happened: `backtest_20260808T123636_22fdc650` wrote **621,976
events under `1835688bf7d760ba`, spanning 2010-01-05 to 2026-08-07**, across
590 tickers. The "109 events, 2026-07-31 to 2026-08-06" figure above is
superseded and was already stale when read on 2026-08-09; it is left in place
per this file's own no-deletion convention. The GUC is on
`1835688bf7d760ba`, that hash now holds a full-history event set, and
`cscan scan` serves it. **Criterion met.**

**ADR 097's brief interruption, recorded so the residue is explainable.**
ADR 097 (2026-08-08) added `SplitParams.max_lookback_days`, moving the
default hash to `4630b12a84ff52de`; the nightly chain picked it up the same
day and `events_20260809T173928_c19cc671` wrote 299 rows under it. The ADR
was reverted on 2026-08-09 once its 756-day window was found to floor at
2024-07-14, behind every split boundary, producing holdout-only event sets
(all 299 of those rows carry `split_key = 'holdout'`). See ADR 097 for the
full reasoning. The default hash is back to `1835688bf7d760ba`, no GUC
change was ever applied, and no backtest ever completed under the withdrawn
config.

Residue: those 299 events under `4630b12a84ff52de` are the only rows under a
hash no current config can produce. They serve nothing and are safe to
delete.

**What `runs.duration` measures for a backtest, and what it does not
(2026-08-09).** `runs` rows for `job='backtest'` sit at 20-38 min for a
full-universe run (`backtest_20260808T123636_22fdc650` 35m52s,
`backtest_20260807T041712_4e7e5de8` 38m01s, `backtest_20260802T183304_6b1c5b52`
19m34s). **Those are write-phase durations, not job durations.**
`cli.py::backtest` closes its `with ingest.run_job(...)` block before calling
`run_harness`, so the Phase 3 harness runs entirely outside the timed region
and is recorded nowhere.

This reconciles with CLAUDE.md's 2h48m rather than contradicting it: ~20-38 min
of write phase plus the ~2h28m single-threaded harness. A session on 2026-08-09
read these durations as whole-job timings, told the user the backtest takes ~36
minutes, and edited CLAUDE.md accordingly. Both were wrong and are reverted.
The lesson is narrow and worth keeping: `runs` bounds the job's *instrumented*
region, and for `backtest` that region excludes the most expensive step.

`cscan weekly` is the exception that makes the confusion easy — it calls
`run_backtest` and deliberately skips the harness (`cli.py::weekly`), so its
~36 min really is the whole job. `backtest_20260808T123636_22fdc650` carries
`params->>'trigger' = 'weekly'`, which is how to tell the two apart.

**Random-walk null and recovery, measured 2026-08-06.** 50 synthetic tickers,
2,500 days, driftless in log space, σ = 30% annual, run through the real
`core.returns.path_for_event` and `research.path_queries` code. 6,250
non-overlapping 10-day windows.

| Check | Analytical | Measured | Verdict |
|---|---|---|---|
| Reachability symmetry, log-symmetric barriers (+5% / −4.7619%) | 0 | 0.11pp gap | PASS |
| Reachability vs continuous-monitoring bound | ≤ 0.4143 | 0.3240 up, 0.3251 down | PASS (one-sided) |
| P(terminal > 0), no drift | 0.5000 | 0.4986 | PASS, 0.14pp |
| P(terminal > 0), μ = 30% annual drift injected | 0.5789 | 0.5813 | PASS, 0.23pp (gate is 1pp) |

**The naive version of this test was wrong and would have passed.** The first
draft asserted `P(+5%) == P(−5%)` and measured a 1.79pp gap, which a 2.5pp
tolerance swallowed. That gap is real arithmetic, not a defect: a driftless
walk is symmetric in *log* price, and `log(1.05) = 0.04879` while
`|log(0.95)| = 0.05129`, so the −5% barrier sits 5% farther away and is
genuinely touched less often. Comparing log-symmetric barriers instead drops
the gap from 1.79pp to 0.11pp and lets the tolerance tighten from 2.5pp to
1.5pp — so the whole budget now covers real bugs rather than a known effect.
`test_percent_symmetric_barriers_are_biased_by_the_amount_theory_predicts`
pins the trap so it cannot be reintroduced.

**What is still missing.** DESIGN §6.13 states the null at the *cell* level:
the fraction of cells at `q < 0.05` must not exceed 5%. That needs
`cell_stats`, BH correction, and q-values, none of which exist yet. The tests
above cover the layer those cells will be built from, which is where a
look-ahead or sign bug would originate. Phase 4 extends the same generator
(`research/synthetic.py`) to the cell layer. (DESIGN numbers this section
§6.13; `TESTS.md` and `BUILD.md` cite it as §6.12.)

**Why 929 rows are null and that is correct.** ADR 040's enforcement is "zero
null values in every indicator column on or after 2010-01-01 *for any ticker
with continuous coverage*." Splitting the 39,149 null-bearing rows at each
ticker's own 272nd bar: 38,220 are inside warmup (post-2010 IPOs and re-listed
tickers, exactly what the qualifier covers) and 929 are past it. All 929 are
AMCR (509) and SW (420), and all are `bb_pctb` and `k_full` — the two
indicators with a range in the denominator. Both tickers carry long runs of
identical OHLC (AMCR: `high = low = close = 45.7500` for all 14 sessions of
2014-03-10..2014-03-27), which makes Bollinger width and the stochastic range
exactly zero. A null is the correct output there under invariant 4; a filled
value would be fabricated. These are the rows already flagged
`identical_close_run` in `bar_rejects` (9,894 flags).

### Backfill record

**2026-08-02, measured against the live research database, HEAD `455d64b`.**

The 51-ticker Session 7 dry run above never became the production backfill.
The state below supersedes it — every figure is a `SELECT` against the
research database, shown alongside its query so it can be re-run.

**Ticker registry**

```sql
SELECT count(*) FROM tickers;
```

711 tickers registered (`data/universe_union.csv`, ADR 055).

**Bars ingested**

```sql
SELECT interval, count(*) AS bars, count(DISTINCT ticker) AS tickers,
       min(ts), max(ts)
FROM bars GROUP BY interval ORDER BY interval;
```

| Interval | Bars | Tickers | Range |
|---|---|---|---|
| `1d` | 2,900,865 | 615 | 2005-10-11 .. 2026-07-31 |
| `1h` | 2,069,250 | 605 | 2024-08-06 .. 2026-07-31 |

615 of the 711 registered tickers have any daily bars at all.

**`bar_rejects`, by rule and severity**

```sql
SELECT rule, severity, count(*) FROM bar_rejects
GROUP BY rule, severity ORDER BY count(*) DESC;
```

| Rule | Severity | Count |
|---|---|---|
| `price_below_min` | flag | 30,493 |
| `zero_or_null_volume` | flag | 18,565 |
| `identical_close_run` | flag | 9,894 |
| `large_unexplained_return` | flag | 526 |
| `insufficient_history` | flag | 22 |
| `unexplained_split_like_move` | reject | 11 |
| `large_return_explained_by_split` | flag | 3 |
| `open_outside_range` | reject | 1 |

59,515 rows total. Only two rules ever reach `reject` severity (12 rows
combined); everything else is a `flag`, logged per invariant 4 rather than
silently dropped or filled.

**Coverage gaps — dropped tickers**

```sql
SELECT is_active, delisted_on IS NOT NULL AS has_delisted_date,
       first_bar IS NOT NULL AS has_first_bar, count(*)
FROM tickers t
WHERE NOT EXISTS (SELECT 1 FROM bars b WHERE b.ticker = t.ticker)
GROUP BY 1, 2, 3 ORDER BY 4 DESC;
```

96 registered tickers have zero rows in `bars`. All 96 are `is_active = false`
(delisted/acquired historical constituents — e.g. `ABMD`, `ADS`, `AKS`,
`ALXN`, `ANR`, `ANSS`, `ARG`, `ARNC`, `ATVI`, `AYE`, `BXLT`, `CCR`, `CDAY`,
`CERN`, `CMCSK`, `COG`, `COV`, `CPGX`, `CTLT`, `CVC`, `CXO`, `DAY`, `DFS`,
`DISCK`, `DISH`, ...). None has a `delisted_on` date recorded, so the reason
they were never fetched is not stored anywhere — worth a follow-up rule if a
future backfill needs to distinguish "delisted before the data source's
coverage" from "fetch never attempted."

19 of the 96 have a `first_bar`/`last_bar` populated on `tickers` (e.g.
`CPWR`: `first_bar=2009-01-02`, `last_bar=2026-07-30`) despite having no rows
in `bars` — those two columns on `tickers` are stale relative to the actual
`bars` content for this subset and should not be trusted as a coverage proxy
on their own.

**Known open data-quality items, not corrected as part of this documentation
pass:**

- 17 tickers (`KLAC`, `BKNG`, `CRWD`, `TPL`, `AMCR`, `BNY`, `CVNA`, `NOW`, and
  others) carry hourly bars on a different split-adjustment basis than their
  daily bars — exact split-factor ratios (e.g. BKNG ~25:1, KLAC ~10:1). A
  fix to reject the mismatch at ingestion is committed; the repair refetch
  for the 17 affected tickers' hourly history has not run yet.
- `BNY` has no split row in `corporate_actions`, so back-adjustment cannot
  repair its hourly/daily mismatch even after a refetch.
- Two `BRK-B` shares filings (2009-2010, ~1.1B shares) look like Class A
  share counts filed under the Class B ticker — implausible against BRK-B's
  contemporaneous price, and not caught by the shares-outstanding
  plausibility guard because the values sit inside its bounds.

### Indicator verification

*(Append after the external reference check. Five dates × two tickers, computed vs external, max deviation.)*

### Data quality updates — 2026-08-03

**BNY hourly bars pruned.**

```sql
SELECT count(*) FROM bars_bny_hourly_bad_20260803;
SELECT interval, count(*) FROM bars WHERE ticker = 'BNY' GROUP BY interval;
SELECT max(high)/min(low) AS daily_range_ratio FROM bars WHERE ticker = 'BNY' AND interval = '1d';
```

2,888 hourly rows deleted and backed up to `bars_bny_hourly_bad_20260803` (row
count confirmed against the live table). `bars` now holds zero hourly rows
and 5,233 daily rows for BNY, both confirmed by direct count. The feed
showed a flat $9.30-11.10 band for roughly 18 months against a ~$95 daily
price, with a continuously drifting mismatch that ruled out a missing
split, then a hard jump to match daily on 2026-05-22. Diagnosed as a
wrong-instrument or stale-feed defect on the vendor's side. Symbol reuse
was investigated and refuted: BNY's daily high/low range ratio measures
10.6069x, a normal single-instrument range with no discontinuity. No fix
available in this codebase. BNY's 5,233 daily bars are intact and sound
(confirmed above; separately, the default-config sweep cell shows BNY
contributes 0 priced hourly-entry-kind events, see below).

**Double-adjustment defect found and fixed (`d33aaa5`).**

The original hourly split back-adjustment assumed Yahoo never adjusts
hourly bars. In fact Yahoo pre-adjusts a window of 1-41 sessions
immediately before each ex-date, and the code divided those bars again,
corrupting them. Verified on ANET: split ex_date 2024-12-04, the reject
window runs 2024-10-07 through 2024-12-03 (41 sessions, source:
`docs/sessions/session-9-backtest/hourly-residual-diagnosis.md`)
— a contiguous block ending exactly one day before the split, with
discrepancies landing at exact split multiples: ANET `99.87 / 24.9675 =
4.0004`, NFLX `117.914 / 11.79 = 10.0012`.

**Residual hourly/daily mismatch after the repair refetch, measured
directly.** A day-gap check (day present in `bars` daily but absent from
hourly) was tried first and produced spurious results — see the note at
the end of this subsection. The metric that actually finds the defect
described here is a **value mismatch**: for each ticker-day, compare that
day's hourly `max(high)` to the daily bar's `high`. A large ratio means
the hourly bars for that day are still on the wrong scale even after the
refetch.

```sql
WITH h AS (SELECT ticker, ts::date d, max(high) hhi FROM bars
           WHERE interval='1h' GROUP BY 1,2)
SELECT h.ticker, count(*) AS bad_days FROM h
JOIN bars b ON b.ticker=h.ticker AND b.ts::date=h.d AND b.interval='1d'
WHERE h.hhi/b.high > 1.5 OR h.hhi/b.high < 0.667
GROUP BY 1 ORDER BY 2 DESC;
```

| Ticker | Bad days |
|---|---|
| DD | 22 |
| PANW | 7 |
| SBNY | 2 |
| CVNA | 1 |
| ANET | 1 |
| CRWD | 1 |
| TSCO | 1 |
| NOW | 1 |
| BKNG | 1 |
| FAST | 1 |
| AMCR | 1 |
| ETR | 1 |
| TPL | 1 |
| NFLX | 1 |
| KLAC | 1 |
| ORLY | 1 |
| IBKR | 1 |

17 tickers, 45 bad days total. This is the same 17-ticker group named
under "Known open data-quality items" in the Backfill record above
(`KLAC`, `BKNG`, `CRWD`, `TPL`, `AMCR`, `CVNA`, `NOW`, and others), minus
`BNY` (its hourly table is now empty, so it cannot appear in this query)
and with `PANW` and `SBNY` now named explicitly. **DD carries 22 bad
days, the worst of the 17** — the repair refetch did not close DD's
mismatch.

*A day-gap query was run first and reported here in error, then
withdrawn.* It compared, per currently-hourly-tracked ticker, which of
that ticker's own daily-bar trading days had no matching hourly day at
all, and returned only `INFO` (32) and `NFX` (7), with `DD` at zero. Those
two tickers and their counts do not reproduce under the value-mismatch
query above and were never independently traced to a cause — most likely
the day-gap query's boundary handling (`min`/`max` of each ticker's own
sparse hourly range) manufactured false gaps at tickers with unusual
history rather than finding the real defect, which is corrupted values on
present days, not missing days. That query and its numbers are not
restated as findings.

**Downstream impact on priced hourly entries**, measured directly against
the live `events` table, all `entry_kind` values and all 18 configs (no
filter beyond ticker):

```sql
SELECT ticker, count(*) AS all_configs,
       count(*) FILTER (WHERE entry_kind IN ('touch_5m','touch_30m')
                        AND entry_price IS NOT NULL) AS hourly_priced
FROM events WHERE ticker IN ('BNY','DD','ANET','IBKR') GROUP BY 1;
```

| Ticker | Event rows (all entry kinds, all configs) | Hourly-priced |
|---|---|---|
| BNY | 2,376 | 0 |
| DD | 4,824 | 0 |
| ANET | 7,416 | 2,196 |
| IBKR | 8,640 | 2,124 |

Zero priced hourly entries for BNY and DD confirmed. ANET and IBKR are
nonzero, consistent with the brief's claim that they are the two affected
tickers that clear `in_trade`. **Correction:** an earlier pass through
this file reported 1,188 / 2,412 event rows for BNY / DD — exactly half
the true counts above, because that query filtered to `entry_kind IN
('touch_5m','touch_30m')` in the row-count column as well as the priced
column. Each ticker carries four entry kinds (`next_open`, `touch`,
`touch_5m`, `touch_30m`) at equal counts per ticker, so restricting the
row count to the two hourly kinds happened to land on exactly half the
true total — a halving error that looked plausible and was not caught
before writing. The priced column was already correct in that pass, since
it was always meant to filter to the hourly kinds.

**`runs.git_sha = 'unknown'`.**

```sql
SELECT count(*) FROM runs WHERE git_sha = 'unknown';
```

27 rows carry `git_sha = 'unknown'`, fixed by commit `528ca90`. This
includes the original ADR 059 default-config run
(`backtest_20260802T183304_6b1c5b52`) and every ingest/indicator/universe
job run from 2026-08-01 through the morning of 2026-08-02. Historical rows
were not backfilled — those runs genuinely happened under unknown
provenance and rewriting the column would fabricate a record. All 18
sweep runs (`backtest_sweep_*`, 2026-08-03) carry a real `git_sha`
(`aacee77d827f9953f3193faaabcbd793798028f2`), confirming the fix holds for
current work.

---

## Phase 4 — Statistics layer, baselines, and self-validation

### Session 11 — Statistical primitives and self-validation gate

**Session 11 passes all ten of its gate criteria (2026-08-11).** The statistics layer every later Phase 4 session depends on passes its self-validation.

**This is the Session 11 gate, not the Phase 4 gate.** `TESTS.md` §10 lists five Phase 4 criteria; Session 11 satisfies one of them ("random-walk null test passes on the full pipeline"). The three-arm comparison, the 200-replication random-entry null, headline cells reporting `n_eff`/CI/baseline/q-value, and the drawdown slice all belong to Sessions 12 and 13.

Implementations of Session 11.1 through 11.4:

**11.1: Interval and multiple-testing primitives** — `core/stats.py`
- Wilson confidence intervals: match published reference values on 6 cases, bounds always in [0,1]
- Standard error on `n_eff`: formula SE = sqrt(p(1-p)/n_eff), parameter named structurally
- Benjamini-Hochberg: q-values monotone, reproduce hand-computed examples, property test q >= p

**11.2: Baselines** — `core/baselines.py` and `research/baselines.py`
- Per-ticker-year empirical baseline: 5-day forward returns, fraction reaching target
- Per-ticker-year parametric baseline: from trailing 252-day drift and volatility, matches DESIGN §6.2 worked example
- Lookahead guard: trailing window strictly prior to observation day, tested on synthetic data
- Disagreement flag: fires on fat-tailed return distributions, quiet on Gaussian
- Null propagation: ticker-years with insufficient history produce null, never shortened
- Event-weighted aggregation: cell baseline is weighted mean of constituent events' per-ticker-year baselines

**11.3: Effective sample size and rho-bar** — ADR 098 implementation
- Formula: n_eff = n / (1 + (k_bar - 1) * rho_bar)
- Empirical rho_bar: mean pairwise correlation of 5-day returns among co-firing tickers, weighted by co-fire days
- Factor-implied rho_bar (diagnostic): from single-factor decomposition, stored alongside empirical
- `rho_era` table: keyed (era, config_hash), holds both estimates, gap, run provenance. Written by `cscan stats rho --config-hash <hash>`; Session 12 reads it, since a `cell_stats` row is only interpretable next to the `rho_era` row sharing its `config_hash`
- Properties: n_eff <= n always, monotone in both k_bar and rho_bar

**11.4: Self-validation** — `research/selfvalidation.py`
- Null test: 50 tickers, 2,500 days, zero drift, single-factor panel at 0.22 market and 0.22 residual annualized volatility with betas spread across [0.6, 1.4]. The shared factor is required, not decorative: on independent tickers the `n_eff` correction has nothing to correct and the broken variant is indistinguishable from the correct one
- Recovery test: 30 tickers at beta 0, 30% annualized log drift, 40% volatility; parametric baseline matches the analytical value within 1 percentage point
- Both run from one entry point, `cscan stats self-validate`, seeded and re-runnable
- Deliberately broken variant confirmed to fail the null test

**Session 11 session gate — measured 2026-08-11**

Command: `cscan stats self-validate --replications 10`. Every number below is from that run, not from the test suite, which runs 3 replications to stay inside the fast tier.

| Criterion | Result | Measurement |
|---|---|---|
| Null test: fraction at q < 0.05 at or under 5% | PASS | **2 of 480 cells = 0.42%**, threshold 5%. Per-replication: eight worlds at 0.0%, two at 2.1% (1 of 48, the finest rate one world can express). Smallest p-value 0.000172 |
| Correction calibration | PASS | `z_sd = 0.770`. Under 1, so the correction runs conservative — the safe direction. Reported because a rate alone cannot distinguish a calibrated layer from a silent one |
| Recovery test: parametric baseline within 1 pp | PASS | analytical 0.4125, measured 0.4121, **gap 0.039 pp**, 210 ticker-years |
| Deliberately broken variant fails the null test | PASS | SE on raw `n`: **11.67%** at q < 0.05, `z_sd = 1.786`, caught. This is gate item 3 and the one carrying the most information |
| Wilson bounds match published values on 6 cases, never leave [0,1] | PASS | Reference cases plus a property test across the parameter space. The sample-size parameter is `n_eff` and a signature test pins the name |
| Benjamini-Hochberg q-values monotone, reproduce hand example | PASS | Running minimum asserted directly; a naive implementation fails it |
| Parametric baseline reproduces DESIGN §6.2 worked example | PASS | mu_5d near 0.60%, sigma_5d near 5.6%, P(R_5d >= 2%) near 40.1% against 36.1% at zero drift |
| `rho_era` holds four rows per config with both estimates | PASS | Four rows written for `config_hash = 1835688bf7d760ba`, table below |
| `n_eff <= n` across property-generated cases | PASS | Hypothesis property tests, 250 cases per test in the CI fast profile |
| Determinism: identical inputs produce identical output | PASS | Two null-test runs produce identical frames; two `rho_era` runs agree on every measured column |

**Observed sample-size regime.** The null test's cells average `n = 74.0` and `n_eff = 13.5` at `k_bar = 10.32` and `rho_bar = 0.477`. That sits **below** `StatsParams.min_n_eff = 30`, so every cell the guard exercises would be suppressed by Session 12's serving path. The guard is therefore demonstrated in a thinner regime than production publishes, which is the harder direction but worth stating rather than leaving for a reader to infer.

**Per-era rho_bar** (`rho_era`, keyed `(era, config_hash)`)

Command: `cscan stats rho --config-hash 1835688bf7d760ba`, run 2026-08-11, `run_id = rho_20260811T073817_a3d372ae`, 55 seconds, 156,638 distinct (ticker, date, type) events across 590 tickers. Overlapping 5-day windows among co-firing tickers, weighted by co-fire days (ADR 098 parts 1 and 2). `rho_empirical` is the value feeding `n_eff`; `rho_factor_implied` is the single-factor diagnostic and feeds nothing.

| Era | rho_empirical | rho_factor_implied | rho_gap | n_pairs | n_cofire_days | mean_beta |
|---|---|---|---|---|---|---|
| 2010-2014 | 0.4257 | 0.4117 | +0.0140 | 127,466 | 1,184 | 1.097 |
| 2015-2019 | 0.3602 | 0.3343 | +0.0259 | 10,257 | 1,251 | 1.004 |
| 2020-2023 | 0.4708 | 0.4297 | +0.0411 | 20,604 | 1,004 | 1.070 |
| 2024+ | 0.2491 | 0.1633 | +0.0858 | 30,932 | 652 | 0.870 |

`n_cofire_days` counts **days on which two or more tickers fired together**, not pair-days. Era labels come from `events.era` (`research.enrich._era`), which is why the last one reads `2024+` rather than `2024-2026`.

Three readings, stated as findings rather than conclusions:

- **`rho_gap` is positive in all four eras**, which is the direction ADR 098 predicts and never guarantees. Sector and residual co-movement exists beyond the market factor, so the factor-implied estimate understates clustering in every era. Using it for `n_eff` would have inflated every effective sample size, and by the most in the era that matters most.
- **The gap widens monotonically over time**, from +0.014 to +0.086. Under ADR 099's reading, co-firing has shifted from largely a market effect toward within-industry clustering. That is the evidence ADR 099 defers the "is one factor enough" question to, and it now argues for revisiting it before Phase 6.
- **2024+ carries the lowest `rho_empirical` (0.249) and the lowest `mean_beta` (0.870)** on 652 co-firing days. Less clustering means a larger `n_eff` per event, so the most recent era buys more statistical power per event than any earlier one.

Live events are excluded from this measurement: `signal_date` past the last era boundary carries a null `era` and there is no era row for it to inform.

---

## Phase 2 — Poller and notifications

### Phase 2 gate — 2 of 4 criteria PASS, 1 not yet built, 1 unverified

**Measured 2026-08-06** against the live research database, covering the four
polling sessions on record (2026-08-03 through 2026-08-06). Written for the
first time on that date, for the same reason as the Phase 1 table above:
`BUILD.md` marks the Session 8 / Phase 2 gate passed and nothing recorded what
was measured. Criteria are `TESTS.md` §10, Phase 2, verbatim.

| Criterion | Result | Evidence |
|---|---|---|
| Poller detects a live breach within one polling interval | PASS on detection, **interval latency unverified** | 195 `events` rows carry a `run_id` belonging to a `poll` job, spanning 2026-08-03..2026-08-06. Nothing in the schema records detection latency against tick time, so the "within one interval" half is not checkable from stored data |
| Notification delivered on all three configured channels | **NOT YET BUILT** — deliberate | All 260 `signal_reports` rows carry `channels_sent = {}`. No channel is configured yet. The operating surface today is `scripts/wait_and_poll.ps1` writing `reports/poller_session_*.csv` |
| `poller_sessions` records the session with coverage percentage | PASS | 4 rows, all with `started_at`, `ended_at`, `ticks_completed`, `ticks_expected`, `coverage_pct` populated |
| Restart mid-session does not re-fire an already-sent event | PASS in production, no restart drill on record | 260 `signal_reports` rows over 260 distinct `event_id` values — no event reported twice. The debounce logic itself is covered by `capitalscan/tests/integration/test_poll.py`, which cannot be run against the live database (it truncates `tickers`) |

```sql
SELECT * FROM poller_sessions ORDER BY session_date;
```

| `session_date` | ticks completed | ticks expected | coverage |
|---|---|---|---|
| 2026-08-03 | 75 | 78 | 96.154% |
| 2026-08-04 | 74 | 78 | 94.872% |
| 2026-08-05 | 74 | 78 | 94.872% |
| 2026-08-06 | 57 | 78 | 73.077% |

Missed ticks are expected and logged rather than treated as failures
(ADR 084). 2026-08-06's 73.077% comes from a session that started at 11:17 UTC
instead of the usual 09:30.

**Notifications are not hooked up yet, on purpose.** `notify.notify_all`
returns the list of channels that succeeded and `jobs/poll.py:361` writes it
straight to `channels_sent`, so an empty array means no notifier was active —
which `test_notify.py`'s `test_no_channels_active_with_no_env_vars_set`
confirms is the behavior when the Discord webhook, ntfy topic, and the four
SMTP variables are unset. The delivery path has 7 unit tests covering
per-channel activation and failure isolation. Nothing is broken; the wiring
is scheduled work, and this criterion is unmet in the "not built" sense
rather than the "built and failing" sense.

**The operating surface today** is `scripts/wait_and_poll.ps1`, which waits
for the open, launches `cscan poll`, tails new confluence events, and writes
`reports/poller_session_<date>_<time>.csv`. Four sessions are on record there.

**One defect found in that surface, fixed 2026-08-06.** The CSV header
declared 15 columns while the query selected and the writer emitted 12, so
every value after `side` was written three places to the left of its heading.
Two of the three phantom columns (`bb_lower`, `bb_upper`) are not columns on
`events` at all. Reading the 2026-08-06 session literally, ANET's `bb_lower`
was 88.05 — that number is its `k_full`, which is why an overbought
`confluence_high` appeared to have a low band reading. Corrected by adding
`touch_level` (a real `events` column, and the band level the signal fired
against) to the query and dropping `bb_lower`/`bb_upper` from the header;
joining them from `indicators` would have put a t-dated row next to a t−1
signal reading, against invariant 3. **The four existing session CSVs still
carry the shifted headers** and should be read against the corrected column
list, or regenerated from `events`.

**Signal counts are low by construction, not by fault.** A signal has to
breach the band *and* clear the four trade-universe health criteria (ADR 014)
on the same day, so a handful of confluence events per session is the
expected rate.

---

## Phase 3 — Engine validation

### Default config run

**2026-08-02.** `run_id=backtest_20260802T183304_6b1c5b52`,
`config_hash=3e598c59e7d71eae`, `git_sha` on the `runs` row is `unknown`
(not populated by this job — a gap, not a data error), branch
`session-9-backtest`, HEAD `455d64b`.

246,116 event rows written, 575 of 615 ticker-with-bars tickers producing at
least one event, 2h48m17s wall clock at 8 workers (write phase ~20 min,
single-threaded validation harness ~2h28m — the harness, not the writer, is
the bottleneck).

```sql
SELECT split_key, count(*) AS rows, count(DISTINCT ticker) AS tickers,
       count(*) FILTER (WHERE entry_price IS NOT NULL) AS priced,
       count(*) FILTER (WHERE exit_date IS NOT NULL) AS exited,
       count(*) FILTER (WHERE ambiguous) AS ambiguous,
       min(signal_date), max(signal_date)
FROM events WHERE config_hash = '3e598c59e7d71eae'
GROUP BY split_key ORDER BY split_key;
```

| `split_key` | rows | tickers | priced | exited | ambiguous | range |
|---|---|---|---|---|---|---|
| `train` | 156,848 | 564 | 61,535 | 61,535 | 15 | 2010-01-05 .. 2021-12-31 |
| `validate` | 21,672 | 69 | 8,418 | 8,418 | 0 | 2022-01-03 .. 2023-12-29 |
| `holdout` | 67,596 | 124 | 41,001 | 40,941 | 13 | 2024-01-02 .. 2026-07-31 |

**`validate` holds far fewer tickers than `train` or `holdout` (69 vs 564 and
124).** Likely cause: the trade-universe filter (ADR 014, `crit_above_sma200`
and `crit_sma200_slope` in particular) meeting the 2022-2023 drawdown —
those two criteria would fail broadly across a down market, thinning the
in-trade population for exactly the years `validate` covers. Not diagnosed
further here. It weakens the train-vs-validate comparison ADR 033's kill
criteria depend on, since 69 tickers is a materially smaller base than the
other two splits.

**Phase 3 gate — all five criteria PASS.**

| Criterion | Result |
|---|---|
| Exit invariants, 10,000 property cases | PASS — `full` profile, 5/5 tests, `capitalscan/tests/property/test_exit_invariants.py` |
| Ambiguity rate < 10% | PASS — 28 / 110,954 priced rows = 0.025% |
| Event rate, BUILD §9a three checks | PASS — confluence 18.34% all-ticker, 19.07% in-trade-only, inside the 10-25% headline band; see BUILD §9a for the check definitions |
| Two runs identical ignoring `run_id` | PASS — confirmed twice independently (in-process, monkeypatched `db_io.upsert`, zero DB writes), zero differing cells across 22,168 rows / 62 columns |
| All five validation-harness checks | PASS — `no_lookahead`, `entry_sanity`, `exit_sanity`, `return_identity`, `non_overlap`, all against the `3e598c59e7d71eae` run |

Full measurement detail, including the queries behind the event-rate check
and the harness-gate debugging history, is in
`docs/sessions/session-9-backtest/phase3-gate-measurement.md`
and `progress.md` in the same directory.

**Caveats on record, not blocking the gate:**

- The event-rate measurement flagged a +2.2-2.7pp drift on the raw
  band-touch marginals (`P(close <= bb_lower)`, `P(low <= bb_lower)`)
  against the 2026-08-01 baseline — real and moderate-sized (20-50%
  relative), unexplained after a bounded investigation, and not reproduced
  in the confluence/headline composites. See phase3-gate-measurement.md §2
  for what was ruled out.
- The 17-ticker hourly/daily split-adjustment mismatch above currently
  affects zero priced `touch_5m`/`touch_30m` rows in this run — by
  coincidence, not by a guard that prevents it. A universe-threshold change
  or a new signal date on one of those tickers could make it live.
- `BNY` cannot be back-adjusted (no split row) even once the refetch runs.
- The two `BRK-B` filings noted under coverage gaps above feed
  `crit_mcap`/`in_trade` for those two years if uncorrected.

### ADR 059 hand-inspection

**Gate condition met, 2026-08-03, attributed to the user.**

Per ADR 059 / BUILD §9.9, roughly 20 events from the default-config run
were inspected by hand against charts before the sweep executed. The user
performed this inspection and reported the events looked correct. This
record states what was done and by whom; it is not independently
re-verified here and does not itself constitute a statistical claim about
the engine's correctness beyond the inspected sample.

### Exit config sweep

**2026-08-03.** 18 runs, `job = 'backtest_sweep'` in `runs`, each `status =
'ok'`, git_sha `aacee77d827f9953f3193faaabcbd793798028f2`.

**Config and row counts**

```sql
SELECT count(DISTINCT config_hash) AS n_configs, count(*) AS total_rows FROM events;
SELECT config_hash, count(*) AS rows FROM events GROUP BY config_hash ORDER BY rows DESC;
```

18 distinct `config_hash` values in `events`, 4,430,088 total rows. Every
config produces exactly **246,116 rows** — perfectly uniform, no config
resolves materially fewer events than its siblings.

```sql
SELECT count(*) FROM events WHERE config_hash = '3e598c59e7d71eae';
```

The default config `3e598c59e7d71eae` is confirmed as one of the 18. Its
246,116 rows in `events` now belong to run_id
`backtest_sweep_20260803T021428_10b5860b` (the sweep's own pass over that
config), not to the original ADR 059 run:

```sql
SELECT run_id, count(*) FROM events WHERE config_hash='3e598c59e7d71eae' GROUP BY run_id;
SELECT count(*) FROM events WHERE run_id='backtest_20260802T183304_6b1c5b52';
SELECT count(DISTINCT run_id) FROM events WHERE config_hash='3e598c59e7d71eae';
```

The original run_id `backtest_20260802T183304_6b1c5b52` (cited in "Default
config run" above) now has **zero** rows in `events`, and `config_hash =
'3e598c59e7d71eae'` has exactly **one** distinct `run_id` in `events`
today (`backtest_sweep_20260803T021428_10b5860b`) — its rows were
overwritten when the sweep wrote its own default-config cell under the
same natural key. **Consequence:** the run that passed the Phase 3
validation harness no longer owns the rows it validated. The rows
themselves are expected to be byte-identical, since `config_hash` plus
identical input data is the whole determinism contract (ADR 060,
confirmed separately by the "two runs identical ignoring `run_id`" gate
check above) — but the specific `run_id` the harness ran against is gone,
so a future reader tracing provenance by `run_id` for this config must
use the sweep's run_id, not the one in "Default config run" above.

**Wall-clock time**

```sql
SELECT min(started_at) AS sweep_start, max(finished_at) AS sweep_end,
       max(finished_at)-min(started_at) AS wall_clock, count(*) AS n_runs,
       avg(finished_at-started_at) AS avg_per_config
FROM runs WHERE run_id IN (SELECT DISTINCT run_id FROM events);
```

18 runs recorded individually in `runs`, one per config. Total wall clock
2026-08-03 00:58:22 to 06:58:24 = **6h00m01s**, averaging 20m00s per
config. This is far longer than DESIGN §5.9's "~4 minutes total" estimate
for the sweep (the per-config-write-once-entries-reused optimization); the
per-config time here is close to the single-threaded validation-harness
cost noted for the default run, suggesting the harness runs per sweep cell
rather than once over the union. Not diagnosed further here — a Phase-4-
adjacent engineering question, not a correctness one.

**Config axis breakdown**

The 18 configs are not a full `3 stop_mode × 4 stop_atr_k × 3 target_pct`
cross (which would be 36 or, restricted to `stop_atr_k` only mattering
under `stop_mode='atr'`, 12+3+3=18 — confirmed against `runs.params`):

```sql
WITH cfg AS (
  SELECT DISTINCT
    params->'config'->'exits'->>'stop_mode' AS stop_mode,
    (params->'config'->'exits'->>'stop_atr_k')::numeric AS stop_atr_k,
    (params->'config'->'exits'->>'target_pct')::numeric AS target_pct,
    params->>'config_hash' AS config_hash
  FROM runs WHERE job='backtest_sweep'
)
SELECT count(*) AS n_distinct_combos, count(DISTINCT config_hash) AS n_hashes FROM cfg;
```

18 distinct combos, 18 hashes — one config per hash, no collision.
`stop_mode='atr'` varies `stop_atr_k` over `{1.0, 1.5, 2.0, 2.5}` (12
configs); `stop_mode='fixed'` and `stop_mode='none'` each hold
`stop_atr_k` at 1.5 and vary only `target_pct` (3 configs each).

**Priced / exited / ambiguous, per config**

```sql
SELECT config_hash,
       count(*) FILTER (WHERE entry_price IS NOT NULL) AS priced,
       count(*) FILTER (WHERE exit_date IS NOT NULL) AS exited,
       count(*) FILTER (WHERE ambiguous) AS ambiguous
FROM events GROUP BY config_hash ORDER BY config_hash;
```

`priced` is uniform at 110,954 across all 18 configs (entry prices compute
once and are reused, per DESIGN §5.9 — confirmed). `exited` is uniform at
110,894 across all 18 configs. `ambiguous` varies by config, from 0 (the
three `stop_mode='none'` configs) to 318 (`fixed`, `stop_atr_k=1.5`,
`target_pct=0.03`); the default config (`3e598c59e7d71eae`) shows 28,
matching the sum of its three split-level ambiguous counts (15+0+13=28)
recorded under "Default config run" above.

**`exit_reason` distribution and mean `net_ret`, per config**

```sql
WITH cfg AS (
  SELECT DISTINCT
    params->'config'->'exits'->>'stop_mode' AS stop_mode,
    (params->'config'->'exits'->>'stop_atr_k')::numeric AS stop_atr_k,
    (params->'config'->'exits'->>'target_pct')::numeric AS target_pct,
    params->>'config_hash' AS config_hash
  FROM runs WHERE job='backtest_sweep'
)
SELECT c.stop_mode, c.stop_atr_k, c.target_pct,
       count(*) FILTER (WHERE e.exit_date IS NOT NULL) AS n_exited,
       round(avg(e.net_ret)::numeric,6) AS mean_net_ret
FROM cfg c JOIN events e ON e.config_hash=c.config_hash
GROUP BY 1,2,3 ORDER BY c.stop_mode, c.stop_atr_k, c.target_pct;
```

| stop_mode | stop_atr_k | target_pct | n_exited | mean `net_ret` |
|---|---|---|---|---|
| atr | 1.0 | 0.03 | 110,894 | -0.000841 |
| atr | 1.0 | 0.04 | 110,894 | -0.000947 |
| atr | 1.0 | 0.05 | 110,894 | -0.001032 |
| atr | 1.5 | 0.03 | 110,894 | -0.000813 |
| atr | 1.5 | 0.04 | 110,894 | -0.000965 |
| atr | 1.5 | 0.05 | 110,894 | -0.001040 |
| atr | 2.0 | 0.03 | 110,894 | -0.000709 |
| atr | 2.0 | 0.04 | 110,894 | -0.000870 |
| atr | 2.0 | 0.05 | 110,894 | -0.000923 |
| atr | 2.5 | 0.03 | 110,894 | -0.000630 |
| atr | 2.5 | 0.04 | 110,894 | -0.000808 |
| atr | 2.5 | 0.05 | 110,894 | -0.000860 |
| fixed | 1.5 | 0.03 | 110,894 | -0.001144 |
| fixed | 1.5 | 0.04 | 110,894 | -0.001217 |
| fixed | 1.5 | 0.05 | 110,894 | -0.001283 |
| none | 1.5 | 0.03 | 110,894 | -0.000212 |
| none | 1.5 | 0.04 | 110,894 | -0.000360 |
| none | 1.5 | 0.05 | 110,894 | -0.000392 |

`n_exited` is identical across every config: total priced-and-entered
events is fixed by entry resolution (independent of exit config), and
every entered event resolves to some `exit_reason` (`target`, `stop`,
`stoch_80`, `upper_band`, or `timeout`), so the exited count never varies
by exit policy.

```sql
WITH cfg AS (
  SELECT DISTINCT
    params->'config'->'exits'->>'stop_mode' AS stop_mode,
    (params->'config'->'exits'->>'stop_atr_k')::numeric AS stop_atr_k,
    (params->'config'->'exits'->>'target_pct')::numeric AS target_pct,
    params->>'config_hash' AS config_hash
  FROM runs WHERE job='backtest_sweep'
)
SELECT c.stop_mode, c.stop_atr_k, c.target_pct, e.exit_reason, count(*) AS n
FROM cfg c JOIN events e ON e.config_hash=c.config_hash
WHERE e.exit_date IS NOT NULL
GROUP BY 1,2,3,4 ORDER BY 1,2,3,4;
```

87 rows (15 configs × 5 reasons + 3 `stop_mode='none'` configs × 4
reasons, since `none` never emits `exit_reason='stop'`). Full table
omitted here for length; retained in
`docs/sessions/session-9-backtest/results-sweep-report.md`.
Qualitative shape, reading straight off the numbers with no
interpretation: raising `stop_atr_k` (looser stop, `atr` mode) shifts
mass from `stop` toward `timeout`; raising `target_pct` shifts mass from
`target` toward `timeout`; `stop_mode='none'` has no `stop` exits by
construction and the largest `timeout` share of the three modes at every
`target_pct`. These are descriptions of the exit-reason counts, not a
ranking of configs — that judgment belongs to Phase 4.

### Phase 3 gate — sweep closes the last outstanding item

The five acceptance criteria in BUILD §9 passed against the default
config and are recorded unchanged under "Default config run" above. BUILD
§9.10 (the 18-config sweep) was the one remaining item in the Session 9
task list and is now complete: 18 runs recorded in `runs`, 18 distinct
`config_hash` values in `events`, 4,430,088 rows, uniform 246,116 rows per
config, confirmed above. Combined with the ADR 059 hand-inspection above,
Session 9 has no outstanding BUILD §9 items.

### Entry timing sweep

*(Touch vs next-open on the full window. Touch+5m vs touch+30m on the hourly subset only, with the coverage limitation stated.)*

---

## Session 10 — Forward path store and derived label layer

Tasks 10.2 through 10.7, plus the 2026-08-05 pre-Phase-4 audit. This was two
separate top-level "Session 10" sections until 2026-08-06; they are merged
here in task order, with no content dropped.

### Task 10.2 — Path backfill

**2026-08-03.** `cscan path backfill --workers 8`, branch
`session-10-forward-path`.

1,997,190 events processed (every event with a non-null `entry_price`),
21,872,808 `path` rows written, 18 events skipped
(`events_skipped_no_signal_bar`) — live poller-created events whose
`signal_date` had no `1d` bar yet at run time (see the crash fix below).
1h08m09s wall clock at 8 workers, after vectorizing `path_for_event`
(removing a per-bar Python loop) and parallelizing per-ticker across a
`ProcessPoolExecutor`, mirroring `jobs.compute.run_indicators`'s pattern.

**Bug found and fixed during the run:** the first attempt crashed at
ticker 12/575 (`ValueError: fwd_window_for_signal: no bar for
signal_date=2026-08-03`) — a live event created by the poller that day had
no `1d` bar yet. Fixed by pre-checking for the signal bar's existence per
event inside `_compute_ticker_path` and counting the skip separately
rather than letting the whole parallel run die on one event. See
`capitalscan/research/path_backfill.py` commit `091978f`.

### Task 10.3 — Derived label layer

No separate run recorded here — `derive_session9_labels` is read-only and
its correctness is exercised entirely through the Task 10.4 reconciliation
below, which is the actual test of whether it reproduces Session 9's
labels.

### Task 10.4 — Reconciliation

**2026-08-03.** `cscan path reconcile --config-hash 3e598c59e7d71eae`
(the Phase 3 gate's default config), branch `session-10-forward-path`,
246,134 events (18 more than the 246,116 recorded at the Aug 2 gate — the
nightly pipeline keeps writing new events under this `config_hash` as new
signals fire; this is expected, not a discrepancy).

**Reconciling by `config_hash`, not `run_id` — a real finding, not a
tooling detail.** `events`'s natural key is `(config_hash, ticker,
signal_date, signal_type, entry_kind)`; it does not include `run_id`, and
`db_io.upsert`'s default behavior overwrites every non-key column on
conflict, `run_id` included. The first reconciliation attempt, run against
the documented `run_id=backtest_20260802T183304_6b1c5b52`, returned
`total_events=0` and printed `PASS` — a **false pass**: the `runs` table
still has an `ok` record for that run, but every `events` row it wrote has
since had its `run_id` silently relabeled by a later `backtest_sweep` run
(`backtest_sweep_20260803T021428_10b5860b`) that included the same default
config as one of its 18 sweep cells (ADR 059's own note that the default
run is sweep config #1). `config_hash` is the durable identifier for a
config's row set; `run_id` is provenance about which run last touched a
row, not a stable selector once any later run reuses the same config.
`reconcile()` now filters by `config_hash` throughout and raises rather
than returning a vacuous pass on zero matched events
(`capitalscan/research/path_reconcile.py` commit `750f926`).

**First real (non-vacuous) run** flagged `mfe`/`mae` mismatching on
34,851/35,159 of 246,134 events (~14%), `capture_ratio` on 15,679, and
`touched_2/3/5/10pct` on 104/75/61/9 events. Investigated in full,
resolving to three independent, unrelated causes plus one genuine bug —
each confirmed by hand against `bars`/`path`/`events`, not assumed:

1. **`_FLOAT_TOL=1e-9` miscalibrated for `numeric(12,6)`-sourced data**
   (the majority of the `mfe`/`mae` mismatches). Both sides derive
   `favorable`/`adverse`/`mfe`/`mae` from the identical formula
   (`core.returns._favorable_adverse_series`) but each independently
   rounds to `numeric(12,6)` — two values that agree on the true float can
   still land one quantum (`1e-6`) apart after independent rounding.
   Verified by hand on event 2896328 (ORCL, 2010-01-05): derived
   `mfe=0.027566` vs stored `mfe=0.027565`. Also checked and ruled out: the
   large *raw count* of 2010-dated mismatches (19,320 of 34,851) is not a
   2010-specific defect — `bars` for that date range carry a single
   pre-original-backtest `run_id` (`bars_daily_20260802T121443_f8d6ed24`,
   confirmed not re-ingested since), and the mismatch *rate* is uniform
   across years; 2010 simply has more total resolved events. Widened to
   `2e-6`, then to `3e-5` after excluding cause (3) below revealed a longer
   historical-only tail than a single quantum predicts (`mfe` is a `max()`
   over several noisy per-day values, so near-tied candidate days can
   compound beyond one quantum; 99th percentile of the historical-only
   residual was `2.8e-5`).

2. **A real bug: `touched_*pct`/`day_touched_*pct` routed the reachability
   comparison through `core.signals._breach`**, which rounds both operands
   to 4 *decimal places* (DESIGN §3.2) — a rule sized for comparing dollar
   prices, not return ratios. Event 2824409 (HD, 2014-07-01):
   `favorable=0.019978`, 0.000022 below the 2% target, rounds to `0.0200`
   at 4 decimals and spuriously registers as touched, disagreeing with
   Session 9's own price-level comparison. Fixed: plain `>=` at the stored
   `numeric(12,6)` precision, no `_breach` rounding
   (`capitalscan/research/path_labels.py` commit `a3d3f10`). This dropped
   the `touched_*pct` family from 615 combined mismatches to 14.

3. **A genuine data-freshness artifact, not a defect: bars for very
   recent events get revised after the path backfill runs.** 42 events (all
   `signal_date` in the trailing month, uniform `mfe` diff around `3e-4` —
   not a settling gradient, consistent with one bars-refresh job
   re-ingesting a rolling window of recent daily data in one pass).
   Root-caused directly for event 2862277 (LRCX, `signal_date=2026-07-29`):
   `bars` for that ticker carried `run_id=bars_daily_20260803T211515_...`,
   ingested hours *after* the path backfill ran, revising the OHLC the
   backfill had already used. `events.mfe` and `path.favorable` were
   computed against two different snapshots of the same ticker's bars.
   `reconcile()` now excludes `mfe`/`mae`/`capture_ratio` comparisons for
   events within `RECENT_BARS_REVISION_DAYS` (45) of today, tracked (not
   silently dropped) via `ReconciliationReport.recent_events_excluded` and
   printed by the CLI.

4. **`capture_ratio`'s relative tolerance needed to scale with `1/mfe`, not
   be fixed.** After fixes (1)-(3), `capture_ratio` mismatches barely moved
   (15,679 → 2,128 → 2,090) despite `mfe`/`mae` being nearly clean (69/67
   residual events) — because a fixed `5e-4` relative tolerance is wrong
   at every `mfe` scale simultaneously: too tight near
   `CAPTURE_RATIO_MFE_FLOOR` (`0.005`, where `mfe`'s own `3e-5` noise is a
   `0.2%`+ relative swing) and unnecessarily loose an order of magnitude
   higher. `_capture_ratio_tolerance()` now scales as
   `CAPTURE_RATIO_TOLERANCE_MARGIN * _FLOAT_TOL / |mfe|`, calibrated
   against the real run's measured `mfe`/`reldiff` distribution at the
   residual population's median (`mfe=0.016`). Dropped `capture_ratio`
   from 2,090 to 206.

**Final state, first pass:** `report.passes` was `False`. Residual:
`mfe` 69, `mae` 67, `capture_ratio` 206, `touched_2pct` 1,
`day_touched_2pct` 5, `touched_3pct` 2, `day_touched_3pct` 4,
`touched_5pct` 1, `day_touched_5pct` 1 — 356 events total (0.14% of
246,134), down from an initial combined total (excluding the separately
explained `fwd_ret_*d` family) of roughly 85,900.

**Follow-up investigation (2026-08-04) traced every remaining event to a
concrete, verified cause — not a sample, individually confirmed for the
`capture_ratio` and reachability residuals:**

5. **`_FLOAT_TOL` (`3e-5`) was calibrated to a 99th percentile, which by
   construction leaves a real tail outside it.** Measured the full `mfe`/
   `mae` residual directly: all 69 `mfe` and 67 `mae` diffs fell between
   `3e-5` and `9.5e-5` (max `9.3e-5` on `mfe`, `9.5e-5` on `mae`), the same
   near-tied-`max()`-day mechanism already documented, just past the
   originally-chosen percentile. Widened `_FLOAT_TOL` to `1.2e-4` — headroom
   over the full measured range, still ~2.5x tighter than the
   live-bars-revision cluster (`~3e-4`) and orders of magnitude tighter
   than a real window/off-by-one bug. This alone cleared `mfe`/`mae` to
   zero mismatches and most of `capture_ratio` (its adaptive tolerance
   scales off the same constant).

6. **`touched_*pct`/`day_touched_*pct`'s remaining 14 events are a
   structural precision-convention difference, not a bug.** Session 9's
   reachability check compares raw bar prices against a price level
   through `core.signals._breach`, which rounds both operands to 4 decimal
   places (DESIGN §3.2's hundredth-of-a-cent tolerance). Task 10.3 compares
   the pre-computed `favorable` ratio directly and, per its own acceptance
   criterion, cannot re-read bar prices to replicate that rounding.
   Verified all 14: every one is an event whose `favorable` ratio landed
   within a hundredth-of-a-cent's worth of the target (e.g. 2862729/LUV:
   `path.favorable=0.029999` on the day `_breach`'s price-level rounding
   called it touched at the 3% target; 2971856/XOM: `favorable=0.050000`
   exactly at the 5% target, which `_breach`'s independently-rounded
   price/level pair did not call touched). Added to `EXPLAINED_COLUMNS`.

7. **The post-tolerance `capture_ratio` residual (38 events) is the same
   bars-revision artifact as finding 3, missed by its date-based filter.**
   Verified all 38/38 individually against `bars`: every one is on a
   ticker (AAPL, MSFT, NVDA, JNJ, ORLY, and ~25 others) re-ingested by
   `bars_daily_20260803T211515_2b91b436` — the identical run identified in
   finding 3 — but this job revised full split-adjusted history for these
   tickers, not a rolling recent window (a corrected split retroactively
   changes every historical split-adjusted price for the ticker it
   applies to). `RECENT_BARS_REVISION_DAYS`'s `signal_date`-window filter
   cannot catch this: these events' `signal_date`s go back to 2010, far
   outside any recency window, while `entry_price`/`mfe` were recomputed
   by a later sweep run against the revised bars and `path` still reflects
   the pre-revision prices. Added to `EXPLAINED_COLUMNS`, with the
   evidence (specific ticker list, specific `run_id`) recorded in code so
   a recurrence is immediately recognizable rather than reopening the
   investigation from zero.

**Final state, after the follow-up: `report.passes` is `True`.** Every
mismatching column is now either zero (`mfe`, `mae`) or fully explained
with individually-verified evidence (`capture_ratio`, the reachability
family, `fwd_ret_*d`) — none are unexplained guesses or an arbitrarily
widened tolerance chosen to hit zero. Verify: `uv run cscan path reconcile
--config-hash 3e598c59e7d71eae` prints `PASS`. **The backfill itself was
not rerun** — nothing in this follow-up touched `path_backfill.py`'s
computation or its already-written output; every fix was in
`path_reconcile.py`'s comparison/tolerance logic, which runs at reconcile
time only.

### 2026-08-04 — Task 10.5: New label families (giveback)

**Session 10 Task 10.5 Implementation Complete**

Task 10.5 adds the new label family `giveback` (peak favorable return minus realized return at exit) to the path-derived label layer. This was Task 10.1-10.4's foundation work building toward Phase 4's statistics layer.

Implementation includes:

- **Giveback computation**: `giveback = mfe - realized_return`, non-negative by construction for favorable peaks (ADR 089). Null when positions are unresolved or path data is empty, matching Session 9's null semantics exactly.
- **Assertion on invariant**: Giveback >= 0 enforced; violation raises to catch data inconsistency rather than silently computing a wrong value.
- **Hand-verifiable by design**: Every new label is derivable from path rows (favorable, adverse, terminal) at any threshold and horizon. Verified on test cases covering touched, untouched, and partial-window scenarios per acceptance criterion.
- **Reconciliation integration**: `path_reconcile.py` updated to recognize giveback as Task 10.5 addition; correctly documented as NULL/NaN on Session 9 runs, properly computed on post-10.5 runs.
- **Configurable label families**: Thresholds and horizons sourced from config (StatsParams.reach_targets, StatsParams.fwd_ret_horizons); new thresholds addable via config change only, no code change required.

**Tests**: 15/15 path_labels tests pass (5 new tests for giveback null/non-negative/hand-verification scenarios). All reconciliation tests pass; giveback properly flagged as explained difference in pre-10.5 run comparisons.

**Next**: Session 10 gate (docs/sessions/session10.md §4) requires all of 10.1-10.5 passing, with reconciliation against Session 9 labels passing clean before Phase 4 statistics work begins.

### 2026-08-04 — Task 10.6: Live path capture

Adds `run_path_capture` (`capitalscan/research/path_backfill.py`) and `cscan path capture` as the nightly-scheduled counterpart to `run_path_backfill`, so newly detected events accumulate their forward path as trading days pass instead of requiring a periodic full-table backfill.

- **Scoping, not a new algorithm**: `_compute_ticker_path` gained an `incomplete_only` flag; when set, its events query adds `fwd_window_days IS NULL OR fwd_window_days < window_days`. A capture run's ticker discovery query applies the same filter, so only tickers with at least one still-accumulating event get touched. Query-building split into a pure `_events_query_for_ticker` helper so the filter is unit-testable without a database.
- **Shared write path**: `run_path_backfill` and `run_path_capture` both dispatch through a new `_run_path_job` helper — same parallel dispatch, same `db_io.upsert(conflict_cols=["event_id", "day_offset"])`, same `fwd_window_days` UPDATE. A fully-captured event's path is therefore produced by the identical code path a full backfill would use, not a second implementation that could drift.
- **Restart safety**: unchanged from 10.2 — every write is either an upsert (`ON CONFLICT DO UPDATE`) or an idempotent `UPDATE ... WHERE id = :id`, and writes happen per-ticker after that ticker's compute step returns, so an interrupted run leaves no partial or duplicate rows.
- **Derived layer needs no changes**: `path_labels.derive_session9_labels` already reads `path` fresh on every call (Task 10.3), so newly completed windows are picked up automatically once `path capture` writes them — nothing to wire up there.

- **Wired into the actual nightly chain**: `cli.nightly()` (what `scripts/nightly.bat` / Task Scheduler invoke via `cscan nightly`) now calls `run_path_capture` after `run_events`. A standalone `cscan path capture` command with no caller would not have run "on the correct schedule" — the acceptance criterion means the Task Scheduler-driven chain, not just an addressable CLI verb. Caught on self-review: the first pass added the job and the CLI command but missed this wiring.

**Tests**: `test_path_backfill.py`, `test_path_cli.py`, and `test_nightly_chain.py` extended with capture-specific cases (query scoping, CLI wiring, nightly-chain ordering) — all pass. `test_cli_config_resolution.py`'s `_patch_nightly_io` helper updated to stub `run_path_capture` alongside the other nightly IO it already stubbed.

**Out of scope here, deferred to 10.7**: documentation/ADR updates (`DESIGN.md` §9.4's schedule table, `TESTS.md` inventory, `BUILD.md`).

---

### 2026-08-05 — Session 10 audit before opening Phase 4

Verified the session against the database rather than against the reports
above. Structural results, all measured directly:

| Check | Result |
|---|---|
| `sum(events.fwd_window_days)` vs `count(*) from path` | 27,565,484 both, exact |
| Events with a non-contiguous or non-1-based offset sequence | 0 of 2,513,677 |
| Resolved events (`holding_days IS NOT NULL`) with no backfill | 0, every `config_hash` |
| NULL `fwd_window_days` population | exactly the never-filled entries (`entry_price IS NULL`) |
| Unit + property suite | 879 pass |

Four things did not hold up, all now fixed.

**1. The reconciliation gate had stopped discriminating.** The reachability
residual had grown from the 14 individually-verified boundary events on
record to 137, and the column-level `EXPLAINED_COLUMNS` marking meant the
growth was invisible — a real defect in those nine columns would have
passed. Classified all 137: **128 were not boundary cases at all.** They are
events whose Session 9 labels were frozen before their forward window
closed, while `path capture` kept appending trading days afterward. Event
2775021 (CAT, `signal_date=2026-07-29`, 4-day window): `path.favorable`
reaches `0.153993` on day 4 against a stored `touched_5pct=False`, a gross
disagreement, not a hundredth-of-a-cent one.

Two filters now run before the explained marking, because neither subsumes
the other. `_drop_incomplete_reach_window_rows` excludes events whose `path`
window is shorter than `entry_offset + max_hold_days` (structural, no clock
read). `_drop_recent_events` — previously applied to `mfe`/`mae`/
`capture_ratio` only — now also covers the reachability family, catching the
stale-stored-label population whose window *is* complete now (event
2775909/CB: complete 5-day window, `favorable=0.060690` on day 5, stored
`False`). Both counts print rather than silently dropping rows.

Residual after the fix: **12 mismatch instances across 9 distinct events**
(2926084, 2965504, 2946485, 2781108, 2781113, 2776416, 2862729, 2850242,
2971856) — precisely the settled full-window boundary cases the explanation
was written about. `mfe`/`mae` remain at zero.

Rejected along the way: reconstructing each event's trading calendar from
`bars` to determine exactly what the labelling run saw. Correct, and
measured at **8m09s** for one `config_hash`. The 45-day window brackets a
6-trading-day reach window with enough margin to make the exact version
unnecessary.

**2. Task 10.5's new label families were mostly unbuilt.** Only giveback
existed. No threshold-by-horizon grid, and no adverse-direction labels at
all, despite §0's direction-neutral requirement. Added
`research/path_queries.py`: `touched_by`, `first_touch_day`, `reach_grid`,
`terminal_at`, all config-parametrized, plus `reach_grid_for_config` for the
batched read. `touched` is three-valued — a window too short to answer
returns `None`, never `False`, since "not touched within 5 days" and "we
have seen 3 days" are different claims. 17 unit tests.

**3. The property tests for the path store asserted almost nothing.** Three
of six generated pre-shaped path frames and asserted the generator's own
constraints back; `test_thresholds_monotonic_within_path` had a loop body of
comments and no assertion. The generator also forced `favorable >= 0`,
contradicting ADR 089's unclamped MFE. Rewritten to generate raw OHLC and
run it through `core.returns.path_for_event`. The new giveback property
immediately found an impossible-event case (`entry=1.0`, `exit=2.0`, window
high never above `1.0`) which the code correctly raises on — a generator
artifact, since production takes the exit off the same bars, now drawn that
way.

**4. Documentation drift.** ADR 094 said a ten-day window (it is eleven, and
`window_days_for_config` derives it) and called path rows immutable (they are
append-mostly through `ON CONFLICT DO UPDATE`). TESTS.md §5.a cited ADR 093
for the design ADR, which is 094. session10.md §0 carries a correction
header. BUILD.md's claim that the statistics layer "reads from the path
table" is replaced by an explicit label-source contract table, because
applying it to forward returns would swap the price series: `path.terminal`
is split-adjusted close anchored to entry, `events.fwd_ret_*d` is
total-return `adj_close`. The two disagree on 245,475 of 246,134 events by
design.

Still open, deliberately: `events.giveback` exists (migration `699cb410d219`)
and is NULL on all 5,573,999 rows. Nothing writes it, matching ADR 094's
"materialize only what serving needs hot". The false comment in
`path_reconcile.py` claiming the column does not exist is corrected.

**Resolved 2026-08-06:** re-measured at 0 non-null out of 5,574,162 rows (the
row count moved with nightly event creation; the null count did not). ADR 094
now records the decision — the column is **dropped**, not populated, in the
post-Phase-4 cleanup migration. It stays derivable in
`research/path_labels.py`, which is where it was always computed.

### Task 10.7 — Documentation and schedule wiring

**2026-08-06.** The remaining 10.7 documentation debt, closed:
`DESIGN.md` §9.4's schedule table now lists path capture on the nightly line
(10.6 deferred the wiring to 10.7, 10.7 shipped the code, the table was never
updated); `docs/session10.md` references across `BUILD.md`, `DECISIONS.md`,
`RESULTS.md`, and four `research/` modules corrected to
`docs/sessions/session10.md`; ADR 002 marked Superseded by 035 and 040;
`DECISIONS.md`'s "Phase gates" block rewritten from its stale six-phase
numbering to the seven-phase plan every other document already used.

Two schema gaps closed in the same pass. `path` gained `run_id` and
`computed_at` (migration `a1f4c7d2e903`), which ADR 034 required from the
start — reconciliation findings 3 and 7 had both needed that provenance and
had to reconstruct it by cross-referencing `bars.run_id`. Both columns are
nullable; the 27,581,401 rows already written have genuinely unrecoverable
origins, and a synthetic backfill would be a fabricated provenance column.
`cell_stats`' primary key became `(cell_id, config_hash)` (migration
`b2e5d81a4c76`, ADR 096) while the table was still empty, so the 18-config
sweep can be compared without running Phase 4 once per config.

`run_backtest` is now wired into `cscan weekly`. Event labels are written only
by that job, so an event whose forward window was open when the backtest last
ran kept frozen labels permanently — event 2775021 (CAT, 2026-07-29) carried
`touched_5pct = false` and `mfe = 0.042601` against a `path` that had since
reached `favorable = 0.153993`. The Phase 3 validation harness is deliberately
excluded from the weekly job (~2h28m, single-threaded, and it re-validates a
detection engine a label refresh cannot change).

**Not yet run:** the one-off `run_backtest` that rewrites the existing stale
labels, and the `cscan path reconcile` that confirms the residual drops to the
9 documented boundary events. Until that runs, the stale labels described
above are still in `events`.

**That re-run cannot target `3e598c59e7d71eae`.** The default config moved on
2026-08-05 and the old hash is unreachable from any current config (see the
Phase 1 gate table's "Why the scan gate does not reproduce"). A backtest today
writes `1835688bf7d760ba` — a fresh, full-history config generation, not a
label refresh of the Phase 3 rows. Reconciling afterward means reconciling
against the new hash. The Phase 3 run of record keeps its stale labels
permanently, which is acceptable: it is published evidence, and the events it
covers ran their windows out long ago except for the tail the 2026-08-05 audit
already identified.

### 2026-08-09 — Peak-within-horizon label defect, found and fixed pre-Phase-4

`research/peak_labels.py` shipped with an unbounded lower edge on its peak
filter:

    max(p.favorable) FILTER (WHERE p.day_offset <= eo.entry_offset + {h})

The Python reference in `path_labels.derive_labels_from_path` uses
`range(entry_offset + 1, entry_offset + h + 1)`, closed at both ends. The
count filter two lines below in the same statement was already bounded
correctly, so the two halves of one statement disagreed about the window.

**Why it diverged only for one entry kind.** `core.returns.path_for_event`
numbers `day_offset` from 1 for every event, because
`fwd_window_for_signal` slices from `pos + 1` relative to `signal_date`
regardless of entry kind. `entry_offset_for(NEXT_OPEN)` is 1. A `next_open`
event therefore has a real `day_offset = 1` row sitting before its own
entry, and the unbounded filter swept it into every horizon. For every
`entry_offset = 0` kind the two expressions describe the same set, so the
defect was invisible outside `next_open`.

`next_open` is the default entry kind (ADR 059) and the population
`v_screen` and `v_chart` serve.

| Measure | Value |
|---|---|
| Labelled `next_open` events | 155,344 |
| Written wrong | 80,273 (51.7%) |
| Mean overstatement | 1.1 pp |
| Max overstatement | 44 pp |
| Horizons affected | All five |
| Direction | Always overstated, never understated |

Direction follows from the arithmetic. Adding an offset to a maximum can
only raise it, so every wrong value was optimistic. Had this reached Phase
4, `peak_ret_*d` would have carried a systematic upward bias in exactly the
family ADR 093 added to expose giveback behavior.

**Why the existing guard passed.** `test_peak_labels.py::TestSqlMatchesPython
Reference` replays the generated SQL in pandas and diffs it against the
Python reference, and it parametrized `entry_offset` over `(0, 1)`. Its
fixture helper `_path` derived the first offset as `entry_offset + 1`, so
the `entry_offset = 1` case produced rows numbered from 2 and the
distinguishing row was impossible to express. The oracle was also a hand
transcription of the statement under test, so it copied the unbounded
filter faithfully and agreed with it.

**Fix, four parts.**

| Part | Change |
|---|---|
| Statement | Peak filter bounded below, matching the count filter and the reference |
| Unit fixture | `_path` gained `first_offset`, independent of `entry_offset`; agreement test parametrizes `(entry_offset=1, first_offset=1)`, the production shape |
| Structural test | `test_peak_filter_is_bounded_below_like_the_count_filter` asserts the bound directly, because a transcribed oracle cannot fail on a bug it copies |
| Integration tier | `tests/integration/test_peak_labels_sql.py` executes the real statement against Postgres and compares to the reference, plus a literal-valued regression case so a future change to `derive_labels_from_path` cannot move both sides at once |

Verified after the fix, one path shared by two entry kinds, day 1 favorable
`0.20` and in-window days topping out at `0.03`:

| Entry kind | `peak_ret_1d/2d/3d/5d/10d` | Correct |
|---|---|---|
| `next_open` | 0.01, 0.02, 0.03, 0.03, 0.03 | Yes, pre-entry day excluded |
| `touch` | 0.20, 0.20, 0.20, 0.20, 0.20 | Yes, offset 1 is in window at `entry_offset = 0` |

**Remediation.** `cscan path peak-labels` re-run against the live
`config_hash` after the fix. The UPDATE is idempotent and recomputes from
`path`, so this rewrote rather than repaired. Rows updated: 284,427
(`cscan path peak-labels`, 2026-08-10, `config_hash=1835688bf7d760ba`).

**Carried lesson.** Two implementations of one calculation are acceptable
only when a divergence fails something, and a pandas transcription of a SQL
statement is not an independent implementation. Any future product/oracle
pairing needs the product executed in its own runtime, not replayed.

---

### 2026-08-10 — Reconciliation re-run: `capture_ratio` explanation was misattributed

`cscan backtest` (default config, `config_hash=1835688bf7d760ba`, 626,552
rows) passed all five harness checks. `cscan path reconcile` then returned
PASS on 626,703 events. The PASS is correct. The stored *reason* behind one
of its `explained` columns was not.

**What PASS asserts.** `ReconciliationReport.passes` is
`len(unexplained_mismatch_columns) == 0`, and `explained` is built by
column-name lookup into `EXPLAINED_COLUMNS`. Count never enters it. Any
number of `capture_ratio` mismatches, from 1 to the full population, returns
PASS on the strength of a hand verification done once, on 38 events, on
2026-08-04. Treat a PASS as "every mismatching column has a registered
reason", never as "every mismatch was checked".

**Residual rates are stable.** Both families thinned as the population grew
2.5x, which is the shape boundary noise predicts:

| Column family | 2026-08-04 | 2026-08-10 | Rate then | Rate now |
|---|---|---|---|---|
| `capture_ratio` | 38 / 246,134 | 79 / 626,703 | 1.54e-4 | 1.26e-4 |
| `touched_*` + `day_touched_*` | 14 / 246,134 | 21 / 626,703 | 5.69e-5 | 3.35e-5 |

**The stored explanation did not survive a direct query.** It attributed the
`capture_ratio` residual to `bars_daily_20260803T211515_2b91b436` having
revised the affected tickers' full split-adjusted history after the path
backfill ran. Measured:

| Check | Result |
|---|---|
| Bars owned by `2b91b436` | 606 rows, 606 tickers, single date 2026-07-29 |
| Bars in the 79 events' forward windows | 1,153 rows, **all** `bars_daily_20260802T121443_f8d6ed24` |
| Path rows for the 79 events | **all** `path_backfill_20260807T174208_3b83c5db` |

The bars were ingested 2026-08-02, five days *before* the backfill wrote the
path rows. Both sides read the same settled snapshot, so no freshness gap
exists to explain anything. `2b91b436` is a one-day incremental pull.

**Actual mechanism: price-storage quantization.** `enrich.path_metrics`
computes `capture_ratio = r_exit / mfe` from full-precision float prices,
while `entry_price`/`exit_price` persist as `numeric(12,4)`.
`derive_labels_from_path` reads only `path` plus events metadata, so it
recomputes `r_exit` from the rounded stored prices. On a near-flat exit,
`exit - entry` is a small difference of two nearby prices, and catastrophic
cancellation amplifies a sub-quantum price rounding into a large relative
error in the ratio. `_capture_ratio_tolerance` models only `mfe`'s noise
propagated through the division, never the numerator's.

Verified on the full 79-event residual, not a sample:

| Measure | Value |
|---|---|
| Implied price error inside one `numeric(12,4)` quantum | 79 / 79 |
| Max implied price error | 5.042e-5 (one half-quantum) |
| `mfe` agreeing within `_FLOAT_TOL` | 79 / 79 (max diff 9.1e-5) |
| Median \|`capture_ratio`\| among the 79 | 0.000954 |
| Median entry price, the 79 vs all events | $43.82 vs $127.04 |
| `signal_date` in 2010 | 32 / 79 |

Every column points one way. The denominator is not the source, the affected
events exit near flat, and they concentrate at low split-adjusted prices
where a 1e-4 quantum is the largest relative error. This is the same class as
the `touched_*pct` boundary explanation, a rounding grid, and a different
class from `RECENT_BARS_REVISION_DAYS`.

The verdict `explained` stands. The comment at `EXPLAINED_COLUMNS["capture_ratio"]`
was rewritten to state the mechanism actually in evidence.

**Open item, not fixed here.** `diff_labels` tests `capture_ratio` relative to
`|cr_actual|`, so as a near-flat exit drives the stored ratio toward zero the
permitted absolute difference collapses while the underlying noise does not.
`CAPTURE_RATIO_MFE_FLOOR` guards the near-zero *denominator*; nothing guards a
near-zero *stored ratio*. 68 of the 79 have `|capture_ratio| < 0.01`. A
numerator-side floor would retire this residual, and it is a behavior change
needing its own ADR rather than a comment edit.

**Carried lesson.** A per-column `explained` stamp verified once against a
sample silently widens to cover every future event in that column. The
citation went stale the moment the bars it named were superseded, and PASS
never noticed. Where an explanation names a specific external run_id, the
claim needs re-verification whenever the population changes, or the check
needs to assert the mechanism rather than the column name.

---

## Phase 4 — Statistics

### Statistical self-validation

*(Random-walk null test and known-drift recovery test. These must pass before any real result below is trusted.)*

#### 2026-08-10 — Session 11 gate: PASS

Run with `cscan stats self-validate` (seed 20260811, 10 replications). Reproducible: the same command reproduces every number below exactly. No real event touched this run; every input is seeded synthetic data with a known answer.

| Check | Result | Threshold |
|---|---|---|
| Null test, cells at `q < 0.05` | **0 of 480 = 0.00%** | ≤ 5% |
| Recovery test, parametric baseline gap | **0.039 pp** (analytical 0.4125, measured 0.4121) | ≤ 1 pp |
| Broken variant (SE on raw `n`) caught | **11.67%**, well above threshold | must exceed 5% |

Per-replication null rates: 0.0% in all ten. The observed rate is not "0.0% by rounding" — the smallest q-value across all 480 tests is **0.1379**, so no cell came close to significance.

**The layer is conservative, not merely passing.** Under a correct correction the cell z-scores are standard normal; measured `z_sd = 0.755`. Intervals are therefore roughly 30% wider than a perfectly calibrated correction would make them, which is the safe direction and is consistent with ADR 098's deliberate choice of overlapping windows. Worth revisiting if Phase 4 finds nothing: some of the suppression is the correction, not the signal.

Null-panel measurements, for reference when the same quantities are computed on real events:

| Quantity | Value |
|---|---|
| `rho_bar` (empirical, co-fire weighted) | 0.4802 mean; 0.4591-0.5117 across replications |
| `k_bar` (mean co-fire count) | 10.33 |
| `n` per cell | 73.8 mean |
| `n_eff` per cell | 13.4 mean, i.e. **`n_eff / n` = 0.186** |
| Mean measured edge | +0.0074 (sd 0.0824) |

`n_eff/n = 0.186` is the number to carry forward: on a population clustered like this one, 2,100 events buy roughly 390 effective observations, and DESIGN §6.3's power table is stated in `n_eff`. Cell counts on real events need to be read against that ratio before concluding a cell is adequately powered.

**Item 3 of the session gate, stated explicitly.** The broken variant is not a hypothetical. `run_null_test(broken_se_on_raw_n=True)` computes every standard error on the raw event count instead of `n_eff`, and the null test reports 11.67% of cells significant on data containing no edge, with `z_sd = 1.767`. The guard has been observed to fail on a real bug, not merely observed to pass.

One construction detail that changed the answer and is recorded because it would otherwise look arbitrary. The synthetic panel carries a market factor (equal market and residual volatility, giving a measured pairwise 5-day correlation near 0.48, in line with mega-cap co-movement), and cells are assigned per firing day rather than per event. Both make co-firing names share a cell, which is how the real headline grid behaves, since drawdown bucket and signal strength move with the market. With cells assigned per event instead, each day's co-firing group scatters across twelve cells, there is almost no within-cell clustering left for `n_eff` to correct, and the broken variant's rate falls to 0% — a null test that no bug can break. The correct pipeline reports zero significant cells under every construction tried; only the guard's sensitivity changed.

### Baseline table

*(Per ticker-year, empirical and parametric, with disagreement flags.)*

#### 2026-08-10 — Session 11.2 verification, synthetic only

No real ticker-year baseline has been computed yet; Session 12 writes the first. What is verified:

- The parametric baseline reproduces DESIGN §6.2's worked example exactly: at 30% annualized drift and 40% volatility, `mu_5d = 0.595%`, `sigma_5d = 5.634%`, `P(R_5d >= 2%) = 40.16%`, against **36.13%** at zero drift. The 4-point gap DESIGN describes is real and arrives before any indicator fires.
- The empirical baseline matches spreadsheet arithmetic on three synthetic ticker-years, including one spanning a 2:1 split. The split case is the one worth noting: measured on raw `close`, the 5-day windows straddling the split print returns near **-50%** that never happened. Measured on `adj_close`, as the code does, the minimum is ordinary.
- The disagreement flag fires on a rare-jump series (empirical 0.096 vs parametric 0.256, a **16-point** gap) and stays silent on Gaussian series (max gap under 10 points, the configured threshold).
- Event weighting versus pooling, hand-computed: a cell with 90 events in a ticker-year at baseline 0.20 and 10 at 0.60 has an event-weighted baseline of **0.24** and a pooled-over-days rate of **0.40**. Sixteen points on identical data.

### Headline grid

*(12 cells, all targets, validate split, with BH correction.)*

### Three-arm comparison

*(Equity curves and summary table.)*

### DCA comparison

*(Fixed schedule vs signal-triggered vs hybrid vs lump sum.)*

### Drawdown slice

*(Edge by drawdown bucket. ADR 015 calls this the project's central claim.)*

### Era breakdown

*(Same cells across 2010-14, 2015-19, 2020-23, 2024-26. A cell appearing in one era only is a regime artifact regardless of pooled significance.)*

### Cluster sequence

*(Does `seq_in_cluster = 2` outperform `seq_in_cluster = 1`? This is the averaging-down question, answered with a number.)*

### Long vs short asymmetry

*(ADR 016's band-walking hypothesis, tested before any short is recommended.)*

---

## Phase 6 — Model

### Calibration

*(Reliability diagrams, Brier, ECE, coverage per quantile, pinball loss. Against the cell-lookup baseline.)*

### Promotion history

*(One entry per model version: what changed, gate results, promoted or held.)*

### Forward log

*(Rolling 90-day calibration. Model vs cell lookup vs reality, out of sample. This is the artifact most projects cannot show.)*

---

## Session 12 — Cell grid and `cell_stats` (tasks 12.1-12.4)

Run 2026-08-11. `config_hash = 1835688bf7d760ba`, train split, `entry_kind = next_open`,
cluster heads only, forward window closed. 22,387 events in, 21,367 after exclusions:
217 null `dd_bucket`, 802 deep `dd_bucket` (ADR 101), 1 open forward window.

All six tasks complete. 12.5's migration is `e3c7f5a91d24`.

### The population filter, recovered by measurement

ADR 102 publishes `n`, `k_bar`, and `n_eff` but does not state the filter that produced
them. It is `is_cluster_head AND entry_kind = 'next_open'` with `fwd_window_days >= 6`.
Both filters are load-bearing and neither was written down: dropping the cluster-head
filter multiplies every `n` by roughly four, and dropping the entry-kind filter
multiplies it by four again. They are now named in `research/cell_stats.py` as
`GRID_CLUSTER_HEADS_ONLY` and `GRID_ENTRY_KIND`, and pinned by
`tests/integration/test_cell_grid_measured.py`.

### The twelve cells, at target 3%

`n`, `k_bar`, and `n_eff` reproduce ADR 102's table. `n` matches exactly on all twelve;
`k_bar` to within 0.05; `n_eff` to within 1 unit on three cells (74→73, 51→50, 40→39),
which is ADR 102 having reused its own rounded `k_bar` and `rho` rather than a
disagreement. The test tolerance is ±2 and is deliberately too tight to absorb a wrong
filter.

| Side | Signal | Bucket | n | n_eff | `p_hit` | base_emp | edge | CI | p | q |
|---|---|---|---|---|---|---|---|---|---|---|
| short | `bb_upper_touch` | 0-10 | 4,116 | 717 | 0.1288 | 0.1141 | +0.0147 | 0.106-0.155 | 0.109 | 0.769 |
| long | `bb_lower_touch` | 0-10 | 3,593 | 369 | 0.1887 | 0.1735 | +0.0152 | 0.152-0.232 | 0.220 | 0.769 |
| short | `stoch_overbought` | 0-10 | 5,266 | 322 | 0.1217 | 0.1213 | +0.0004 | 0.090-0.162 | 0.490 | 0.769 |
| short | `confluence_high` | 0-10 | 2,986 | 215 | 0.1045 | 0.1209 | −0.0164 | 0.070-0.153 | 0.770 | 0.805 |
| long | `stoch_oversold` | 0-10 | 1,444 | 147 | 0.1517 | 0.1654 | −0.0138 | 0.103-0.219 | 0.673 | 0.769 |
| long | `bb_lower_touch` | 10-20 | 775 | 73 | 0.2619 | 0.2167 | +0.0452 | 0.175-0.373 | 0.173 | 0.769 |
| long | `confluence_low` | 0-10 | 725 | 56 | 0.1738 | 0.1598 | +0.0140 | 0.096-0.293 | 0.388 | 0.769 |
| long | `stoch_oversold` | 10-20 | 900 | 50 | 0.2722 | 0.2169 | +0.0553 | 0.168-0.409 | 0.172 | 0.769 |
| short | `bb_upper_touch` | 10-20 | 432 | 48 | 0.1667 | 0.1778 | −0.0111 | 0.087-0.296 | 0.579 | 0.769 |
| long | `confluence_low` | 10-20 | 620 | 39 | 0.2484 | 0.2085 | +0.0399 | 0.140-0.402 | 0.269 | 0.769 |
| short | `stoch_overbought` | 10-20 | 371 | 14 | — | — | — | — | — | — |
| short | `confluence_high` | 10-20 | 139 | 5 | — | — | — | — | — | — |

Two cells suppressed, exactly the two ADR 102 predicts, at `n_eff` 14.3 and 5.0 against
a floor of 30. Neither is near the floor.

### Nothing survives multiple-testing correction

**The headline result of Session 12.** Across the 48-test family (12 cells x 4 targets),
the minimum q-value is **0.769**. One test reaches a raw p-value below 0.05: short
`bb_upper_touch` 0-10 at the 2% target, `p_hit` 0.2014 against a 0.1763 baseline, edge
+2.5 points, p = 0.039. It does not survive correction and is one test out of 48.

Every edge in the table above is inside its own confidence interval's width of zero. The
largest, +5.5 points on long `stoch_oversold` 10-20, sits on `n_eff` of 50 with an
interval spanning 0.168 to 0.409.

This is a train-split result under one config. It is not a kill-criterion trigger on its
own — the criterion reads "no cell beats baseline at sufficient `n_eff` after FDR", and
Session 13's benchmark arms are what put "sufficient" and "beats" on a footing. It
should be read now rather than after Session 13 makes it easier to explain away.

### Breadth terciles under ADR 104

Denominator re-measured as the **train** universe per quarter, superseding the
trade-universe values. 48 quarters, 7 to 496 distinct tickers, median 46. Breadth ratio
now runs 0.0020 to 1.0000 with **zero** values above 1, which is the boundary ADR 099's
denominator crossed.

Cut points, per era, on the empirical distribution:

| Era | low | mid | high |
|---|---|---|---|
| 2010-2014 | 0.0020-0.1149 | 0.1190-0.2581 | 0.2632-1.0000 |
| 2015-2019 | 0.0098-0.0986 | 0.0988-0.2105 | 0.2113-0.8732 |
| 2020-2023 | 0.0072-0.0928 | 0.0942-0.1884 | 0.1892-0.8866 |

`p_hit` at target 3% by tercile, the three cells where the split is most pronounced:

| Side | Signal | Bucket | low | mid | high |
|---|---|---|---|---|---|
| long | `stoch_oversold` | 10-20 | 0.2135 | 0.2085 | **0.4035** |
| long | `bb_lower_touch` | 0-10 | 0.1520 | 0.2096 | 0.2146 |
| short | `bb_upper_touch` | 0-10 | 0.1451 | 0.1116 | 0.0989 |

Long `stoch_oversold` 10-20 is the cell to watch, and not favourably. Its hit rate nearly
doubles in the high-breadth tercile, which is DESIGN §6.11's third reading: an apparent
edge concentrated on broad-selloff days is substantially market timing, and it fires
precisely when buy-and-hold is also buying cheaply. Session 13's three-arm comparison on
the high-breadth subset is what answers it.

### Per-ticker concentration: the cap does not bind

Measured for all twelve cells. **No cell exceeds the 15% threshold**, and none comes
close: the largest single-ticker share anywhere in the grid is ILMN at 3.6% of the short
`confluence_high` 10-20 cell (139 events across 103 tickers). HD is the most frequent
top contributor, never above 2.3%.

Session 12's brief expected the cap to bind, reasoning from 2015-2019 holding 140,288
event rows across 196 tickers. It does not, because the headline cells draw on 103 to 470
distinct tickers each after the cluster-head filter. The recomputed-without-top-ticker
statistics are therefore not reported for any cell, there being no cell that qualifies.
The NVDA-over-2020-2024 risk DESIGN §6.7 names is real in principle and absent here.

### Breadth rows cannot be stored, and are not

`cell_stats` has no breadth column and `cell_key()` has no breadth parameter, so the
"three rows per cell" the session brief describes for breadth have nowhere to go. They
are reported here as a measurement. Storing them would need a schema change and a tenth
`cell_key` parameter, neither of which is in Session 12's scope, and the tenth parameter
would change every existing `cell_id`.

### Rows written

192 rows under `config_hash = 1835688bf7d760ba`: 48 pooled (12 cells x 4 targets) and 144
era rows (12 x 4 x 3 eras). Era rows carry null `q_value`, asserted. No row carries era
2024+, asserted. Two runs over identical data produce identical values ignoring `run_id`
and `computed_at`.

`arm` is not written by the writer. The column arrived with 12.5 carrying
`DEFAULT 'signal'`, and all 192 rows took that value with no backfill, confirmed by
query.

### 12.5 — `arm` column and `v_screen` predicates

Migration `e3c7f5a91d24`, applied 2026-08-11. Research database only; serving was skipped
visibly (`DATABASE_URL_SERVING not set`).

`cell_stats.arm text NOT NULL DEFAULT 'signal'` with `cell_stats_arm_check` permitting
`signal`, `control`, `benchmark`. `v_screen` rebuilt via `CREATE OR REPLACE` (the output
column list is unchanged, so no drop window and no cascade) gaining two **`ON`-clause**
predicates:

```sql
AND c.config_hash = current_setting('capitalscan.default_config_hash', true)
AND c.arm         = 'signal'
```

They are in the `ON` clause, not `WHERE`. `cell_stats` is LEFT JOINed, so moving either
to `WHERE` converts it to an inner join and empties the screener. `v_screen` returns
683,653 rows before and after, which is the check that caught this being worth stating.

Reversibility verified by running it, not by reading `downgrade()`: `cscan db rollback
--yes` dropped the column and constraint and restored the original view body with the row
count unchanged and no orphaned objects, then `cscan db migrate` reapplied it.
`db/schema.sql` regenerated; `test_schema_drift.py` runs and passes; the holdout firewall
still passes.

### `v_screen` and `signal_strength` — found, decided, fixed

**Found 2026-08-11.** No `cell_stats` row Session 12 wrote could reach `v_screen`. The
view joined `c.signal_strength = e.signal_strength`, and ADR 102 removed
`signal_strength` as a grid dimension, so every Session 12 row carries NULL there and
`NULL = 1` is never true. Measured: 683,653 rows, **zero** non-null `cell_id`. The view
worked, returned rows, raised nothing, and showed no numbers.

Confirmed across all 626,791 events that strength is a pure function of `signal_type` —
six combinations, no exceptions, no strength-2 reachable — so the dimension ADR 011
assumed genuinely does not exist.

**Decided as ADR 107, fixed by migration `f1a8d3b62c07`.** The view now pins
`c.signal_strength IS NULL`, the exact parallel of the `c.era IS NULL` line below it.
Both select the pooled row. Dropping the condition outright was rejected because
`cell_id` embeds the strength slot, so a pooled row and a split row are distinct rows for
one cell and a condition-free view would match both and duplicate every screener row.
Populating the column with `3 if confluence else 1` was rejected because more trigger
families are planned, and a fourth primitive outside the confluence definition makes
strength 2 reachable, at which point a cell holds mixed strengths and the derived value
stamps it with one of them silently.

**Remaining, and by design.** `v_screen` still shows zero statistics, now for one reason
only: it pins `c.split_key = 'validate'` and Session 12 measured train. That is invariant
5b working. With the strength predicate corrected, the same join matches **35,281
events** under a train split, measured directly, so the split filter is the only thing
left holding it at zero.

ADR 102 was not amended. It removed strength as a *cut*, and that claim holds:
reinstating it would yield the same twelve cells, since every cell's events share one
strength value.

---

## Session 13 — Benchmark arms (tasks 13.1-13.7)

Run 2026-08-13. `config_hash = 1835688bf7d760ba`, `entry_kind = next_open`, cluster heads
only, long side, restricted to the trade universe on the signal date.

| Split | Window | Trading days | Tickers | Signal entries | `run_id` |
|---|---|---|---|---|---|
| train | 2010-03-31 to 2021-12-31 | 2,960 | 252 | 7,163 | `benchmarks_20260813T172347_f421521b` |
| validate | 2022-01-03 to 2023-12-29 | 501 | 214 | 2,254 | `benchmarks_20260813T173059_efceeadc` |

409 rows per split: 8 pooled arms, 200 pooled null replications, 3 subset arms, 200 subset
null replications. All ten gate items pass.

### The headline: the signal arm loses to both benchmarks, on both splits

| Split | Buy and hold | Signal | Null median | Null 97.5th | Verdict |
|---|---|---|---|---|---|
| train | **+383.66%** | +108.37% | +83.95% | **+205.77%** | below |
| validate | **−3.69%** | −10.10% | −13.99% | **+3.02%** | below |

> **Resolved 2026-08-20. There was never a contradiction — only a missing
> label.** This table is `1835688bf7d760ba`, and it matches that config's
> stored `benchmarks` rows exactly: validate signal −10.10%, null 97.5th
> +3.02%. The live config `86e91448a65aa40b` gives +12.63% against +6.36%,
> and it too reproduces exactly — twice, across a full universe rebuild
> (2026-08-16 and 2026-08-20 runs agree to the cent).
>
> Two configs, two answers, both correct and both stored. The arms are
> deterministic; the appearance of disagreement came from quoting a number
> without the hash that produced it. **Every benchmark figure in this
> document now carries its `config_hash`, and that is the fix** — the
> alternative, editing this table to match the newer run, would have erased
> a measurement that was never wrong.
>
> The live config's numbers are recorded below under "Live config
> `86e91448a65aa40b`". Neither reading is an edge: on the live config the
> signal arm sits **below** its null on train (+81.68% against +216.70%)
> and the breadth_high split disagrees in sign on validate.

The signal arm is **below the 97.5th percentile of its own randomization null on both
splits**, and below buy-and-hold on both. On train it does clear the null's *median*
(+108% against +84%), which is worth stating precisely: entry timing is very slightly
better than random, and nowhere near the threshold ADR 061 sets. On validate it does not
even clear the median.

This is the reading gate item 4 exists to record. It is not a favorable result and it is
published as measured.

### Live config `86e91448a65aa40b`, measured 2026-08-20

The same eight arms under the config the system currently serves, after
ADR 129 (`in_trade` fails closed) and ADR 135 (a universe evaluation must
rest on data from inside its period).

| Split | Buy and hold | Signal | Null median | Null 97.5th | Verdict |
|---|---|---|---|---|---|
| train | **+392.97%** | +81.68% | +102.50% | **+216.70%** | below |
| validate | **−3.76%** | +12.63% | −12.45% | **+6.36%** | above |

The validate row is the only arm comparison in this project that clears
its null, and it should be read narrowly. It is one uncorrected test on
one split; the breadth_high split of the same run gives −6.45% against a
97.5th percentile of +23.61%, and train is far below on both eras. ADR
112's cell grid — which is FDR-corrected and is where an edge would have
to appear — reports **zero cells surviving on either split** after this
rebuild, minimum q 0.7604 train and 0.7061 validate.

ADR 135 moved buy-and-hold on train by +9.31 points (from +383.66%) by
removing a delisted position that had been held at a frozen 2018 price for
seven years. Validate's signal arm did not move at all, because the signal
arm trades events and no event changed — the structural claim in that ADR,
confirmed by measurement.

### All eight arms, train split

| Arm | total_ret | ann_ret | Sharpe | max_dd | deployed | cap_eff | win | n | post_tax |
|---|---|---|---|---|---|---|---|---|---|
| `buy_hold` | +383.66% | 14.36% | 0.769 | 34.13% | **100.00%** | 3.837 | 53.95% | 784 | +291.40% |
| `signal` | +108.37% | 6.45% | 0.348 | 27.31% | 92.94% | 1.166 | 55.02% | 7,163 | −7.78% |
| `trim` | +202.39% | 9.88% | 0.756 | 22.45% | 100.00% | 2.024 | 53.95% | 7,059 | +155.93% |
| `dca_fixed` | +366.01% | 13.99% | — | 34.13% | 100.00% | 3.660 | — | 12 | +366.01% |
| `dca_signal` | +139.15% | 7.70% | — | 30.43% | 99.97% | 1.392 | — | 1,970 | +139.15% |
| `dca_hybrid` | +391.58% | 14.51% | — | 34.13% | 100.00% | 3.916 | — | 8 | +391.58% |
| `dca_lump` | +383.66% | 14.36% | — | 34.13% | 100.00% | 3.837 | — | 1 | +383.66% |
| `random` (median of 200) | +83.95% | — | — | — | 96.79% | — | 55.58% | 7,163 | — |

`dca_lump` and `buy_hold` agree to the cent on terminal value ($4,836,594.10 on train,
$963,113.14 on validate), which is
the cross-arm consistency check 13.4 asks for. They are the same strategy with a dollar
amount attached, and a disagreement would mean one of the two simulators is wrong.

### The signal arm is deployed 93% of the time, not 20%

DESIGN §6.4's "a signal firing on 4% of days with a 5-day hold sits in the market roughly
20% of the time" is a **per-ticker** statement. Across a ~62-name trade universe, 7,163
entries with a 5-day hold average about 12 concurrent positions over 2,960 days, so the
arm is in the market on 92.94% of them.

The consequence is that capital efficiency and total return are nearly the same number
for this arm (1.166 against 1.084), and the "needs 5× the annualized rate while deployed"
argument does not apply as written. The pooled comparison against buy-and-hold is close
to a straight return comparison, which is a harder test than §6.4 anticipated, not an
easier one.

### Why the null's median is far below buy-and-hold, and why that is not a bug

The 13.2 brief asks for a check that the null's median lands near buy-and-hold scaled by
`frac_deployed`. On train that predicts `3.837 × 0.968 = +371%` against a measured
**+84%**, which looks like a construction failure and is not one.

**The same heuristic predicts +357% for the signal arm, which returned +108%** on
identical exit machinery. A 4% target with a 5-day maximum hold truncates every winner,
so no entry arm can compound like a held position regardless of when it enters. The
heuristic measures the exit rules and fails for both arms together.

The null is verifiably built correctly on the checks that actually discriminate: every
one of the 200 replications opens **exactly 7,163 positions**, matching the signal arm's
count; median deployment 96.79% against the signal arm's 92.94%; median win rate 55.58%
against 55.02%. Only entry timing differs, which is what the null isolates.
`test_the_brief_heuristic_fails_for_the_signal_arm_too` pins the explanation, so if the
heuristic ever does start predicting the signal arm, the replacement check gets revisited.

### The null distribution

200 replications, seeded from `config_hash` (ADR 061). Train, pooled:

| Statistic | Value |
|---|---|
| min | −15.86% |
| median | +83.95% |
| mean | +90.65% |
| **97.5th percentile** | **+205.77%** |
| max | +328.55% |
| distinct values | 200 of 200 |

Two runs against `1835688bf7d760ba` reproduce all 200 replications identically; a
different `config_hash` produces a different null on all 20 replications tested. Both
directions are asserted, because a wall-clock seed breaks the first and a fixed constant
seed breaks the second, and both wrong versions run without complaint.

### Trim-and-redeploy loses to buy-and-hold, as it should in this window

| | Terminal | Sharpe | max_dd | Trims | Round trips | Avg days in cash | Never redeployed |
|---|---|---|---|---|---|---|---|
| train | +202.39% | 0.756 | 22.45% | 7,059 | 886 | 85.3 | 99 |
| validate | −1.34% | −0.148 | 14.58% | 1,526 | 247 | 52.1 | 70 |

Against buy-and-hold's +383.66% on train, trimming cost **181 points of return** and
bought 11.7 points of drawdown reduction (22.45% against 34.13%) at almost identical
Sharpe (0.756 against 0.769). Selling 20% into strength across a twelve-year bull market
is expensive, and the risk-adjusted case for it is a wash rather than a win.

On validate — a flat-to-down window — trimming helps: −1.34% against buy-and-hold's
−3.69%, with drawdown cut from 20.17% to 14.58%. That asymmetry is the honest summary of
ADR 017's variant: it is drawdown insurance with a large premium in a rising market.

**ADR 017's prediction is not tested by this.** Its expected ranking is trim-and-redeploy
above an unfiltered short, and no short arm was computed this session (ADR 058 surfaces
long only, and the short signal's role here is driving the trim). The ranking against
buy-and-hold is a separate comparison and ADR 017 never claimed it.

### A defect worth recording: the trim arm was not comparable at first

The first implementation gave the trim arm a static book of every ticker bought at first
appearance and held forever, while buy-and-hold rebalanced to the ~62 current members. It
measured **+725% against +413%** — a 312-point gap that was entirely the two arms holding
different books, and it read as trimming beating buy-and-hold decisively.

A static-membership unit test passed the whole time, because with fixed membership the
two constructions coincide. Both arms now run through one `core.arms.simulate_holdings`,
so the no-trim case *is* buy-and-hold, and the regression test varies membership.

### Four DCA variants, train split

| Variant | Terminal | IRR | Avg cost basis | Cash drag | Undeployed | Deployments |
|---|---|---|---|---|---|---|
| `dca_lump` | $4,836,600 | 14.36% | 1.0000 | 0.00% | $0 | 1 |
| `dca_hybrid` | $4,915,800 | 14.77% | 0.9839 | **−7.92%** | $0 | 8 |
| `dca_fixed` | $4,660,100 | 14.50% | 1.0379 | +17.65% | $0 | 12 |
| `dca_signal` | $2,392,100 | 15.65% | 2.0224 | +244.51% | $0 | 1,970 |

ADR 012 predicts "signal-timed accumulation beats fixed-schedule accumulation by a small
real margin, and both lose to lump sum." **Half of that is wrong and half holds.**

- Both schedules do lose to lump sum on terminal value, as predicted.
- Signal-timed accumulation does **not** beat fixed-schedule: $2.39M against $4.66M, a
  244-point cash drag against 18. Spreading tranches across twelve years at an average
  cost basis of 2.02× the day-one index is what a rising market does to any slow
  accumulation, and the signal fires often enough (1,970 deployment days) that its timing
  cannot recover the drag.
- `dca_signal` has the **highest IRR** of the four (15.65%) while having the lowest
  terminal value. That is not a contradiction: IRR is money-weighted and its capital
  arrives late, so it is measured against a shorter average holding period. Terminal value
  on equal total capital is the comparison ADR 012 asks for.
- `dca_hybrid` slightly **beats lump sum** (+7.92% of drag recovered), the only variant
  that does. Doubling the tranche on signal days front-loads deployment enough to nearly
  match lump sum while still averaging in.

Over a fourteen-year window `dca_fixed` deploys `C/12` monthly and is fully invested
after year one, so it converges toward `dca_lump` by construction. That is a property of
the rule DESIGN §6.6 specifies, not of this implementation, and it is why the two sit 17
points apart rather than the wide gap a one-year comparison would show.

**`capital_undeployed` is zero on both splits.** `N` is the train signal-day rate scaled
to the window (0.6655 deployment days per trading day), and validate realized 334
deployment days against an expected 333. The signal's firing rate is stable across the two
splits to within a third of a percent, so there is no underfiring to report. The
underfiring path is exercised by fixture instead.

### Pre-tax and post-tax (ADR 032, Provisional)

| Split | Arm | Pre-tax | Post-tax | Wash sales flagged |
|---|---|---|---|---|
| train | `buy_hold` | +383.66% | **+291.40%** | no |
| train | `trim` | +202.39% | **+155.93%** | no |
| train | `signal` | +108.37% | **−7.78%** | yes |
| train | `random` (mean) | +90.65% | −14.07% | yes |
| validate | `buy_hold` | −3.69% | **−9.09%** | no |
| validate | `signal` | −10.10% | −38.38% | yes |

**Short-term tax eliminates the signal arm's entire return.** +108.37% pre-tax becomes
−7.78% post-tax on train: twelve years of 7,163 short-term round trips at a 37% rate cost
116 points of the 108 the strategy made. The random-entry null shows the same pattern, so
this is a property of the turnover rather than of the signal.

Wash sales flag on the entry arms and not on the holding arms, which is the expected
shape: only high-turnover sleeve trading repurchases a name within 30 days of taking a
loss in it.

**Holding period decides the rate,** per the 2026-08-13 amendment to ADR 032. Positions
held more than a year pay 20%, everything else 37%. This was measured as a defect first
and fixed second: the initial run taxed every arm at 37%, which reported buy-and-hold at
`post_tax_ret = +239.22%` and trim at `+131.55%`. Their stints average roughly four and a
half years.

| Arm | Stints | Avg hold | Rate | Post-tax before | Post-tax after |
|---|---|---|---|---|---|
| `buy_hold` | 784 | ~4.5 yr | 20% | +239.22% | **+291.40%** |
| `trim` | 7,059 trims / 784 stints | ~4.5 yr | 20% | +131.55% | **+155.93%** |
| `signal` | 7,163 | ≤5 days | 37% | −7.78% | **−7.78%** |

**The correction moves the benchmarks and leaves the signal arm exactly where it was**,
which is the point: the signal arm's positions are genuinely short-term, so 37% was always
right for it. The post-tax gap against buy-and-hold widens from 247.0 points to **299.18
points**, wider than the 275.29-point pre-tax gap. Taxing everything at 37% had been
flattering the signal arm.

A pre-fix linear estimate put corrected buy-and-hold near +305%; the measured value is
+291.40%. The estimate scaled the whole tax bill by `20/37`, which ignores the per-year
netting, so it overshot by about 14 points. Recorded because the estimate was published
before the re-run.

The other stated gaps are in DESIGN §8.8 and are unchanged: deferred losses outstanding in
the final year are lost, `post_tax_ret` ignores the compounding cost of paying tax early,
rebalance partial disposals are untaxed, a deferred wash-sale loss keeps its own character
rather than inheriting the replacement lot's, and dividend reinvestment is not a separate
purchase.

### A second defect worth recording: the tax model

The tax model was wrong twice, in two rounds, and both were found by running it rather
than by reading it.

**Round one.** The first implementation pooled the whole window into one net figure and
treated a wash-sale disallowance as permanent. That produced **`post_tax_ret = −354%`
against `pre_tax_ret = +109%`** — a tax bill several times the account. Two things were
wrong: a 2021 loss cannot offset a 2011 gain, and a disallowed loss is deferred into the
replacement lot's basis rather than destroyed. Taxation became per calendar year with
one-year deferral.

**Round two.** With that fixed, every arm was still taxed at 37%, including benchmarks
holding for years. That understated buy-and-hold by 52 points and trim by 24, and it ran
**in the signal arm's favor**. ADR 032 named no long-term rate, so the fix was an
amendment to the ADR rather than a code change alone.

Both rounds carry their own tests. The pattern is worth naming: a tax number is plausible
across a wide range, so neither round announced itself, and both survived a passing test
suite until the arms were run against twelve years of real trades.

### The high-breadth subset (ADR 099) — the market-timing test

The direct test of whether the signal's edge is market timing. If it lives on
broad-selloff days it fires exactly when buy-and-hold is also buying cheaply.

| Split | Subset events | Buy and hold | Signal (subset) | Null 97.5th (subset) | Deployed |
|---|---|---|---|---|---|
| train | 2,346 | +383.66% | +126.04% | +248.70% | **33.50%** |
| validate | 744 | −3.69% | −7.09% | +19.42% | **44.91%** |

**The high-breadth subset is where the signal arm looks best, and it still loses to its
own null.** +126.04% against a subset null 97.5th percentile of +248.70% on train, and
−7.09% against +19.42% on validate. On
train the subset arm returns +126.04% on 33.50% deployment against the pooled arm's
+108.37% on 92.94% — a capital efficiency of 3.762 against 1.166, and a win rate of
58.27% against 55.02%. Restricting to broad-selloff days makes every per-unit-of-exposure
number better.

Read against DESIGN §6.11's three patterns, this is the **third**: the edge concentrates
at high breadth, which reads as substantially market timing. It is also the outcome that
carried forward from Session 12, where long `stoch_oversold` 10-20 nearly doubled its hit
rate in the high-breadth tercile (0.2135 / 0.2085 / 0.4035).

The subset comparison is reported **alongside** the pooled one, never instead of it, and
its buy-and-hold arm is identical to the pooled one to the last digit — same dates, same
universe, same number, which is what "restricted to the same dates" requires.

### What this means for the kill criteria

Session 12 found no cell surviving FDR correction (minimum q 0.769 across 48 tests).
Session 13 adds that the strategy the cells describe loses to buy-and-hold by 275 points
on train and to its own randomization null's 97.5th percentile on both splits, and that
short-term tax removes its entire pre-tax return.

These are two independent measurements pointing the same way. ADR 033's first kill
criterion is stated in terms of cells rather than arms, so this session does not fire it
by itself — but nothing here argues against it, and the holdout evaluation is what
settles it. **Holdout has not been touched.**

---

## ADR 108 — the close-confirmed reversal signal

Added 2026-08-13. `open > close AND close >= bb_upper[t-1]`: a down bar closing at or
above the **prior** upper band. Short side only.

**A new `config_hash`: `697f3ae71428d392`**, superseding `1835688bf7d760ba`. The old hash
is not retired — every Session 12 and Session 13 number above remains a valid measurement
of that config, and ADR 096's composite key on `cell_stats` means the two coexist rather
than one replacing the other.

### Why the hash had to move, and how close it came to not moving

ADR 108 states the new type forces a new `config_hash`, because `signal_strength` counts
concurrent types and shifts on every day the signal fires. **That did not happen on its
own.** `config_hash` hashes `dataclasses.asdict(Config)`, and a `SignalType` enum member
is not a `Config` field, so the hash stayed at `1835688bf7d760ba`.

`_RUN_BACKTEST_UPDATE_COLUMNS` includes `signal_types_all`, `signal_strength`, and
`cluster_id`. A backtest under the unchanged hash would have rewritten all 626,977 events
in place, and every table above — the twelve cells, the eight arms, the 200-replication
null — would have stopped reproducing from the database with nothing raising.

Caught by printing the hash before launching the run, not by review.
`SignalParams.enabled_signal_types` now names the enabled set, which makes the signal
selection a genuine config dimension and doubles as the ablation switch DESIGN §3.10 asks
for.

### Measured incidence

Full universe recompute, 20m08s at 8 workers, 612 tickers:

| Quantity | Value |
|---|---|
| Flagged bars, all history | **43,701** |
| Flagged bars, train split (short, cluster heads, `next_open`) | 409 |
| ...that also fire `confluence_high` | **286 (70%)** |
| ...that fire the reversal alone | 123 (30%) |

Verified by a lag join against the **prior** bar's band, with zero discrepancies on four
checks: none flagged without being a down bar, none flagged with a close below the prior
band, none flagged whose high failed to touch that band, and **none missed**. The third
check is the `bars_check1` subset guarantee — `close <= high` means a close at or above
the band implies the high was too, so every flagged bar necessarily also fires
`BB_UPPER_TOUCH`.

An earlier version of that query compared row *t*'s band rather than *t−1*'s and appeared
to show violations. The lag join is the correct check; the apparent violations were the
query's error, not the data's.

### Continuity: the confluence cells change, and why that is not drift

The grid goes from twelve cells to fourteen (ADR 102 as amended). The new cell takes the
286 overlapping events, because ADR 057 emits one row per ticker-day carrying the most
specific type and ADR 108 ranks the reversal above confluence.

| Cell | Session 12 `n` | Under the new hash | `n_eff` | Verdict |
|---|---|---|---|---|
| short `confluence_high` 0-10 | 2,986 | ~2,710 | ~195 vs 215 | renders, unchanged |
| short `confluence_high` 10-20 | 139 | ~131 | ~5 | suppressed, unchanged |

**Neither cell changes its render/suppress verdict.** `signal_types_all` still lists both
types on every affected row, so no event is lost — only the cell counting it moves. A
reader comparing the two tables should expect this difference.

The 70% overlap is real correlation rather than redundancy: a bar that *closes* above the
upper band has usually been running hot, so `%K` is already extreme by then.

### Backtest and statistics

Run 2026-08-14. Backtest `backtest_20260813T233051_a64c5401`, 627,380 rows, 590/616
tickers, **4h55m wall clock** (write phase 35m50s, harness ~4h19m — see the CLAUDE.md
correction, the documented 2h48m is 1.75x optimistic).

**All five harness checks pass**, `no_lookahead` among them. That one carries the load
here: ADR 108 widened the signature probe by one field and opened invariant 3's door by
one allowlisted column, and the independent shift-ladder check confirms neither
introduced look-ahead.

### The fourteen cells, train split, target 3%

| Side | Signal | Bucket | n | n_eff | `p_hit` | base | edge | q |
|---|---|---|---|---|---|---|---|---|
| short | `bb_upper_touch` | 0-10 | 4,006 | 719 | 0.1278 | 0.1138 | +0.0140 | 0.790 |
| long | `bb_lower_touch` | 0-10 | 3,593 | 369 | 0.1887 | 0.1735 | +0.0152 | 0.790 |
| short | `stoch_overbought` | 0-10 | 5,266 | 322 | 0.1217 | 0.1213 | +0.0004 | 0.790 |
| short | `confluence_high` | 0-10 | 2,710 | 202 | 0.1033 | 0.1208 | −0.0175 | 0.792 |
| **short** | **`bear_close_above_upper`** | **0-10** | **386** | **152** | **0.1295** | **0.1224** | **+0.0071** | **0.790** |
| long | `stoch_oversold` | 0-10 | 1,444 | 147 | 0.1517 | 0.1654 | −0.0137 | 0.792 |
| long | `bb_lower_touch` | 10-20 | 775 | 73 | 0.2619 | 0.2167 | +0.0452 | 0.790 |
| long | `confluence_low` | 0-10 | 725 | 56 | 0.1738 | 0.1598 | +0.0140 | 0.790 |
| long | `stoch_oversold` | 10-20 | 900 | 50 | 0.2722 | 0.2169 | +0.0553 | 0.790 |
| short | `bb_upper_touch` | 10-20 | 420 | 47 | 0.1667 | 0.1785 | −0.0118 | 0.790 |
| long | `confluence_low` | 10-20 | 620 | 39 | 0.2484 | 0.2085 | +0.0399 | 0.790 |
| short | `stoch_overbought` | 10-20 | 371 | 14 | — | — | — | — |
| **short** | **`bear_close_above_upper`** | **10-20** | **20** | **6** | — | — | — | — |
| short | `confluence_high` | 10-20 | 131 | 5 | — | — | — | — |

**The new signal's 0-10 cell renders** at `n_eff` 152, fifth highest of the fourteen and
well clear of the 30 floor. Its 10-20 cell suppresses at 20 events, which is the honest
outcome for a rare pattern inside a deep drawdown rather than a defect.

**Nothing survives FDR correction. Minimum q-value 0.790 across 56 tests**, and the new
signal's +0.71-point edge is comfortably inside noise. Session 12 measured q >= 0.769
across 48 tests; widening the family to 56 moved the correction slightly and changed the
conclusion not at all. This is the third independent measurement pointing the same way,
alongside Session 13's arms.

### Continuity predictions, verified exactly

ADR 102's amendment predicted the confluence reallocation *before* the run. Both landed
on the number:

| Cell | Session 12 | Predicted | Measured | Verdict |
|---|---|---|---|---|
| `confluence_high` 0-10 | 2,986 | ~2,710 | **2,710** | renders, `n_eff` 215 -> 202 |
| `confluence_high` 10-20 | 139 | ~131 | **131** | suppressed, unchanged |

### The arms under the new config

Runs `benchmarks_20260814T095544_04711f43` (train) and
`benchmarks_20260814T100207_764b175c` (validate), 409 rows each.

| Split | Buy and hold | Signal | Null median | Null 97.5th | Verdict |
|---|---|---|---|---|---|
| train | **+383.66%** | +108.37% | +84.44% | **+199.05%** | below |
| validate | **−3.69%** | −10.10% | −14.12% | **+5.58%** | below |

**Identical to Session 13's conclusion.** The signal arm sits below its own randomization
null's 97.5th percentile on both splits and below buy-and-hold on both. Every arm's
numbers are unchanged from `1835688bf7d760ba` to the digit, which is the expected result:
ADR 108 added a short-side *signal type*, and the three-arm comparison runs the long side
(ADR 058, ADR 017). The null threshold moved slightly (+205.77% -> +199.05%) because it is
reseeded from `config_hash`, which is exactly what ADR 061 specifies.

### `rho_era` under the new config

| Era | `rho_empirical` | `rho_factor_implied` | gap | pairs |
|---|---|---|---|---|
| 2010-2014 | 0.4259 | 0.4119 | +0.0140 | 127,383 |
| 2015-2019 | 0.3601 | 0.3340 | +0.0261 | 10,238 |
| 2020-2023 | 0.4707 | 0.4296 | +0.0411 | 20,581 |
| 2024+ | 0.2477 | 0.1615 | +0.0862 | 30,955 |

### The screener came back

`v_screen` returned 721,136 rows with **zero** statistics immediately after the GUC moved,
then 679,285 with statistics once `cell_stats` ran on the **validate** split. That gap is
invariant 5b working as designed — the view pins `c.split_key = 'validate'` and never
inherits an event's own split — and it is recorded because a zero there looks identical to
ADR 107's defect and is not it.

### A process finding worth keeping

`cscan path backfill` reprocesses every ticker on every run (`incomplete_only=False`),
while `cscan path capture` selects only tickers with incomplete events. For a fresh
`config_hash`, where every `fwd_window_days` is NULL, capture does exactly the needed work:
**7m31s against a projected three hours**, 2,210,695 path rows. The first attempt was run
as `backfill`, was killed by a tool timeout at 200/590 tickers, and on restart began
re-walking the 201 already-complete tickers from the top. `backfill` is not resumable in
practice even though its inner query supports it.

---

## Session 14 — Closing Phase 4

Run 2026-08-14, `config_hash = 697f3ae71428d392`. Sessions 11-13 built the statistics;
this session makes them readable and closes the Phase 4 gate.

### Artifacts

Eight files under `reports/phase4/`, all regenerable and all byte-identical across two
runs (verified by sha256):

| Artifact | Content |
|---|---|
| `three_arms_<hash>_{train,validate}.svg` | Equity curves, 200-replication band, summary table, verdict in words |
| `drawdown_slice_<hash>_{train,validate}.svg` + `.csv` | Edge vs drawdown bucket with confidence bands |
| `equity_curves_<hash>_{train,validate}.csv` | Tidy per-day series behind the arm chart |

Static SVG, no plotting dependency. `uv add` locks `.venv` against any running job and
this project always has one — the live poller was running when these landed.

### ADR 015's central claim, answered

ADR 015 hypothesizes that edge is "positive and stable in the first two buckets and turns
negative past 35%," and calls that cut "potentially worth more than either indicator."

**Every one of the eleven rendered intervals crosses zero.** Train split, target 3%:

| Side | Signal | 0-10 edge | 10-20 edge |
|---|---|---|---|
| long | `bb_lower_touch` | +0.0152 | +0.0452 |
| long | `stoch_oversold` | −0.0138 | +0.0553 |
| long | `confluence_low` | +0.0140 | +0.0399 |
| short | `bb_upper_touch` | +0.0140 | −0.0118 |
| short | `stoch_overbought` | +0.0004 | — |
| short | `confluence_high` | −0.0175 | — |
| short | `bear_close_above_upper` | +0.0071 | — |

Widest interval: `stoch_oversold` 10-20 at [−0.0486, +0.1919]. Narrowest:
`bb_upper_touch` 0-10 at [−0.0084, +0.0404]. Not one excludes zero.

**Two findings, and the second is the one worth keeping.**

First, the hypothesis is untestable as stated. Its second half — "turns negative past
35%" — needs the 20-35 and 35+ buckets, and ADR 101 suppressed both permanently after
measuring them at `n_eff` far below the floor. The slice renders them as suppressed with
their `n_eff` visible rather than omitting them, because the measurement is the argument
for the cut and hiding it makes the cut look arbitrary.

Second, the long side runs **opposite** to "stable": all three long signals show a
*larger* point estimate in 10-20 than in 0-10 (+0.0452 vs +0.0152, +0.0553 vs −0.0138,
+0.0399 vs +0.0140). If that were real it would say deeper drawdowns are better for
longs, inverting the ADR's "trade shallow dips, stand down on deep ones." It is not real
at this sample: every one of those intervals spans zero, and `n_eff` in the 10-20 bucket
runs 39 to 73 against 147 to 719 in 0-10. The pattern is what a smaller sample looks like,
not a signal. Recorded because a reader looking only at point estimates would reach the
opposite conclusion from the right one.

### The three-arm chart states its own verdict

Rendered on the chart in words rather than left to be inferred from line positions:

> Verdict: signal (108.37% total return) did NOT clear the null's 97.5th percentile
> (199.05%) on train.

### Volatility-scaled reachability (DESIGN §6.12)

Reported alongside the fixed 2/3/5/10% ladder and deliberately outside the
Benjamini-Hochberg family — DESIGN §6.12 names fixed as the headline because it matches
how a limit order is placed, and adding four scaled targets per cell would take the family
from 56 tests to 112 for a diagnostic. Same treatment era and breadth already receive.

`sigma_5d = rv_20d * sqrt(5/252)`, derived through `core.baselines.horizon_drift_vol_array`
rather than restated, so a horizon change cannot leave a stale divisor behind. Measured on
validate, `bb_lower_touch` long 0-10: 0.5σ 61.2%, 1.0σ 38.2%, 1.5σ 22.6% over 2,920
observations — a monotone decay, which is the shape a correct scaled ladder has.

### Three defects found by running things rather than reading them

**`peak_ret_5d` was NULL on all 627,380 rows.** `cscan path peak-labels` had never run
against this config, so the scaled ladder returned `n_obs = 0` everywhere. A missing step
in the session chain, not a code defect. 284,080 rows populated in 36 seconds.

**A defect fifteen passing tests could not catch.** Neither
`load_events_for_reachability` nor `combined_reachability_table` called
`attach_scaled_targets`, so the end-to-end path raised a `KeyError` deep inside a groupby
while every unit test passed — each built its own frame with the columns already present.
`combined_reachability_table` now raises a message naming the missing call, and refuses to
attach the targets itself: it holds no `BaselineParams`, and sigma scaling is exactly where
a wrong horizon divisor hides.

**Two crashes waiting on suppressed cells.** In the drawdown slice, `r` was bound both by
a comprehension over `SliceRow` and by a `next(..., None)`, leaving the `None` case
unguarded on a path that indexes attributes; and the interval draw checked `edge is not
None` while reading `edge_ci_low` and `edge_ci_high`, which are independently nullable on a
suppressed cell. Both surfaced only when mypy ran at whole-repo scope.

### A verification error of my own

The curve export was first checked with `last / first - 1` and reported a failure. Wrong
formula: row *i* is equity at the *end* of day *i*, with the 1.0 base preceding row 1, so
`total_ret = last - 1`. Real deltas are 1e-16 against a 1e-9 requirement.

Worth recording because of *how* it misleads. `buy_hold` agrees under both formulas —
`simulate_buy_hold` sets `equity[1] = equity[0]` on day 0, since nothing is held yet — and
only `signal` diverges, because `simulate_portfolio` can earn a day-0 return. Check one
arm, see it agree, trust the other. The CSV header now states the convention.

---

## ADR 109 — the close-confirmed band is the same day's

Amended 2026-08-14, one day after ADR 108. `open > close AND close >= bb_upper[t]`: the
shift to `[t-1]` is dropped.

**A new `config_hash`: `541f84a384b07ba2`**, superseding `697f3ae71428d392`. Every number
in the Session 14 section above, and every `bear_close_above_upper` figure in the ADR 108
section, describes the **superseded** rule. Both hashes coexist under ADR 096's composite
key, and `bear_close_band_lag=1` (`3f9b74da68e4573e`) reconstructs ADR 108's population
from a config rather than from a database snapshot, which matters because `indicators`
carries no `config_hash` column and stores one generation only.

### How it was found

Not by a test. The user compared fired tickers against Yahoo Finance charts and reported
that NTRS, DELL, PANW, NTAP, CAH, and HPE did not match. Every test in the suite asserted
the shifted behaviour it had been written alongside, so the suite, the five-check harness,
and the Session 14 gate all passed while the rule disagreed with the world.

The mechanism: a gap-up day that fades still raises its own 20-day band, so the close
lands under the band as drawn while clearing the prior day's. Roughly 55% of the old
rule's fires were of this shape.

HPE on 2026-08-10 set the tolerance question. Open 55.40, close 54.68, same-day upper
54.6788 — a margin of 0.0012 after 4-decimal rounding. The user's call was that touching
counts, which `_breach`'s `>=` already gave. It fires.

### Measured, 2026-08-03 to 2026-08-14

| Stage | Old rule | New rule |
|---|---|---|
| `open > close` and close at or above the upper band | 151 | 74 |
| ...and `confluence_high` also fires | 109 | 53 |
| ...and ticker is `in_trade` | — | 13 |

Dropped 56, gained 0. The zero is a property of this window rather than of the rule: the
same-day band is stricter only while the band rises, and on a falling band the new rule
would fire where the old stayed silent.

Nine of nine user-checked tickers now agree with the charted band.

### Why the hash needed a field invented for it

Third occurrence of the same trap. `config_hash` hashes `dataclasses.asdict(Config)`, and
ADR 109 changed a *formula* in `core/indicators.py`. A formula is not a `Config` field, so
the hash held at `697f3ae71428d392` and a backtest would have overwritten the Session 14
measurements in place, silently. `IndicatorParams.bear_close_band_lag` exists for that
reason alone, after `stoch_source` and ADR 108's `enabled_signal_types` reached the same
failure by different routes.

The three pinned-hash guards in `test_cli_config_resolution.py` and
`test_events_backtest_config_agreement.py` caught the move in CI, which is what they are
for.

### Open

Two display sites read a value the signal no longer uses. `core/exits.py:161` reads
`k_full` with no `exit_stoch_source` field to follow a `stoch_source` swap, and the scan
CSV prints `t-1` band columns beside a same-day verdict, so `bb_pctb < 1` appears next to
firing rows. Neither affects detection.

---

## ADR 110 — the raw %K becomes the trigger

Flipped 2026-08-16. `stoch_source = "k_fast"`, `require_fast_agreement = True`.

**A new `config_hash`: `86e91448a65aa40b`**, superseding `1b97abf7e458d537`. No code changed: both are `SignalParams` fields that `core/signals.py` already honoured.

### The intermediate hashes, and why there are three

Three identities were minted in three days, and only the first two have measurements:

| Hash | Change | Measured? |
|---|---|---|
| `697f3ae71428d392` | ADR 108, close-confirmed signal | Session 14, full |
| `541f84a384b07ba2` | ADR 109, same-day band | **Detection only** — `cscan events` ran, no backtest |
| `1b97abf7e458d537` | `exit_stoch_source` field added | Full backtest, 627,668 events, 5/5 harness PASS |
| `86e91448a65aa40b` | ADR 110, this one | Chain running |

`541f84a384b07ba2` holds 157,168 events with **zero** returns, MFE, or peak labels. That is not a defect: `cscan events` detects signals and stops, and only `cscan backtest` computes outcomes. It is a detection-only generation and should not be read as a measured result.

`1b97abf7e458d537` is the usable k_full baseline. `exit_stoch_source` defaults to `k_full`, the value `core/exits.py` previously hardcoded, so its numbers are what `541f84a384b07ba2` would have produced had it been backtested.

### What the flip does, on the one sample measured so far

Bear-reversal rows, universe members, 2026-08-03 to 2026-08-14:

| Rule | Rows |
|---|---|
| `k_full >= 80` (old) | 13 |
| `k_fast >= 80`, no agreement | 15 |
| **`k_fast >= 80` and gap <= 5** | **7** |

The column swap *widens* the set. The agreement check does all the narrowing, and the rows it removes share a shape: APH gap 9.5, AVGO 10.5, DAL 10.3, HPE 9.3, UAL 8.0. `k_full` is `k_fast` smoothed, so a wide gap means %K is accelerating — the check is strictest exactly where momentum is sharpest.

That is a deliberate trade, not a correctness fix, and it is worth re-reading against outcomes once this hash has a backtest.

### An operational failure worth recording

The 2026-08-15 chain ran in the wrong order and lost most of a day:

1. `path backfill` ran **before** the backtest, spent 2h46m, and wrote 61,174,645 rows.
2. `path peak-labels` reported `rows_updated=0`.
3. The backtest then wrote its own events with fresh ids, orphaning all of step 1.

`path` keys on `event_id` with an FK to `events`, and `run_backtest` mints the event rows itself — 627,668 across four entry kinds, a strict superset of what `cscan events` writes. So the backtest must come first, and `cscan events` is redundant before one.

Compounding it, uncommitted `config.py` edits were in the working tree when that chain launched, so it resolved to a hash neither party intended. `runs.params` recorded the full resolved config, which is the only reason it was diagnosable after the fact.

The chain is now a script (`scripts/run_chain_86e91448.ps1`) with the ordering constraint written into a comment beside the steps.

---

## ADR 110 measured — the k_fast run, `86e91448a65aa40b`

Chain run 2026-08-16, 03:12 to 11:41 PT. Backtest, `path backfill`, `path peak-labels`, then the four `stats` commands.

| Step | Duration | Rows |
|---|---|---|
| backtest | **4h50m23s** | 630,592 events, 591/616 tickers |
| `path backfill` | 2h56m58s | 67,433,412 |
| `path peak-labels` | 51.9s | 285,997 |
| `stats rho` / `cells` / `benchmarks` / `self-validate` | ~10m | — |

Harness: **5/5 PASS** (`no_lookahead`, `entry_sanity`, `exit_sanity`, `return_identity`, `non_overlap`).

The 4h50m is wall clock. `runs` recorded 32m55s for the same job, because `cli.py::backtest` closes its `run_job` block before calling `run_harness` — the harness is untimed anywhere, and the only record of that figure was a log file.

### What the flip did to the population

Comparing like with like on `entry_kind = 'touch'`, against `1b97abf7e458d537` (the k_full baseline):

| Signal type | k_full | k_fast + agreement | Δ |
|---|---|---|---|
| `stoch_overbought` | 43,904 | 43,469 | −435 |
| **`confluence_high`** | **32,034** | **18,964** | **−13,070** |
| `stoch_oversold` | 22,545 | 23,711 | +1,166 |
| **`confluence_low`** | **19,701** | **10,346** | **−9,355** |
| `bb_lower_touch` | 18,924 | 28,279 | **+9,355** |
| `bb_upper_touch` | 17,268 | 30,338 | **+13,070** |
| `bear_close_above_upper` | 2,541 | 2,541 | 0 |

**The reconciliation is exact**, and that is the whole story. `confluence_high` loses 13,070 and `bb_upper_touch` gains exactly 13,070; `confluence_low` loses 9,355 and `bb_lower_touch` gains exactly 9,355. Nothing disappeared. The agreement check stripped confluence status and those bars fell to the next rank in `_SPECIFICITY`. Total events barely moved, 156,917 → 157,648.

The band conditions did not change at all, which is worth stating because the table above invites the opposite reading. `bb_upper_touch` appears in `signal_types_all` on **51,840** rows under both configs, and `bb_lower_touch` on **38,625** under both. Identical to the row. Only the `signal_type` *label* migrated.

`bear_close_above_upper` holding at exactly 2,541 is the control: it never consults %K, so any movement there would have meant something leaked.

### Benchmark arms

| Split | Era | Arm | Return | Null p50 | Null p97.5 | |
|---|---|---|---|---|---|---|
| train | pooled | buy_hold | **+383.66%** | | | |
| train | pooled | signal | +85.75% | +102.50% | +216.70% | below median |
| train | pooled | trim | +157.70% | | | |
| train | breadth_high | signal | +302.77% | +106.72% | +324.82% | above median |
| validate | pooled | buy_hold | −3.69% | | | |
| **validate** | **pooled** | **signal** | **+12.63%** | −12.45% | **+6.36%** | **above p97.5** |
| validate | breadth_high | signal | −6.45% | −8.45% | +23.61% | above median |

**The signal arm clears its own randomization null on validate for the first time.** Under `697f3ae71428d392` it was below the null on both splits.

**This should not be read as an edge.** It performs *better out-of-sample than in-sample*, which is backwards from what a real effect looks like — a genuine edge shows up strongest in training. Validate's pooled sample also just halved, and this is the pattern noise produces when a sample gets small. The train split, with four times the data, has the signal arm below the null's median and 298 points behind buy-and-hold.

### Cell grid

| Split | Cells | Suppressed | Mean `n_eff` | Min q | Significant after FDR |
|---|---|---|---|---|---|
| train | 224 | **100** | 93.3 | 0.8492 | **0** |
| validate | 224 | **168** | 20.8 | 0.7061 | **0** |

**Zero cells survive FDR on either split.** The minimum q-value is 0.849 on train and 0.706 on validate, against an α of 0.05.

Suppression rose exactly as the halved confluence sample predicted. Train went 88 → 100 suppressed against `697f3ae71428d392`; validate held at 168 because it was already near the floor, with mean `n_eff` slipping 22.0 → 20.8.

### Self-validation

`stats self-validate` **PASS**: null test 2/480 cells at q < 0.05 = 0.42% against a 5% threshold, recovery test gap 0.039 pp against a 1.0 pp tolerance, and the deliberately-broken variant (standard error on raw `n` instead of `n_eff`) caught at 11.67%. The machinery is sound, so the negative result above is a measurement rather than an artifact.

### The reading

Two measurements disagree in direction, and the disagreement is informative. The benchmark arm says validate cleared its null; the cell grid says nothing is significant anywhere. When an aggregate looks better than every one of its components, the aggregate is usually the artifact — the arm is a single number against 200 replications, while the grid corrects across 224 tests.

Three configs have now been measured end to end, and none has produced a cell that survives correction. ADR 033 fixed the kill criteria in advance for exactly this situation.

---

## `path` pruned to four generations, 2026-08-17

**54,941,515 rows removed in 4m40s**, leaving 12.5M. `events` was not touched.

### Why

`path backfill` is not config-scoped. It walks every event of every generation, so the last full run processed 5,568,263 events and took **2h56m** — roughly 80% of it rebuilding forward paths for configs nothing reads. Twenty-three generations had accumulated at ~3.1M path rows each.

### What was kept, and on what test

Only three hashes appear in `cell_stats`, `benchmarks`, or `rho_era`. A fourth was kept as a comparison baseline:

| Hash | Path rows | Kept because |
|---|---|---|
| `86e91448a65aa40b` | 3,135,524 | live (ADR 110) |
| `1b97abf7e458d537` | 3,127,486 | the k_full baseline ADR 110 is measured against |
| `697f3ae71428d392` | 3,127,236 | Session 14 published; all three stats tables |
| `1835688bf7d760ba` | 3,126,340 | Sessions 12/13 published; all three stats tables |

The other nineteen — seventeen sweep runs at 3,101,579 rows each, plus `3e598c59e7d71eae` and `541f84a384b07ba2` — had zero rows in every statistics table.

### Why `path` and not `events`

`path` is **derived**: every row is recomputable from `events` + `bars` by `cscan path backfill`, so this is reversible at the cost of recompute.

`events` is the primary record and regenerating one generation costs a five-hour backtest. It also carries three layers, not one — detection, entry resolution, and forward outcome labels — which is why generations cannot share rows and why ADR 096's composite key exists to let them coexist. All 23 remain, 13,479,752 rows, so every published number stays auditable and any two populations can still be compared at the event level.

That comparison is not hypothetical: proving the ADR 110 flip left the band conditions untouched required querying `signal_types_all` on both `1b97abf7e458d537` and `86e91448a65aa40b` and finding 51,840 rows on each side. Deleting either generation's events would have made that check impossible.

### The vacuum, and a trap worth recording

`DELETE` marks rows dead; it does not free them. Until `VACUUM` ran, all 54.9M deleted rows were still physically present and still scanned, so the prune delivered nothing on its own.

Two `VACUUM` attempts failed silently first:

```
ERROR: could not resize shared memory segment ... No space left on device
```

`VACUUM` parallelises index cleanup under `max_parallel_maintenance_workers`, which the `max_parallel_workers_per_gather` workaround in `CLAUDE.md` does not touch. `VACUUM (PARALLEL 0, ANALYZE) path;` succeeded.

**Both failures exited 0.** The error goes to stderr, so a filtered invocation swallows it and the command looks successful. They were caught only because `last_vacuum` was still NULL with 57,343,972 dead tuples. `CLAUDE.md` now says to verify maintenance against `pg_stat_user_tables` rather than the exit code.

After the vacuum: `n_dead_tup` 0, statistics refreshed. On-disk size stays 13 GB by design — plain `VACUUM` makes pages reusable rather than returning them to the OS, and `path` grows back into that space on the next backfill.

---

## Session 15 — the handler layer, 2026-08-18

**This session produced no measurements about the market, and the note says
so rather than being omitted.** An absent session reads as an incomplete
one. What it produced is a contract: seven functions between the database
and every future surface, each of which either returns a complete
statistical claim or refuses to return one.

Run: no backtest, no statistics job, no ingest. One migration.

### What was built

| | |
|---|---|
| `capitalscan/handlers/` | 10 modules: `types`, `validate`, `enums`, `errors`, `_db`, and one per tool |
| Tools | `screen_signals`, `get_stats`, `get_indicators`, `get_events`, `predict`, `explain_signal`, `get_universe` |
| Tests added | 209 unit, 11 integration |
| Migration | `d7f4b91c26ea` — `serving_config` and a rebuilt `v_positions` |
| ADRs | 114 (screener columns), 115 (`v_positions` reads a settings row) |
| Fast tier after | 1,644 → 1,853 passing, `core/` coverage 95.83% |

### The shape ADR 112 forced

Nothing here is pessimism about the product. It is what the measurement
says, expressed as types.

| Measured (ADR 112) | Consequence in the layer |
|---|---|
| 100 of 224 train cells suppress at `n_eff < 30` | `Suppressed` is the *common* return of `get_stats`, not an edge case, and it carries no probability field at all |
| 0 of 124 unsuppressed cells survive FDR | `CellStats.survives_fdr` is `False` on every cell that returns; the flag is computed once here rather than by three consumers |
| Minimum q-value 0.8492 train / 0.7061 validate | The q-value renders **alongside** the hit rate, never in place of it. A "not significant" label is less informative than the number |
| Every edge interval spans zero | `edge` is treated as a probability by the validator, so it cannot be returned without its interval |

ADR 114 follows from the first two rows. The screener's default is the event
feed; the statistical fields sit behind `with_stats=True`, and in that mode
`cell_stats` is **not queried at all** rather than queried and hidden.

### `v_positions`, rebuilt (ADR 095 → ADR 115)

Deferred out of Phase 4 by ADR 095 because Phase 4 never read the view.
Phase 5 does.

Five defects, four named by ADR 095 and one found while writing the parity
fixture:

| Was | Now |
|---|---|
| `k_full >= (80)::numeric` | `serving_config.exit_stoch_threshold` |
| `(CURRENT_DATE - entry_date) >= 5` | `serving_config.max_hold_days`, counted in sessions |
| Long threshold applied to shorts | `exit_stoch_threshold_short` when `side = 'short'` |
| `k_full` regardless of policy | The column `exit_stoch_source` names (ADR 110) |
| `exit_signal_mid_band` always published | NULL unless `exit_on_mid_band` |
| `days_held` in calendar days | `trading_days` count |

The last one is the one nobody had written down. `max_hold_days` counts
bars — `core/exits.py` walks `fwd_bars` and `holding_days` is `exit_idx +
1` — while the view counted calendar days. A Thursday entry read 4 calendar
days and 2 sessions on the following Monday, so `exit_signal_timeout` fired
a session early over every weekend and two early over a holiday weekend.
Nothing consumed the flag yet, so nothing was wrong in production; it would
have been wrong the day `/positions` was rebuilt.

ADR 115 reverses ADR 095's stated preference. ADR 095 preferred generating
the view's DDL from `ExitParams` in the migration; that still bakes `80`
into the database, `pg_dump` still writes it into `db/schema.sql`, and
`threshold_lint.KNOWN_EXCEPTIONS` would have had to exempt it forever. The
settings row leaves no literal in any checked-in SQL, so the exemption was
**deleted** on 2026-08-18 — which is what ADR 095's own note asked for.

### Measured while building

**`v_ticker_state` costs 26.5 s.** Materializing it once, 612 tickers,
`max_parallel_workers_per_gather = 0`, on the developer database
(4.5M+ `indicators` rows). With parallelism on it fails outright:
`could not resize shared memory segment ... No space left on device`.

Every `SELECT ... FROM v_positions` pays that, which is why
`test_v_positions_config.py` takes minutes locally and seconds in CI, where
the container is empty.

> **Corrected 2026-08-18, ADR 116.** The sentence that stood here said
> "nothing pushes the position's ticker down through the view's `DISTINCT
> ON`", generalising from one measurement of the *whole* view. Postgres
> does push a **constant** predicate down through `DISTINCT ON`: a
> single-ticker read measured **17 ms** all along. What it cannot push is a
> **correlated** one, which is why `v_positions` - joining on `p.ticker` -
> paid the full 24.5 s to return one row, and why the ticker page was never
> the query at risk.
>
> ADR 116 then rewrote the view as a loose index scan and the distinction
> stopped mattering: the whole view is **27 ms**, `v_positions` **23.5 ms**,
> a single ticker **1.4 ms**. The instruction to measure before building an
> interactive page stands; the number it was reacting to is gone.

**748 `order_intents` rows on the live research database.** Found while
writing the integration test. `test_positions.py` truncates `positions`
and `order_intents` around every test, and `TRUNCATE positions CASCADE`
would have taken all 748. That convention is safe on a CI container built
from migrations and unsafe on a developer database; the new module records
the ids it creates and deletes exactly those. **The existing module was not
changed** — that is a separate decision about whether those rows matter, and
it belongs to whoever knows what they are.

### `runs` now times the whole backtest

`cli.py::backtest` closed its `with ingest.run_job(...)` block before
calling `run_harness`, so `runs.finished_at - started_at` measured the write
phase alone. The 2026-08-13 full-universe run measured **4h55m by wall clock
and 32m55s in `runs`**, and a 2026-08-09 session read those durations as the
whole job and briefly "corrected" `CLAUDE.md` to ~36 minutes on the strength
of them.

The harness now runs inside the block. Two consequences, both intended: a
failing harness marks the run `failed` rather than `ok`, and ADR 059's sweep
gate reads `status = 'ok'` — so a sweep can no longer start on top of a run
whose harness failed. The harness outcome also lands in `runs.notes`.

Durations recorded before 2026-08-18 remain write-phase-only and should be
read that way.

### Defects found by running things

1. **`explain_signal` accepted `split='holdout'`** whenever `target_pct` was
   omitted, because the split was validated inside the conditional branch
   that looked up the cell. A refusal that depends on another argument is
   not a refusal. Found by `test_handlers_contract.py` on its first run,
   which is why that test parameterizes over `inspect.signature` rather than
   over a list of handlers someone expected to check.
2. **`v_positions.days_held`**, above.
3. **`test_threshold_lint.py` counted findings**, so it broke the moment a
   docstring quoted the defect it described. Replaced with two assertions
   that derive from the exception list in both directions: every entry still
   matches something, and every finding is on the list.

### What Session 16 inherits

Seven handlers with stable signatures, typed results that serialize
cleanly, the validator callable on its own (`handlers.validate.validate`),
and `handlers.enums` as the single source for MCP tool schemas. ADR 027
requires the MCP server to add no query logic; if it needs to, the handler
contract was wrong and the fix belongs here.

---

## Session 16 — the MCP server, 2026-08-18

Like Session 15, this session measures nothing about the market. It makes
the seven handlers reachable from a chat client, authenticated, rate
limited, and read-only at the connection level.

Run: no backtest, no statistics job, no ingest, no migration. One
dependency added.

### What was built

| | |
|---|---|
| `capitalscan/mcp/` | `tools`, `server`, `auth`, `ratelimit`, `serialize`, `errors` |
| Transport | Streamable HTTP at `/mcp`, plus an authenticated `/health` |
| CLI | `cscan mcp serve`, `cscan mcp tools`, `cscan db grant-readonly` |
| Tests added | 98 unit, 23 integration |
| Dependency | `mcp>=1.2.0`, resolved to 2.0.0 (brings `starlette`, `uvicorn`) |
| Docs | `docs/MCP_SETUP.md` |

### Verified end to end against the live database

2026-08-18, config `86e91448a65aa40b`, server on `127.0.0.1:8799`:

| Step | Result |
|---|---|
| `tools/list` with no token | **401**, `{"error": "unauthorized"}` |
| `initialize` | 200, `capitalscan 0.2.0` |
| `tools/list` | 200, all seven names |
| `tools/call get_stats` | 200, a real measured answer |
| `tools/call` with `split=holdout` | refused |

The `get_stats` call asked for `confluence_low`, 3%, bucket `0-10`, validate
split, and got back:

```json
{"kind": "suppressed",
 "cell_id": "confluence_low|long|0-10|all|next_open|validate|pooled|h5|t0.03",
 "reason": "n_eff 12.8 below min_n_eff 30",
 "n_events": 61, "n_eff": 13, "min_n_eff": 30,
 "meta": {"config_hash": "86e91448a65aa40b", "as_of": "2026-08-17",
          "staleness_days": 1, "run_id": "cell_stats_20260816T183226_2c0047c4",
          "split": "validate", "stale": false}}
```

**That is the expected answer, not a failure.** 61 events collapse to an
effective sample of 13 after the clustering correction, against a floor of
30. ADR 112 measured 100 of 224 train cells in that state, so a suppression
is the *common* return of `get_stats`, and the wire shape says so with a
`kind` tag rather than with nulls.

### The read-only role, proven rather than granted

`cscan db grant-readonly` provisions `capscan_ro`: `CONNECT`, `USAGE` on
`public`, `SELECT` on every table and view, and nothing else. Measured
directly on 2026-08-18:

```
SELECT count(*) FROM tickers;                      -> 712
INSERT INTO tickers (ticker, name) VALUES (...);   -> ERROR: permission denied
```

`test_mcp_readonly_role.py` runs INSERT, UPDATE, DELETE, CREATE TABLE, DROP
TABLE, `nextval`, and CREATE ROLE through the role's own connection and
asserts each refusal. Session 16's gate calls this one of the two items that
matter, and the reason it is a behavioural test rather than a grant-table
query is that those two come apart the first time an ownership or default
privilege gets in between.

**A detail worth recording.** DDL and DML are refused differently. An INSERT
without a grant says `permission denied for table ...`; a `DROP TABLE` says
`must be owner of table ...`, because no grant confers DROP in Postgres at
all. A test asserting only the first passed on four of five rows and failed
on the fifth for exactly the right reason.

### Defects found by running things

**1. The transport was mounted inside another Starlette app.** Its session
manager starts in the app's *lifespan*, and `Starlette.mount` never forwards
lifespan to a sub-app. The server authenticated correctly, accepted the
request, and failed every `initialize` with `RuntimeError: Task group is not
initialized. Make sure to use run().` — a message that reads like an SDK bug
rather than an assembly mistake. Fixed by wrapping the transport app
directly in plain ASGI middleware, which pass non-HTTP scopes straight
through.

No unit test in this repository would have caught it. That is why
`test_mcp_server_live.py` exists and why it uses `TestClient` as a context
manager.

**2. `Invalid Host header`.** The SDK compares `Host` against an allowlist
and answers `421 Misdirected Request` on a miss, a DNS-rebinding guard whose
default accepts `127.0.0.1` and `localhost`. It surfaced as a wall of 421s
in the integration tests, and it is the same setting a deployment behind a
domain has to pass. `build_app(allowed_hosts=[...])` now exposes it, and
`MCP_SETUP.md` §3 says so before anyone spends an afternoon on a routing
diagram.

### Holdout is refused twice, and the order matters

The generated schema types `split` as a two-member literal, so a request for
holdout fails validation *before* any handler runs. The handler's raise is
still there, still carrying ADR 019's reasoning, and still the only guard on
the web and chat surfaces, which have no schema in front of them.

The consequence is that an MCP client sees a pydantic validation error
rather than the ADR text. That is why the `get_stats` tool description says
in prose that holdout is refused and why: a model reading the schema learns
it is not an option, and a model reading the description learns the reason.

### What ADR 112 looks like on the wire

The server's `instructions` are sent to every client on connect and name the
result directly: 630,592 events, three signal definitions, no cell surviving
Benjamini-Hochberg correction on either split, minimum q-value 0.706, and
roughly 45% of cells reporting nothing.

That is Phase 5 gate item 8 — "ADR 112's result is visible on every surface
that reports a statistic" — discharged for this surface. A client that never
opens the documentation still receives it.

### What Session 17 inherits

Nothing structural: the routes call the same handlers, not the MCP server.
Two things worth carrying over anyway.

- **The union tag.** `{"kind": "suppressed"}` and `{"kind": "not_found"}`
  are how a client tells "we cannot say" from "it never happened". A web
  route rendering the same union needs the same distinction, and it is
  already decided.
- **`v_ticker_state` no longer costs 26.5 s** (ADR 116, same day). It is
  27 ms for the whole view and 1.4 ms for one ticker, and the Session 15
  note that framed this as a ticker-page problem was wrong about which
  query was slow.

---

## RESOLVED: the benchmark record and the database never disagreed, 2026-08-20

**Both numbers were correct; neither carried its `config_hash`.** Verified
against the stored `benchmarks` rows: `RESULTS.md`'s table reproduces
`1835688bf7d760ba` exactly (−10.10% / +3.02%), and the live
`86e91448a65aa40b` reproduces exactly too, twice, across a full universe
rebuild (2026-08-16 and 2026-08-20 agree to the cent).

So the arms are deterministic and nothing needed re-measuring. Every
benchmark figure in this document now names the config that produced it,
and the Session 13 table carries a resolved note pointing at the live
config's section. The heading below is kept as written so the
investigation is legible; read it as the account of a question that turned
out to have a clerical answer.

---

### The original entry, 2026-08-19

**Found by building `/research`.** The page renders the signal arm against
its randomization null and put validate at the **100th percentile**.
`RESULTS.md` §Session 13 records the opposite.

| | `RESULTS.md` | Database now |
|---|---|---|
| Signal, validate | −10.10% | **+12.63%** |
| Null 97.5th, validate | +3.02% | **+6.36%** |
| Signal, train | +108.37% | +85.75% |
| Null 97.5th, train | +205.77% | +216.70% |
| Verdict, validate | below | **above** |

They are different runs under different configs:

```
benchmarks_20260813T172347   1835688bf7d760ba   2026-08-13
benchmarks_20260814T095544   697f3ae71428d392   2026-08-14
benchmarks_20260816T183906   86e91448a65aa40b   2026-08-16   ← live
```

`RESULTS.md`'s table was written from the 08-13 run. The live config's
benchmark run is 08-16 and nothing updated the record.

**Why this is not a rendering decision.** The page reports what the
database holds, which is the only thing it can honestly do. Deciding which
number is right means understanding what moved between `1835688bf7d760ba`
and `86e91448a65aa40b` — the config changes in that window include ADR
108's seventh signal type and ADR 110's `require_fast_agreement`, either of
which changes the event population the arms trade.

**The page says so rather than picking one.** A `.conflict` banner renders
whenever the signal arm exceeds the null's 97.5th percentile, naming
`RESULTS.md` and saying the discrepancy is unresolved.

**What would settle it.** Re-run `cscan benchmarks` under the live config
and compare against the 08-16 rows. If they reproduce, `RESULTS.md`'s table
is stale and should be re-measured with the config hash recorded beside it.
If they do not, something is non-deterministic in the arms and that is a
much larger finding.

**Not to be resolved by editing `RESULTS.md` to match the database.** The
record is the account of what was measured; changing it to agree with a
later run erases the fact that the result moved.

**Related, and possibly the same cause.** ADR 112's kill criterion fired on
`cell_stats`, which the live config's rebuild did *not* move — the digest
is byte-identical before and after ADR 122. So the cells are stable across
the config change and the arms are not, which is itself worth understanding
before trusting either.

---

## Overnight 2026-08-19 — what using the pages found

Session 17 closed on its gate the night before. Everything here came from
*operating* the result rather than building more of it, which is the honest
explanation for five ADRs and seven defects in one night.

### The rebuild, and the verification that mattered

`cscan events` re-detected 2010-01-01 → 2026-08-18 under ADR 122's change.

| | |
|---|---|
| Duration | **178 min** |
| Rows written | **1,312,935** (8.4x the gated 157,168) |
| Bars in window | 2,386,193 across 625 tickers |
| Null-indicator bars skipped | 2,824 |

**Nothing measured moved**, which was the entire risk:

| Check | Before | After |
|---|---|---|
| `cell_stats` digest | `96af3a8dd09438c4c62cc162fdc0fdff` | identical |
| `cell_stats` live cells | 448 | 448 |
| `v_screen` | 40,819 | 40,819 |

1,154,851 out-of-trade events now exist and no statistic changed.

**It holds no locks while it works.** Measured mid-run: the connection was
`idle`, last query `ROLLBACK`, 8,658 seconds earlier. All the time is
Python on one core. The all-or-nothing failure mode is the real hazard —
every hit is held in memory until a single final upsert, so an interrupt
leaves zero rows. `scripts/rebuild_events_chunked.py` runs one year per
call for next time.

### ADR 122 — 481 of 622 tickers had no events at all

Building `/ticker/[sym]` made a ten-year-old behaviour visible. SMCI's
event history stops at **2010-03-24** under a chart showing price clearing
its upper band repeatedly through 2026.

| SMCI since 2024-01-01 | |
|---|---|
| Bars | 659 |
| Lower-band touches | 72 |
| Upper-band touches | 120 |
| Events stored | **0** |

It has never been in the trade universe: 0 of 66 quarterly snapshots.

**The 2010 block is an artifact of a fail-open default.** The earliest
`universe` snapshot is 2010-03-31 and `core.universe.in_trade` returns
`True` when no evaluation exists on or before the bar — the documented v1
simplification. Every bar before that date passed a filter with nothing to
evaluate. **187 tickers** have a dense block of 2010 Q1 events and nothing
after, and **17,919 events — 11.4% of the live config's `touch` rows across
512 tickers** — entered the training population through a vacuous check.

**That 11.4% is recorded and not acted on.** Closing the branch drops them
and moves every measured cell. The user's decision.

### The guarantee moved from one place to eighteen

Before ADR 122, `events` could not contain an out-of-trade row, so no
consumer needed a predicate and none had one. After it, **eighteen reads**
widen by roughly 4.4x without one — and nothing about the output looks
wrong. `cell_stats` returns more events per cell, `n_eff` rises, and every
number stays internally consistent.

`jobs/compute.py::scan` was the trap: its docstring named the skip as the
reason it accepted a `universe` argument without filtering on it, so
`cscan scan` would have started listing untradeable names silently.

`test_events_in_trade_filter.py` **immediately caught a false pass** in
itself: the file-level sweep matched `jobs/views.py` on `v_ticker_state`'s
projected `u.in_trade` column rather than on any predicate. The four
serving views are now asserted one at a time, including the two that must
*not* filter — adding it to `v_chart` is the obvious thing for someone to
do later and would undo the whole ADR.

### ADR 125 — CI caught what a developer machine cannot

Migrations imported DDL constants from `jobs/views.py`. The constant is the
*current* definition; a migration is a statement about one point in
history. ADR 122 added `events.in_trade`, and four migrations that run
before it began emitting `AND e.in_trade` against a table without the
column. Every from-scratch replay died:

```
ProgrammingError: column e.in_trade does not exist
```

**Invisible locally by construction.** A developer applies only the new
migrations, so the broken path is never taken. Only a replay from empty
hits it — CI, and any new deployment. It ran green locally and failed on
the first CI run.

Fixed in all seven, not the four that broke: `a3c8e15d40b7`,
`c4a7e91b53d8` and `d7f4b91c26ea` were the same defect waiting on the next
edit to `v_ticker_state`, `v_chart` or `v_positions`.

**Verified by replay, not by reading.** Scratch database, `alembic upgrade
head`, md5 over `pg_get_viewdef` for every view against production:
`fac6d6b13ea438277600a88f8d6dfc0e` both ways. Then `downgrade -4` and back
up, same digest. That comparison is the only check that proves the chain
reproduces the live schema.

### ADR 124 — 19 fires became 4 overnight

`v_screen_live` filtered `is_cluster_head IS NOT FALSE`: right intraday,
wrong the next morning. The poller cannot cluster (ADR 054's gap window
needs the whole session) so its rows carry NULL and all pass; `cscan
events` clusters overnight and repeats become `false`.

Measured Thursday 2026-08-06: **19 confluence fires, 4 heads, 15 repeats.**
A reader watching live saw 19 and came back to 4.

ADR 054 is untouched — clustering is a measurement device and `v_screen`,
`cell_stats` and the benchmarks keep it. A feed is not a sample.

### A poller CSV and the screener are not comparable across a config change

Looks like data loss and is not. The 2026-08-05 CSV records **30
confluences**; the live config finds **13** on the same bars.

ADR 110's `require_fast_agreement` refuses to call a bar a confluence when
raw and smoothed %K differ by more than `fast_agreement_tol` = 5. Nineteen
of the thirty were that wide:

| Ticker | %K fast | %K slow | Gap |
|---|---|---|---|
| NUE | 99.1 | 81.8 | 17.3 |
| CSCO | 98.9 | 83.3 | 15.6 |
| HLT | 2.9 | 18.3 | 15.4 |

Both records are honest. The CSV is a decision made at a moment under a
rule; the page recomputes under the current one. This is why `config_hash`
is part of the natural key rather than metadata.

### The first poll of the day is a backlog, not a burst

Asked whether signals cluster at the open. They do not; the *first tick*
does. 2026-08-13:

```
09:30:43   63 fires    ← first tick
09:36:18    9
09:41:21    1
…singles for the rest of the session
```

The first poll evaluates every ticker and catches everyone already outside
their band. The poller then debounces, so later ticks only catch new
crossings.

### Seven defects, each found by using a page

**Every chart date was one session early.** `v_chart.ts` is a `timestamptz`
at UTC midnight; `pg` builds a `Date` whose *local* getters read the
previous day. The event history beside it read a real `date` and was
correct — two panels one day apart, no error anywhere. Fixed by casting
`::date` in the queries, the only place the two cases stay distinguishable.

**`?range=__proto__` reached `LIMIT $2`.** `in` walks the prototype chain.

**The empty state named the wrong date.** `lastFire()` read the trailing
view, so the one line whose job is to say when something last happened
would have been the one line that was wrong.

**`next start` could not find the database.** `.env.local` is at the repo
root and Next only looks in its own directory.

**A 500 on every `/` render**, from passing a function as a prop to a
client component. `tsc` was happy — the prop type is a function and the
value is a function. `next build` was happy — it compiles, and the fault
only exists once a render serializes. The component tests use
`renderToStaticMarkup`, which never serializes.

**The guard for it took three attempts, and that is the finding.** The
first matched `<Name[^>]*`, and `[^>]*` stops at the `>` inside `=>`. The
second built the regex in a template literal where `\b` is a backspace
character. **Both passed against the exact code they were written to
catch.** The third is verified by re-injecting the bad line, watching it
fail, and restoring it. Two green suites in a row had already lied.

**Two accidental `cscan events` runs** fired from backticks in a
`git commit -m` string being command-substituted by bash. Harmless — 835
rows over a five-day window, upserted to the same values by the rebuild —
and it produced the first live proof of ADR 122: 218 out-of-trade events on
a single date. Every commit message since uses a heredoc.

### BUG, logged and deliberately not fixed: poller timestamps are 4 hours early

`poll.py::_now_et()` returns a **naive** datetime holding ET wall-clock,
written to `signal_reports.fired_at` and `quotes_live.ts` — both
`timestamptz` — on a database running `Etc/UTC`.

One moment, two tables:

```
runs.started_at          2026-08-13 13:30:41+00   (SQL wrote it)
signal_reports.fired_at  2026-08-13 09:30:43+00   (the poller did)
```

Two seconds apart in reality, four hours apart in storage.

The screener's "Fired" column renders `clock()` in ET over an already-ET
value, so it shows 05:30 for a 09:30 fire. The CSV is right only by
accident: `wait_and_poll.ps1` subtracts 3 hours, which happens to undo
ET→PT, so fixing the poller without fixing the script makes the CSV wrong.

Not fixed because `_now_et` also feeds session timing and a naive/aware
mismatch throws, with the poller starting at 06:30. Needs an ADR: it
changes what a stored timestamp means, and there are ~800 `quotes_live`
rows and a few hundred `signal_reports` to decide about.

---

## Session 17 — screener and ticker page, 2026-08-19

Both routes render against the live database. Gate items 1 through 12, with
the two that did not pass stated as such rather than rounded up.

### Ticker page load time, measured (gate 11)

`next start`, production build, warm process, `curl` wall clock. Five
tickers, three requests each.

| Route | Median | Range |
|---|---|---|
| `/ticker/[sym]?range=1y` | **43 ms** | 36-90 ms |
| `/ticker/[sym]?range=5y` | 82 ms | one sample |
| `/` (screener) | 256 ms | 256-549 ms |

The ticker page runs three queries: `v_ticker_state` at **0.5 ms**,
`v_chart` at **9.7 ms** for 275 bars with markers, and `v_events` for the
history. ADR 116's rewrite is why the first number is what it is; the
Session 15 note that framed the ticker page as the query at risk was wrong
about which query was slow, and the page is now the *fast* one.

**The screener is six times slower than the ticker page, and one query is
all of it.** `SELECT max(signal_date) FROM v_screen_live` measured **871 ms**.
The view carries four `LEFT JOIN LATERAL` subqueries and Postgres does not
drop an unused one, so `max()` evaluates all four over every row in the view
before aggregating. Rewriting it as `ORDER BY signal_date DESC LIMIT 1` —
same answer — took it to **265 ms**, which is the whole difference between
the 850 ms screener and the 256 ms one.

265 ms is still most of the screener's remaining cost and the cause is the
same laterals. **Not fixed here.** The fix is an index on
`events (config_hash, entry_kind, signal_date)` or a narrower view for the
date, and both are migrations with a decision attached rather than a query
rewrite. Recorded so the next person measuring the screener does not
rediscover it.

### ADR 120 — `v_chart` was returning 3.5 rows per bar

Building the chart was the first time anything read the view. Measured on
TSM's last 400 sessions: **963 rows for 275 trading days.**

| Cause | Measurement |
|---|---|
| No `config_hash` predicate on the events join | 22 configs, so a bar with an event joined 22 times |
| `entry_kind = 'next_open'` | Newest marker 2026-08-13 against events through 2026-08-18 |
| `AND e.is_cluster_head` | Drops every poller row, which carries NULL |
| A bar can carry two events | **116 dates** hold both a long and a short head |

The first three are ADR 119's three predicates, arriving one view later. The
fourth is only a chart's problem and is why the marker columns are now
arrays: a series library keyed on time silently keeps the last of a
duplicate key, so the 22x duplication would have rendered as a chart that
looked entirely correct and drew whichever config's marker sorted last.

After: **275 rows for 275 days**, markers current through 2026-08-18, and
ADBE 2016-06-22 is one row carrying `{bb_lower_touch, stoch_overbought}`
with sides `{long, short}`.

### Defects found by running things

Each of these was found with a green suite in front of it.

**Every chart date was one session early.** `v_chart.ts` is a `timestamptz`
stored at UTC midnight; `pg` builds a `Date` whose *local* getters read the
previous day anywhere west of Greenwich. Measured in Pacific:
`2026-08-18T00:00:00Z` came back as `2026-08-17`. So the chart drew every
bar and every marker one session left of where it belonged, while the event
history beside it read `signal_date` — a real `date` — and was correct. Two
panels one day apart, no error anywhere. The same bug reached the shipped
screener through `band_ts` and the ticker state through `as_of`. Fixed by
casting `::date` in all three queries, which is the only place the two cases
are distinguishable: a `Date` object does not remember which type produced
it.

**`parseRange` accepted `__proto__`.** `raw in RANGES` walks the prototype
chain, so `?range=__proto__` and `?range=toString` both passed validation
and handed an object or a function to `LIMIT $2`. `Object.hasOwn` now.
Caught by a test, not by review.

**The empty state pointed at the wrong view.** `lastFire()` read `v_screen`,
which filters `entry_kind = 'next_open'` and trails the last backtest. On a
quiet day it would have said "last fire 2026-08-13" while the feed's own
view held events from 2026-08-18 — the one line on the page whose job is to
say when something last happened would have been the one line that was
wrong. It reads `v_screen_live` now.

**`next start` could not find the database.** The repository keeps one
`.env.local`, at the root, and Next only looks inside its own directory.
Every page rendered the error state saying neither variable was set, which
looks like a broken query and is a missing path. `next.config.ts` reads the
root file now, without overwriting anything already in the environment.

### What is tested and what is not

145 tests in `web/`, up from 15.

- **63 boundary tests.** No `web/` module imports `sqlalchemy` or `db_io`
  (gate 2), none shells out or calls the MCP server, none names `holdout`
  or `split_key` (gate 9), none interpolates anything into SQL, and
  `TickerChart.tsx` is the only client component.
- **35 state tests.** The staleness banner at 1, 2 and 3 days (gate 7 — it
  is *above* 2, so exactly 2 is fresh), the empty state with and without a
  last fire (gate 6), a suppressed cell rendering its reason and no number
  (gate 4), a hit rate rendering with `n_eff`, the interval and `q=0.849`
  unrounded (gate 5), and determinism: six components render byte-identical
  twice and contain nothing that depends on today's date (gate 10).
- **12 live-database tests**, skipped when no connection string is present,
  which is how CI runs. One row per session on three tickers, every marker
  landing on a real signal date on three tickers (17.3's acceptance), the
  state's as-of matching the newest bar drawn, and both `%K` series carrying
  values that are not the same column read twice.

### The two gate items that did not pass

**"A delisted ticker renders its history and says it is delisted" cannot be
satisfied against this database.** All 96 inactive tickers either carry no
bars at all (87 of them) or carry three to four bars from 2026-08-12 with no
indicators (9 of them: UA, FB, FISV, HUBB, NKTR, PCLN, PCS, Q, CPWR). There
is no delisted ticker with history to render. `v_ticker_state` returns
nothing for every one of them, so the page shows its not-found state, and
that state deliberately does not claim the symbol is invalid — it cannot
tell an unknown symbol from a known one with no indicators.

Two things follow, neither this session's to fix. Those nine 2026-08 bars on
symbols delisted years ago are a data-quality question about symbol reuse.
And `tickers.delisted_on` is NULL on all 96 rows while `is_active` is false,
so the date a listing ended is not recorded anywhere.

**Both were fixed on 2026-08-20**, which this paragraph predates. `is_active`
and `delisted_on` are now derived from each ticker's `last_bar`: **18 names
carry a delisting date**, HUBB and Q were re-admitted as live listings, and
the 19 junk bars behind the symbol-reuse question were deleted with the fetch
guarded against writing more. 99 tickers are inactive as of that date. The
paragraph above is kept as the measurement that prompted it — ADR 129's note
that `delisted_on` is "written nowhere in the tree" was true when written and
is not now.

**Statistics on the ticker page are absent, not hidden.** ADR 114 puts the
screener's statistics one action away; the ticker page has no equivalent
because `cell_stats` has no ticker dimension (ADR 102, ADR 104). A per-cell
panel would report the same numbers the screener already shows for the same
signal type and bucket. Left out rather than duplicated.

---

## ADR 143 measured — the expanded universe, 2026-08-21

**ADR 112 holds a third time.** Zero cells survive FDR correction on either
split, now over a universe 43% larger than the one that produced the
original result.

| | measured | survive FDR | min q | avg n_eff |
|---|---|---|---|---|
| train, `bbc99a02ebdc999f` (378 tickers) | 48 | **0** | 0.7167 | 265 |
| train, `f66729c7eda212a4` (540 tickers) | 48 | **0** | **0.5727** | 265 |
| validate, `bbc99a02ebdc999f` | 28 | **0** | 0.7327 | 45 |
| validate, `f66729c7eda212a4` | 28 | **0** | 0.7402 | 41 |

Population: **540 tickers against 378**, and **195,911 in-trade `next_open`
events against 139,387**. `n_pairs` in the correlation estimate roughly
doubled, 31,599 to 55,916 in the 2024+ era.

**The minimum q-value fell from 0.7167 to 0.5727 on train and did not move
on validate.** That is the shape of noise, not of signal: a 43% larger
population moves the best-looking cell's q by a quarter on one split and
0.007 the wrong way on the other, while `fdr_alpha` is 0.05 -- still more
than eleven times away. Nothing crossed, nothing approached crossing.

**`n_eff` is flat at 265 on train and *fell* on validate, 45 to 41.** More
tickers did not buy more independent information. Pooled rho runs 0.34 to
0.46 across the eras, and adding names to the same market on the same days
adds correlated observations -- the validate split has fewer years for those
correlations to average out, which is why it went down rather than up.

**Grid is 16 cells / 64 tests**, up from 14 / 56 (ADR 144 added the long
side's close-confirmed type). Two of the sixteen cannot fire while
`bull_close_below_lower` is dormant; empty cells suppress and BH corrects
over measured cells, so 48 and 28 measured are unchanged from the previous
config.

**Provenance.** The compute phase ran as 38 resumable chunks in 61 minutes
(783,644 rows, 540 tickers, zero chunk failures). `--phase finalize`
corrected `cofire_count` on all 783,644 -- the chunked writes had stored
undercounts capped near the chunk size, 8 where 110 tickers actually
co-fired, which would have inflated `n_eff` roughly fourteenfold. Verified
afterwards: zero mismatched groups. The path backfill was killed twice by
external process termination and resumed both times without loss, being
idempotent on `fwd_window_days`.

---

## ADR 142 re-measured against ADR 112 — 2026-08-21

**ADR 112 holds.** Zero cells survive FDR correction on either split under
the widened fast/full agreement rule.

| | train | | validate | |
|---|---|---|---|---|
| | measured | survive | measured | survive |
| ADR 112 (`86e91448a65aa40b`) | 48 | **0** | 28 | **0** |
| ADR 142 (`bbc99a02ebdc999f`) | 48 | **0** | 28 | **0** |
| min q, train | 0.7604 | | 0.7167 | |
| min q, validate | 0.7061 | | 0.7327 | |

Both minima sit roughly fourteen times `fdr_alpha = 0.05`. The result is not
an artifact of ADR 044's tolerance: it now holds under two different
definitions of when the two %K columns agree.

**The benchmark arms agree.** `signal total_ret = +0.8067` against the
200-replication randomization null's 97.5th percentile of `+2.2684` — at or
below the null, 409 rows written.

**What the population did.** ADR 142 relabelled 10,172 short and 6,606 long
events from a bare band touch to a confluence, +59% and +71% on the two
confluence populations, with the row count unchanged (139,387 `next_open`
against 139,253 before — the rule renames events rather than creating them).
Average events per confluence cell went 471 -> 736.

**And effective sample size barely moved: `n_eff` 256 -> 265, +3.5%.**

That gap is the finding worth keeping. A 60% larger confluence population
bought 3.5% more independent information, because the new events co-fire on
the same days across the same names as the ones already there — exactly what
`rho_bar` is measured to account for. Pooled ρ for this config: 0.4516
(2010-2014), 0.3618 (2015-2019), 0.4707 (2020-2023), 0.2438 (2024+). Raw `n`
would have suggested the grid gained real power. It did not.

**Provenance.** The backtest under this hash was killed at 01:18 PT when the
`capitalscan-postgres` container exited 255 mid-harness; the write phase had
completed and crash recovery lost nothing (139,387 rows, all four entry
grains at identical counts). The validation harness did not run, which does
not bear on the numbers above — ADR 059's harness gates sweeping and
hand-inspection, while these come from `cell_stats` and `benchmarks`. The
`runs` row records the kill and the reason.

---

## ADR 116 — `v_ticker_state` rewritten, 2026-08-18

Not a session. A performance fix taken on its own because Sessions 17 and 18
are blocked on a stack decision and this one is stack-independent: ADR 076
makes views the shared contract, so a view's cost is a cost every consumer
pays regardless of who serves the routes.

### Measured

`max_parallel_workers_per_gather = 0`, developer database, 2,912,426 daily
indicator rows, 612 tickers.

| Query | Before | After | |
|---|---|---|---|
| `SELECT count(*) FROM v_ticker_state` | 23.8 s | **27 ms** | 880x |
| `SELECT * FROM v_positions WHERE id = 44` | 24.5 s | **23.5 ms** | 1040x |
| `SELECT * FROM v_ticker_state WHERE ticker = 'TSM'` | 17 ms | **1.4 ms** | 12x |

Index build: 4.7 s. Migration `a3c8e15d40b7`, reversible.

### The Session 15 claim this corrects

`RESULTS.md`'s Session 15 note said "nothing pushes the position's ticker
down through the view's `DISTINCT ON`", and repeated it into `BUILD.md`,
`TESTS.md`, `sessions/README.md`, Session 17's plan, and a test docstring.

It generalised from a single measurement of the **whole** view. Postgres
pushes a *constant* predicate down through `DISTINCT ON` perfectly well —
the single-ticker read was 17 ms all along. What it cannot push is a
*correlated* one, which is why `v_positions`, joining on `p.ticker`, paid
24.5 s to return one row. **The ticker page was never the query at risk**,
which is the opposite of what five documents said.

All six places are corrected in place rather than quietly edited, because
the wrong version had already been used to plan Session 17.

### Two rejected attempts, both measured first

**A LATERAL over the unchanged view.** `LEFT JOIN LATERAL (SELECT * FROM
v_ticker_state WHERE ticker = p.ticker)` produced a byte-identical plan at
22.7 s. A correlated subquery with no volatile function and no `LIMIT` gets
pulled up and the lateral flattened away. The `LIMIT` in the shipped
version prevents that *and* makes the scan stop early — it is load-bearing
twice.

**Joins inside a `DISTINCT ON`.** Correct, and only 1.7x faster at 13.7 s:
it kept the 2.9M-row join to `bars` and added an external merge sort of
74 MB to disk. This one nearly shipped on the strength of a 62x measurement
that had actually been taken against a *different* variant — one that
dropped the `bars` join entirely and would have changed behaviour. Measuring
the thing you are about to ship, rather than the thing you measured earlier,
is the lesson.

### Equivalence

`tests/integration/test_v_ticker_state_rewrite.py` rebuilds the pre-116 view
from `jobs/views.py::V_TICKER_STATE_DDL_PRE_116` under a second name and
diffs both directions with `EXCEPT` over whole rows: **zero differences
across all 612**. It also re-derives each row's expected `as_of` from
`indicators` and `bars` independently, so the suite does not merely confirm
that two views agree with each other.

The rewrite keeps an `EXISTS (bars ...)` filter that currently never
excludes anything — zero of 2,912,426 daily indicator rows lack a bar. It
is kept because the old view's inner join *would* have fallen through to
the next-newest row in that case, `indicators` has no foreign key to
`bars`, and a behaviour change justified by a measurement that happens to
hold today is how this class of defect arrives.

---

---

## ADR 145 re-measured against ADR 112 — 2026-08-21

**ADR 112 holds a fourth time.** Zero cells survive FDR correction on either
split, on a universe rebuilt with market cap priced on a single split basis.

| | train | | validate | |
|---|---|---|---|---|
| | scored | survive | scored | survive |
| ADR 112 (`86e91448a65aa40b`) | 48 | **0** | 28 | **0** |
| ADR 142 (`bbc99a02ebdc999f`) | 48 | **0** | 28 | **0** |
| ADR 145 (`f66729c7eda212a4`) | 48 | **0** | 28 | **0** |
| min q | 0.6030 | | 0.7154 | |

The scored count is identical across all three measurements, so the comparison
is like-for-like rather than a shifting denominator.

**What changed underneath it.** `crit_mcap` had been comparing a
split-adjusted close against an as-filed share count (ADR 145). Correcting it
moved `in_trade` from 5,736 to **6,325** quarters (+10.3%) and `events` from
783,762 to **865,984** (+10.5%), with the gains concentrated in mega-caps
regaining early history — AAPL from 2012 back to 2010, plus AMZN, BKNG, ORLY,
KLAC, NVDA. The best cell is `bb_lower_touch` in the 10-20% drawdown bucket at
p_hit 0.3644 against a 0.3182 baseline, and `n_events = 1213` collapses to
`n_eff = 120` under a pooled rho of 0.23-0.46.

**The validation harness passed against this config for the first time.**
All five checks — no-look-ahead, entry sanity, exit sanity, return identity,
non-overlap — in 3h58m35s over 865,984 events and 543 tickers. Session 19 had
shipped `f66729c7eda212a4` without ever running it, because the harness was
reachable only through the unresumable `--phase all`.

### The benchmark arms, and one result that disagrees

Train agrees with the cell grid. Validate does not, and the disagreement is
recorded here rather than smoothed over.

| arm, pooled | train | validate |
|---|---|---|
| buy_hold | 4.4656 | -0.0322 |
| dca_hybrid | 4.6554 | 0.0786 |
| **signal** | **2.7113** | **0.1318** |
| trim | 2.3075 | 0.0066 |
| dca_signal | 1.8098 | 0.1224 |
| random null, mean | 1.5959 | -0.1110 |
| random null, 97.5th pct | 2.7489 | 0.0224 |

**On train** the signal arm returns 2.7113 against a null 97.5th percentile of
2.7489 — below it, and roughly 60% of buy-and-hold over the same window. That
is the session 13 finding, unchanged.

**On validate the signal arm sits at the 100th percentile of the null**, above
all 200 replications, and beats buy-and-hold. Four things bound what that can
be taken to mean:

1. **The same split disagrees with itself.** `breadth_high` on validate puts
   the signal arm at the **40.5th** percentile with a return of -0.1492. ADR
   099's breadth split reverses the sign, which is the behaviour the /research
   page already renders both rows for.
2. **Validate is 2022-01-03 to 2023-12-29** and buy-and-hold returned
   **-0.0322** across it. A strategy holding cash for most of a declining
   window outperforms on exposure, not on prediction. The null controls entry
   *count* per ticker-year, not time in market.
3. **It was not the pre-registered hypothesis.** The cell grid was, and it
   finds nothing at q <= 0.05. Reading an extreme value out of four arm-by-era
   comparisons after the fact is the multiple-comparisons problem ADR 112 exists
   to apply, not an exemption from it.
4. **The cell grid on the same split still finds nothing** — 0 of 28, min q
   0.7154. If entry timing carried information on validate, the conditional hit
   rates are where it should have appeared first.

Recorded as an open question, not as a result. Confirming it would require
pre-registering the arm comparison and spending the holdout, which is one-shot
(2024-01-02 onward) and not to be spent on a hypothesis generated by looking.

## Phase 5 gate — closed 2026-08-20

Nine items, checked at the end of Session 18. The phase covers the
`handlers/` layer, the seven tools, the MCP server, and the four routes.

| # | Criterion | Evidence |
|---|---|---|
| 1 | Seven handlers, one contract, three consumers agreeing by construction | The web routes, the MCP tools, and the chat loop all reach the same seven handlers. `test_mcp_schemas.py` asserts the tool registry and `handlers.SEVEN_TOOLS` have identical keys |
| 2 | No probability leaves the handler layer without `n_eff`, an interval, and a q-value | `handlers/validate.py`, plus a structural test on the return annotations. A suppressed cell carries a reason and no rate — the union can express the difference, the view's nulled columns cannot |
| 3 | MCP server authenticated, rate limited, read-only, adding no query logic | Session 16 gate, all 10 items. No `mcp/` module imports `sqlalchemy` or `db_io`. Re-verified live 2026-08-19: seven tools, two splits, holdout refused at the handler, `predict` returning `not_found` |
| 4 | `/`, `/ticker/[sym]`, `/research`, `/chat` all render against the live database | All four verified 2026-08-19. `/chat` answered a real question end to end through MCP, showing every tool call and its raw payload |
| 5 | No route, tool, or chat surface reads holdout | `test_holdout_firewall.py`, 18 passing. Three independent guards: nothing on these routes can express it, `SplitArg` has two members, `handlers/enums.py` raises |
| 6 | `v_positions` reads its thresholds from config | ADR 115, `serving_config`. `test_v_positions_config.py` fails when the stored row and the live config disagree, and names `cscan db sync-config` |
| 7 | The chat layer performs no arithmetic and cannot query outside the seven tools | ADR 130. No SQL, no `pg`, no `JSON.parse` on the MCP boundary; tool results reach the model byte-identical |
| 8 | ADR 112's result is visible on every surface that reports a statistic | `/chat` states it above the composer; `/research` **computes** it from the rows on the page rather than restating it; `mcp/server.py::INSTRUCTIONS` carries it; the system prompt loader refuses to start without it |
| 9 | `test_holdout_firewall.py` and `test_schema_drift.py` both pass, the latter having run | Holdout: 18 passing. Schema drift is an integration test and runs in CI's slow tier against a container migrated from empty — a stronger check than a local run, since it replays the whole chain |

**Item 8 is what makes the phase honest rather than merely complete**, and
`/research` is the reason it holds under change: `KillBanner` derives the
surviving-cell count and the minimum q from the same query that draws the
grid, so the prose cannot drift from the table beside it.

### The measured result at the close

After ADR 129 (`in_trade` fails closed) removed 11.9% of the training
population and ADR 135 corrected the universe's recency:

| split | cells | suppressed | survives FDR | min q |
|---|---|---|---|---|
| train | 56 | 8 | **0** | 0.7604 |
| validate | 56 | 28 | **0** | 0.7061 |

448 cells across the full grid, 248 suppressed, **zero surviving**. Every
reported cell's confidence interval contains its baseline — 48 of 48 on
train, 28 of 28 on validate. ADR 112 was re-established rather than
assumed to survive the smaller sample.

`cell_stats` digest at the close: `7ad6eb4cda94d7e5cad85a54b49c9dc2`.

### What Phase 5 does not claim

The pooled signal arm clears its randomization null on validate (+12.63%
against +6.36%) and this is **not** an edge. It sits far below the null on
train (+81.68% against +216.70%), the breadth_high split disagrees in sign
on validate (−6.45% against +23.61%), and one uncorrected arm comparison on
one split is not the FDR-corrected cell grid — which is where an edge would
have to appear, and does not.


## Deployed, 2026-08-20

`capitalscan.vercel.app`, built from `main` on every push. Neon Postgres
16.15 behind it, migrated to the same head as research (`d2f6b48e1a07`) —
ADR 053's "same migrations applied to both" is now literally true rather
than aspirational.

**921,533 rows synced**, every table verified row-for-row against the
local subset, 0 mismatches. 410MB, 80% of Neon's 512MB free tier.

| route | serves |
|---|---|
| `/` | the screener, three years of dates |
| `/ticker/[sym]` | chart and history, ending at the last closed bar |
| `/research` | the cell grid, computing ADR 112's result from the synced rows |
| `/chat` | renders and states the finding; **cannot answer** |

`/chat` reaches MCP on `127.0.0.1`, which on Vercel is Vercel's own
loopback. That is ADR 118's boundary, not a defect.

**What the deployed site deliberately does not have**: a live price or
today's candle. `bars_live` is not synced (ADR 137), because a nightly
copy would show a price frozen at the last sync and label it live — the
failure ADRs 131 and 134 fixed, and worse remotely because nobody there
can see whether the poller is running. The deployed chart ends at
yesterday's close.

**It is as current as the last `cscan nightly`, not as current as the
poller.** The poller writes locally; the nightly chain syncs. Those are
different clocks and the deployed site tracks the slower one.

Authentication is ADR 138, currently disabled by request.


## Holdout

**Evaluated once. Published whatever it says.**

*(Empty until the end. Do not look.)*

---

## Kill criteria status

**Criterion 1 fired 2026-08-16.** Recorded here with the same detail ADR 033 asks for.

| Criterion | Status | Evidence |
|---|---|---|
| No cell beats baseline at sufficient `n_eff` after FDR | **FIRED** | Three configs, three signal definitions, zero surviving cells. Minimum q 0.706 to 0.849 against α 0.05 |
| Validation edge under half of training edge | **Not applicable** | Presupposes a positive training edge. There is none to halve |
| Holdout edge negative | **Not evaluated** | Holdout untouched. See "The holdout is a one-shot resource" below |

### Criterion 1, the measurement

ADR 033's wording: *"No cell beats its per-ticker-year baseline by the power-adjusted threshold at sufficient `n_eff` after FDR correction: the two-indicator hypothesis is dead as a standalone claim."*

Three configurations have now been measured end to end. Each used a different signal definition. None produced a cell surviving FDR correction.

| Config | Session | Tests | Min q | Survive FDR |
|---|---|---|---|---|
| `1835688bf7d760ba` | 12, 13 | 48 | 0.769 | 0 |
| `697f3ae71428d392` | 14 | 56 | 0.790 | 0 |
| `86e91448a65aa40b` | ADR 110 | 224 train / 224 validate | 0.849 / 0.706 | 0 / 0 |

The ADR 110 run is the one that fires the criterion, because it is the first to satisfy every clause simultaneously.

| Clause | Train | Validate |
|---|---|---|
| Cells enumerated | 224 | 224 |
| Cells at sufficient `n_eff` (unsuppressed) | 124 | 56 |
| Mean `n_eff` | 93.3 | 20.8 |
| Minimum q-value | 0.8492 | 0.7061 |
| Cells surviving FDR at α 0.05 | **0** | **0** |

124 cells on train at a mean `n_eff` of 93.3 is "sufficient `n_eff`" by any reading of the clause. The minimum q-value is off the threshold by a factor of seventeen. This is not a near miss.

Three arms point the same way on the same run:

| Split | Arm | Return | Null p50 | Null p97.5 |
|---|---|---|---|---|
| train | buy_hold | **+383.66%** | | |
| train | signal | +85.75% | +102.50% | +216.70% |
| validate | buy_hold | −3.69% | | |
| validate | signal | +12.63% | −12.45% | +6.36% |

Validate's signal arm clears its own null for the first time across three configs. It is not read as an edge: it performs better out-of-sample than in-sample, which is backwards from what a real effect looks like, on a sample that just halved. The train split, with four times the data, has the signal 298 points behind buy-and-hold and below the null's median.

Session 13 additionally found short-term tax removes the strategy's entire pre-tax return, and Session 14 found every drawdown-slice interval crosses zero, retiring ADR 015's central claim at this sample.

### Why this is a measurement and not an artifact

`stats self-validate` passes on the same run.

| Check | Result | Threshold |
|---|---|---|
| Null test on driftless synthetic data | 2 of 480 cells at q < 0.05 = 0.42% | 5% |
| Recovery test against the analytical baseline | gap 0.039 pp | 1.0 pp |
| Deliberately broken variant (SE on raw `n`) | caught at 11.67% | must fail |

The third row is the load-bearing one. The pipeline detects a deliberately introduced bug of exactly the kind that would manufacture false significance, and finds nothing in real data. A layer that can catch its own sabotage and still reports zero is reporting a fact about the data.

The backtest harness passes 5/5 on every run: `no_lookahead`, `entry_sanity`, `exit_sanity`, `return_identity`, `non_overlap`.

### Criterion 2, and why "not applicable" rather than blank

*"Validation edge under half the training edge → overfit. Cut features, widen cells."*

Both splits exist and both were measured, so this is evaluable rather than pending. It cannot fire because it presupposes a training edge to be half of. The train signal arm sits 298 points behind buy-and-hold and below its null's median, and zero train cells survive correction.

You cannot overfit to an effect you never found. Recorded as not applicable rather than left blank, because a blank reads as "not yet looked at."

### The holdout is a one-shot resource

Holdout is untouched and stays that way pending a direction decision.

Era 2024+ is the holdout split, and it is the same date range whatever signal is tested. Spending it to confirm a hypothesis that train and validate already retired buys very little and costs the firewall for whatever replaces it. Per ADR 019 and ADR 033, holdout is evaluated exactly once.

If the decision is to close out the two-indicator hypothesis permanently, run it and publish. If the decision is to pivot the input signal per ADR 033, leave it sealed.

### What this does not retire

Criterion 1 kills **the two-indicator hypothesis as a standalone returns predictor**. It is a statement about `p_hit` against a per-ticker-year baseline, and about the benchmark arms built on the same events. Three things sit outside that claim and are untouched by it.

**Detection is not prediction.** The detector fires correctly, deterministically, and with verified lookahead handling on 630,592 events. That a `confluence_low` does not predict a 5-day return better than the ticker's own base rate is a different claim from "the event is not worth seeing." Attention-directing use is untested rather than disproven — and untested is exactly what it remains, because nothing measured so far speaks to it. Any such use is a human judgment on top of an event feed, not a validated edge, and it should be described that way.

**Phase 6's model surface is related but not identical.** The cell grid tests fourteen fixed cells; the model per ADR 093 predicts eleven heads over continuous features, including interactions no fixed grid can express, and terminal-return quantiles as well as reachability. That is a genuinely different hypothesis class, and criterion 1 does not test it directly.

ADR 093 anticipated this exact question and wrote its own answer into its status rationale: *"Provisional rather than Pinned: ... ADR 033's kill criteria sit between here and there. If Phase 4 finds no cell survives FDR correction, there may be no model to expand."* Fourteen cells at a mean `n_eff` of 93 showing nothing is weak prior support for a model conditioning on more features with less effective data per condition. Not impossible; not encouraging. Any Phase 6 decision should cite this measurement rather than route around it.

**The engine.** Per ADR 033: the event-study engine with correct look-ahead handling and MFE/MAE tracking, the tool-restricted chat layer, the calibration methodology, and the ingest and scheduling pipeline all survive a null result. Four alternative signal families are testable in the same framework with no rewrite: volatility term structure, earnings drift, cross-sectional momentum residuals, volume-price divergence.

### Recorded

Three configs, three signal definitions, 630,592 events, 328 cells across two splits, zero surviving FDR correction, and a self-validation suite that catches a planted bug on the same run.

ADR 033 was written before any code existed, for this outcome specifically: *"Built for that outcome, a null result stops being a failure. A project reporting 'I tested this rigorously and found no edge, here is the infrastructure proving it' reads better than a suspiciously profitable backtest."*

The measurement worked.
---

## ADR 112 re-measured on the corrected universe — 2026-08-22

**ADR 112 holds a fifth time.** Zero cells survive FDR correction on either
split, measured on the universe rebuilt after the ADR 145 share-basis fix,
the ADR share-count corrections, and the `McapPlausibility` ceiling.

| | train | | validate | |
|---|---|---|---|---|
| | scored | survive | scored | survive |
| ADR 112 (`86e91448a65aa40b`) | 48 | **0** | 28 | **0** |
| ADR 142 (`bbc99a02ebdc999f`) | 48 | **0** | 28 | **0** |
| ADR 145 (`f66729c7eda212a4`) | 48 | **0** | 28 | **0** |
| this rebuild (`f66729c7eda212a4`) | 48 | **0** | 28 | **0** |
| min q | 0.6400 | | 0.7317 | |

**The scored denominator is 48/28 in all four**, so this is like-for-like and
not a shifting grid. The minimum q moved from 0.6030 to 0.6400 on train and
0.7154 to 0.7317 on validate — further from significance, not closer.

**Population.** 51,837 universe rows, **6,299 in_trade** quarters across 543
tickers; 862,326 priced events. Against the ADR 145 measurement that is
6,325 -> 6,299 in_trade (-26) and 865,984 -> 862,326 events, the loss being
the seven tickers that lost membership when the ADR ratio and mcap ceiling
corrections landed (NTES, ONC, HTHT, GRMN, PKG, AAP, SIMO).

The best train cell is still `bb_lower_touch` in the 0-10% drawdown bucket:
`n_events = 4866` collapsing to `n_eff = 599`, p_hit 0.1981 against a 0.1759
baseline, q = 0.6400.

### The harness, and what it cost this time

All five checks passed in **48m21s** over 864,133 events and 858 tickers —
against 3h58m35s for the same five checks on the previous rebuild. The
difference is the parallel harness (ticker slices spooled to parquet), not a
smaller job: this run scored 864,133 events against 865,984.

### `entry_price` means one thing again

The out-of-trade events in this config now number 1,807 across 634 tickers,
**every one unpriced**, all written by a single `cscan events` run. Before
the single-writer fix, 755 out-of-trade events carried an `entry_price` and
1,324 `path` rows were built from them.

That restores the stated reason behind the four-module allowlist in
`test_events_in_trade_filter.py` — `entry_price IS NOT NULL` means "the
backtest priced this" — rather than leaving it true only by accident.

### The benchmark arms

Pooled era, latest run per split. `benchmarks` accumulates generations under
one `config_hash` — three train runs sit there now — so every figure below is
scoped to a single `run_id`. The serving layer does the same, correctly, via
`LATEST_RUN` in `web/lib/research.ts`, ordering on `computed_at` rather than
on the timestamp embedded in the id.

| arm, pooled | train | validate |
|---|---|---|
| dca_hybrid | 4.6041 | 0.0800 |
| buy_hold | 4.4159 | -0.0309 |
| dca_lump | 4.4159 | -0.0309 |
| dca_fixed | 4.3840 | 0.1043 |
| **signal** | **2.5301** | **0.1385** |
| trim | 2.2891 | 0.0082 |
| dca_signal | 1.7784 | 0.1244 |
| random null, mean | 1.5051 | -0.1250 |
| random null, 97.5th pct | 2.6597 | 0.0097 |

**Train agrees with the cell grid.** The signal arm returns 2.5301 against a
null 97.5th percentile of 2.6597 — below it, and 57% of buy-and-hold over the
same window. That is the session 13 finding, unchanged across four rebuilds
(2.7113 against 2.7489 last time).

**Validate still disagrees, and it is still recorded rather than smoothed.**
The signal arm is the best of all eight arms at 0.1385, above the null's
97.5th percentile of 0.0097, while buy-and-hold is negative at -0.0309. The
same shape as the previous rebuild (0.1318 against 0.0224).

This does not overturn anything. The cell grid is where the claim lives, and
zero cells survive FDR on validate with a minimum q of 0.7317. A single
pooled arm beating a null on the smaller split, with no cell-level
significance under it, is what an underpowered favourable draw looks like.
The holdout remains unspent.

### Still outstanding after this rebuild

Five universe rows remain above $5T, one of them `in_trade` (AAP
2011-12-31, $5.04T). All five are the x1,000 share-scale class that
`McapPlausibility`'s $6T ceiling cannot reach without threatening a real
mega-cap: AAPL sits at $4.25T. ADR 146 removes the cause at ingest, and
`scripts/adr146_clear_scale_errors.sql` clears the 33 rows already stored —
deliberately deferred to the next rebuild, since propagating it here would
mean redoing the compute and harness phases this run has already finished.

---

## ADR 112 on the fully corrected universe — 2026-08-22 (stage 7)

**ADR 112 holds a sixth time.** This is the first measurement with every
known market-cap defect fixed: the split basis (ADR 145), the ADR share
counts, the `McapPlausibility` ceiling, and the x1,000 scale class (ADR 146).

| | train | | validate | |
|---|---|---|---|---|
| | scored | survive | scored | survive |
| ADR 112 (`86e91448a65aa40b`) | 48 | **0** | 28 | **0** |
| ADR 142 (`bbc99a02ebdc999f`) | 48 | **0** | 28 | **0** |
| ADR 145 (`f66729c7eda212a4`) | 48 | **0** | 28 | **0** |
| stage 6 rebuild | 48 | **0** | 28 | **0** |
| stage 7, ADR 146 | 48 | **0** | 28 | **0** |
| min q | 0.6729 | | 0.7317 | |

The scored denominator is 48/28 in all five. Minimum q on train has moved
0.6030 -> 0.6400 -> 0.6729 across the three corrections, each time further
from significance rather than closer.

**Population.** 51,837 universe rows, **6,295 in_trade** across 540 tickers;
863,489 events across 857 tickers. Against stage 6 that is -4 in_trade
quarters and -644 events, which is exactly the x1,000 correction: AAP, ALK
and ENSG lose the quarters whose market caps were wrong by three orders of
magnitude.

**Market cap after the fix.** Zero universe rows above $5T, against five
before (one `in_trade`). The maximum is now **$4.84T**, which is AAPL and is
real. Every corrupt row fell by exactly 1000x — AAP 2011-12-31 $5,044B ->
$5.3B, SWKS 2012-03-31 $5,210B -> $5.2B, MAA 2014-06-30 $5,479B -> $5.5B,
WWD 2020-09-30 $5,001B -> $5.0B, ALK 2011 $2,453B -> $2.5B.

**Harness:** all five checks PASS on 863,489 events / 857 tickers.

### The benchmark arms

| arm, pooled | train | validate |
|---|---|---|
| dca_hybrid | 4.5634 | 0.0800 |
| buy_hold | 4.3767 | -0.0309 |
| dca_lump | 4.3767 | -0.0309 |
| dca_fixed | 4.3449 | 0.1043 |
| **signal** | **2.4920** | **0.1385** |
| trim | 2.2707 | 0.0082 |
| dca_signal | 1.7717 | 0.1243 |
| random null, mean | 1.5354 | -0.1250 |
| random null, 97.5th pct | 2.6777 | 0.0097 |

Train is unchanged in substance: the signal arm returns 2.4920 against a
null 97.5th percentile of 2.6777, below it, and 57% of buy-and-hold.
Validate still disagrees, still recorded: signal is best of eight arms at
0.1385 while buy-and-hold is negative, with zero cells surviving FDR beneath
it. The holdout remains unspent.

### The stale-event sweep nearly corrupted this

The sweep predicate `run_id < 'backtest_compute_<today>'`, which the session
20 notes prescribe, **matched nothing** — an earlier compute had run the same
day, and `'backtest_compute_20260822T093630_...'` sorts greater than
`'backtest_compute_20260822'`. The sweep printed `DELETE 0` and the
verification query reused the same predicate, so it printed `0 stale` and
confirmed its own error.

644 events across AAP, ALK and ENSG reached the harness, which **passed**:
those three tickers were absent from the new run entirely, so there was no
competing cluster head for `_check_non_overlap` to catch. Found by grouping
`events` by `run_id` directly. Corrected form and the rule it produced —
verify with a different predicate than you deleted with — are in the session
20 notes and `scripts/adr146_clear_scale_errors.sql`.

---

## ADR 112 on the watch-universe rebuild — 2026-08-24 (stage 9)

**ADR 112 holds a seventh time.** Zero cells survive FDR correction on
either split. This is the first measurement taken after ADR 148's sector
backfill, which is what made it necessary: populating 254 sectors changed
which median `crit_rel_return` compares against, and `in_trade` moved
6,295 -> 6,641.

| | train | | validate | |
|---|---|---|---|---|
| | scored | survive | scored | survive |
| ADR 112 (`86e91448a65aa40b`) | 48 | **0** | 28 | **0** |
| ADR 142 (`bbc99a02ebdc999f`) | 48 | **0** | 28 | **0** |
| ADR 145 (`f66729c7eda212a4`) | 48 | **0** | 28 | **0** |
| stage 6 | 48 | **0** | 28 | **0** |
| stage 7 (ADR 146) | 48 | **0** | 28 | **0** |
| stage 9 (ADR 148/149) | 48 | **0** | 28 | **0** |
| min q | 0.6964 | | 0.7350 | |

**The interesting number is not the zero.** Minimum q on train has walked
**0.6030 -> 0.6400 -> 0.6729 -> 0.6964** across four successive data
corrections -- the split basis, the ADR share counts, the x1,000 scale
class, and the sector taxonomy. Every one of those fixes was in the
direction that would plausibly *reveal* an edge if one were there, and the
measurement moved further from significance each time.

The scored denominator is 48/28 in all six, so the comparison is
like-for-like rather than a shifting grid.

**Population.** 910,178 in-trade events across 544 tickers, plus 197,688
watch events across 447 (ADR 149), fully computed and read by no statistic.
6,641 `in_trade` and 1,436 `in_watch` universe quarters.

### The benchmark arms

| arm, pooled | train | validate |
|---|---|---|
| dca_hybrid | 4.4034 | 0.0816 |
| buy_hold | 4.2450 | -0.0273 |
| dca_fixed | 4.1649 | 0.1027 |
| **signal** | **2.5264** | **0.1263** |
| trim | 2.2325 | 0.0101 |
| dca_signal | 1.6962 | 0.1233 |
| random null, mean | 1.4877 | -0.1266 |
| random null, 97.5th pct | 2.8338 | 0.0154 |

Train is unchanged in substance: the signal arm returns 2.5264 against a
null 97.5th percentile of 2.8338 -- below it, and 60% of buy-and-hold.
Validate still disagrees and is still recorded rather than smoothed: signal
is best of eight arms at 0.1263 while buy-and-hold is negative, with zero
cells surviving FDR beneath it.

### Three defects the harness caught, none of them the obvious one

The harness failed twice before passing, and every failure was real.

**Provisional poller rows were never superseded (ADR 150).** ADR 140 made
the poller's row yield to the nightly, but that only happens when the two
share a key -- and the writers routinely pick a different *primary*
`signal_type` from the same fired set. 31 rows survived with an observed
`entry_price`, no exit and no cluster tagging. Only 8 were the "settled bar
disagrees" case the first diagnosis assumed; 23 were already carried inside
a backtest row's `signal_types_all`.

**`run_events` erased the backtest's `entry_price`.** It wrote
`entry_price=None` *and* owned the column, so every nightly nulled a price
the backtest computed while `gross_ret` -- which it does not own -- survived.
Two rows became a return with no entry. Ruling C4 settles it: a writer names
only what it computes.

**`run_events` tagged clusters from a five-day window (ADR 151).** Ruling C5
assigns those columns to the backtest exclusively. DKNG, EXR, NTNX and STZ
each carried heads on 08-17 and 08-24, exactly 5 trading bars apart, because
the nightly could not see the earlier head.

**And one the harness could not catch, found by querying the result.** The
first ADR 149 run wrote 245k watched events as `in_trade=true`:
`_EVENT_COLUMNS` had no slot for the flags, so
`pd.DataFrame(rows, columns=...)` dropped them and the column fell back to
its `NOT NULL DEFAULT true`. Nothing raised, and the harness would have
passed a population containing the watch universe mislabelled as tradeable.
The guard is now general rather than covering `path_metrics` alone.


---

## 2026-08-25 — Phase 6 opens: the training matrix

No model fitted. What was measured, all against `f66729c7eda212a4`:

**The frame** (`research/features.py`, ADR 147 partition applied):

| split | rows | tickers | dropped ETF | dropped no-label | sector levels |
|---|---|---|---|---|---|
| train | 125,714 | 401 | 741 | 8,893 | 11 |
| validate | 26,788 | 305 | 67 | 1,330 | 11 |

**Labels already existed.** ADR 113's four are columns on `events`, written
by `peak_labels.py` and the backtest:

| split | R₅ | R₁₀ | M₅ | M₁₀ | total |
|---|---|---|---|---|---|
| train | 135,348 | 135,348 | 126,455 | 126,455 | 135,348 |
| validate | 28,185 | 28,185 | 26,855 | 26,855 | 28,185 |
| holdout | 63,426 | 62,952 | 59,279 | 58,823 | 64,010 |

Label means, as a sanity check that the two families differ as they must
($M_h \ge R_h$ by construction):

    train      fwd_ret_5d  0.0028   peak_ret_5d  0.0272
               fwd_ret_10d 0.0053   peak_ret_10d 0.0393
    validate   fwd_ret_5d -0.0004   peak_ret_5d  0.0340
               fwd_ret_10d -0.0007  peak_ret_10d 0.0497

**Two columns are empty and were nearly shipped as features:**

    events.sector      0 of 227,543 populated
    events.mcap_usd    0 of 227,543 populated

Values live in `tickers.sector` (11 GICS levels) and `universe.mcap_usd`
(47,181 values, quarterly from 2010-03-31). Both now read from those, the
market cap through a lateral bounded by `as_of <= signal_date`.

## 2026-08-25 — ETFs enter the trade universe (ADR 154)

Ingested SPY, VOO and IBIT; QQQ was already present.

| | daily bars | from | mcap | in_trade |
|---|---|---|---|---|
| SPY | 5,510 | 2004-09-29 | $685B | yes |
| QQQ | 5,282 | 2005-08-24 | $289B | yes |
| VOO | 4,013 | 2010-09-09 | NULL | yes, by exemption |
| IBIT | 656 | 2024-01-11 | NULL | yes, by exemption |

Each start date matches the fund's own inception. `cscan shares` resolves
SPY (99 rows) and neither VOO nor IBIT, which is what ADR 154 exists to
stop mattering: before it, VOO failed `crit_mcap` alone while passing
SMA200, its slope and relative return.

Pollable population afterwards: **184 trade, 28 watch**.

Only 2026Q2 is evaluated for the three new tickers. The other 65 quarters
are ~2.6 hours at 2m23s each and are in `BACKLOG.md`.


## 2026-08-25 — the bar for ADR 113 check 5

The unconditional baseline's **validation** pinball loss, fitted on train
labels only, weighted `1/|cluster|`. 125,714 train / 26,788 validate rows.
A model must come in **below** these to be worth promoting.

| head | τ=0.05 | τ=0.25 | τ=0.50 | τ=0.75 | τ=0.95 |
|---|---|---|---|---|---|
| `fwd_ret_5d` | 0.00573 | 0.01457 | 0.01693 | 0.01376 | 0.00541 |
| `fwd_ret_10d` | 0.00806 | 0.02110 | 0.02437 | 0.01945 | 0.00736 |
| `peak_ret_5d` | 0.00301 | 0.01033 | 0.01529 | 0.01488 | 0.00648 |
| `peak_ret_10d` | 0.00358 | 0.01314 | 0.01985 | 0.01922 | 0.00811 |

Shape worth noting before any model exists: loss peaks at the median and
falls toward both tails, which is what pinball does when the label
distribution is tight — there is simply less to be wrong about at τ=0.05.
The 10-day heads cost more than the 5-day ones throughout, which is the
wider distribution and not a difficulty ranking.

**A per-ticker-year baseline was also measured and is not constructible.**
Train covers 2010–2021 and validate 2022–2023 with **zero** ticker-year
overlap, so every lookup falls back to the global value and the two agree
to five decimals. Recorded as an open item against ADR 113's wording.


## 2026-08-25 — first fit: twenty heads, purged walk-forward CV

**This is not ADR 113's check 5.** It is cross-validation *inside* train
(2010–2021, seven folds). The validate split (2022–2023) has not been
touched and the holdout has not been looked at. Check 5 is a separate
measurement against held-out data and is not reported here.

125,714 rows, 4,527 sessions, 20 heads, **281 seconds** total.

| head | folds won | mean impr% | worst% | best% |
|---|---|---|---|---|
| `terminal_h5_q05` | 7/7 | 4.86 | 1.26 | 11.18 |
| `terminal_h5_q25` | 7/7 | 0.93 | 0.19 | 2.16 |
| `terminal_h5_q50` | 6/7 | 1.00 | −0.12 | 1.93 |
| `terminal_h5_q75` | 7/7 | 4.00 | 1.47 | 5.38 |
| `terminal_h5_q95` | 7/7 | 12.61 | 8.20 | 21.89 |
| `terminal_h10_q05` | 7/7 | 4.65 | 1.19 | 11.43 |
| `terminal_h10_q25` | 6/7 | 0.73 | −0.01 | 2.89 |
| `terminal_h10_q50` | 6/7 | 0.55 | −0.23 | 1.41 |
| `terminal_h10_q75` | 7/7 | 3.38 | 0.14 | 7.08 |
| `terminal_h10_q95` | 7/7 | 11.85 | 6.69 | 24.58 |
| `peak_h5_q05` | 6/7 | 1.03 | −1.05 | 2.13 |
| `peak_h5_q25` | 7/7 | 3.36 | 0.01 | 5.01 |
| `peak_h5_q50` | 7/7 | 7.91 | 4.28 | 13.50 |
| `peak_h5_q75` | 7/7 | 12.22 | 6.82 | 22.56 |
| `peak_h5_q95` | 7/7 | 16.83 | 9.36 | 31.95 |
| `peak_h10_q05` | 6/7 | 1.13 | −0.59 | 3.03 |
| `peak_h10_q25` | 7/7 | 4.07 | 1.51 | 6.10 |
| `peak_h10_q50` | 7/7 | 7.95 | 4.75 | 14.34 |
| `peak_h10_q75` | 7/7 | 11.48 | 6.05 | 21.54 |
| `peak_h10_q95` | 7/7 | 15.33 | 6.52 | 29.10 |

**15 of 20 heads beat the baseline on every fold.**

### Three reasons not to read that as an edge yet

**Relative improvement flatters the tails structurally.** At τ=0.95 the
baseline loss is ~0.005, so 12% of it is ~0.0006. The heads with the
largest percentages are the ones where the absolute number is smallest.
Ranking heads by this column ranks them mostly by τ.

**The peak family improves far more than the terminal family, and that has
a mundane explanation.** $M_h$ is a maximum: bounded below, and driven by
dispersion rather than direction. Dispersion is genuinely predictable from
`rv_pct_252d`, `bb_width_pct` and `vix_close`, all of which are in the
feature set. A model that forecasts volatility well will score well on
every peak head without knowing anything about which way price goes.

DESIGN §7.2 anticipated exactly this as the model's addition over the cell
grid — *"a signal that does not change P(R_5 ≥ 3%) can still narrow or
widen the spread of R_5, and the grid is blind to that by construction"* —
so finding it is the design working, not a surprise. It is also not a
directional claim.

**The directional heads are the weakest ones.** `terminal_h5_q50` and
`terminal_h10_q50` carry the "which way does it go" question and improve
0.55–1.00%, losing a fold each. `terminal_h10_q50`'s worst fold is −0.23%.
That is consistent with ADR 112 rather than against it.

**One diagnostic worth keeping:** `terminal_h5_q50` fold 2017 stopped at
`best_iteration = 1`. Early stopping fired immediately, meaning no tree
after the first improved the fold loss. That is the model saying it found
nothing, legibly.

### What has to happen before any of this counts

Check 5 on the validate split, per head, against the bar recorded above.
Then coverage — DESIGN §7.6 checks quantile heads by whether the realised
fraction below $\hat{Q}_{0.25}$ is 25%, which a head can fail while
posting a good pinball loss.


## 2026-08-25 — ADR 113 check 5, on the validate split

**The holdout was not read.** Rounds come from the median `best_iteration`
across the seven CV folds inside train; validate is touched once per head,
for scoring. Using validate for early stopping and then scoring on it is
the leak this structure exists to prevent.

train 125,714 → validate 26,788. 20 heads, 308 seconds.

| head | rounds | model | baseline | impr% | |
|---|---|---|---|---|---|
| `terminal_h5_q05` | 86 | 0.00546 | 0.00573 | 4.72 | PASS |
| `terminal_h5_q25` | 63 | 0.01439 | 0.01457 | 1.23 | PASS |
| **`terminal_h5_q50`** | 53 | 0.01694 | 0.01693 | **−0.09** | **FAIL** |
| `terminal_h5_q75` | 104 | 0.01340 | 0.01376 | 2.66 | PASS |
| `terminal_h5_q95` | 146 | 0.00477 | 0.00541 | 11.81 | PASS |
| `terminal_h10_q05` | 83 | 0.00779 | 0.00806 | 3.32 | PASS |
| `terminal_h10_q25` | 41 | 0.02097 | 0.02110 | 0.62 | PASS |
| **`terminal_h10_q50`** | 22 | 0.02449 | 0.02437 | **−0.49** | **FAIL** |
| `terminal_h10_q75` | 84 | 0.01908 | 0.01945 | 1.87 | PASS |
| `terminal_h10_q95` | 115 | 0.00664 | 0.00736 | 9.77 | PASS |
| `peak_h5_q05` | 66 | 0.00301 | 0.00301 | 0.01 | PASS |
| `peak_h5_q25` | 94 | 0.00987 | 0.01033 | 4.43 | PASS |
| `peak_h5_q50` | 205 | 0.01361 | 0.01529 | 11.01 | PASS |
| `peak_h5_q75` | 220 | 0.01238 | 0.01488 | 16.82 | PASS |
| `peak_h5_q95` | 176 | 0.00512 | 0.00648 | 21.10 | PASS |
| `peak_h10_q05` | 41 | 0.00357 | 0.00358 | 0.26 | PASS |
| `peak_h10_q25` | 110 | 0.01242 | 0.01314 | 5.49 | PASS |
| `peak_h10_q50` | 179 | 0.01754 | 0.01985 | 11.62 | PASS |
| `peak_h10_q75` | 171 | 0.01596 | 0.01922 | 16.94 | PASS |
| `peak_h10_q95` | 235 | 0.00672 | 0.00811 | 17.07 | PASS |

**18/20 pass. The two failures are the two directional heads.**

### The pattern is the result

Every peak head passes. Every terminal *tail* head passes. The only
failures are `terminal_h5_q50` and `terminal_h10_q50` — the two heads that
carry the "which way does it go" question and nothing else.

$M_h$ is a maximum, so it is driven by dispersion. The terminal tails are
also dispersion: $\hat{Q}_{0.05}$ and $\hat{Q}_{0.95}$ of $R_h$ describe
how wide the distribution is, not where it is centred. The median is the
only head in the fan that is a statement about *location*.

So the model has learned to forecast **spread** and has learned nothing
about **direction**. `rv_pct_252d`, `bb_width_pct`, `vix_close` and
`atr`-derived features are in the feature set and volatility is genuinely
autocorrelated, so this is the expected thing to be learnable. DESIGN §7.2
named it in advance as the model's addition over the cell grid.

### What this does and does not decide

**ADR 113's kill criterion does not fire.** Its wording is "no better than
the unconditional baseline in pinball loss **at any horizon**", and 18
heads beat it. By the letter of the pre-registered rule, Phase 6 continues.

**It is not a directional edge, and should not be reported as one.** The
two-indicator hypothesis ADR 112 tested was about direction, and both heads
expressing it failed out-of-sample. Nothing here contradicts ADR 112; the
model found a different thing than the one the project set out to find.

**Two passes are ties.** `peak_h5_q05` at +0.01% and `peak_h10_q05` at
+0.26% are not distinguishable from the baseline in any practical sense.
Counting them as passes is following the rule as written, and the rule has
no tolerance band. Worth adding one before this number is quoted anywhere.

### Before this is load-bearing

Coverage (DESIGN §7.6): the realised fraction below $\hat{Q}_{0.25}$ should
be 25%. **A head can post a winning pinball loss and still be badly
calibrated**, and the product is the probability, so coverage decides
whether any of this is servable. Not yet measured.


## 2026-08-25 — coverage (DESIGN §7.6), and it fails

Same protocol as check 5: rounds from CV inside train, validate scored
once, holdout untouched. DESIGN §7.4's post-fit sort applied, so crossing
quantiles are not being mistaken for miscalibration.

Realised fraction of validate labels at or below $\hat{Q}_	au$:

| | τ=0.05 | τ=0.25 | τ=0.50 | τ=0.75 | τ=0.95 |
|---|---|---|---|---|---|
| **target** | 0.05 | 0.25 | 0.50 | 0.75 | 0.95 |
| `terminal_h5` | 0.087 | 0.328 | 0.553 | 0.760 | 0.935 |
| `terminal_h10` | 0.090 | 0.335 | 0.544 | 0.761 | 0.937 |
| `peak_h5` | 0.077 | 0.297 | 0.527 | 0.738 | 0.934 |
| `peak_h10` | 0.073 | 0.285 | 0.503 | 0.724 | 0.925 |

### The fan is too narrow, at both ends at once

8.7% of outcomes fall below $\hat{Q}_{0.05}$ where 5% should, and only
93.5% fall below $\hat{Q}_{0.95}$ where 95% should. Both errors point the
same way: **more mass lands outside the interval than the interval
claims**. A 90% band built from these two heads covers about 85%.

The lower half is worse than the upper. Every head over-covers at τ=0.05
and τ=0.25 by 45–75% in relative terms, while τ=0.75 and τ=0.95 are within
a few points. The fitted fan sits too high and is too tight below.

### Why this matters more than check 5

DESIGN §7.6 is explicit: *"The product **is** the probability, so
calibration is the metric."* Pinball loss rewards being close on average;
coverage asks whether the number means what it says. **A head can win the
first and fail the second**, and eighteen of these did exactly that.

Nothing here is servable as a probability. A user told "5% chance of a move
below X" who sees it 8.7% of the time has been given a wrong number, and
invariant 8 requires every probability to travel with `n_eff` and a
confidence interval precisely because that claim has to hold.

### What it does not overturn

Check 5's pattern still stands and is unaffected by calibration: the two
directional heads fail and the dispersion heads pass. Coverage says the
dispersion the model found is systematically **understated**, not that it
is absent.

### The open question this creates

DESIGN §7.6 says quantile heads are *"checked by coverage rather than
recalibrated"*, and isotonic regression is specified for binary heads only
— which ADR 113 retired. So the design has no repair path for exactly the
failure that occurred, because the heads it wrote the repair for no longer
exist.

Three options, none taken here:

1. **Conformal calibration on validate.** Widen each fan by the empirical
   residual quantile. Standard, distribution-free, and honest about being
   a post-hoc correction.
2. **Extend isotonic to quantile heads**, contradicting §7.6 as written.
3. **Ship nothing until coverage is met by the fit itself.** Strictest, and
   the one most in keeping with §7.6's reasoning.

This belongs to whoever set the design, not to the session that measured
the miss.


## 2026-08-25 — the coverage miss is a regime shift, not a model defect

Two measurements, in order.

**ADR 155 option A: relax regularisation.** Ruled out.

| variant | mean abs coverage error | sum loss |
|---|---|---|
| baseline (§7.5) | 0.0386 | 0.05497 |
| `lambda_l2=1.0` | 0.0384 | 0.05497 |
| `lambda_l2=0`, 31 leaves, depth 6 | 0.0394 | 0.05501 |
| `lambda_l2=0`, 63 leaves, depth 8 | 0.0399 | 0.05513 |

Coverage does not improve. Both it and loss degrade slightly, and `peak_h5`
degrades monotonically (0.0258 → 0.0285).

**The featureless control.** A train-fitted unconditional quantile — a
constant — reproduces the miss:

| τ | fitted model | constant |
|---|---|---|
| 0.05 | 0.087 | 0.087 |
| 0.25 | 0.328 | 0.333 |
| 0.50 | 0.553 | 0.536 |
| 0.75 | 0.760 | 0.730 |
| 0.95 | 0.935 | 0.926 |

**The labels moved.**

    fwd_ret_5d      train      validate      shift
      q05         -0.05790    -0.07603     -0.01812
      q25         -0.01491    -0.02448     -0.00957
      q50          0.00388     0.00078     -0.00310
      q75          0.02200     0.02420     +0.00220
      q95          0.05915     0.07049     +0.01133
      mean         0.00282    -0.00044     -0.00325
      sd           0.04156     0.04713     +13%

    peak_ret_5d     train      validate      shift
      q95          0.08772     0.10675     +0.01903
      mean         0.02724     0.03401     +0.00678

Train 2010–2021, validate 2022–2023. Validate is 13% more volatile with
both tails pushed outward, and the median return crosses from positive to
approximately zero.

**Reading.** A fan fitted on the calmer era is too narrow in the more
violent one by construction. `vix_close`, `rv_pct_252d` and `bb_width_pct`
are all features, so the model sees contemporaneous volatility and still
under-disperses: it learned the map from those to future dispersion during
a low-volatility decade and the map did not transfer.

This does not weaken the check 5 result. The baseline suffers the identical
shift, so the comparison between them is unaffected. It does mean the
**absolute** calibration of every head belongs to the training era rather
than to the market.

**Nothing was persisted.** `capitalscan/models/` is empty and `predictions`
holds 0 rows. Roughly 640 boosters were fitted across these runs and all
were discarded; `fit_head` returns fold results and no model by design
(ADR 067).


## 2026-08-25 — three coverage diagnostics, and a correction

The previous entry concluded the coverage miss was *entirely* a regime
shift. **That was too strong.** Measured on `terminal_h5`:

### 1. Coverage inside train (fold-validation years 2015–2021)

| fold | q05 | q25 | q50 | q75 | q95 | n |
|---|---|---|---|---|---|---|
| 2015 | 0.067 | 0.276 | 0.536 | 0.781 | 0.945 | 7,920 |
| 2016 | 0.058 | 0.244 | 0.492 | 0.738 | 0.940 | 8,872 |
| 2017 | 0.033 | 0.181 | 0.386 | 0.656 | 0.939 | 12,643 |
| 2018 | 0.101 | 0.310 | 0.535 | 0.745 | 0.943 | 12,694 |
| 2019 | 0.038 | 0.195 | 0.422 | 0.703 | 0.937 | 12,629 |
| 2020 | 0.146 | 0.333 | 0.514 | 0.694 | 0.881 | 14,400 |
| 2021 | 0.051 | 0.247 | 0.485 | 0.735 | 0.946 | 22,881 |
| **mean** | 0.070 | 0.255 | 0.481 | 0.722 | 0.933 | |

**Mean absolute error 0.018 in-fold against 0.039 on validate.** Roughly
half the miss is present *inside the training era*, with the same outward
signature. There is a real fit-induced under-dispersion floor and the era
doubles it.

Per-fold spread is wide: q05 runs 0.033 (2017) to 0.146 (2020). Coverage is
regime-dependent within train as well.

### 2. Per validate year

| | q05 | q25 | q50 | q75 | q95 | mean abs err |
|---|---|---|---|---|---|---|
| 2022 | 0.119 | 0.381 | 0.598 | 0.788 | 0.949 | 0.047 |
| **2023** | 0.056 | 0.277 | 0.511 | 0.734 | 0.921 | **0.018** |

**2023 is as well calibrated as a normal in-train year.** The failure is
almost entirely 2022. A shock, not a permanent shift.

### 3. Coverage by VIX quartile (validate)

| bucket | VIX | q05 | q25 | q50 | q75 | q95 |
|---|---|---|---|---|---|---|
| Q1 low | 12.1–16.0 | 0.048 | 0.268 | 0.493 | 0.697 | 0.901 |
| Q2 | 16.1–19.8 | 0.109 | 0.366 | 0.588 | 0.794 | 0.948 |
| Q3 | 19.8–25.7 | 0.110 | 0.383 | 0.613 | 0.803 | 0.956 |
| Q4 high | 25.8–36.5 | 0.080 | 0.294 | 0.518 | 0.747 | 0.935 |

Train VIX range is **9.1–82.7**, so validate's 12.1–36.5 is entirely inside
the model's experience. **"Unprecedented volatility" is not the
explanation.** Coverage is best at low VIX and worst in the middle, not
monotone in it.

### Revised reading

Three separate things, not one:

1. **A stable ~0.018 miscalibration intrinsic to the fit**, present in every
   year including 2023. Consistent, therefore correctable.
2. **A 2022-specific excess** roughly doubling it, in a mid-VIX grinding
   drawdown the feature set does not describe.
3. **No out-of-range volatility anywhere.** The earlier +13% standard
   deviation shift is real but is not the model meeting conditions it had
   never seen.

This changes the repair. Calibration fitted on a *normal* period would fix
(1) and leave (2) as honest error. Fitting it on 2022 would overcorrect and
produce bands too wide for a year resembling 2023.

---

## 2026-08-28 — Arm 2 (a flat base counts): no cell survives FDR

`config_hash = 185bba9a239c18f4`, `sma200_slope_min = -0.01` against arm 1's
`0.0`. Everything else identical.

### The result

**Zero cells survive FDR at q ≤ 0.10, on either split** — the same answer
arm 1 gave. `n_eff` barely moves:

| arm | split | cells | avg n_eff | max n_eff | survive FDR |
|---|---|---|---|---|---|
| arm1 `a38d3ca6b58295e8` | train | 256 | 128.1 | 927.0 | **0** |
| arm1 | validate | 256 | 16.6 | 122.0 | **0** |
| arm2 `185bba9a239c18f4` | train | 256 | 126.8 | 917.0 | **0** |
| arm2 | validate | 256 | 16.5 | 123.0 | **0** |

**The arm did what it was supposed to do at the universe level** and it
made no statistical difference:

| | arm1 | arm2 |
|---|---|---|
| `in_trade` at 2026-06-30 | 246 | **253** (+7) |
| `in_watch` at 2026-06-30 | 45 | 48 |
| `in_trade` ticker-quarters, all history | 8,163 | **8,431** (+268, +3.3%) |
| events | 1,384,963 | 1,266,516 |

The event counts are **not** comparable: arm 1's accumulated from weeks of
nightly and poller runs across 1,336 tickers, while arm 2's come only from
its own backtest over 674. Universe membership is the honest comparison and
it moved in the expected direction.

**Reading.** ADR 112 found nothing surviving FDR on the current population;
widening the population by 3.3% does not change that. This is a null result
about the *criterion*, not about statistical power — `n_eff` is essentially
identical, so the extra names contributed events without concentrating them
anywhere.

### Benchmarks: read the job's own verdict, not a derived percentile

`cscan stats benchmarks` printed, for arm 2:

    train    high-breadth subset: 5191 events -- signal arm is AT OR BELOW
                                                 the null's 97.5th percentile
    validate high-breadth subset: 1370 events -- signal arm is ABOVE
                                                 the null's 97.5th percentile

Validate clearing while train does not is the opposite of the usual
direction and is the one interesting number in this arm.

**A derived percentile disagrees, and the job is right.** Averaging
`annualized_ret` over all 800 null replications and asking where the signal
arm falls gives 82.5 (train) and 87.5 (validate) for arm 2 — neither
clearing 97.5:

| | signal ann_ret | null p97.5 | percentile |
|---|---|---|---|
| arm1 train | 0.1111 | 0.1378 | 86.1 |
| arm1 validate | 0.0086 | 0.1020 | 78.4 |
| arm2 train | 0.1095 | 0.1440 | 82.5 |
| arm2 validate | 0.0338 | 0.1056 | 87.5 |

Those figures are over the **whole** population; the job's verdict is over
the **high-breadth subset** it names on the line above. They are answers to
different questions and the table is kept only so nobody re-derives it and
believes they have contradicted the job.

What both agree on: the signal arm beats the null's *mean* on every split
of both arms, and arm 2's validate is the strongest of the four (0.0338
against a null mean of -0.0269, Sharpe 0.127 against -0.214).

**This does not overturn the FDR result.** Zero cells survive at q <= 0.10.
The benchmark is a portfolio-level test over a subset; the cell grid is the
primary statistic and it is null.

### Phase wall clocks

| phase | wall clock | note |
|---|---|---|
| universe (66 quarters) | 17:00 | 29 runs; 7 quarters re-run after an incident |
| `backtest compute` (61 chunks) | 1:49:46 | 108.0s/chunk avg, 1,443,768 rows |
| `backtest finalize` | 3:24 | 1,266,516 rows |
| `backtest harness` | **9:06** | passed; see below |
| `path backfill` | 22:18 | 549,477 events, 6,026,249 path rows |
| `path peak-labels` | 1:01 | 443,496 rows |
| `rho` | 0:46 | |
| `cell_stats` (both splits) | 2:21 | |
| `benchmarks` (both splits) | 26:00 | |

**Two steps were missing from the arm runner of the day
(`scripts/rebuild_arms_2_3.sh`, deleted 2026-08-29 once `scripts/exit_sweep.py`
superseded it; the lesson carried over and that runner has both steps).** `backtest --phase compute` writes `fwd_ret_*d` but never
`fwd_window_days` or `peak_ret_*d` — those are nightly steps, so arm 1 had
them by accident of having been through nightlies and an arm built from
scratch does not. `cell_stats` then selects on `min_fwd_window_for(cfg)`,
selects nothing, and dies in `build_baselines` on `int(years.min())` with
"cannot convert float NaN to integer", naming neither the missing column
nor the missing step. Arm 2 hit exactly this: 722,104 train events, all
with `fwd_ret_5d`, none with `fwd_window_days`.

### The harness got 8x faster, measured

| run | checks | bar rows | ms/bar |
|---|---|---|---|
| arm 1, before | 4,472s | 4,880,717 | 0.916 |
| arm 2, after | **546s** | 2,628,123 | **0.208** |

**4.4x per bar row**, from `scan_candidates` (56.8s → 5.1s on a fixed
29,509-row sample, 11.25x, identical 16,218 events out). Confirmed on a
clean re-run — an earlier run overlapped the edits and could not be
attributed, so it was repeated on stable code before this number was
recorded.

---

## 2026-08-28 — the poller moved to the Pi, and research went quiet during a session

ADR 158, deployed and observed live rather than reasoned about.

### The observation that proves it

At 06:51, with the Pi polling and a full ablation arm running on the
workstation:

| store | `quotes_live` newest |
|---|---|
| **research** | 06:45:42 — frozen |
| **serving** | **06:51:21** — advancing |

Research's live tables stop dead at 06:45:42 and serving keeps moving.
**Research has no live writer during market hours**, which is the whole
change. The workstation ran arm 3 through the same window.

### What 06:45:42 is, and why it is not the Pi

A **second poller started on the workstation at 06:45:37**, 37 seconds
after the Pi's, and opened a `poll` run against research. No scheduled task
— a manually launched chain. Two pollers double-write: the Windows one
writes research *and* pushes to serving, the Pi one writes serving
natively.

The arm-3 gate caught it and refused to start, which is what a gate is for.
Killed at 06:50, its run row closed with the reason. The 06:45:42 rows are
the five seconds it ran.

**This is the failure mode to expect from the migration**, and it is silent
from the frontend: both pollers write serving, so the site looks fine while
two processes fight over the same rows. `CLAUDE.md` now says not to start
`wait_and_poll.ps1`, and it is the first thing to check if live data ever
looks doubled.

### Verified before enabling

Three of these would have failed quietly:

- **`pull_live_records` is idempotent.** Run twice against live data: 3
  runs, 698 reports, 3 sessions, and research's totals unmoved the second
  time (1,656 / 18 / 34).
- **The staleness guard passes on a real one-day lag** — watermark
  2026-08-27 against a last trading day of 2026-08-28. That is the
  legitimate case: nightly syncs after the close, so serving holds the
  previous day during a session.
- **The Pi was holding arm 3's config.** `cscan poll` resolves config, so
  its poller would have written events under `fda16796c6e82ee4` while the
  site reads `serving_config` at `a38d3ca6b58295e8` — and shown nothing.
  Reverted before the timer was enabled.
- The Pi's clock is `America/Los_Angeles`, matching the workstation to the
  second, so `06:45` in the wrapper is 06:45 PT.
- Yahoo is reachable from the Pi: a bare `curl` returns 429, but the real
  `fetch_quotes` path returns live rows (AAPL 318.06, MSFT 507.80 at
  06:36). `yfinance` establishes its own session; the 429 was a red
  herring.

### Pi vs workstation, measured

Same commands, same data, differing only in machine:

| step | workstation | Pi | ratio |
|---|---|---|---|
| `stats rho` | 0:40 | 3:28 | 5.2x |
| `cell_stats` train | 1:03 | 5:02 | 4.8x |
| `cell_stats` validate | 0:19 | 1:59 | 6.3x |
| `universe`, one quarter | ~24s | ~99s | 4.1x |

**~5x slower**, on 4 Cortex-A72 cores against 8 x86, with 1.3 GB free
against 32. That is why compute and the harness stay on the workstation:
they want 8 workers at ~820 MB each, which the Pi cannot give without
swapping to its SD card. The poller is the opposite shape — I/O bound and
rate-limited — so the 5x barely touches it.

---

## 2026-08-28 — Arm 3's universe: +36% trade, watch universe intact

`config_hash = fda16796c6e82ee4`. `required_criteria` names
`crit_rel_return_history` instead of `crit_rel_return` — ADR 014's 757-bar
history gate **without** its sector-median test. Compute is still running;
this records the universe pass, which is what the correction was about.

| | in_trade @ 2026-06-30 | in_watch | in_trade ticker-quarters, all history |
|---|---|---|---|
| arm1 baseline | 246 | 45 | 8,163 |
| arm2 flat base | 253 | 48 | 8,431 |
| **arm3 no median test** | **334** | **46** | **11,891** |

### Both halves of the correction are confirmed

**+88 names, +36%.** `REBUILD_ARMS.md` predicted +35% (184 → 248) for the
variant that dropped `crit_rel_return` *entirely*. Dropping only the
sector-median test gets +36%, so **the median comparison was carrying
essentially all of that filtering** — the history requirement was excluding
almost nobody by itself. That is the measurement the original spec could
not have produced, because it changed both halves at once.

**`in_watch` is 46 against arm1's 45 — intact.** This is why the arm was
respecified (user's correction, 2026-08-28). The original variant would
have taken the watch universe 45 → 36 as all nine `history`-route names
graduated to `in_trade` at once, since nothing would have been left to hold
them. Keeping the 757-bar gate keeps ADR 149's route firing, and the
measured 46 says it still is.

The +1 over arm1 is not noise to explain away: a wider trade universe
changes which names are *excluded* from it, and `watch_reason` returns
`None` for anything already qualifying to trade.

### Why this could not have been a config flag

`config_hash` is `sha256(asdict(Config))`, so adding a config *field* moves
the hash at its default value. Implemented that way first and measured: the
default went `a38d3ca6b58295e8` -> `be4e4702241ce90c`, which orphans a
built and harness-passed generation, leaves `serving_config` pinned to a
hash the code no longer produces, and has nightly writing events the site
cannot see.

Naming a second criterion instead means arm 3 changes the **value** of the
existing `required_criteria` tuple: the hash moves for the arm and for
nobody else. `test_rel_return_median_flag.py` pins that the default is
still `a38d3ca6b58295e8`.

### Run context

**This arm ran on the workstation while the Pi polled a live session** —
the first time that has been possible (ADR 158). Research had no live
writer; the poller's ticks and the arm's 61 compute chunks did not contend.

---

## 2026-08-28 — Arm 3 complete, and the three-arm ablation closes null

`config_hash = fda16796c6e82ee4`. Harness **passed** (10:53, 1,890,488
events), so ADR 059's gate is satisfied and these numbers are readable.

### All three arms: zero cells survive FDR

| arm | in_trade @ 2026-06-30 | avg n_eff | max n_eff | survive FDR | min q |
|---|---|---|---|---|---|
| arm1 baseline | 246 | 128.1 | 927 | **0** | 0.6209 |
| arm2 flat base | 253 | 126.8 | 917 | **0** | 0.6902 |
| arm3 no median | **334** | **143.0** | **1026** | **0** | 0.7140 |

*(train split; validate is the same answer at 16.6 / 16.5 / 18.5 n_eff.)*

**This is not a power problem.** Arm 3 carries the most statistical power
of the three — `n_eff` up 12% on the baseline, max up 11%, from a universe
36% wider at the snapshot and 46% wider across all history — and its best
q-value is **worse** than the baseline's. Every min q is 6-7x the 0.10
threshold; nothing is near surviving.

ADR 112 found nothing on the baseline population. Three different
relaxations of the universe definition do not change that, and the one that
admitted the most names moved it the wrong way.

### The widest universe performed worst out of sample

| arm | validate signal | validate null | signal Sharpe | null Sharpe |
|---|---|---|---|---|
| arm1 | +0.86% | −3.05% | −0.078 | −0.239 |
| arm2 | +3.38% | −2.69% | +0.127 | −0.214 |
| **arm3** | **−1.48%** | −1.98% | **−0.264** | −0.190 |

Arm 3 is the only arm whose validate signal return is negative, and the
only one whose signal Sharpe is **worse than its own null**. Ordering the
arms by universe width gives arm3 > arm2 > arm1; ordering by validate
return gives arm2 > arm1 > arm3.

**Read this as a caution, not a finding.** Three arms is not a sample, the
validate split's `n_eff` is ~18 against train's ~143, and all three
intervals are wide. What it does rule out is the hypothesis that motivated
the ablation — that the universe filters were excluding tradeable names and
suppressing an edge. Removing the sector-median comparison admitted 88 more
names and made out-of-sample results worse, not better.

Train tells the opposite story in all three arms (signal beats null on both
return and Sharpe), which is what an in-sample fit does and is why the
split exists.

### Phase wall clocks

| phase | wall clock | output |
|---|---|---|
| universe (66 quarters) | 25:22 | 78,204 rows |
| `backtest compute` (61 chunks) | 1:53:45 | 1,890,488 rows |
| `backtest finalize` | 5:14 | 1,890,488 rows |
| `backtest harness` | **10:53** | passed |
| `path backfill` | 24:58 | 8,981,053 path rows |
| `path peak-labels` | 2:13 | 710,710 rows |
| `rho` + `cell_stats` x2 | 2:01 | 512 cells |
| `benchmarks` x2 | 31:41 | 818 rows |
| **total** | **~3h36m** | |

**Run entirely while the Pi polled a live session** (ADR 158). The poller
completed 47 ticks through the same window with no contention on research,
which is the first time an arm and a session have overlapped.

### The harness speedup, across all three arms

| arm | events | harness checks |
|---|---|---|
| arm1 (pre-`scan_candidates`) | 1,384,963 | 4,472s |
| arm2 | 1,266,516 | 546s |
| arm3 | **1,890,488** | **654s** |

Arm 3 processes 49% more events than arm 2 for 20% more check time, and
under a sixth of arm 1's despite carrying 36% more events.

### Why the relaxed universe did worse: a cost threshold, not stock quality

Prompted by the obvious objection to the section above — the backtest is
side-symmetric, so if arm 3 simply admitted names that fell, the short side
should have collected it. That objection is correct, and it rules out the
first explanation.

Classifying every arm-3 event by whether its ticker passed the sector-median
test **at that event's own signal date** (validate split):

| | events | gross | net | cost drag | ATR/price |
|---|---|---|---|---|---|
| passed median | 72,690 | **0.00097** | +0.00034 | 0.00063 | 0.0269 |
| failed median | 23,875 | **0.00042** | −0.00021 | 0.00063 | 0.0241 |

**Cost drag is identical to the basis point: 6.3 bp for both.** So costs do
not discriminate. Volatility does not either — the failing names are
slightly *less* volatile. What differs is the **gross** edge, 4.2 bp against
9.7 bp, less than half, before anything is deducted. Mean MFE is smaller
too (0.02284 against 0.02501), so the trades simply travel less far.

Both groups clear zero gross. Only one clears costs:

    passed:  9.7 gross - 6.3 cost = +3.4 bp net
    failed:  4.2 gross - 6.3 cost = -2.1 bp net

**The sector-median filter was selecting for edge-larger-than-fee, not for
company quality.** That reading survives the symmetry objection: the short
side shows the same halved gross edge rather than an inverted one, so it is
not a directional-drift story. Broken out by side on validate, both sides
are worse for the failing group (long −0.00034, short −0.00010) while both
are better for the passing group (long +0.00006, short +0.00062).

**Two things stop this from being a finding.** The passing group's +3.4 bp
still produced zero FDR survivors, so this explains a difference between two
populations that both fail. And with `mean_cofire` near 46 these event
counts overstate independent evidence by roughly 10-20x, which is why no
p-value is quoted here — a significance test on raw counts is the exact
error `n_eff` exists to prevent (invariant 8).

**Method note.** The first cut of this analysis was wrong and is recorded so
the mistake is not repeated: it grouped tickers by whether they *ever*
failed the median across 66 quarters, which made the comparison group
"names that never failed once in sixteen years" — a survivor élite that
would look better regardless. The 485-vs-98 ticker split was the tell. The
table above is point-in-time, joining each event to the universe evaluation
in force at its signal date.

---

## 2026-08-28 — Exit sweep, first arm: a tighter stop is worse

`t4_fix2` = target 4%, **fixed 2% stop** instead of the default ATR k=1.5.
Config `f7b31c5443d30948`. Harness passed (661s, all five checks). It is the
only arm in the grid that changes exactly one knob from the live config, so
it answers "does a tighter stop help" on its own.

| | validate `net_ret` | stopped out | hit target |
|---|---|---|---|
| baseline, 4% + ATR 1.5 | **+0.00040** | 33.0% | 31.7% |
| `t4_fix2`, 4% + fixed 2% | **−0.00030** | **53.9%** | 26.3% |

**It flips a small positive into a small negative**, and the mechanism is
visible in the exit mix rather than inferred: the stop fires on 54% of
trades instead of 33%. That is what the pre-sweep MAE analysis predicted —
44.8% of *timeout* trades dip past −2% while the position is open, so a 2%
stop converts a population of harmless near-breakeven trades into realised
2% losses. The extra winners it protects do not pay for that.

Train agrees in direction: −0.00050 → −0.00076.

### The sweep's original selection metric was wrong, and this arm proved it

The runner was written to select on `q_value` from `cell_stats`. That cannot
work for an exit-policy sweep. `research/cell_stats.py::hit_flags` computes
`p_hit` from `fwd_ret_{horizon}d` — the raw forward return over a fixed
window — which is a property of the market and carries no dependence on
`ExitParams` at all.

The first arm demonstrates it exactly:

    avg(fwd_ret_5d)   baseline -0.00019   t4_fix2 -0.00019   identical
    avg(net_ret)      baseline +0.00040   t4_fix2 -0.00030   moved
    min q (validate)  baseline  0.6772    t4_fix2  0.6772    identical

Eleven arms would have been compared on a number blind to the only variable
being swept, and all eleven would have "tied".

**The responsive metrics are `events.net_ret`, the `exit_reason` mix, and
`benchmarks`** — the last being signal against its own null *under that exit
policy*, which is the rigorous form of this comparison and is worth running
on finalists rather than on all eleven at ~32 min each. `cell_stats` is
still computed per arm at ~2 min because `n_eff` and `rho` are worth having,
but it is not the selection metric.

**Nothing about the FDR result changes.** Zero cells survive in every arm,
for the same reason: `cell_stats` is measuring the same forward returns each
time. The exit sweep is a different question — how much of a fixed market
move the policy captures — and it has to be read off returns.

### 2026-08-28 — The target axis: raising it above 4% helps, and the splits disagree on where it peaks

Three of the four ATR-stop arms are in. The stop is unchanged across them, so
this is the target axis alone.

| target (ATR k=1.5) | validate net | validate gross | hit target | timeout | hold |
|---|---|---|---|---|---|
| **4% — the live config** | +4.0 bp | 10.3 | 31.7% | 33.1% | 3.35 |
| 5% | +4.4 bp | 10.7 | 23.1% | 39.8% | 3.58 |
| 7% | **+7.0 bp** | **13.3** | 12.4% | 47.5% | 3.81 |

**On validate the curve rises monotonically and 7% is 75% better than the
live config.** It is a *gross* improvement, 10.3 to 13.3, so the policy is
capturing more of the move rather than merely paying less cost. The stop-out
rate barely moves (33.0 / 33.5 / 33.9), which is the control working: the ATR
stop is doing the same job in all three, and only the target changed.

That is the mechanism the pre-sweep path analysis predicted. **74.6% of
trades that exit at 4% go on to touch 5%**, and the 4% target was banking a
certain small win instead of them.

**Train does not agree on the peak, and train is the selection split:**

    4%   -5.0 bp
    5%   -4.1 bp   <- best
    7%   -4.3 bp

5% and 7% are 0.2 bp apart on train, which is noise, and both beat 4%. So the
claim the data supports is narrower than the validate column suggests:
**raising the target above 4% helps on both splits; where it peaks is not
resolved.** Taking 7% because validate prefers it is the exact cherry-pick
the split exists to prevent.

`t6_atr15` fills the gap at 6% and is queued. If the train curve really is
flat from 5% to 7%, the choice has to be made on a reason rather than on a
ranking — a longer hold is more exposure per trade, and 47.5% of trades
reaching the 5-day timeout at 7% means the policy increasingly depends on
`max_hold_days` rather than on the target itself.

### 2026-08-28 — Six arms: the stop dominates, and adaptiveness is worth more than width

Ranked on `train`, which is the selection split:

| arm | train | validate | stopped out |
|---|---|---|---|
| 5% + ATR k=1.5 | **−4.1** | +4.4 | 33.5% |
| 7% + ATR k=1.5 | −4.3 | **+7.0** | 33.9% |
| 4% + ATR k=1.5 *(live)* | −5.0 | +4.0 | 33.0% |
| 6% + fixed 3% | −6.2 | +0.9 | 41.8% |
| 5% + fixed 2% | −6.8 | −2.6 | 55.2% |
| 4% + fixed 2% | −7.6 | −3.0 | 53.9% |

**Every ATR arm beats every fixed-stop arm, on both splits.** Perfect
separation with no overlap, and the ordering tracks the stop-out rate
exactly: 33% for ATR, 42% for fixed 3%, 54% for fixed 2%. At 3-4 bp this is
the largest effect in the grid.

**What the live stop actually is.** `stop_mode="atr"`, `stop_atr_k=1.5` —
adaptive, not a fixed percentage. Measured across validate events:

    median 3.60%   mean 4.09%   p10 2.35%   p90 6.34%

**So the fixed 3% arm sits close to the ATR median and still loses to it**
(−6.2 against −4.1). That is the sharper finding: it is not merely that the
ATR stop is wider on average, it is that **the adaptiveness itself pays.** A
flat 3% is too tight on a volatile name and too loose on a calm one, while
1.5 x ATR widens exactly where the noise is.

**Raising the target replicates across stop regimes.** 5% beats 4% under ATR
(−4.1 against −5.0) *and* under fixed 2% (−6.8 against −7.6). An effect that
appears independently in two different stop regimes is much harder to
dismiss as noise than a single comparison, which is all the earlier entry
had.

**Implied next test, and it is small.** `stop_atr_k` carries
`# swept 1.0-2.5 (ADR 008)` in `core/config.py` and that sweep has never
run. If "looser is better" holds, **k=2.0 keeps the adaptiveness and just
widens it** — three arms at targets 5/6/7, not another eleven.

### 2026-08-29 — The target effect replicates across stop regimes

The fixed-2% row finished, and it has the same shape as the ATR row at a
different level:

| target | ATR k=1.5 train / validate | fixed 2% train / validate |
|---|---|---|
| 4% | −5.0 / +4.0 | −7.6 / −3.0 |
| 5% | **−4.1** / +4.4 | **−6.8** / −2.6 |
| 7% | −4.3 / **+7.0** | **−6.8** / **−0.2** |

In both regimes: **4% is the worst target on train, 5% and 7% tie ahead of
it, and validate rises monotonically 4 → 5 → 7.** The two stop settings
produce very different populations — 33% stopped out against 55% — so an
effect that survives both is not an artifact of one exit path.

**The level is set by the stop, the slope by the target.** Every fixed-2% arm
is negative at every target; every ATR arm is positive. Raising the target
lifts a row by roughly 3 bp on validate; changing the stop moves between rows
by 7 bp.

**What is still unresolved is where the target peaks.** Train puts 5% and 7%
within 0.2 bp of each other in both rows, which is noise. Validate prefers 7%
in both rows, but validate is not the selection split and preferring it there
is the cherry-pick the split exists to prevent. `t6_atr15` and `t6_fix2` fill
the 6% column and are the last evidence that can settle it.

### 2026-08-29 — The complete ATR target curve: 4% is too tight, and above that it is flat

| target (ATR k=1.5) | train | validate | gross | hit target | timeout | hold |
|---|---|---|---|---|---|---|
| **4% — the live config** | **−5.0** | +4.0 | 10.3 | 31.7% | 33.1% | 3.35 |
| **5%** | **−4.1** | +4.4 | 10.7 | 23.1% | 39.8% | 3.58 |
| 6% | −4.2 | +6.1 | 12.4 | 17.0% | 44.3% | 3.72 |
| 7% | −4.3 | +7.0 | 13.3 | 12.4% | 47.5% | 3.81 |

**Train shows a step, not a slope.** Moving off 4% is worth 0.9 bp; after
that 5%, 6% and 7% sit within **0.2 bp** of each other, which is noise. The
supported claim is *"4% is too tight"*, not *"higher is better"*. Validate
does rise monotonically to +7.0, and that is precisely the reading the split
exists to stop us acting on.

**Selection, on train as pre-committed: 5%.** It wins the train column, and
validate independently agrees it beats the incumbent (+4.4 against +4.0).
Gross rises with it (10.7 against 10.3), so it is capture rather than cost.

**A mechanism argument points the same way.** At 7% only 12.4% of trades
reach the target while **47.5% exit on the 5-day timeout** — the policy has
quietly become "hold five days and take what is there", which is
`max_hold_days` doing the work rather than `target_pct`. That is a different
parameter than the one swept, and it is not evidence for a 7% target.

**What this does not say.** Nothing here has passed a significance test; the
whole grid lives inside a few basis points; and `cell_stats` FDR cannot speak
to exit policy at all (see the entry above). The claim is a ranking on one
metric, not a demonstration of edge.

### 2026-08-29 — Train and validate disagree the same way in all three rows

With the fixed-3% row finished, the target axis can be read in all three stop
regimes at once:

| stop | train, 5 → 6 → 7% | validate, 5 → 6 → 7% |
|---|---|---|
| ATR k=1.5 | −4.1 / −4.2 / −4.3 | +4.4 / +6.1 / +7.0 |
| fixed 2% | −6.8 / — / −6.8 | −2.6 / — / −0.2 |
| fixed 3% | −6.2 / −6.2 / −6.3 | −1.2 / +0.9 / +1.8 |

**Train is flat above 5% in every row. Validate rises in every row.** Three
independent stop regimes, producing populations that stop out at 33%, 42% and
55%, and the two splits disagree the same way in all of them.

**That consistency is the point.** Random noise does not disagree in the same
direction three times. Either the validate period genuinely rewards letting
winners run, or something systematic distinguishes the splits — a regime
difference, or an interaction with `max_hold_days` that shows up in one era
and not the other.

**This sweep cannot resolve it**, and it should not be resolved by preferring
the split that gives the nicer answer. Two things would:

- **Split validate by era** and see whether the rise is concentrated in one
  period. `events.era` already exists and `cell_stats` is computed per era, so
  this costs a query rather than a rebuild.
- **Sweep `max_hold_days`.** At a 7% target 47.5% of trades exit on the 5-day
  timeout, so the target and the holding window are entangled; the rise on
  validate may belong to the window rather than the target.

Selection is unchanged and stays on train: **5% target, ATR stop unchanged.**
The train column cannot separate 5/6/7, and 5% is both its nominal winner and
the smallest change from the live configuration.

### 2026-08-29 — The flat train curve was an averaging artifact, and 2020-2021 is a hole

`events.era` splits the target curve by period, and the picture changes
completely. Validate net return, basis points, ATR stop throughout:

| period | 4% | 5% | 6% | 7% | shape |
|---|---|---|---|---|---|
| 2010-2014 (train) | +3.3 | +5.8 | +6.3 | **+6.9** | rises |
| 2015-2019 (train) | −0.4 | 0.0 | +0.6 | **+0.7** | rises |
| **2020-2021 (train)** | **−17.7** | −17.2 | −18.9 | **−19.6** | **falls** |
| 2022-2023 (validate) | +4.0 | +4.4 | +6.1 | **+7.0** | rises |

**Raising the target helps in three periods out of four.** The train
aggregate looked flat only because it averages three rising periods against
2020-2021, where the ordering inverts. The flatness was a property of the
average, not of the strategy, and the earlier entry reporting it as "train is
flat above 5%" should be read with this.

**The train/validate disagreement was never a disagreement.** Validate is
entirely 2022-2023 (193,772 events); train spans 2010-2014, 2015-2019 and
2020-2021. Validate behaves like the two older eras. **2020-2021 is the
outlier**, not the held-out split.

**2020-2021 is a −17.7 bp hole and that is the larger finding here.** No
other period is positive by even half that magnitude. Whatever the exit
policy, this strategy lost heavily through the COVID crash and the recovery
that followed, and a sweep of exit parameters cannot fix a period where every
arm loses 17 to 20 basis points. That deserves its own investigation.

**Selection is unchanged: 5% target, ATR stop.** Not because the train
average said so — that average is now known to be a blend — but because it is
the conservative common choice: it improves on 4% in all four periods, it is
the smallest change from the live configuration, and choosing 7% would be
selecting the value that is best in the three periods that already work and
worst in the one that does not.

**What this opens.** The era breakdown was one query against data that already
existed, and it changed the reading of a 24-hour sweep. Any future parameter
result should be checked per era before it is believed in aggregate.

---

## 2026-08-29 — Exit sweep complete: 11 arms, and the answer is the target, not the stop

Eleven full backtests over the same universe, the same signals and the same
dates. Only `ExitParams` changed, so every difference is the exit policy.
Ranked on `train`, the selection split:

| arm | train | validate | stopped out |
|---|---|---|---|
| **5% + ATR k=1.5** | **−4.1** | +4.4 | 33.5% |
| 6% + ATR | −4.2 | +6.1 | 33.8% |
| 7% + ATR | −4.3 | +7.0 | 33.9% |
| 4% + ATR — **the live config** | −5.0 | +4.0 | 33.0% |
| 5% + fixed 3% | −6.2 | −1.2 | 41.3% |
| 6% + fixed 3% | −6.2 | +0.9 | 41.8% |
| 7% + fixed 3% | −6.3 | +1.8 | 42.1% |
| 5% + fixed 2% | −6.8 | −2.6 | 55.2% |
| 6% + fixed 2% | −6.8 | −0.9 | 55.9% |
| 7% + fixed 2% | −6.8 | −0.2 | 56.4% |
| 4% + fixed 2% | −7.6 | −3.0 | 53.9% |

**The grid separates into three tiers by stop, with no overlap at all.** Every
ATR arm (−4.1 to −5.0) beats every fixed-3% arm (−6.2 to −6.3), which beats
every fixed-2% arm (−6.8 to −7.6). The ordering tracks the stop-out rate
exactly: 33%, 42%, 55%. **The stop is worth 2-3 bp; the target is worth
about 1 bp.**

### The decision

**Change `target_pct` from 0.04 to 0.05. Leave the stop alone.**

- 5% + ATR wins the train column outright.
- Validate independently agrees it beats the incumbent (+4.4 against +4.0).
- It improves on 4% in **all four eras** (see the era entry above), which 6%
  and 7% do not.
- It is the smallest change from the live configuration.

**Not 7%, despite validate liking it most.** Validate is not the selection
split, and 7% is best precisely in the periods that already work and worst in
2020-2021, the one that does not. At a 7% target 47.5% of trades exit on the
5-day timeout rather than the target, so `max_hold_days` would be doing the
work — a parameter this sweep never varied.

### What the sweep cannot say

- **No significance test has been passed.** The whole grid lives inside 11
  basis points, and `cell_stats` FDR is blind to exit policy by construction
  (`hit_flags` reads `fwd_ret_5d`, a fixed-window market fact).
- **Eleven arms is eleven comparisons.** Selecting on train and confirming
  once on validate is the protection used here; it is not a p-value.
- **`stop_atr_k` was never swept.** It carries `# swept 1.0-2.5 (ADR 008)` in
  `core/config.py` and never has been. Given that looser stops won every
  comparison here, **k=2.0 is the obvious next test** — three arms, not
  eleven.

### The finding nobody asked for

**2020-2021 loses ~18 bp per trade under every one of the eleven arms.** No
exit policy in this grid comes close to fixing it, and it is five times larger
than any effect the sweep set out to measure. That belongs in its own
investigation, and it matters more than the target.

---

## Exit sweep — reference tables (2026-08-29)

One place to find the numbers, since the discussion above is spread over
several entries. Everything is mean net return per event in **basis points**
(1 bp = 0.01%). Live report: the artifact published 2026-08-29.

### The grid, ranked on train

`train` is the selection split. `validate` is held out and shown, not chosen
on.

| arm | target | stop | train | validate | stopped out |
|---|---|---|---|---|---|
| **t5_atr15 — SELECTED** | 5% | ATR k=1.5 | **−4.1** | +4.4 | 33.5% |
| t6_atr15 | 6% | ATR k=1.5 | −4.2 | +6.1 | 33.8% |
| t7_atr15 | 7% | ATR k=1.5 | −4.3 | +7.0 | 33.9% |
| t4_atr15 — **live config** | 4% | ATR k=1.5 | −5.0 | +4.0 | 33.0% |
| t5_fix3 | 5% | fixed 3% | −6.2 | −1.2 | 41.3% |
| t6_fix3 | 6% | fixed 3% | −6.2 | +0.9 | 41.8% |
| t7_fix3 | 7% | fixed 3% | −6.3 | +1.8 | 42.1% |
| t5_fix2 | 5% | fixed 2% | −6.8 | −2.6 | 55.2% |
| t6_fix2 | 6% | fixed 2% | −6.8 | −0.9 | 55.9% |
| t7_fix2 | 7% | fixed 2% | −6.8 | −0.2 | 56.4% |
| t4_fix2 | 4% | fixed 2% | −7.6 | −3.0 | 53.9% |

Three tiers by stop, **no overlap**: ATR (−4.1 to −5.0), fixed 3% (−6.2 to
−6.3), fixed 2% (−6.8 to −7.6), ordered exactly by stop-out rate.
`t4_fix3` was dropped from the grid and never run.

### The target curve by era, ATR stop

The table that changed the reading. Net return, basis points:

| period | 4% | 5% | 6% | 7% | shape |
|---|---|---|---|---|---|
| 2010-2014 (train) | +3.3 | +5.8 | +6.3 | +6.9 | rises |
| 2015-2019 (train) | −0.4 | 0.0 | +0.6 | +0.7 | rises |
| **2020-2021 (train)** | **−17.7** | −17.2 | −18.9 | −19.6 | **falls** |
| 2022-2023 (validate) | +4.0 | +4.4 | +6.1 | +7.0 | rises |

### What is NOT true, stated plainly

- **The selected arm still loses money on train.** −4.1 bp is the *least
  negative* of eleven; every arm is negative on that split. The sweep
  improved a losing configuration, it did not produce a winning one.
- **Zero cells survive FDR, in every arm.** 0 of 256, min q ≈ 0.64 on train
  and 0.6772 on validate, against a 0.10 threshold — and **identical across
  arms**, because `cell_stats` derives `p_hit` from `fwd_ret_5d`, a
  fixed-window market fact with no dependence on exit policy. The exit sweep
  and the FDR question are measuring different things; neither answers the
  other.
- **Nothing here passed a significance test.** The whole grid lives inside 11
  basis points and the ranking is a ranking, not evidence of edge.
- **The stop was never widened.** `stop_atr_k` stayed at 1.5 throughout; it
  carries `# swept 1.0-2.5 (ADR 008)` in `core/config.py` and still has never
  been swept. Looser stops won every comparison here, so **k=2.0 is the
  obvious next test.**
- **2020-2021 loses ~18 bp per trade under all eleven arms.** Larger than
  anything the sweep set out to measure, and untouched by any exit setting.

### The stop-width ladder (second sweep, added below)

The grid above holds `stop_atr_k` at 1.5 in every arm. A second sweep varied
it, and it is the dominant parameter — **9 bp from tightest to none against
about 1 bp for the target**. All at a 5% target:

| stop | mean stop | train | validate | stopped | worst trade |
|---|---|---|---|---|---|
| none (control) | — | **+2.2** | +11.0 | 0.0% | −50.34% |
| **ATR k=2.0 — SHIPPED** | 5.46% | **−2.8** | +7.5 | 21.4% | −39.55% |
| ATR k=1.5 (was live) | 4.09% | −4.1 | +4.4 | 33.5% | −39.55% |
| fixed 3% | 3.00% | −6.2 | −1.2 | 41.3% | — |
| fixed 2% | 2.00% | −6.8 | −2.6 | 55.2% | — |

### The decision, as applied 2026-08-29

`ExitParams.target_pct` 0.04 → **0.05** and `stop_atr_k` 1.5 → **2.0**.
`stop_mode` and `max_hold_days` unchanged. New hash **`0523841076f47293`**,
which the sweep had already built as `t5_atr20`, so no rebuild was needed —
config edit, `cscan db sync-config`, and a full `cscan sync`.

Not the stopless control, despite it winning on mean in every era: it costs
11 points of worst case and leaves 72.6% of trades exiting on the five-day
timeout, making `max_hold_days` the real policy. That parameter is swept
separately (third sweep, `h3` / `h10`).

**The live report artifact was retired 2026-08-29** once every number it
carried was recorded here. `scripts/sweep_report.py` regenerates it from the
database if it is ever wanted again.

---

## 2026-08-29 — Second sweep: the stop width matters more than the target

The first sweep never varied `stop_atr_k`; it sat at 1.5 in all eleven arms.
That default is a 4.09% mean stop. k=2.0 is 5.46%.

| | k=1.5 train | k=2.0 train | k=1.5 val | k=2.0 val |
|---|---|---|---|---|
| 5% target | −4.1 | **−2.8** | +4.4 | **+7.5** |
| 7% target | −4.3 | **−3.0** | +7.0 | **+10.2** |

**+1.3 bp on train at both targets — identical to a tenth of a basis
point** — and +3.1 / +3.2 on validate. Stop-out rate falls from ~33.5% to
~21.4% in both. An effect that reproduces to that precision across two
targets is the most solid result either sweep has produced.

**It is larger than the target effect.** Against the live configuration
(4% + k=1.5, train −5.0):

    target 4% -> 5%      +0.9 bp
    stop k=1.5 -> 2.0    +1.3 bp
    both                 +2.2 bp   (train −5.0 -> −2.8)

**The mechanism is avoided losses, not extra winners.** Target hits are flat
(23.1% against 23.5%); stop-outs fall twelve points and become timeouts. The
wider stop is not catching more upside, it is **not killing trades that would
have recovered** — which is exactly what the pre-sweep MAE analysis predicted
and what the first sweep's fixed-2% disaster showed from the other side.

**Yesterday's selection is superseded.** 5% + k=1.5 was chosen because `k`
had never been varied. Now that it has, **5% + k=2.0 dominates it on both
splits**, and 7% + k=2.0 is better still on validate while marginally worse
on train.

**`t5_nostop` is the open question.** Every comparison in both sweeps has
said looser is better, monotonically. If removing the stop entirely beats
k=2.0, the finding is not "widen the stop" but "the stop is costing money",
which is a materially different claim and would change what a return model
should be built on top of.

---

## 2026-08-29 — The control arm wins: the stop is costing money

`t5_nostop` (`stop_mode="none"`, the control `core/exits.py:45` names as one
per ADR 008) completed last. All five stop settings at a 5% target:

| stop | train | validate | stopped out | hit target | timed out |
|---|---|---|---|---|---|
| **none** | **+2.2** | **+11.0** | 0.0% | 23.7% | 72.6% |
| ATR k=2.0 | −2.8 | +7.5 | 21.4% | 23.5% | 51.5% |
| ATR k=1.5 — **live** | −4.1 | +4.4 | 33.5% | 23.1% | 39.8% |
| fixed 3% | −6.2 | −1.2 | 41.3% | 21.0% | 34.3% |
| fixed 2% | −6.8 | −2.6 | 55.2% | 19.2% | 22.3% |

**Monotonic across all five settings, on both splits, with no turnover.**
Every loosening helps, and **no stop is the only configuration in fourteen
arms that is positive on train.**

**The mechanism is not ambiguous.** Target hits move only 19.2% → 23.7%
across the entire range while stop-outs go 55% → 0% and become timeouts. The
stop was never protecting winners from giving back gains — it was converting
trades that would have recovered into realised losses. That is the same
mechanism the pre-sweep MAE analysis predicted: 44.8% of *timeout* trades dip
below −2% while open, so any stop inside that band harvests noise.

**Scale: the stop is worth ~9 bp from tightest to none. The target was worth
~1 bp.** It is the dominant exit parameter by an order of magnitude, and it
had never been varied before 2026-08-29.

### This should not be shipped as "remove the stop"

The result is clean but the conclusion is uncomfortable, and three things
argue against acting on it directly:

- **72.6% of trades now exit on the 5-day timeout.** With no stop the policy
  is barely an exit policy: it is "hold five days, take 5% if you get it".
  `max_hold_days` is doing the work, and it has never been swept. The honest
  next test is `max_hold_days` at 3 / 5 / 10, not shipping a stopless config.
- **No stop means unbounded per-trade loss, and the tail was measured after
  the fact.** Validate, `net_ret`:

  | stop | mean | p1 | p0.1 | worst | sd |
  |---|---|---|---|---|---|
  | k=1.5 | +4.4 bp | −9.11% | −15.33% | **−39.55%** | 4.01% |
  | k=2.0 | +7.5 bp | −10.35% | −18.81% | **−39.55%** | 4.20% |
  | none | +11.0 bp | −12.61% | **−22.62%** | **−50.34%** | 4.40% |

  Going stopless buys 6.6 bp of mean and costs 11 points of worst case. **k=2.0's
  worst trade is identical to k=1.5's** — the same trade gapped through both
  stops, so widening 1.5 → 2.0 gains 3.1 bp of mean at no cost in the extreme
  tail. That is a materially better trade than removing the stop.
- **2020-2021 still loses ~18 bp under every arm** and is the period where a
  stop would matter most. The era breakdown for the no-stop arm has not been
  run.

**Recommended, and deliberately conservative: 5% target + ATR k=2.0.** It
captures most of the available gain (train −5.0 → −2.8 from live), keeps a
real stop, and does not rest on a limit case whose tail behaviour is
unmeasured.

### 2026-08-29 — The no-stop arm by era: it wins everywhere, including the crash

The open question after the second sweep was whether the stopless arm's win
was concentrated in the calm periods, with 2020-2021 — where every arm loses
~18 bp — being where a stop finally earns its keep. It is not.

| period | k=1.5 | k=2.0 | no stop |
|---|---|---|---|
| 2010-2014 (train) | +5.8 | +7.3 | **+14.0** |
| 2015-2019 (train) | 0.0 | +2.2 | **+8.7** |
| **2020-2021 (train)** | −17.2 | −17.3 | **−15.6** |
| 2022-2023 (validate) | +4.4 | +7.5 | **+11.0** |

**No stop is best in all four periods, including the crash era**, where it is
*less bad* rather than worse. The monotonic ordering holds inside every era,
not only in aggregate.

**This removes the main argument for keeping a stop.** The case made when the
result first landed was that 2020-2021 is where a stop should matter and its
era split had not been run. It has now, and the stop does not help there
either.

**What still argues against shipping stopless**, and it is now the whole
case:

- **Tail.** Worst trade −50.34% against −39.55%; p0.1 −22.62% against
  −18.81%. The sweep optimised means.
- **72.6% of exits become the 5-day timeout**, so the policy becomes
  `max_hold_days` rather than an exit rule. That parameter has never been
  swept, and until it is, "the stop is costing money" and "five days is the
  wrong window" are not separable.

The shipped config stays 5% + k=2.0. The `max_hold_days` sweep is what
decides whether stopless is genuinely right or an artifact of an untested
holding window.

**Recorded as ADR 161** (2026-09-01), because the shipped exit policy is a
decision and this was only ever a results entry. The ADR carries the tail
table, the reason k=2.0 is where the trade is free, and the two arms
deliberately not run.

### 2026-08-29 — The cluster-head filter discards 74% of fires, and the discarded ones do better

`cell_stats` filters `is_cluster_head`, keeping only the first fire of a
cluster. Measured on the shipped config:

| split | all fires | kept | discarded | % dropped |
|---|---|---|---|---|
| train | 791,524 | 205,184 | 586,340 | **74.1%** |
| validate | 193,628 | 49,912 | 143,716 | **74.2%** |

And the discarded ones are the better trades:

| split | first fire (counted) | repeat fires (dropped) | gap |
|---|---|---|---|
| train | **−7.9 bp** | **−1.0 bp** | 6.9 |
| validate | **+0.8 bp** | **+9.7 bp** | 8.9 |

**Not a different kind of trade.** The exit mix is nearly identical — stop
21.7% against 22.6%, target 16.5% against 15.5% — so this is the same
behaviour producing better returns, not a population that exits differently.

**The mechanism is the one the original design intended.** A repeat fire
means the signal persisted or deepened while a position was already open: a
second lower-band touch after a further drop is a better entry price for the
same setup. Averaging down is working, and the filter throws it away.

**The gap is larger than anything the exit sweep found.** The whole
target × stop grid spans 11 bp; this is 7-9 bp from a filter nobody was
treating as a parameter. Every number in both sweeps is measured on the
*worse* quarter of fires.

**ADR 151's statistical objection still stands, and the two are not in
conflict.** Dropping the filter takes train `n` from 78k to 311k and narrows
every interval by roughly 2x, while the added observations are serially
dependent by construction — the direction that manufactures significance.
But that is an argument about `cell_stats`, not about returns.

**The resolution is that they are different uses of the same table:**

- **Backtest returns should count every fire.** They are real trades with
  real money attached, and excluding three quarters of them understates the
  strategy by 7-9 bp.
- **`cell_stats` should keep the filter** until a serial `n_eff` exists,
  matching what `rho` already does cross-sectionally (ADR 098).

**What is not yet known** is whether the repeat fires are *independently*
profitable or whether they only look good because the first fire of a losing
cluster is the one that gets counted. Splitting by position within cluster
(2nd, 3rd, 4th fire) would separate those, and is one query.

### 2026-08-29 — Cluster size separates trades by 300 bp, and it is not the exit

Following the cluster-head finding above, two further breakdowns. The first
**corrects** the reading in that entry.

**By position within the cluster** (train / validate, bp):

    1st   -5.5 / +6.4      3rd   -7.0 / -0.4
    2nd  -10.1 / +7.5      4th   -4.7 / +2.9      5th+  +2.6 / +11.6

The 2nd fire is the *worst* on train, not the best. So the "each successive
entry gets a better price, averaging down is working" reading in the previous
entry is wrong — positions 2-4 are no better than the first, and the whole
advantage sits in the 5th-or-later bucket.

**By cluster size**, which is what actually separates them:

| cluster size | train | validate |
|---|---|---|
| 1 (singleton) | **+170.9** | **+240.6** |
| 2-4 | **+164.8** | +212.3 |
| 5-9 | +38.0 | +50.0 |
| **10+** | **−119.3** | **−133.6** |

**Monotonic on both splits, and the spread is ~300 bp** — roughly *thirty
times* the 11 bp the entire target × stop grid spans.

**Read it the right way round.** Inside a long cluster the late fires look
good relative to the early ones, which is what produced the misreading above.
But the cluster as a whole is a disaster. A signal that fires ten or more
times is a stock in sustained decline being caught repeatedly on the way
down.

**Not a confound.** Side, era and drawdown bucket are flat across the four
buckets (53-62% short, 30-33% in the 2020s era, 72-76% in the 0-10 dd
bucket). The effect is cluster size itself.

**What this implies is bigger than the exit sweep.** Two nights of backtests
moved returns by 11 bp by changing when to sell. Cluster size separates the
same trades by 300 bp and is not a parameter at all — it is a property of the
signal, knowable at entry only in part (the *first* fire cannot know how long
its cluster will run, though the 2nd through 5th increasingly can).

**The 300 bp is partly hindsight, and that caps how usable it is.**
Cluster *size* is known only after the cluster ends. What a live decision has
is cluster *position*, and position alone does not reproduce the effect —
it runs the other way and is nearly flat:

| | by position (knowable at fire time) | by size (known only after) |
|---|---|---|
| first / singleton | −5.5 / +6.4 | **+170.9 / +240.6** |
| last / 10+ | +2.6 / +30.1 | **−119.3 / −133.6** |

At fire time you know you are the third fire; you do not know whether the
cluster stops at three (good) or runs to fifteen (bad), and those are
indistinguishable as they happen. So the separation is real as a description
of what happened and **is not directly tradeable**.

**This is a model feature, not a rule.** "Skip fires after the 9th" is
tempting, would be fitted to this sample, and the position table above shows
it would not even work — late fires are the *better* ones by position. What
belongs in the Phase 6 feature set is cluster position, running cluster
length, and time since the cluster's first fire: all knowable at decision
time, and the model can learn whatever relationship exists between them and
eventual cluster length rather than being handed a rule derived from
hindsight. `events.cluster_id` already exists, so these are window functions
rather than a rebuild.

### 2026-08-30 — Shortening the holding window is worse, on both splits

`max_hold_days` 5 → 3, everything else at the shipped config:

| | train | validate | stopped | hit target | timed out | mean hold |
|---|---|---|---|---|---|---|
| **hold 3** | −3.9 | +1.3 | 13.4% | 16.1% | **68.4%** | 2.67 |
| **hold 5 — shipped** | **−2.8** | **+7.5** | 21.4% | 23.5% | 51.5% | 3.95 |

**The first parameter change in three sweeps to fail cleanly on both splits.**

**Mechanism: a third of the winners never arrive.** Target hits fall from
23.5% to 16.1% while timeouts rise to 68.4%. Trades that would have reached
the target on day four or five are closed at whatever price is showing
instead.

**This corrects a worry from the second sweep.** The argument against the
stopless arm was partly that 72.6% of its exits were timeouts, making
`max_hold_days` the real policy. That framing treated a high timeout rate as
inherently suspect. It is not — hold 3 has 68.4% timeouts and is *worse*, so
the rate is a symptom of where the other exits sit, not a defect in itself.
The stopless arm's timeout rate is not, on its own, a reason to reject it.

`h10` decides whether 5 is a peak or whether the same pattern as the target
and the stop holds: every exit in this strategy cutting trades short.

### 2026-08-30 — The holding window: train peaks at 5, validate at 10, and the era split says why

`max_hold_days` 3 / 5 / 10, everything else at the shipped config:

| | train | validate | stopped | hit target | timed out | mean hold |
|---|---|---|---|---|---|---|
| hold 3 | −3.9 | +1.3 | 13.4% | 16.1% | 68.4% | 2.67 |
| **hold 5 — shipped** | **−2.8** | +7.5 | 21.4% | 23.5% | 51.5% | 3.95 |
| hold 10 | −3.0 | **+17.7** | 33.7% | **34.5%** | 23.9% | 5.90 |

**+17.7 bp is the largest number in seventeen arms**, and it is on the split
we do not select from. Train puts 5 and 10 within 0.2 bp — noise — so the
shipped config stands.

**By era, and this is the explanation rather than a shrug:**

| era | hold 3 | hold 5 | hold 10 |
|---|---|---|---|
| 2010-2014 | +5.7 | **+7.3** | +4.8 |
| 2015-2019 | +0.3 | +2.2 | **+2.6** |
| **2020-2023** | −9.1 | −6.6 | **−1.9** |

**The best window moves with the regime**: 5 days in the 2010s, 10 in the
2020s. Train is 71% pre-2020 so it picks 5; validate is entirely 2022-2023 so
it picks 10. Neither split is wrong and neither is noise — they are measuring
different market regimes, and this is the third time tonight the two have
disagreed in exactly this way.

**Longer holds help most where the strategy bleeds.** 2020-2023 improves from
−9.1 to −1.9, recovering 7.2 bp of the era that costs the most in every other
result tonight.

**What this changes.** The exit sweeps have been treating one number as
correct for sixteen years of data. The era tables say the right target, the
right stop width and now the right holding window all drift with the regime.
A single static exit policy is leaving money in every era except the one it
happens to fit — which is a stronger argument for the Phase 6 model than any
individual parameter result, because a model can condition on regime and a
constant cannot.

**Not shipped**: `max_hold_days` stays 5. Changing it on validate's
preference is the cherry-pick the split exists to prevent, and the honest
version of "10 is better now" is a regime-conditional policy, not a new
constant.

---

## 2026-08-31 — Storage reclamation: 12 sweep arms archived and deleted

The research database was 48 GB, `capitalscan-data` 55.6 GB. `events` and
`path` held 44 GB across 23 `config_hash` generations. See ADR 159 for the
decision and the rule.

**Done in one no-writer window** (Sunday, market closed, poller idle, no
nightly, `pg_stat_activity` clean):

| action | detail |
|---|---|
| dropped backup tables | `events_pre_adr145`, `universe_pre_adr145`, `universe_pre_adr_fix`, `run_ids_pre_adr145` |
| dropped unused indexes | `events_feed_latest`, `events_feed_watch`, `events_cluster` (`idx_scan = 0`; recreatable from their migrations) |
| archived 12 sweep arms | `reports/archive/sweep_arms_2026-08-31/` — `events` 16,546,848 rows, `path` 78,679,504, `cell_stats` 6,144, `rho_era` 48; 2.7 GB gzip, `gzip -t` clean, line counts match pre-delete `count(*)` |
| deleted 12 sweep arms | `events` (cascaded `path`), `cell_stats`, `rho_era`; `runs` rows kept |
| `VACUUM (FULL, ANALYZE)` | `events`, `path`, `indicators` — twice, once after the drops and once after the deletes |

**Result: database 48 GB -> 19 GB, volume 55.6 GB -> 24.2 GB.** `events`
7.9 GB, `path` 7.1 GB. Bloat recovered by the first VACUUM was ~7 GB on its
own.

**Deleted hashes** (all exit / holding-window sweep grid arms, 2026-08-28
to 08-30):

    753813ea1b7bb09f  a56d05a752a217ee  f2a56c9e8aa5c810  fcc6df7649798127
    6e7b11fc1c6ee599  0fdd15e962436b72  f7b31c5443d30948  0bdf21eba0ff2e34
    8dcdc265a0509005  ccfde27281981436  49fc87114751f32a  c74e355184fea7bb

The reference tables in the 2026-08-29 and 2026-08-30 entries above still
cite these. The numbers stand; the event populations behind them are now in
the archive, not in Postgres. Reload with `\copy ... FROM` in FK order to
audit one.

**11 generations kept resident**: live `0523841076f47293`; the ADR configs
of record (`1835688bf7d760ba`, `86e91448a65aa40b`, `697f3ae71428d392`,
`f66729c7eda212a4`, `bbc99a02ebdc999f`); prior serving `a38d3ca6b58295e8`;
`fda16796c6e82ee4` and `185bba9a239c18f4` (full Phase 4); and
`d750336f30551cab` + `f7d7bcd52ec48c22`, the two 2026-08-30 holding-window
arms, held until that sweep is closed out.

**Open item.** The archive is a single 2.7 GB copy on the workstation and
is in `.gitignore`. It needs its own backup, or the reproducibility
guarantee for those 12 arms is only as good as one disk. WAL was left at
`max_wal_size = 4GB` deliberately.

---

## 2026-09-01 — `max_hold_days` swept: the window is not where the money is

**The arms were computed 2026-08-29/30 and nobody read them until now.**
`h3_t5_atr20` (`f7d7bcd52ec48c22`) and `h10_t5_atr20` (`d750336f30551cab`)
each hold 1,379,144 events with 597,605 carrying `net_ret` -- complete, and
run in 2h42m and 2h32m. They were built with `--no-stats`, which is why
`cell_stats` is 0 for both and correct: `hit_flags` reads
`fwd_ret_{horizon}d`, a fixed-window market fact that cannot respond to an
exit-policy change.

**Measured population: `in_trade AND entry_kind = 'next_open'`, counting
every fire** -- ADR 102's population, the one `cell_stats` and `benchmarks`
use, minus the cluster-head filter (ADR 165). n = 163,424 train / 35,125
validate, identical across all three arms.

### Train, the selection split

| | mean | sd | p1 | p0.1 | worst | stopped | target | timeout |
|---|---|---|---|---|---|---|---|---|
| hold=3 | −2.85 bp | 3.15% | −8.69% | −17.87% | −48.39% | 13.7% | 10.0% | 72.0% |
| **hold=5 — live** | **−1.94 bp** | 3.58% | −9.43% | −18.20% | −48.39% | 21.7% | 14.7% | 56.4% |
| hold=10 | −2.32 bp | 4.11% | −10.10% | −18.49% | −48.39% | 35.0% | 21.6% | 28.5% |

### Validate, looked at once

| | mean | sd | p0.1 | worst | timeout |
|---|---|---|---|---|---|
| hold=3 | +6.05 bp | 3.57% | −15.57% | −39.55% | 67.8% |
| hold=5 — live | +15.40 bp | 4.08% | −16.38% | −39.55% | 51.0% |
| hold=10 | **+30.38 bp** | 4.71% | −17.19% | −39.55% | 22.7% |

### The shipped config is confirmed, and the margin is noise

**On train, hold=5 wins by 0.38 bp over hold=10 and 0.91 bp over hold=3.**
The standard error of the mean is **0.89 bp** (sd 3.58%, n 163,424), so the
winning margin is under half a standard error, and the widest gap in the
table is about one. That is before any correction for serial dependence,
which only widens it. **No arm is statistically distinguishable from any
other.** The conclusion is not "hold=5 is best" but "the holding window
does not matter at this target and stop".

**Validate disagrees, ranks monotonically the other way, and must not be
used to choose.** Its own standard error is 2.18 bp, so hold=10's +30.38
against hold=5's +15.40 is a real gap on that split. Selecting on it would
be taking the best of three at their luckiest, which is the discipline the
exit sweep already had to fix once. Recorded because it is the strongest
argument anyone will make for revisiting this.

### What this settles, which is the reason it was run

The open question after the stop sweep was whether `t5_nostop`'s win was
real or an artifact: 72.6% of its trades exited on the clock, so "the stop
costs money" and "five days is the wrong window" were not separable.

**They are now separable, and the window is not the explanation.** Moving
the window from 3 to 10 days swings the timeout rate from 72.0% to 28.5% --
a larger swing than removing the stop produced -- and changes train mean by
**0.91 bp**. The stop moved it by **~9 bp** across its range. The stop is
the dominant exit parameter by roughly an order of magnitude, and
`max_hold_days` is not a hidden second one.

So the stopless result stands as measured, and the case against shipping it
remains what ADR 161 says it is: the tail, not the holding window.

### Three things worth carrying

**Filtering on `is_cluster_head` makes these arms non-comparable, and the
first pass at this table did it.** Cluster membership is computed from
`days_since_head`, which depends on `max_hold_days`, so the filter returns a
*different population per arm* -- 104,460 / 78,432 / 51,832 rows for hold 3
/ 5 / 10. Read that way the arms appeared non-monotonic with the splits
disagreeing, which is an artifact of comparing three different populations.

This is a sharper version of the 2026-08-29 cluster finding: the filter is
not merely conservative, it is **not invariant to the parameter being
swept**. Any future sweep touching the holding window must count every fire.

**The first published version of this table was wrong twice over, and
`research/returns.py` caught it.** Written by hand, it omitted `in_trade`
and averaged `next_open` and `touch` together, giving n = 310,749 and a
train mean of −2.77 bp for the live arm against the correct −1.94. The
ordering survived; the magnitudes did not, and validate's spread was
understated by nearly half (+17.69 against +30.38). That module exists
precisely because every strategy-return figure here had been hand-rolled
SQL, and it found its first defect within minutes of being written --
against the entry that motivated it.

**Dispersion rises monotonically with the window** -- sd 3.15% → 3.58% →
4.11% -- while the worst trade is identical across all three (−48.39%
train, −39.55% validate, the same trade gapping through every
configuration). A longer hold buys variance without buying tail risk, which
is a different trade from the stop, where loosening bought mean *and* tail.

---

## 2026-09-02 — Cluster size is real and almost entirely hindsight

Two questions, run because ADR 166 flagged the first and Phase 6 was about
to build on the second.

### The ~300 bp effect survives a corrected population

The 2026-08-29 finding was measured on a population where clusters reached
10+ fires. In the **measured** population — `in_trade`,
`entry_kind = 'next_open'` — clusters cap at **6**, because `cluster_id`
spans entry kinds and the `touch` and `next_open` rows of one signal share
a cluster, roughly doubling its apparent size. The concern was that the
effect was an artifact of mixing the two.

**It is not.** Re-measured per exact size rather than per bucket, it is
monotonic on both splits:

| cluster size | train | validate | n (train) |
|---|---|---|---|
| 1 | **+175.7 bp** | **+230.5 bp** | 5,953 |
| 2 | +165.8 | +210.1 | 12,203 |
| 3 | +112.5 | +154.2 | 17,810 |
| 4 | +53.5 | +91.9 | 25,700 |
| 5 | −11.7 | −0.1 | 33,419 |
| 6 | **−93.2** | **−104.3** | 68,339 |

Spread **269 bp on train, 335 bp on validate**, monotone at every step on
both. That is roughly twenty-five times what the entire target × stop grid
spans, and it holds on the split that was not used to find it.

### And it is not usable, because the knowable half is flat

**`cluster_size` is known only after the cluster ends. `seq_in_cluster` is
known at fire time.** That is the whole question for a feature, and the
answer is that almost none of the effect survives the translation:

| position | train | validate | n (train) |
|---|---|---|---|
| 1 | −4.7 bp | +10.1 | 42,415 |
| 2 | −4.8 | +9.9 | 36,505 |
| 3 | +0.2 | +16.0 | 30,459 |
| 4 | +4.0 | +16.2 | 24,528 |
| 5 | +0.2 | +20.7 | 18,108 |
| 6 | −4.7 | +41.8 | 11,409 |

**Train spans 8.8 bp and is not monotonic** — it rises to position 4 and
falls back. Validate rises, but from a base where every position is
positive and the top cell holds 2,402 rows.

**The mechanism is plain once stated.** At position 3 you know the cluster
is *at least* 3. You do not know whether it stops there (+112 bp) or runs
to 6 (−93 bp), and the 300 bp lives entirely in that difference. Position
is a lower bound on size, and a lower bound on a monotone-decreasing
quantity is worth almost nothing when the remaining mass is spread across
the range.

### What this means for Phase 6

**Do not build `cluster_size` as a feature.** It would leak: the label
window and the cluster window overlap, so a model given eventual size is
told part of its own answer. The 269 bp would appear as skill in CV and
vanish live.

**`seq_in_cluster` is safe and nearly worthless** — 8.8 bp on train,
non-monotonic. It costs nothing to include and should not be expected to
carry the effect.

**The open question is different and harder**, and worth stating so nobody
re-derives the dead end: *can continuation be predicted from what is
knowable at fire k* — drawdown depth, band width, realised vol, days since
head? If a model can say "this cluster is likely to run", that is the
usable form of the finding. Nothing here measures that, and it is a Phase 6
question rather than a query.

**A signal that fires six times is a stock in sustained decline being
caught repeatedly on the way down.** That reading, from 2026-08-29,
survives. What does not survive is the hope that it can be acted on at the
first or second fire.

---

## 2026-09-02 — Check 5 passes, coverage fails, and the model forecasts dispersion not direction

ADR 113's fifth promotion check, on the validate split, against the global
unconditional baseline (ADR 167). Twenty heads, each fitted once on all of
train (157,938 rows) and scored on 34,195 validate rows it has never seen.
Rounds from the median CV `best_iteration`; no early stopping on the scored
split. `cscan model gate --config-hash 0523841076f47293`.

**Headline: check 5 PASSES. The kill criterion does not fire.** 17 of 20
heads beat the baseline, and the same 17 also beat the per-sector baseline.
The two-indicator hypothesis is not retired at the model layer.

**Coverage FAILS.** 14 of 20 heads are within 5 points of nominal; gate
check 3 requires every τ.

| head | τ | improve % | **absolute gain** | beats | coverage | error | rounds |
|---|---|---|---|---|---|---|---|
| terminal_h5_q05 | 0.05 | 4.74 | 0.000268 | ✓ | 0.0870 | +0.037 | 72 |
| terminal_h5_q25 | 0.25 | 1.34 | 0.000195 | ✓ | 0.3318 | **+0.082** | 61 |
| **terminal_h5_q50** | 0.50 | **−0.44** | −0.000075 | **✗** | 0.5476 | +0.048 | **41** |
| terminal_h5_q75 | 0.75 | 2.17 | 0.000299 | ✓ | 0.7567 | +0.007 | 159 |
| terminal_h5_q95 | 0.95 | 11.92 | 0.000643 | ✓ | 0.9353 | −0.015 | 199 |
| terminal_h10_q05 | 0.05 | 4.06 | 0.000320 | ✓ | 0.0885 | +0.039 | 120 |
| terminal_h10_q25 | 0.25 | 0.54 | 0.000113 | ✓ | 0.3428 | **+0.093** | **20** |
| **terminal_h10_q50** | 0.50 | **−0.55** | −0.000135 | **✗** | 0.5510 | **+0.051** | **20** |
| terminal_h10_q75 | 0.75 | 1.70 | 0.000332 | ✓ | 0.7636 | +0.014 | 83 |
| terminal_h10_q95 | 0.95 | 10.87 | 0.000801 | ✓ | 0.9373 | −0.013 | 177 |
| peak_h5_q05 | 0.05 | −0.04 | −0.000001 | ✗ | 0.0584 | +0.008 | 86 |
| peak_h5_q25 | 0.25 | 4.17 | 0.000427 | ✓ | 0.2432 | −0.007 | 105 |
| **peak_h5_q50** | 0.50 | **10.43** | 0.001584 | ✓ | 0.4617 | −0.038 | **218** |
| peak_h5_q75 | 0.75 | 16.02 | 0.002362 | ✓ | 0.6863 | **−0.064** | 211 |
| peak_h5_q95 | 0.95 | 20.10 | 0.001279 | ✓ | 0.9160 | −0.034 | 195 |
| peak_h10_q05 | 0.05 | 0.27 | 0.000010 | ✓ | 0.0551 | +0.005 | 62 |
| peak_h10_q25 | 0.25 | 4.99 | 0.000652 | ✓ | 0.2362 | −0.014 | 111 |
| **peak_h10_q50** | 0.50 | **10.70** | 0.002115 | ✓ | 0.4492 | **−0.051** | **167** |
| peak_h10_q75 | 0.75 | 15.81 | 0.003023 | ✓ | 0.6796 | **−0.070** | 218 |
| peak_h10_q95 | 0.95 | 18.49 | 0.001488 | ✓ | 0.9126 | −0.037 | 189 |

### The pass is real and it is not evidence of a directional edge

**Session 23 suspected the peak family was forecasting dispersion rather
than direction. The validate split confirms it, and the cleanest evidence
is the q50 pair.**

| q50 head | what it predicts | improve % | rounds |
|---|---|---|---|
| terminal_h5_q50 | **direction** — median of $R_h$ | **−0.44** | 41 |
| terminal_h10_q50 | **direction** | **−0.55** | 20 |
| peak_h5_q50 | **dispersion** — median of $M_h$, a maximum | +10.43 | 218 |
| peak_h10_q50 | **dispersion** | +10.70 | 167 |

$R_h$'s median is where the price *ends up*: direction. $M_h$'s median is
how far it *wandered*: dispersion, since a maximum over a path grows with
volatility whichever way the path goes. The model loses on the first and
gains 10% on the second, at both horizons.

**`rounds` is an independent witness and it says the same thing.** It is
the median CV `best_iteration`, so it measures how long early stopping
found anything worth learning. The two directional heads stop at **41 and
20** rounds; the dispersion heads run to **218 and 167**. A head that stops
at 20 rounds has been told there is nothing there — and those are exactly
the heads that then lose to a constant.

`rv_pct_252d`, `bb_width_pct` and `vix_close` are all in the feature set.
Predicting the spread of a maximum from volatility features is not a
market edge; it is arithmetic with a lag.

### The tails are where the percentages come from, and they are worth ~0

Relative improvement is the wrong scale to read this table on, which
`BUILD.md` warned before the numbers existed. At τ=0.95 an 11.92% gain is
an **absolute** pinball improvement of **0.000643**. The largest absolute
gain anywhere is peak_h10_q75 at 0.003023, and every terminal head is under
0.001.

The heads with the biggest relative gains are the ones with the smallest
losses to improve on, because pinball loss shrinks toward the tails by
construction. Read the `abs_gain` column.

### Coverage fails in one direction per family

Six heads are outside tolerance, and they are not scattered:

- **terminal over-covers at the low end** — q25 by +8.2 and +9.3 points,
  q50 by +4.8 and +5.1. Coverage above τ means the predicted quantile sits
  too high: more realised returns fall below it than should.
- **peak under-covers at the middle and upper** — q50 by −5.1, q75 by −6.4
  and −7.0. The predicted quantile sits too low.

Both are the same defect seen from two sides: **the fans are compressed
toward their centres.** That is the expected failure of quantile regression
under strong regularisation — `lambda_l2 = 5.0`, `num_leaves = 15`,
`max_depth = 4` (DESIGN §7.5, chosen deliberately conservative for an
effective sample near 8,000). The model is shrinking predictions toward the
conditional centre, which improves pinball loss while narrowing the fan.

**Pinball loss and coverage disagree here, and that is the point of having
both.** peak_h10_q75 has the largest absolute gain in the table *and* the
worst coverage error. A sharper fan scores better and calibrates worse, and
DESIGN §7.6 exists because the product is the probability.

### What this means for the gate

**Check 5 is cleared. Gate check 3 is not**, so nothing is promoted: ADR
067's failure path leaves the incumbent serving and logs the candidate with
its metrics. There is no incumbent, so nothing serves.

**The honest summary is that the model passes the falsifiability bar ADR
113 set and does not demonstrate a directional edge.** ADR 112 found no
cell surviving FDR; this finds no directional head beating a constant. The
two results agree, and the model's wins are concentrated in a quantity
(path dispersion) that was never the hypothesis.

Next, in order: recalibrate the fans before re-running coverage —
loosening `lambda_l2` or fitting a per-τ affine correction on validate are
the two obvious routes, and the second is what DESIGN §7.6 already does for
binary heads with isotonic regression. Re-running coverage without changing
anything will not move it.

---

## 2026-09-02 — Gate check 3 is measuring regime shift, not calibration

Follow-up to the same day's gate run, which failed coverage on 6 of 20
heads. Three diagnostics, and the first two were both wrong guesses worth
recording as such.

### Quantile crossing: ruled out, and the sort was missing anyway

DESIGN §7.4 repairs crossing by sorting across τ post-fit.
`train.sort_quantiles` implements it, was written in Session 23, and had
**no production caller** — the first version of `research/promotion.py`
scored each head alone, which skips the sort by construction.

Fixed: the evaluation unit is now a (family, horizon) and the five τ are
sorted before scoring. **The output is byte-identical**, because the
measured crossing rate is **0.0000%** on both `terminal_h5` and `peak_h5`.
The fans were already monotone.

Worth having anyway — the requirement is real and was unwired — but it
explains nothing about coverage.

### Regularisation: guessed, tested, wrong

The first reading was that DESIGN §7.5's conservative parameters
(`lambda_l2 = 5.0`, `num_leaves = 15`, `max_depth = 4`) were shrinking the
fan toward its centre. Tested on the worst head, `terminal_h10_q25`:

| | coverage error | prediction sd | pinball loss |
|---|---|---|---|
| shipped | +0.0954 | 0.01668 | 0.020921 |
| `lambda_l2=0`, `num_leaves=63`, `max_depth=-1` | **+0.1054** | 0.01913 | 0.021258 |

Loosening made coverage **worse** while raising prediction dispersion. So
the fan is not compressed. The bias is in the *level*, not the spread, and
no amount of model capacity addresses it.

### The cause: the train-fitted constant fails coverage too, usually worse

The decisive test needs no model at all. Take the unconditional quantile of
each label on **train**, apply it to **validate**, and measure coverage:

| head | τ | model err | **constant err** |
|---|---|---|---|
| terminal_h5_q25 | 0.25 | +0.082 | +0.088 |
| terminal_h10_q25 | 0.25 | +0.093 | +0.101 |
| terminal_h10_q50 | 0.50 | +0.051 | +0.048 |
| peak_h5_q75 | 0.75 | −0.064 | **−0.158** |
| peak_h10_q50 | 0.50 | −0.051 | **−0.163** |
| peak_h10_q75 | 0.75 | −0.070 | **−0.160** |

**A featureless constant mis-covers in the same direction, and on five of
the six failing heads it mis-covers *further* than the model does.** The
peak family is the stark case: the constant is out by 16 points where the
model is out by 5 to 7.

The full constant-only table shows the shape plainly — terminal
over-covers at the low end (+0.037 to +0.101) and under-covers at the high
end (−0.020 to −0.024), while peak under-covers throughout the middle
(−0.082 to −0.163). Those are properties of **2022-2023 against
2010-2021**, not of any model.

### What follows

**The model is not miscalibrated relative to what was knowable.** It is
inheriting a distribution shift, and then correcting part of it: on the
peak family it removes roughly two thirds of the constant's coverage error.

**Gate check 3 as written cannot distinguish the two.** DESIGN §7.7 asks
for "quantile coverage within 5 points of nominal for every τ" — an
absolute tolerance. Any predictor fitted on train fails it here, including
the null one. A check that the null fails is not measuring the candidate.

**That does not make the check wrong to enforce.** A served fan that is out
by 9 points is out by 9 points whatever the reason, and refusing to promote
it is correct — the product is the probability (§7.6). The failure is
correctly *actioned* and incorrectly *attributed*, and the attribution is
what a reader needs.

**The informative version is relative**, and it is the same move ADR 167
made for check 5: compare the candidate's coverage error against the
featureless baseline's, rather than against an absolute band. On that
reading the model passes 5 of 6 and loses one by 0.003. Proposed as an
amendment rather than applied — DESIGN §7.7 is a pinned gate, and changing
what it measures is a decision.

**What this is not.** It is not evidence the model is good. Check 5 already
showed the directional heads losing to a constant while the dispersion
heads win, and nothing here changes that. It says only that the coverage
failure is the market moving between 2021 and 2022, not the model
misreading it.

---

## 2026-09-02 — Four Phase 6 refinements, all refuted

Every idea in the refinement plan was tried the day it was written. None
improved the result, and the pattern in *how* they failed is the finding.

### The scoreboard

| # | idea | outcome |
|---|---|---|
| 1 | volatility-scaled baseline | **vacuous** — the scaled constant has *higher* pinball loss on all 20 heads, up to 3.6x. An easier bar, so passing it means nothing. |
| 2 | volatility-normalised targets | **no effect** — `peak_h10_q50` coverage error is −0.0509 either way, to four decimals. The tree was already doing the scaling. |
| 3 | low-based breach depth (ADR 069) | **+0.087% / +0.025%** on the directional heads, against baselines of −1.08% and −2.04%. Real, negligible. |
| 4 | two-stage: dispersion then direction | **+0.000035 / −0.000012**. Helps one head, hurts the other, both noise. |

### The measurement that had to come first

**The fits were not reproducible.** `bagging_fraction` and
`feature_fraction` are both 0.7 with no seed, so two runs of identical code
gave **17/20 and 18/20** heads beating the baseline. Every A/B above was
initially the same size as that noise floor.

Seeded and re-run, items 3 and 4 became interpretable — and both shrank to
what they are. Without the seed, item 3's first pass looked like a −0.25%
*regression* on `terminal_h5_q50`; seeded, it is a +0.087% improvement. The
sign flipped on noise.

### Why they all fail the same way

**Items 2 and 4 fail because the information was already there.** Item 2
assumed a tree splits on volatility rather than multiplying by it, so
rescaling sits outside its hypothesis class. It does not: splitting
captures enough that explicit normalisation is redundant, which is also why
the model's coverage error (−0.051) was always far smaller than the
constant's (−0.163). Item 4 assumed conditioning direction on predicted
dispersion would add structure — but dispersion is predicted *from features
the directional model already has*, so the second stage tells it nothing
new.

**Item 3 fails for the opposite reason and is the more informative
failure.** It is genuinely new information — low-based depth correlates
only **−0.054** with the close-based `bb_pctb` already in the set — and it
still moves the directional heads by less than a tenth of a percent. A new,
uncorrelated, theoretically-motivated feature aimed squarely at direction
buys essentially nothing.

### What is left standing

**The directional heads lose to a constant, and nothing moved them.**
`terminal_h5_q50` −1.13%, `terminal_h10_q50` −2.29% after every refinement.
The dispersion heads keep their 10-20%, and item 1 could not establish
whether that is skill or volatility tracking, because the comparison it
needed does not exist in loss terms.

**The coverage failure is irreducible from train data.** After the model
absorbs the volatility change, −0.05 to −0.07 remains on the peak family.
That is a level shift, and no predictor fitted on 2010-2021 can anticipate
2022-2023's.

**Three independent findings now agree.** ADR 112: no cell survives FDR
correction. Check 5: no directional head beats a constant out of sample.
This: four attempts to find directional signal, none of which moves it by
more than a tenth of a percent.

That is the honest close. ADR 033's deliverable was a rigorous engine and
an honest result, and one more honest result costs one phase — which is the
argument ADR 113 used to build Phase 6 at all. It was built, it was gated,
and it says the same thing the cell grid said.

---

## 2026-09-03 — Multi-task beats twenty independent heads; the directional heads finally clear a constant

Session 23 closed with three independent findings agreeing that this
study's hypothesis was dead: ADR 112 (no cell survives FDR), check 5 (no
directional head beats a constant), and four refinements that moved
nothing. All four of those refinements kept **twenty independent fits** and
looked for a better feature, target scaling or baseline.

Changing the architecture instead moves the result.

### What changed

One shared trunk, four softmax-over-32-bins heads, trained jointly on
summed CRPS. `fwd_ret_5d`, `fwd_ret_10d`, `peak_ret_5d` and `peak_ret_10d`
are four views of the same price path after the same signal; ADR 113's
twenty boosters discard that twenty times. ADR 170 has the reasoning.

### The result

Three seeds, ensembled by averaging pmfs. Same purged walk-forward ladder,
same median-across-folds step selection LightGBM gets for its rounds, same
baselines, same cluster weighting, scored by the same
`promotion.score_family`.

| | incumbent | multi-task |
|---|---|---|
| beats the global constant | 18/20 | 18/20 |
| beats the incumbent | — | 16/20, **14 beyond the seed spread** |
| coverage within 5 points | 14/20 | **17/20** |

Per head, improvement over the global constant (%), and the seed spread
that any claim has to clear:

| head | incumbent | multi-task | delta | spread | beyond noise |
|---|---|---|---|---|---|
| `terminal_h5_q05` | 4.49 | 6.54 | +2.05 | 1.07 | yes |
| `terminal_h5_q25` | 1.28 | 2.27 | +0.99 | 1.18 | no |
| **`terminal_h5_q50`** | **−0.43** | **+0.43** | **+0.86** | 0.50 | **yes** |
| `terminal_h5_q75` | 2.57 | 3.55 | +0.98 | 0.29 | yes |
| `terminal_h5_q95` | 12.02 | 11.81 | −0.21 | 0.69 | no |
| `terminal_h10_q05` | 4.10 | 5.45 | +1.35 | 1.57 | no |
| `terminal_h10_q25` | 0.41 | 2.54 | +2.13 | 1.00 | yes |
| **`terminal_h10_q50`** | **−0.64** | **+0.78** | **+1.42** | 0.85 | **yes** |
| `terminal_h10_q75` | 1.46 | 3.41 | +1.95 | 0.30 | yes |
| `terminal_h10_q95` | 10.90 | 10.67 | −0.23 | 0.35 | no |
| `peak_h5_q05` | 0.05 | −0.98 | −1.03 | 0.29 | yes |
| `peak_h5_q25` | 4.08 | 4.34 | +0.26 | 0.44 | no |
| `peak_h5_q50` | 10.28 | 11.01 | +0.73 | 0.73 | yes |
| `peak_h5_q75` | 16.03 | 17.54 | +1.51 | 0.93 | yes |
| `peak_h5_q95` | 19.45 | 22.97 | +3.52 | 0.79 | yes |
| `peak_h10_q05` | 0.27 | −0.53 | −0.80 | 0.25 | yes |
| `peak_h10_q25` | 4.90 | 5.49 | +0.59 | 0.61 | no |
| `peak_h10_q50` | 10.76 | 11.91 | +1.15 | 0.88 | yes |
| `peak_h10_q75` | 15.95 | 17.99 | +2.04 | 0.95 | yes |
| `peak_h10_q95` | 18.60 | 23.12 | +4.52 | 1.15 | yes |

**Both directional heads beat a constant, and both beyond the seed
spread.** That has not happened before in Phase 6.

**Where it loses is where the incumbent barely won.** The two `peak_*_q05`
heads go slightly negative (−0.98, −0.53) against an incumbent that scored
+0.05 and +0.27. The extreme lower tail of a peak-return distribution sits
close to a constant by construction, so neither model has anything there.

**Coverage is the more useful gain.** 14/20 to 17/20, and the three
remaining failures — `terminal_h5_q25`, `terminal_h10_q25`,
`terminal_h10_q50` — all over-cover in the same direction, which is the
residual regime shift the 2026-09-02 entry already found irreducible from
train data.

### Seed sensitivity is a result in its own right

Two other neural architectures were run alongside, three seeds each. The
spread across seeds differs by an order of magnitude and the cause is the
loss, not the model:

| model | loss | mean per-head seed spread | worst head |
|---|---|---|---|
| `hist` (softmax over bins) | CRPS | **0.59** | 1.44 |
| `multitask` | summed CRPS | 0.74 | 1.57 |
| `sqr` (five monotone outputs) | joint pinball | **2.00** | **6.71** |

(All twenty heads. An earlier read of `terminal_h5` alone showed a wider
gap — 0.28 against 2.62 — which is itself worth noting: four heads are not
twenty, and the summary that matters is the one over everything measured.)

Pinball at five $\tau$ takes gradient from five thin slices of the
distribution, so the tails are shaped by relatively few effective
observations. CRPS scores the whole CDF against every observation. On a
population whose effective sample is near 8,000 that conditioning
difference dominates — and a single unseeded `sqr` run would have reported
a 6.7-point swing as a finding.

This is the same lesson as 2026-09-02's seeding fix, one level up: there,
an unseeded LightGBM A/B gave 17/20 and 18/20 from identical code. Here the
architecture choice itself changes how large that noise is.

### Three methodology errors, each of which produced a plausible wrong answer

Recorded because none of them raised an exception, and two were caught only
by looking at a number that seemed off.

**Equal-mass CRPS bins put 71.5% of the integral in two bins.** Reusing the
quantile grid that is right for *reading* a fan is wrong for *integrating*
one. Returns are concentrated, so equal-mass edges are ~0.003 wide inside
and ~0.18 at the ends. The symptom: the model reached its best inner score
at **epoch 1** and never improved, having matched the marginal tails
immediately with no gradient pointing anywhere else. Equal-width bins fixed
it.

**Epoch-granular early stopping cannot see inside an epoch.** One pass over
158k rows at batch 1024 is 154 optimiser steps. Every configuration
reported its best at epoch 1 — not because nothing was learned, but
because the optimum sat inside the first pass. A patience whose unit is
coarser than the thing it watches always returns the first value.

**Selecting on one inner split selected badly, and the direction was
predictable in hindsight.** Train's last year is 2021, which is calm;
validate is 2022-2023, which is not. Stopping when 2021 fits well means
fitting until the fan is too narrow for the later regime: the selected
model scored **−5.9%** on `terminal_h5_q05` where a shorter fit scored
+1.6%. `promotion._fit_and_predict` already had the right protocol — the
median across the whole walk-forward ladder. Copying LightGBM's model but
not its selection procedure compares two procedures, not two models.

### The three coverage failures are entirely 2022

Splitting validate by year turns "coverage fails 3 of 20" into a much more
specific statement. Validate is 2022-01-03 to 2023-12-29: 16,904 events in
2022 and 17,291 in 2023.

| head | pooled | 2022 | 2023 |
|---|---|---|---|
| `terminal_h5_q25` | +0.060 | **+0.102** | +0.019 |
| `terminal_h10_q25` | +0.068 | **+0.117** | +0.020 |
| `terminal_h10_q50` | +0.050 | **+0.106** | **−0.006** |

**All three pass comfortably on 2023 and fail badly on 2022.**
`terminal_h10_q50` is off by six thousandths on 2023 -- as well calibrated
as anything in this project -- and by 10.6 points on 2022.

**Why, in one number.** The realised 5-day q25 by year:

| year | split | sd | q25 |
|---|---|---|---|
| 2019 | train | 2.95% | −1.09% |
| 2020 | train | 7.65% | −2.73% |
| 2021 | train | 4.05% | −1.65% |
| 2022 | validate | 5.34% | **−3.34%** |
| 2023 | validate | 3.85% | −1.79% |

The model's fitted q25 is −1.63%. That is close to right for 2023 and far
too high for 2022.

**So the honest characterisation is not "coverage fails 3/20".** It is:
**the model is well calibrated in an ordinary year and understates downside
in a bear market** -- which is the year a user would lean on it hardest.
Pooling two years hides that, and the gate reads the pooled number.

**This narrows what a fix would have to do.** A `trough_ret` auxiliary task
adds information about the lower tail in general; it does not obviously
help a model recognise that it is *in* a 2022. The distinguishing feature
of 2022 is available at prediction time -- `rv_pct_252d` and `vix_close`
are already features -- so the model has the inputs and is not using them
to widen its lower tail enough. That is a different and more tractable
problem than "the tail is unmodellable", and it is worth measuring before
building a new label.

**One caution against the obvious next step.** Nothing here licenses fitting
a 2022-specific correction. Validate is the split the gate scores, and a
model tuned to it stops being a test. The measurement says where the error
lives, not what to fit on.

### Root cause of the 2022 failure: no market-level trend feature

The three coverage failures are 2022-only. Chasing why produced a specific
answer, and it is not the obvious one.

**It is not that the model never saw a crisis.** Train covers 2010-03-31 to
2021-12-31, so the 2008 recession is *outside* it, but 2020 is inside and
2020 was worse on every volatility measure: mean VIX 29.1 against 2022's
26.1, realised 5-day sd 7.65% against 5.34%. **Conditional on VIX > 25,
2022 was the milder year** -- q25 of −2.43% against 2020's −3.83%.

**It is not that the model ignores volatility.** It moves the right way and
not far enough:

| | |
|---|---|
| corr(predicted q25, `rv_pct_252d`) | −0.269 |
| corr(predicted q25, `vix_close`) | −0.085 |
| corr(predicted q25, `dd_52w`) | −0.171 |
| predicted q25 gap, 2022 vs 2023 | −0.48 pp |
| realised q25 gap, 2022 vs 2023 | −1.55 pp |
| **share of the shift captured** | **31%** |

**The error is worst where the events looked ordinary.** Coverage error on
`terminal_h5_q25` within 2022, by the ticker's own drawdown:

| `dd_52w` | 2022 | 2023 |
|---|---|---|
| 0-5% | **+0.118** | +0.039 |
| 5-10% | **+0.141** | +0.009 |
| 10-15% | +0.117 | +0.004 |
| 15-25% | +0.071 | −0.005 |
| 25%+ | **+0.039** | −0.008 |

**Deep-drawdown events in 2022 are nearly calibrated; shallow ones are not.**
When a signal fired on a stock already down 25%, every feature said danger
and the fan widened correctly. When it fired on a stock down 3%, the
features looked like any ordinary year and the forward return was still bad.

**What distinguishes 2022 is duration, and nothing in the feature set
measures it.** SPY's own drawdown, which the model never sees:

| year | mean dd | worst dd | days below −10% |
|---|---|---|---|
| 2011 | −6.1% | −19.4% | 68 |
| 2018 | −4.8% | −20.2% | 19 |
| 2020 | −7.1% | **−34.1%** | 68 |
| 2021 | −1.0% | −5.4% | 0 |
| **2022** | **−14.4%** | −25.4% | **185** |
| 2023 | −10.5% | −20.6% | 129 |

2020 was the deepest crash in the data and lasted 68 days. **2022 spent 185
days -- effectively the whole year -- more than 10% below the high, which
is unmatched anywhere in train.** 2023 spent 129 days there and calibrates
fine, so the discriminator is direction as well as duration: 2022 was
making new lows, 2023 was recovering.

**The gap, stated precisely.** Of 22 features, **only three are
market-level** -- `vix_close` (a level), `spx_ret_1d` (**one day**) and
`cofire_count` (same-day breadth). Every trend feature the model has --
`above_sma200`, `sma200_slope_60`, `dd_52w` -- is computed **per ticker**.
So the model can see that *this stock* is in a downtrend and cannot see
that *the market* is. In 2022 individual names oscillated around their own
moving averages while the index ground downward, and that is exactly the
configuration the feature set cannot represent.

**The fix is cheap to test and needs no new data source.** `SPY` is already
in `bars` with daily history from 2004-09-29. The market analogues of three
existing features -- index above its 200-day SMA, index 200-day slope over
60 days, index 52-week drawdown -- are computable from rows already
present. Whether they help is unmeasured and should be measured before
anything is built on top of them.

**Two cautions.** First, this is one year of evidence: 2022 is a single
regime episode, and a market-trend feature fitted to help there could
easily be fitting 2022 rather than fitting downtrends. Second, nothing here
licenses tuning on validate -- the measurement says where the error lives,
not what to fit on. The holdout (2024-2026) contains its own regimes and is
still the only clean test.

### Market-trend features were the obvious fix and they make it worse

The root cause above says the model cannot see that the *market* is in a
downtrend. The obvious response is to tell it. Measured the same day, and
it is a clear negative.

Three index analogues of features the model already has per ticker, built
from `SPY` (already in `bars`), lagged one day like everything else:
`mkt_above_sma200`, `mkt_sma200_slope_60`, `mkt_dd_52w`. Joined at 100%
coverage on both splits. ADR 170's model otherwise unchanged, three seeds.

| | beats the constant | coverage ok | mean abs cov err | mean improvement |
|---|---|---|---|---|
| baseline, 22 features | 18/20 | **17/20** | 0.0269 | **+8.01** |
| + market, 25 features | 12/20 | **13/20** | 0.0490 | **+3.54** |

**Worse on every measure, and worse in both years:**

| mean abs coverage error | 2022 | 2023 |
|---|---|---|
| baseline | 0.0436 | 0.0213 |
| + market | 0.0689 | 0.0312 |

The degradation dwarfs the ~0.74 seed spread, so this is not noise.

**Why, in one measurement.** The index was above its 200-day SMA on:

    train      90.9% of signal-days
    validate   58.8% of signal-days

**The downtrend regime is 9% of train and 41% of validate.** A feature that
identifies the regime correctly is still useless when the training set
barely contains it -- the model has almost no examples of what follows a
signal in that state, so the feature adds an input that is nearly constant
where it was fitted, dilutes the rest, and generalises nothing.

**This closes the loop and the conclusion is uncomfortable.**

1. 2022 fails because it is a sustained decline.
2. The model cannot see market trend -- but *giving* it market trend makes
   things worse.
3. Because 91% of training days are uptrend, so there is nothing to learn.
4. The fix is more bear-regime training data, which means 2008.
5. Which is blocked by survivorship: Lehman, Bear Stearns, Merrill and
   Wachovia are absent from `tickers`, so training on 2008 would show a
   bear market with the zeroes removed and push the model *further* toward
   under-stating downside.

**So this is accounted for by disclosure, not by a fix.** The honest
statement about ADR 170's model is: *calibrated for uptrending and choppy
markets, understates downside in a sustained decline, because it was fitted
on twelve years containing no sustained decline.* For an advisory system
that is a publishable limitation, and it is more useful to a reader than a
feature fitted to the single bear episode in the data.

**What is NOT ruled out.** Reconstructing the delisted universe and
extending history is a real project with a real payoff, and it is the only
route measured here that addresses the cause rather than the symptom. A
regime feature might also work *once there are two bear episodes to learn
from* -- this result says it does not work with one, not that the idea is
wrong.

### Blending with the incumbent buys loss and costs calibration

The two models fail differently, so averaging them was worth one cheap
test. Both fans were already saved, so this needed no refitting.

| | mean improvement | beats the constant | coverage ok | mean abs coverage error |
|---|---|---|---|---|
| LightGBM | +6.83 | 18/20 | 14/20 | 0.0365 |
| multi-task | +8.02 | 18/20 | **17/20** | **0.0269** |
| 50/50 blend | **+8.04** | **19/20** | 15/20 | 0.0307 |

**The blend wins on loss by 0.02 points and loses two heads of coverage.**
It also rescues `peak_h10_q05` and `peak_h5_q05`, the two heads where the
multi-task model goes slightly negative, which is exactly what a blend
should do for a head where the incumbent was the better of two weak
predictors.

**Take the multi-task model, not the blend.** Coverage is the gate (DESIGN
§7.7 check 3) and the blend moves in the wrong direction on it, for a gain
that is a quarter of the multi-task model's own seed spread. A 0.02-point
mean improvement is not a result.

**Averaging fans is also the weaker of the two combinations available**, and
the stronger one cannot include LightGBM. Averaging pmfs and inverting
gives a distribution; averaging quantiles gives five numbers with no CDF
behind them, so `exceedance` and `p_touch_*` have nothing to read. The
incumbent has no pmf to average.

### What a distribution buys that a fan does not

`handlers.types.Prediction` has always asked for `p_touch_2/3/5/10` and
`p_adverse_3/5` beside `q05..q95`, and the twenty-head architecture cannot
produce them: a fan gives values at fixed probabilities, those fields need
probabilities at fixed values. Read off a predicted CDF they are one
interpolation. Measured on five validate events, `P(peak_5d > 3%)` came
back as 0.41, 0.31, 0.64, 0.62, 0.73 — a real conditional probability that
varies across events, from a model that was never fitted for it.

### What this does not do

**It does not pass the gate.** Coverage is 17/20, not 20/20, so DESIGN §7.7
check 3 fails and ADR 067's failure path leaves the incumbent serving.
Nothing is promoted, `handlers/predict.py` still returns `NotFound`, and
`predictions` stays empty.

**Five architectures were compared on the split the gate scores, and this
one won.** That selection is itself a form of fitting and it cost
something. Only the holdout can price it, and the holdout (2024-2026,
82,957 events) stays untouched.

---

## 2026-09-03 — TabFM measured: it does not run on `wivie`, and on a GPU it loses anyway

ADR 169 proposed evaluating Google's TabFM (released 2026-06-30, 1.64
billion parameters, in-context learning over the whole training table)
against ADR 063's LightGBM baseline, and gated everything on item 1:
attempt inference on `wivie` for real. Both halves are now measured.

### Item 1: the hardware gate, and it fails

`wivie`, CPU only, PyTorch 2.14.0+cpu, 4 threads, 7.6 GB RAM:

| | fit | one row | 64 rows | peak RSS |
|---|---|---|---|---|
| model load alone | 198 s | — | — | **7.04 GB** |
| context = 250 rows | 0.63 s | **231 s** | 286 s | 7.04 GB |
| context = 500 rows | 0.33 s | **455 s** | 502 s | 7.04 GB |

The weights alone are 7.04 GB resident on a 7.6 GB machine, and the box sat
2.0-2.5 GB into swap throughout. A 250-row context is **0.16%** of the
157,938 training rows, and a 500-row one is 0.32%.

**The cost scales with the context, as the architecture says it must.**
Doubling 250 to 500 took one row from 231 s to 455 s. TabFM reads its
context on every forward pass, so there is no regime where a larger context
becomes cheap; the 157,938-row training set is 316x the largest context
measured here.

For scale, on the same class of CPU, ADR 170's multi-task model scores
**all 34,195 validate events in 91 ms**, against 231 s for TabFM to score
*one*. That is roughly 385,000x per row, and it is not a tuning gap.

### On the workstation GPU, where it does run, it still loses

Full validate, same baselines, same cluster weighting, scored by the same
`promotion.score_family`. Context rows sampled by cluster weight, ten bins
with edges at the reported τ, read as a discrete CDF.

| | beats LightGBM | coverage within 5 pts | cost per target |
|---|---|---|---|
| context = 1,000 | **3/20** | 16/20 | 119 s |
| context = 4,000 | **4/20** | 16/20 | 213 s |
| ADR 170 multi-task | 16/20 | 17/20 | ~0.01 s |

A 16,000-row arm was planned and **deliberately stopped before it ran**.
Both completed sweeps answer the question the same way, the hardware gate
above had already decided it, and ctx=4,000 already occupied 6.6 GB of the
workstation's 8 GB GPU — so the arm would most likely have recorded an
out-of-memory error at a cost of about two hours. That is a judgement call
and is recorded as one rather than left to look like a completed sweep.

**More context helps, and not enough.** Quadrupling it moves 3/20 to 4/20.
The peak family improves clearly — `peak_h5_q95` goes 2.91% → 7.10%,
`peak_h5_q75` 9.70% → 14.45%, `peak_h10_q95` 13.03% → 10.75% the other way
— but LightGBM scores 19.45%, 16.03% and 18.60% on those heads. The
terminal tails do not improve at all: `terminal_h5_q95` sits at −8.14% and
−8.37%, and `terminal_h10_q95` actually falls from +4.86% to −1.39%.

**Where it does win it wins narrowly**, and only on the peak family's
middle: `peak_h10_q25` (5.20 vs 4.90), `peak_h10_q50` (10.89 vs 10.76),
`terminal_h10_q25` (1.65 vs 0.41) and `terminal_h10_q75` (1.55 vs 1.46).
Nothing in the tails, which is where the incumbent's whole advantage
lives.

**Its calibration is genuinely good and its sharpness is not.** 16/20 on
coverage at both context sizes, against the incumbent's 14/20, while losing
on 16 to 17 of 20 heads. That is the signature of a model producing honest
but wide distributions — which is worth noting, because calibration is the
half ADR 170's model still fails on and TabFM does better there.

### One caveat, stated because it cuts against the conclusion

TabFM caps at **10 classes by a hard architectural limit**, so the fan is
read from a ten-bin CDF with edges at the reported τ. Recovering τ=0.95
then depends on interpolating inside the top bin, and the measured q95
coverage of 0.961-0.970 against a nominal 0.95 says that interpolation
drags the estimate upward. **The badly negative q95 scores are plausibly an
artifact of the encoding rather than of the model.** This was not chased
further: the hardware gate had already decided the question, and no
encoding makes a 231-second inference usable on the target machine.

### Two claims in ADR 169 were wrong

1. **"Supports native quantile output" is TabPFN, not TabFM.**
   `TabFMRegressor` returns **point predictions only**. A point is not a
   fan, so the twenty quantile heads cannot be replaced by it at all. What
   made TabFM usable here was `TabFMClassifier` over binned returns, which
   the ADR did not anticipate.
2. **The published ~40,000-row / 24 GB-GPU ceiling describes the GPU
   path.** There is no discrete GPU on `wivie`, so the number that mattered
   was the CPU one, and nobody had measured it.

### What this leaves

**ADR 063's conclusion survives, but not for the reason it gave.** ADR 063
argued that gradient boosting dominates tabular data at this scale.
TabArena is real evidence against that as a general claim and ADR 169 was
right to contest it. What settles it *here* is the deployment target.

**And the architectural idea that did move the result came from the
opposite direction** — not a larger pretrained model, but a smaller one
that shares a single trunk across ADR 113's four labels (ADR 170).

---

## 2026-09-04 — The holdout is spent, and the directional question was mis-posed

Three results, in the order they were found. The third explains the first.

### 1. The holdout: dispersion generalises, direction does not

ADR 170's multi-task model, fitted on train (2010-2021) with the same
seeds and protocol as the validate run, scored on the holdout
(2024-01-02..2026-09-03, **79,956 events after label resolution**) which had
never been read.

| | validate 2022-23 | **holdout 2024-26** |
|---|---|---|
| events | 34,195 | **79,956** |
| beats the global constant | 18/20 | **17/20** |
| coverage within 5 points | 14/20 | **17/20** |
| mean improvement | +7.98% | **+7.71%** |
| mean abs coverage error | 0.0298 | **0.0293** |

**The dispersion family held.** `peak_h5_q95` 22.72% → **23.34%**,
`peak_h10_q95` 22.32% → **22.59%** — the tails improved out of sample.

**The directional heads did not.** Both went negative:

| head | validate | holdout |
|---|---|---|
| `terminal_h5_q50` | +0.36 | **−0.72** |
| `terminal_h10_q50` | +0.66 | **−0.99** |
| `terminal_h10_q25` | +2.51 | **−0.05** |

**Session 24's headline does not replicate.** "Both directional heads clear
a constant for the first time in Phase 6" was measured on validate after
choosing the best of five architectures on that same split. The holdout put
them back where LightGBM had them. That is what a holdout is for.

**Calibration decays with distance from the training window:**

| year | mean abs coverage error |
|---|---|
| 2024 | 0.0182 |
| 2025 | 0.0311 |
| 2026 | **0.0480** |

Approaching the 0.05 tolerance, which argues for scheduled refits rather
than a fit-and-forget model.

### 2. More history helps, measured

An isolated store (`capitalscan_hist`, `config_hash 70b036b3660f21dc`) was
built back to 1999: bars 7,230,415, indicators 7,225,096, universe 106,275
across 99 quarters, events 3,618,270. `crit_mcap` was dropped because
`shares_outstanding` begins 2008-12-31 — the SEC XBRL floor — so nothing
before 2009 can otherwise be `in_trade`. **That makes these numbers
internal to the store and NOT comparable to production's.**

Two arms, identical config and identical validate, differing only in where
train begins:

| | A: train 2010 | **B: train 2002** |
|---|---|---|
| train events | 265,175 | 375,190 |
| beats the constant | 19/20 | **20/20** |
| coverage ok | 16/20 | **19/20** |
| mean abs coverage error | 0.0294 | **0.0206** |

Per year, which is the question it was built to answer:

| | 2022 | 2023 |
|---|---|---|
| A: train 2010 | 0.0503 | 0.0181 |
| B: train 2002 | **0.0385** | **0.0101** |

**2022 coverage error falls 23%** when the model has seen the dot-com tail
and 2007-09, and 2023 improves too, so this is better calibration generally
rather than a 2022-specific fit. The gain is **understated**: the added bear
years are survivorship-biased (Lehman, Bear Stearns, Merrill and Wachovia
are absent from `tickers`), so 2008 in this store looks milder than 2008
was, which biases against the hypothesis.

**It also resolves the contradiction with the market-feature result.**
Telling the model "the market is falling" made things worse (RESULTS
2026-09-03); *showing* it falling markets makes things better. The blocker
was training-data coverage, exactly as that experiment concluded.

### 3. The model was never told which way the signal points

The user's observation, and it reframes result 1 entirely: a
`confluence_low` is a long and a `confluence_high` is a short. The strategy
assigns sides for that reason.

**Neither `signal_type` nor `side` is in `FEATURE_COLS`.** `side` is carried
in `META_COLS` and used only to sign `breach_depth`; `signal_type` is absent
altogether.

**And `fwd_ret_*` is the raw price return, not the position return:**

| side | n (train) | median raw `fwd_ret_5d` |
|---|---|---|
| long | 62,271 | **+0.549%** |
| short | 101,153 | **+0.282%** |

Every side shows a positive mean because the label measures price, not
profit. So `terminal_h*_q50` is asked to predict the median price move of a
pool that is 38% longs and 62% shorts, **without being told which**, when
the study's own premise is that those two move in opposite directions. That
question has no answer, and "direction is unpredictable" was never the
finding — the question was mis-posed.

**It also explains why dispersion works.** `peak_ret_*` **is**
side-adjusted: shorts show a mean `peak_ret_5d` of +2.28%, positive because
a downward move is favourable to a short. Consistent labels, learnable
target. The difference between the two families is not magnitude against
sign; it is a side-adjusted label against one that is not.

**The signal is visible in the data the model cannot see:** longs median
+0.549% against shorts +0.282%, a 0.27-point separation over five days.

**What this costs.** The holdout is spent. A side-aware model can be
measured on validate, but validate has been scored many times and the
clean out-of-sample estimate is gone. Any further result is weaker evidence
than result 1 above, and must be reported as such.

### 4. Telling the model the side does not recover direction

ADR 173 predicted that `signal_type` would rescue the directional heads.
Measured on validate the same day, and it does not.

| | blind, 22 features | aware, 23 features |
|---|---|---|
| beats the constant | 18/20 | 18/20 |
| coverage within 5 points | **17/20** | 15/20 |
| mean improvement | **+7.93%** | +7.75% |
| `terminal_h5_q50` | +0.356% | **+0.111%** |
| `terminal_h10_q50` | +0.579% | **+0.061%** |

**The two heads the question turns on went down.**

**The pre-registered prediction failed in the informative direction.** The
run's docstring said, before it ran: terminal should improve because that is
the head whose question was unanswerable, and peak should barely move
because `peak_ret_*` is already side-adjusted. If peak moved as much as
terminal, the change would be capacity or noise rather than mechanism.

Measured: **peak fell 0.245 and terminal fell 0.111.** Peak moved *more*.
That is the capacity signature, not the mechanism one, and it is the reason
this is read as a null rather than as a small loss to be tuned away.

**The most likely explanation is redundancy.** The other 22 features
already encode the side implicitly: `bb_pctb` near 0 with a low `k_full`
*is* a confluence-low, and near 1 with a high `k_full` *is* a
confluence-high. `signal_type` told the model something it could already
derive, and a seven-level categorical on an effective sample near 8,000
costs a little to carry.

**A bug found by an impossible number, and worth recording as a method.**
The first run of this A/B returned a delta of **exactly 0.000 on all twenty
heads** with identical step counts. `DesignMatrix.transform` one-hot encoded
`frame["sector"]` *by name* while `_numeric_block` excluded *every*
categorical, so `signal_type` was dropped from one side and never added to
the other -- it vanished with no error and both arms trained on identical
inputs. A small positive delta would have been reported as a gain. Only the
exact zero was obviously impossible.

`DesignMatrix` now carries `categorical_levels` and encodes each
categorical by name; `test_every_categorical_feature_is_encoded` and
`test_no_categorical_leaks_into_the_numeric_block` guard the shape, and the
test fixture reads `feat.CATEGORICAL_COLS` rather than hardcoding `sector`
-- a fixture with the same assumption as the bug could not have caught it.

### 5. The ceiling on knowing the side is 0.281%, computed not fitted

The A/B above measures what a *model* extracted. This computes what was
available to extract, which is the number that actually closes the
question. Take the per-`signal_type` median from train, apply it to
validate: no learning, no estimation error, the best any predictor using
only `signal_type` could achieve at tau=0.5.

    global constant q50       +0.3602%    loss 0.016959
    per-signal_type medians               loss 0.016911
    CEILING from knowing side            +0.281%

**So the feature could never have bought more than 0.281%**, and carrying a
seven-level categorical on an effective sample near 8,000 costs more than
that. The A/B's −0.245% is not a failure to exploit the feature; there was
almost nothing to exploit.

**The hypothesis is visible in the data and correctly ordered**, which is
worth stating plainly because it means the signal design is sound:

| signal_type | train median `fwd_ret_5d` |
|---|---|
| `confluence_low` | **+0.672%** |
| `stoch_oversold` | +0.499% |
| `bb_lower_touch` | +0.493% |
| `bear_close_above_upper` | +0.333% |
| `bb_upper_touch` | +0.324% |
| `stoch_overbought` | +0.277% |
| `confluence_high` | **+0.226%** |

`confluence_low` highest, `confluence_high` lowest, longs above shorts.
**The spread is 0.446 pp against a 5-day sd of 4.66% -- a signal-to-noise
ratio of 0.096.** The direction is real, correctly signed, and about ten
times smaller than the noise it sits in.

**Every median is positive, including the shorts.** Over 2010-2021 the
market drifted up hard enough that a short setup's median 5-day *price*
move was still +0.226%. The directional effect modulates a strong upward
drift rather than flipping its sign, which is why a head predicting the
raw-return median cannot express it.

### 6. Why width is predictable and location is not

The terminal family's improvement is **U-shaped on the holdout** --
`terminal_h5` scores +7.49 / +0.32 / **−0.72** / +3.22 / +13.30 across
tau = 0.05 to 0.95. The model predicts the 5th and 95th percentiles of the
*signed* return well and fails only in the middle. It is not blind to the
return distribution; it is blind to its **location**.

That points at a fact about markets rather than about this study:
**volatility is autocorrelated and returns are not.** Vol clustering is
among the most robust empirical regularities; return autocorrelation at
daily-to-weekly horizons is approximately zero. Every feature here --
`rv_pct_252d`, `bb_width_pct`, `vix_close`, `dd_52w` -- is a *state*
measure. They predict spread because spread is predictable, and cannot
predict drift because drift is not.

**This does not mean the strategy has no edge**, and the distinction
matters. The backtest's exits are asymmetric (5% target against an ATR x2
stop), which converts predictable *dispersion* into P&L without requiring
predictable direction: a wider-than-expected distribution reaches a fixed
target more often. A strategy can be profitable while the median forward
return is unpredictable, and ADR 165's returns work is the measurement of
that, not this.

**The honest statement is therefore narrower than "direction does not
work":** the median 5-day return is not predictable from these features,
and the directional signal that exists is 0.281% -- real, correctly signed,
and too small to be worth a feature.

**What this closes.** Direction has now failed three independent ways:
across five architectures on validate, on 79,956 unseen holdout events, and
with the side explicitly supplied -- and the fourth line of evidence is
that the ceiling was 0.281% all along. ADR 172's retirement of the
directional heads is no longer provisional.

**What it does not close.** These numbers are on validate, which is
contaminated, and post-date the seeding fix so they are not directly
comparable to the figures in ADR 170. The *direction* of the effect and the
failed mechanism prediction are the evidence, not the decimals.

---

## 2026-09-06 — why coverage fails, and the forward log that can finally check

Two pieces of work. The second answers a question the first made askable.

### The forward log exists now (`cscan outcomes`)

DESIGN §7.8 defined an `outcomes` table in Phase 5 and nothing ever wrote
it. It does now: a set-based join from `predictions` to closed `events`
windows, `ON CONFLICT DO NOTHING` so a recorded outcome is never rewritten,
and no tuneable parameter of any kind. **3,482 predictions resolved**, 125
windows still open.

This matters because every other number about this model comes from a split
that has been reused. A prediction recorded before its outcome existed is
the one kind of evidence that cannot be contaminated.

**First reading, and it is not flattering:**

| predicted | n | realised | gap |
|---|---|---|---|
| 0.282 | 244 | 0.430 | **+0.148** |
| 0.371 | 412 | 0.442 | +0.071 |
| 0.396 | 448 | 0.464 | +0.068 |
| 0.474 | 401 | 0.511 | +0.037 |
| 0.596 | 283 | 0.625 | +0.029 |
| 0.758 | 530 | 0.796 | +0.038 |

Realised climbs monotonically 0.430 → 0.796, so **the ranking is real**.
But the model under-predicts in nine of ten bands. The sample's base rate is
0.5658 against validate's 0.516: July–August 2026 was a friendlier tape than
the 2022–23 window the calibration was fitted on, and the model carried the
old base rate forward.

**Also fixed:** ADR 174 claimed the quantile fan "stays in the payload" and
`build_rows` never wrote it — all 4,264 rows had NULL `q05..q95`. The
documentation described code that did not exist. Now written, which is what
lets `outcomes` score a pinball loss at all.

### Which heads fail coverage, and why — the hypothesis was wrong

At six heads the gate reads **25/30 within 5 points**. The five failures
split into two unrelated problems.

**Problem A: the terminal heads are biased high at the middle.**

| head | nominal | coverage | error |
|---|---|---|---|
| `terminal_h5_q0.25` | 0.25 | 0.3273 | +0.0773 |
| `terminal_h5_q0.50` | 0.50 | 0.5576 | +0.0576 |
| `terminal_h10_q0.25` | 0.25 | 0.3311 | +0.0811 |
| `terminal_h10_q0.50` | 0.50 | 0.5644 | +0.0644 |

Over-coverage means the predicted quantile sits **too high** — more
outcomes fall below it than should. The terminal distribution is shifted
up, which is the same defect ADR 172 found from the other side when
`terminal_h5_q50` came back negative out of sample.

Sliced by year, it is almost entirely 2022:

| head | 2022 | 2023 |
|---|---|---|
| `terminal_h5_q0.25` | +0.1188 **MISS** | +0.0360 OK |
| `terminal_h5_q0.50` | +0.1064 **MISS** | +0.0090 OK |
| `terminal_h10_q0.25` | +0.1337 **MISS** | +0.0287 OK |
| `terminal_h10_q0.50` | +0.1182 **MISS** | +0.0108 OK |

**The regime hypothesis was tested and refuted.** The prediction going in
was that the model fails because it cannot see the *market's* trend —
`above_sma200` is the ticker's, not the index's, and the known limitation
measures the train/validate imbalance on a variable the model has no access
to. Splitting validate on SPX above/below its own 200-day SMA:

| head | SPX above | SPX below |
|---|---|---|
| `terminal_h5_q0.25` | +0.0876 | +0.0631 |
| `terminal_h5_q0.50` | +0.0612 | +0.0528 |
| `terminal_h10_q0.25` | +0.0872 | +0.0727 |
| `terminal_h10_q0.50` | +0.0720 | +0.0539 |

**The error is the same size in both regimes.** If the model were blind to
a regime it could otherwise exploit, the two columns would diverge. They do
not. Adding a market-trend feature would not have fixed this.

**What it actually is: train contains no sustained decline at all.**
Fraction of sessions with SPX above its own 200-day SMA, by year:

| 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.738 | 0.603 | 0.960 | 1.000 | 0.976 | 0.742 | 0.806 | 1.000 | 0.809 | 0.873 | 0.755 | 1.000 |

The worst year in train is 2011 at 0.603. **2022 is 0.151.** Nothing in the
training window resembles it. **2008 is 0.000** — an entire year below the
line — and it is excluded because `ingest_start` is 2010.

So this is a *training-data coverage* problem, not a feature problem, and
that also explains why the regime slices agree: a regime feature has almost
nothing to learn from when 90.8% of train is one regime. The fix is more
history, not more columns — and `capitalscan_hist` (11 GB, still on disk)
was built for exactly that and shelved after being evaluated for a
different question.

**Problem B: `peak_h10_q0.75` is a different fault.**

| slice | coverage | error |
|---|---|---|
| 2022 | 0.6785 | −0.0715 MISS |
| 2023 | 0.6927 | −0.0573 MISS |
| SPX above | 0.6854 | −0.0646 MISS |
| SPX below | 0.6859 | −0.0641 MISS |

Uniform across every slice: both years, both regimes. Under-coverage means
the predicted quantile is too **low** — the model under-states how high the
peak gets in the upper-middle of the distribution. This is a shape error in
one head, owes nothing to 2022, and more history will not touch it.

**The trough family passes all ten**, on its first outing. It also shows the
only clean regime asymmetry in the table (+0.025 to +0.056 above the line,
−0.003 to −0.029 below), staying inside tolerance throughout.

---

## 2026-09-08 — entry convention beats everything: fit on `touch`, not `next_open`

The model answers "if I buy at tomorrow's open, how likely is a 3%
favourable excursion in five sessions". Trading off a five-minute poller
notification asks "if I buy near the price I am looking at now". `events`
already carries both as `entry_kind`, so the question is measurable.

### The first comparison was confounded, and the confound was large

A `touch` entry needs a band level to fill at, and stochastic-only signals
have none:

| signal type | train rows | with `entry_price` |
|---|---|---|
| `stoch_overbought` | 46,490 | **0.0%** |
| `stoch_oversold` | 22,528 | **0.0%** |
| every band type | 94,406 | ~100% |

So the touch arm silently dropped **69,018 events, 42% of train**, all of
one kind -- and `stoch_overbought` is both the largest signal type and one
of the weakest. The apparent win could have been "the same model with the
weak signals removed", a population difference wearing an entry-convention
label.

### Controlled, it holds

Three arms. `next_open_bands` is `next_open` restricted to the five band
types, so it matches `touch` row for row (91,898 against 91,893 train,
19,160 validate each).

| field | `next_open_all` | `next_open_bands` | **`touch`** |
|---|---|---|---|
| `p_touch_2` | 0.6051 / +4.05% | 0.5989 / +4.41% | **0.6664 / +10.43%** |
| `p_touch_3` | 0.6353 / +6.41% | 0.6339 / +6.91% | **0.6764 / +11.92%** |
| `p_touch_5` | 0.6859 / +9.70% | 0.6827 / +9.36% | **0.7121 / +14.15%** |
| `p_touch_10` | 0.7274 / +9.20% | 0.7186 / +8.26% | **0.7318 / +11.16%** |
| `p_adverse_3` | 0.5900 / +3.25% | 0.5930 / +3.65% | **0.6737 / +11.69%** |
| `p_adverse_5` | 0.6571 / +5.34% | 0.6475 / +5.01% | **0.6969 / +9.45%** |

**Excluding the stochastic signals changes almost nothing** -- 0.6353 to
0.6339 on `p_touch_3`. The population was not the explanation.

**The entry convention is.** Holding population fixed, `p_touch_3` skill
goes +6.91% to +11.92%, a 73% improvement, and `p_adverse_3` goes +3.65%
to +11.69%, more than tripling. Every field improves and calibration stays
exact (bias +0.0000 throughout).

### Why, and why it should have been expected

A `next_open` label measures a forward window from a price the features
never saw. Between the signal and the fill sits an overnight gap carrying
news, earnings and index moves that nothing in the feature vector predicts.
That gap is noise added to the label, and noise in the label caps
discrimination no matter how good the features are.

Entering at the touch price removes it. The label is measured from the
price the features describe.

**The base rates move the same way**, which is a second reason to prefer
it: `p_touch_3` base rises 0.516 to 0.548 while `p_adverse_3` base falls
0.351 to 0.316. Entering at the signal rather than after the gap is both
more likely to reach the target and less likely to go against you.

### What this means

**The deployed model uses the weaker convention and answers a question the
user does not ask.** Switching is a change to `features._SQL`'s
`entry_kind` filter and a refit -- no new labels, no migration, no new
machinery.

**The cost is population.** `touch` has no stochastic-only rows, so a
touch-trained model cannot score `stoch_overbought` or `stoch_oversold`
signals at all. Those are 42% of events and the weakest of the seven, but
that is a real coverage loss to accept deliberately rather than discover.

**Caveats.** Validate here is 19,160 rather than 34,195, so the estimates
are noisier, and this is still the split that has been examined many times.
The gaps are large enough to survive that, but the forward log remains the
clean test.

---

## 2026-09-07 — the 2D regime tier, and the model has no edge in today's market

`p_touch_3` discrimination by breadth level x breadth trend, both knowable
at prediction time. Validate, n shown per cell.

| breadth level | falling | flat | rising |
|---|---|---|---|
| low <0.40 | 0.669 **+9.6%** n=7214 | 0.653 +6.8% n=1024 | 0.544 +0.5% n=990 |
| mid 0.40-0.55 | 0.641 +6.2% n=9812 | **0.721 +10.5%** n=1368 | 0.534 **−1.3%** n=1175 |
| high 0.55-0.68 | **0.728 +12.3%** n=859 | 0.524 **−3.2%** n=4803 | 0.662 +7.9% n=3913 |
| **vhigh >=0.68** | — | — | **0.515 −0.6% n=3037** |

### The market is in the worst cell in the table

2026-09-01 reads breadth **0.685**, up **+0.110** over 60 sessions. That is
`vhigh >= 0.68` x `rising`: **AUC 0.5154, Brier skill −0.56%**, measured on
3,037 events -- enough to be sure of.

**AUC 0.515 is a coin flip. Negative skill means the base rate beats the
model.** In this regime `p_touch_3` adds nothing over the flat statement
"51.5% of signals touch +3% within five sessions". It cannot rank one name
against another.

This directly contradicts the intuition that a bullish market suits the
model. The signal is mean-reversion on oversold names; when 68% of the
universe is above its 200-day average and climbing, "oversold" mostly means
"an ordinary week" and there is no dislocation to revert.

### An apparent boundary near 0.68, not yet verified

`high 0.55-0.68 x rising` scores **0.6623 (+7.92%, n=3913)** while
`vhigh >=0.68 x rising` scores **0.5154**. Same trend, adjacent level bins,
and the edge vanishes.

**That edge was chosen by hand and has not been tested for robustness.** A
cliff between two neighbouring bins is exactly what an arbitrary cut
produces by chance, so 0.68 must not be treated as a discovered threshold
until AUC has been measured against finer breadth bins. If it survives, it
is directly operational: the model becomes useful again when breadth pulls
back under it.

### Three cells where the model is actively worse than its own base rate

`high x flat` (−3.19%, n=4803), `mid x rising` (−1.30%), `vhigh x rising`
(−0.56%). Together roughly 9,000 of 34,195 validate events. In those, using
the base rate directly beats using the model output.

### What this means for deployment

**Calibration is not the problem and never was.** Bias is +0.000 across
every cell measured earlier: if the page says 62%, roughly 62% resolve up.
The number is honest everywhere.

**Discrimination is the problem, and it is regime-dependent.** Ranking
works when breadth is falling or the universe is already beaten down, and
fails when the market is broadly healthy and rising.

So the deployable product today is a **calibrated frequency, not a
stock-picker**. It can answer "how often does a signal like this resolve
up" and cannot currently answer "which of these ten names is the better
one" in this market.

---

## 2026-09-07 — the deployable finding: the edge lives where breadth is falling

**The reframe that mattered.** Every coverage number in this investigation
is about the quantile fan, and ADR 172 retired those heads. What ships is
`p_touch`. Measuring the shipped quantity in the transition cell gives a
completely different answer from the fan:

| cell | n | base | predicted | bias | skill | AUC |
|---|---|---|---|---|---|---|
| **2022_above (transition)** | 4,166 | 0.514 | 0.515 | **+0.000** | **−0.47%** | **0.5314** |
| 2022_below (bear) | 12,738 | 0.600 | 0.600 | +0.000 | +5.66% | 0.6316 |
| 2023_above (recovery) | 15,796 | 0.438 | 0.446 | +0.008 | +4.59% | 0.6104 |
| ALL | 34,195 | 0.516 | 0.516 | +0.000 | +6.41% | 0.6353 |

**In the transition the probability is perfectly calibrated and completely
uninformative.** Bias +0.000 -- it is not lying. AUC 0.531 -- it cannot
rank. The fan was *biased* there; the probability is not biased at all, it
simply has no discrimination.

**That kills the per-regime calibration idea (BACKLOG 3c).** A reliability
table maps predictions onto realised rates; it cannot manufacture ranking
power that is absent from the model's output. Per-regime tables moved AUC
0.5314 -> 0.5360. The honest cross-year test agrees: fitted on 2023 and
applied to 2022, per-regime Brier 0.2517 against global 0.2540.

### No observable rule isolates the dead zone

`2022_above` is not a usable predicate -- it means "the index was above its
200-day average in a year that turned out to be a bear", and the second
half is not knowable on the day. Measured against state that *is*
observable, the worst cells are 0.547 to 0.584, never the 0.531 of the
target. The dead zone is smeared across several observable states rather
than sitting in one.

### But breadth trend separates the edge cleanly

| breadth now vs 60 sessions ago | n | AUC | skill |
|---|---|---|---|
| falling hard (< −0.15) | 10,606 | **0.6605** | **+8.37%** |
| falling (−0.15 to −0.05) | 7,279 | 0.6414 | +6.57% |
| flat (±0.05) | 7,195 | 0.5832 | +1.50% |
| rising (> +0.05) | 9,115 | 0.5910 | +3.58% |

And by breadth *level*:

| fraction of universe above its 200-day | n | AUC | skill |
|---|---|---|---|
| < 0.35 | 5,600 | 0.6284 | +5.65% |
| 0.35–0.50 | 11,416 | **0.6420** | **+6.90%** |
| 0.50–0.65 | 13,177 | 0.6207 | +5.37% |
| **>= 0.65 (broad health)** | 4,002 | **0.5473** | **+1.51%** |

**The model's edge is concentrated where the market is under stress and
nearly absent when it is calm.** Split on breadth trend alone: falling
gives AUC 0.6574 across 52% of events, not-falling 0.5868 across the rest.

That is a coherent story rather than a curiosity. The signal is
mean-reversion on oversold names. It pays when there is real dislocation
and has little to work with when everything is rising quietly.

### What to do about it, and what not to

**Not suppression.** The best suppression rule found -- index above its
200-day average and down more than 3% from its high -- discards 31% of
predictions to move kept AUC 0.6353 -> 0.6503. The discarded region still
scores 0.5918, so it is throwing away real if weaker signal, and the gain
is small.

**Annotate instead.** Attach a market-regime tier to every prediction and
publish the AUC measured for that tier. That preserves the information,
matches invariant 8's philosophy of shipping the evidence rather than a
verdict, and gives a reader doing manual observation exactly what they need
to weight what they are looking at:

    breadth falling      AUC 0.657   the model's home ground
    breadth flat/rising  AUC 0.587   weak, treat as a weak prior

**For deployment this is the honest headline:** `p_touch` ranks usefully
when breadth is deteriorating and is close to a coin flip when the market
is broadly healthy. It is never *miscalibrated* -- bias is +0.000 in every
cell measured -- so the number itself can be trusted as a long-run
frequency. What varies is how much it separates one name from another.

---

## 2026-09-07 — market-state features: the transition is NOT fixed, but breadth is a net win

Two arms tested against the transition failure located in the correction
below. **Neither fixes it.** One is worth keeping for an unrelated reason,
and a third question got answered by accident.

### Arm 1: index state + breadth — improves the target, wrecks everything else

Five index-state features (`spx_above_sma200`, `spx_dd_252d`,
`spx_sma200_slope`, `spx_days_below_10pct`, `vix_pct_252d`) plus three
breadth features.

| cell | base | +market | +market+breadth |
|---|---|---|---|
| **2022_above** (target) | 0.0778 | 0.0771 | **0.0550** |
| 2022_below | 0.0236 | 0.0425 | 0.0456 |
| 2023_above | **0.0199** | 0.0585 | **0.0608** |
| ALL | **0.0262** | 0.0519 | 0.0516 |
| heads within 5pts | **25/30** | 16/30 | 16/30 |

It buys the target cell (0.0778 -> 0.0550, and `peak_h10_q0.75` from
−0.1022 to −0.0236) and pays by **tripling the error where the model was
best**. 25/30 to 16/30 is far outside run-to-run noise. Early stopping also
fired much sooner (steps 566/417/589 -> 333/323/417), which is what
overfitting onset looks like: five features that are near-constant within
any month, on a model with limited transition examples to anchor them.

**The index features did nothing on their own.** Target cell 0.0778 ->
0.0771. Every bit of the target-cell gain came from breadth. So the
headline hypothesis -- "the model cannot see the *index* turning" -- is not
what carries the signal.

### Arm 2: breadth alone — a better model, and the transition still broken

| cell | base | breadth_only (3) | breadth_2 (2) |
|---|---|---|---|
| **2022_above** (target) | 0.0778 | 0.0758 | **0.0715** |
| 2022_below | **0.0236** | 0.0356 | 0.0377 |
| 2023_above | 0.0199 | 0.0099 | **0.0085** |
| ALL | 0.0262 | 0.0224 | **0.0225** |
| heads within 5pts | 25/30 | **26/30** | **26/30** |

**Overall calibration improves and 2023 error halves** (0.0199 -> 0.0085).
But the target cell barely moves: 0.0778 -> 0.0715, still three times the
tolerance-passing cells and still the reason the gate fails.

**So the two results have to be read together.** Breadth alone is a modest
net win. The transition gain in arm 1 needed the index features *and*
breadth together, and that combination is unusable. There is no version of
this here that fixes the transition without losing more than it gains.

### The conclusion, stated plainly

**The transition failure is not fixed and this line of attack did not
work.** The model can be told what the market is doing; it does not convert
that into a wider distribution at the top without over-widening everywhere
else. Whether that is a capacity problem, a "too few transition-with-bad-
outcome examples" problem, or a genuine limit is not settled by these runs.

**What is worth keeping regardless:** `breadth_ma_above` and
`breadth_mean_dd`, two features computed from `indicators` in 3.7s, which
take 30 heads from 25 passing to 26 and halve the 2023 error. That is a
real improvement on its own terms and does not depend on the transition
story being right.

### A determinism question, answered by accident

The 2026-09-06 entry flagged that two identical fits gave steps
[426, 426, 467] and [521, 512, 469], and raised two candidate causes:
non-determinism, or the intervening label backfill changing train labels.

**The base arm ran twice across these two experiments and gave identical
steps [566, 417, 589] and identical 25/30 both times.** Both runs were
after the label backfill; the differing pair straddled it. That points at
the labels, not the framework — the killed `path backfill` ran
`incomplete_only=False` over 300 tickers and the label pass rewrote 979,828
rows, so train-era values moved underneath the comparison.

Not proof, but the reproducible pair is evidence the seeding fix holds and
the earlier discrepancy had a mundane cause. BACKLOG item 1 can be
downgraded from "every A/B is suspect" to "re-check any A/B whose arms
straddled a label backfill".

---

## 2026-09-07 — CORRECTION: the regime refutation was Simpson's paradox

**The 2026-09-06 entry below claims the market-regime hypothesis was
refuted. That claim is wrong and is retracted here.** The 2026-08-25
analysis, which traced the coverage failures to the absence of any
market-level trend feature, was right.

### What went wrong

The refutation compared coverage with SPX above its own 200-day SMA
(+0.0876) against below (+0.0631), found them similar, and concluded regime
was not the cause. But the two slices are not comparable, because they are
mostly different years:

| slice | 2022 events | 2023 events |
|---|---|---|
| SPX below 200-SMA | 13,131 | 1,542 |
| SPX above 200-SMA | 4,222 | 16,230 |

"Below" is 90% 2022 and "above" is 79% 2023, so the pooled contrast was a
year contrast wearing a regime label. Pooling across a confounder that
moves in the opposite direction to the effect is Simpson's paradox, and it
erased the signal completely.

### The 2x2, measured directly

`terminal_h5_q0.25`, which the pooled view reported as +0.0749 against
+0.0600:

| | SPX above 200-SMA | SPX below 200-SMA |
|---|---|---|
| **2022** | **+0.2364** (n=4,166) | +0.0713 (n=12,738) |
| **2023** | +0.0311 (n=15,796) | −0.0352 (n=1,495, thin) |

**Within 2022 the regime separates by a factor of three**, and it does so
for every family, not just the failing heads:

| head | tau | above | below | gap |
|---|---|---|---|---|
| `terminal_h5` | 0.25 | +0.2364 | +0.0713 | **+0.165** |
| `terminal_h10` | 0.50 | +0.2391 | +0.0730 | **+0.166** |
| `peak_h10` | 0.75 | −0.1022 | −0.0433 | −0.059 |
| `trough_h5` | 0.25 | +0.1272 | +0.0055 | **+0.122** |

**Mean absolute error within 2022: 0.0778 above the line, 0.0236 below.**
Below the line the model is comfortably inside the 5-point tolerance. Above
it, it is three times worse.

**`peak_h10_q0.75` was also mis-described.** The 2026-09-06 entry called it
"uniform across every slice" and therefore regime-independent. It is not:
−0.1022 above against −0.0433 below within 2022. That uniformity was the
same pooling artefact.

### What this actually means

**The model fails during the transition, not during the bear market.** Once
the index is clearly below its 200-day SMA, the per-ticker features have
caught up -- `dd_52w` is large, `rv_pct_252d` is high, `vix_close` is
elevated -- and the model is nearly calibrated. The failure concentrates in
the period when the index is still above its 200-day average while the
decline is already underway, and every per-ticker feature still looks
ordinary.

That is exactly what the 2026-08-25 analysis found from the other
direction: coverage error on `terminal_h5_q25` within 2022 was **+0.118**
for tickers down 0-5% and **+0.039** for tickers down 25%+. Deep-drawdown
events were nearly calibrated; shallow ones were not. Two independent
slices, same conclusion.

**It also explains why reweighting failed.** The 2026-09-06 experiment
upweighted rows with SPX below its 200-day SMA -- which are precisely the
rows the model already handles well (0.0236). It multiplied the easy cases
by 9.82x and left the hard ones alone. The experiment was not a test of the
regime hypothesis at all; it was a test of a mislabelled one.

### The standing conclusion

Of 22 features, three are market-level: `vix_close` (a level),
`spx_ret_1d` (**one day**) and `cofire_count` (same-day breadth). Every
trend feature -- `above_sma200`, `sma200_slope_60`, `dd_52w` -- is
per-ticker. The model cannot see that the *market* is turning until the
individual names have already turned with it.

**The next test is the one 2026-08-25 named and nobody ran**: add
market-level trend features (index against its own 200-day SMA, index
drawdown from its 252-day high, days spent below −10%) and refit. One fit.
The label-shift description from 2026-09-06 remains accurate as a
*description*; this is the mechanism behind it.

### The methodological lesson

Three refutations in this series were published from pooled comparisons.
This one was wrong. **Any slice whose composition differs across the thing
being compared has to be measured as a 2x2**, with cell counts shown, and
that applies to the volatility and grid slices in the same entry -- neither
has been re-checked with the year held fixed.

---

## 2026-09-06 — reweighting is refuted, and fits are not reproducible

### Reweighting decline-regime events makes coverage worse

The label-shift finding split into two readings needing different fixes:
**ratio** (the model sees 89.9% uptrend and learns an uptrend prior, so
reweighting the existing rows fixes it) or **count** (57k decline events is
too few to fit conditional behaviour at all, so only more data fixes it).

Reweighting cannot add information -- the same rows are present either way
-- so it separates them for the price of one fit.

Three arms, decline rows multiplied against the existing cluster weights so
ADR 060's correction survives in each:

| arm | heads failing | mean abs error |
|---|---|---|
| `base` | **4 / 30** | **0.0230** |
| `x3` | 7 / 30 | 0.0267 |
| `balanced` (9.82x) | 6 / 30 | 0.0311 |

**It gets monotonically worse.** The four terminal failures grow rather
than shrink:

| head | base | balanced |
|---|---|---|
| `terminal_h5_q0.25` | +0.0737 | **+0.1018** |
| `terminal_h5_q0.50` | +0.0612 | **+0.0905** |
| `terminal_h10_q0.25` | +0.0770 | **+0.1141** |
| `terminal_h10_q0.50` | +0.0627 | **+0.0913** |

**The prediction written beforehand was wrong.** It said terminal would
shrink by roughly a third with at most one head coming inside tolerance.
Terminal grew by about 40%.

**Why it fails, and it is instructive.** The training *frame* holds only
**14,535 decline-regime events against 143,403 uptrend** — 9.2%, not the
10.1% the raw event table suggested, because the frame drops ETFs, missing
sectors and unlabelled rows. Balancing therefore needs a **9.82x**
multiplier on a small set, which collapses the effective sample: the same
14,535 rows carry half the total mass while supplying no more independent
information. Kish would put the effective count far below the row count.

**This is evidence for count over ratio.** You cannot manufacture
decline-regime information by shouting the same 14,535 rows louder. The
rebuild on extended history (126,252 decline events) is now the justified
test rather than the expensive one, and **reweighting should not be
retried**.

### A caution that applies to every A/B in this project

Two fits of identical code, identical seeds and an identically sized
training frame (157,938 rows) produced different results:

| run | steps | heads failing |
|---|---|---|
| coverage diagnosis | [426, 426, 467] | 5 / 30 |
| reweight `base` arm | [521, 512, 469] | 4 / 30 |

`DEFAULT_SEEDS` is fixed and ADR 173's seeding fix pins cuDNN, so this
should not vary. Two candidate causes and this run cannot separate them:

1. **Genuine non-determinism** the seeding fix did not fully close.
2. **The intervening label backfill changed train labels.** The killed full
   `path backfill` ran `incomplete_only=False` over 300 of 759 tickers,
   recomputing `path` for their whole history, and the label pass then
   rewrote 979,828 rows. Train-era values could have moved.

**Either way, single-run arm comparisons carry unquantified variance**, and
that caveat attaches to tonight's numbers and to every earlier arm result
in this file, including ADR 172's and the arm A/B/C/D comparison. The
reweighting conclusion survives it because the degradation is large and
monotone in the multiplier, but a 0.7pp difference between arms would not.

**The cheap fix is a determinism check**: fit twice with identical
settings, assert the step counts and coverage match. It belongs in the
fast tier as a marker, not as a gate, since it costs a fit.

---

## 2026-09-06 — the coverage failures are label shift, and four other explanations are dead

Five hypotheses, four refuted, one standing. The surviving one explains all
three families with a single mechanism and every sign matches.

### The four that died

| hypothesis | killed by |
|---|---|
| the model cannot see market regime | coverage error is the same size with SPX above its 200-day SMA (+0.0876) as below it (+0.0631) |
| the CRPS grid truncates the peak family | 0.50% of train exceeds the top edge, exactly what a 0.995 span gives; `q0.75` sits at bin 9 of 32 |
| volatility scale | `peak_h10_q0.75` misses in 2022 (`bb_width` 0.664) **and** 2023 (0.409), opposite regimes |
| multi-task interference | measured directly, below |

**The interference test, and a prediction I got half wrong.** The written
prediction before the run was that terminal's +0.06 would "fall by at least
half" when its family trained alone, and that `peak_h10_q0.75` would
"survive largely intact". The second held. The first was badly wrong:

| head | multi-task | single-task | shrinkage |
|---|---|---|---|
| `terminal_h5_q0.50` | +0.0576 | +0.0552 | 4% |
| `terminal_h10_q0.25` | +0.0811 | +0.0752 | 7% |
| `peak_h10_q0.75` | −0.0644 | −0.0549 | 15% |

**5/30 heads fail multi-task; 5/30 fail single-task.** Identical. Mean
absolute error moves 0.0394 → 0.0354 for terminal and 0.0261 → 0.0217 for
peak, and **gets worse** for trough (0.0158 → 0.0181) — that family gains
from sharing. Multi-task learning costs a little and is not the cause of
anything.

Bin resolution was checked too and does not separate the families: the
q25–q75 body spans 3.7 to 5.0 bins for every one of the six, and `trough`
has skew −3.54 and passes all ten while `peak` has +3.78 and fails.

### What it is: the label distribution moved

| quantity | train (2010–21) | validate (2022–23) | shift |
|---|---|---|---|
| `peak_ret_10d` q75 | 0.0539 | 0.0710 | **+32%** |
| `peak_ret_5d` q75 | 0.0382 | 0.0492 | +29% |
| `fwd_ret_5d` q50 | 0.00366 | 0.00074 | **−80%** |
| `trough_ret_5d` q25 | −0.0362 | −0.0456 | +26% deeper |

The model fits train's distribution. Validate's is wider in both directions
and has almost no drift. Every coverage error follows directly, and the
signs are not free parameters — each one is forced:

- **Peak excursions are 32% larger in validate.** The model predicts
  train-sized peaks, so its `q0.75` sits too low, so fewer outcomes fall
  below it. **Under-coverage.** Observed −0.064.
- **Troughs are 26% deeper.** The model predicts train-sized troughs, so
  its `q0.25` sits too high, so more outcomes fall below it.
  **Over-coverage.** Observed +0.030.
- **The median return is 80% lower.** The model predicts train's drift, so
  its `q0.50` sits too high. **Over-coverage.** Observed +0.058.

Three families, three different directions, one cause. Nothing about the
architecture, the objective, the grid or the feature set is implicated.

**Why `trough` still passes and the others do not** is only that its shift
is smaller relative to the 5-point tolerance, not that it is better built.

### The consequence

This is the same finding as the training-window one, arrived at
independently: train (2010–2021) contains no period resembling validate.
Its worst year is 2011 at 0.603 of sessions above the 200-day SMA against
2022's 0.151, and 2008 (0.000) is excluded because `ingest_start` is 2010.

**The fix is more history, and specifically history that contains
declines.** `capitalscan_hist` (11 GB) is still on disk and was built for
exactly this, then shelved after being judged against a different question
— so that negative result does not transfer. This is now the only open
explanation with evidence behind it.

**What would falsify it:** refit on a window containing 2008 and 2000–02
and the coverage errors should shrink toward zero without any change to
the architecture. If they do not, the label-shift story is wrong too.

---

## 2026-09-05 — the adverse half: `p_adverse` ships (ADR 175)

Heads went from four to six, `cscan predict` wrote **4,264 rows across 242
tickers in 10m46s**, and `Prediction.p_adverse_3/5` are populated for the
first time. Both fields had been declared and empty since Phase 5.

### The label decision, which was the whole problem

`events.mae` already existed and was the obvious thing to fit. It is the
wrong target: it measures adverse excursion **until the trade exits**, so
`ExitParams` is inside the label. A head fitted on it would be predicting
"how far against me before *this exit policy* closes the position", and
every sweep of `stop_atr_k` or `target_pct` would silently redefine what
the head was trained to say. Nothing would error; the head would just
degrade whenever a sweep ran.

DESIGN §7.4 already forbade exactly this — *"Training on exit returns would
couple the model to config, forcing a retrain on every stop or target
change"* — written for the terminal family and never applied to the adverse
one, because the adverse one did not exist.

So `trough_ret_{1,2,3,5,10}d` was added as the exact mirror of
`peak_ret_*`:

    m_h = min over t in [1, h] of the entry-anchored return

from `path.adverse`, which is **already side-adjusted in position
convention** (long `(low - entry) / entry`, short `(entry - high) / entry`),
so negative means "against the position" for both sides with no sign fix.

| | |
|---|---|
| backfill | 489,914 rows in 67s |
| peak/trough NULL disagreement | **0** |
| `trough_ret_5d` on the live config | min −0.811, mean −0.0284, max 0.795 |

The zero disagreement is the number that mattered: peak and trough share a
completeness gate, so adding the troughs to `LABEL_COLS` dropped no
additional rows and the training population is unchanged from ADR 174's.

### Three existing guards caught real defects

**1. `FORBIDDEN_COLS` caught a perfect leak.** The troughs went into
`LABEL_COLS` without being added to the forbidden set, which would have
allowed the outcome of a signal to be used as a feature predicting it.
`test_the_labels_are_forbidden_as_features` refused the commit.

**2. `test_events_in_trade_filter` caught an unscoped read.** After
`_touch_labels` was deleted, `latest_signal_date` became the module's only
`events` read and had no `in_trade` predicate. It anchors the lookback
window, so an unfiltered max could sit ahead of the newest scorable event
and shrink the window toward nothing.

**3. The locked model spec refused to describe the wrong architecture.**
`docs/model_spec_adr170.json` now records six heads, and every
`measured_on_validate` and `holdout` figure in it is explicitly marked as
describing the **four**-head model, since none of them were re-measured.

### A sanity check that is not a validation

Sorting the written predictions by `p_adverse_3` and looking at what
actually happened:

| `p_adverse_3` | n | realised mean trough | realised rate |
|---|---|---|---|
| 0.229 | 585 | −2.17% | 0.297 |
| 0.259 | 438 | −2.38% | 0.326 |
| 0.278 | 426 | −2.41% | 0.338 |
| 0.316 | 402 | −2.47% | 0.353 |
| 0.335 | 343 | −2.97% | 0.391 |
| 0.351 | 300 | −3.45% | 0.463 |
| 0.395 | 288 | −4.14% | 0.521 |
| 0.418 | 309 | −3.78% | 0.479 |
| 0.463 | 372 | −4.52% | 0.538 |
| 0.524 | 676 | −6.23% | 0.660 |

Monotone in both columns but for one inversion at 0.418, and the spread is
wide: the top band's realised trough is nearly three times the bottom's.

**This is not an out-of-sample result and must not be quoted as one.**
Those rows are holdout-dated, and ADR 174's own rule is that predicting on
holdout rows is fine while *scoring* them is what spends the budget. The
budget was already exhausted by ADR 172, so nothing further was spent —
but the numbers above are a sanity check that the head is wired up the
right way round, not evidence of generalisation. A clean measurement needs
the forward log.

### What is still missing

`p_adverse_*` is **not** `P(stop)`. A trade can reach its target before it
reaches its stop, so the two are not independent and

    P(stop) != P(trough_ret_5d <= stop)

`research.predict.expected_net_return` is written and takes both
probabilities from its caller precisely so it cannot pretend otherwise.
Nothing in the serving path calls it. The ordering is already in `path`, so
closing this is a measurement over existing rows. → `BACKLOG.md`

---

## 2026-09-05 — `p_touch` shipped: the second checkpoint (ADR 174)

`cscan predict` wrote **3,604 predictions across 242 tickers in 9m41s**, and
`handlers.predict` returned a `Prediction` instead of `NotFound` for the
first time since Phase 5. No model was trained for this. `touched_3pct` is
exactly `peak_ret_5d >= 0.03`, so `distributions.exceedance` on the peak
head the dispersion model already fits *is* `Prediction.p_touch_3`.

### The shipped calibration table

Ten equal-mass buckets, isotonic-pooled, fitted on validate (157,938 train
rows, 34,195 calibration rows).

| bucket | rows | `p_touch_3` | interval | `n_eff` | `p_touch_2` | `p_touch_5` | `p_touch_10` |
|---|---|---|---|---|---|---|---|
| b0 | 246 | 0.285 | 0.269–0.303 | 2658 | 0.451 | 0.097 | 0.007 |
| b1 | 419 | 0.376 | 0.357–0.395 | 2499 | 0.451 | 0.097 | 0.007 |
| b2 | 453 | 0.408 | 0.388–0.427 | 2448 | 0.546 | 0.097 | 0.007 |
| b3 | 437 | 0.470 | 0.450–0.490 | 2413 | 0.581 | 0.156 | 0.007 |
| b4 | 374 | 0.503 | 0.483–0.523 | 2329 | 0.629 | 0.176 | 0.019 |
| b5 | 346 | 0.507 | 0.487–0.528 | 2317 | 0.646 | 0.228 | 0.025 |
| b6 | 292 | 0.559 | 0.539–0.579 | 2355 | 0.650 | 0.270 | 0.036 |
| b7 | 324 | 0.593 | 0.574–0.613 | 2406 | 0.690 | 0.315 | 0.047 |
| b8 | 237 | 0.649 | 0.630–0.668 | 2335 | 0.714 | 0.360 | 0.099 |
| b9 | 476 | 0.750 | 0.732–0.766 | 2479 | 0.736 | 0.450 | 0.125 |

Monotone across all ten by construction, and **0.285 to 0.750 against a
0.516 base rate** — which independently reproduces the 0.284–0.755 range
measured the day before through a completely different code path
(`p_touch.py`, no calibration layer). Two instruments, one answer.

All 3,604 rows satisfy `ci_low <= p_touch_3 <= ci_high`. Exactly **10
distinct values** of `p_touch_3` exist, which is the design working rather
than a bug: the published probability is piecewise constant because
interpolating between bucket centres would let a point estimate fall
outside its own interval.

### Three defects the shipping work exposed

**1. `run_id` was declared `bigint`.** All thirteen other tables that carry
it use `text`, as does `runs.run_id`. Caught before the first write.

**2. `n_eff` came out larger than `n`**, which is impossible for Kish.
After pool-adjacent-violators merges buckets, the code was reporting the
merged block's effective count beside a single bucket's row count — two
populations on one record. Both now pool. Found by an assertion written
because the relationship *should* be an invariant, not because anything
looked wrong.

**3. The screener views joined `predictions` without `config_hash`.** Events
are filtered to the live generation by the GUC and predictions were not, so
a prediction from an earlier generation would have attached to a current
event and displayed as current. It had never fired because the table had
always been empty; it would have fired on the first sweep.

### The key was wrong, and the loud failure hid a quiet one

The first real write died with `ON CONFLICT DO UPDATE command cannot affect
row a second time`. **A ticker can fire twice in one day, and the two can be
opposite sides.** Fourteen ticker-days in two months do:

| ticker | date | signal | side | `p_touch_3` |
|---|---|---|---|---|
| BNS | 2026-08-25 | `bb_upper_touch` | short | 0.408 |
| BNS | 2026-08-25 | `stoch_oversold` | long | 0.470 |

The obvious repair — deduplicate, keep one row per ticker-day — would have
passed every test and been wrong. `p_touch` is the probability of a
favourable excursion *for the side the signal assigned*, so the screener
would have rendered BNS's long row beside the short's 0.408. A number
confidently about the opposite trade is worse than no number, and nothing
on screen distinguishes them.

`predictions` now keys on `event_id` (migration `e7b4c92f1a08`) and both
views join on it. The crash was the good outcome here: a dedupe rule would
have shipped silently.

### What this does not claim

**No directional call.** ADR 172 retired the directional heads and they
stay retired; `q50` is negative out of sample and no surface displays it.

**The intervals are a lower bound on the uncertainty.** They are fitted on
validate, which has been scored repeatedly across many architectures, and
the holdout was spent under ADR 172. Every surface that renders a
probability renders that caveat with it. A clean refit needs data never
used for selection, which the forward log accumulates at ~15k events a
month.

---

## 2026-09-05 — The target was the problem: `p_touch` works, the median never could

Session 25 closed with the directional heads retired and a 0.281% ceiling on
what `signal_type` could buy. This asks a different question: was the
*target* wrong rather than the features?

### 1. `p_touch` works, and it needed no new model

`touched_3pct` is **exactly** `peak_ret_5d >= 0.03` -- agreement 1.000 on
163,424 train events. So `distributions.exceedance(peak_pmf, grid, 0.03)`
*is* the `Prediction.p_touch_3` the contract has asked for since Phase 5.
Read off the already-fitted peak head, no retraining:

| target | threshold | base rate | Brier skill | AUC |
|---|---|---|---|---|
| `p_touch_2` | 2% | 0.652 | +3.15% | 0.607 |
| `p_touch_3` | 3% | 0.516 | +5.54% | 0.638 |
| `p_touch_5` | 5% | 0.298 | **+9.33%** | **0.689** |
| `p_touch_10` | 10% | 0.071 | +4.32% | **0.771** |

**AUC rises with the threshold.** The bigger the move asked about, the
better the model discriminates.

**Reliability of `p_touch_3`, by predicted decile** -- the table that
matters for anything shown to a reader:

| decile | predicted | realised | gap |
|---|---|---|---|
| 0 | 0.213 | 0.284 | +0.071 |
| 3 | 0.382 | 0.469 | +0.087 |
| 6 | 0.540 | 0.562 | +0.021 |
| 9 | 0.742 | 0.755 | +0.013 |

**Monotone across all ten deciles.** Top decile realises **0.755** against
the bottom's **0.284**, base rate 0.516 -- a 2.7x separation. Slightly
under-confident at the low end, near-exact at the high end.

**The same fitted model scores −0.72% on the median forward return.** The
model was never the problem; the gate was reading the one quantity these
features cannot produce.

### 2. Signal-to-noise by target, which explains everything above

| target | spread of per-`signal_type` means | sd | SNR |
|---|---|---|---|
| `fwd_ret_5d` demeaned | 0.0010 | 0.0381 | **0.024** |
| `fwd_ret_5d` | 0.0041 | 0.0411 | 0.100 |
| `net_ret` | 0.0062 | 0.0358 | 0.173 |
| `touched_5pct` | 0.1373 | 0.3704 | 0.371 |
| `mfe` | 0.0105 | 0.0277 | 0.378 |
| **`touched_3pct`** | 0.1859 | 0.4729 | **0.393** |

`touched_3pct` carries **4x** the signal-to-noise of the median return, on
identical features and events.

`net_ret` is the better *continuous* target: side-adjusted (longs +0.233%,
shorts −0.175%) and it includes the exits, giving 1.7x the SNR of
`fwd_ret_5d` and a ceiling of +0.318% against +0.281%.

### 3. Market-demeaning destroys the signal, and that is informative

Subtracting each `signal_date`'s cross-sectional mean from `fwd_ret_5d`:
sd falls 4.66% -> 3.81%, but **SNR falls 0.100 -> 0.024** and the
`signal_type` ceiling collapses from +0.281% to **+0.003%**.

**The signal is the market move.** When many names fire together and the
market bounces, they all share that bounce; demeaning subtracts exactly
what is being predicted. **This is a market-timing signal, not a
stock-selection one**, and it therefore cannot be run market-neutral.

### 4. Sector-relative position is real, and points the opposite way to reversion

`rel_dd` = this ticker's `dd_52w` minus the median `dd_52w` of its sector
that day. Known at signal time, no look-ahead:

| `rel_dd` quintile | vs sector | `net_ret` | P(touch 5%) |
|---|---|---|---|
| 0 (much worse than peers) | −13.0% | **−0.165%** | 0.187 |
| 2 (in line) | −3.7% | −0.016% | **0.138** |
| 4 (better than peers) | +5.3% | **+0.166%** | 0.223 |

**`net_ret` is monotone**: the name doing *especially* badly against its
sector keeps doing badly. That is relative-strength **momentum**, not
reversion -- "everyone is down but this one is down more" is a reason to
avoid, not to buy. **P(touch 5%) is U-shaped**: unusual in either direction
predicts a bigger move.

It is genuine but weak information -- `rel_dd` correlates with `mfe` at
**+0.045** against raw `dd_52w`'s **+0.236**, the same dilution
market-demeaning showed.

### 5. Combined beats individual, but only on calibration

Four arms, scored on `p_touch`:

| arm | t3 skill | t5 skill | t10 skill | t3 AUC | t5 AUC | t10 AUC |
|---|---|---|---|---|---|---|
| A base (23 feat, 4 tasks) | +5.54% | +9.33% | +9.24% | 0.6379 | 0.6889 | 0.7341 |
| B +sector (25 feat) | +5.97% | +9.49% | +9.35% | 0.6403 | 0.6887 | 0.7309 |
| C +tasks (`net_ret`, `mae`) | +5.47% | +9.28% | +9.45% | 0.6383 | 0.6868 | 0.7328 |
| **D both** | **+6.22%** | **+9.63%** | **+9.46%** | 0.6411 | 0.6883 | 0.7342 |

**D wins on all three thresholds and the two additions do not interfere**,
which was the live risk on ~8,000 effective samples.

**But AUC is flat everywhere** -- 0.6379 -> 0.6411, 0.6889 -> 0.6883,
0.7341 -> 0.7342. The model is not discriminating better; it is calibrated
slightly better. For a page that displays a probability that is worth
having, and it is not new predictive power.

**Two predictions written before the run were wrong.** C (multi-task) was
expected to help most and was the weakest; D was expected to risk
interference and did not.

**Arm A reproduced `p_touch.py` to four decimals** (t3 AUC 0.6379, t5
0.6889), confirming the 2026-09-04 seeding fix: identical inputs now give
identical outputs. The remaining unmeasured quantity is how much a
*different* seed triple would move these, so the ~0.7pp skill differences
are reproducible but not yet shown to exceed seed choice.

### What this changes

**The shippable product is a probability, not a fan midpoint.**
`p_touch_2/3/5/10` are calibrated, monotone, and already in the
`Prediction` contract. `p_adverse_*` needs an MAE head, which `mae` on
`events` already supports -- and that is the missing half of an expected
value:

    E[net_ret] ~ P(target) x +5.30%  +  P(stop) x −4.38%  +  P(timeout) x −0.05%

measured from 163,424 train exits.

---

## 2026-09-08 — the rolling-window test is invalid as run, and the reason is worth more than the test

ADR 179's cheapest check: does a rolling training window close the coverage
gate the fixed window fails on 2022? Three arms, same architecture, same
seeds, `scripts/rolling_window_test.py`.

### What it printed

| arm | train | validate | heads within 5% | mean abs err | steps |
|---|---:|---:|---:|---:|---|
| `fixed` | 91,546 (2010-03-31..2021-12-31) | 19,141 (..2023-12-29) | 26/30 | 0.0307 | **[776, 909, 591]** |
| `roll5` | 70,317 (2021-01-01..2025-12-31) | 11,596 (..2026-09-04) | 26/30 | 0.0293 | **[300, 300, 300]** |
| `roll5_purge` | 70,118 (same, 10d embargo) | 11,596 | 26/30 | 0.0319 | **[300, 300, 300]** |

The four heads `fixed` fails looked transformed:

| head | fixed | roll5 | roll5_purge |
|---|---:|---:|---:|
| `terminal_h5` q0.25 | +0.0836 | +0.0302 | +0.0306 |
| `terminal_h5` q0.50 | +0.0625 | +0.0035 | −0.0001 |
| `terminal_h10` q0.25 | +0.0886 | +0.0234 | +0.0209 |
| `terminal_h10` q0.50 | +0.0669 | +0.0145 | +0.0089 |

**Do not read that table as a result.** `steps [300, 300, 300]`, identical
across three independent seeds, is not a coincidence and not a cap.

### `300` is `DEFAULT_STEPS`, the fallback

`neural.fit` selects its step count as `median(picks) if picks else
DEFAULT_STEPS`, and `picks` is filled from the inner walk-forward ladder.
Counting folds directly, no fitting:

```
fixed        train 91,546   folds built 7   sizes [(22170, 5326), (27698, 5549), ...]
roll5        train 70,317   folds built 0   sizes []
roll5_purge  train 70,118   folds built 0   sizes []
```

Both rolling arms built **zero folds** and fell through to a hardcoded 300.

`core.folds.walk_forward_folds` needs `DEFAULT_MIN_TRAIN_YEARS = 5` of
training before its first validation year, so the window must *exceed* five
years to hold even one fold:

```
5-year window (2021..2025): 0 folds
6-year window (2020..2025): 1 fold
7-year window (2019..2025): 2 folds
```

ADR 179 specified five. It is one year short of being able to select its own
step count, and `walk_forward_folds` returning `()` is deliberate and
documented — a single fold is not cross-validation.

### So the comparison measures training length, not the window

The rolling arms trained 300 steps against the fixed arm's 776/909/591:
roughly **2.5x less**, chosen by fallback rather than by data. All four
"improved" heads failed in the **over**-coverage direction, which is what a
shorter, less-converged fit produces — a wider fan covers more. The
improvement is fully confounded with under-training and cannot be
attributed to the window.

`purge effect: 0.0293 -> 0.0319 (no leak detected)` is equally void: both
arms trained an unselected 300 steps, so it compares two fallbacks.

### What was fixed

`neural.fit` now raises on an empty ladder instead of falling through.
A fallback indistinguishable from a selection turns a broken experiment into
a plausible-looking result, and the `steps` field reported the same number
either way. `DEFAULT_STEPS` still covers the narrower case of a ladder that
ran but degenerated.

### To re-run

`scripts/rolling_window_test.py` now carries the seven-year window
(2019-01-01..2025-12-31, two folds) and prints a loud warning if every seed
still lands on `DEFAULT_STEPS`. Say plainly that two folds against seven is
a thin ladder. The like-for-like
caveat in `rolling.py`'s docstring still stands on top of that: the arms
validate on different years, so a lower error could mean 2026 was easier.

**No conclusion is recorded about rolling windows.** The question ADR 179
asks is still open.

---

## 2026-09-08 — the model ranks well and its level is wrong, and the reason is not the model

The question behind this: are the predictions workable for manual
observation backtesting? Measured on the forward log, restricted to the
4,020 resolved in-population rows ADR 180 leaves standing.

### Ranking: reliable

Eight equal-ish buckets of `p_touch_3` against the realised `touched_3`:

| bucket | n | predicted | actual | 95% CI on actual | shipped value inside? |
|---:|---:|---:|---:|---:|---|
| 0 | 308 | 0.285 | 0.416 | [0.362, 0.471] | **no, too low** |
| 1 | 279 | 0.371 | 0.444 | [0.387, 0.503] | **no, too low** |
| 2 | 717 | 0.404 | 0.449 | [0.413, 0.486] | **no, too low** |
| 3 | 1,083 | 0.488 | 0.512 | [0.483, 0.542] | yes |
| 4 | 681 | 0.569 | 0.604 | [0.566, 0.640] | yes |
| 5 | 347 | 0.643 | 0.700 | [0.650, 0.746] | **no, too low** |
| 6 | 180 | 0.713 | 0.789 | [0.724, 0.842] | **no, too low** |
| 7 | 425 | 0.781 | 0.871 | [0.835, 0.899] | **no, too low** |

The actual rate is **monotone across all eight buckets**, 41.6% to 87.1%.
Nothing crosses. As an ordering of which signals are more likely to reach
+3%, the model works.

### Level: systematically low, in six of eight buckets

The shipped probability falls outside the bucket's own 95% Wilson interval
six times, and always on the same side. That is not sampling noise, and it
is the reason the pooled gap is −5.4pp.

### The cause is a non-stationary base rate, not a broken model

The 3% touch rate by split, same population, same `entry_kind`:

| split | period | n | touch rate |
|---|---|---:|---:|
| train | 2010-03-31..2021-12-31 | 94,401 | 35.1% |
| **validate** — where ADR 174 fits the reliability tables | 2022-01-03..2023-12-29 | 19,624 | **43.2%** |
| holdout | 2024-01-02..2026-08-28 | 46,324 | 44.1% |
| forward log | Aug-Sep 2026 | 4,020 | **57.1%** |

And by month over the last year:

```
2025-09 0.374   2025-12 0.366   2026-03 0.544   2026-06 0.539
2025-10 0.514   2026-01 0.488   2026-04 0.408   2026-07 0.650
2025-11 0.561   2026-02 0.520   2026-05 0.495   2026-08 0.505
```

**The month-to-month swing is 36.5% to 65.0%, and the twelve-month mean is
about 49.5% against the calibration era's 43.2%.** The isotonic tables are
anchored to a base rate that has since moved and keeps moving.

### What this means for using the numbers

The base rate's month-to-month variation, roughly ±14 points, is **larger
than the model's whole discriminating skill** — Brier skill 0.079 against
that same base rate. So:

- **Rank with it.** The ordering held across all eight buckets and is what
  the skill score is actually measuring.
- **Do not read the level as a probability.** In a rising market it
  understates; in a falling one it will overstate by the same mechanism,
  and nothing in the current output flags which regime you are in.
- The correct comparison for any signal is against **the same month's**
  realised rate, not against the shipped number.

### What is deliberately not done about it

Recalibrating on the forward log would fix the level and destroy the only
clean evidence the project has. ADR 179 forbids it, and this measurement is
the reason that rule is absolute rather than a default: the moment the
forward log is trained on, tables like the one above stop meaning anything.

The legitimate fix is ADR 179's rolling refit, which moves the calibration
window forward with the data. That test is still open — see the retraction
above.

---

## 2026-09-08 — ADR 179 answered: **no rolling window**, and the coverage gate has been guarding the wrong family

Re-run at seven years with a real ladder (`scripts/rolling_window_test.py`).
The five-year run was void — see the retraction above. This one selects its
step counts properly (`[244, 323, 244]`, varied across seeds, against the
void run's three identical fallbacks) and trains on 91,379 rows against the
fixed arm's 91,546, a 0.2% difference. Finally like-for-like.

Run twice. **Identical to four decimals across all three arms and all nine
step counts**, so the fits are deterministic and nothing below is seed luck.

### The aggregate says "slightly worse" and is nearly uninformative

| arm | train | steps | heads pass | mean abs err |
|---|---:|---|---:|---:|
| `fixed` | 91,546 | [776, 909, 591] | 26/30 | 0.0307 |
| `roll7` | 91,379 | [244, 323, 244] | 24/30 | 0.0311 |
| `roll7_purge` | 91,180 | [243, 322, 322] | 24/30 | 0.0327 |

`purge effect: 0.0311 -> 0.0327`, no leak detected.

### Split by task family it is not marginal, it is an inversion

| family | shipped as | `fixed` | `roll7` | `roll7_purge` |
|---|---|---|---|---|
| **peak** | `p_touch_2/3/5/10` | **10/10** (0.0225) | 6/10 (0.0370) | 6/10 (0.0426) |
| **trough** | `p_adverse_3/5` | **10/10** (0.0257) | 8/10 (0.0286) | 8/10 (0.0307) |
| terminal | **nothing displays it** | 6/10 (0.0440) | **10/10** (0.0278) | **10/10** (0.0248) |

Rolling takes `terminal` from 6/10 to 10/10 and `peak` from 10/10 to 6/10.
The six heads it breaks and the four it fixes are not scattered:

```
BREAKS   peak_h5  q0.50  -0.0114 -> -0.0638      FIXES  terminal_h5  q0.25  +0.0836 -> +0.0410
         peak_h5  q0.75  -0.0331 -> -0.0670             terminal_h5  q0.50  +0.0625 -> +0.0186
         peak_h10 q0.50  -0.0207 -> -0.0575             terminal_h10 q0.25  +0.0886 -> +0.0443
         peak_h10 q0.75  -0.0488 -> -0.0615             terminal_h10 q0.50  +0.0669 -> +0.0258
         trough_h10 q0.25 +0.0459 -> +0.0602
         trough_h10 q0.50 +0.0437 -> +0.0529
```

The signs are consistent within family. `peak` errors are negative and get
more so; `trough` errors are positive and get more so. Coverage below `tau`
means the quantile sits too high, so under a rolling window the model
predicts **larger favorable extremes and shallower adverse ones** — the
2019-2025 window is dominated by rising markets and teaches exactly that.
`terminal` improves for the same reason: recent data matches the recent
base rate for net realised return.

### The decision

**Do not adopt a rolling window.** Every shipped probability reads `peak` or
`trough` (`HEADLINE = p_touch_3`, family `peak`). The `terminal` head backs
only `q05..q95`, which ADR 172 established is negative out of sample and
which **no surface displays**. Rolling improves the family nobody sees and
degrades both families the product ships.

The aggregate hid this completely: 26/30 against 24/30 reads as a marginal
loss when it is a total inversion of which family works.

### The bigger finding: the gate has been watching the wrong family

**All four heads the fixed arm fails are `terminal` heads.** The coverage
failure that drove five hypotheses, four refutations, this ADR, and two
22-minute runs is a failure in the one family the product does not display.
`peak` and `trough` are at **10/10 and 10/10** under the shipped
configuration.

This does not make the work wasted — a miscalibrated head is worth knowing
about, and the diagnostics that came out of it are real. It does mean the
priority was wrong, and that any future coverage work should weight by
whether a head reaches a surface.

**It also does not explain the live calibration bias.** That is measured on
`p_touch_3`, a `peak` head, against the forward log — a different question
from the coverage gate, and still open. Its cause is the non-stationary base
rate documented above, and the rolling window is now ruled out as the fix.

### The caveat that still stands

The arms validate on different years, so "rolling degrades `peak`" could in
part be "2026 peaks are harder to calibrate than 2022-2023 peaks". What the
year confound cannot easily explain is the *structure*: a clean inversion
between the displayed and undisplayed families, with consistent signs inside
each. Read the direction as established and the magnitude as approximate.

---

## 2026-09-09 — the calibration miss count depends on the partition
### Correction, 2026-09-09: the miss count depends on the partition

This ADR and `RESULTS.md` said **six of eight** bands miss their own
interval, and that the realised rate is **monotone across all eight**. Both
came from equal-**width** buckets. The shipped page uses equal-**count**
(`ntile(8)`), which is the better partition and gives different numbers:

```
band  n     stated  observed  95% range        verdict
1     503   0.319   0.439     [0.397, 0.483]   understates
2     503   0.388   0.443     [0.401, 0.487]   understates
3     503   0.444   0.429     [0.387, 0.473]   ok
4     503   0.478   0.525     [0.481, 0.568]   understates (by 0.3pp)
5     502   0.514   0.542     [0.498, 0.585]   ok
6     502   0.578   0.606     [0.562, 0.647]   ok
7     502   0.650   0.727     [0.686, 0.764]   understates
8     502   0.773   0.857     [0.823, 0.885]   understates
```

**Four of eight, not six**, and band 4 sits 0.3pp from its edge — close
enough that rounding the inputs to four decimals flips it to five. The page
computes at full precision and reports four.

**And the ordering is not perfectly monotone.** Band 3 realises 42.9%
against band 2's 44.3%. That inversion is 1.4pp between two bands whose
intervals overlap almost entirely ([0.401, 0.487] against [0.387, 0.473]),
so it is not evidence of a real crossing — but "monotone across all eight,
nothing crosses" was a stronger claim than the data supports under the
shipped partition, and it should not have been written as though the
bucketing were incidental to it.

**What survives all three partitions**, and is the finding: the trend rises
strongly and consistently, from roughly 44% at the bottom band to 86% at the
top, while the stated chance understates in most bands and never
meaningfully overstates. Rank with it; do not read the level.

The shipped page (`/model`, `web/lib/reliability.ts`) uses equal-count
and reports four. `docs/DECISIONS.md` ADR 182 carries the same correction.

---

# 2026-09-09 (evening): a coercion function's `str()` fallback, and what it hid

## The finding

`db_io.json_safe` stored every nested dict as a Python repr string for two
weeks, and nothing anywhere reported it.

```
jsonb_typeof(state_json)                    -> object    correct
jsonb_typeof(state_json->'bear_reversal')   -> string    WRONG
jsonb_typeof(state_json->'bull_reversal')   -> string    WRONG
jsonb_typeof(state_json->'bands')           -> string    WRONG
```

The function handles scalars and ends in `return str(value)`. `append`
routes every dict-valued field through `json_safe_payload`, which walks the
**top** level and calls `json_safe` on each value — so the column stayed a
valid JSONB object and its children became
`"{'above_band': True, 'confirmed': False, 'band_gap': -24.049838}"`.

**Four layers each declined to complain**, and that is the finding rather
than the missing branch:

- a fallback that stringifies anything cannot fail
- JSONB accepts a string as a legal value
- `->>` against a JSON string returns NULL, not an error
- the tests asserted key presence, which a repr string satisfies

It surfaced to the reader as *"no reversal fired today"* — indistinguishable
from a quiet market. **A failure that renders as a plausible absence has no
reporter.**

## Scope, measured

Boundary exact: 2026-08-25 and earlier are objects, 2026-08-26 onward are
strings. 1,871 broken against 544 correct. The two COPY-path commits sitting
on that boundary (`bd8cbc5`, `f63a449`) were the obvious suspects and both
were innocent — the same day's `bar_rejects` date fix introduced
`json_safe`.

| column | broken values |
|---|---:|
| `signal_reports.state_json` (`bands`, both reversal blocks) | 5,613 across 1,871 rows |
| `signal_reports.call_overlay_json` (`strikes` + nested `payoff_at_reach`) | 1,042 |
| `runs.params` (`config` — the full resolved config of 106 backtests) | 106 |
| `bar_rejects.payload` | 0 |

Backfilled both stores: **6,761 values on research, 6,672 on serving, 0
parse failures**, ~5s each. Parsed with `ast.literal_eval` rather than
recomputed — the reversal blocks are pure functions of `(price, day_open,
bands)` and all three are in the row, but a recompute would paper over any
case where today's rule disagrees with the rule that ran that morning.

Recovered, verified through the view's own casts: **2,415 of 2,415** bear
blocks readable, 2,272 bull, **68 bull-confirmed and 56 bear-confirmed**
reversals that had been invisible.

## What the repair then exposed

ADR 144's bull reversal had been computed on every poll tick since
2026-08-21 and projected nowhere. Four columns added to `v_screen_live`, one
badge component rendering both sides so they cannot drift.

## Two things measured that changed the plan

**1. The badge freezes at fire time.** `_already_fired` writes one
`signal_reports` row per (ticker, signal_type, day), so the reversal state
is never revisited. EXPE fired once at 09:46 ET at 265.12 against a 266.95
open — below its band, still below its open. It crossed later and nothing
re-evaluated it, so the page shows the near-miss and not the close. **This
is why EXPE still does not display a confirmed bull reversal**, and it
affects the bear side identically. Three candidate fixes with real
trade-offs; in `BACKLOG.md` pending a decision.

**2. Deploying the natural-key writer to the Pi would have broken the
page.** `predictions_natural_key` is not UNIQUE, and `jobs/predict.py`
upserts on `event_id` while `v_screen_live` matches on the natural key.

Measured on serving rather than reasoned about: backfilling the Pi's 472
missing keys inside a transaction took the view from **163 rows to 264** for
2026-09-09 — 101 signals rendered twice — then rolled back. After migration
`a7c2e9f4b105` the same simulated backfill leaves it at 163.

The two prediction sets are complementary, which is why neither could be
deleted: serving carries a three-year subset (ADR 137), so a
research-origin prediction's `event_id` resolves **0 of 498** times, while
the Pi reads serving's own events and resolves **472 of 472** with no
natural key. One is joinable only by key; the other is the only one that
knows which event it is about.

## Corrections to what this session believed earlier

Recorded because the pattern matters more than the individual errors.

- **The sync was reported still running at 15:30 and had finished** at
  18:11:35, ok, 2h48m55s, 12,551,450 rows.
- **PRs #61 and #62 were reported unmerged and were both merged.**
- **The 498 serving predictions were reported as NULL-keyed and are the
  keyed ones.** 498 have the key (synced), 472 do not (Pi-written). Inverted.
- **`event_id` was reported not to resolve on serving for the Pi's rows.**
  It resolves for all 472 of them. It is the *synced* rows whose `event_id`
  resolves for none.
- I suspected two COPY commits for the JSON bug on timing alone. Both
  innocent.
- I ran `cscan db migrate` while the sync was still running, against the
  standing rule. `CREATE OR REPLACE VIEW` locks only the view and it
  completed instantly, but the rule existed and I should have said so first.

## Gates

All four whole-repo, plus the bundler: `ruff check .`, `ruff format
--check .`, `uv run mypy` (321 files), 3,093 tests at 95.96% core coverage,
580 web tests, `tsc --noEmit`, `next build`.

`test_json_safe.py` was checked against the defect rather than only against
the fix: **10 of its 11 tests fail** with the recursion branch removed. The
eleventh is the `str()` fallback test, which should pass in both.

One unexplained result, recorded rather than dismissed:
`test_stop_exits_land_at_or_beyond_the_stop_level` failed once in a combined
run and would not reproduce across three subsequent runs including the
identical command. `TESTS.md` §3 names the exit invariants as load-bearing,
so it is in `BACKLOG.md` with the evidence to collect next time.

## The rule this leaves behind

**A coercion function whose fallback is `str()` needs a test per container
type, not per scalar type.** Every scalar was covered. The gap was a shape
nobody enumerated, and the fallback guaranteed it would never announce
itself.

## Deploy and verification, same evening

PR #63 merged as `52fd612`; the Pi pulled it, built (exit 0, `BUILD_ID`
`Qrl3QIrkoE_2AOAeupI9S`), and restarted as three separate steps.

**The bull reversal is live.** The home page serves 200 and renders **7 ↑
and 2 ↓** live-reversal badges, with tooltips reading "below the band and
above today's open". Before tonight that column was empty on every row for
two weeks.

**Pi live scoring: 498 predictions in 13.5s**, from the artifact, on a
Raspberry Pi with no torch installed.

**The duplication prediction was confirmed in production.** After the Pi
scored, **498 natural keys carry more than one row** — exactly the collision
measured earlier in a rolled-back transaction. `v_screen_live` returns
**163 rows and 163 distinct signals** regardless, because migration
`a7c2e9f4b105` landed first. Without it the page would have been showing
~264 rows tonight with 101 signals doubled.

**Coverage, verified by joining the way the view joins** rather than by
counting rows — counting is what hid the original natural-key bug:

| signal_type | rows | with prediction |
|---|---:|---:|
| `bb_lower_touch` | 43 | 43 |
| `confluence_low` | 31 | 31 |
| `bb_upper_touch` | 27 | 27 |
| `confluence_high` | 7 | 7 |
| `bear_close_above_upper` | 2 | 2 |
| `stoch_oversold` | 32 | **0** |
| `stoch_overbought` | 21 | **0** |

**Every trained type is at 100%.** The two at zero are exactly the pair ADR
180 excluded for having no training rows, so the 53 uncovered signals are
the filter working rather than a gap.

## `wivie` staged

Dump transferred and verified by **SHA256 on both sides**
(`a68e7434…8f4fdce8`), not by size alone. The `scp exit: 0` printed in the
same command was meaningless — it captured `tail`'s exit code, the identical
trap written up in `TIMINGS.md` an hour earlier. The checksum is the
instrument that actually proves the transfer.

**Restored into `capitalscan_stage`, not over `capitalscan`.** The plan
called for `--clean --if-exists`, and `wivie` turned out to already hold an
18 GB staged copy from 2026-09-01 with real data (52.8M `path` rows, 13.3M
events). Overwriting it unattended would have left no fallback if the
multi-hour restore died midway, and since nothing repoints at either
database under the no-migrate constraint, a second database costs only disk
— of which `wivie` has 389 GB. The 2026-09-01 copy survives for the user to
retire deliberately.

### The stage carried the bug forward

`pg_restore` finished `EXIT=0` with an empty log, 26 GB, and the row counts
match research exactly across seven tables and 109M rows:

```
bars 8,254,907   events 22,779,255   indicators 6,004,349
path 72,081,768  predictions 19,705  signal_reports 3,230  outcomes 5,986
```

**And the copy was still broken**, because the dump was taken at 14:28 and
the backfill ran at 17:45. `capitalscan_stage` came up holding all 1,871
repr rows. A clean exit code, matching row counts and a correct byte-for-byte
transfer are all compatible with restoring damaged data faithfully — the
restore did its job perfectly and the content was wrong before it started.

Repaired in place: 6,761 values, 0 parse failures, verified 2,415/2,415
readable. All three stores now agree.

`pg_hba.conf` on `wivie` refuses remote connections for that database, so
the script grew a `--target url` and ran locally there rather than having a
firewall rule edited on a machine under a no-migrate constraint.

### Re-dumped after the backfill

The 14:28 dump was taken before the 17:45 backfill, so the first stage came
up damaged and had to be repaired in place. Re-dumped at 19:4x from the
repaired research store and re-staged, which is the difference between a
copy that was fixed and a copy that was never wrong.

Verified at every step, with each exit code captured directly rather than
through a pipe — the `dump_exit=$?` trap from earlier in the session:

| check | value |
|---|---|
| `pg_dump` exit | 0 |
| size in container / after `docker cp` / on `wivie` | 3,574,730,745 (all three) |
| SHA256 both sides | `a09ce0c2…62352944` |
| `pg_restore` | `EXIT=0`, empty log, 26 GB |

Row counts match research exactly across seven tables and 109M rows, and
the check that mattered:

```
repr strings anywhere in state_json  ->  0
bear/bull blocks both objects        ->  2,272
bear only (predates ADR 144)         ->  143
readable through the view's cast     ->  2,415 / 2,415
```

**Zero repr strings**, so this stage needed no post-restore repair. The
previous one is what a faithful restore of damaged data looks like; this one
is what the same command produces when the source is correct.

---

# 2026-09-10: the refit was learning nothing, and one missing arm proved it

## The question that started it

*"I can't just train a model once and never give it new information."*

Checked rather than answered. `split_key` is assigned at event creation and
never moves (invariant 5), so the weekly refit had been training on
identical rows every week:

| split | events | range |
|---|---:|---|
| train | 1,815,728 | 2010-01-05 -> **2021-12-31** |
| validate | 374,869 | 2022-01-03 -> 2023-12-29 |
| holdout | 516,615 | 2024-01-02 -> 2026-09-09 |

**516,615 events since 2024 never entered training**, and the reliability
tables were equally frozen on 2022-23. ADR 184 split refit from score and
was right to; nobody noticed the refit half had become a no-op in
information terms. It differed only by seed.

## Why the previous test could not settle it

ADR 179 tested a rolling window on 2026-09-08 and refuted it. That result
was read as "recency hurts". It changed **two things at once**:

    fixed   train 2010-2021 -> 12 years, validate 2022-2023
    roll7   train 2019-2025 ->  7 years, validate 2026

The window moved forward *and shrank 42%*, then scored a different period.
A shorter fit is the other available explanation and had already produced
one false result in this same harness, when a five-year window built zero
inner folds and fell through to `DEFAULT_STEPS`.

**And no arm held the validation period constant.** Every comparison
confounded "2026 is an easier year" with "the model improved".

## The measurement

Four arms. `fixed_v26` is the control that never existed: today's exact
training window, scored on 2026.

| arm | train | validate | heads | mean \|err\| | steps |
|---|---|---|---:|---:|---|
| `fixed` | 2010-2021 | 2022-23 | 25/30 | 0.0300 | [578, 702, 694] |
| `fixed_v26` | 2010-2021 | **2026** | **14/30** | 0.0518 | [578, 702, 694] |
| `expand` | 2010-**2025** | **2026** | **25/30** | **0.0338** | [1042, 863, 880] |
| `expand_purge` | + 10d embargo | 2026 | 24/30 | 0.0358 | |

**Drift is real and large.** `fixed` and `fixed_v26` are the same fit --
identical step counts prove it -- differing only in what they score. 25/30
becomes 14/30.

**Expanding recovers it**, on the identical 11,690 rows: 14/30 -> 25/30,
mean error down 35%. Step counts *rose*, so selection happened on more data
rather than falling through to the default.

**The boundary does not leak.** The embargo costs one head and 0.002.
Without that arm the headline would be unsafe, since a 10-day label crosses
the 2025/2026 boundary.

## The caveat the aggregate hides

| family | ships as | `fixed` (22-23) | `fixed_v26` (26) | `expand` (26) |
|---|---|---:|---:|---:|
| **peak** | `p_touch_2/3/5/10` | 10/10 | 4/10 | **6/10** |
| **trough** | `p_adverse_3/5` | 9/10 | 4/10 | **9/10** |
| terminal | nothing | 6/10 | 6/10 | **10/10** |

Expanding improves all three -- no inversion, which is what killed `roll7`.
But **`expand`'s 25/30 is not `fixed`'s 25/30**: peak, backing every shipped
`p_touch_*`, is 6/10 against 10/10. Whether that residual is 2026 being
genuinely harder or the model still lagging, this design cannot separate,
and saying so is the point.

## The calibration bias, measured rather than argued

The isotonic anchor -- the validate-period 3%/5d base rate each arm would
calibrate against:

| period | base rate |
|---|---:|
| 2022-23 (shipped) | **0.5482** |
| 2026 | **0.6330** |

An **8.5-point** shift. That gap is the mechanism behind the ~5pp low bias:
a published probability inherits the distance between its anchor and the
period being scored, however well the model ranks.

Adopting the expanding window moves validate to the trailing six months, so
the anchor follows the market. **The bias closes as a side effect**, without
the separate recalibration that was the next candidate -- and without
touching the forward log, which stays forbidden.

## Two silent successes, caught by checking

**A green backtest that did nothing.** After the `config_hash` change the
rebuild ran nine minutes, dispatched 1,463 tickers, wrote **zero events**,
and recorded `status = 'ok'` with exit 0. `universe` is config-keyed and the
new generation had no eligibility rows, so nothing qualified and the harness
declined to validate an empty generation. The only signal was
`tickers=0/1463` in output nobody reads when the exit code is green.

**A four-minute blank site.** `cscan db sync-config` writes *both* stores.
Reading the first half of the function -- which opens with
`db_io.get_engine()` -- gives exactly the wrong answer. Serving pinned a
generation with no rows. The command printed
`serving: serving_config set to f183b0f5209a4677` and that line was read
past. Recovery needed a web restart as well as the row correction, because
ADR 115 sets the hash per connection.

Both are in `OPERATIONS.md` with the corrected nine-step runbook.

---

## 2026-09-17 — the forward log re-run, and why its live-generation number does not count

`cscan outcomes` had not run anywhere since 2026-09-08. Run for real on the
workstation's research copy (a 2026-09-10 snapshot) and, on `wivie`, as the
same SQL inside a transaction that was rolled back. `wivie` still holds
5,986 outcome rows afterwards.

| store | generation | cosmetic | n | Brier | base rate | Brier skill | mean p | AUC |
|---|---|---|---:|---:|---:|---:|---:|---:|
| both | `0523841076f47293` | no | 6,016 | 0.23217 | 0.5411 | +6.50% | 0.520 | |
| workstation | `f183b0f5209a4677` | no | 1,830 | 0.22544 | 0.5568 | +8.64% | 0.606 | |
| **`wivie`** | **`f183b0f5209a4677`** | no | **2,032** | 0.22688 | 0.5502 | **+8.33%** | **0.609** | **0.6625** |

Reliability on `wivie`, live generation, deciles of `p_touch_3`:

| decile | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| predicted | 0.470 | 0.472 | 0.487 | 0.529 | 0.573 | 0.595 | 0.641 | 0.679 | 0.769 | 0.877 |
| realised | 0.348 | 0.431 | 0.453 | 0.443 | 0.429 | 0.527 | 0.552 | 0.660 | 0.798 | 0.862 |

The ranking holds at the top two deciles. Deciles 1 to 7 run 3 to 14 points
high.

**None of the live-generation rows are clean evidence.** 2,078 of the 2,143
resolved rows were last written more than 7 days after their signal. The
2026-09-16 nightly rewrote 1,706 of them with the artifact fitted 2026-09-14,
whose ADR 193 validate window (2026-03-13 to 2026-09-09) contains those very
events and their labels. The isotonic tables saw the outcomes they are
scored against. Recorded as an open decision in `DECISIONS.md`.

**The quantile fan gap is explained by the same query.** All 4,264 fan-less
rows are one run at `1df5c2f`, before `ab1a77b` added the fan writer.

## 2026-09-20 — Inbound adoption resolved nothing, measured and fixed (ADR 197)

The 2026-09-20 nightly adopted 100 of the Pi's predictions and left every
one with a NULL `event_id`. Measured before the fix, poller-written events
on serving since 2026-09-08:

| measurement | value |
|---|---:|
| poller-written events on serving since 2026-09-08 | 338 |
| of those, exact natural-key match in research | **0** |
| of those, research has any event for that ticker+date | 114 |
| adopted rows in research carrying a NULL `event_id` | 100 of 100 |

**Provenance.** Measured 2026-09-20, read-only, against `wivie`'s research
store and the Pi's serving store — not reproduced by
`scripts/verify_slot_adoption.py` below, which proves the mechanism on
`zz_` scratch data and never connects to either live store.

- **338**: SERVING, `SELECT config_hash, ticker, signal_date, signal_type,
  entry_kind FROM events WHERE run_id LIKE 'poll%' AND signal_date >=
  '2026-09-08'`. By `signal_type`: `stoch_oversold` 171, `stoch_overbought`
  75, `confluence_low` 41, `bb_lower_touch` 29, `confluence_high` 12,
  `bb_upper_touch` 10.
- **0 exact / 114 ticker-date**: those 338 rows left-joined in pandas
  against RESEARCH `events` over the same date bound — exact match on
  `(config_hash, ticker, signal_date, signal_type, entry_kind)`,
  ticker-date match on `(config_hash, ticker, signal_date)`.
- **100 of 100 NULL**: RESEARCH, `SELECT count(*), count(event_id) FROM
  predictions WHERE id >= 1000000000` after the 2026-09-20 13:15 `nightly`;
  corroborated by that run's own log line, "100 adopted predictions could
  not be matched to a research event (event_id left NULL)".

Cause: the inbound remap resolved `event_id` through the natural key
`(config_hash, ticker, as_of, signal_type, entry_kind)`, which assumes the
Pi and the end-of-day pass label a bar the same way. They cannot:
`breach_live` has no session close to confirm against and emits
`bb_lower_touch`, while the end-of-day pass sees the close still inside the
band and writes `bull_close_below_lower` for the same bar (ADR 194).

Fixed by resolving on the debounce slot instead of the label
(`_apply_slot_remap`, ADR 197), verified two ways:

- **Unit, against fakes** (`test_slot_remap.py`): every rule -- label
  mismatch links, no event nulls, two events null, unrecognised
  `signal_type` raises, the adopted row's own label is untouched.
- **Against real Postgres**, `scripts/verify_slot_adoption.py`, on
  `zz_`-prefixed scratch tables dropped in a `finally`:

```
[1] seeded 1 research event ('bull_close_below_lower') and 1 live prediction ('bb_lower_touch') in the same slot
[2] natural-key resolution: 0 of 1 row(s) linked
[3] slot resolution: event_id=81001, signal_type stayed 'bb_lower_touch', no_slot=0, ambiguous=0
    added a second slot holding two events; 3 event(s) total
[4] two-event slot: prediction id=600 event_id=nan, no_slot=0, ambiguous=1; unrelated prediction id=500 still resolves to event_id=81001.0
dropped zz_verify_slot_events
PASS: natural-key resolution finds nothing across a label mismatch, _apply_slot_remap links it without relabelling, and a two-event slot stays NULL rather than picking one
```

The 100 already-adopted NULL rows go to
`scripts/backfill_prediction_event_ids.py` (`docs/BACKLOG.md`), which is
expected to link few of them. That night's `predict` ran after the pull
while the 100 still carried NULL links, so wherever a slot resolves
research already owns the event through its own row and the backfill
reports the adopted row as `collision`. Those forward-log entries keep
research's number, not the one the reader saw, and nothing recovers it. No
count exists yet: the true split comes from the dry run, run after a
nightly finishes and before the Pi's 06:45 PT session. From the first
nightly after the branch merges, new signals are adopted before `predict`
runs and research keeps the Pi's number.

### Outbound: an adopted row reached the wrong serving event (review, same day)

The whole-branch review traced a second break. Outbound sync resolved an
adopted prediction through its OWN live label, so it landed on the Pi's
provisional poller event, which the serving sweep deletes the same night;
serving's end-of-day copy was left with no probability. Fixed by
resolving through the research event the row links to
(`_PREDICTIONS_OUTBOUND_REMAP`, ADR 197 amendment), pinned by
`test_adoption_composition.py` (pull, predict, sync, sweep crossed in one
test, with a control reproducing the loss under the old remap). The real
SELECT and the backfill's `UPDATE ... unnest(CAST(:ids AS bigint[]))`,
neither run against a real server before, ran against `zz_` scratch tables
on the workstation's local Postgres, 2026-09-20:

```
[5] outbound: adopted 500 -> np.float64(95001.0) (own-label remap: np.int64(95002)), research-written 501 -> np.float64(95003.0) (own-label: np.int64(95003)), unlinked 502 -> np.float64(nan)
    helper columns dropped; written columns match zz_verify_slot_predictions
[6] backfill UPDATE: rowcount=1, 502 -> 81001, 501 -> 1
```

95001 is the end-of-day copy E' and 95002 the poller event P. The
backfill's `rowcount` of 1 for two planned rows is the `event_id IS NULL`
guard refusing to overwrite 501, reported correctly by Postgres.

---

## 2026-09-22 — more history helps the downside and does not fix the transition

**Question.** Would training on 2002–2009 as well — which includes 2008 —
fix the model's worst failure: calibration at the *start* of a decline,
while the index is still above its 200-day average? This is the free proxy
for "is clean pre-2010 data worth buying?" (BACKLOG, data walls).

**Method.** Two fits in `capitalscan_hist`, identical except where training
begins. Same config (`e53e0ebd9a4e5be6`, today's, with `crit_mcap` dropped
because share counts start 2008-12-31), same six-head model and seeds
(ADR 173), same fixed validate split 2022-01-03 to 2023-12-29, same
400-ticker label sample. The store's events were rebuilt under today's
config first: its previous events were keyed to a superseded hash.
Scripts, logs and the per-head CSV: `scripts/hist/rerun-2026-09-22/`.

| | train rows | fit steps |
|---|---:|---|
| A, train from 2010 | 88,656 | [590, 485, 520] |
| B, train from 2002 | 124,180 | [750, 824, 933] |

**The target cell: 2022 with SPX above its 200-day SMA** (1,342 validate
events). Mean |coverage error|:

| family | shown as | A (2010) | B (2002) | change |
|---|---|---:|---:|---:|
| `peak` | `p_touch_*`, the headline | 0.0397 | 0.0359 | −10% |
| `trough` | `p_adverse_*` | 0.0909 | 0.0828 | −9% |
| `terminal` | nothing | 0.1651 | 0.1531 | −7% |

A 7–10% improvement that leaves `trough` far outside the ±0.05 tolerance.
**The transition is not fixed by more history.**

**Pooled over 2022–2023, a trade-off rather than a win:**

| family | A cov_ok | A mean\|err\| | B cov_ok | B mean\|err\| | skill A → B |
|---|---:|---:|---:|---:|---|
| `peak` | 10/10 | 0.0123 | 10/10 | 0.0122 | +13.65 → +12.69 |
| `trough` | 10/10 | 0.0228 | 10/10 | **0.0146** | +6.04 → +6.89 |
| `terminal` | 6/10 | 0.0407 | 7/10 | 0.0321 | +4.98 → +5.35 |

By year, the cost shows: `peak` error in 2023 rises from 0.0183 to
**0.0253 (+38%)**, most of it in the bull regime (above: 0.0156 → 0.0227),
while `trough` 2023 improves (0.0143 → 0.0090).

**Reading.** The 2000s teach the model about losses. That sharpens the
downside family everywhere and bear years in particular, and it costs the
headline upside family calibration in a bull market. It does not teach the
model to recognise a decline beginning, which agrees with the 2026-09-07
finding that the model fails during the transition, not during the bear
market itself. The 2026-09-04 run, on the old model and terminal family
only, pointed the same way (2022 error −23%); this run shows the gain was
never where the target is.

**Decision (owner, 2026-09-22): no purchase.** Clean pre-2010 data would be
bought to sharpen `p_adverse_*`, not to fix the transition. The next lever
for the transition is regime-aware, such as the untested per-regime
calibration layer (BACKLOG, Session 26 item 3c).

**Caveats.** One seed triple, so no variance estimate, and the 2022-above
cell is 1,342 events. A 400-ticker label sample. Survivorship-biased added
years (Lehman, Bear Stearns and the other failures absent), which
understates what history could do — though not plausibly by enough to turn
a 9% change into a fix. A fixed validate window, while production has used
ADR 193's expanding window since 2026-09-10.

---

## 2026-09-22 (second run) — the gain was recency, not depth

**Why this run exists.** The arms earlier today both stopped training at
2021, so "deeper history helps" was confounded with "trained closer to the
validation window". ADR 193 already measured recency as the larger effect
(the same fit: 25/30 on 2022-23, 14/30 on 2026, back to 25/30 when the
window was extended). This run gives both arms production's window shape
and varies only the start year.

    A   train 2010-01-01 .. 2026-03-13     (production's shape)
    B   train 2002-01-01 .. 2026-03-13     (same, plus the 2000s)
    both  validate 2026-03-13 .. 2026-09-03, 4,082 labelled events

| family | shown as | A (2010) | B (2002) | gap | skill A -> B |
|---|---|---:|---:|---:|---|
| `peak` | `p_touch_*` | 0.0427, 6/10 | 0.0404, 6/10 | 0.002 | +20.29 -> +19.73 |
| `trough` | `p_adverse_*` | 0.0153, 10/10 | 0.0137, 10/10 | 0.002 | +7.54 -> +7.18 |
| `terminal` | nothing | 0.0197, 10/10 | 0.0156, 10/10 | 0.004 | +10.54 -> +10.48 |

**Reading.** Every gap is ~0.002 on 4,082 events with no variance estimate,
and the deeper arm's skill is marginally *lower*. Adding 2002-2009 on top of
a recent window buys nothing measurable. The morning run's larger gaps came
from the stale 2021 cutoff, not from the extra years.

Both arms fail the same 4 of 10 `peak` heads on 2026, which agrees with
ADR 193: `peak` is the weak family on recent data, and it backs every
probability the site displays.

**Consequences.**

1. **BACKLOG item 2b is answered and its falsifier fails.** 2a refuted the
   ratio explanation, this refutes count. By that item's own terms the
   label-shift story is wrong and the transition failure has no standing
   cause.
2. **The data-purchase case is weaker than this morning suggested.** Even
   the `trough` improvement was mostly the stale comparison. Clean pre-2010
   data buys less than the 0.0228 -> 0.0146 figure implied.
3. **Recency is the lever that works**, and production already pulls it
   through ADR 193's expanding window.

---

## 2026-09-22 — a regime-split reliability table is worse than the pooled one

**Null result, and the direction is the useful part.** BACKLOG item 3c
proposed fitting ADR 174's reliability table separately above and below the
index's 200-day SMA. It is worse in both time directions, on every
aggregate. → ADR 199.

**Why it looked promising.** Held at a fixed year, 2022's coverage error
separates by a factor of three: mean absolute error **0.0778** with SPX
above its 200-day SMA against **0.0236** below it. The model fails during
the transition, not during the bear market. A calibration layer would
sidestep the model entirely, and it refits on every `weekly` anyway, so the
proposal was cheap to test and cheap to reverse.

**Design.** One model fit, two calibration schemes, so the raw
probabilities are identical between arms and a difference cannot be a
different model — the flaw that made the 2026-09-06 reweighting experiment
unable to answer its own question. Store `capitalscan_hist`, config
`e53e0ebd9a4e5be6`, trained 2010-01-01..2021-12-31 (88,656 rows, six heads,
seeds 590/600/517). Both evaluation windows are unseen by that fit, so both
directions were run rather than picking one:

| window | span | events | above | below |
|---|---|---:|---:|---:|
| W1 | 2022-01-01..2023-12-31 | 12,408 | 7,698 | 4,710 |
| W2 | 2024-01-01..2026-09-03 | 26,897 | 25,326 | 1,571 |

Metrics Kish-weighted over `cluster_id`: signed `bias` (weighted mean
published `p_hat` minus weighted mean outcome), `ECE` over ten equal-mass
bins, and Brier to catch a split that improves calibration by destroying
resolution.

**Result.**

| calibrate → evaluate | arm | mean \|bias\| | ECE | Brier |
|---|---|---:|---:|---:|
| W1 → W2 | POOLED | **0.0150** | **0.0198** | 0.1892 |
| W1 → W2 | SPLIT | 0.0185 | 0.0218 | 0.1896 |
| W2 → W1 | POOLED | **0.0157** | **0.0245** | 0.1864 |
| W2 → W1 | SPLIT | 0.0237 | 0.0292 | 0.1869 |

SPLIT wins **10 of 36** field × cell × direction combinations. Brier is
flat to four places in every row, so this is added noise rather than a
calibration-for-resolution trade.

**The cause is sample, and it is `core/calibration.py`'s own argument.**
Equal-mass buckets under Kish weights need rows. The sharpest case: the
below-the-line table fitted on W2 has `n_eff` **1,090** against the pooled
**18,353**, and applying it to W1's below-the-line rows moves bias from
0.0143 to **0.0431**. Nothing changed but the split.

The single apparent gain is above-the-line fitted on W2 (bias 0.0165 →
0.0154, ECE 0.0225 → 0.0215). The other direction reverses it (0.0140 →
0.0179), which is what noise looks like.

**Scope, because these numbers invite a wider reading than they earn.**
Reliability tables cover the six binary published fields only — `p_touch_*`
and `p_adverse_*` — and those already pass coverage 10/10 by family. Item
3c's four failing heads are `terminal` heads backing `q05..q95`, which no
reliability table touches. **This refutes the fix 3c proposed and does not
explain the transition.** A regime-aware *quantile* adjustment is a
different, untested thing, and ADR 172 already has that fan negative out of
sample.

**What generalises.** Any partition of the calibration sample — sector,
drawdown bucket, signal type — must show its gain net of the `n_eff` it
costs, measured in both time directions. That is now the standing bar.

`capitalscan_hist` is survivorship-biased and drops `crit_mcap`, so POOLED
against SPLIT on identical rows is the only comparison here that carries;
neither arm's absolute level transfers to production.

Script, log and per-cell CSV: `scripts/hist/regime-calibration-2026-09-22/`.

---

## 2026-09-25 — the breadth ranking gate does not survive its own clean test

**ADR 176 named `cscan outcomes` as the test of its threshold and warned
"nothing should be sized on 0.6255 holding." The forward log now disagrees
with it**, so the gate stays dormant. → ADR 176, amended.

**Why this could not be run until now.** The forward log had resolved **0
predictions on four consecutive nights** because `peak_labels` wrote labels
for `in_trade` rows while `predict` scored `in_trade` and `in_watch` both
(ADR 200, 2026-09-23). And `market_days.breadth_ma_above` was **22 days
stale**, because `cscan breadth` was in no chain until 2026-09-24. Both
halves of the instrument were broken; neither announced it.

**Method.** 9,656 resolved predictions, signal dates 2026-07-14 to
2026-09-17, each joined to `market_days.breadth_ma_above` **at its own
signal date**. AUC by the rank identity, Hanley-McNeil intervals.

| | validate (ADR 176) | forward log | n | 95% CI |
|---|---:|---:|---:|---|
| AUC, breadth < 0.68 | 0.6255 | **0.6108** | 7,924 | [0.5985, 0.6231] |
| AUC, breadth ≥ 0.68 | **0.5154** | **0.6381** | 1,732 | [0.6112, 0.6650] |

**The above-floor side ranks better, not worse** — +0.0273 AUC, z = +1.81.
ADR 176's decision rests on ranking specifically ("`p_touch` only *ranks*
when breadth < 0.68"), and 0.5154 is far outside the measured interval.

**The effect is real and was attributed to the wrong mechanism.**

| | base rate | Brier | skill |
|---|---:|---:|---:|
| breadth < 0.68 | 0.5587 | 0.2313 | **+6.2%** |
| breadth ≥ 0.68 | 0.4042 | 0.2447 | **−1.6%** |

Brier skill splits almost exactly as validate said (+5.62% / −0.56%), which
is why the original measurement looked conclusive. Brier mixes calibration
with discrimination; AUC isolates ranking. What actually differs across the
floor is the **base rate** — 0.5587 against 0.4042 — against isotonic
tables anchored to one level. That is the non-stationary base rate already
documented as the shipped-probabilities-run-low problem, and ADR 179
already refuted the rolling window as its fix.

**Two limits, stated because they bound the conclusion.** The above-floor
sample is 1,732 rows from **one episode**, not a cross-section of regimes.
And the scores come from **six `model_version`s**, because `weekly` refits —
a pooled AUC across six models is not a clean instrument for a threshold.
**The gate's evidence no longer supports shipping it; the effect is not
proven absent.**

**The general lesson.** ADR 176 was explicit that its threshold came from
searching validate and needed out-of-sample confirmation. That confirmation
sat unavailable for two weeks because two unrelated things were quietly
broken — and the gate was never wired, so nothing forced the question. **A
finding that names its own test should schedule that test**, not wait for
someone to ask what a command is for.

## 2026-09-27 — P(stop) cannot be read off `p_adverse_3`, and barely beats its base rate

BACKLOG "Measure `P(stop)`, which is not `p_adverse_*`". No `run_id`: a
read-only measurement over `wivie`'s research store plus one research fit;
scripts and logs in `scripts/hist/p-stop-2026-09-27/`.

**1. The ordering the backlog worried about costs little.** 161,642 exited
in-trade touch events on the live generation (ExitParams: target 5%, stop
2 x ATR, 5 sessions). P(stop exit) 0.2223 against P(5-day trough crosses
the stop level) 0.2368. Of the 38,279 trades whose trough crossed it,
**92.3% exited on the stop**, 2.3% hit the target first, 5.3% timed out.

**2. `p_adverse_3` points the wrong way across volatility.** The stop
scales with ATR, so across stop-distance quintiles the realised 3% adverse
rate rises 0.20 -> 0.57 while the realised stop rate falls 0.27 -> 0.18.

**3. Out of sample it has no skill at the stop.** One production fit
anchored at T = 2025-09-26 (ADR 193 window), scored on the 17,350 exits of
the following year (stop rate 0.2024):

| estimator | mean | AUC | Brier skill |
|---|---:|---:|---:|
| `p_adverse_3`, calibrated | 0.318 | 0.496 | -0.191 |
| trough CDF at each event's own stop | 0.135 | 0.573 | -0.034 |
| same, calibrated on the 6-month window | 0.123 | 0.573 | -0.029 |
| historical stop rate by stop-distance decile, fitted before T | 0.205 | 0.558 | **+0.004** |

The trough head ranks slightly better than anything else but sits ~7
points low, and its calibration window does not fix that. The historical
table gets the level exactly and ranks barely. **Nothing reaches useful
skill: the stop is close to its base rate.**

**What this means.** `research.predict.expected_net_return` stays
unwired. If it is ever wanted, the honest P(stop) input is the historical
table, not any published probability. Using `p_adverse_3` would be worse
than a constant.

## 2026-09-27 — breadth as a feature: a small level and Brier gain on `p_touch` (first seed triple)

BACKLOG 3b's open question: breadth measured against Brier skill and the
level bias rather than coverage. Scripts and log in
`scripts/hist/breadth-brier-2026-09-27/`. No `run_id` (research fits,
read-only against `wivie`).

**Forward log first, and it cannot answer this.** 8,330 resolved
in-population predictions span 2026-07-14 to 09-18, with breadth only
between 0.60 and 0.75. It did show something else: **the level bias is a
long-side problem.** Live generation: longs predicted 0.641, realised
0.518; shorts 0.598 against 0.603.

**History does vary breadth.** 38,662 labelled in-trade touch cluster heads,
2010-2026: the realised 3% touch rate falls with breadth on both sides (long
0.571 at 0.2-0.4 to 0.330 at 0.75-0.85; short 0.390 to 0.232), but breadth
explains only 7% (long) and 15% (short) of the month-to-month variance.

**The model test.** Production's `fit_and_calibrate` at T = 2025-09-26,
two arms differing only in two features (`breadth_ma_above`,
`breadth_chg_60d`, attached as of the last session strictly before the
signal), scored on the following twelve months:

| field | Brier skill base | + breadth | level gap base | + breadth |
|---|---:|---:|---:|---:|
| `p_touch_2` | 0.0033 | 0.0134 | -0.0757 | -0.0614 |
| `p_touch_3` | 0.0465 | 0.0496 | -0.0567 | -0.0424 |
| `p_touch_5` | 0.0771 | 0.0828 | -0.0562 | -0.0403 |
| `p_touch_10` | 0.1298 | 0.1307 | -0.0289 | -0.0211 |
| `p_adverse_3` | -0.0434 | -0.0432 | +0.1497 | +0.1489 |

`p_touch_3` mean monthly |gap| 0.0775 -> 0.0666, better in 10 of 13
months. AUC moves +0.001 to +0.005 on `p_touch`, flat to slightly worse on
`p_adverse`. **Consistent with 2026-09-07: breadth improves calibration a
little and ranking hardly at all.**

**One seed triple.** 2026-09-05 found ~0.7pp skill differences
reproducible but never shown to exceed seed choice. A second seed triple is
queued; adoption waits on it and on the owner.

## 2026-09-27 — arm D does not reproduce on the six-head model

BACKLOG item 6 ("Adopt arm D's config, with a caveat ... re-derive against
the six-head model"). The 2026-09-05 script is not in the repo, so the arm
was reconstructed from that entry: `rel_dd` and `sector_dd_med` (the
sector's median `dd_52w` on the last session strictly before the signal,
from `indicators`) plus `net_ret` and `mae` training tasks. Production's
refit at T = 2025-09-26, population held identical across arms, scored on
the following twelve months. `scripts/hist/arm-d-2026-09-27/`.

| field | Brier skill base | arm D | AUC base | arm D |
|---|---:|---:|---:|---:|
| `p_touch_2` | 0.0033 | 0.0070 | 0.6105 | 0.6140 |
| `p_touch_3` | 0.0465 | 0.0456 | 0.6442 | 0.6465 |
| `p_touch_5` | 0.0771 | 0.0797 | 0.6917 | 0.6942 |
| `p_touch_10` | 0.1298 | 0.1275 | 0.7535 | 0.7543 |
| `p_adverse_3` | -0.0434 | -0.0441 | 0.6266 | 0.6302 |
| `p_adverse_5` | 0.0143 | 0.0101 | 0.6665 | 0.6697 |

**Mixed, within about ±0.3 points, no consistent direction.** The
2026-09-05 win (a four-head model on the fixed split) does not survive the
move to six heads and the expanding window. **Not adopted.** That also
settles the conflict the arm carried: its `net_ret` and `mae` tasks bake
`ExitParams` into the target, which ADR 175 declined for the trough head,
and there is now no gain to weigh against that.

**Determinism, confirmed across processes.** This run's base arm and the
breadth run's base arm (same day, separate processes, same seeds and
window) produced identical step counts [829, 714, 772] and identical
scores to four decimals. The 2026-09-04 seeding fix holds.

## 2026-09-27 — `terminal` is not suffering interference, and on ADR 193's window it passes

BACKLOG "The coverage gate watches a family the product does not display":
why `terminal` alone failed (6/10 heads, 2026-09-08) while sharing a trunk
with `peak` and `trough` (10/10 each), re-run per family as that entry
asked. `scripts/hist/terminal-interference-2026-09-27/`.

Two arms, production's window shape at T = 2025-09-26 (ADR 193), same
frames and seeds: the production six-task model against a `terminal`-only
model. Coverage of the ten `terminal` heads, cluster-weighted, tolerance
±0.05, on the calibration window (the gate's own `promotion.score_family`)
and on the following twelve months:

| window | multi-task | `terminal` only |
|---|---|---|
| calibration (gate) | **10/10**, mean \|err\| 0.0184 | 7/10, 0.0323 |
| out of sample | **10/10**, 0.0291 | 10/10, 0.0245 |

**No interference.** Sharing the trunk does not hurt `terminal`; in the
calibration window it helps (three heads fail without it). Out of sample
the two are within noise.

**And the failure itself is gone at this anchor.** The 6/10 was measured
on the fixed 2010-21 / 2022-23 split before ADR 193. On the expanding
window all ten `terminal` heads cover, in window and out of sample. The
likely cause of the old failure was the stale fixed training window, the
same thing ADR 193 found for the gate as a whole (25/30 -> 14/30 -> 25/30).
One anchor and one seed triple; the weekly refit's own gate numbers are
the ongoing check.

## 2026-09-27 — breadth, second seed triple: the `p_touch` gain replicates; `p_adverse` may pay for it

Continues "breadth as a feature" above. Same script and anchor, seeds
(11, 12, 13) in place of the default triple.
`scripts/hist/breadth-brier-2026-09-27/run_seeds_11_12_13.log`.

| | seeds default: base / +breadth | seeds 11-13: base / +breadth |
|---|---|---|
| `p_touch_2` Brier skill | 0.0033 / 0.0134 | 0.0026 / 0.0105 |
| `p_touch_3` Brier skill | 0.0465 / 0.0496 | 0.0451 / 0.0484 |
| `p_touch_5` Brier skill | 0.0771 / 0.0828 | 0.0740 / 0.0793 |
| `p_touch_10` Brier skill | 0.1298 / 0.1307 | 0.1289 / 0.1320 |
| `p_touch_3` level gap | -0.0567 / -0.0424 | -0.0575 / -0.0489 |
| `p_touch_3` mean monthly \|gap\| | 0.0775 / 0.0666 | 0.0773 / 0.0717 |
| `p_adverse_3` Brier skill | -0.0434 / -0.0432 | -0.0425 / -0.0535 |
| `p_adverse_5` Brier skill | 0.0143 / 0.0129 | 0.0155 / 0.0098 |

**The `p_touch` gain replicates.** Every `p_touch` field improves under
both triples, and the `p_touch_3` level gap shrinks both times. The gain on
`p_touch_3` (~+0.003) is about twice the seed-to-seed difference of the
base arm itself (0.0465 vs 0.0451). AUC is flat under both.

**`p_adverse` does not share it.** Flat under the default triple, worse
under the second (`p_adverse_3` -0.0425 -> -0.0535, mostly shorts). So
breadth helps the favourable-excursion heads a little and may cost the
adverse ones, in one shared model. Decision recorded in DECISIONS.md.

## 2026-09-27 — the ADR 170 baseline, re-measured seeded: 24/30, and reproducible

BACKLOG "Re-measure the ADR 170 baseline under the seeding fix".
`scripts/hist/adr170-remeasure-2026-09-27/`. The spec's own fixed splits
(train 92,060 rows, validate 19,164), today's code: seeded, six heads,
touch entry. Run twice in one process.

| | run 1 | run 2 |
|---|---|---|
| steps | [742, 545, 545] | [742, 545, 545] |
| coverage within ±5 pts | 24/30 | 24/30 |
| by family | peak 9/10, terminal 5/10, trough 10/10 | identical |
| beats the global constant | 28/30 | 28/30 |
| mean improvement | +8.351% | +8.351% |

**Identical to every decimal**, where the pre-fix spec recorded 17/20 and a
re-run gave 14/20. Read beside the per-family test above: on the fixed
split `terminal` fails (5/10); on ADR 193's expanding window at
T = 2025-09-26 it passes 10/10. The stale training window, not the model,
was the `terminal` failure. `model_spec_adr170.json` records this under
`remeasured_2026_09_27`.

## 2026-09-29 — the short book loses to market drift, not to its signal

BACKLOG item 10. `scripts/hist/short-book-2026-09-29/`: `export.sql` read
`wivie` read-only, `short_book.py` reproduces every figure below
(`run.log`). Every exited, in-trade, touch-entry event on the live
generation `f183b0f5209a4677`, 161,728 trades. The market component is what
the S&P alone paid that side from the close before the signal to the exit
close; hedged is `net_ret` minus it, a beta-1 approximation. Intervals are
95%, clustered by signal date.

| | mean net | 95% CI | n |
|---|---|---|---|
| short, net | **−0.147%** | −0.208, −0.086 | 91,413 |
| short, market component | −0.315% | −0.384, −0.245 | |
| short, hedged | **+0.168%** | +0.117, +0.218 | |
| long, net | +0.264% | +0.098, +0.430 | 70,315 |
| long, hedged | +0.389% | +0.272, +0.505 | |

**The stock selection works on both sides. The short side pays the
market's drift**, 0.315% a trade, and that is twice its selection edge.

**93.3% of shorts fire with the S&P above its 200-day.** There they lose
0.167% net; below it they make +0.126% (−0.175, +0.427; n=6,162, 609 days),
an interval too wide to act on alone.

| short entry | net | 95% CI | n |
|---|---|---|---|
| `bear_close_above_upper` | **+0.471%** | +0.337, +0.606 | 4,699 |
| `confluence_high` | −0.128% | −0.196, −0.059 | 51,961 |
| `bb_upper_touch` | −0.260% | −0.333, −0.187 | 34,753 |

The close-confirmed short is the only profitable short entry, the mirror of
the long side, where `bull_close_below_lower` makes **+1.644%** (+1.228,
+2.061; n=3,968).

**Not the cause:** costs (0.067% short against 0.060% long) and stops (22.4%
against 22.1%). The difference is targets, hit 15.6% of the time short
against 24.3% long, and timeouts, 59.8% against 51.0%: a short waits for a
3% fall in a rising market and runs out of time. The pattern holds in every
split but validate (2022-23, a bear market), where shorts made +0.13%, and
shorts do worst on days of high breadth.

Options for the owner are in DECISIONS.md Open items. Every change to which
shorts fire moves `config_hash`.

## 2026-09-29 — the transition is the long side in January 2022, and t-1 cannot see it

BACKLOG 3c. `scripts/hist/transition-2026-09-29/`, read-only against
`wivie`'s research store. One six-head fit on 2010-2021 with production's
24 features (ADR 204), scored on W1 (2022-23) and W2 (2024-26-09-03). The
transition cell is W1 events whose previous session closed with the S&P
above its 200-day SMA, in 2022: 2,472 events.

**Part 2 first, because it is the premise.** Out-of-sample R^2 of the S&P's
forward return on t-1 state (above the 200-day, drawdown from the 252-day
high, 20-day return, VIX, both breadth columns), refit yearly, 2012-2026:

| horizon | n days | OOS R^2 | direction hit |
|---|---|---|---|
| 3 | 3,702 | −0.0047 | 48.3% |
| 5 | 3,700 | −0.0082 | 48.6% |
| 10 | 3,695 | −0.0197 | 48.1% |

Worse than the expanding mean at every horizon.

**The cell is one episode.** 38 distinct market days; 1,435 of the 2,472
events are in January 2022, 432 in February, and the rest are March,
April and five December days.

**The error is the long side.** Raw model probability against realised,
Kish-weighted:

| field | longs stated | longs realised | shorts stated | shorts realised | rest of W1 bias |
|---|---|---|---|---|---|
| `p_touch_2` | 0.770 | 0.467 | 0.650 | 0.685 | −0.010 |
| `p_touch_3` | 0.648 | 0.327 | 0.499 | 0.552 | −0.009 |
| `p_touch_5` | 0.390 | 0.148 | 0.284 | 0.363 | +0.004 |
| `p_adverse_3` | 0.329 | 0.750 | 0.230 | 0.283 | +0.004 |
| `p_adverse_5` | 0.183 | 0.531 | 0.091 | 0.123 | +0.004 |

1,321 longs, 1,151 shorts. The S&P moved 2.95% against the longs over the
5-day window on average, and 1.82% in favour of the shorts.

**Recalibration layers, fitted on W2 and applied to W1**, mean |bias| over
the six fields:

| layer | inputs beyond `logit(p)` | transition longs | transition shorts | rest of W1 |
|---|---|---|---|---|
| RAW | none, no layer | 0.293 | 0.063 | 0.006 |
| BASE | none | 0.291 | 0.027 | 0.031 |
| STATE | t-1 market state, raw and signed by side | **0.315** | 0.058 | 0.056 |
| ORACLE | the S&P's signed move over the label horizon | **0.163** | 0.046 | 0.033 |
| PATH | its best and worst close in the window | 0.195 | 0.035 | 0.038 |
| ORACLE_W1 | ORACLE, fitted on W1 outside the cell | 0.155 | 0.057 | 0.000 |

**Reading.** The model promised a bounce to longs that touched the lower
band in January 2022, and the market kept falling. Handing a layer the
market's actual move removes about half the error, whether its slope is
learned in the calm (W2) or in the bear (W1). The same layer given t-1
state gets worse, and part 2 says why: nothing at t-1 knows the next
week. The capacity-or-sample question in BACKLOG 3c is answered: the input
that would fix this does not exist when the signal fires. The remaining
half, stock moves beyond a beta-1 market move, is not tested here.

**The live long gap is a different thing.** PR #127's first reading had
longs stated at 61.5% against 39.0% realised over 20 sessions. Across
2026-08-20 to 2026-09-28 the S&P sat 5.3-8.7% above its 200-day and never
more than 3.2% below its 252-day high. That is not a transition.

## 2026-09-30 — no exit rescues the shorts, and the longs are sold too early

BACKLOG item 10, the owner's follow-up: is the short book losing on bad
sell timing? `scripts/hist/exit-sweep-2026-09-30/`, read-only against
`wivie`. **A path simulation, not a backtest.** The same 161,728 exited
in-trade touch events as 2026-09-29, replayed from `path` under 180 exits:
target 2-7% or none, stop 1-3 ATR or none, hold 1-10 sessions. A day that
reaches both stop and target counts as a stop; fills are exact, so gaps are
not charged; the stochastic and band exits (about 2% of real exits) are not
simulated. The simulated current policy lands at −0.153% for shorts
against the real −0.147%, and +0.220% for longs against +0.264%.

**Shorts, net % per trade:**

| exit | net | note |
|---|---|---|
| current: 5%, 2 ATR, 5 days | −0.153 | |
| best of 180: no target, 1 ATR, 1 day | −0.010 | |
| chosen on pre-2019: no target, 1 ATR, 3 days | −0.014 [−0.065, +0.037] | +0.001 before 2019, −0.021 after |
| no stop or target, close of day 1 / 5 / 10 | −0.078 / −0.150 / −0.303 | about 0.03 a day |

No exit in the grid makes the short book positive. Holding longer does
cost, as the owner suspected, but the floor is break-even.

**By short entry, day-clustered 95%:**

| entry | n | current | 1 ATR / 1 day | no exit / 10 days |
|---|---|---|---|---|
| `bb_upper_touch` | 34,753 | −0.265 [−0.334, −0.196] | −0.068 [−0.110, −0.027] | −0.474 [−0.599, −0.350] |
| `confluence_high` | 51,961 | −0.131 [−0.196, −0.066] | −0.020 [−0.064, +0.024] | −0.242 [−0.366, −0.118] |
| `bear_close_above_upper` | 4,699 | +0.430 [+0.306, +0.553] | +0.533 [+0.456, +0.611] | +0.288 [+0.075, +0.500] |

The entry decides the sign under every exit tried. **Owner's decision,
2026-09-30: shorts stay as they are, drift documented** (DECISIONS.md).

**Longs run the other way.** With no stop or target the mean net return
climbs every day held: +0.038 at day 1, +0.386 at day 5, +0.649 at day 10.

| exit | net | pre-2019 | from 2019 |
|---|---|---|---|
| current: 5%, 2 ATR, 5 days | +0.220 | +0.286 | +0.186 |
| no target, 3 ATR, 10 days | +0.656 | +0.649 | +0.659 |
| no target, no stop, 10 days (chosen on pre-2019) | +0.649 [+0.305, +0.994] | +0.801 | +0.570 |

The 5% target and the 5-day timeout both cut winners. This is a simulation
with exact fills and a 10-day ceiling set by the grid, so it is a reason to
run the backtest, not a result to ship: two arms are running on the
workstation and are recorded when they finish.

## 2026-10-01 — a longer hold pays longs per trade and nothing per day

Follow-up to 2026-09-30's path simulation, which had longs at +0.656% on a
10-day hold. Two real backtest arms on the workstation's research copy
(data to 2026-09-09), `scripts/hist/long-hold-2026-09-30/`: `run_arms.sh`
wrote them, `compare.py` reads them. The same 69,416 long and 90,967 short
events in every arm: touch entry, in trade, exited, signal date on or
before 2026-08-20. Net % per trade, 95% intervals clustered by signal
date.

| arm | `config_hash` | longs | days held | per day | shorts |
|---|---|---|---|---|---|
| current: 5 days, 2 ATR, 5% | `f183b0f5209a4677` | +0.270 [+0.102, +0.438] | 3.9 | 0.0700 | −0.150 [−0.212, −0.089] |
| 10 days, 2 ATR, 5% | `47beeecbd6d41696` | +0.411 [+0.239, +0.583] | 5.9 | 0.0700 | −0.200 [−0.269, −0.130] |
| 10 days, 3 ATR, no target | `a90d4561f883c4a5` | +0.581 [+0.296, +0.867] | 8.3 | 0.0701 | −0.260 [−0.353, −0.167] |

**The return per day held is the same to three decimals in all three.**
The longer arms earn more per trade because they are in the trade longer,
not because the current exit leaves anything behind. "Longs are sold too
early" (2026-09-30) was the wrong reading of a per-trade number.

The simulation overstated the no-target arm (+0.656 against +0.581)
because it left out the stochastic and band exits, which close 25% of
longs in that arm once the 5-day timeout stops pre-empting them.

By long entry, per trade (per day): `confluence_low` +0.344 (0.088),
+0.520 (0.087), +0.776 (0.090); `bb_lower_touch` +0.057 (0.015), +0.171
(0.030), +0.304 (0.038); `bull_close_below_lower` +1.650 (0.446), +1.771
(0.314), +1.618 (0.182). The close-confirmed long earns most of its return
in the first days and is diluted by a longer hold; `bb_lower_touch` is the
one entry whose per-day return rises, from a base indistinguishable from
zero.

Both periods agree for longs: pre-2019 +0.299, +0.397, +0.579; from 2019
+0.255, +0.419, +0.583.

**An arm needs `universe` rows under its own hash.** The first launch ran
93 chunks `ok` and wrote 0 events, because the backtest reads eligibility
by `config_hash` and an exit-only arm has none. `seed_universe.sql` copies
the live generation's rows, which are what a recompute would produce since
the arms change `ExitParams` only.

## 2026-11-03 — beta and the Nasdaq do not explain the rest of the transition bias

Follow-up to 2026-09-29 (BACKLOG 3c). Handed the S&P's actual forward move,
a recalibration layer removed about half of the long-side bias in the
transition cell (2022, S&P above its 200-day). This tests two explanations
for the other half: each stock's beta, since a high-beta long falls further
than the index, and a growth sell-off the S&P understates, read from the
Nasdaq Composite (`^IXIC`, on file since 2026-10-14).

`scripts/hist/beta-oracle-2026-11-03/` reuses the 2026-09-29 W1 scores
(19,164 events, six fields), so no model is refitted. Every arm is a
logistic layer on `logit(p)` plus its inputs, fitted on W1 outside the cell
and applied to the cell. Beta is each stock's 252-session beta to the S&P
from daily returns through t-1. Every arm but RAW reads the market's future
move, so each is an upper bound, not a proposal.

**Check first.** ORACLE_W1 reproduces the 2026-09-29 run to four decimals in
all twelve field-by-side cells. (A first pass took the number in a field's
name as its horizon; `p_touch_3` is "+3% within 5 sessions". The check
caught it.)

Transition cell, mean |bias| over the six fields, and Brier for longs:

| arm | input | longs | shorts | Brier, longs |
|---|---|---:|---:|---:|
| RAW | none | 0.293 | 0.063 | 0.266 |
| ORACLE_W1 | S&P move | 0.155 | 0.057 | 0.189 |
| BETA_W1 | beta × S&P move | 0.146 | 0.050 | 0.186 |
| BOTH_W1 | both of the above | 0.143 | 0.055 | 0.184 |
| IXIC_W1 | Nasdaq move | 0.162 | 0.051 | 0.191 |
| SPX_IXIC | S&P and Nasdaq moves | 0.165 | 0.057 | 0.195 |

Outside the cell every layer is unbiased by construction, since it is
fitted there.

**Beta adds 0.009 to 0.012, and the Nasdaq does worse than the S&P.**
Transition longs average a beta of 1.01 (median 0.96) against 0.89 for
longs elsewhere: slightly higher, not enough to matter.

**So the market explains half of the transition bias and only through the
S&P's own move.** The other half is stock-specific: in this one episode
the names that fired long fell short of +3% and hit −3% more often than
any market input tested accounts for, even with hindsight. For the display
proposal in DECISIONS.md Open items (option B), scenario probabilities
conditioned on the S&P alone capture what any market scenario can.

## 2026-11-04 — before this date, `model_version` does not identify a fit

Not an experiment: a caveat for every analysis that groups the forward log
by model. Until 2026-11-04 the version was `adr175-<config>-<commit>`, so
two weekly refits at one commit wrote one name. Of October's five refits,
2026-10-03 and 2026-10-10 share `adr175-f183b0f5-070caff`, and 2026-10-17
and 2026-10-24 share `adr175-f183b0f5-5ca6c9e`. The Pi also kept the
earlier fit of each pair for the following week, so 716 Pi rows in the
week of 2026-10-12 and 570 in the week of 2026-10-26 came from a different
fit than the nightly rows beside them under the same name (OPERATIONS.md).

**Count fits by publish time, not by distinct version.** A row's fit is the
newest publish before its `created_at`, and for those 1,286 Pi rows, the
one before that. ADR 176's amendment counts "six different
`model_version`s" for the rows it pooled, so the number of fits behind it
is six or more. From 2026-11-04 each version ends in its fit time.

## 2026-11-18 — ADR 166's validation diverges, and the shipped `n_eff` is the one that is wrong

ADR 166 asked for this before any migration: cluster-robust intervals on
every fire against the shipped cluster-head intervals. Agreement would
retire the filter with evidence, and divergence would mean one of them is
wrong. **They diverge by about 5x in width, and the shipped interval is the
one off.** Read-only, on the workstation copy refreshed 2026-11-17 (bars to
2026-11-17), live generation `f183b0f5209a4677`, ADR 102's 16 headline
cells x 4 reach targets, `in_trade`, `next_open`, closed forward windows.
Script and per-row CSVs: `scripts/hist/neff-validation-2026-11-18/`.

- **Shipped**: `research.cell_stats` as `cscan stats cells --config-hash f183b0f5209a4677 --split-key <train|validate>` runs it. Cluster
  heads only, `n_eff = n / (1 + rho_bar (k_bar - 1))` with `k_bar =
  mean(cofire_count)` (ADR 098), Wilson interval over `n_eff`.
- **Robust**: every fire, the variance of `p_hit` clustered two ways
  (Cameron-Gelbach-Miller) by a time block and by `cluster_id`, minus the
  intersection. Wald interval; `n_eff` recovered as `p (1 - p) / V`.

| time block | split | width robust / shipped (median, p10-p90) | `n_eff` robust / shipped (median) | shipped `p_hit` inside robust CI | suppressed, shipped -> robust |
|---|---|---|---|---|---|
| date | train | 0.124 (0.057-0.176) | 60.6x | 55/64 | 40 -> 0 |
| date | validate | 0.135 (0.044-0.196) | 71.4x | 57/64 | 64 -> 0 |
| week | train | 0.167 (0.069-0.247) | 42.1x | 59/64 | 40 -> 0 |
| month | train | 0.172 (0.072-0.270) | 36.7x | 58/64 | 40 -> 0 |
| quarter | train | 0.182 (0.074-0.305) | 34.7x | 58/64 | 40 -> 0 |
| quarter | validate | 0.174 (0.058-0.287) | 49.8x | 59/64 | 64 -> 3 |

All 128 interval pairs overlap. The rate barely moves with the population:
`p_all - p_heads` has median +0.0003 on train and -0.0025 on validate. The
time axis binds in 81-98% of cell-targets, and `cluster_id` hardly ever
does. One cell-target per split had a negative two-way variance and fell
back to the larger one-way term.

**The cause is `k_bar`'s scale, not the cluster-head filter.** Long
`bb_lower_touch`, 0-10, train: 6,440 heads get a shipped `n_eff` of 91.7, a
design effect of 70. `rho_bar` is 0.35-0.47 by era, so that implies
`k_bar` ~150, and the cell's mean `cofire_count` is in fact **169.5**.
Within the cell, a cluster head shares its date with **3.93** others on
average, and a fire of any kind with **7.37**. `cofire_count` counts every
ticker in the generation firing that signal type that day: `finalize_cofire`
groups all events of the config, every entry kind, `in_watch` and the
cosmetic rows of ADR 178. Only the cell's own events enter the variance of
the cell's mean, so `k_bar` overstates the relevant cluster size about 40x,
and the shipped intervals are 5-8x wider than the dependence in the data
supports.

**Not yet tested, and the reason this is a decision and not a fix.**

- Coarser blocks shrink the gap (60x at date, 35x at quarter) and do not
  close it. Driscoll-Kraay or a block bootstrap over time would settle how
  much cross-date dependence the 5-day windows leave. ADR 166 rejected the
  bootstrap for the shipped interval, not as a check.
- No p-value or q-value was recomputed here. Narrower intervals put ADR
  112's "zero cells survive correction" back in question, and only a re-run
  of `apply_benjamini_hochberg` on robust p-values against
  `baseline_empirical` answers it. ADR 112 is Pinned and fired ADR 033's
  kill criterion. Its numbers came from these intervals.
- ADR 098 (Pinned) defines `k_bar` as `mean(cofire_count)`. Correcting its
  scale, or replacing it as ADR 166 proposes, amends a Pinned ADR.

## 2026-11-18 — Corrected for dependence, nothing survives on validate, and month blocks are the right estimator

Two read-only runs on the workstation copy (bars to 2026-11-17), live
generation `f183b0f5209a4677`, ADR 102's 16 cells x 4 targets, `in_trade`,
`next_open`, train and validate only. Scripts and CSVs:
`scripts/hist/neff-correction-test-2026-11-18/`. Owner chose option C
first, then the estimator comparison, then A (ADR 209).

### The correction re-run (`correction_test.py`)

One-sided tests of `p_hit > baseline_empirical` on every fire,
Benjamini-Hochberg at 0.05 across the 63 cell-targets with a robust `n_eff`
of at least 30 (one 10% cell has no variance).

| test | train survivors | validate survivors |
|---|---|---|
| shipped (ADR 098, heads) | 0 (min q 0.634, family 24) | 0 (family 0: all suppressed) |
| level, date x cluster | 17 | 4 |
| edge, date x cluster | 14 | 3 |
| edge, month x cluster | 6 | 0 |
| edge, quarter x cluster | 5 | 0 |
| moving-block bootstrap, 10 / 21 / 63 days | 4 / 4 / 5 | 0 / 0 / 0 |

Survivors fall from 17 to 5 once the time block widens past one day, so
dependence crosses dates and ADR 166's date block is too optimistic. The
train survivors are longs, five of six in the 10-20 drawdown bucket. Five
of the six keep a positive edge on validate. Only `bb_lower_touch` 10-20 at
5% comes near (uncorrected p 0.010 quarter, 0.015 bootstrap), and the sixth,
`bb_lower_touch` 0-10 at 3%, reverses (validate edge -3.9 points).

### Which estimator is right (`placebo_estimators.py`)

A placebo with a known answer. Each cell's real events move together by one
random number of trading days (circular inside 2010-01-04 to 2023-12-15),
keeping ticker, cluster and every spacing. The outcome at the new date is
`1[dir * fwd_5d >= target]` minus that ticker-year's rate over the same
days, so the true edge is zero and the dependence is the real one. 1,000
shifts per cell-target, 127,787 draws. The SD of the placebo edges is the
true sampling error.

| estimator | train SE/SD | train false rejections (5% two-sided) | validate SE/SD | validate false rejections | real survivors train / validate |
|---|---|---|---|---|---|
| iid | 0.47 | 36% | 0.39 | 40% | 25 / 23 |
| shipped (ADR 098) | 5.42 | 0% | 5.44 | 0% | 0 / 0 |
| CGM date x cluster | 0.79 | 11.5% | 0.65 | 17% | 14 / 2 |
| CGM month x cluster | 1.04 | 4.7% | 0.85 | 10.5% | 6 / 0 |
| CGM quarter x cluster | 1.03 | 4.7% | 0.80 | 12.8% | 5 / 0 |
| Driscoll-Kraay lag 5 | 0.99 | 5.4% | 0.84 | 10.5% | 6 / 0 |
| Driscoll-Kraay lag 10 / 21 / 63 | 1.03 / 1.05 / 1.04 | about 5% | 0.82-0.88 | 10-11% | 5-6 / 0 |

- The shipped interval is 5.4x the true error and never rejected a true
  null. It has no power, so ADR 112's "zero survive" carried no
  information until now.
- Month blocks and Driscoll-Kraay lag 5 tie on train. Month blocks win on
  explicability (two group sums and an intersection).
- On validate every estimator runs about 15% narrow. Two years hold about
  24 independent months, and no in-sample estimator sees regime-to-regime
  variation. A t critical value with 23 degrees of freedom adds only 1.06x;
  the placebo factor (about 1.18) closes it.
- Mean z is slightly negative (-0.10 train): at low targets a higher hit
  rate also widens the SE. Two-sided rates are right; one-sided tests at
  10% run conservative.
- The placebo dates are random days, not the stress days signals fire on,
  so it calibrates the estimator against the event structure, not against
  the volatility of the real dates.

**Reading.** Under an estimator the placebo calibrates, ADR 112's verdict
holds on validate: zero cells survive correction. The 10-20 drawdown longs
are the one thread with consistent sign across splits.

## 2026-12-04 — The holdout: no cell beats its baseline

The one holdout evaluation (ADR 033), run under ADR 214 on `wivie` at
02:16 PT, generation `f183b0f5209a4677`, commit `8175511`, run
`cell_stats_20261204T101645_8da268d5`, 1m38s. Published as measured.

**Population.** 94,908 holdout `next_open` in-trade events, 84,581 after
the grid selection (105 null `dd_bucket`, 10,131 deep drawdown per ADR
101, 91 open forward windows). Bars to 2026-12-03.

**Factor.** The placebo ran inside the holdout and the factor came out
at the floor, 1.1811: the holdout's own measurement did not exceed
validate's.

| | holdout |
|---|---|
| cell-targets | 64 |
| suppressed | 3 (`bull_close_below_lower` long 10-20 at 2%, 3%, 5%) |
| survivors at q < 0.05 | **0** |
| cells with unadjusted p < 0.05 | **0** |
| mean edge, unsuppressed long (29) | +1.10 points, 22 positive |
| mean edge, unsuppressed short (32) | +1.13 points, 26 positive |

**The six train survivors on holdout** (ADR 209). None holds. Edge is
`p_hit` minus the ticker-year baseline; the interval is on `p_hit`.

| cell | target | n | n_eff | edge | p | q | train q | validate edge |
|---|---|---|---|---|---|---|---|---|
| `bb_lower_touch` long 10-20 | 5% | 3,236 | 234 | +0.029 | 0.144 | 0.562 | 0.030 | +0.037 |
| `bb_lower_touch` long 0-10 | 3% | 6,728 | 233 | +0.017 | 0.272 | 0.562 | 0.034 | −0.039 |
| `confluence_low` long 10-20 | 2% | 4,157 | 195 | +0.012 | 0.350 | 0.562 | 0.009 | +0.015 |
| `confluence_low` long 10-20 | 3% | 4,157 | 234 | +0.008 | 0.378 | 0.562 | 0.009 | +0.021 |
| `stoch_oversold` long 10-20 | 2% | 6,534 | 383 | −0.009 | 0.652 | 0.711 | 0.009 | +0.020 |
| `stoch_oversold` long 10-20 | 3% | 6,534 | 429 | −0.009 | 0.683 | 0.730 | 0.009 | +0.023 |

**Verdict against the kill criteria (BUILD.md).** Criterion 1 holds on
holdout as on validate: no cell beats its per-ticker-year baseline after
FDR correction. The holdout edge is not negative: most cells sit about
one point above baseline, which is the size of edge `n_eff` near 200-400
cannot separate from zero. The 10-20 drawdown longs, the one thread with
the same sign in train and validate, keep a positive sign in four of six
targets and lose significance in all six. The two-indicator hypothesis
does not stand as a standalone claim. The engine, the forward log and the
model's ranking (ADR 174, `RESULTS` 2026-09-27) are what remain, as the
kill section anticipated.

## 2026-12-13 — An expected return built from the published probabilities runs four times high on the forward log

BACKLOG item 5 and the DECISIONS open item "Wire `P(stop)` into
`expected_net_return`". No `run_id`: a read-only measurement over
`wivie`'s research store, generation `f183b0f5209a4677`. Script and log in
`scripts/hist/e-net-ret-forward-2026-12-13/`.

**What was scored.** The formula option B would ship,

    E[net_ret] = P(target) x gain + P(stop) x loss + P(neither) x other

with P(target) the published `p_touch_5`, P(stop) the historical stop rate
by stop-distance decile (`2 x atr_14 / entry_price`, 0.276 in the tightest
decile to 0.180 in the widest), and the payoffs the mean `net_ret` per exit
bucket and side. Table and payoffs were fit on touch-entry `in_trade` exits
before 2026-07-27. Scored on 6,639 resolved, in-population forward-log
predictions, signals 2026-07-27 to 2026-12-10, 97 signal days, 13 weekly
models. Intervals are cluster-robust by signal date, which ADR 209 finds
overconfident: five months is too few month blocks for its estimator.

| | n | n_eff | stated | realised, 95% CI |
|---|---:|---:|---:|---:|
| E[net_ret], all | 6,639 | 609 | +1.31% | +0.36% (−0.04 to +0.77) |
| E[net_ret], long | 3,518 | 260 | +1.46% | +0.26% (−0.41 to +0.93) |
| E[net_ret], short | 3,121 | 637 | +1.13% | +0.48% (+0.12 to +0.83) |
| P(target) as `p_touch_5` | 6,639 | 663 | 0.415 | 0.335 (0.299 to 0.371) |
| P(stop), decile table | 6,639 | 1,116 | 0.202 | 0.201 (0.177 to 0.224) |

**1. The level is wrong and the sign carries nothing.** 95% of rows state
a positive E. The monthly mean stated +1.05% to +1.77% every month, while
September realised −0.22% and October −0.53%.

**2. Two sources, about equal.** For longs, the formula at the realised
exit rates with the historical payoffs gives +0.90%: 0.56 points of the
gap are `p_touch_5`'s level and 0.64 are the payoffs. For shorts the
split is 0.30 and 0.36. Forward stops lost −7.21% long and −5.88% short
against −5.50% and −4.49% in history, and long timeouts −0.65% against
the +0.37% "other" bucket.

**3. The stop payoff drift is explained, the rest is not.** Forward stops
sat wider, 6.36% from entry against 4.92% long (5.99% against 4.05%
short), because ATR rose. The loss past the stop level held: −0.62% and
−0.51% forward, −0.57% and −0.45% historically. A per-row stop payoff of
`-(stop distance) - ~0.55%` would track it. `p_touch_5`'s level follows
the market (7.5 points low in July, 14.5 high in September, 1 high in
November) under weekly refits, and the timeout payoff drifts with it.

**4. P(stop) from the table holds its level** (0.202 stated, 0.201
realised), and it varies little between rows, so it adds almost nothing
to the ranking.

**5. The ranking survives.** By quintile of E, realised net return is
−0.16%, +0.04%, −0.02%, +0.13% and **+1.82%**. That is `p_touch_5`'s
ranking: the top fifth carries the whole return.

**Decision (owner, 2026-12-13).** Closed, not wired. The published
probabilities, with their recent stated-against-realised rows in the
modal, tell a reader more than a single expected return whose level is
off by a factor of four. `research.predict.expected_net_return` stays
uncalled.

## 2026-12-21 — No calibration layer fixes the level; half the long-side gap is how a signal is counted, and `terminal` fails at most anchors

BACKLOG, "The shipped probabilities are level-biased" (two ideas never
tested) and "The coverage gate watches a family the product does not
display" (answered 2026-09-27 at one anchor). One harness for both:
`scripts/hist/level-calibration-2026-12-21/`, read-only on the workstation
copy (bars to 2026-12-18). Arms, metrics and the decision rule were fixed
in the script's docstring before any number was read.

**Design.** Production's refit (`fit_and_calibrate`, ADR 193's window)
anchored quarterly, 2024-01-06 to 2026-10-03, twelve fits. Each model's
raw probabilities serve the thirteen weekly anchors of its quarter:
calibrate on the 180 days ending T-5d, evaluate on T to T+6d, production's
leakage structure with a staler model. Raw probabilities are identical
across arms, so a difference is the calibration layer alone. At every
anchor the POOLED arm reproduces production's own calibrated values to
3.3e-16. 152 weeks with resolved events, 50,194 evaluated `p_touch_3` rows. H1 is the weeks
before 2025-07-01, H2 from it.

**The four pre-registered arms all lose to production.** `p_touch_3`,
cluster-weighted as the rule specified:

| arm | Brier H1 / H2 | mean \|weekly gap\| H1 / H2 | gap H1 / H2 |
|---|---|---|---|
| POOLED (production) | **0.2329 / 0.2284** | **0.0913 / 0.0651** | +0.031 / +0.019 |
| RECENCY_30 | 0.2334 / 0.2288 | 0.0941 / 0.0671 | +0.024 / +0.016 |
| RECENCY_60 | 0.2329 / 0.2285 | 0.0937 / 0.0655 | +0.028 / +0.018 |
| BREADTH (split at 0.68) | 0.2351 / 0.2291 | 0.1028 / 0.0672 | +0.047 / +0.016 |
| SIDE (long, short) | 0.2366 / 0.2299 | 0.0962 / 0.0666 | +0.035 / +0.020 |

Recency weighting lowers the average gap and raises the weekly one: it
trades bias for noise and gains nothing on Brier. Both splits lose on
every measure, ADR 199's finding again: half the sample per table costs
more than the split explains. On the other five fields recency is mixed:
it helps the adverse heads a little in H2 (`p_adverse_3` 0.2300 to 0.2289)
and ties or loses on the `p_touch` heads, so the six-field mean Brier moves
by less than 0.0002 either way.

**Exploratory, and the reason for the arm below.** The forward log shows
longs stated 10 to 26 points above realised every month from August to
November 2026, counted per signal. The simulated gap above is far smaller
because the harness, like production, weights each cluster once
(`core.folds.cluster_weights`: `cluster_id` groups overlapping signals on
one ticker, a stock that keeps firing as it falls). Counted per signal,
POOLED's long-side gap over the whole period is **+9.0 points** against
+4.0 per cluster, and 2024Q4 reads +22.0 against +17.7 (49.1% realised per
signal, 55.0% per cluster).

**Why, corrected the same day.** A run's length is set by its outcome:
longs in runs of one signal reached +3% 79.2% of the time, runs of two or
three 63.7%, four to six 35.7%. A stock that bounces stops firing, one that
keeps falling fires again. Position inside a run does not matter (48.3% for
the first fire, 49.1% for the second, 48.7% to 49.2% after), so this entry's
first reading, that later fires bounce less, was wrong. Weighting each run
once gives the short, bouncing runs the say of a long falling one, and the
table states their rate to every signal.

**A per-signal table, pre-registered after that gap was seen and before its
numbers were:** the reliability table fitted with every row counted once
(`n_eff` would stay per cluster for the interval). Rule: lower per-signal
Brier and weekly gap for `p_touch_3` in both halves, and cluster-weighted
Brier no more than 0.001 above POOLED.

| `p_touch_3` | POOLED | per-signal table |
|---|---|---|
| per-signal Brier H1 / H2 | 0.2329 / 0.2390 | **0.2269 / 0.2337** |
| per-signal weekly gap H1 / H2 | 0.1148 / 0.0867 | **0.0902 / 0.0703** |
| long gap per signal H1 / H2 | +0.081 / +0.098 | **-0.013 / +0.012** |
| short gap per signal H1 / H2 | +0.070 / +0.051 | **-0.007 / -0.026** |
| cluster-weighted Brier H1 / H2 | **0.2329 / 0.2284** | 0.2349 / 0.2321 |

**By the rule it fails**, on the cluster-weighted Brier (+0.0020 and
+0.0037). What it shows is a choice, not a fix: the two ways of counting
disagree by 5 to 10 points, production publishes the per-cluster rate, and
a reader, the forward log and the modal's trailing realised rate all count
signals. **Adopted by the owner the same day: ADR 220.** Recorded in DECISIONS.md Open items for the owner.

**`terminal` misses tolerance at ten of twelve anchors.** Coverage of the
ten heads on each model's own quarter, within 0.05, cluster-weighted:

| anchor | 2024-01 | 04 | 07 | 10 | 2025-01 | 04 | 07 | 10 | 2026-01 | 04 | 07 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| heads | 5 | 10 | 7 | 6 | 7 | 4 | 10 | 9 | 4 | 8 | 8 | 6 |

Mean 7.0 of 10. The failure has one shape: the upper quantiles sit too low
(mean coverage error q75 -0.030 at 10 days and -0.035 at 5, q95 -0.029 and
-0.025), and the lower ones slightly high (+0.008 to +0.012), so realised
returns land above the fan more often than it says. The 2026-09-27 run's
10/10 came from an anchor (2025-09-26) beside this run's 9/10 at
2025-10-04: one good quarter, not a cured family. Nothing displays the fan
(ADR 172), so no reader sees it.

