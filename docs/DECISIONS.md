# DECISIONS.md

Architecture decision record for `CapitalScan`.

Format: each entry states the decision, why, and what it costs. Status is one of Pinned, Provisional, or Superseded. Never delete an entry. Mark it Superseded and add the replacement below it.

Last updated: 2026-09-10

Recent structural changes: ADR 097 added 2026-08-08 and reverted 2026-08-09
without ever taking effect (its window emptied the train and validate splits
— read the entry before proposing a lookback window again); ADR 094's
2026-08-05 corrections; ADRs 095 and 096 added 2026-08-06; ADR 002 marked
Superseded; the "Phase gates" block rewritten to the seven-phase numbering
(see the note in that section); body order restored to ADR sequence — 035-040
and 093-094 had drifted outside the ordered run; ADRs 098-100 added 2026-08-10
opening Phase 4 (098 defines rho-bar and therefore every confidence interval
in the statistics layer, 100 records a `v_screen` defect ADR 096 created and
left dormant until `cell_stats` holds two configs); ADRs 101-106 added
2026-08-11 from the first real `n_eff` measurement, which redesigned the
headline grid against measured clustering rather than an assumed sample size
(101-103 shrink and repurpose the grid's dimensions, 104 amends ADR 099's
breadth denominator, 105 adds `cell_stats.arm`, 106 supersedes ADR 016 and
removes the short side's regime filter). ADR 011 is superseded in part by 102
and ADR 016 by 106.

**2026-09-09 to 2026-09-10 (ADRs 188-192)** were all found by reading data
rather than code, and four of the five are cases where the output looked
correct. ADR 188: `json_safe` stored every nested dict as a Python repr for
two weeks and four layers each declined to complain, so the reversal badge
read as "no reversal today" -- indistinguishable from a quiet market. ADR
189 removes the near-miss label, on the argument that nobody had ever seen
it (188 had made it NULL since 2026-08-26), so it was a decision not to add
rather than to remove. ADR 190: `p_touch_*` is side-adjusted and the label
said `+`, so a short-side reader saw a bullish number on a bear reversal --
the tooltip had been correct the whole time, one hover away. ADR 191:
`predictions.event_id` was copied verbatim into a store that mints its own
`events.id`, leaving **3,035 predictions pointing at the wrong event**, all
of which resolved and joined cleanly. ADR 192 reverses ADR 174's
piecewise-constant calibration after 498 predictions came back with 9
distinct published values and 142 tickers tied at one number; the original
objection was correct about interpolating the point alone and is answered
by interpolating the interval with it.

ADRs 107-109 added 2026-08-12 to 2026-08-13 (serving-layer cell selection, the
close-confirmed reversal signal, and the band-date correction to it); ADRs
110-111 added 2026-08-16 to 2026-08-17 and were missing from the index table
until 2026-08-17 — the same defect ADR 094 had, and the reason the index and
body counts are now checked together. ADR 112 added 2026-08-17 recording that
ADR 033's first kill criterion fired: three configurations measured end to end,
zero cells surviving FDR correction on either split. ADRs 013, 017, and the
Phase 6 gate block were corrected the same day to drop "regime-filtered short",
a category ADR 106 superseded on 2026-08-11 and which survived in three places.
ADR 113 added the same day answering ADR 093's Provisional condition, which
ADR 112 had triggered: Phase 6 opens, at twenty heads rather than fifty-six,
with a fifth promotion check and a kill criterion of its own fixed in advance.

---

## Index

| ID | Title | Status |
|---|---|---|
| 001 | Two universes: train wide, trade narrow | Pinned |
| 002 | Ten years of history, 2015 forward | Superseded by 035 and 040 |
| 003 | Compute indicators in-house | Pinned |
| 004 | Indicator parameters pinned once | Pinned |
| 005 | Signal fires on intraday touch, not close | Pinned. Scope narrowed by 108 |
| 006 | One signal implementation, shared by backtest and live | Pinned |
| 007 | Five exit conditions, measured separately | Pinned |
| 008 | Stop scaled to ATR, fixed 3% as control | Pinned |
| 009 | Target swept over 3% to 5% | Pinned |
| 010 | Intrabar ordering resolved conservatively | Pinned |
| 011 | Continuous features, headline grid capped at 12 cells | Superseded in part by 102 (the cap survives as a number; the reasoning does not) |
| 012 | Benchmark is three arms plus DCA comparison | Pinned |
| 013 | Baseline computed per ticker-year | Pinned |
| 014 | Health filter is causal and re-evaluated quarterly | Pinned |
| 015 | Drawdown from 52-week high is a first-class dimension | Pinned |
| 016 | Short side restricted to failed-health regime | Superseded by 106 |
| 017 | Upper-band signal drives trim, not naive short | Pinned. Expected ranking amended by 106 |
| 018 | Options deferred to Phase 7 | Pinned |
| 019 | Train, validate, holdout splits by date | Pinned |
| 020 | FDR correction on the cell grid | Pinned |
| 021 | Nothing heavy runs in a request path | Pinned |
| 022 | Neon Postgres as the single store | Superseded by 053 |
| 023 | Job hosting split across Actions and Modal | Superseded by 039/080 |
| 024 | Five-minute polling during market hours | Provisional |
| 025 | No text-to-SQL, six typed tools only | Superseded by 074 |
| 026 | Guardrails enforced in code, not in the prompt | Pinned |
| 027 | MCP server built after Phase 4 | Provisional |
| 028 | Quantile LightGBM, no reinforcement learning | Pinned |
| 029 | Forward log is immutable | Pinned |
| 030 | Model promotion gated on calibration | Superseded by 067 |
| 031 | VIX stored as a daily column | Pinned |
| 032 | Tax reported pre and post | Provisional. Amended 2026-08-13: long-term rate added |
| 033 | Kill criteria fixed in advance | Pinned |
| 034 | Provenance on every generated row | Pinned |
| 035 | Union universe, 2010 start, ADRs only | Pinned |
| 036 | SEC EDGAR historical earnings, Finnhub forward | Pinned |
| 037 | Hourly bar archive starts now | Pinned |
| 038 | Neon Launch tier | Pinned |
| 039 | Local hardware for development | Pinned |
| 040 | Ingest 2009, events 2010 | Pinned |
| 041 | float64 in compute, numeric in storage | Pinned |
| 042 | Delisted tickers retained, era reporting instead | Pinned |
| 043 | Advisory only, no execution path in v1 | Pinned |
| 044 | Fast Stochastic agreement as a tolerance | Pinned |
| 045 | Stochastic crossover is a feature, never a gate | Pinned |
| 046 | Mid-band exit optional, default off | Pinned |
| 047 | Three-number output contract: terminal, peak, reachability | Pinned |
| 048 | Execution-ready seams built now, execution absent | Pinned |
| 049 | v1 scope is detection, scanning, notification | Pinned |
| 050 | Live call overlay, no historical option backtest | Pinned |
| 051 | Indicator registry with declared warmup | Pinned |
| 052 | Progress reporting standard | Pinned |
| 053 | Two-store split: local research, cloud serving | Pinned |
| 054 | Notifier protocol, three channels | Pinned |
| 055 | Frozen universe CSV committed to the repo | Pinned |
| 056 | Cluster tagging replaces position blocking | Pinned |
| 057 | Multi-signal emits one row with strength | Pinned. Short ranking extended by 108 |
| 058 | Both sides computed, only long surfaced | Pinned. Surfacing clause superseded 2026-08-13 |
| 059 | Default config validated before sweeping | Pinned |
| 060 | Backtest is deterministic, config-hashed | Pinned |
| 061 | Randomization null over parametric tests | Pinned |
| 062 | Dual baselines, empirical headline | Pinned |
| 063 | LightGBM over sequence models | Pinned |
| 064 | Eleven independent heads, timeout-return targets | Pinned |
| 065 | Purged walk-forward CV, cluster-weighted | Pinned |
| 066 | Nightly inference, t-1 invariant | Pinned |
| 067 | Four-check promotion gate | Pinned |
| 068 | Single model, sector as categorical | Pinned |
| 069 | Live inference at trigger, nightly batch for screener | Pinned. Supersedes 066 |
| 070 | Serving API is pure SQL, ten endpoints | Pinned |
| 071 | Auth deferred to final development stage | Pinned |
| 072 | Shared handler layer, two transports | Pinned |
| 073 | Personal trade log and exit push notifications | Pinned |
| 074 | Seven tools, closed enums | Pinned |
| 075 | Validator requires sourcing, not advice avoidance | Pinned |
| 076 | Database views are the shared contract | Pinned. Refines 072 |
| 077 | Model choice is config, Haiku-first routing | Pinned |
| 078 | Inference stays with the poller, not on Vercel | Pinned |
| 079 | Three environments, no staging | Pinned |
| 080 | Task Scheduler with catch-up, scheduled_runs table | Pinned |
| 081 | Native Windows, Linux only in the Postgres container | Pinned |
| 082 | Allowlist WIP snapshots, no full-repo auto-commit | Pinned |
| 083 | Backup tiers, forward log is the irreplaceable asset | Pinned |
| 084 | Poller gaps accepted and logged | Pinned |
| 085 | Test tiers weighted by failure silence | Pinned |
| 086 | External indicator verification, semi-automated | Pinned |
| 087 | Random-walk null test is the primary statistical guard | Pinned |
| 088 | cell_id is derived; serving views pin split to validate | Pinned |
| 089 | MFE unclamped; look-ahead guarded by signature, not shift alone | Pinned |
| 090 | Absence is None, never NaN; debounce keys on a tuple | Pinned |
| 091 | Config resolution lives in jobs, not core | Pinned |
| 092 | Exit thresholds are ExitParams fields, never literals | Pinned |
| 093 | Terminal quantiles expand to five horizons; peak-within-horizon family added 2026-08-09 | Provisional. Authorizes a Phase 6 rewrite of DESIGN §7.4 |
| 094 | Path table is source of truth; labels are derived views | Pinned |
| 095 | Exit thresholds in SQL are a second exit implementation | Provisional. Authorizes a Phase 5 rebuild of `v_positions` |
| 096 | `cell_stats` is keyed by config, not by cell alone | Pinned |
| 097 | Backtest reads events only within a rolling 2-year window | Superseded by 019/009. Reverted 2026-08-09, never in effect |
| 098 | Effective sample size: overlapping windows, co-fire weighting, stored per-era table, factor-implied diagnostic | Pinned. `k_bar` correction superseded for `cell_stats` by ADR 209; `rho_era` kept as a diagnostic |
| 099 | Market breadth as a reporting split, not a grid dimension | Pinned |
| 100 | Three Phase 4 contract corrections: v_screen config scope, cell_key wording, exit_mix semantics | Pinned |
| 101 | Drawdown buckets reduced from four to two; 20%+ measured and permanently suppressed | Pinned |
| 102 | Headline grid is 2 sides x 3 signals x 2 buckets, pooled across eras | Pinned. Supersedes ADR 011's grid composition. Amended by 108: fourteen cells |
| 103 | Era is reporting only, never a tested family; era 2024+ is the holdout | Pinned |
| 104 | Breadth denominator is the train universe, not the trade universe | Pinned. Amends ADR 099 |
| 105 | `cell_stats.arm` separates measured populations from recommended ones | Pinned |
| 106 | Short entries use the same universe and criteria as long | Pinned. Supersedes ADR 016 |
| 107 | `v_screen` selects the cell pooled over `signal_strength` | Pinned |
| 108 | Close-confirmed detection, alongside intraday touch | Pinned. Amends 005's scope and 057's ranking. Band date amended by 109 |
| 109 | Close-confirmed band is the same day's, not the prior day's | Pinned. Amends 108 |
| 110 | The raw %K is the trigger; the smoothed %K must agree within 5 points | Pinned. Supersedes the 2026-08-05 `stoch_source` A/B note |
| 111 | `--actionable`: a long needs confluence, a short needs confluence and confirmation | Pinned. Serving-layer only |
| 112 | ADR 033's first kill criterion fired: the two-indicator hypothesis is retired as a standalone returns predictor | Pinned. Fires 033. Retires 015's central claim; downgrades 093's prior |
| 113 | Phase 6 opens: the model is a distinct hypothesis from the cell grid, sized down and gated harder | Pinned. Answers 093's Provisional condition; amends 064's head count and 067's gate. **Check 5's baseline amended by ADR 167** |
| 114 | The screener's default is the event feed; statistics are one action away | Pinned. Follows 112. Governs `screen_signals` and `/` |
| 115 | `v_positions` reads a settings row, not a generated DDL | Pinned. Resolves 095's deferred rebuild; reverses its stated preference |
| 116 | `v_ticker_state` reads one row per ticker instead of sorting three million | Pinned. 1000x on `v_positions`; corrects a Session 15 measurement |
| 117 | The poller reports every confluence and says how far it is from a reversal | Pinned. Amends 108's display half; diverges from 111 on purpose |
| 118 | MCP is for LLM callers; deterministic reads go straight to the views | Pinned. Resolves the Session 17 blocker; confirms 070 and 076 |
| 119 | The screener shows what fired today; `market_date()` defines "today" | Pinned. Adds `v_screen_live`; fixes `v_screen`'s missing config filter |
| 120 | `v_chart` returns one row per bar; markers are arrays | Pinned. 963 rows for 275 days; applies 119 to the last view missing it |
| 121 | The ticker chart pages its own history through an API route | Pinned. Right edge stops at today; dragging left fetches a year |
| 122 | Detection records trade-universe membership instead of being filtered by it | Pinned. SMCI: 192 band touches, 0 events. Statistics population unchanged |
| 123 | The screener shows the poller's intraday reversal, marked as intraday | Pinned. Surfaces 117's live judgement; three renderings, not two |
| 124 | The screener is a record of the session, not a clustered sample | Pinned. 19 fires became 4 overnight; a feed is not a sample |
| 125 | A migration carries its SQL as a literal, never as an import | Pinned. ADR 122 broke every fresh replay; applied to all seven |
| 126 | `v_stats` projects `arm` | Pinned. The screener's stats toggle had been broken since Session 17 |
| 127 | The poller clock is timezone-aware | Pinned. Every stored poller timestamp was four hours early |
| 128 | Today's session is a candle in its own table | Pinned. `bars_live`; a partial row in `bars` would be silent look-ahead |
| 129 | `in_trade` fails closed | Accepted, not executed. 11.9% of train was admitted by a missing snapshot |
| 130 | The chat route holds the tool loop, and holds nothing else | Pinned. Implements ADR 118 for `/chat`; no Python runs in the request path |
| 131 | What moves during a session is polled by the client, not re-rendered by the server | Pinned. Completes ADR 128 |
| 132 | The caller names the grain; the default is the compatible one | Pinned. Closes backlog item 2; `GRID_ENTRY_KIND` unchanged |
| 133 | The ticker history reads a grain that is defined for every signal type | Pinned. Adds `v_ticker_events` |
| 134 | A live price exists only during the session | Pinned. Adds `market_is_open()`; completes ADR 131 |
| 135 | A universe evaluation must rest on data from inside the period it describes | Pinned. First consumer for `UniverseParams.rebalance_freq`; no `config_hash` move |
| 136 | No edge interval is stored, and the rate interval answers the question | Pinned. Rejects DESIGN 11.2's edge bar as specified |
| 137 | The served subset is three years, and ADR 053's sizing predates the chart | Pinned. Amends ADR 053's estimate, not its decision; implements `cscan sync` |
| 138 | The deployment authenticates itself, and opening it is an explicit act | Pinned. Disabled by request — `SITE_AUTH_DISABLED=1`; **narrowed by ADR 162**, which decides it stays off while the site is LAN-only |
| 139 | The screener links out to a stored chart, and the indicators live on someone else's server | Pinned |
| 140 | The nightly is authoritative for every grain, and the poller's observation is not an entry price | Pinned |
| 141 | The screener sorts in SQL over the whole day, and shows all of it | Pinned |
| 142 | Agreement means agreeing about the state, not being close | Pinned. Supersedes ADR 044's rule as the sole test; forces a `config_hash` move and a full rebuild |
| 143 | The universe is seeded from two sources, and the floor drops to $20B | Pinned. Moves `config_hash` to `f66729c7eda212a4` |
| 144 | The long side gets its own close-confirmed type, defined dormant | Pinned, **not enabled**. Mirrors ADR 108/109 onto the long side |
| 145 | Market cap prices split-adjusted closes against split-adjusted shares | Pinned. Extends ADR 014's filter; same defect class as `adr_adjusted_shares` |
| 146 | The x1,000 share-scale class is caught by local shape, not by bounds | Pinned. Closes the gap `SharesPlausibility` documented and left open; extends ADR 145's rebuild |
| 147 | ETFs do not train; a missing sector stops the build | Pinned. Implements ADR 068 for Phase 6; blocks Session 22; no `config_hash` move |
| 148 | `tickers.sector` speaks one vocabulary, and it is GICS | Pinned. Completes 147 and tightens its gate; unblocks Session 22; no `config_hash` move |
| 149 | The watch universe is a sibling of the trade universe, not a relaxation of it | Pinned. Extends ADR 001 to three universes; `in_trade` and ADR 112's population untouched; no `config_hash` move |
| 150 | A provisional poller row is superseded at the nightly, not indefinitely | Pinned. Completes ADR 140; the nightly sweeps unreconciled `poll_` rows; no `config_hash` move |
| 151 | `run_events` does not tag clusters | Pinned. Enforces Ruling C5; cluster-head filtering in `cell_stats` is unchanged and still load-bearing for ADR 112 |
| 152 | Postgres on the Pi waits for the network rather than binding a wildcard | Pinned. Enforces PI_MIGRATION §2; boot-order drop-in on the cluster unit; no `config_hash` move |
| 153 | The poller pushes to serving every tick | Pinned. Extends ADR 053 with a second sync path; gives ADR 150's sweep a serving target; no `config_hash` move |
| 154 | An ETF is in the trade universe unconditionally | Pinned. Amends 149's `crit_mcap` requirement for funds; completes 147; ADR 112 wants re-measuring |
| 155 | Quantile coverage fails and DESIGN §7.6 has no repair for it | **Decided 2026-08-26: option C**, conformalised, calibrated on normal years excluding 2022 |
| 156 | ETF market cap: `netAssets` disagrees with `sharesOutstanding` | **Decided 2026-08-26: option B via (i)**. **Addendum 2026-09-01:** the disagreement is staleness, not units; no migration, the fix arrives at the next quarterly evaluation |
| 157 | `events.sector` is a current snapshot, and that is accepted look-ahead | **Decided 2026-08-28.** Moved out of `BACKLOG.md`; no point-in-time GICS source exists, `universe.mcap_usd` shows the shape a fix would take |
| 158 | The poller should write serving directly, not research | **Proposed 2026-08-28, not implemented.** Removes research from the live write path; frees the workstation during market hours |
| 159 | Superseded sweep generations are archived out of the database, not kept in it | **Decided 2026-08-31, applied.** Narrows ADR 096; 12 arms moved to gzipped CSV, DB 48 GB -> 19 GB; no `config_hash` move |
| 160 | Scheduled jobs resume on boot and retry on failure | **Implemented 2026-09-01.** `OnBootSec` + bounded `Restart=on-failure` + a 19:00 nightly retry + `cscan resume-check`; no `config_hash` move |
| 161 | The shipped exit policy is 5% + ATR k=2.0, chosen against the sweep winner | **Decided 2026-08-29, recorded 2026-09-01.** Stopless won on mean in every era and costs 11 points of worst case; k=2.0 gains 3.1 bp over k=1.5 at no tail cost. Config of record `0523841076f47293` |
| 162 | Site auth stays off while the deployment is LAN-only | **Decided 2026-09-01.** Narrows ADR 138's pin; revisit only if the site is reachable off-LAN |
| 163 | `events.id` is local to its store; the natural key is the identity | **Implemented 2026-09-01.** Narrows ADR 158. Fixes the sync `events_pkey` collision; `pull_live_records` nulls `event_id` and resets research's sequences |
| 164 | The two research machines are functionally identical, not literally | **Decided 2026-09-01.** PG 16.14/17.11 and Python 3.14/3.13 accepted; do not align. **Reopening clause fired 2026-09-03 (ADR 171)**: CI aligned to 3.13, floor to `>=3.13`; the workstation/`wivie` difference itself stands |
| 165 | Returns count every fire; `cell_stats` keeps the cluster-head filter | **Implemented 2026-09-01.** Adds `research/returns.py` and `cscan stats returns`; the filter is not invariant to a swept `max_hold_days`. No `config_hash` move |
| 166 | Cluster-robust variance replaces the mean-size `n_eff` correction | **Amended and implemented by ADR 209 (2026-11-18).** Month blocks, not dates; placebo inflation |
| 167 | Check 5's baseline is global, not per-ticker-year | **Decided 2026-09-02.** Amends ADR 113. Ticker-year overlap across a temporal split is zero, and the faithful reconstruction would be an oracle; per-sector and per-ticker reported beside it, gating nothing |
| 168 | `watch_reason` gains `near_trade`: `crit_rel_return` alone barring `in_trade` | **Decided 2026-09-02.** Amends ADR 149. `crit_mcap`, `crit_above_sma200`, `crit_sma200_slope` all true, `crit_rel_return` not true (`False` or `None`) — the same "one named failure" shape as `pullback`. No `config_hash` move; existing rows unbackfilled until the next `cscan universe --quarter` |
| 169 | TabFM evaluated against ADR 063's LightGBM baseline, gated on running on `wivie` | **Measured 2026-09-03. The gate fails.** On `wivie`, a 250-row context takes **231 s for one row** of inference at 7.04GB RSS on a 7.6GB box; ADR 170's model scores all 34,195 validate events in 91 ms on a CPU. On the workstation GPU it runs but loses to LightGBM. Two claims in the original text were wrong and are corrected below. Originally proposed: Google's zero-shot tabular transformer (released 2026-06-30) directly contests ADR 063's "gradient boosting dominates tabular data at this scale" — TabArena beats tuned LightGBM/XGBoost across 700-150k rows and supports native quantile output. Deployment target is `wivie` (measured: i5-7200U, 4 threads, 7.6GB RAM, no discrete GPU), against TabFM's own stated ~40k-row/24GB-GPU ceiling. Nothing measured yet; salvaging a piece (its representation, not the whole model) is on the table alongside full adoption |
| 170 | The distributional model is multi-task: one trunk, four heads, CRPS | **Measured 2026-09-03, not promoted.** One shared trunk, four softmax-over-bins heads, summed CRPS. Beats ADR 113's twenty independent LightGBM heads on 16/20 (14 beyond seed spread) and lifts coverage 14/20 -> 17/20; **both directional q50 heads beat a constant for the first time**. Gate still fails (coverage 17/20, not 20/20), so nothing is promoted. Adds `core/distributions.py` and `research/neural.py`; torch is an optional extra |
| 171 | CI moves to Python 3.13 and the floor moves with it | **Decided 2026-09-03.** Invokes ADR 164's reopening clause; amends it for CI only. mypy failed in CI and nowhere else because the 3.11 interpreter resolves numpy 2.4.6 (stubs type `np.mean` as `Any`) against 2.5.1 on the workstation. **CI was the outlier**: `wivie` and the Pi both run 3.13.5. Dropping `wivie` to 3.11 was rejected, it relocates the mismatch and imports the old numpy into production. `requires-python` moves to `>=3.13` because a floor nothing tests is not a floor |
| 172 | The holdout is spent: dispersion ships, direction does not | **Decided 2026-09-04.** 79,956 holdout events, 2024-2026. Dispersion generalises (mean improvement +7.98% -> **+7.71%**, coverage 14/20 -> **17/20**, `peak_h5_q95` 22.72 -> **23.34**); the directional heads go negative (`terminal_h5_q50` +0.36 -> **−0.72**). Session 24's directional headline is withdrawn. Calibration decays 0.018/0.031/0.048 across 2024/25/26, so refits must be scheduled. **ADR 019's "once" is used** |
| 173 | `signal_type` must be a feature: the model was never told the direction | **Decided 2026-09-04.** Neither `signal_type` nor `side` is in `FEATURE_COLS`, and `fwd_ret_*` is the raw price return, not the position return (train medians: longs +0.549%, shorts +0.282%, both positive). So the directional head predicted a 38/62 mix of opposing populations without being told which — **mis-posed, not unanswerable**. Explains why `peak_ret_*`, which IS side-adjusted, works. Measurable only on validate now |
| 174 | `p_touch` is the shipped product, and its interval is empirical | **Decided 2026-09-05.** Second checkpoint after ADR 172. `touched_3pct` is exactly `peak_ret_5d >= 0.03`, so `exceedance()` on the fitted peak head IS `Prediction.p_touch_3` -- calibrated, monotone across ten deciles, AUC 0.607-0.771, **no retraining**. Ships the probability rather than the fan. Invariant 8's interval is **empirical** (Wilson on the reliability bucket's realised rate at its `n_eff`), not the ensemble spread, which measures seed choice rather than uncertainty. `predict()` stops returning `NotFound` |
| 175 | The adverse head reads a fixed window, not `mae` | **Decided 2026-09-05.** Completes `p_adverse_*` and the other two terms of `E[net_ret]`. `events.mae` is adverse excursion **until exit**, so `ExitParams` is baked into it and every sweep would silently redefine the target. Adds `trough_ret_{1,2,3,5,10}d` as the exact mirror of `peak_ret_*` from `path.adverse`, which is already side-adjusted. `p_adverse_3 = P(trough_ret_5d <= -0.03)`, read off the same CDF. Heads 4 -> 6, so ADR 174's tables refit |
| 176 | Predictions are gated on market breadth | **Decided 2026-09-07.** `p_touch` is calibrated everywhere and only *ranks* in some regimes. Below 0.68 universe breadth: AUC **0.6255**, skill +5.62% (n=6,078). At or above: **0.5154**, −0.56% (n=3,037), and the low band inverts. Publish the probability always, gate the ranking. A gate, not a suppression -- the number is trustworthy, the ordering is not. Found by searching validate; `cscan outcomes` is the clean test **AMENDED 2026-09-25: the forward log refutes the ranking claim** -- AUC 0.6381 above the floor against 0.6108 below, the opposite of the validate finding, on 9,656 resolved predictions. What splits is the base rate (0.5587 / 0.4042) and therefore calibration, not ranking. Gate stays dormant and unwired; `cscan breadth` stays scheduled |
| 177 | The model trains and serves on `touch` entry, not `next_open` | **Decided 2026-09-08, corrected same day.** The first measurement included `breach_depth`, which is **look-ahead under a touch entry** (it reads the session's low); a test caught it. Re-measured without it, `p_touch_3` skill +6.57% -> **+10.14%** and `p_adverse_3` +3.83% -> **+7.17%** -- the decision holds, the adverse gain was two-thirds leak. `breach_depth` deleted (worth 0.0003 AUC where legal); every field improves, bias stays +0.0000. A `next_open` label measures from a price the features never saw, and the overnight gap is noise in the *label*. Costs the stochastic-only signals (no fill price, 42% of rows) -- but **zero** of those share a ticker-date with a confluence row, so confluence retains the stochastic condition entirely. Does not move `config_hash` |
| 179 | The model refits on a rolling window; the forward log is never trained on | **Decided 2026-09-08.** Coverage error grows with distance from the training window (2024 0.0182 -> 2026 0.0480) and **46,232 labelled events** sit outside it -- 49% more than the 94,054 trained on. Weekly refit, all three bounds rolling. **`outcomes` is never trained on**: it is the only estimate nothing has iterated against, and training on it converts it irreversibly. Newly closed labels enter training only after serving as forward-log evidence |
| 180 | Serving scores only the signal types the model was fitted on | **Decided 2026-09-08.** **4,207 of 8,699 predictions (48%) were extrapolation**: `stoch_oversold`/`stoch_overbought`, of which the training frame holds **zero** rows, shipped with a calibrated probability, a CI and an `n_eff` formatted exactly like the 4,492 legitimate ones. Cause is a correct guard -- `build_training_frame` drops NULL labels (removing them), `build_serving_frame` drops `LABEL_COLS` outright per ADR 174 (so it cannot filter). Measured on 5,986 resolved forward-log rows, Brier skill against each population's own base rate: in-population **0.079** (pred 51.7% vs actual 57.1%), outside **0.021** (pred 52.3% vs actual 49.0%) -- the model gives both ~52% while their real rates differ by 8pp, and the error flips from understating to **overstating**. Serving now filters on `predictor.trained_signal_types`, read off the fit, never a literal list. Existing rows flagged via `predictions.model_scored`, not deleted: their 1,966 outcomes are the only off-distribution measurement the project has. `v_forward` stays unfiltered. Does not move `config_hash` |
| 181 | A fitted predictor is persisted, and refused on any mismatch | **Decided 2026-09-09.** Amends ADR 174/175's "refit, never load a pickle". A signal must carry a prediction when it reaches the screen; refitting on a cadence costs **24 model fits and ~11 min per run** (~4h45m/day at 15-min cadence) and buys nothing, since both paths score the same live features and differ only by one day of labels on 91k rows. **The 11 minutes is training; the forward pass is milliseconds.** The old rule stopped a fit outliving its feature code -- a real failure, but caused by loading unchecked, not by persisting. So: persist, and refuse on any `config_hash` **or** `git_sha` mismatch. Neither is redundant -- `config_hash` catches a sweep moving the population, `git_sha` catches a feature reordered in code, which no config hash sees. `.npz`+JSON not pickle: the file travels to the Pi and must not execute on load. `core/inference.py` reruns the net in numpy (4 matmuls, GELU, softmax) so the Pi needs no 2GB ARM torch wheel; parity with torch is tested to 1e-5 because a drifting second implementation is worse than none. Does not move `config_hash` |
| 182 | Phase 6's two remaining gates, restated | **Decided 2026-09-09.** Two of four are met. The Brier gate was under-specified on **population** (ADR 180: in-population skill 0.079 vs 0.021 outside) and on **family** (the aggregate hid an inversion -- `peak` 10/10, `trough` 10/10, `terminal` 6/10, and only the first two reach a surface); restated as beats-base-rate on the fitted population, per family, displayed families first. "Reliability diagram renders" was a UI gate for an evidence gate -- the data already shows the shipped value missing its own 95% interval in **six of eight** buckets; restated so that fact must be visible, not merely charted. "Promotion gate rejects a flattened model" stands unchanged and is now the most important: 45 tests pass and none makes the gate refuse anything. Does not move `config_hash` |
| 183 | `in_watch` events are scored cosmetically, and say so | **Decided 2026-09-09.** A reader clicking any ticker expects a number; 8,780 recent `in_watch` events had none. **Cannot be fixed by training on them**: `peak_labels` labels `in_trade` rows only, so `in_watch` has **347 trainable rows against 94,335** -- they are priced but unlabelled. Removing that filter is a model change needing measurement, not a display change. So: serve them flagged. `include_watch=True` widens serving to `TRADE_OR_WATCH`; training keeps `TRADE_ONLY`. `predictions.cosmetic` is separate from ADR 180's `model_scored` on purpose -- that one answers "was this signal *type* fitted", this one "was this *population*", and a row can be a fitted type on an unfitted population. The caveat **replaces** the normal one and opens by default: "rank, not exact odds" still asserts the ordering means something, and here it does not. Off by default so `nightly` cannot start writing extrapolation. Does not move `config_hash` |
| 184 | The refit is weekly; everything else scores from the artifact | **Decided 2026-09-09.** `cscan predict` refits AND scores, and ADR 181 put the whole command in `nightly`. Wrong, and not mainly on cost: **a refit replaces the model**, so nightly retraining means Monday's and Tuesday's numbers came from different models with nothing on the surface saying whether the signal moved or the model did. Split: `weekly` refits (~11 min, after the backtest that wrote this week's labels -- order is load-bearing), `nightly` and the live path score from the artifact in milliseconds. A stale artifact is reported and skipped in both, never fatal: everything above it is committed, and **a week-old model is a known quantity; no model is not.** This is what makes per-fire scoring possible -- it could not work while the model was replaced nightly. Does not move `config_hash` |
| 185 | The fitted model travels in the database | **Decided 2026-09-09.** The Pi scores from a saved artifact, so the artifact must reach it. `scp` makes the autonomous path depend on ssh keys between two boxes and breaks differently after the `wivie` cutover, when the pushing machine changes. The Pi already holds a serving connection; one `model_artifact` row rides it. `weekly` publishes after the refit, `predict --serving` fetches before scoring, no-op when the local copy matches (the poller asks every 20s, payload is 3.6 MB). One row per `config_hash`, replaced -- an append-only log would let a scorer prefer a half-written row. `bytea` with `STORAGE EXTERNAL`: already compressed, so TOAST would re-compress for nothing. Publish failure is reported, never fatal. Does not move `config_hash` |
| 186 | The staleness guard is a design fingerprint, not `git_sha` | **Decided 2026-09-09.** Corrects ADR 181. Measured: the Pi refused a good artifact because the only intervening commit added a `--serving` CLI flag, which cannot reach the design matrix. `git_sha` is a proxy for "did the feature code move" and a poor one -- it moves on docs, CSS, comments -- and with a weekly refit the Pi would spend most of the week unable to score. **A guard that fires on changes it can prove are irrelevant gets worked around, and then it guards nothing.** Replaced by a hash of the feature columns **in order**, categorical levels **in order**, network shape and `IMPUTE_COLS` -- **stricter** where it matters, since it catches a reorder that an amended commit would hide from `git_sha`. The sha is still recorded, just not gated on. `ARTIFACT_VERSION` -> 2. Does not move `config_hash` |
| 187 | The harness validates the universe, not the cosmetic rows | **Decided 2026-09-09.** The gate failed with entry 2, exit 7, non-overlap 328 after the event count went 1.38M -> 10.8M. Proved per slice before changing anything: `in_trade` (1,129,486) **all five PASS**, `in_watch` (769,089) **all five PASS**, everything fails. All 337 violations come from the 8.9M out-of-universe rows ADR 178's cosmetic backfill priced -- never produced by the engine whose invariants these checks assert. Scoped to `in_trade OR in_watch`. The boundary is principled: **the harness validates rows that enter a statistic**, and cosmetic rows enter none -- `non_overlap` exists so a position is not double-counted, which has no content for a row nothing counts. `in_watch` stays in scope on evidence, because it is shown as guidance and it passes. Rejected: keeping the full population with known failures -- **a gate expected to fail is a gate nobody reads**. Does not move `config_hash` |
| 188 | `json_safe` recurses, and both reversals reach the screener | **Decided 2026-09-09.** `db_io.json_safe` handled scalars and ended in `return str(value)`, with no branch for `dict`. `append` routes every dict field through `json_safe_payload`, which walks the **top level only**, so from 2026-08-26 every nested container was stored as a Python repr: `"{'above_band': True, 'confirmed': False}"`. **Four layers declined to complain** -- a fallback that stringifies anything cannot fail, JSONB accepts a string, `->>` on a string returns NULL not an error, and the tests asserted key presence, which a repr satisfies. It reached the reader as "no reversal today", indistinguishable from a quiet market. Boundary exact: 1,871 broken / 544 correct; the two COPY commits at that boundary were innocent. Scope was wider than the reversals -- `call_overlay_json.strikes` (1,042) and `runs.params.config`, the entire resolved config of 106 backtests. **Backfilled, not accepted**: 6,761 values research / 6,672 serving, 0 parse failures, `ast.literal_eval` rather than recompute so the rows carry what the poller actually decided. With the data readable, ADR 144's **bull reversal** turned out computed since 2026-08-21 and projected nowhere; four columns added on their own lateral, one badge component for both sides, `aboveBand` renamed `beyondBand` in TS because the dataclass's side-relative docstring does not travel to a React prop. **Rule: a coercion function whose fallback is `str()` needs a test per container type, not per scalar type.** Not fixed, in BACKLOG: the badge still freezes at fire time (`_already_fired` writes one report per ticker/day), which is why EXPE shows its 09:46 near-miss and not the close. Does not move `config_hash` |
| 189 | Only a confirmed reversal gets a label | **Decided 2026-09-09.** Amends ADR 117, which chose to show every confluence with its distance from confirming rather than only the ones that confirmed. That reasoning is unchanged and still lost: what ADR 117 could not weigh is how it reads **in place**, because the column had never rendered -- ADR 188's JSON bug made every reversal field NULL from 2026-08-26, so the decision was made against a mock-up and reviewed against a blank column. In place, `0.42 ATR vs open` is a bare number where a badge should be, on the **majority** of rows (20 near-miss cells against 9 confirmed on the first page that rendered). **Only the promotion is lost**: `open_gap_atr` is still written every tick, still projected as `rev_open_gap_atr`/`bull_rev_open_gap_atr`, still in the payload -- restoring the badge is a display change against data that never stopped being collected. The **`beyondBand` guard stays untouched**: it stops a long-side row reporting a short-side measurement (DAL, `-1.99 ATR vs open` on a `confluence_low`), which is correctness, not volume. Tested as a negative across all three non-rendering states rather than per side. Does not move `config_hash` |
| 190 | A probability label names its own direction | **Decided 2026-09-09.** `p_touch_*` is side-adjusted at the source -- `peak_labels.py` builds `path.favorable` as `(high-entry)/entry` for a long and `(entry-low)/entry` for a short -- so on a short it is the probability of a **fall**. The label read `Reaches +3% in 5 days`. Found by the user on VOD (`bear_close_above_upper`, short, 47.8%), read as the model forecasting a 3% *rise* on a confirmed bear reversal; it meant a 3% fall. **Wrong in the worst available direction** for an advisory tool -- a reader either abandons a good short or takes the opposite position. Three layers were already correct and are why it survived: the tooltip ("in the signal's own direction"), the modal group header ("In the signal's direction"), and `p_adverse_*`, which carries a comment explaining it avoids "falls" *because* the quantity is side-adjusted -- the touch labels never got the same treatment, so the accurate wording sat one hover away from a label contradicting it. Fixed with `modelFieldLabel(field, side)`: `Falls 3% in 5 days` on a short, `Rises` on a long, adverse flipped. **"In favour" rejected as primary** -- accurate but still makes the reader translate, and not translating is the failure; kept as the side-less fallback, because a missing direction is recoverable and a wrong one is not. `side` joined from `events` on the natural key, not a `CASE` on `signal_type` (invariant 2). **No number changed** -- display only. Does not move `config_hash` |
| 191 | A surrogate reference is remapped at the sync boundary | **Decided 2026-09-09.** `events` syncs on a natural tuple, so serving mints `events.id` from its own sequence; `predictions` syncs on `("id",)` and carried `event_id` **verbatim** — a research id interpreted on serving. Measured on 20,200 serving predictions: 7,403 matched no event and **3,035 matched the WRONG one** (PRGO's 2026-08-05 prediction pointed at an SMTC event from 2020-07-13, NRG's at PKX from 2018). Those links resolve and join cleanly. Invisible because `v_screen_live` stopped joining on `event_id` in `d5e91a7c3b48`, so nothing read the broken column — and **a dangling id is findable with an outer join while one that resolves to the wrong row is invisible to every check that asks whether it joins**. The codebase already knew the hazard the other way (`pull_live_records` nulls `signal_reports.event_id`; `_drop_surrogate_id` exists because this collision failed the 2026-09-01 nightly); the push direction was the one place it was not applied. `Remap` rewrites the surrogate at write time from the natural key, bounded by the keys present (5.4M serving events, 41 distinct prediction dates); a miss becomes NULL, because an id from the other store is not a worse answer than NULL but a confidently wrong one. `predictions` still keys on `("id",)` — only the reference moves, not the identity — which is what keeps `outcomes.prediction_id` working (5,986/5,986 verified). Correcting `event_id` makes a real collision with the Pi's `event_id`-keyed writes, resolved in research's favour by `_clear_remap_collisions` after checking the pairs carry identical probabilities. Repaired in one pass rather than left to a full sync: 498 duplicates collapsed, 10,438 ids rewritten, **0 dangling / 0 wrong**, `v_screen_live` unchanged at 163 rows. Does **not** unique the natural key — `next_open` and `touch` are genuinely two events per signal. Does not move `config_hash` |
| 192 | Calibration interpolates, and the interval interpolates with it | **Decided 2026-09-10.** Amends ADR 174, which argued against this in the module docstring. Measured on serving 2026-09-09: 498 predictions carried **498 distinct raw scores and 9 distinct published values**, one pooled block putting **142 tickers on exactly 0.4780** across raw 0.375-0.495. Found by the user comparing two rows. Inside that block the model's ordering was not coarse but **gone** -- and ranking is the durable output precisely because the level is not (ADR 179: base rate 36.5-65.0% against Brier skill 0.079). ADR 174's objection -- "the published point must lie inside its own published interval" -- is **correct about interpolating the point alone** and it broke exactly as predicted on the first run (raw 0.2726 published 0.3486 against a bucket ceiling of 0.3464). `band()` interpolates `p_hat`, `ci_low` and `ci_high` **together**, so containment is preserved by convexity and asserted across 501 points. Anchors are **per isotonic block, not per bucket** -- per-bucket anchors would place two at the same height and interpolate a flat segment, reproducing the tie. Edges clamp rather than extrapolate; `n_eff` takes the smaller bracketing block. The level is still worth ~2.7pp and the margin says so; the added decimal separates rows that differ without claiming the third digit. **Costs no skill**, asserted by comparing weighted Brier against the step map on the same fixture. Existing rows keep stepwise values until re-scored; no refit needed, the tables are unchanged. Does not move `config_hash` |
| 193 | The training window expands; the refit finally learns something | **Decided 2026-09-10.** Amends ADR 179, which was right about the window it tested and wrong about the idea underneath. `split_key` is fixed at event creation, so **the weekly refit trained on identical rows every week** and differed only by seed -- 516,615 events since 2024 never entered training and the reliability tables stayed anchored to 2022-2023. Found because a user asked whether a model can be trained once and never given new information. `roll7` did not settle it: it moved the window forward **and cut it 42%**, then scored a different period, and **no arm held the validation period constant**. Four arms with the missing control (`fixed_v26` = today's training window scored on 2026): `fixed` 25/30 on 2022-23, **`fixed_v26` 14/30 on 2026 from the identical fit** (drift is real and large), **`expand` 25/30 on those same 11,690 rows** (mean err 0.0518 -> 0.0338, step counts *rose* to [1042,863,880] so selection happened rather than falling through to DEFAULT_STEPS). `expand_purge` costs one head and 0.002 -- **no leak**, which the headline needed since a 10-day label crosses the 2025/2026 boundary. **The caveat the aggregate hides:** by family, expanding improves all three (peak 4->6, trough 4->9, terminal 6->10, no inversion unlike `roll7`) but `expand`'s 25/30 is not `fixed`'s 25/30 -- peak, which backs every shipped `p_touch_*`, is 6/10 against 10/10, and this test cannot say whether that residual is 2026 being harder or the model still lagging. Adopted as a **training-time filter on `signal_date`, never a `split_key` rewrite**, so invariant 5 holds and `config_hash` does not move. 10-day embargo applied unconditionally. Side effect worth naming: validate becomes the trailing six months, so the isotonic anchor moves from 0.5482 to 0.6330 -- the ~5pp bias's cause, closed for free. Does not move `config_hash` |
| 194 | `bull_close_below_lower` is enabled, and the hash moves with it | **Decided 2026-09-10.** Completes ADR 144; moves `config_hash` `0523841076f47293` -> **`f183b0f5209a4677`**. The type had an indicator column, an enum member, a signal rule, a frontend label and a badge branch -- everything except membership in `enabled_signal_types`. **The cost was asymmetric:** the bear side has a live badge *and* a close-confirmed one, so a bear reversal developing after its signal fires is caught next morning; the bull side had only the live badge, which freezes at fire time, so a later bull reversal was caught by nothing. EXPE fired 2026-09-09 at 09:46, below its band and still below its open, closed above the open, and displayed nothing. Accepting the frozen live badge is sound reasoning that **depends on both badges existing**, which made the dormancy a defect rather than a deferral. Measured first: fires **41,997** times against bear's 52,803, and 311 times since July. Twelve guards failed and all were right -- eleven were the `conftest` hash pin, which was designed so a deliberate change is one edit. Two needed judgement: the dormancy class was inverted (keeping the disable path, since DESIGN 3.10 wants ablation reachable from config) and now asserts the hash **moved**; `DORMANT_BY_DESIGN` emptied, which would have made a test pass on an empty loop, so emptiness is asserted explicitly. **Runbook gap found the hard way:** `universe` is config-keyed, so the first rebuild wrote 0 events across 1,463 tickers and exited 0 -- all 66 quarters must be rebuilt first. Ordering is fixed: sync, then `db sync-config`, then restart web, then pull the Pi; reversing the first two blanked the site for four minutes. Moves `config_hash` |
| 195 | A prediction is written once | **Decided 2026-09-19** by the owner, option A of the 2026-09-17 open item. `predictions` becomes insert-only on `event_id` (`db_io.insert_new`, `ON CONFLICT DO NOTHING`). The upsert let `nightly` rewrite its 45-day lookback with an artifact whose ADR 193 validate window contained those events: 2,078 of 2,143 resolved live-generation rows on `wivie` were last written after their outcome existed. A row now keeps the model that first scored it; `created_at` is the first write; rows written before this stay contaminated and are not rewritten. No `config_hash` move |
| 196 | Serving mints prediction ids above a floor; research adopts below it | **Decided 2026-09-20.** `ServingParams.serving_id_floor = 1_000_000_000`. Both stores minted `predictions.id` from one range, so `cscan sync` failed nightly from 2026-09-17 on serving's unique `event_id`, and 3 ids named a different signal on each side. Serving now mints at or above the floor, research below it, `pull_live_records` adopts serving-born rows insert-only, and the pull runs before `predict` so research keeps the number a reader saw. No `config_hash` move |
| 197 | Inbound adoption resolves on the debounce slot, not the label | **Decided 2026-09-20.** `_pull_predictions` remapped `event_id` through the natural key `(config_hash, ticker, as_of/signal_date, signal_type, entry_kind)`, which assumes the Pi and the end-of-day pass label a bar the same way. Measured: of 338 poller-written events since 2026-09-08, **0** matched the natural key, 114 shared a ticker-date with a research event under a different label, and every one of the night's 100 adopted rows carried a NULL `event_id`. `_apply_slot_remap` resolves `(config_hash, ticker, signal_date, side, entry_kind)` instead — `debounce_key` plus the fill convention, `side` derived from `signal_type` through `core/cells.py`'s `LONG_SIGNALS`/`SHORT_SIGNALS`. Nothing is relabelled: the adopted row keeps the live `signal_type`; the event it links to keeps the end-of-day one. No `config_hash` move |
| 198 | The S&P membership-changes scraper is retired; the frozen union stands | **Decided 2026-09-21**, owner's call of 2026-09-04. Wikipedia deleted the "Selected changes to the list" section, so `fetch_membership_changes` returns an 11-row navigation box. Its only job, building `data/universe_union.csv`, finished on 2026-08-01 (759 rows, 248 removal dates, 0 pending review). Retires the scraper, `run_membership` and `cscan membership`; the CSV becomes the permanent record of the 2010-2026 S&P union and the universe grows through the refresh and by hand. Amends how ADR 035 and ADR 055 were produced, not what they hold. Code removal still to do |
| 199 | The reliability table is not split by market regime | **Decided 2026-09-22.** BACKLOG item 3c proposed fitting ADR 174's table separately above and below the index's 200-day SMA, since coverage error separates 0.0778 against 0.0236 within 2022. One fit, two calibration schemes, both time directions on `capitalscan_hist`: the split is **worse in both** (mean |bias| 0.0150 -> 0.0185 and 0.0157 -> 0.0237; ECE up both times; Brier flat), winning 10 of 36 field x cell x direction. Cause is sample, not regime -- the below-the-line table fitted on 2024-26 carries `n_eff` 1,090 against the pooled 18,353 and triples that cell's bias. Generalises: any partition of the calibration sample must show its gain net of the `n_eff` it costs. Refutes 3c's fix; does not explain the transition |
| 200 | Labels cover what path capture priced, and that is not a model change | **Decided 2026-09-23.** `cscan outcomes` resolved **0 predictions on four consecutive nights** with every nightly step `ok`: the forward log waits on `peak_ret_5d`, `peak_labels` wrote it for `in_trade` only, and `path_backfill` prices `(in_trade OR in_watch)`. 2,767 unresolved predictions sat on events with a complete `path`, an entry price and no label. Widens the label predicate to match. **Not the model change ADR 183 declined** -- that entry's own remedy pins the training population on the frame (`features.TRADE_ONLY`, two tests), so labels land on rows training does not select; `config_hash` does not move and cosmetic rows (ADR 178) stay out. Amends ADR 183's rationale, not its decision |
| 201 | Incremental sync reads a write watermark as well as a date watermark | **Decided 2026-09-25.** `events.modified_at`, stamped by a trigger on any real change (`run_id`-only rewrites excluded), lets `sync --incremental` ship older rows changed since the last `ok` sync. The date watermark alone never saw `peak_labels` (research 6,327 August `peak_ret_10d` labels, serving 4,025). Two disjoint `UNION ALL` arms, because the `OR` form seq-scanned 20 GB. One full sync after deploying heals rows rewritten before the trigger |
| 202 | The poller skips a stale band; the screener stops borrowing another signal's reversal | **Decided 2026-09-28.** ADI showed a confirmed live reversal that did not exist: Friday's 13:15 fetch returned no 2026-09-25 bar, so Monday's poller read 2026-09-24 as t-1 (5 to 16 tickers every session), and `v_screen_live`'s reversal laterals matched on ticker and date only, so the badge attached to nightly's differently typed event. The poller now skips a ticker whose newest indicator row predates the previous trading day; the reversal laterals match `signal_type` like `fired_at` (`e4b7a2c9d160`); bar windows within 7 days bypass the fetch cache; nightly refetches missing session bars before `indicators`. `run_job.sh` appends to the day's log instead of truncating it. **Amended same day:** the bar was not missing but rejected by `open_outside_range` (49 to 101 tickers a session); ADR 203 is the recovery |
| 203 | A second nightly at 05:30 PT recovers the bars Yahoo corrects after the close | **Decided 2026-09-28 (user).** Yahoo's session bar at 13:15 PT often has an open outside its own high/low; `open_outside_range` rejects it, 49 to 101 tickers a session. Off-schedule runs show Yahoo corrects about 97% by 17:30-19:00 PT with the open unchanged (871 of 871). `capitalscan-premarket.timer` runs the same chain Mon-Fri 05:30 under its own `scheduled_runs` key, sharing nightly's lock, never after 06:30, no catch-up firing. Nightly's `end` becomes the last closed session, so a pre-market run neither fetches an unopened session nor sweeps that morning's poller rows. The rejection rule is unchanged |
| 204 | Market breadth enters the model as previous-session features | **Decided 2026-09-28 (owner).** `breadth_ma_above` and `breadth_chg_60d`, read for exactly the previous trading session (t-1, never forward-filled; rows without it dropped and counted). Two seed triples: every `p_touch` field gains Brier skill, level gap 1-1.5 pts smaller, AUC flat, `p_adverse` flat to slightly worse. The published artifact goes stale on deploy by design: refit and publish before pulling the Pi |
| 205 | `nightly` fills `fwd_ret_*d` so the forward log resolves daily | **Decided 2026-09-30 (owner).** `outcomes` needs `fwd_ret_5d`, which only the backtest wrote, so the forward log resolved once a week (0 predictions on eight runs to 2026-09-30). `research/fwd_labels.py` fills it from daily bars inside the `peak_labels` step, NULL-only, for `(in_trade OR in_watch)` events. Reproduces 99.97% of the backtest's stored values to six decimals. No migration, no `config_hash` change |
| 206 | The irreplaceable tables are copied daily to a folder on the Pi | **Decided 2026-11-04 (owner).** Supersedes ADR 083's tiers, whose GitHub Release half would publish a 30 GB database on a public repo and whose serving half named Neon. `cscan backup` runs on `wivie` at 16:30 PT: a `pg_dump` of `predictions`, `outcomes`, `signal_reports`, `poller_sessions`, `runs`, `positions` and `order_intents`, plus every hourly bar, copied to `~/backups/capitalscan` on the Pi through a key whose forced command reaches that folder only. A week of dailies, four weeks of Sundays. Nothing else reads the folder |
| 207 | A company keeps one symbol, and the new one carries the history | **Decided 2026-11-04 (owner).** A symbol change reached the store as two companies: EQR and VMRK held identical bars back to 2010, and SKYD held 23 bars beside PSKY's twenty years. The new symbol carries the full history; the old one goes inactive, delisted at its last bar, and loses its events, universe rows and paths, except events the forward log or the poller's records reference. Its bars and indicators stay. Applied the same day to both pairs |
| 208 | Funds and indexes are scored, always cosmetic, and still never train | **Decided 2026-11-04 (owner).** Amends ADR 147's serving clause only. `build_serving_frame` keeps `ETF_TICKERS` rows (`core.training.partition_for_serving`); `build_rows` writes `cosmetic = true` for every fund, in trade or not. Sector encodes all-zero. Training is unchanged, and a blank-sector equity is still dropped. No migration, no `config_hash` move |
| 209 | `cell_stats` takes its interval from a month x cluster robust variance, inflated by a placebo factor | **Decided 2026-11-18 (owner).** Amends 166, supersedes 098's `k_bar` for `cell_stats`, restates 112 (holds: 0 validate survivors). Migration `d7e3b1a94c52`. No `config_hash` move. **Amended 2026-12-03:** `benchmarks` keeps cluster heads permanently (an arm trades; every fire would pyramid) |
| 210 | Corrupt forward-log rows are excluded by a separate table, never edited | **Decided 2026-11-24 (owner).** 50 predictions scored or resolved on corrupt prices: EMBJ (split repair divided its history by 4 nine times, returns to 17,892), SNDK (partial vendor adjustment), MNST, APH and CTVA (unadjusted splits in Aug-Sep). `forward_log_exclusions` holds one row per prediction with a reason, `run_id` and `git_sha`; `predictions` and `outcomes` are untouched (ADR 029, ADR 195). Every reader that measures the model filters on it. Ids are named by hand from an audit against current bars, never matched by rule. Migration `a3c9e1f7b204`. No `config_hash` move |
| 211 | `cofire_count` reaches serving through its own table, and a moved count stops re-shipping events | **Decided 2026-11-29 (owner).** The 2026-11-28 weekly moved `cofire_count` on 5,893,689 events after the MNST, APH and CTVA split repairs; the `modified_at` trigger stamped each and the nightly sync ran past `RuntimeMaxSec=4h` twice. `event_cofire` (~44k rows per generation) carries the count to serving, `finalize_cofire` rebuilds it, the trigger ignores `events.cofire_count`, and `v_screen`, `v_screen_live` and `v_watchlist` join it. Research readers are unchanged. Migration `d5e81c3a7f02`. No `config_hash` move |
| 212 | The site can request a ticker, behind a server-checked password | **Decided 2026-11-30 (owner).** Search offers "Request this ticker" for an untracked symbol. The password is checked on the server against a scrypt hash in the Pi's `.env.local`; failures are rate-limited per client and globally. The write uses its own role with `SELECT, INSERT` on serving's `ticker_requests` only. `cscan ticker-requests` on `wivie` drains the queue every two minutes under the nightly lock, defers while a job runs, and runs `add-ticker --ship`. **Amended the same day:** an unlisted fund opens a PR adding it to both lists and waits for the owner's merge. Migration `e9c47a1b3d26`. No `config_hash` move |
| 213 | A live prediction whose event another prediction owns is scored through its slot | **Decided 2026-12-02 (owner).** Leaves ADR 195 and 210 standing. A live row adopted with no event, whose event research wrote and scored later, cannot link (one event, one prediction) and was never scored: 489 on 2026-11-29. `forward_log_slot_links` records the live row, the event its slot names, and the later prediction on that event; `outcomes` resolves the live row through it; readers that measure the model skip the later row (`NOT_SUPERSEDED`), because the first score is the record. Migration `b5d2f8e41a97`. No `config_hash` move |
| 214 | The holdout placebo runs inside the holdout, floored at validate's factor | **Decided 2026-12-03 (owner).** Lifts the holdout refusal ADR 209 left in `run_cell_stats`. The one holdout run measures its own placebo on holdout bars, from the first bar after `validate_end` to the last whose forward window closes, and takes max(that factor, 1.1811), validate's pooled factor pinned as `VarianceParams.holdout_inflation_floor` before any holdout bar entered a placebo. The run needs `--spend-holdout`, always writes, refuses when `cell_stats` holds holdout rows for the hash, and reports pooled rows only. No migration. No `config_hash` move |
| 215 | Research records every event delete, and the sync prunes emptied slots from that record | **Decided 2026-12-06 (owner).** Amends ADR 137's prune paragraph without loosening it. A statement-level `AFTER DELETE` trigger on `events` writes the slot key and type of each deleted live-generation `next_open`/`touch` row to `events_deleted`; `prune_serving` reads it on the same line as `modified_at`, and a slot research holds no type in loses every serving row the existing guards allow. 36,621 serving-only rows on 2026-12-06, in 36,300 emptied slots and 317 changed ones, are recorded once by a reviewed one-shot. Migration `c7e4a2d91b58`. No `config_hash` move |
| 216 | A monthly audit compares every stored daily close with Yahoo's, and reports only | **Decided 2026-12-09 (owner).** `cscan vendor-audit`, the first Sunday of each month at 03:00 PT on `wivie`, under the nightly lock. Where Yahoo has rows: spans named by the splits after them, flagged when the stored rows lack a split and listed when Yahoo does (EMBJ, LBRDA). Where it has none: one-day steps the size of a later split (MSGS, AVB). A report, a `runs` row and a notification; never a `bars` write. No migration. No `config_hash` move. **Amended 2026-12-21:** a daily fetch past 120 days applies the same comparison before it writes, keeping stored rows Yahoo serves without their split (EMBJ, LBRDA) and writing nothing for a short fetch that would change the scale |
| 217 | The workstation copies `wivie`'s research database once a week, unattended, after the weekly | **Decided 2026-12-13 (owner).** Task Scheduler on the workstation starts `cscan ws-refresh run` at logon and every two hours; a run starts once the week's weekly finishes (36 h grace), at most once a week. Nine steps, each resumable after a kill; a run from an earlier week starts over unless it reached the swap. Dump under `wivie`'s nightly lock in one snapshot with exact counts, zstd, `bars_5m` rows excluded. An old copy holding data `wivie` lacks is kept as `capitalscan_pre_refresh_<date>` with an attention file and a headless read-only Claude Code review; `cscan ws-refresh resolve` drops it. No migration. No `config_hash` move |
| 218 | Yahoo's 5-minute bars are captured nightly into their own table, on `wivie` only | **Decided 2026-12-13 (owner).** Yahoo serves 5-minute bars for 60 days and no longer. `bars_5m` holds every active ticker's regular-session bars, 09:30 to 15:55 ET, about 112,000 rows a session, fetched by a `bars_5m` step after `bars_hourly`, which skips once the table holds the closed session's last bar, and by `cscan bars --5m`. A ticker with none gets Yahoo's whole 59 days. Prices are kept on the fetch day's scale with `fetched_on`, volume as traded, and `core.bars_5m.to_current_scale` applies later splits. Never synced, never backed up, and dumped without its rows to the workstation. The single copy is accepted. **Amended 2026-12-16 (owner):** the step captures the session before the last closed one, about 24 h after its close, because Yahoo's same-day 5-minute volume is provisional (NVDA 12-15: 1.98B shares stored, 255M settled). Migration `223e1aa23b0f`. No `config_hash` move |
| 219 | Research and serving stay on the regular session while the overnight session stays small | **Provisional, decided 2026-12-16 (owner).** The 23/5 overnight session (21:00 to 04:00 ET, live 2026-12-06) traded about 0.9% of NMS share volume in August 2026. Every bar, quote and calendar stays on 09:30 to 16:00 ET, and no path reads overnight prints: stored daily highs and lows match the 5-minute session within $0.05 before and after the launch. Revisit at 5% overnight volume, overnight prints in Yahoo's daily or `regularMarket*` fields, a shift in opening gaps, or a longer `NYSE` calendar session. No code change. No migration. No `config_hash` move |
| 220 | The reliability table publishes the per-signal rate; its interval keeps counting runs | **Decided 2026-12-21 (owner).** Each bucket's rate counts every signal once; its `n_eff`, and so its interval, keeps the cluster weights. A run of overlapping signals on one ticker lasts as long as the stock keeps falling, so weighting each run once stated the bounces' rate to every signal: longs read +8.1 and +9.8 points high per signal over 2024-2026, about +/-1 under the new rule. Amends ADR 174's implementation, not its text. No migration. No `config_hash` move. First published by the 2026-12-26 weekly refit |

---

## 001. Two universes: train wide, trade narrow

Status: Pinned

Decision. Ingest 500 tickers for statistical power. Trade and display a filtered subset of 30 to 60 mega-caps chosen by the rule in ADR 014.

Rationale. Confluence signals fire on roughly 4% of days. Ten tickers over two years yields around 200 raw events, and clustering on market-wide down days cuts the effective sample to about 38. Standard error at $n_{eff} = 38$ and $p = 0.4$ is 7.9 points, so the detectable effect is 22 points. The target effect sits between 5 and 15 points. Widening the training universe is the only way to see it.

Cost. Ingest and storage grow, both to a level with no practical impact. Roughly 1.25M daily bars, under 200MB.

Schema. `universe_train` and `universe_trade` as separate flags on the `universe` table.

---

## 002. Ten years of history, 2015 forward

Status: Superseded by 035 and 040 (marked 2026-08-06)

**Superseded.** ADR 035 moved the training universe to the union of every S&P
500 member with a 2010-01-01 event start. ADR 040 then moved bar ingest back
to 2009-01-01, using the extra year as indicator warmup. Neither date below is
current: the pipeline ingests from 2009 and detects events from 2010. This
entry stayed marked Pinned until 2026-08-06, so anything written against it
before that date may carry the 2015 assumption.

Decision. Ingest daily bars from 2015-01-01. Extend to 2005 if the effective sample falls short after clustering adjustment.

Rationale. Two years covers 2024 to 2026 only, a period where dip-buying worked. Testing a dip-buying rule on a window selected for dip-buying success produces a result with no forward validity. Ten years covers 2018 Q4, 2020, and 2022, which is where you learn whether the pattern survives a drawdown.

Cost. Older data carries more corporate-action risk and more delisting gaps.

---

## 003. Compute indicators in-house

Status: Pinned

Decision. Compute all indicator values from raw adjusted OHLCV. Do not download precomputed indicator series.

Rationale. Vendor series carry unknown parameter choices (population versus sample standard deviation, SMA versus EMA middle band), unknown split handling, and no point-in-time guarantee. Computing them is a few lines of pandas. Downloading them adds a silent-bug class and a coverage dependency, and blocks derived fields like bandwidth percentile and drawdown.

Cost. One hour of implementation.

---

## 004. Indicator parameters pinned once

Status: Pinned

Decision. Written here, referenced everywhere, never duplicated in a second file.

Bollinger, 20-period, 2 standard deviations, population standard deviation (ddof=0), on adjusted close:

$$\text{mid} = SMA_{20}(C), \quad \text{upper} = \text{mid} + 2\sigma_{20}, \quad \text{lower} = \text{mid} - 2\sigma_{20}$$

$$\%B = \frac{C - \text{lower}}{\text{upper} - \text{lower}}, \qquad \text{BW} = \frac{\text{upper} - \text{lower}}{\text{mid}}$$

Fast Stochastic (14, 3):

$$\%K_{fast} = 100 \times \frac{C - L_{14}}{H_{14} - L_{14}}, \qquad \%D_{fast} = SMA_3(\%K_{fast})$$

Full Stochastic (14, 3, 3):

$$\%K_{full} = SMA_3(\%K_{fast}), \qquad \%D_{full} = SMA_3(\%K_{full})$$

Support:

$$SMA_{200}, \quad \text{slope}_{60}(SMA_{200}), \quad ATR_{14}, \quad RV_{20d}, \quad DD_{52w}$$

All returns use adjusted close. All indicator inputs use adjusted OHLC. Unadjusted prices fabricate signals across splits.

---

## 005. Signal fires on intraday touch, not close

Status: Pinned. Scope narrowed 2026-08-13 by ADR 108 — see the dated note below.

Decision. A band breach registers when the intraday high or low crosses the band level, not when the close does.

Rationale. Matches the live rule, where a 5-minute poll compares the current price against bands fixed at the prior close. Also roughly triples event count. Close-based breach runs 4 to 6% of days. Intraday breach runs 12 to 18%, and confluence with a Stochastic extreme lands near 3 to 6%.

Cost. Entry price is uncertain within the poll window. ADR 007 handles this by measuring four entry timings.

**Scope note, 2026-08-13 (ADR 108).** This entry describes the **band-touch family** — `BB_LOWER_TOUCH`, `BB_UPPER_TOUCH`, and the confluence types built on them — and stands unchanged for all of them. It is no longer a claim about every signal in the system: ADR 108 adds a close-confirmed model beside it, where the condition is a statement about where the bar finished relative to where it opened and therefore cannot be expressed as an intraday touch. Both models date their events to D and fill `next_open` at D+1; the 4-to-6% figure above is the argument against making the *band breach itself* close-based, not against close-confirmed detection generally.

---

## 006. One signal implementation, shared by backtest and live

Status: Pinned

Decision. `core/signals.py` exposes `detect(bar, ind)` and `breach(price, bands)`. The scheduler and the backtest both import it. No second implementation exists anywhere in the repo.

Rationale. Divergence between the live rule and the backtested rule is the failure mode where the live system fires on events the backtest never measured, and you find out months later through unexplained losses.

Enforcement. A test asserts the live path and the backtest path produce identical events on a shared fixture.

---

## 007. Five exit conditions, measured separately

Status: Pinned

Decision. Position exits at whichever fires first:

1. Timeout at day 5
2. Price touches the upper Bollinger band
3. %K reaches 80 or above
4. Price reaches the profit target, swept 3% to 5%
5. Stop loss, per ADR 008

$$\text{exit} = \min(t_{upper}, t_{stoch80}, t_{target}, t_{stop}, t+5)$$

Each condition is backtested alone and then in combination, so you know which one carries the result.

Consequence worth noting. Holding for up to 5 days with no re-entry while holding makes events non-overlapping by construction. The standard error inflation from overlapping forward windows disappears. No Newey-West adjustment needed.

Also required. Record max favorable excursion, max adverse excursion, and time-to-MFE per event. The time-to-MFE distribution tells you whether 5 days is the right cap. Expect the median near 2 to 3 days.

Entry timings measured, all four: at touch, touch plus 5 minutes, touch plus 30 minutes, next open. If edge is flat across all four, polling speed does not matter. If edge decays sharply between 5 and 30 minutes, the signal is microstructure noise rather than a 5-day effect and the premise needs rework.

---

## 008. Stop scaled to ATR, fixed 3% as control

Status: Pinned

Decision. Primary stop is $k \times ATR_{14}$ with $k$ swept over 1.0, 1.5, 2.0, 2.5. Fixed 3% and no-stop are both run as controls.

Rationale. Entry happens at a volatility extreme, where realized vol sits above the name's average. At 2.5% daily vol, first-passage probability of touching minus 3% within 5 days is

$$P \approx 2\Phi\left(\frac{-0.03}{0.025\sqrt{5}}\right) \approx 59\%$$

against 47% for a plus 4% target. The fixed stop fires more often than the target, and past 3% daily vol the stop-out rate exceeds 70%. A fixed percentage converts a mean-reversion trade into a trade ending mostly in small losses. ATR scaling holds the stop-out rate roughly constant across names and regimes.

Alternative kept on the bench. Structural stop, exiting below the entry-day low or on %B falling a set amount below its entry value. Encodes setup failure rather than an arbitrary number.

Expected result. A stop improves worst-case drawdown and reduces mean return. ATR dominates fixed 3% on both. Whether the drawdown reduction justifies the return cost is a judgment call made after seeing the numbers.

---

## 009. Target swept over 3% to 5%

Status: Pinned

Decision. Profit target is a swept parameter, not a constant. Sweep on train, select on validate, report on holdout once.

Rationale. Reporting the full target-by-stop surface shows whether the result is robust or balanced on one lucky parameter pair. Reporting only the best cell hides the difference.

Interim note. Until the quantile model exists in Phase 3, the "predicted peak" exit uses the fixed ladder. MFE data replaces it later.

---

## 010. Intrabar ordering resolved conservatively

Status: Pinned

Decision. When a daily bar's low hits the stop and its high hits the target, assume the stop fired first.

Rationale. Daily OHLC carries no ordering information. The conservative assumption avoids inventing profit.

Escalation. Log ambiguity frequency. Above 10% of events, pull hourly bars for those dates and resolve ordering properly.

---

## 011. Continuous features, headline grid capped at 12 cells

Status: Superseded in part by 102, 2026-08-11. The twelve-cell cap survives as a number by coincidence; the composition and the reasoning behind it do not. The `signal_strength` cut this entry assumed cannot exist (`signal_strength` is constant per signal type), a third signal type was omitted, and the "~2,000 effective events" figure was an assumption that the first `n_eff` measurement replaced. The principle that most conditioning stays continuous and feeds the model is unchanged and still governs.

Decision. Store %B, %K, bandwidth percentile, drawdown, and SMA slope as continuous numbers. The empirical headline table holds at most 12 cells. Interactions get found by the model in Phase 3, not by pre-binning.

Rationale. Full binning across band level, stochastic state, fast-full agreement, drawdown bucket, and trend produces $3 \times 3 \times 2 \times 4 \times 2 = 144$ cells. With around 2,000 effective events, the average cell holds 14, and clustering means roughly 20 cells carry 90% of events while the rest hold zero to three. A hit rate on 3 events is noise wearing a percentage sign. Pre-binning discards information and multiplies the multiple-testing burden at the same time.

Note. Feature width is not the issue. Ten fields per ticker-day is 12.5M numbers total, under 200MB. Storage never constrains this project.

---

## 012. Benchmark is three arms plus DCA comparison

Status: Pinned

Decision. Every result reports against three arms on the identical universe and dates:

1. Buy and hold from day one
2. Random entry at the signal's firing frequency, same holding rule
3. Signal entry

Arm 3 against arm 2 isolates the indicator. Arm 3 against arm 1 decides whether the strategy is worth running.

Additional comparison. Fixed-schedule monthly DCA against signal-triggered DCA, equal total capital, same window.

Rationale. Drift is part of the claimed mechanism rather than a confound, so an unconditional baseline is meaningless. Beating buy-and-hold is hard by construction: a signal firing on 4% of days with a 5-day hold sits in the market roughly 20% of the time and needs about 5x the annualized rate during deployed periods to match a name compounding at 30%.

Reporting requirement. Report Sharpe, max drawdown, and capital efficiency, not raw return alone.

$$\text{Capital efficiency} = \frac{\text{total return}}{\text{fraction of time deployed}}$$

Expected outcome. Signal-timed accumulation beats fixed-schedule accumulation by a small real margin, and both lose to lump sum. If so, the product is an accumulation timing rule rather than a standalone trading system, which matches the actual use case.

---

## 013. Baseline computed per ticker-year

Status: Pinned

Decision. Compute the unconditional hit rate per ticker per year from trailing realized drift and volatility. No pooled cross-sectional baseline.

Rationale. Selecting on growth hands you free baseline points. At 30% annualized drift and 40% annualized vol:

$$\mu_{5d} \approx 0.60\%, \quad \sigma_{5d} \approx 5.6\%, \quad P(R_{5d} \geq 2\%) \approx 40.1\%$$

The same calculation at zero drift gives 36.1%. Four points arrive before any indicator fires. A pooled baseline overstates edge on exactly the names under study.

---

## 014. Health filter is causal and re-evaluated quarterly

Status: Pinned

Decision. Trade-universe membership follows a rule evaluated only on information available at $t-1$. Re-evaluated quarterly. Membership changes on its own with no manual review.

Criteria, each stored separately so any one is ablatable:

- Market cap above $200B as of the prior quarter-end
- Close above the 200-day SMA
- 200-day SMA slope positive over the trailing 60 days
- Trailing 3-year total return above the sector median
- Revenue growth positive over the last four reported quarters

Rationale. Picking names in 2026 knowing their outcome measures whether those names went up. The filter has to select Intel in 2019, Cisco in 2007, and Netflix in 2021, then record what happened. Those are the cases where the filter said yes and the pattern broke.

Role. The 200-day SMA and its slope are a health filter, not a signal component. Bollinger and Stochastic generate the entry. The filter decides which names are eligible.

Note, 2026-08-02. The market-cap criterion's threshold moved from $200B nominal to $100B nominal (`core.config.UniverseParams.min_mcap_usd`, Session 9 config-thresholds task, user's decision). CPI deflation was considered and rejected as the mechanism: deflation factors across the ingest window span only 0.677 (2010) to 1.000 (2025), a 47% move, far short of the 2x change made here. The actual motivation is candidate-pool size: in 2010, 23 tickers already cleared $100B nominal and 6 cleared $200B, yet `in_trade` was zero for the entire universe that year regardless, because `is_tradeable` requires all four criteria in `required_criteria` and the SMA-200 / slope / relative-return conditions were the binding ones, not market cap. Widening the threshold widens the candidate pool; it does not, by itself, fix the historical emptiness this note describes. This changes `config_hash` for every `Config` (ADR 060) since `UniverseParams` is a field of it.

Note, 2026-08-03. The threshold moved again, $100B nominal to $30B nominal (`core.config.UniverseParams.min_mcap_usd`, Session 10, user's decision). Same motivation as the 2026-08-02 note: wider candidate-pool coverage, admitting large-cap names below the mega-cap band rather than fixing any specific historical emptiness. Also changes `config_hash` for every `Config` (ADR 060).

---

## 015. Drawdown from 52-week high is a first-class dimension

Status: Pinned

Decision. Report edge separately across drawdown buckets: 0 to 10%, 10 to 20%, 20 to 35%, above 35%.

Rationale. This is the Meta-versus-Intel problem. Meta 2022 fell about 75% and recovered fully. Intel 2020 through 2024 fell about 70% and did not. Same size filter, same trend filter at entry, opposite outcomes. Cisco 2000 fell 86% and every step down was a lower-band confluence touch. A regime break and a routine dip look identical at the moment of the touch, so the separating information has to live in the feature set or the strategy carries an unmeasured left tail.

Hypothesis under test. Edge is positive and stable in the first two buckets and turns negative past 35%, because deep mega-cap drawdowns are usually thesis breaks. If that holds, the rule is: trade shallow dips, stand down on deep ones. That single cut is potentially worth more than either indicator.

---

## 016. Short side restricted to failed-health regime

Status: Superseded by 106, 2026-08-11. Retained in full deliberately: this entry made a falsifiable prediction (band walking) before any measurement existed, and Session 12 measures exactly the quantities that settle it. A prediction on record from before the result is worth more than one reconstructed after. The regime filter it specifies was never implemented in code.

Decision. Short entries require at least one of: close below the 200-day SMA, 200-day slope negative, or drawdown past 20%. Naive always-short on upper-band confluence is run only as a control.

Rationale. The short is not the mirror of the long, for three reasons.

Drift runs against the position. On a name compounding at 25%, the 5-day drift near 0.50% helps a long and hurts a short, costing roughly a point of hit rate before anything else.

Band walking is the larger issue. During strong advances, price rides the upper band for weeks while %K stays pinned above 80, printing touches nearly every day. The upper signal fires most often during exactly the periods a short bleeds worst, and most often in the names the health filter selected. Fear-driven selloffs resolve in days. Greed-driven advances grind for months. There is no lower-band equivalent.

Loss geometry. A losing short grows as a share of capital while a losing long shrinks. Mega-cap earnings gaps of 8 to 15% are routine, and a 5-day window contains earnings roughly 8% of the time.

Coherence. The long trades dips inside uptrends. The short trades rips inside downtrends. Same indicators, opposite regime, non-overlapping universes at any given time.

---

## 017. Upper-band signal drives trim, not naive short

Status: Pinned. Expected ranking amended by 106, 2026-08-11: "regime-filtered short" no longer exists as a category, so the comparison is trim-and-redeploy against unfiltered short. Everything else in this entry stands, and trim-and-redeploy remains a Session 13 arm.

Decision. Primary use of the upper-band and %K-above-80 signal is trimming a held core position, with redeployment on the next lower-band signal. Backtested directly against buy-and-hold on the same names.

Rationale. Carries no borrow cost, no gap risk, no wash-sale interaction, and no undefined loss. Matches the actual described behavior of selling into strength and buying back on weakness.

Expected ranking. Trim-and-redeploy beats the short on risk-adjusted terms, and the short likely shows negative edge from band walking. (Amended 2026-08-11 by ADR 106: "regime-filtered short" no longer names a distinct category, so the original three-way ranking — trim-and-redeploy above regime-filtered short above naive short — collapses to two-way.)

---

## 018. Options deferred to Phase 7

Status: Pinned

Decision. v1 trades long shares and short shares only. No calls, puts, or spreads. (Amended 2026-08-11 by ADR 106: this originally read "regime-filtered short shares", a category ADR 016 defined and 106 superseded. The scope this entry actually fixes is shares versus derivatives, which is unchanged.)

Rationale. Yahoo provides current option chains and no history. Any options backtest built on reconstructed prices is fiction unless labeled as such. Synthetic Black-Scholes pricing gets IV wrong on skew, misses post-earnings IV crush of 30 to 50%, and ignores spreads of 1 to 3% of premium on liquid weeklies. Theta alone costs a 30-day ATM option roughly 8.7% of value over a 5-day hold before any move.

Sequence when resumed. Build the synthetic layer, label it synthetic in the UI and the writeup, then buy one month of Polygon and measure synthetic pricing error against real chains. The error measurement is itself the deliverable.

---

## 019. Train, validate, holdout splits by date

Status: Pinned

Decision.

- Train: 2015 through 2021
- Validate: 2022 through 2023
- Holdout: 2024 to present, touched exactly once, at the end

`split_key` is assigned to each event at creation time by date. It is never computed at query time.

Rationale. Query-time splitting leaks. Assignment at creation makes leakage a schema violation rather than a discipline problem.

---

## 020. FDR correction on the cell grid

Status: Pinned

Decision. Apply Benjamini-Hochberg false discovery rate control across all tested cells. Store both `p_value` and `q_value`.

Rationale. Testing 72 cells at $\alpha = 0.05$ yields roughly 3.6 false positives by chance. Without correction, the headline finding is likely one of them.

Power reference, standard error of a proportion:

$$SE = \sqrt{\frac{p(1-p)}{n}}, \qquad n = \frac{(z_{\alpha/2} + z_\beta)^2 p(1-p)}{\delta^2}$$

At $p = 0.4$, 80% power, $\alpha = 0.05$: a 10-point edge needs about 190 events, 5-point needs about 750, 3-point needs about 2,100.

Clustering adjustment, applied to every reported $n$:

$$n_{eff} \approx \frac{n}{1 + (\bar{k} - 1)\bar{\rho}}$$

where $\bar{k}$ is average same-day co-firing count. Report $n_{eff}$ alongside raw $n$ everywhere. Log co-firing count per event.

---

## 021. Nothing heavy runs in a request path

Status: Pinned

Decision. Every number shown in the UI or returned by a tool was computed offline and written to a table. The serving layer does indexed lookups only.

Rationale. Keeps p95 latency under 200ms, keeps Vercel inside its function limits, and makes the chat layer cheap. Indicator values for closed bars never change, so cache TTLs are long with invalidation only on the current day.

Consequence. Model inference happens nightly for all tickers and writes to `predictions`. No inference in the request path.

---

## 022. Neon Postgres as the single store

Status: Superseded by 053. The branching workflow below still applies, but on the local research instance.

Decision. One Postgres database. (Table list from this draft is stale; the authoritative schema is DESIGN §2.5, §5.7, §6.9, §6.10, §7.8, §8.5. Notably the proposed `regime` table was never built, since `universe` already stores quarterly per-criterion evaluation.)

Rationale. Scale-to-zero pricing, branching, and one query language across research and serving.

Branching workflow. Each weekly backtest writes `cell_stats` to a database branch. Diff against main. Merge manually after review. Backtest results become reviewable artifacts instead of silent overwrites.

---

## 023. Job hosting split across Actions and Modal

Status: Superseded by 039, 080, and 081. All jobs run locally on Windows under Task Scheduler. Modal is not used. GitHub Actions runs exactly one workflow, the 6-hourly health check.

Decision. GitHub Actions runs nightly ingest, indicator computation, event detection, outcome resolution, and scoring. Modal runs backtests, training, and parameter sweeps.

Rationale. Actions is free at 2,000 minutes monthly with cron built in. Modal handles long-running jobs with no timeout and per-second billing. Neither belongs on Vercel.

Known issue. Actions cron drifts 5 to 15 minutes under platform load. Acceptable for nightly work, not for market-hours polling. See ADR 024.

---

## 024. Five-minute polling during market hours

Status: Provisional

Decision. Poll every 5 minutes using batched quote requests of 50 to 100 symbols per call. Roughly 12 calls per hour covers 600 tickers.

Rationale. Compute is not the constraint. Bands are fixed after the prior close, so a tick is two comparisons per ticker. The constraints are the Yahoo rate limit, undocumented and roughly 100 to 2,000 requests hourly, and quote staleness of up to 15 minutes on some symbols. A one-minute poll against 15-minute-stale data is theater.

Debounce. One event per ticker per band per day, first touch only.

Revisit trigger. Tighten the interval only if the entry-timing sweep in ADR 007 shows edge decaying between 5 and 30 minutes. Move polling to a persistent Modal function once the live forward log matters, since Actions cron drift corrupts touch timestamps.

---

## 025. No text-to-SQL, six typed tools only

Status: Superseded by 074 (seven tools). The no-text-to-SQL principle and the closed-enum requirement remain in force.

Decision. The chat layer calls six functions with closed enums and validated ranges. No model-generated SQL reaches the database.

- `screen_signals(date, signal_types, universe, bw_regime?, trend?, min_adv?, limit)`
- `get_indicators(ticker, start, end, fields)`
- `get_stats(signal_type, horizon_days, target_pct, entry_kind, bw_regime?, trend?, ticker?)`
- `predict(ticker, as_of?)`
- `compare_instruments(ticker, as_of?, candidates)`
- `explain_signal(ticker, date)`

All enums closed. Dates rejected outside the data range. `limit` capped server-side. No string parameter reaches a query builder.

Rationale. Text-to-SQL hallucinates column semantics, breaks on schema change, and is an access-control problem. A fixed tool surface is testable and auditable.

---

## 026. Guardrails enforced in code, not in the prompt

Status: Pinned

Decision. Four rules, all implemented outside the model.

- Any response containing a probability must include $n_{eff}$ and the confidence interval. The tool returns them in the same object, so no path exists to a naked number. A post-response validator scans for percentage patterns without an adjacent sample size and rejects the turn.
- Cells below the $n$ threshold return a `suppressed` flag with a reason, never a number.
- The model performs no arithmetic. A tool computes it or the answer states the tool does not support it.
- Refusal on advice framing. Tools return historical frequencies conditional on past states, not forecasts of individual outcomes, and every answer carries that framing.

Rationale. Prompt-level guardrails degrade under adversarial or unusual phrasing. Schema-level and validator-level ones do not.

Model choice. Sonnet. Routing across six tools is easy work and the intelligence lives in `cell_stats`.

---

## 027. MCP server built after Phase 4

Status: Provisional

Decision. Wrap the same six tools as an MCP server over streamable HTTP once `cell_stats` holds real numbers.

Rationale. Three payoffs. Claude Desktop and Claude Code query the research database directly, converting the analysis loop from script-writing to asking questions. One tool implementation serves both the web chat and local clients. And a typed MCP server with auth and rate limiting is infrastructure work rather than a wrapper.

Auth. Bearer token minimum, scoped read-only, rate limited per token. An unauthenticated MCP endpoint on the public internet is an open database proxy.

Timing. Built after Phase 4, shipping within Phase 5 alongside the chat layer. An MCP server over an empty `cell_stats` demonstrates nothing. (Phase numbers per ADR 049.)

---

## 028. Quantile LightGBM, no reinforcement learning

Status: Pinned

Decision. The model predicts a distribution, not a number. LightGBM quantile objective, one model per $\tau \in \{0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95\}$, monotonicity enforced by sorting after fit. A second head predicts realized volatility over the horizon.

Metric is calibration, not accuracy. Reliability diagram plus Brier score plus pinball loss. A model saying 60% and being right 60% of the time beats a model saying 85% and being right 62% of the time.

RL rejected. Reinforcement learning solves sequential decision problems where actions influence state transitions. This is supervised prediction over near-independent events with a fixed horizon and no position-sizing feedback. RL would deliver worse results at ten times the effort and be unexplainable in review. If portfolio-level position sizing under capital constraints gets added later, that is a real sequential problem and RL earns reconsideration.

Feedback loop without RL. Log every prediction with its full feature vector, join realized outcomes after the horizon closes, retrain monthly on an expanding window.

---

## 029. Forward log is immutable

Status: Pinned

Decision. Predictions are never regenerated or overwritten. `model_version` increments and old rows stay. `features_json` stores the exact feature vector at prediction time.

Rationale. Recomputing features from history silently picks up revised data. The forward log is the single most convincing artifact in this project, and it stays convincing only if it is never rewritten. Most projects show a backtest. Almost none show a forward log.

---

## 030. Model promotion gated on calibration

Status: Superseded by 067, which expands this to four checks.

Decision. A retrained model serves only after its calibration error on the validation split falls below the incumbent's. Version bump, no in-place replacement.

Rationale. Prevents a model with better average loss and worse calibration from shipping. For a probability display, calibration is the product.

---

## 031. VIX stored as a daily column

Status: Pinned

Decision. Store VIX close alongside indicators, plus its trailing percentile, as a market-regime feature.

Rationale. Free, one series, and it separates single-name dips from market-wide ones. Combined with `spx_ret_1d` and the co-firing count, it captures whether an event is idiosyncratic or macro. Cluster risk is the main hidden exposure in a mega-cap universe, since the strategy is one macro bet wearing twenty tickers.

---

## 032. Tax reported pre and post

Status: Provisional. Amended 2026-08-13 to add a long-term rate — see the dated note below. Still Provisional.

Decision. Backtest reports pre-tax and after-tax results separately. Sleeve gains taxed at short-term ordinary rates. Wash-sale interaction flagged.

Rationale. The core-plus-sleeve structure trades the same tickers held long term. Selling a sleeve position at a loss triggers wash-sale disallowance if the ticker was bought within 30 days either side, including the core position and dividend reinvestment. This is a real accounting cost of the strategy, not a footnote.

Note. This is a modeling assumption for evaluation, not tax advice. Rates and rules vary by situation.

**Amended 2026-08-13 (Session 13): a long-term rate is added, and holding period decides which applies.**

The decision text above names only a short-term rate, correctly, because it describes the **sleeve**. Session 13 taxes something the ADR never contemplated: the benchmark arms. Buy-and-hold and trim-and-redeploy hold their positions for years, and taxing them at 37% was measurably wrong.

Measured on the train split before the amendment, buy-and-hold reported `post_tax_ret = +239.22%` against `pre_tax_ret = +383.66%`. Its 784 holding stints average roughly four and a half years and would be taxed near 20%, not 37%. The error ran in one direction: it **overstated the benchmark's tax and flattered every high-turnover arm measured against it**, including the signal arm the comparison exists to judge.

The amendment:

- `BenchmarkParams.long_term_tax_rate` defaults to 20%, the top US federal long-term bracket, pairing with the existing 37% top ordinary bracket. Neither carries state tax, NIIT, or bracket progression. `0.238` adds NIIT and is a one-field change.
- `BenchmarkParams.long_term_holding_days` is 365, and the comparison is **strictly greater than**. The statutory rule is "more than one year," so a position held exactly a year stays short-term.
- The two buckets net within themselves first and against each other only when one is negative, which is the actual netting rule. Two positive buckets each pay their own rate.
- A deferred wash-sale loss keeps its character into the following year, so a short-term loss returns to shelter short-term gains.

**Nothing about the sleeve changes.** The signal and random arms hold positions for five days or fewer, so 37% was and remains correct for them. This amendment moves the benchmarks only, and it moves them **against** the signal arm's relative standing.

The status stays Provisional. The gaps listed in DESIGN §8.8 are unchanged: no carry-forward past the window, nominal tax rather than compounded, rebalance partial disposals untaxed, and dividend reinvestment not modeled as a purchase.

---

## 033. Kill criteria fixed in advance

Status: Pinned

Decision. Written now, before sunk cost exists.

- No cell beats its per-ticker-year baseline by the power-adjusted threshold at sufficient $n_{eff}$ after FDR correction: the two-indicator hypothesis is dead as a standalone claim.
- Validation edge under half the training edge: overfit. Cut features, widen cells.
- Holdout edge negative: report it.

What survives a null result. The event-study engine with correct look-ahead handling and MFE/MAE tracking, the tool-restricted chat layer, the calibration methodology, and the ingest and scheduling pipeline. The pivot keeps the engine and swaps the input signal. Volatility term structure, earnings drift, cross-sectional momentum residuals, and volume-price divergence are all testable in the same framework with no rewrite.

Framing. The strongest version of this project is a rigorous event-study engine with a natural language interface and honest confidence intervals. Built for that outcome, a null result stops being a failure. A project reporting "I tested this rigorously and found no edge, here is the infrastructure proving it" reads better than a suspiciously profitable backtest.

---

## 034. Provenance on every generated row

Status: Pinned

Decision. `run_id` and `git_sha` on every row in `cell_stats`, `predictions`, and `events`. The `runs` table stores job name, parameters, timestamps, and status.

Rationale. When numbers change between runs, you need to know whether the data moved or the code moved. Without provenance that question is unanswerable.

---

## 035. Union universe, 2010 start, ADRs only for non-US

Status: Pinned

Decision. Training universe is the union of every S&P 500 member between 2010 and today, roughly 750 tickers, including names delisted or removed. Start date 2010-01-01 for events. Non-US exposure comes through US-listed ADRs only (TSM, ASML, SAP, NVO and comparable), never foreign primary listings.

Rationale. The union directly removes survivorship bias, which ADR 015 depends on. Cisco after 2007, Intel after 2019, and every removed name stay in the sample. A 2010 start covers the 2011 correction, the 2015 and 2018 selloffs, 2020, and 2022, which is four distinct drawdown regimes. 2008 is excluded because its microstructure differs enough to need separate treatment and its data quality costs more to clean than the added power is worth. ADRs come through the same pipeline with no extra plumbing, trade on US exchanges in USD, and settle on the US calendar.

Cost. Roughly 3M daily bars. Delisted tickers need explicit handling in every join.

---

## 036. SEC EDGAR for historical earnings dates, Finnhub for forward

Status: Pinned

Decision. Historical earnings dates come from SEC EDGAR 8-K filing dates, backfilled once and frozen. Forward earnings dates come from the Finnhub calendar on a 90-day rolling window, refreshed weekly.

Rationale. Finnhub's free tier caps historical earnings depth near 4 years, leaving a 12-year hole against a 2010 start. EDGAR's submissions API is free, unauthenticated, rate limited at 10 requests per second, and reaches past 2009. Earnings releases file as an 8-K carrying an EX-99.1 press release, and the 8-K filing date matches the earnings date closely. The 10-Q or 10-K filing date bounds it where the 8-K is ambiguous.

Storage. Every row carries `source` and `confidence`. Session timing (before or after market) is best-effort and comes from Finnhub where available. A 5-day window containing an earnings report is contaminated regardless of session.

---

## 037. Hourly bar archive starts now

Status: Pinned

Decision. Ingest 730 days of hourly bars immediately and continue accumulating nightly, even though nothing in Phase 1 or 2 reads them.

Rationale. Yahoo caps hourly history at roughly 730 days, so the archive only exists if you start it. ADR 010's intrabar ordering escalation needs hourly data, and the entry-timing sweep in ADR 007 is far more credible with intraday resolution. Waiting until the need is proven means the data no longer exists to fetch.

Cost. Roughly 5M rows. One additional nightly job.

---

## 038. Neon Launch tier

Status: Superseded by 053

Decision. Budget for Neon Launch at $19 monthly rather than the free tier.

Rationale. Daily plus hourly bars total roughly 8M rows, near 1GB with indexes, against a 0.5GB free-tier cap. Launch provides 10GB and supports branching, which ADR 022 depends on for reviewable backtest results.

---

## 039. Development runs on local hardware, cloud only for parallel sweeps

Status: Pinned

Decision. Backfill, indicator computation, backtests, and model training run on the local workstation: Ryzen 7 3700X (8 cores, 16 threads), 32GB DDR4-3600, RTX 3060 Ti 8GB, NVMe storage. Modal is reserved for parallel parameter sweeps and scheduled market-hours polling.

Rationale. The full daily bar set is roughly 3M rows, near 400MB in memory as float64. It fits in RAM with room for the entire backtest state. LightGBM on 3M rows with 20 features trains in minutes on 16 CPU threads and needs no GPU. Renting compute for work a local machine handles in the same wall-clock time adds cost and a deployment step for nothing.

Consequence. Design the backtest to run single-machine with per-ticker parallelism across 14 workers, leaving two of the 16 hardware threads for Postgres and the OS. Do not build for distributed execution. Modal jobs reuse the same code path with a different worker count.

---

## 040. Ingest starts 2009-01-01, events start 2010-01-01

Status: Pinned

Decision. Bar ingest begins 2009-01-01. Event detection begins 2010-01-01. The gap is warmup.

Rationale. The longest indicator chain is `rv_pct_252d`, a 252-day percentile of a 20-day realized volatility, requiring 272 prior bars. `sma200_slope_60` requires 260. Starting event detection on the first ingested bar produces a year of null indicator values, and null features silently drop events rather than failing loudly. One extra year of bars costs nothing and removes the boundary entirely.

Enforcement. A test asserts zero null values in every indicator column on or after 2010-01-01 for any ticker with continuous coverage.

---

## 041. float64 in compute, numeric in storage

Status: Pinned

Decision. All pandas computation uses float64. Postgres stores prices as `numeric(12,4)` and indicators as `numeric(12,6)`. Parquet caches on disk may use float32, since they are read-only artifacts never used for band comparison.

Rationale. Storage savings from float32 total roughly 120MB against a 10GB plan. Compute savings are unmeasurable, since rolling operations at this scale are memory-bandwidth bound. The risk is concentrated in rolling standard deviation: with prices near $400, float32 gives about 7 significant digits, and the variance calculation squares those, so catastrophic cancellation is possible. The band level is the exact number `_breach` compares against, so an error in the 5th digit flips events at the margin. `numeric` rather than `double precision` in Postgres means a stored value reads back identically with no representation drift.

---

## 042. Delisted tickers retained, era reporting instead of deletion

Status: Pinned

Decision. Tickers that left the index or delisted stay in the training universe. Trade eligibility is decided by the causal quarterly filter in ADR 014, never by present-day existence. An `is_terminal` flag on the final bar makes open positions exit explicitly.

Rationale. Roughly 250 of the 750 union names left the index between 2010 and 2026. They did not all fail: acquisitions tend to end above the last signal, declines end below, and deleting both removes the population the strategy is most exposed to. The class of "mega-cap that passed the health filter and then broke" is precisely the class that exits the index, and ADR 015 depends on measuring it.

Handling regime skew, which is the legitimate concern behind the deletion instinct. Report edge per era (2010-2014, 2015-2019, 2020-2023, 2024-2026) so imbalance is visible rather than hidden. Never weight by ticker. Cap per-ticker contribution in pooled reporting. Run the with-and-without comparison once as a config change and report the delta.

---

## 043. Advisory only, no execution path in v1

Status: Pinned

Decision. The system emits notifications and recommendations. It does not place orders. No broker client, no brokerage credential storage, and no code path capable of execution exists in the repository.

Consequences. Position state is user-declared through a `positions` table, not broker-synced. Live fill prices are user-entered rather than modeled. Every recommendation renders alongside the historical frequency, effective sample size, and confidence interval that produced it, per ADR 026.

Rationale. The absence of an execution path is the safety property, not a disabled flag. It also frames the project accurately: decision support with calibrated uncertainty rather than an automated trading system.

---

## 044. Fast Stochastic agreement as a tolerance

Status: Pinned

Decision. Agreement between fast and full Stochastic is a tolerance band, not equality:

$$\text{agree} \iff |\%K^{fast}_{t-1} - \%K^{full}_{t-1}| \leq \delta, \quad \delta = 5.0$$

`require_fast_agreement` defaults to False. `fast_agreement_tol` defaults to 5.0. One config flag enables it. Ablation runs after Phase 4.

Rationale. Requiring agreement cuts event count roughly 30%. Keeping it off preserves events and lets the model decide whether fast adds information. Storing both series costs nothing.

---

## 045. Stochastic crossover is a feature, never a gate

Status: Pinned

Decision. `k_crosses_above_d` and `k_crosses_below_d` are computed, stored, displayed in the audit log and detail panel, and available to the model as features. They never enter `detect()` and never affect a recommendation.

Rationale. A crossover rule delays entry by a day or two and interacts badly with a 5-day cap. Surfacing it as an additional data point lets the user apply their own judgment without the program's recommendation depending on it.

---

## 046. Mid-band exit optional, default off

Status: Pinned

Decision. Exit on a long touching `bb_mid` is a sixth exit condition. `exit_on_mid_band` defaults to False and is user-toggleable. Priority slots between target and upper band, since it is the nearer level.

Rationale. Mean-reversion trades frequently resolve at the mean rather than the far band. Costs one config flag to test.

---

## 047. Three-number output contract: terminal, peak, reachability

Status: Pinned

Decision. Forecast output never collapses to a single number. Three separate quantities:

$$\text{Terminal: } \hat{Q}_\tau(R_5) \qquad \text{Peak: } \hat{Q}_\tau(\text{MFE}_5) \qquad \text{Reachability: } P(\max_{t\leq 5} R_t \geq X)$$

Reachability is reported as a ladder with median time-to-touch per rung. MFE quantiles appear only in the detail panel, labeled as unattainable in practice.

Rationale. MFE is not an achievable return, because the peak is identifiable only afterward. Displaying a predicted peak as a headline invites treating it as a target, and realized results will land far below. Reachability is the honest number, since a limit order at the rung genuinely fills if the path touches it.

Reporting requirement, from Phase 4 onward: capture ratio per exit rule.

$$\eta = \frac{\mathbb{E}[R_{\text{exit}}]}{\mathbb{E}[\text{MFE}]}$$

Timeout-only rules typically land near 0.4. This number decides whether early-exit rules help.

---

## 048. Execution-ready seams built now, execution absent

Status: Pinned

Decision. Four structures exist from day one so that adding execution later is an adapter rather than a rewrite.

1. Order intent as a first-class object: side, ticker, quantity basis, limit level, stop level, time-in-force. Rendered as a notification today, serialized to a broker adapter later.
2. `positions` table with a `source` column, valued `user_declared` now and `broker_synced` later. All exit logic reads position state from this table.
3. Idempotency key on every intent: deterministic hash of ticker, date, signal type, and side. Prevents duplicate orders on retry.
4. Append-only audit log covering every signal, recommendation, and user action, carrying `run_id` and `git_sha`.

Explicitly not built: broker clients, brokerage credentials, and any code path that could place an order. See ADR 043.

---

## 049. v1 scope is detection, scanning, notification

Status: Pinned

Decision. Version one delivers ingest, indicator computation, event detection, and a scan function. No statistics, no predictions, no exit engine in the shipped surface.

Acceptance criterion:

```python
scan(tickers, signal_types, start, end, universe="trade") -> pd.DataFrame
```

One row per event with ticker, timestamp, signal type, touch level, %B, %K full, %K fast, crossover flags, drawdown bucket, and trend state.

Revised phase order. 1: ingest, indicators, scan, CLI. 2: live poller, notifications, positions. 3: exit engine, MFE/MAE, event table. 4: statistics, baselines, benchmarks, FDR. 5: frontend, chat, tools, MCP. 6: quantile model, calibration, forward log. 7: options.

Note. The exit engine is still designed before Phase 1 ships, because the event table schema must accommodate it. Designing it later forces a migration.

---

## 050. Live call overlay, no historical option backtest

Status: Pinned

Decision. Phase 2 adds a live call overlay. When a long signal fires, the system pulls the current option chain from yfinance and displays, for candidate strikes at the nearest expiry past day 5: cost at the actual ask, breakeven, payoff at each rung of the reachability ladder, and max loss. Labeled as priced from live quotes and explicitly not backtested. The decision to use it is deferred to the user, like every other recommendation.

Historical option backtesting stays deferred to Phase 7 per ADR 018.

Rationale correction. ADR 018 deferred options for a data reason, not a risk reason. A long call has defined risk capped at the premium, so the risk argument that defers puts and shorts does not apply to it. The actual blocker is that reconstructing 2015 implied volatility gets skew wrong, misses post-earnings IV crush of 30 to 50%, and ignores spreads of 1 to 3% of premium. Those errors are the same magnitude as the effect under measurement. Live chains carry none of those problems because the quotes are real.

Boundary. The overlay translates the shares-based reachability ladder into an option payoff. It never reports a historical hit rate for the option trade itself. All statistical claims come from the shares model.

---

## 051. Indicator registry with declared warmup

Status: Pinned

Decision. Indicators register through a decorator declaring dependencies, warmup length, and storage type.

```python
@register("rsi_14", deps=["close"], warmup=14, dtype="numeric(12,6)")
def rsi_14(bars: pd.DataFrame, p: IndicatorParams) -> pd.Series: ...
```

`compute_all` iterates the registry. The read-window expansion in the indicators job computes `max(warmup) * 1.6` calendar days rather than a literal constant, so adding a longer-warmup indicator adapts the job automatically.

Schema stays wide. Adding an indicator costs one function, one decorator, one migration, and a targeted recompute via `cscan indicators --only <name>`, roughly two minutes end to end. Entity-attribute-value storage is rejected: it would cost query readability permanently to save a migration.

Rationale. More indicators are planned but unspecified. The registry makes addition mechanical while keeping the friction where it belongs, in `core/signals.py`, where using a new indicator in a signal is a deliberate change.

---

## 052. Progress reporting standard

Status: Pinned

Decision. Every job expected to exceed 30 seconds reports progress through `rich.progress`, showing current item, completed over total, elapsed, ETA, and a running error count. Parallel jobs render a live per-worker table. `--quiet` emits one structured JSON line per 100 items for cron contexts.

The hourly backfill checkpoints to disk after each ticker so an interrupt resumes rather than restarting. Applies to any job over roughly ten minutes.

Rationale. `rich` over bare `tqdm` for nested bars and live tables. A 5.4-hour job with no output is indistinguishable from a hung one.

---

## 053. Two-store split: local research, cloud serving

Status: Pinned. Supersedes 038.

Decision. Two Postgres instances with different jobs.

Research store, local Docker: daily and hourly bars, indicators for all tickers, `bar_rejects`, `runs`. Roughly 10M rows, 1.5GB. Never leaves the workstation.

Serving store, Neon free tier: `tickers`, `universe`, `events`, indicators restricted to the trade universe over the last 3 years, `cell_stats`, `predictions`, `positions`. Roughly 200k rows, under 150MB.

Same migrations applied to both. A nightly export builds the subset locally and upserts to cloud, about 20 seconds.

Rationale. ADR 038 sized a cloud database for the full research dataset, which never needs to be remote. The serving layer never queries a raw bar: the screener reads `events`, charts read roughly 45k indicator rows, statistics read a few hundred `cell_stats` rows. Free tier is sufficient permanently.

Neon over Supabase because the requirement is exactly one thing, Postgres over the network, and Supabase's auth, storage, and realtime features are unused surface area. Migration between them is a `pg_dump`. Revisit only if hosted auth becomes wanted.

No EC2 and no persistent cloud compute. Vercel serves frontend and API, Neon serves data, GitHub Actions and the local workstation run jobs.

Steady-state cost through Phase 6: under $15 monthly, consisting only of Anthropic API usage.

**Superseded on sizing by ADR 137, 2026-08-20.** The note below is correct
about *why* 14.6M rows is not the sync payload, and wrong about the total:
it predates `v_chart` reading `FROM bars`. Full history measures 2,149MB,
not 150MB, and the served subset is three years. The decision — two stores,
local research authoritative, cloud derived — is unchanged.

**Sizing re-verified 2026-08-19, and the headline number is alarming until
you read which rows it counts.** `events` is now **14,604,735 rows / 10 GB**
locally — 70x this ADR's whole-serving-store estimate, and enough to make a
reader assume the free tier is out.

It is not. That table holds **23 config hashes x 4 entry kinds**. The
serving store carries one config at one grain, and measured:

    events, all configs x all entry kinds    14,604,735 rows,  10 GB
    events, live config, next_open only         157,915 rows

157,915 against this ADR's "roughly 200k rows, under 150MB" for the whole
subset. The estimate holds; the growth is entirely in slices that never
leave the workstation — the config sweep (ADR 059) and ADR 122's
out-of-trade events, which exist to keep the ticker page complete and are
excluded from every statistical read.

Recorded because `docs/BACKLOG.md` carried an item asserting the opposite
("`events` at 14.6M rows does not fit Neon's free tier, so what gets synced
is a paid decision"). That read the local row count as the sync payload.
The item is removed; the sync job remains unbuilt but undecided-nothing.

---

## 054. Notifier protocol, three channels

Status: Pinned

Decision. `Notifier` protocol with three implementations: SMTP email, Discord webhook, and ntfy. Each independently toggleable in config, any combination active simultaneously.

Rationale. Different urgency levels suit different channels, and the protocol makes adding a fourth trivial. Discord and ntfy both deliver mobile push with no auth flow.

---

## 055. Frozen universe CSV committed to the repo

Status: Pinned

Decision. The training universe is built once from a Wikipedia scrape of S&P 500 component changes, reviewed manually, and frozen to `data/universe_union.csv` in version control. Roughly 600 to 750 tickers with add and remove dates.

Rationale. The universe must be reproducible and reviewable. Depending on a live scrape means the training set silently changes when the page edits. A committed CSV makes universe composition a reviewable diff. The manual review pass catches the inconsistent formatting in older rows and post-removal ticker changes without smuggling in hand-picked selection, since the scrape defines membership and review only corrects parse errors.

---

## 056. Cluster tagging replaces position blocking

Status: Pinned

Decision. The engine emits every candidate event. Overlapping events on the same ticker are tagged rather than suppressed.

```sql
cluster_id       bigint,   -- shared across overlapping events on one ticker
seq_in_cluster   int,      -- 1 = first touch, 2 = second
is_cluster_head  boolean,
days_since_head  int
```

Consumers filter as needed. Primary statistics use `is_cluster_head = true` for non-overlapping windows and clean standard errors. Secondary statistics use all events to measure whether later touches outperform. The live advisory fires on every touch and defers the decision to the user. `skipped_candidates` is removed.

Rationale. The original design conflated a statistical concern with a product concern. Overlapping windows correlate observations, which matters for inference. But a second touch inside an open position is a legitimate add-to-position signal, and suppressing it silences the system exactly when averaging down is under consideration. Tagging satisfies both.

New question this makes answerable: does the second touch outperform the first? A higher hit rate on `seq_in_cluster = 2` validates averaging down with a number. A lower one identifies the falling-knife case. Either result is useful.

Note. Portfolio-level pyramiding needs position sizing and lands after Phase 4. Phase 4 measures per-event outcomes by sequence only.

---

## 057. Multi-signal emits one row with strength

Status: Pinned. Short-side ranking extended 2026-08-13 by ADR 108 — see the dated note below.

Decision. Multiple signals firing on the same ticker within the same trading day emit one event row.

```sql
signal_type       text,      -- most specific that fired
signal_types_all  text[],    -- all concurrent
signal_strength   int        -- count of distinct concurrent signals
```

Specificity ranking, fixed: `CONFLUENCE_LOW` > `BB_LOWER_TOUCH` > `STOCH_OVERSOLD`, mirrored for the high side. `signal_strength` becomes both a model feature and a headline grid dimension.

Rationale. The strategy operates on a days-to-months horizon, so sub-day granularity is noise. Two indicators firing hours apart is one alignment event, and the advisory action is identical either way. Emitting separate rows would double-count in pooled statistics. Whether strength 2 outperforms strength 1 becomes measurable rather than assumed.

**Ranking extended 2026-08-13 (ADR 108).** The short side becomes `BEAR_CLOSE_ABOVE_UPPER` > `CONFLUENCE_HIGH` > `BB_UPPER_TOUCH` > `STOCH_OVERBOUGHT`. The new type ranks first because it requires a band breach *and* a close-confirmed rejection of it, which is strictly more specific than a band touch plus a stochastic extreme.

**The two sides are no longer mirrors,** and the "mirrored for the high side" phrasing above no longer describes the ranking. That is deliberate rather than an oversight: ADR 106 already rejected long/short symmetry as an assumption, and no bullish counterpart to this pattern was requested. The long side stands at `CONFLUENCE_LOW` > `BB_LOWER_TOUCH` > `STOCH_OVERSOLD`.

**`signal_strength` shifts for existing events on days the new type fires,** which is what forces a new `config_hash` rather than an in-place backfill.

---

## 058. Both sides computed, only long surfaced

Status: Pinned. Surfacing clause superseded 2026-08-13 — see the dated note below. The both-sides-computed clause stands unchanged.

Decision. The engine constructs short events alongside long ones from the first run, at the cost of a sign flip and borrow accounting. Only long events surface in v1's UI and notifications.

Rationale. Zero marginal cost, and it gives the statistics layer long-versus-short asymmetry data immediately. ADR 016's band-walking hypothesis becomes testable before any short is ever recommended.

**Amended 2026-08-13: both sides surface, and have all along.**

The "only long events surface" clause was never implemented. `jobs/poll.py` loops over both sides and sends a notification for each, with no side filter anywhere in the path, and `v_screen` joins `c.side = e.side` rather than pinning `side = 'long'`. Found by reading the code against this ADR while scoping a new short-side signal, and confirmed against a live poller session: `reports/poller_session_2026_08_13_083548.csv` holds 21 `confluence_high` short rows, all notified.

The code is amended into the ADR rather than the reverse, for three reasons:

1. **ADR 106 removed the premise.** Short entries now use the same universe and criteria as long, so "before any short is ever recommended" describes a gate the project no longer has.
2. **ADR 017 makes the upper-band signal actionable.** Trimming a held position on `CONFLUENCE_HIGH` is the primary use, and a trim signal a person never sees is inert.
3. **v1 is over.** The project is past Session 9, past the Phase 3 gate, and past Sessions 10 through 13. The package version moves to 0.2.0 on this commit to mark the line, so "in v1" stops being a live constraint that reads as current.

One asymmetry is retained and is deliberate: `jobs/poll.py` builds a call overlay for long signals only (ADR 050). That is about the option chain, not about surfacing.

Nothing about advisory-only changes. ADR 043 and invariant 7 stand: a surfaced short signal states what fired and what historically followed, exactly as a long one does, and recommends no action.

---

## 059. Default config validated before sweeping

Status: Pinned

Decision. The first backtest run uses a single default config: ATR stop at k=1.5, target 4%, `NEXT_OPEN` entry. The full validation harness runs against it and roughly 20 events get inspected by hand against charts before any sweep executes.

The full 18-config sweep is mandatory before any result is published or acted on. Validation-first is about ordering, not about skipping coverage.

Rationale. Sweeping over a buggy engine produces eighteen confidently wrong answers and no signal that anything is wrong.

---

## 060. Backtest is deterministic, config-hashed

Status: Pinned

Decision. `backtest(config, bars, indicators, universe) -> events_df` is a pure function. Identical config plus identical data produces byte-identical output.

Requirements. Sort tickers before dispatch and sort collected results before writing, since `as_completed` returns nondeterministically. No wall-clock reads inside the engine; `run_id` and timestamps are injected by the caller. Randomized benchmark arms seed from `config_hash`. Every event row carries `config_hash`, a deterministic hash of the serialized config, so sweep results coexist in one table.

Enforcement. A test asserts two runs with identical config produce identical event content, ignoring `run_id`.

Separation. The engine computes no statistics, selects no parameters, and knows nothing about baselines. A sweep runs the engine eighteen times; the statistics layer runs once over the union.

---

## 061. Randomization null over parametric tests

Status: Pinned

Decision. The primary significance test is a randomization null from benchmark arm 2. Entry dates are sampled matching the signal's empirical firing rate per ticker-year, identical exit rules applied, seeded from `config_hash`. Signal performance above the 97.5th percentile of the null distribution is the criterion. Parametric p-values are stored as a cross-check.

Replication counts: 200 on the default config and on validation runs, 50 during parameter sweeps where ranking rather than significance is the goal. Any anomalous sweep result escalates to the full 200.

Rationale. The randomization null absorbs clustering, drift, and exit-rule path dependence automatically. No closed-form test handles all three cleanly.

---

## 062. Dual baselines, empirical headline

Status: Pinned

Decision. Two baselines computed per ticker-year and both stored. Empirical: the realized hit rate across all trading days in that ticker-year. Parametric: from trailing 252-day drift and volatility,

$$P_{base} = 1 - \Phi\left(\frac{X - \mu_{5d}}{\sigma_{5d}}\right)$$

Edge is reported against the empirical baseline. The parametric one is a diagnostic: large disagreement flags a non-normal return distribution for that ticker-year.

A cell's baseline is the event-weighted mean of its constituent events' per-ticker-year baselines, never a pooled rate over all days.

Reachability targets are reported at both fixed percentages (2, 3, 5, 10%) and volatility-scaled levels (0.5, 1.0, 1.5 times $\sigma_{5d}$). Fixed is the headline because it matches how a limit order is placed. Scaled is the diagnostic that reveals whether an apparent edge is really a volatility effect.

---

## 063. LightGBM over sequence models

Status: Pinned

Decision. The Phase 6 model is gradient-boosted trees on tabular event features. No LSTM, no transformer, no sequence architecture.

Rationale. The data is roughly 40,000 independent rows with about 20 tabular features. Temporal structure is already compressed into those features: %K encodes 14 days, `rv_pct_252d` encodes a year. Feeding raw sequences would force the model to relearn indicators already computed, from a sample far too small to support it. Gradient boosting dominates tabular data at this scale, trains in seconds on CPU, handles missing values natively, calibrates cleanly with isotonic regression, and provides interpretable feature attribution.

The GPU stays idle through Phase 6. That is the correct outcome, not a waste.

Relationship to the statistics layer. `cell_stats` is the coarse, human-readable answer and gates the model: if no cell shows edge, the model has nothing to find. The model's contribution is resolution, separating cases the cell pools together, plus the terminal quantile fan that no lookup can produce.

---

## 064. Eleven independent heads, timeout-return targets

Status: Pinned

Decision. Eleven models on a shared feature set: five quantile heads for terminal return, four binary heads for upside reachability, two binary heads for adverse excursion.

$$\hat{Q}_\tau(R_5), \tau \in \{0.05, 0.25, 0.50, 0.75, 0.95\}$$
$$\hat{P}(\max_{t\leq5} R_t \geq X), X \in \{2,3,5,10\}\%$$
$$\hat{P}(\min_{t\leq5} R_t \leq -Y), Y \in \{3,5\}\%$$

Not a mixture of experts: no gate, no routing. Eleven different questions from identical features. Separation is required because quantile regression and binary classification need different loss functions, and the binary targets are genuinely distinct events rather than one event at shifted thresholds.

The adverse heads are the stop-loss warning. They tell a user how likely a stop is to trigger before the target, which is the quantity ADR 008's first-passage math identified as decisive.

Targets use timeout return, meaning the raw 5-day forward return ignoring all exit rules. Exit policy is a separate layer applied on top. Training on exit-rule returns would couple the model to config, forcing a retrain on every stop or target change.

Quantile crossing is fixed post-fit by sorting.

Total training time roughly 5 minutes for all eleven.

---

## 065. Purged walk-forward CV, cluster-weighted

Status: Pinned

Decision. Cross-validation inside the training split is expanding-window walk-forward, never random K-fold.

```
fold 1: train 2010-2014 -> validate 2015
fold 7: train 2010-2020 -> validate 2021
```

Purge: drop training events whose 5-day forward window overlaps the validation fold start. Embargo: drop validation events in the fold's first 5 trading days.

Sample weighting: cluster members weighted 1/|cluster| so a four-touch cluster does not count as four independent observations. Co-firing is deliberately not weighted here, since the randomization null in ADR 061 accounts for it at the reporting layer and double-correcting would understate confidence.

Hyperparameters kept conservative given an effective sample near 8,000 after clustering: `num_leaves=15, max_depth=4, min_child_samples=100, learning_rate=0.03, feature_fraction=0.7, bagging_fraction=0.7, lambda_l2=5.0`, early stopping with patience 50.

Monotonic constraints applied only where the sign is known a priori. Deeper drawdown must not increase upside reachability. `days_to_earnings` stays unconstrained.

Excluded features and why: raw price and band levels (non-stationary across tickers and eras), `era` (invites regime memorization and is unavailable for future prediction), `ticker` identity (60 names over 40k events permits memorizing individual histories; sector is the right granularity).

---

## 066. Nightly inference, t-1 invariant

Status: Superseded by 069

Decision. Inference runs once nightly over the trade universe, roughly 60 tickers times 11 models, completing in about 2 seconds. Results write to `predictions` keyed by `(ticker, as_of)`. Signal-time inference is a database lookup, never a model call.

The invariant that makes this correct: every feature is evaluated at t-1 and bands are fixed at the prior close, so the prediction computed after Monday's close is valid for any signal firing at any time on Tuesday.

This invariant must be stated in code comments at the feature-construction boundary. Adding any intraday-varying feature breaks it and would require live inference. Do not add one without revisiting this ADR.

---

## 067. Four-check promotion gate

Status: Pinned

Decision. A retrained model serves only after passing all four checks on the validation split against the incumbent.

1. Expected calibration error strictly decreased
2. Brier score did not increase by more than 0.002
3. Quantile coverage within 5 points of nominal for every tau
4. No feature's relative importance shifted by more than 40%

Check 2 prevents the degenerate win where a model achieves perfect calibration by predicting the base rate everywhere, gaining ECE while losing all discrimination. Check 4 catches feature-pipeline changes, which present as model changes and are otherwise invisible.

Failure leaves the incumbent serving; the candidate is logged with full metrics. Success increments `model_version`. Predictions are never regenerated, per ADR 029.

Baseline requirement. Every head is also compared against the corresponding `cell_stats` frequency. If the model does not beat the empirical lookup on Brier score, the lookup ships alone and the model does not serve.

---

## 068. Single model, sector as categorical

Status: Pinned

Decision. One model per head, with `sector` as a categorical feature. No per-sector models.

Rationale. Gradient boosting splits on the categorical feature wherever the data supports it, producing sector-specific behavior inside a single model fit only where justified. Separate models force the split everywhere, including where roughly 3,600 events per sector cannot support it. The trade universe is also heavily tech-weighted, so several sectors would have too few names for a separate model regardless.

Verification. After training, inspect whether `sector` appears in high-importance splits and whether SHAP interaction values between sector and top features are large. Strong interactions plus adequate per-sector volume would justify revisiting.

---

## 069. Live inference at trigger, nightly batch for screener

Status: Pinned. Supersedes 066.

Decision. Two inference paths.

Live inference runs inside the polling loop at the moment a signal triggers. The poller loads all eleven model artifacts at 09:15 alongside the band levels. Inference on one row across eleven models takes well under a millisecond on CPU, so it fits inside the polling tick.

Nightly batch inference still runs after close over the whole trade universe, feeding the screener view for tickers with no active signal.

Rationale. With the current feature set both paths produce identical numbers, since every feature is evaluated at t-1. Live inference matters because it unlocks a feature class that nightly computation cannot express:

$$\%B_{live} = \frac{P_{now} - \text{lower}_{t-1}}{\text{upper}_{t-1} - \text{lower}_{t-1}}$$

A touch poking 0.2% below the band is a different event from one crashing 4% through it, and depth-of-breach is plausibly among the stronger available features. The same applies to live excursion measured in ATR units.

Precedent. This is the HandVol decision applied again: small model, CPU inference, real-time path, no GPU bussing latency.

Backtest consequence. If breach-depth features are adopted, the backtest must construct them. Daily bars approximate breach depth from the bar low relative to the band. Hourly bars from 2024 forward give it exactly. The feature therefore enters with a documented approximation before 2024, which is a further argument for ADR 037.

Sequencing. Breach-depth features are added in Phase 6 after the base model exists, so their contribution is measurable against a baseline rather than assumed.

Note. ADR 066's t-1 invariant is now explicitly relaxed for the live path only. The nightly path retains it.

---

## 070. Serving API is pure SQL, ten endpoints

Status: Pinned

Decision. Every endpoint is an indexed SELECT executed by Next.js against Neon through the Postgres driver. No Python functions on Vercel, no computation, no model calls in the request path. Backtests, training, and batch inference all run locally per ADR 039, so nothing needs hosting.

Endpoints: `/api/screen`, `/api/ticker/:sym`, `/api/stats`, `/api/predict/:sym`, `/api/events`, `/api/forward`, `/api/universe`, `/api/health`, and `/api/positions` for read and write.

Response schema requirement. Any response carrying a probability structurally requires `n_eff`, confidence interval, and baseline. Cell and prediction data are nested objects rather than flattened columns, so absence is structurally obvious.

Caching keys on `run_id` rather than time, since closed-session data never changes. Nightly jobs call `revalidateTag()` after writing. Indicator state, including all band levels and stochastic values, caches per ticker-day with effectively infinite TTL and invalidation only for the current day.

Error contract. `SUPPRESSED` returns HTTP 200 because insufficient data is a valid answer, not a failure. Every response carries `meta.as_of` and `meta.staleness_days`, and the UI banners above 2 days, so a failed nightly job cannot silently serve stale data as current.

Rate limiting is a monitoring note, not a build item. API spend is watched directly.

---

## 071. Auth deferred to final development stage

Status: Pinned

Decision. No authentication through Phase 6. Read and write endpoints are open. The `positions` table carries an unused `user_id` column reserved for later.

Rationale. Two known users, both trusted, and the data derives from public market sources. Building auth early costs development time against zero current risk. The column reservation makes the later addition a filter clause rather than a migration.

---

## 072. Shared handler layer, two transports

Status: Pinned

Decision. Business logic lives in handler functions. The HTTP API and the MCP server both call those handlers directly. The MCP server does not call the HTTP endpoints over the network.

Rationale. One implementation, one contract, no network hop, and the tool schema stays automatically identical to the API schema. Divergence between the two surfaces becomes structurally impossible rather than a discipline problem, mirroring ADR 006's treatment of the signal contract.

---

## 073. Personal trade log and exit push notifications

Status: Pinned

Decision. `/api/positions` tracks closed positions with realized returns, building a personal trade log alongside the model's forward log. Exit signals push through the configured notification channels rather than waiting for the user to check.

Rationale. The trade log is a second forward record measuring user decisions rather than model predictions, and comparing the two is directly informative about whether the system helps. An upper-band touch on day 2 of a 5-day hold is precisely the moment a notification carries value.

Both land in Phase 2.

---

## 074. Seven tools, closed enums

Status: Pinned

Decision. The chat and MCP surface exposes exactly seven tools: `screen_signals`, `get_stats`, `get_indicators`, `get_events`, `predict`, `explain_signal`, `get_universe`. `compare_instruments` from the original design is removed, since options moved to a live overlay.

Every enum is closed. Dates validate against the ingested window. `limit` is capped server-side at 200 regardless of the value passed.

Tool schemas dominate input tokens, so a small tool count is a cost decision as well as a correctness one. `compare_positions` joins in Phase 2 with the trade log.

---

## 075. Validator requires sourcing, not advice avoidance

Status: Pinned. Corrects an earlier draft rule.

Decision. The response validator does not ban advisory language. It requires that every advisory statement sit within the same paragraph as a tool-sourced statistic.

Checks, all post-turn and pre-delivery:

| Check | Rule |
|---|---|
| Naked probability | A percentage with no `n=` or sample reference within 200 characters |
| Unsourced claim | A statistic present with zero tool calls in the turn |
| Unsourced advisory | An advisory sentence with no tool-sourced number in the same paragraph |
| Suppressed leak | A rate stated for a cell whose tool result was `suppressed` |
| Fabricated ticker | An unrecognized uppercase token; flagged and logged, not rejected |

One retry with the failure reason appended. A second failure returns a fixed message plus the raw tool results.

Rationale for the correction. ADR 043 makes this an advisory system. Notifications and generated reports both state what fired and what historically followed. A chat layer forbidden from doing the same would be inconsistent with the product. The actual risk is unsourced advice, not advice.

Absolute carve-out, no exceptions: no claims about a specific person's financial situation, tax position, or suitability. Nothing in the database sources those.

Web fetch remains available for company context. Fetched content is attributed explicitly and never merged into a statistical claim.

---

## 076. Database views are the shared contract

Status: Pinned. Refines 072.

Decision. Query logic lives in Postgres views. TypeScript API routes select from those views. Python MCP handlers select from the same views. Neither language contains query logic.

Rationale. ADR 072 named a Python handler layer as the shared contract, which would have required either duplicating queries in TypeScript or hosting a Python service. Views achieve the same guarantee at the database level: changing a response shape means changing one view, and both consumers change simultaneously. Drift becomes impossible rather than merely discouraged.

Secondary benefit. ADR 070's requirement that any probability response carry `n_eff` and a confidence interval becomes structural, since those are columns in the view. Returning a bare probability requires deliberately dropping columns.

---

## 077. Model choice is config, Haiku-first routing

Status: Pinned

Decision. `ANTHROPIC_MODEL` is an environment variable. Sonnet is the default. Haiku is available and used first for turns likely to need a single tool call and a table render, escalating to Sonnet when the turn requires comparing cells or explaining reasoning.

Cost is monitored directly rather than rate-limited. Current pricing should be checked against Anthropic's documentation before budgeting, since published rates change.

---

## 078. Inference stays with the poller, not on Vercel

Status: Pinned

Decision. Model inference runs in the polling process, which loads all eleven artifacts at market open. Vercel reads predictions from the database and never runs a model.

Rationale. LightGBM artifacts and their dependency stack would fit inside Vercel's Python bundle limit, so this is a choice rather than a constraint. A second inference path would create a second place where model version, feature construction, and calibration could drift, in exchange for capability the poller already provides.

Revisit only if a "predict for an arbitrary hypothetical state" endpoint becomes wanted, which is the one case a stateless function serves better.

---

## 079. Three environments, no staging

Status: Pinned

Decision. `local` (Postgres in Docker on the workstation, running all research, backtests, training, and the poller), `preview` (Neon branch, Vercel preview builds per PR), and `prod` (Neon main, Vercel production). No staging environment.

Rationale. One user plus branch-per-PR databases means staging would add ceremony without catching anything.

Deploy pipeline. Push to main triggers ruff, mypy, and pytest in Actions, then Vercel builds and deploys a preview against a database branch. Merge migrates prod and deploys. Migrations run before deploy, never after, and are forward-compatible: a column drop ships one release after the code stops reading it. Alembic handles versioning, and both databases receive identical migrations, which is what makes the research-to-serving sync safe.

Secrets. Vercel receives only `DATABASE_URL_SERVING` and `ANTHROPIC_API_KEY`. Everything else stays local. `SEC_USER_AGENT` must contain a real email; SEC blocks requests without it at the IP level, persistently. Config precedence: CLI flag, then environment variable, then `config.toml`, then dataclass default, resolved by one tested function.

Cost ceiling. Under $15 monthly, consisting only of Anthropic API usage. If the Neon serving database approaches 400MB, tighten the sync filters rather than upgrading; growth past that means the filters drifted from ADR 053's intent.

---

## 080. Windows Task Scheduler with catch-up, scheduled_runs table

Status: Pinned. Revised: systemd replaced by Task Scheduler when WSL2 was dropped (ADR 081).

Decision. Jobs run under Windows Task Scheduler with **"Run task as soon as possible after a scheduled start is missed"** enabled, so a job missed while the machine was off fires at next boot regardless of time of day.

```
16:30 ET  nightly   ingest, indicators, events, outcomes, sync
09:15 ET  poller    runs until 16:00
Sun 02:00 weekly    backtest, cell_stats, sync
1st 03:00 monthly   retrain, calibrate, promote or hold
```

Each task invokes `cscan <job>` through a `.bat` wrapper in `scripts/` that activates the virtualenv and sets `CAPSCAN_ENV`. Task definitions are exported to `scripts/tasks/*.xml` and committed, so the schedule is reproducible rather than living only in a GUI.

A `scheduled_runs` table records `(job, scheduled_for, actual_start, delay_seconds, status, run_id)`. A delay above 3600 seconds means the machine was off, and `cscan status` surfaces those explicitly rather than leaving the gap to be inferred.

This is safe because every job is idempotent per DESIGN §2.6: overlapping fetch windows, upserts everywhere, and windowed recomputes. A nightly job running at 11 AM the following day produces correct results.

GitHub Actions runs exactly one workflow: a health check every 6 hours that hits `/api/health` and alerts if staleness exceeds 2 days.

Rationale for the switch. systemd's `Persistent=true` was the sole reason WSL2 was in the design. Task Scheduler provides the identical behavior natively, so the WSL2 layer bought nothing and cost a layer of indirection.

---

## 081. Native Windows, Linux only inside the Postgres container

Status: Pinned. Supersedes the earlier WSL2 layout.

Decision. All Python jobs, backtests, training, and the poller run natively on Windows. WSL2 is not a development environment. The only Linux in the local stack is the `postgres:16` container image, which Docker Desktop runs in its own VM transparently.

```
C:/Users/daris/Desktop/School/capitalscan/
  data/cache/     gitignored, ~11,300 files, ~1.2 GB
  logs/           gitignored
  models/         Git LFS on promotion
  scripts/        .bat wrappers + exported Task Scheduler XML
```

Postgres data lives in a Docker named volume, independent of repo location.

**Consequence that must be handled in code: `ProcessPoolExecutor` uses spawn on Windows, not fork.**

- Every job module must be importable without side effects. No top-level execution.
- Every entry point needs `if __name__ == "__main__":`.
- Worker startup costs roughly 1 second each because spawn re-imports the module. This is a one-time cost per job since the pool reuses workers, not a per-task cost.
- Anything passed to a worker must be picklable. Frozen dataclasses from `core/config.py` are; database connections and open file handles are not. Workers open their own connections.

Rationale. WSL2 existed in the design solely for systemd's `Persistent=true`. Task Scheduler provides the same catch-up behavior (ADR 080), so WSL2 was a layer with no remaining justification. Dropping it also removes the `/mnt/c` 9p filesystem question entirely, which the measurements in the earlier draft had already shown to be negligible but which no longer needs discussing.

Precedent. Mini-Stockfish disk-streamed an 80 GB Parquet dataset natively on Windows, which is far heavier IO than this project performs.

Postgres tuning for 32 GB shared with other applications: `shared_buffers=1GB`, `work_mem=32MB`, `maintenance_work_mem=512MB`, `effective_cache_size=4GB`, `max_parallel_workers=8`. Peak footprint during backfill near 4 GB including Python workers.

---

## 082. Allowlist WIP snapshots, no full-repo auto-commit

Status: Pinned

Decision. A background script commits an explicit path allowlist to a throwaway `wip` branch every 4 hours, force-pushed and never merged. `git add -A` is never used.

```bash
git add core/ jobs/ research/ web/src/ handlers/ tests/ docs/
git commit -m "wip $(date -Iseconds)" || exit 0
git push -f origin HEAD:wip
```

Rejected: automated full-repo commits to main. Five failure modes. Mid-edit snapshots destroy bisect usefulness. `git add -A` will eventually catch a secret file, and a leaked API key in public history is permanent. Model artifacts and caches are binaries that git stores as full copies, growing the repo by hundreds of megabytes per year for files that get overwritten. GitHub blocks files above 100MB, warns past 1GB, and caps at 5GB, none of which accommodate a 1.5GB research database. And automated commits conflict with manual ones.

Storage tiers. Code, config, migrations, docs, `universe_union.csv`, and fixtures in git with manual commits. Promoted model artifacts in Git LFS, roughly 22MB per version, monthly. `cell_stats` exports as CSV in git weekly, since the diffs are meaningful. Research database dumps as GitHub Release assets monthly, `pg_dump -Fc` compressing 1.5GB to roughly 300MB, plus nightly dumps to a second local disk. Raw fetch cache nowhere, since it is refetchable.

---

## 083. Backup tiers, forward log is the irreplaceable asset

Status: Pinned

Decision. Research database backs up nightly via `pg_dump` to a second local disk, 7 daily plus 4 weekly, with monthly copies to GitHub Releases. Serving database relies on Neon point-in-time restore. Raw cache is not backed up. Model artifacts go to Git LFS on promotion. Code and config are in git.

Full disaster recovery from workstation loss is roughly 4 hours: clone, backfill, retrain. Everything is reproducible from public data plus committed code, which is what makes this light posture acceptable.

The one exception. `predictions` and `outcomes` cannot be recreated after the fact, because a prediction made on a past date cannot be honestly regenerated later. They live in the serving database on Neon, which is managed and backed up, rather than only locally.

Monitoring is unhosted. Every job writes a `runs` row; `ie status` prints last run and staleness per job; failures notify through the same `Notifier` protocol as signals. Logs are rotating JSON lines in `logs/` plus stdout, read with `cscan logs --job nightly --tail 100`. No aggregation service.

---

## 084. Poller gaps accepted and logged

Status: Pinned

Decision. The poller runs only while the workstation is on. Gaps are accepted in v1 and recorded explicitly in a `poller_sessions` table so the forward log knows which market days had no intraday coverage.

Rationale. Phase 2's poller proves the mechanism. The forward log does not become load-bearing until Phase 6, and by then moving the poller to Modal is a small change. Recording gaps explicitly prevents a future analysis from treating missing coverage as an absence of signals.

---

## 085. Test tiers weighted by failure silence

Status: Pinned

Decision. Coverage is allocated by how silently a failure would propagate, not uniformly.

| Area | Coverage |
|---|---|
| `core/signals.py`, `core/exits.py` | Exhaustive: unit, property, golden |
| Data validation and ingest | High |
| Statistics layer | High |
| API routes, UI, CLI | Smoke only |

Rationale. A bug in `exits.py` produces a plausible-looking wrong number that could persist for months. A bug in the screener produces a blank screen noticed immediately.

Tiers: `tests/unit` (pure functions, in-memory, under 1s), `tests/property` (hypothesis invariants), `tests/golden` (hand-verified known answers), `tests/integration` (real Postgres via testcontainers), `tests/acceptance` (phase gates, run manually).

Five tests carry the correctness load, each catching a failure that would otherwise ship silently:

1. Look-ahead detection. Shift all indicators forward one bar, rerun detection, assert Jaccard overlap below 0.5. High overlap means the signal is not reading the indicators or is already using future data.
2. Signal path parity. `detect()` on a bar must produce the same signal set as `breach_live()` walked across a simulated intraday path (open, low, high, close). This is ADR 006's enforcement.
3. Determinism. Two runs with identical config produce identical frames ignoring `run_id`, with test-ordering randomization enabled to catch hidden global state.
4. Exit resolver invariants, property-based: exit price within the bar's range, holding days in bounds, `mae <= 0 <= mfe`, and critically `mfe >= realized_return`. A violation there means path metrics and the exit disagree about what happened.
5. Split leakage, structural: date bounds per split, and no training event's forward window entering a validation fold.

CI: fast tier (ruff, mypy, unit, property) under 60 seconds; slow tier (golden, integration) under 5 minutes. Acceptance tests never run in CI. Coverage gate of 90% on `core/` only, no repo-wide target.

---

## 086. External indicator verification, semi-automated

Status: Pinned

Decision. Indicator values are verified once against an external reference (StockCharts or TradingView) for five dates across two tickers, and the comparison is frozen as a test.

Workflow, so the manual portion is minimal:

```bash
cscan verify-indicators --ticker TSM --ticker NVDA --dates 2026-07-29,...
```

prints a table of computed `bb_upper`, `bb_mid`, `bb_lower`, `k_full`, `d_full` and writes `tests/golden/external_reference.csv` with an empty `external_*` column per row. The external values get filled in once by hand, roughly 30 minutes. A test then asserts agreement within 0.1%.

Rationale. The formulas in ADR 004 are standard, but ddof choice and the middle-band SMA-versus-EMA question are exactly where implementations silently diverge, and every downstream number inherits the error. Thirty minutes against a class of error that would stay invisible for months.

---

## 087. Random-walk null test is the primary statistical guard

Status: Pinned

Decision. The statistics layer is validated against synthetic data with known properties before any real result is trusted.

Null test. Feed a driftless geometric Brownian motion series for 50 synthetic tickers over 2,500 days. Every cell's edge must be statistically indistinguishable from zero, with the fraction of cells at `q < 0.05` not exceeding 5%.

Recovery test. Feed a series with known drift, and assert the computed parametric baseline matches the analytical value within 1 percentage point.

Rationale. If a random walk produces significant cells, the statistics layer has a bug and every real result is suspect. This is the highest-value test in the suite, because it validates the reasoning rather than the code, and no unit test can catch the failure it targets.

---

## 088. cell_id is derived; serving views pin split to validate

Status: Pinned

Decision. `events` carries no `cell_id` column. Cell identity is computed by an immutable SQL function `cell_key(signal_type, side, dd_bucket, strength, entry_kind, split, era, horizon, target)`, used by both the statistics job and every view. Serving views join `cell_stats` on component columns with `split_key = 'validate'`, `era IS NULL`, `horizon_days = 5`, and `target_pct = 0.03` pinned.

Rationale, first reason. `cell_stats` carries `horizon_days` and `target_pct`, which are report parameters rather than event properties and do not exist on `events`. One event therefore belongs to many cells, one per horizon-target pair. A single `cell_id` column would store one arbitrary member of a set, and any later change to bucket boundaries would require rewriting every event row.

Rationale, second reason, and the more serious one. A live event fired today carries `split_key = 'holdout'` by date assignment. A view joining `USING (cell_id)` or on `e.split_key` would surface holdout statistics in the screener every day, silently and indefinitely, destroying the guarantee in ADR 019 and ADR 033 that holdout is evaluated exactly once at the end. The failure would be invisible because the numbers would look entirely reasonable.

Enforcement. `split_key = 'validate'` is hardcoded in `v_screen` and in any future serving view that reports statistics. This is a firewall, not a default, and must not be parameterized.

Consequence for the statistics job. It must write a pooled row per cell with `era IS NULL` alongside the four per-era rows. `v_screen` reads the pooled row; the research page reads the per-era ones.

Provenance. Found by a Claude Code session during migration 004, which correctly identified that `v_screen` referenced a column `events` did not have, and proposed adding it. The proposal was rejected for the two reasons above.

---

## 089. MFE unclamped; look-ahead guarded by signature, not shift alone

Status: Pinned

Two corrections found by a Claude Code session completing `core/exits.py` and `core/signals.py`.

**MFE is not clamped at zero.** An earlier test draft asserted `mae <= 0 <= mfe`, contradicting DESIGN §5.6. A position gapping down at t+1 that never trades back above entry has a genuinely negative MFE, since every forward high sits below the entry price. Clamping would render DESIGN §5.6's "`capture_ratio` stored null when MFE <= 0" clause dead and inflate every capture ratio. The correct invariants are `mae <= mfe` and the load-bearing `mfe >= realized_return`.

**The shift test cannot enforce the t-1 rule.** A single Jaccard threshold at 0.5 fails on real bars, measuring near 0.59 for a one-bar shift. The cause is arithmetic rather than a bug: bands drift roughly 0.35% of price per day against a bar range of roughly 1.59%, so a bar touching yesterday's band usually touches the day-before's too. Row-shuffled indicators collapse Jaccard to 0.067 and the ladder decays cleanly (1 to 0.59, 2 to 0.37, 5 to 0.14, 20 to 0.06).

More importantly, the shift design is structurally incapable of the check it was written for. If `detect` wrongly read bar t's indicators, shifting forward one bar would make it read t-1, producing the same magnitude of change and a similar Jaccard. The test catches a detector that ignores indicators entirely; it cannot catch reading the wrong bar.

Resolution. The shift test becomes a four-bound ladder anchored to a shuffled control, plus a blind-detector guard proving the suite can fail. The **actual** t-1 guarantee is structural and is asserted directly: `detect(bar, ind, sp)` receives one indicator row as an argument and may read only `low`, `high`, `ts`, and `ticker` from the bar, verified by a tracking probe that records attribute access. Bar t's indicators are not in scope, so no path to them exists.

The probe is the load-bearing part. It fails immediately if a future refactor passes the full indicator frame for convenience, or if someone adds `bar.close` to a band comparison.

**CI consequence, corrected after measurement.** `max_examples` is per test, not per suite. With 9 property tests, a naive 10,000-example run measures 509 seconds, not the 105 originally estimated.

Resolution: `full` is scoped to the four exit invariants via a pytest marker, which is what TESTS §3.4 and the Phase 3 gate actually name. That lands near 226 seconds, inside the slow-tier budget. Everything else runs at `ci_fast`. `ci_fast` is 250 examples rather than 1,000, since 1,000 measures 56.9 seconds for the property suite alone and exceeds the fast tier before unit tests, ruff, and mypy run.

**Packaging.** `packages = ["capitalscan"]` under `[tool.setuptools]` lists only the top-level package, excluding `core`, `jobs`, `research`, `handlers`, and `mcp` from a built wheel. Editable installs mask this. Use `[tool.setuptools.packages.find] include = ["capitalscan*"]`. The related mypy ambiguity had the same root cause: `capitalscan/__init__.py` did not exist, so `packages = ["capitalscan"]` resolved against a namespace package.

---

## 090. Absence is None, never NaN; debounce keys on a tuple

Status: Pinned

Two related corrections found by a Claude Code session while testing determinism in `core/signals.py`.

**`SignalHit.touch_level` is `float | None`, not `float`.** A stochastic-only signal touches no band, and that absence is `None`. DESIGN §3.4 previously pinned `float`, which forced NaN as the sentinel.

NaN as a sentinel for absence breaks equality in a way that is silent and consequential. `nan != nan`, so two structurally identical hits compare unequal. Meanwhile frozen dataclasses derive `__hash__` from their fields and `hash(nan)` is stable in CPython, so those same two hits hash identically. A set therefore keeps both. Identity comparison masks it further: `a == a` returns True because tuple comparison short-circuits on identity, while `a == b` returns False for structurally identical objects.

This is also §3.11 in spirit. That rule forbids filling nulls; encoding absence as NaN is the same error wearing a float.

**Debounce keys on `(ticker, signal_date, bound)`, never on the `SignalHit` dataclass.** DESIGN §4.7 always specified the key as one event per ticker per bound per day. Deduping on the whole dataclass is an implementation temptation that would have produced silent duplicate events in the events job, and it would break again on any future float field. Explicit keying is immune to field additions.

Both fixes are required. Either alone leaves the other failure mode live: fixing the type without fixing the key leaves the debounce fragile to the next float field, and fixing the key without fixing the type leaves `hit in seen_set` broken anywhere else it is used.

**CI budget, corrected again.** The marked split saved only 50 seconds because the exit invariants are themselves the expensive part. `test_stop_exits_land_at_or_beyond_the_stop_level` alone measures 193 s, since `assume(r.reason is ExitReason.STOP)` discards roughly two of every three draws. The slow-tier budget is raised to **10 minutes** rather than targeting the generator: a hand-built stop-hitting generator would test the stops someone thought to construct rather than the ones the parameter space produces. If the tier becomes painful, the fix is additive — keep the unfiltered generator at a lower count and add a targeted one alongside — never substitutive.

The ADR 060 determinism sweep is unmarked and runs at `ci_fast`. It is not one of the four §3.4 invariants and 250 cases establish it.

---

## 091. Config resolution lives in jobs, not core

Status: Pinned. Corrects BUILD §0.5.

Decision. `core/config.py` contains frozen dataclasses only. Its sole import is `dataclasses`. No `open()`, no `os.getenv()`, no `Path.exists()`, no `dotenv.load_dotenv()`.

Resolution moves to `jobs/config.py`, which owns the precedence chain (CLI flag, environment variable, `config.toml`, dataclass default) and returns populated frozen dataclasses. `core/` receives config objects as arguments and never fetches them.

Rationale. BUILD §0.5 asked for a resolution function with environment and TOML precedence and placed it in `core/`, which directly contradicts invariant 1 and DESIGN §3.1. The conflict was in the spec, not the implementation. Purity in `core/` is what makes the backtest and the poller callable with identical code paths and testable without fixtures, and a config module reading the environment breaks that for the module every other module imports.

**Malformed config fails loudly.** `resolve_config` swallowed `json.JSONDecodeError` with a bare `pass`, so `CAPSCAN_INDICATORS='{bad json'` silently produced `bb_window = 20` while the operator believed an override had applied.

This is worse than an ordinary silent failure because of provenance. `config_hash` is computed from the resolved config and stamped on every event row, every `cell_stats` row, and every `RESULTS.md` entry. A silently-defaulted config produces a hash asserting "these were the parameters" when they were not, and the record is internally consistent, so nothing later can detect it. ADR 034's provenance guarantee depends on the hash describing what actually ran.

Three rules, all raising rather than defaulting:

1. Parse failure raises `ConfigError` naming the variable and the underlying error.
2. Unknown keys raise. `{"bb_windwo": 20}` parses as valid JSON and applies nothing; validate against dataclass fields.
3. Type coercion failure raises. `{"bb_window": "twenty"}` must not land a string in a field typed `int`.

Testing consequence. Resolver tests must pass an explicit `config_file` and clear `CAPSCAN_*` via `monkeypatch.delenv`. A resolver defaulting to ambient CWD and environment makes the suite depend on the machine it runs on. Demonstrated during the session 1-3 audit: running with `CAPSCAN_INDICATORS='{"bb_window": 99}'` set fails two tests. With no `config.toml` committed, CI was green by luck rather than by construction.

---

## 092. Exit thresholds are ExitParams fields, never literals

Status: Pinned

Decision. `ExitParams` gains two independent fields: `exit_stoch_threshold: float = 80.0` for the long exit and `exit_stoch_threshold_short: float = 20.0` for the short. The exit path reads them and never uses a bare literal or a derivation.

**No `100 - threshold` coupling.** Measured on a 4x4 long/short grid, the derivation reaches 4 of 16 combinations, the diagonal only. `(long 70, short 20)` is unreachable — the coupling forces short to 30. That assumes exactly the symmetry ADR 016 rejects: drift runs against the short, band walking hurts it, and loss geometry differs. Shorts are computed but not surfaced in v1 (ADR 058), and their statistics feed the Phase 4 long-vs-short asymmetry analysis, so a coupled threshold would bias that comparison before it is ever read.

Rationale. `exits.py` hardcoded `80.0` and `20.0` for the stochastic exit. `SignalParams.stoch_overbought` is a sweepable parameter, so sweeping it would move the entry threshold while the exit stayed at the literal. Entry and exit would then disagree about what "overbought" means inside a single backtest, and every resulting number would look reasonable. This is invariant 9 and the silent-bias class TESTS §1 allocates coverage to.

Why a new `ExitParams` field rather than threading `SignalParams` into `resolve_exit`. The exit threshold is exit policy; the entry threshold is signal detection. They are conceptually independent even though they default to the same value, and coupling them would make an exit-rule sweep require a signal-config change. The `resolve_exit` signature pinned in DESIGN §3.7 also stays intact.

Enforcement. A source assertion that no bare numeric literal appears in the exit threshold comparison, plus boundary tests on each side of the configured value.

**What that assertion actually covers, measured 2026-08-09.** It is
`test_exits.py::test_exits_module_contains_no_bare_stochastic_literal`, and
the sentence above overstates it in three ways worth knowing before trusting
it:

1. **One module.** It calls `inspect.getsource(exits)`, so its universe is
   `core/exits.py` and nothing else. No other Python module, no SQL.
2. **Two spellings.** The body is `assert "80.0" not in body and "20.0" not
   in body`. A bare `80`, `80.00`, or `int(80)` passes untouched.
3. **No SQL at all**, which is how ADR 095's `v_positions` defect survived
   in `db/schema.sql` while this ADR read as solved.

The third is the one that already cost something, and the first two are why
ADR 095's proposed remedy is insufficient as written. That ADR says to
"extend ADR 092's source assertion to scan checked-in SQL." Widening the
file list is not enough: `db/schema.sql:1005` spells the threshold
`(s.k_full >= (80)::numeric)` and line 1008 spells the timeout `>= 5`.
Neither string is `"80.0"` or `"20.0"`, so the existing matcher finds
nothing even pointed directly at the file. **The matcher needs replacing,
not just re-aiming** — a numeric-literal pattern next to a comparison
operator on a threshold-bearing column, not a substring search for two
specific float spellings.

This is recorded here rather than only in ADR 095 because this ADR is the
one whose Enforcement line a reader consults to decide whether the rule is
guarded. It is guarded in one file, against two spellings.

Found during the session 1-3 audit. The audit also verified independently that every DESIGN §3.5 formula matches a from-scratch reimplementation, that `ddof=0` genuinely differs from `ddof=1` so the population-std choice is real rather than incidental, that `realized_vol` provably reads `adj_close` (the §2.2 exception) by giving `adj_close` an independent path from `close` and confirming the output followed it, and that all 19 output columns declare warmups at or above their actual first-valid index with `max_warmup() = 272` matching §2.7.

---

## 093. Terminal quantiles expand to five horizons

Status: Provisional. Condition answered by 113 (2026-08-17); head count reduced by 113 from ~56 to 20, and the reachability heads this ADR's amendment left open are retired there. Authorizes a Phase 6 rewrite of DESIGN §7.4

Decision. Terminal-return prediction moves from one horizon to five. Where DESIGN §7.4 currently pins a single terminal-quantile head, `Q̂_τ(R_5)` for τ ∈ {0.05, 0.25, 0.50, 0.75, 0.95}, Phase 6 instead fits that quantile fan independently at each of `h ∈ {1, 2, 3, 5, 10}` trading days:

$$\hat{Q}_\tau(R_h), \quad \tau \in \{0.05, 0.25, 0.50, 0.75, 0.95\}, \quad h \in \{1, 2, 3, 5, 10\}$$

Twenty-five terminal-quantile outputs in place of five. Reachability (4 heads) and adverse excursion (2 heads) are unchanged, so the eleven-head count in ADR 064 becomes roughly thirty-one.

Rationale. `touched_Xpct` answers whether a move happens inside the window, not when. A signal whose favorable excursion typically peaks on day 2 and one that typically peaks on day 9 both read as "touched" under a single 5-day reachability flag, and the current single-horizon terminal quantile carries no timing information either — `Q̂_τ(R_5)` is silent on the path between t and t+5. The two signals call for different holding behavior and look identical to every head in the current design. Fitting the quantile fan at each of the five horizons already carried by `events.fwd_ret_1d/2d/3d/5d/10d` (populated by session 9) makes peak timing a first-class model output instead of information the label set discards.

This is not a departure from §7.4's existing position, it is the same argument carried one step further. §7.4 already states the model describes the underlying path and exit policy sits as a separate layer on top, specifically to avoid coupling the model to a config that changes on every stop or target sweep. A per-horizon quantile fan is a more complete description of that same path, not a different kind of target. The horizon set is not a new invented number either: it is exactly the five horizons `events` already carries, so this decision asks the model to predict a distribution at each horizon that already exists as a point value, rather than introducing horizons the pipeline has never computed.

Why now, not at Phase 6. Session 10 builds the forward path store (`docs/sessions/session10.md`). A path table sized to the exit window (`ExitParams.max_hold_days`, 5 days) would make any label past day 5 permanently underivable, including day 10 terminal quantiles. The path table has to be built to the full ten-trading-day window before that decision is foreclosed by schema, even though the model that consumes it is several sessions away. Session 10 already fixes its window at ten trading days for this reason; this ADR is the record of why that window has to reach that far, not a decision Session 10 needed to make on its own.

Cost. Roughly triple the terminal-quantile heads, in line with training time (5 minutes for eleven heads per ADR 064 scales toward, not exactly with, head count, since heads share the walk-forward CV loop and feature construction). More calibration work: DESIGN §7.6 checks quantile-head coverage per τ, and ADR 067's four-check promotion gate evaluates coverage within 5 points of nominal for every τ, so twenty-five coverage checks replace five. Quantile crossing within a horizon is already fixed post-fit by sorting (§7.4); five horizons adds a second, previously nonexistent question of monotonicity *across* horizons for a fixed τ — whether $\hat{Q}_\tau(R_1) \le \hat{Q}_\tau(R_{10})$ should hold in expectation and what to do when a fit violates it. Phase 6 resolves that when it writes the rewritten §7.4, not here.

What this does not change. Reachability and adverse-excursion head definitions are untouched, still `touched_Xpct` and `touched_-Ypct` over the existing horizon and threshold sets. Exit policy remains a separate layer on top of timeout return, per §7.4's existing rule. Nothing about signal detection, entry, or exit resolution moves. `DESIGN §7.4` itself is not rewritten by this ADR — that table is a Phase 6 implementation spec, and pinning its exact head list now would front-run Phase 4's statistics, which ADR 033's kill criteria could still retire the two-indicator hypothesis before Phase 6 opens. This ADR authorizes the rewrite when Phase 6 begins; it does not perform it.

Status rationale. Provisional rather than Pinned: this constrains a schema decision Session 10 makes now (the path table's window), but the model surface itself is not built until Phase 6, and ADR 033's kill criteria sit between here and there. If Phase 4 finds no cell survives FDR correction, there may be no model to expand.

### Amendment, 2026-08-09: the peak-within-horizon target family

**Decision.** Phase 6 fits a second quantile fan, over the running maximum of the entry-anchored return, at the same five horizons this ADR already names. For an event with entry-anchored return $R_t$:

$$M_h = \max_{1 \le t \le h} R_t, \qquad h \in \{1, 2, 3, 5, 10\}$$

$$\hat{Q}_\tau(M_h), \quad \tau \in \{0.05, 0.25, 0.50, 0.75, 0.95\}$$

Twenty-five peak heads alongside the twenty-five terminal heads above. With reachability (4) and adverse excursion (2), the surface reaches roughly **fifty-six heads**, against the ~31 this ADR previously implied and the 11 in ADR 064.

**Why it was missing.** This ADR was written to force Session 10's path window to eleven trading days, and it argued that case entirely in terms of *terminal* return, because a ten-day window would have made `fwd_ret_10d` underivable for `NEXT_OPEN` entries. Session 10 then built `path` with a per-day `favorable` extreme, which makes the peak process derivable at full resolution — and nobody wrote that down. The gap is documentary, not technical: the data has been complete since Session 10 shipped. Recorded now (user's decision, 2026-08-09) rather than at Phase 6, because an undocumented target family is one a Phase 6 planner builds to this ADR's head list and silently omits.

**Why quantiles, not a point estimate.** Same reason this ADR gives for terminal return. "The median peak inside three days is 2.1%, the 75th percentile 3.8%" sizes a limit order. A mean peak does not, and a peak distribution is skewed enough that the mean is not near the median.

**Why this is not `mfe`.** `events.mfe` is bounded by `exit_idx` and therefore by `ExitParams.max_hold_days`, so it cannot see day 10, and it moves whenever a sweep changes the stop or target. $M_h$ is a property of the price path with no exit policy in it. Training on `mfe` would couple the model to config and force a retrain on every exit sweep, which is exactly the coupling ADR 064 rejects for terminal targets. The same rule applies here and is easy to violate by accident, since `mfe` is the column that already exists.

**Three structural properties, free constraints for the fit.**

1. $M_h \ge R_h$ for every $h$. The peak inside a window is at least its terminal value.
2. $M_h$ is non-decreasing in $h$. A longer window cannot lower a maximum.
3. $Q_\tau(M_h) - Q_\tau(R_h)$ is giveback at the distribution level — the quantity `events.giveback` would have carried before ADR 094 dropped it as unserved.

Property 2 is the cross-horizon monotonicity question this ADR's main body defers to Phase 6 for the terminal fan. For the peak fan it is not a modeling judgment but an arithmetic fact, so a fit violating it is a bug rather than a tolerance.

**Open decision this creates, to be made deliberately.** The four reachability heads become redundant. $P(\max_t R_t \ge X)$ is the survival function of $M_5$, so the peak fan expresses the same distribution at fixed quantiles rather than fixed thresholds. Phase 6 must either retire those heads or keep them explicitly as a calibrated, human-readable slice of the peak distribution. Keeping both without deciding means training six heads against one distribution and reporting them as independent evidence.

**Materialized, corrected same day (2026-08-09, user's decision).** An earlier draft of this amendment argued $M_h$ should stay derived because it is a *target* rather than a *feature*, and that materializing it would add a cache-coherency obligation. Both halves were wrong, and the counter-argument is the one this repo already answers by example.

`touched_Xpct` is materialized and derives from the same `path.favorable` column. If "targets stay derived" were the operative rule, that column would not exist. And the coherency obligation is not new: `mfe`, `touched_Xpct`, `day_touched_Xpct`, and `fwd_ret_*d` already carry it, and ADR 094 already built the fix by putting `run_backtest` in the weekly chain. Five more columns ride that same refresh.

ADR 094 also provides for this directly, in the clause the earlier draft read past: "any future label family that needs efficiency can add a materialized column in a separate migration." Materializing is the sanctioned path, gated on a migration rather than forbidden.

The deciding reason is Phase 4, not Phase 6. DESIGN §6.1 pins the statistics job as reading `events`; joining `path` (57M rows) inside it is far heavier than reading a column. Materializing now keeps open the option for Phase 4 to report peak statistics per cell, and specifically to answer this amendment's own reachability-redundancy question — whether `touched_Xpct` carries information $M_5$ does not — which is answerable in Phase 4 only if the column exists. Adding it later means a migration plus a re-run mid-phase.

`events` gains `peak_ret_1d`, `peak_ret_2d`, `peak_ret_3d`, `peak_ret_5d`, `peak_ret_10d`, `numeric(12,6)` nullable, matching `path.favorable`'s precision and the nullability of every other per-event label column. `path` is unchanged and remains the source of truth; these are a cache of it, refreshed on the same schedule as the rest.

One trap to avoid, learned from `699cb410d219_events_giveback.py`: that migration added `events.giveback` and no population path ever wrote it, so the column has sat NULL on every row since. The migration and the write path ship together here.

**Canonical derivation.** One implementation, per invariant 2. `research/path_labels.py` owns it; nothing recomputes `max(favorable)` inline.

```sql
SELECT p.event_id,
       max(p.favorable) FILTER (WHERE p.day_offset <= e.entry_offset + 1)  AS peak_1d,
       max(p.favorable) FILTER (WHERE p.day_offset <= e.entry_offset + 2)  AS peak_2d,
       max(p.favorable) FILTER (WHERE p.day_offset <= e.entry_offset + 3)  AS peak_3d,
       max(p.favorable) FILTER (WHERE p.day_offset <= e.entry_offset + 5)  AS peak_5d,
       max(p.favorable) FILTER (WHERE p.day_offset <= e.entry_offset + 10) AS peak_10d
FROM path p JOIN events e ON e.id = p.event_id
GROUP BY p.event_id;
```

`entry_offset` is 1 for `NEXT_OPEN` and 0 otherwise, the same convention `derive_labels_from_path` uses. Measured on 20,000 filled `touch` entries under `1835688bf7d760ba` (2026-08-09), mean $M_h$ runs 1.14% / 1.69% / 2.10% / 2.75% / 3.97% across the five horizons, monotone as property 2 requires.

**Status.** Provisional, inheriting this ADR's own rationale. ADR 033's kill criteria still sit between here and Phase 6.

---

## 094. Path table is source of truth; labels are derived views

Status: Pinned (Session 10, task 10.3)

Decision. The `path` table stores the atomic forward price data for every event — per-day favorable extreme, adverse extreme, and terminal close — over a fixed eleven-trading-day window. All event-table label columns (MFE, MAE, time-to-MFE, touched_Xpct, day_touched_Xpct, fwd_ret_Xd, capture_ratio, giveback, etc.) are derived from the path rows, not independently computed and cached. Labels are recomputed on demand as queries against the path table, except for a small materialized cache on the event table for hot serving columns.

Rationale. Session 9 computed labels once at backtest time and stored them on the event table. That coupling meant adding a new label family required a code change and a full re-derivation from price history — a high friction loop that discouraged exploration and prevented labels from tracking config changes (new thresholds, new horizons) without re-running the entire backtest. The path table decouples label definition from the event computation: price windows are fixed once at ingestion (DESIGN §7.4), and label families are config-parametrized queries on that immutable path data.

Two windows, different meanings. The path table's window is eleven trading days: `max(StatsParams.fwd_ret_horizons)` (10) plus the largest entry-to-signal offset across `EntryKind` (1, for `NEXT_OPEN`). Corrected 2026-08-05 — this ADR and session10.md §0 both originally said ten, and ten is wrong. `path.day_offset` counts from `signal_date` while every label is entry-anchored, so a `NEXT_OPEN` event's `fwd_ret_10d` sits at `day_offset=11`. A ten-day window would leave that offset permanently absent and every `NEXT_OPEN` event's 10-day horizon structurally NaN. `research.path_backfill.window_days_for_config` derives the number; nothing hardcodes it. This is a measurement span independent of exit policy — if `ExitParams.max_hold_days` changes from 5 to 3, the path data remains valid because the path table measures what happened, not what any particular exit rule chose to capture. Materialized labels like MFE/MAE cover only the first five days (the exit window), but the underlying path data persists for any future label that needs it.

Enforcement. The path table has a foreign key constraint to events with ON DELETE CASCADE, ensuring consistency. Reconciliation tests (DESIGN §5.10, expanded in TESTS §5.a) verify that labels derived from the path table match labels Session 9 produced directly from price history, with tolerance only for numeric rounding as specified in ADR 089 (MFE computation) and ADR 090 (capture_ratio near-zero handling). Any mismatch is investigated before proceeding, not adjusted away.

Cost. Materialized redundancy: the event table carries precomputed labels for serving and Phase 4 statistics, duplicating what the path table can supply. This is deliberate. The labels are the *precompute*, and the path table is the *source of truth*. Phase 4 statistics read the materialized columns for performance; any future label family that needs efficiency can add a materialized column in a separate migration. The redundancy is not removed until Phase 4 has executed against the new layer and confirmed identical results.

Label families in scope today. Session 9 labels (MFE, MAE, time-to-MFE, reachability across all configured thresholds and the five existing horizons, capture_ratio, giveback). Session 10 adds first-touch-day flags for each threshold and horizon combination. Terminal-return distributions across horizons (ADR 093's multi-horizon quantile model) are derived from the path table but materialized as new columns only once Phase 6 determines the exact surface — until then, the five existing horizons (fwd_ret_1d through fwd_ret_10d) are the only terminal-return columns, and any new horizon would be added as a config parameter that feeds Phase 6's retraining.

What this changes from Session 9. Session 9 computed and stored all labels at event creation. Session 10 separates concerns: the `path` table is written at event creation (Tasks 10.2, 10.6) and labels are recomputed from it whenever the label definition changes (Task 10.3).

Path rows are append-mostly, not immutable (corrected 2026-08-05). A day's row, once its bar is final, does not change in practice, but `run_path_capture` writes through `ON CONFLICT (event_id, day_offset) DO UPDATE` and a re-ingested bar therefore rewrites the affected day. Two consequences worth stating rather than discovering: restart safety comes from that upsert rather than from immutability, and a stored Session 9 label frozen before its window closed will disagree with the grown path — which is why reconciliation excludes still-accumulating and recently-signalled events instead of treating the disagreement as a defect (`research/path_reconcile.py`, `RECENT_BARS_REVISION_DAYS`). The event table's label columns stay in place through Session 10 to support reconciliation and Phase 4 execution. Cleanup (dropping the old columns) happens only after Phase 4 has run once against the new layer and published its results (deferred to post-Phase 4).

Materialized labels need a refresh job, not just an exclusion filter (added
2026-08-06). The paragraph above states that a label frozen before its window
closed will disagree with the grown path, and points at reconciliation's
exclusion filters. Those filters make the *gate* pass; they do not make the
*label* correct. `research/enrich.py` is reachable only through
`run_backtest`, and `run_backtest` was wired into no schedule, so a frozen
label stayed frozen forever. Measured 2026-08-06: event 2775021 (CAT,
signal_date 2026-07-29) carried `touched_5pct = false` and `mfe = 0.042601`
against a `path` whose `favorable` had since reached 0.153993. Worse, the
exclusion is time-bounded — `_drop_recent_events` filters on a 45-day
`signal_date` window measured from `date.today()`, so a stale event ages out
of the exclusion while staying stale, and `cscan path reconcile` begins
failing with no code change behind it. The refresh is therefore scheduled:
`run_backtest` runs in the weekly chain (`jobs/cli.py::weekly`), matching
DESIGN §9.4's schedule table, which listed it all along. Phase 4 additionally
filters on `fwd_window_days >= entry_offset + max_hold_days` so an
unrefreshed event cannot enter a statistic regardless of scheduling.

One limit, found while wiring this and worth stating so nobody plans around a
refresh that cannot happen. A backtest re-run refreshes labels only for the
config it runs under, and the default config moved on 2026-08-05
(`min_mcap_usd` 100e9 → 30e9, plus the new `SignalParams.stoch_source` field),
taking the default hash from `3e598c59e7d71eae` to `1835688bf7d760ba`. The old
hash is unreachable: reverting `min_mcap_usd` yields `a6c54c878368cd29`,
because `stoch_source`'s presence changes the hashed dataclass shape and the
field cannot be un-added. The Phase 3 run of record therefore keeps its labels
as they stand, permanently. That is acceptable — it is published evidence
rather than a live serving surface — but it means the refresh guarantee here
applies to configs the pipeline still runs, not retroactively to every
`config_hash` in `events`.

Provenance on `path` (added 2026-08-06). `path` shipped with `event_id`,
`day_offset`, `favorable`, `adverse`, `terminal` and nothing else, which
violates ADR 034. Every other generated table carries `run_id`
(`events`, `indicators`, `bars`, `cell_stats`, `benchmarks`); this was an
omission in Task 10.1's minimum shape, not a decision. It already cost real
time: reconciliation findings 3 and 7 both needed to know which `bars`
snapshot a path row was computed against, could not read it from `path`,
and were resolved by cross-referencing `bars.run_id` and hardcoding a ticker
list plus a specific `run_id` into `path_reconcile.py` as evidence. Because
the capture upserts, a row's origin was otherwise unrecoverable. `path` now
carries `run_id text` and `computed_at timestamptz`, both rewritten by the
upsert so they describe the write that produced the row's current values.

`events.giveback` is dropped, not populated (decided 2026-08-06). The column
exists and is NULL on all 5.57M rows. It stays derivable —
`research/path_labels.py::derive_labels_from_path` computes it, and
`test_path_labels.py` verifies that computation against in-memory frames —
but nothing serves it hot, so materializing it would contradict this ADR's
own "materialize only what serving needs" rule. The post-Phase-4 cleanup
migration drops the column alongside the other Session 9 label columns.
Reversible until that migration runs: if Phase 4 finds it wants giveback in a
cell statistic, populate it instead and amend this paragraph.

---

## 095. Exit thresholds in SQL are a second exit implementation

Status: Provisional. Authorizes a Phase 5 rebuild of `v_positions`

Decision. ADR 092 is not fully enforced. Its enforcement is a source assertion
scoped to the Python exit comparison in `core/exits.py`, and it never inspected
SQL. `v_positions` carries a second exit implementation with the thresholds
baked in as literals:

```sql
(s.k_full >= (80)::numeric)          AS exit_signal_stoch,
((CURRENT_DATE - p.entry_date) >= 5) AS exit_signal_timeout
```

Those are `ExitParams.exit_stoch_threshold` (80.0) and
`ExitParams.max_hold_days` (5), written as constants. The view is corrected in
Phase 5, when the serving layer is built. It is **not** rebuilt now: Phase 4 is
statistics and does not read `v_positions`, and rebuilding a serving view
ahead of the session that owns it invites a second rewrite. This ADR exists
because ADR 092 currently reads as though the problem is solved, and the
reasoning is cheaper to write down now than to rediscover.

Why it matters. Sweep `exit_stoch_threshold` to 70 and the backtest moves while
the position page still reports exits at 80. Entry and exit surfaces then
disagree about what "overbought" means, and every number on both sides looks
reasonable. That is exactly the silent-bias class ADR 092 and invariant 9
exist to prevent — ADR 092 removed one instance of it and left another
standing in a different language.

Two further defects in the same expression, found 2026-08-06.

`exit_signal_stoch` ignores `p.side`. `positions` carries a `side` column and
the view applies `k_full >= 80` to every row. A short position's stochastic
exit is `k_full <= exit_stoch_threshold_short` (20.0), the field ADR 092
introduced specifically so the two sides stay independent. As written, an open
short reads its exit signal off the long threshold and is wrong in the
direction that suppresses the exit. Shorts are computed but not surfaced in v1
(ADR 058), so nothing reads this today; it is a latent defect that activates
the moment shorts are surfaced.

`exit_signal_mid_band` is exposed unconditionally, though
`ExitParams.exit_on_mid_band` defaults to `False` per ADR 046. The view
publishes a signal the policy has switched off, with no indication that it is
inactive.

Fix options for Phase 5, neither chosen here. Pass the thresholds in through a
settings table the view joins, which keeps the view a plain view but adds a
row-existence dependency to every read. Or generate the view DDL from
`ExitParams` inside the migration, which keeps the numbers single-sourced at
the cost of making the DDL a build artifact rather than a checked-in file. The
second is the better fit for this codebase's "one implementation" rule; the
first is easier to sweep without a migration. Phase 5 decides with the
serving-layer requirements in hand.

Enforcement, once fixed. Extend ADR 092's source assertion to scan checked-in
SQL (`db/schema.sql`, `db/migrations/`) for numeric literals in exit
comparisons, not just Python. The assertion's blind spot is the reason this
survived.

**The assertion extension is not deferred to Phase 5, and this ADR reads as
though it is (clarified 2026-08-09).** Two separable pieces got bundled into
one deferral above:

- **Rebuilding `v_positions`** genuinely waits for Phase 5. Phase 4 does not
  read the view, and rebuilding a serving surface ahead of the session that
  owns it invites a second rewrite. That reasoning holds.
- **Extending the assertion** waits on nothing. It is a test change, it
  guards every future instance of this defect class rather than the one
  instance found here, and leaving it until Phase 5 means the next SQL exit
  literal lands with the same silence. Nothing about Phase 4's scope
  prevents writing it.

**And the extension as described here would not work.** Measured
2026-08-09: the existing assertion is a substring search for `"80.0"` and
`"20.0"` inside `inspect.getsource(core.exits)`. The literals in this very
view are spelled `(80)::numeric` (`db/schema.sql:1005`) and `>= 5` (line
1008). Pointing that matcher at SQL files finds nothing, because neither
string appears. The fix is a different matcher — a numeric literal adjacent
to a comparison on a threshold-bearing column — not a wider file list. See
ADR 092's Enforcement section for the full accounting of what the current
assertion covers.

---

## 096. `cell_stats` is keyed by config, not by cell alone

Status: Pinned

Decision. `cell_stats`' primary key becomes `(cell_id, config_hash)`, and
`cell_key()` — Phase 4's key derivation, unwritten as of this ADR — takes
`config_hash` as an input alongside signal type, side, drawdown bucket,
strength, entry kind, split, era, horizon, and target. This amends the
`cell_id text PRIMARY KEY` line in DESIGN §6.9.

Rationale. The single-key design assumed one current statistics snapshot
serving the frontend, and `/api/stats` caching "until `cell_stats.run_id`
changes" reads naturally under that assumption. The assumption stopped holding
when Session 9's sweep wrote 18 distinct `config_hash` values into `events`.
Under the old key, each Phase 4 run overwrites the previous one, so comparing
18 exit configs statistically means running Phase 4 eighteen times and
exporting between runs — a manual, error-prone loop whose intermediate state
lives in files rather than the database. Comparing configs is the entire point
of having swept them.

Cost. `/api/stats` must now pick a `config_hash` rather than reading whatever
is present. It selects the run's config by default, so the frontend behavior
is unchanged; the parameter exists for the research page. Row count multiplies
by the number of configs held, which at 18 configs is still small against the
cell grid.

Why now. `cell_stats` is empty (verified 2026-08-06: 0 rows) and `cell_key()`
does not exist yet, so this costs one migration and nothing else. Retrofitting
after Phase 4 runs would cost the same migration plus a full Phase 4 re-run.

Not changed. `cell_id` stays derived from its component columns and is still
never stored on `events` (invariant 5b, ADR 088). Serving views still hardcode
`split_key = 'validate'`. `config_hash` joining the key does not make it a
component of `cell_id` itself — the two are separate columns in a composite
key, so an existing `cell_id` string means the same thing it always did.

---

## 097. Backtest reads events only within a rolling 2-year window

Status: **Superseded by ADR 019 and ADR 009, which it cannot coexist with. Implemented 2026-08-08, reverted 2026-08-09, never in effect for a completed backtest.**

**Why it was reverted, stated first because the rest of this entry describes something that does not exist.** A 756-day window measured from 2026-08-09 floors at **2024-07-14**. Every split boundary in `SplitParams` sits behind that floor: `train_end` is 2021-12-31 and `validate_end` is 2023-12-31, so the window contains holdout dates and nothing else. Measured on the 299 rows the nightly job wrote under the short-lived hash: **100% `split_key = 'holdout'`, zero train, zero validate.**

Four things break at once, none of them recoverable by tuning the number:

- **Phase 4 cannot run.** Its headline deliverable is the cell grid with BH correction *on the validation split* (Phase gates, below). There is no validation split.
- **`v_screen` returns nothing.** ADR 088 hardcodes `split_key = 'validate'` in every serving view as a firewall, explicitly not parameterizable.
- **ADR 009's discipline collapses.** "Sweep on train, select on validate, report on holdout once" requires all three to be non-empty.
- **The holdout rule inverts.** CLAUDE.md pins holdout as evaluated exactly once at the end. A config producing only holdout events makes every routine run an evaluation of it.

Any window short enough to satisfy this ADR's intent is shorter than the distance from today back to `validate_end`, so no value of `max_lookback_days` fixes this. Only moving the split boundaries would, and that trade is rejected below.

**The concern behind it is legitimate and already has a mechanism.** `StatsParams.era_bounds` is `("2014-12-31", "2019-12-31", "2023-12-31")` and Phase 4's deliverables include an era breakdown. That answers "does the edge hold in the recent regime?" against the full sample, instead of answering it against a sample too small and too recent to carry a train/validate split. Recency is a reporting dimension here, not an ingestion filter.

**Precedent that should have been read first.** ADR 002, superseded, argued: "Two years covers 2024 to 2026 only, a period where dip-buying worked. Testing a dip-buying rule on a window selected for dip-buying success produces a result with no forward validity." It was superseded by ADRs 035 and 040 in the direction of *more* history, not less. This ADR reopened a settled question without engaging the reasoning that settled it. CLAUDE.md's instruction to stop and ask when a task appears to contradict an ADR applied here and was not followed.

**What was rejected, and why.** Re-cutting `SplitParams` inside the two-year window (train 2024-07 to 2025-06, validate 2025-07 to 2026-01, holdout 2026-02 onward) would preserve the window at roughly eight months per split. ADR 001 sized the training universe wide specifically because effective sample after clustering is the binding constraint on detecting a 5-15 point effect. Trading 373k train and 76k validate events for something near 17k and 10k signals moves in the wrong direction on the one axis that decides whether anything is measurable.

**Residue.** 299 events under `4630b12a84ff52de` remain in `events` from the one nightly run that fired while the field existed. That hash is unreachable now and the rows serve nothing.

---

The original entry follows, unchanged except for this header, per this file's no-deletion rule.

Decision. `SplitParams.max_lookback_days` is set to 756 days (approximately 2 years). The backtest reads indicators and detects events only within this window from today's date, regardless of the `event_start` date in config.

Rationale. Market regimes shift substantially over longer horizons. Growth-to-value rotations, sector leadership changes, and macroeconomic regime changes render 5+ year-old data less relevant for predicting current-market behavior. Testing a dip-buying signal on a 15-year backfill that includes 2024's crash and 2020's pandemic recovery applies the signal across regimes it was never designed for, inflating historical Sharpe ratios without improving forward validity.

A rolling window keeps the backtest trained on recent market conditions. At the `max_lookback_days` boundary, old events age out without cluttering the code with explicit windowing logic. The 756-day default covers roughly 2 years of trading days, sufficient to capture seasonal patterns and one full market cycle while excluding regime shifts older than the last 3-4 market years.

Implementation. `_backtest_one_ticker` resolves one `effective_start = max(event_start, as_of - max_lookback_days)` and applies it to all three of its reads: daily bars, indicators, and hourly bars. The floor is safe because every bar access downstream sits at or forward of the entry — `resolve_exit_for_entry` slices `bars.iloc[entry_idx + 1:]`, `forward_returns` shifts negative, `_first_hourly_touch` is scoped to the entry date. No consumer reads history earlier than the window, so the event set is identical to an unfloored read.

That identity is load-bearing rather than incidental. `max_lookback_days` is a hashed field, so `config_hash` cannot distinguish a floored run from an unfloored one. Had the event sets differed, two outputs would sit under one provenance key, which is the failure ADR 060 exists to prevent.

**`as_of` is data-derived, never `date.today()`.** The first implementation of this ADR (2026-08-08, same day) used the wall clock, which breaks ADR 060 outright: the same config against the same database produces a different event set tomorrow, stamped with an unchanged `config_hash`. `research/backtest.py::_last_bar_date` resolves the anchor from `max(bars.ts)` for the ticker, the same bound `apply_eligibility` already uses, read one query earlier because the floor now bounds the bar read itself. An explicit `today=` passed by the caller still overrides it uniformly. This is recorded rather than quietly fixed because the module's own docstrings already forbade a clock read in two places and the mistake was made anyway.

**The harness is deliberately exempt.** `jobs/cli.py::_load_bars_by_ticker` is a separate read, floored at `ingest_start`, feeding the Phase 3 gate (DESIGN §5.10). It stays on full history. The gate validates the engine's structural properties, and `_check_no_lookahead`'s Jaccard bounds (ADR 089: 1 to 0.59, 2 to 0.37, 5 to 0.14, 20 to 0.06) were measured against full history. A 20-bar shift over a two-year window is a materially different test, so moving that floor requires re-measuring those bounds first. Not done here.

Cost, measured rather than estimated. Indicator rows drop from 2,510,112 to 314,231 and daily bars from 2,909,180 to 314,545. Hourly is unchanged at 2,094,898, since the archive starts 2024 (ADR 037) and already sits entirely inside two years.

The runtime baseline stands at CLAUDE.md's **2h48m** for `cscan backtest`: a 20-38 min write phase (what `runs` records) plus the ~2h28m single-threaded harness, which runs outside `run_job`'s timed block and is recorded nowhere. An earlier draft of this paragraph claimed ~36 min, having read a `runs` duration as a whole-job timing; that was wrong. `cscan weekly` skips the harness by design and genuinely is ~36 min, which is the run that misled the reading.

Since the harness is exempt from this ADR's floor, the saving lands only in the write phase, and no post-ADR-097 run exists yet to measure it.

**The scoping is the reason for this ADR, not the speedup.** A backtest scoped to two years reading fifteen years of bars is incoherent on its own terms. The harness exemption above rests on the Jaccard bounds needing re-measurement, which holds regardless of what the timing turns out to be.

Cost, provenance. This moves the default `config_hash` from `1835688bf7d760ba` to `4630b12a84ff52de`, the third move (see `test_default_config_hash_is_pinned`). The `capitalscan.default_config_hash` GUC, which `v_events` and `compute.scan()` both read, must be re-pinned by hand — no migration records it. Until it is, the serving surface keeps returning the 622,053 rows under the old hash, stale rather than empty.

Note the asymmetry this exposes. `max_lookback_days` is read only by `research/backtest.py`, so `run_events` and the poller write rows byte-identical to their old ones under the new hash. Only the stamp differs. The hash still has to move, because it covers the whole `Config` and cannot express "this field matters to one job and not another." Re-stamping 622k rows with no analytical change behind it is the price ADR 060 charges to keep one hash meaning exactly one config.

What this does not change. The research store continues ingesting from 2009 and computing indicators back to 2010, so the 200-day SMA and 252-day drawdown windows are unaffected. Indicators are precomputed and stored by a separate job with full history behind them (`max_warmup() = 272`, ADR 092); reading a two-year slice reads finished values, never a recomputation from truncated input. The train/validate/holdout splits by date (ADR 019) remain fixed calendar dates.

---

## 098. Effective sample size: rho-bar definition, computation, and storage

**Status.** Pinned, 2026-08-10. **Its `n_eff` formula no longer feeds
`cell_stats` (ADR 209, 2026-11-18)**; `rho_era` is still measured and kept
as a diagnostic.

**Context.**

DESIGN §6.3 defines the effective sample size correction as

```
n_eff = n / (1 + (k_bar - 1) * rho_bar)
```

and specifies `k_bar` as the mean `cofire_count` across a cell's events, which `events.cofire_count` already stores. It specifies `rho_bar` only as "the mean pairwise correlation of 5-day returns among co-firing tickers, computed once per era and stored as a per-era constant."

Three things were left open, and every confidence interval and every Benjamini-Hochberg q-value in Phase 4 depends on all three. A `rho_bar` set too low understates clustering, narrows every interval, and turns noise into apparent significance. Set too high, it suppresses cells carrying real information.

The correction exists because a signal firing on twelve names the same day does not deliver twelve independent observations. If the market fell that day, it delivers something closer to one. DESIGN §6.3's power table assumes `n_eff`, not `n`: detecting a 3-point edge at 80% power needs roughly 2,100 events, and a wrong `rho_bar` moves that number by a multiple, not a margin.

**Decision.**

Four parts.

**1. Overlapping 5-day windows.** Measure the 5-day return starting on every trading day, yielding roughly 250 observations per ticker-year, rather than every fifth day yielding roughly 50.

Overlapping windows share days between adjacent observations, which inflates the measured correlation above the true independent-sample correlation. That bias is accepted deliberately, because it runs in the conservative direction: a higher `rho_bar` produces a smaller `n_eff`, a wider interval, and a higher bar for significance. Fifty non-overlapping observations per ticker-year is a thin base for a correlation estimate, and the noise in that estimate is not sign-controlled the way the overlap bias is. Between a bias whose direction is known and safe and a variance whose direction is not, take the bias.

**2. Weighted by co-fire frequency.** `rho_bar` is the mean over ticker pairs, weighted by the number of days the pair fired together, not an unweighted mean over every pair appearing together at least once.

The correction is a statement about the clustering actually present in the event population. A pair co-firing 200 times contributes 200 times as much clustering to the sample as a pair co-firing once, and an unweighted mean gives them equal say. The unweighted version also lets thin, noisy pair estimates dominate: two co-firings produce a correlation estimate with almost no information in it, and there are far more such pairs than dense ones.

Pairs never co-firing are excluded entirely. Their correlation says nothing about the dependence structure of the event set.

**3. Stored in a new table, not in `StatsParams`.** The four per-era values live in a `rho_era` table with `run_id` and `computed_at`.

These are measurements, not chosen parameters. Putting them in `StatsParams` would fold a measured quantity into `config_hash`, meaning a recomputation against more data would move the hash and appear to be a config change when no configuration was chosen differently. It would also strand the values without provenance, which ADR 034 requires for every generated row and which the `path` table's omission already cost real investigation time in session 10's reconciliation findings 3 and 7.

```sql
CREATE TABLE rho_era (
  era text NOT NULL,
  run_id text NOT NULL,
  config_hash text NOT NULL,
  PRIMARY KEY (era, config_hash),

  rho_empirical numeric NOT NULL,
  rho_factor_implied numeric,
  rho_gap numeric,

  n_pairs int NOT NULL,
  n_cofire_days int NOT NULL,
  mean_beta numeric,

  computed_at timestamptz NOT NULL,
  git_sha text NOT NULL
);
```

`config_hash` sits in the primary key for the same reason ADR 096 put it in `cell_stats`: an 18-config sweep produces 18 event populations with different co-firing structures, and one snapshot per era would make each Phase 4 run overwrite the last.

**4. A factor-implied second estimate, stored as a diagnostic only.** Alongside the empirical value, compute `rho_bar` a second way from a single-factor decomposition against the S&P 500 series already in `market_days`:

```
r_i = alpha_i + beta_i * r_m + eps_i

rho_ij = (beta_i * beta_j * sigma_m^2) / (sigma_i * sigma_j)
```

This costs 750 betas rather than roughly 280,000 pairwise correlations per era, and is stored in `rho_factor_implied` with the difference in `rho_gap`.

It is not the value feeding `n_eff`. The derivation assumes the residuals `eps_i` are mutually uncorrelated, and they are not: two semiconductor names co-firing share a sector move on top of the market move. The factor version therefore understates `rho_bar`, inflating `n_eff` and narrowing intervals, which is the opposite of the direction part 1 deliberately chose.

Its value is diagnostic and reportable:

| Observation | Reading |
|---|---|
| `rho_gap` near zero | Co-firing is largely a market effect. The signal fires when the index falls |
| `rho_gap` clearly positive | Sector or residual co-movement exists beyond the market factor. The signal clusters within industries |

Either result is a finding about the signal, and the check costs two columns.

**Consequences.**

Every `n_eff` in Phase 4 depends on a stored measurement rather than a constant, so `cell_stats` rows are only interpretable alongside the `rho_era` row sharing their `config_hash`. Phase 4's output contract should surface the `rho_bar` used, not only the resulting `n_eff`.

Recomputing `rho_bar` on more data changes every downstream interval without changing `config_hash`. That is intended, and it is why `run_id` and `computed_at` are mandatory: two `cell_stats` runs against the same config can legitimately disagree, and the `rho_era` provenance is what explains the difference.

The overlap bias is not quantified. It is known to be positive and known to be conservative, which is enough to justify the choice, but a future session wanting a tighter estimate should measure the two side by side rather than assume the gap is small.

The single-factor diagnostic uses the S&P series only. See ADR 099's consequences for QQQ.

**Implementation notes, added 2026-08-11 after Session 11's review.** Two things this ADR left implicit, resolved in the direction the ADR already argues for. Neither changes the DDL above.

`n_cofire_days` is the count of **days** on which two or more tickers fired together, not the sum over pairs of their co-fire counts. The first implementation stored the pair total, which at ~10 co-firing names a day reads roughly 47x the number of days it names — a day with `k` names produces `C(k, 2)` pairs. The column feeds no computation; it exists so a reader can size the evidence behind a stored `rho_bar`, and a number 47x too large defeats that.

`sigma_m` is measured per ticker, on that ticker's own joint sample with the market, and `rho_ij` is written as `(beta_i sigma_m_i)(beta_j sigma_m_j) / (sigma_i sigma_j)` — the product of the two systematic volatilities. Algebraically identical to the formula above whenever both tickers were observed on the same days, which is the case this ADR was written against. It differs when they were not, and on real `bars` they are not: names list and delist mid-era. The first implementation took `beta_i` and `sigma_i` from each ticker's own sample while taking `sigma_m` from the full index, so `rho_ij` mixed three samples. Restricting every ticker to the days where all of them are observed was the alternative and is worse, since one late-listing name would truncate the sample for every other.

The first measurement under this ADR, 2026-08-11, `config_hash = 1835688bf7d760ba`: `rho_gap` is positive in all four eras and widens monotonically from +0.014 (2010-2014) to +0.086 (2024+). Under the reading table above, that is sector co-movement beyond the market factor, growing. See `RESULTS.md` and ADR 099's deferred QQQ decision, which this is the evidence for.

**Alternatives rejected.**

Non-overlapping windows. Cleaner statistically, but roughly 50 observations per ticker-year, and the resulting estimation noise has no controlled direction.

Unweighted pairwise mean. Lets sparse, noisy pairs dominate a quantity meant to describe dense clustering.

All universe pairs regardless of co-firing. Measures market correlation rather than signal clustering, and would apply a correction unrelated to the dependence in the event set.

Factor-implied as the primary estimate. Cheaper and more stable, but understates `rho_bar` by omitting residual co-movement, in the unsafe direction.

Recompute fresh every Phase 4 run without storing. Never stale, but leaves no record of which value produced a published interval, and repeats the provenance mistake ADR 034 exists to prevent.

---

## 099. Market breadth is a reporting split, not a grid dimension

**Status.** Pinned, 2026-08-10.

**Context.**

`n_eff` corrects a statistical problem: how much independent information a clustered sample carries. It does not answer a separate and more consequential question, which is why the co-firing happened.

A `CONFLUENCE_LOW` firing on 3 of 60 trade-universe names is a claim about those three names. The same signal firing on 40 of 60 is a claim about the market. Both currently land in the same cell and are averaged together.

The distinction matters because of the benchmark structure in DESIGN §6.4. Buy-and-hold is the number to beat, and a signal firing on 4% of days with a 5-day hold sits in the market roughly 20% of the time, needing about 5x the annualized rate while deployed to match a name compounding at 30%. A signal whose edge lives entirely on broad-selloff days is not a stock-selection signal. It is a market-timing signal, and it fires precisely when buy-and-hold is also buying cheaply. Pooled reporting cannot distinguish the two, and a 4-point pooled edge looks identical either way.

CapitalScan is a detection engine and the humans decide. A pooled number conflating stock-specific dislocation with market timing gives them a worse basis for deciding.

**Decision.**

Breadth is defined as the fraction of the trade universe firing the same signal type on the same day. The numerator is `events.cofire_count`, already stored. The denominator is the trade universe size on that date, available from `universe`. No new ingestion.

Every headline cell is additionally reported by breadth tercile, in the same manner DESIGN §6.11 already reports every headline cell by era. Terciles are cut on the empirical breadth distribution per era, not on fixed thresholds, since firing rates differ across regimes.

Breadth does not become a headline grid dimension. ADR 011 caps the grid at twelve cells against roughly 2,000 effective events, and DESIGN §6.7's reasoning applies unchanged: a third dimension triples the cell count and divides the events, and clustering means the split is uneven, so most new cells would land under the `n_eff < 30` suppression floor and render nothing. Breadth joins bandwidth regime, trend, VIX percentile, and days-to-earnings as a continuous quantity reported and fed forward, rather than a cut.

The session 13 three-arm comparison additionally runs on the high-breadth subset alone. Comparing signal entry to buy-and-hold on exactly the days the signal goes market-wide is the direct test of the market-timing hypothesis. An inference from the cell-level breadth split is weaker than the arm comparison answering it head-on.

Two secondary breadth measures are stored but not used as the primary split. `events.spx_ret_1d` and `market_days.vix_pct_252d` are already present on every event. Co-fire fraction is primary because it measures whether this signal went market-wide, which is the question, rather than whether the market moved, which is a proxy for it.

**Consequences.**

Three possible outcomes, all reportable:

| Pattern | Reading |
|---|---|
| Edge concentrates at low breadth | The signal finds stock-specific dislocation. The most useful result |
| Edge flat across terciles | The signal works independently of market context |
| Edge concentrates at high breadth | The apparent edge is substantially market timing, and the three-arm comparison on the high-breadth subset is where it is confirmed or denied |

The third outcome is the one this ADR exists to make visible. It is also the one most likely to be missed, because a strong pooled result invites no further questions.

Breadth terciles multiply the reported rows per headline cell by three without multiplying the Benjamini-Hochberg test family. Per DESIGN §6.8, the family is all headline-grid cells across all ladder targets for one config. Breadth splits are descriptive reporting on an already-tested cell, not additional hypotheses, and treating them as such would over-correct and suppress the pooled results the family exists to test.

The pattern this system was built around has years of informal observed use. That use may have selected for one breadth regime without anyone stating it, and the split is what would reveal it. Any such finding is a description of historical outcomes under a regime, not a validated edge, and it does not change that all decisions remain with the humans.

On QQQ. QQQ is ingested through the Yahoo path as an ordinary ticker and is correctly excluded from the SEC shares pull via `SEC_NON_FILER_TICKERS`, since it files nothing. It is not in `market_days` as an index series, so ADR 098's factor diagnostic uses the S&P series alone.

Adding QQQ as a second factor is deferred, not rejected. The universe is mega-cap equities and skews toward Nasdaq names, so QQQ beta would plausibly explain more co-movement than S&P beta for a large slice of it. Against that, the two indices correlate above 0.9 on daily returns, so the second factor buys less than it appears to, and adding it costs a `market_days` migration, an ingest change, a backfill to 2009, and a second beta per ticker.

ADR 098's `rho_gap` is the evidence for deciding. A large gap means one factor is insufficient and a second is worth the cost. A small gap means it is not. Decide on the measurement rather than in advance.

**Alternatives rejected.**

Breadth as a fourth grid dimension. Triples cell count against a fixed event population, and clustering means most resulting cells fall under the suppression floor.

Breadth as a suppression filter, discarding high-breadth events. Throws away data and presupposes the answer. Whether high-breadth firings behave differently is the question, not the premise.

S&P 1-day return as the primary breadth measure. Measures the market, not the signal's own concentration. Kept as a secondary cut.

---

## 100. Three Phase 4 contract corrections

**Status.** Pinned, 2026-08-10.

**Context.**

Three small defects sit in the Phase 4 contract. Each is independently minor, and each would produce a wrong result or a wrong belief if carried into the statistics layer. Grouped into one ADR because they share a cause: ADR 096 changed the `cell_stats` key while the table was still empty, and the downstream consequences were not fully traced.

**Decision.**

**1. `v_screen` gains a `config_hash` scope, matching `v_events`.**

The view currently joins `cell_stats` on nine component columns with no `config_hash` predicate:

```sql
LEFT JOIN cell_stats c ON c.signal_type = e.signal_type
  AND c.side = e.side AND c.dd_bucket = e.dd_bucket
  AND c.signal_strength = e.signal_strength
  AND c.entry_kind = e.entry_kind
  AND c.split_key = 'validate' AND c.era IS NULL
  AND c.horizon_days = 5 AND c.target_pct = 0.03
```

That was correct while `cell_id` alone was the primary key and one statistics snapshot existed at a time. ADR 096 made the key `(cell_id, config_hash)` specifically so multiple configs coexist. The first Phase 4 run writing two configs duplicates every screener row, three configs triples it, and duplicate rows in a screener read as duplicate signals.

The fix pins the GUC, the same mechanism `v_events` already uses:

```sql
AND c.config_hash = current_setting('capitalscan.default_config_hash', true)
```

Joining `cell_stats` to each event's own `config_hash` was considered and rejected. It would give each event statistics from whichever generation produced it, so a screener showing events from several generations would silently mix statistical regimes. A screener should present one config's view of the world.

This lands in session 12, alongside the first write to `cell_stats`, rather than being deferred. The defect is dormant only until the table is populated, and session 12 is what populates it.

**2. DESIGN §6.9's amendment note is corrected.**

The note reads "`cell_key()` takes `config_hash` as an input." The live function takes nine parameters and `config_hash` is not among them, and migration `b2e5d81a4c76`'s docstring states the opposite: the two are separate columns in a composite key, not a concatenated string. DESIGN §8.2's own canonical definition of the function agrees with the migration.

The function and the migration agree with each other and with the built artifact. DESIGN §6.9 is the outlier and is corrected to read that `config_hash` is a separate primary key column, with `cell_id` unchanged and still derived from its component columns only.

Changing the function to match the doc was rejected: it would concatenate `config_hash` into `cell_id`, making the composite key redundant and the identifier less readable, to satisfy a sentence written after the fact.

**3. `exit_mix` is a config-dependent diagnostic, and says so.**

`cell_stats.exit_mix` holds the fraction of positions leaving by each exit reason, read from `events.exit_reason`, which the backtest writes using `ExitParams`. Moving the stop from 3% to 5% changes `exit_mix` while the signal is unchanged.

This is coherent under ADR 096's composite key, since each config gets its own row and comparing `exit_mix` across configs is a legitimate use. The risk is interpretive: a reader encountering `exit_mix` in a single-config context can mistake it for a property of the signal.

DESIGN §6.9 already describes `exit_mix` as the diagnostic separating "a few large winners carrying many small losses" from "consistently positive." That description gains an explicit sentence: `exit_mix` describes the signal under a specific exit policy, and comparing it across cells is only meaningful within one `config_hash`.

Defining `exit_mix` against a fixed reference exit policy was rejected. It would make the column comparable across configs at the cost of describing a policy nobody runs, and the composite key already provides the comparison.

**Consequences.**

Correction 1 requires a view migration in session 12 and a test asserting one row per event in `v_screen` when more than one config has `cell_stats` rows. A test asserting the view's shape under a single config would pass today and still pass after the defect returns.

Corrections 2 and 3 are documentation only. Neither changes behavior, and both prevent a wrong belief about behavior, which is the class of defect session 10's audit found most of.

The shared cause is worth naming. ADR 096 was a correct decision whose downstream consumers were not enumerated. Any future change to a primary key or a shared identifier should list every view, join, and document referencing it before the migration is written, not after.

---

## 101. Drawdown buckets reduced from four to two

**Status.** Pinned, 2026-08-11.

**Context.**

`StatsParams.dd_buckets` cuts drawdown at 10%, 20%, and 35%, giving four
buckets. DESIGN §6.7 crosses those four against signal type to build the
headline grid. Nothing had ever measured whether the resulting cells carry
enough effective sample to render.

The first measurement, against `config_hash = 1835688bf7d760ba` on the train
split with `rho_era` supplying `rho_bar`, covered 59 cells across three eras,
two splits, and both sides.

**Decision.**

The headline grid uses `0-10` and `10-20` only. Events in `20-35`, `35+`, and
the null bucket are still detected, still labelled, still stored, and still
available to the model layer. They do not appear as headline cells.

The suppression is recorded as a measured fact with its numbers, not as an
absence.

**Rationale.**

Across all 59 measured cells, `20-35` and `35+` cleared `min_n_eff = 30`
exactly zero times.

| Bucket | Best `n_eff` observed | Cells clearing 30 |
|---|---|---|
| 0-10 | 716.8 | most |
| 10-20 | 73.5 | most |
| 20-35 | 13.6 | 0 |
| 35+ | 1.7 | 0 |
| null | 7.8 | 0 |

Two mechanisms compound, and they push the same way.

Deep-drawdown events are scarce. A mega-cap down 35% from its 52-week high is
uncommon by construction, and the trade universe's health criteria make it
more so.

Deep-drawdown events are unusually clustered. `k_bar` in those buckets runs 21
to 122 against 8 to 42 in the shallow ones, because a 30% drawdown across many
names at once is a market event by definition. The clustering correction
therefore hits hardest exactly where the raw counts are already thinnest.

Merging `20-35` and `35+` into a single `20+` bucket was tested arithmetically
and does not rescue them. The best combined case, `stoch_oversold` in
2015-2019, holds 71 events at `k_bar` near 11.9 and yields `n_eff` of 14.4.
Pooling across eras does not rescue them either, since `k_bar` rises with the
pool.

**Consequences.**

`StatsParams.dd_buckets` is unchanged. The boundaries still assign
`events.dd_bucket` for every event, and the model layer still sees the full
four-way split as a continuous conditioning variable. Only the headline grid
narrows, which is a reporting decision rather than a detection one.

Phase 4 reporting must state the exclusion with its measurement rather than
silently omitting the rows. A reader seeing two buckets where DESIGN once
described four should find the reason in `RESULTS.md`, not infer a bug.

Should the trade universe widen or the drawdown boundaries move, this is
re-measurable in one query. The decision is contingent on the numbers, and the
numbers are recorded so a future session can check whether they still hold.

**Alternatives rejected.**

Merge `20-35` and `35+` into `20+`. Arithmetically insufficient, shown above.

Lower `min_n_eff` for deep buckets. A floor that moves per cell is not a floor.
The whole purpose of `min_n_eff` is that it is the same everywhere.

Report deep buckets with a wide interval instead of suppressing. An interval on
`n_eff` of 3 spans nearly the whole unit range and communicates nothing, while
still presenting a number that invites reading.

---

## 102. Headline grid is two sides, three signals, two buckets

**Status.** Pinned, 2026-08-11. Supersedes ADR 011's grid composition. **Amended 2026-08-13 by ADR 108: the grid is fourteen cells, not twelve** — see the dated note at the end of this entry.

**Context.**

DESIGN §6.7 specifies twelve headline cells: two signal types crossed with four
drawdown buckets on the long side, plus four more from a secondary cut on
`signal_strength` (1 versus 2) within `CONFLUENCE_LOW`. ADR 011 caps the grid
at twelve against an assumed population of roughly 2,000 effective events.

Three of those specifications turned out not to describe the system as built.

**The `signal_strength` cut cannot exist.** `core/signals.py:242` sets
`signal_strength = len(types)` where `types` is `signal_types_all`, the list of
concurrent signal types at that bar. A `confluence_low` hit carries
`[confluence_low, bb_lower_touch, stoch_oversold]`, so its strength is always
3. A `bb_lower_touch` or `stoch_oversold` hit carries one type, so its strength
is always 1. There is no 1-versus-2 split available, and four of the twelve
cells describe something the detector cannot produce.

**A third signal type is present and was never in the grid.** §6.7 names
`CONFLUENCE_LOW` and `BB_LOWER_TOUCH`. `stoch_oversold` fires 1,444 long
train-split events in the `0-10` bucket alone and produces two of the strongest
surviving cells. Its absence from §6.7 was an omission rather than an exclusion.

**The population is larger than assumed, and `n_eff` smaller.** ADR 011's
reasoning assumed roughly 2,000 effective events. The train split holds far
more raw events than that, but `k_bar` between 8 and 122 against `rho_bar`
between 0.36 and 0.47 divides `n_eff` by 5 to 50.

**Decision.**

The headline grid is `2 sides x 3 signal types x 2 drawdown buckets` = **12
cells**.

| Dimension | Levels |
|---|---|
| Side | `long`, `short` |
| Signal type | `bb_lower_touch` / `bb_upper_touch`, `stoch_oversold` / `stoch_overbought`, `confluence_low` / `confluence_high` |
| Drawdown bucket | `0-10`, `10-20` (ADR 101) |

Signal type pairs with side: a long cell reads `bb_lower_touch` and its short
counterpart reads `bb_upper_touch`. The grid is twelve cells, not thirty-six.

`signal_strength` is removed as a grid dimension. It remains stored on every
event and available to the model layer, where a constant-per-signal-type value
is harmless.

Cells are computed **pooled across eras** on the train split. See ADR 103.

**Rationale.**

Ten of the twelve render at `min_n_eff = 30`. Two suppress with a reason, which
is what suppression is for.

Long side, pooled across the three train eras:

| Signal | Bucket | n | `k_bar` | `rho` | `n_eff` |
|---|---|---|---|---|---|
| `bb_lower_touch` | 0-10 | 3,593 | 22.4 | 0.408 | 369 |
| `stoch_oversold` | 0-10 | 1,444 | 22.7 | 0.408 | 147 |
| `bb_lower_touch` | 10-20 | 775 | 23.9 | 0.417 | 74 |
| `confluence_low` | 0-10 | 725 | 30.3 | 0.408 | 56 |
| `stoch_oversold` | 10-20 | 900 | 42.1 | 0.409 | 51 |
| `confluence_low` | 10-20 | 620 | 36.6 | 0.406 | 40 |

Short side, pooled:

| Signal | Bucket | n | `k_bar` | `rho` | `n_eff` | |
|---|---|---|---|---|---|---|
| `bb_upper_touch` | 0-10 | 4,116 | 12.57 | 0.410 | 717 | renders |
| `stoch_overbought` | 0-10 | 5,266 | 38.37 | 0.411 | 322 | renders |
| `confluence_high` | 0-10 | 2,986 | 32.12 | 0.414 | 215 | renders |
| `bb_upper_touch` | 10-20 | 432 | 20.02 | 0.423 | 48 | renders |
| `stoch_overbought` | 10-20 | 371 | 60.53 | 0.418 | 14 | suppressed |
| `confluence_high` | 10-20 | 139 | 64.61 | 0.421 | 5 | suppressed |

`confluence_low` is the reason pooling matters. It suppresses in every bucket
on the validate split and in two of three train eras measured separately. Only
pooled does the signal this system was built around become measurable at all.

**Consequences.**

The Benjamini-Hochberg family is twelve cells across four ladder targets, 48
tests, replacing the twelve-times-four the old grid implied. Per DESIGN §6.8
the family is one config's headline cells across all targets, and that
definition is unchanged.

`cell_key()`'s nine-parameter signature is unchanged. `p_strength` is still an
argument and is still coalesced to `'all'` when null. Session 12 passes null
for it in every headline cell, which is the existing mechanism for a dimension
not being cut. No migration.

ADR 011's twelve-cell cap survives as a number by coincidence. Its reasoning
does not, and the reasoning is what mattered. ADR 011 is marked superseded in
part.

Null `dd_bucket` events exist, three on the long side and roughly 90 on the
short. `cell_key()` coalesces null to `'all'`, so they would silently merge
into an aggregate cell. Session 12 excludes null `dd_bucket` from the headline
grid explicitly and reports the excluded count.

**Alternatives rejected.**

Keep `signal_strength` as a dimension. It cannot be cut. Retaining it would
produce four cells that are either empty or duplicates of their parents.

Exclude `stoch_oversold` to preserve §6.7's two-signal shape. It contributes
two of the six strongest long cells and 5,266 short events. Excluding a signal
because a document predates it is the wrong direction of fit.

Long-only grid, shorts deferred to Session 14. Loses the asymmetry measurement
ADR 093 built short events to provide, and gains nothing: the short cells cost
one `arm` column and no additional computation.

---

**Amended 2026-08-13 (ADR 108): fourteen cells.**

`BEAR_CLOSE_ABOVE_UPPER` joins the short side, giving `3×2 + 4×2 = 14`. The Benjamini-Hochberg family in DESIGN §6.8 grows from 48 tests to 56.

Three things this entry asserted that no longer hold verbatim:

1. **The grid is not a clean cross product.** "Two sides × three families × two buckets" becomes three long families and four short ones. `LONG_SIGNALS` and `SHORT_SIGNALS` were positionally paired — index *i* of each was the same family from the opposite side — and they are not any more. `headline_grid` never zipped them, so the code already tolerated it, but the pairing was load-bearing documentation.

2. **The sides are deliberately asymmetric.** No bullish counterpart to the close-confirmed pattern was requested, and ADR 106 already rejects long/short symmetry as an assumption rather than a default. Inventing one to preserve the shape would add two cells measuring something nobody asked for.

3. **The confluence cells lose events to the new one.** ADR 057 emits one row per ticker-day carrying the most specific type, and ADR 108 ranks the reversal above confluence. On the train split, 409 bars fire the new signal and 286 (70%) also fire `confluence_high`; those 286 count in the new cell. `confluence_high` 0-10 goes 2,986 → ~2,710 and 10-20 goes 139 → ~131, and **neither changes its render/suppress verdict**. `signal_types_all` still carries both types on every affected row, so nothing is lost — only the cell assignment moves.

**Why the ranking is not reversed to protect continuity.** Ranking the new type *below* confluence would leave Session 12's cells byte-identical, at the cost of the new cell holding only the 123 bars where confluence did **not** fire. After clustering, that lands `n_eff` under the 30 floor, so the cell would suppress and measure nothing. Preserving a published number by making a new one unmeasurable is the wrong trade, and ADR 057's more-specific-wins rule already decides it.

**What this entry's core claim still holds.** ADR 102 removed `signal_strength` as a *cut* and capped the grid against roughly 2,000 effective events. Both stand: fourteen cells against that event budget is the same order of magnitude as twelve, and strength is still not a dimension.

---

## 103. Era is reporting only, never a tested family

**Status.** Pinned, 2026-08-11.

**Context.**

DESIGN §6.11 says every headline cell is additionally reported by era.
`StatsParams.era_bounds` cuts at 2014-12-31, 2019-12-31, and 2023-12-31.
`SplitParams` cuts train at 2021-12-31 and validate at 2023-12-31.

Two problems surfaced on the first measurement, and the second is the serious
one.

**Splitting by era destroys the grid.** Measured per era on the train split,
10 of 45 cells clear `min_n_eff`. Pooled, 10 of 12 clear. The 2010-2014 era is
the binding constraint: `k_bar` of 63.95 with `k_max` of 266 means a cell
holding 300 events carries roughly 13 effective. That is not a data defect. It
is the risk-on/risk-off regime, when cross-sectional equity correlation reached
historic highs and 266 names fired one signal on a single day.

**Era 2024+ is exactly the holdout split.** Both begin 2024-01-01 and run to
the present. Reporting a headline cell for era 2024+ is reporting on holdout.
DESIGN §6.11 and `test_holdout_firewall.py` therefore contradict each other,
and nobody noticed because no cell had ever been computed.

**Decision.**

Headline cells are computed pooled across eras. Era breakdowns are descriptive
reporting on cells already tested pooled, never a tested family of their own.
Era rows carry no `q_value` and enter no Benjamini-Hochberg family.

Era 2024+ is excluded from all Phase 4 reporting on the same terms as the
holdout split. Phase 4 reports eras 2010-2014, 2015-2019, and 2020-2023 only.

`rho_era`'s 2024+ row stays and is not a firewall breach. `rho_bar` is a
nuisance parameter measured from co-firing tickers' return correlations, never
from event outcomes, and `n_eff` requires it before any outcome is read.
Recording that explicitly because it is the first thing in the system to touch
holdout dates, and an implicit exemption is the kind that gets widened later.

**Rationale.**

This is the treatment ADR 099 already gave breadth, for the same reason: a
dimension worth seeing is not automatically a dimension worth testing.
Multiplying the test family by four while dividing the effective sample by more
than four is a strictly losing trade.

Descriptive era rows keep everything the breakdown was for. If an effect lives
only in 2010-2014, the era rows show it and a reader can judge. What they no
longer do is claim significance on 13 effective events.

**Consequences.**

`cell_stats.era` stays nullable and keeps its existing meaning: null for the
pooled row, populated for a descriptive row. `cell_key()`'s `p_era` parameter
already coalesces null to `'pooled'`. No schema change.

`v_screen`'s join already pins `c.era IS NULL`, so it selects the pooled row
and needs no change on this account. It does need the `config_hash` fix from
ADR 100.

A future session widening the train split past 2023 inherits this decision and
should re-measure rather than assume. If a later era's clustering falls enough,
era-level testing becomes affordable and this ADR should be revisited with
numbers.

**Alternatives rejected.**

Test eras and accept widespread suppression. Produces mostly empty cells and
loses the pooled result that does work.

Test eras with a lower floor. Same objection as ADR 101: a floor that varies is
not a floor.

Report era 2024+ as a headline cell. Breaks the holdout firewall, which exists
so the final evaluation means something.

---

## 104. Breadth denominator is the train universe

**Status.** Pinned, 2026-08-11. Amends ADR 099.

**Context.**

ADR 099 defines breadth as the fraction of the **trade** universe firing the
same signal type on the same day, with `events.cofire_count` as the numerator.

The two come from different populations. `research/backtest.py:741` computes
`cofire_count` as
`groupby(["signal_date", "signal_type"])["ticker"].transform("nunique")` over
the event population, which is the **train** universe of up to 750 names. The
trade universe holds roughly 62 names per quarter: 4,099 `in_trade` rows across
66 quarters from 2010-03-31 to 2026-06-30.

Two symptoms confirmed it. The ratio reached exactly 1.0000 in 2010-2014, the
boundary a genuine fraction should not brush. And 1,531 train-split events in
2010-2014 dropped out of the breadth query entirely because their quarter had
too few `in_trade` names to form a denominator.

**Decision.**

Breadth is the fraction of the **train** universe firing the same signal type
on the same day. The denominator is the count of distinct tickers with any
event in that quarter, matching the numerator's existing scope.

ADR 099's decision text is amended in place with a dated note. Everything else
in it stands: terciles cut on the empirical distribution per era, breadth
reported as a split rather than a grid dimension, and Session 13's three-arm
comparison run additionally on the high-breadth subset.

**Rationale.**

Two ways to fix a mismatched numerator and denominator, and only one is cheap.

Restricting the numerator to trade-universe names is correct by ADR 099's
original wording, but `cofire_count` is written once at backtest time and
invariant 5 forbids re-deriving it at query time. It would need a new column, a
migration, and a full backtest rerun measured at 2h48m.

Widening the denominator needs neither. It also measures the better thing. ADR
099's stated intent is whether the signal went market-wide, and 750 observable
names answer that more informatively than 62 tradeable ones. The trade universe
is a liquidity and health filter, not a measure of market breadth.

**Consequences.**

Breadth is now defined for every event from the first event onward, with no
dependence on `universe.as_of` coverage. The 1,531 events dropped by the old
definition return.

Breadth values shift downward across the board, since the denominator grew by
roughly an order of magnitude. The tercile boundaries in `RESULTS.md` measured
under the old definition are superseded and must be re-measured before Session
12 uses them.

ADR 099's reading table is unchanged in substance. Near-zero `rho_gap` still
reads as a market effect and a clearly positive gap still reads as
within-industry clustering. Those are statements about correlation, not about
the breadth denominator.

**Alternatives rejected.**

New `cofire_count_trade` column. Correct but costs a migration plus a 2h48m
rerun for a measure whose purpose the cheaper definition serves better.

Clip breadth at 1.0. Hides the mismatch rather than fixing it, and a value
pinned at exactly 1.0 would be indistinguishable from a genuine full-universe
firing.

`cofire_count` over a fixed constant. Removes the universe-size drift the
fraction exists to normalize away.

---

## 105. `cell_stats.arm` separates measured from recommended

**Status.** Pinned, 2026-08-11.

**Context.**

Phase 4 measures populations it will never recommend. Session 13's benchmark
arms include a random-entry null across 200 replications, a naive always-short
control, and DCA variants, none of which are signals. ADR 102 adds six short
headline cells, and Session 13 adds trim-and-redeploy per ADR 017.

`cell_stats` currently has no way to say which is which. A row holding
`p_hit = 0.61` looks identical whether it describes a signal or a control.

**Decision.**

`cell_stats` gains `arm text NOT NULL DEFAULT 'signal'`, with permitted values
`signal`, `control`, and `benchmark`. `benchmarks` gains nothing, since its
`arm` column already exists.

`v_screen` selects `arm = 'signal'` only. Nothing labelled `control` or
`benchmark` reaches the screener, a notification, or any surface a person would
read as advice.

**Rationale.**

The distinction is a property of the row and belongs on the row. Encoding it in
`cell_id`'s string, or inferring it from `split_key`, or maintaining it in a
consumer's WHERE clause are all ways of storing the same fact somewhere it can
drift from the data it describes.

`NOT NULL DEFAULT 'signal'` means an existing writer that never heard of this
column produces correct rows. A nullable column would let an unlabelled row
reach a consumer that filters on `arm = 'signal'` and silently vanish, or reach
one that does not filter and silently appear.

**Consequences.**

Session 12 writes `arm = 'signal'` for all twelve headline cells, including the
short ones. Per ADR 106 the short side is a signal population, not a control.

Session 13's benchmark arms write `arm = 'benchmark'`. ADR 017's naive-short
control, if computed, writes `arm = 'control'`.

`v_screen` needs the `arm` predicate in the same migration as ADR 100's
`config_hash` predicate. Both are one-line additions to one view, and doing
them together avoids two view rebuilds.

A test must assert `v_screen` returns nothing for a `control` or `benchmark`
row. A test asserting only that `signal` rows appear would pass on a view with
no predicate at all.

---

## 106. Short entries use the same universe and criteria as long

**Status.** Pinned, 2026-08-11. Supersedes ADR 016.

**Context.**

ADR 016 required short entries to satisfy at least one of: close below the
200-day SMA, negative 200-day slope, or drawdown past 20%. It called naive
always-short a control.

That filter was never implemented. Nothing in `core/signals.py` or the event
pipeline applies it, and the only code referencing ADR 016 is `ExitParams`
keeping long and short exit thresholds independent, which is unrelated. The
database holds 4,116 unfiltered `bb_upper_touch` events in the `0-10` bucket
on the train split alone.

The first measurement showed the filter would have been self-defeating.

| Cell | n | Passing ADR 016 | % |
|---|---|---|---|
| `bb_upper_touch` 0-10 | 4,116 | 43 | 1.0% |
| `confluence_high` 0-10 | 2,986 | 19 | 0.6% |
| `stoch_overbought` 0-10 | 5,266 | 104 | 2.0% |
| `bb_upper_touch` 10-20 | 432 | 111 | 25.7% |
| all `20-35` and `35+` | 3 to 69 | all | 100% |

Overbought means near highs means healthy, and healthy fails the filter. Every
short cell clearing `min_n_eff` is one ADR 016 forbade. Every short cell ADR
016 permitted is suppressed. Filtering `bb_upper_touch` 0-10 to its 43
permitted events drops `n_eff` to roughly 7.5.

The user's intent from the outset was to run shorts and puts on the same names
as longs and calls, driven by the same signals on the same universe. ADR 016
recorded a more cautious position than the one actually held.

**Decision.**

Short entries use the same universe and the same selection criteria as long
entries. No regime filter. The universe criteria in ADR 014 and
`UniverseParams` are the entire entry gate for both sides.

Both sides are measured as `arm = 'signal'` under ADR 105.

ADR 016's original text stays in the file, marked superseded 2026-08-11, for
the reason in the consequences below.

**Rationale.**

Three arguments were made in ADR 016 and they are not equally strong.

*Drift against the position*, roughly a point of hit rate on a name compounding
at 25%. Real, small, and directly measurable in Session 12's long-versus-short
comparison. It is a magnitude to quantify, not a reason to exclude a
population.

*Loss geometry*, that a losing short grows as a share of capital while a losing
long shrinks. Real, and a position sizing concern. CapitalScan has no execution
path and sizes nothing. This argues for how a person sizes a short, not for
whether the system may measure one.

*Band walking* is the serious one, and it survives. During strong advances price
rides the upper band for weeks while %K stays pinned above 80, printing touches
nearly daily, so the upper signal fires most often when a short bleeds worst.
Fear-driven selloffs resolve in days while greed-driven advances grind for
months, and there is no lower-band equivalent.

Band walking is a testable claim, not a policy. Session 12 measures exactly the
quantities that settle it: `p_hit`, `mae`, and `exit_mix` on the six short
cells. If it holds, those cells show low `p_hit`, high `mae`, and an `exit_mix`
dominated by `timeout` and `stop`. Superseding ADR 016 does not dismiss the
hypothesis. It replaces a filter derived from the hypothesis with a measurement
of it.

The signal counts already hint at the mechanism: `bb_upper_touch` fires 4,116
times in `0-10` against `bb_lower_touch`'s 3,593. The upper band does fire more
often, in healthier names, as ADR 016 predicted.

**Consequences.**

No code change and no backtest rerun. The filter was never built.

ADR 016's text is retained deliberately. It made a falsifiable prediction
before the measurement existed, and a prediction on record from before the
result is worth more than one reconstructed after. If Session 12's short cells
show the band-walking signature, ADR 016 was right on the mechanism and wrong
only about what to do with it, and that distinction is only visible if the
original text survives.

ADR 017 stands unchanged. Trim-and-redeploy remains the primary use of the
upper-band signal and remains a Session 13 arm. Its expected ranking placed
trim-and-redeploy above regime-filtered short above naive short; the middle
term no longer exists, and the comparison becomes trim-and-redeploy against
unfiltered short. ADR 017 gains a one-line note to that effect.

Session 12's long-versus-short asymmetry becomes a headline result rather than
a Session 14 afterthought. ADR 016's own reasoning gives it three specific
predictions to check against, which is a better test than an open-ended
comparison.

Nothing here recommends a short to anyone. Every decision remains with the
people reading the output, and the measurement exists so those decisions rest
on observed outcomes rather than on a filter nobody validated.

**Alternatives rejected.**

Keep ADR 016 and label short cells `control`. Preserves a filter that was never
implemented, never validated, and that the measurement shows would suppress
every cell it permits.

Make the filter provisional pending Session 12. A provisional filter still has
to be implemented to be provisional about, and implementing a filter in order
to measure whether to remove it is work in the wrong direction.

Drop ADR 016 from the file. Loses the band-walking prediction at exactly the
moment it becomes checkable.

---

## 107. `v_screen` selects the cell pooled over `signal_strength`

**Status.** Pinned, 2026-08-13. Migration `f1a8d3b62c07`.

**Context.**

`v_screen` was built by `6d86bf1f668e` under ADR 011's grid, where
`signal_strength` was a real dimension — the 1-versus-2 cut inside
`CONFLUENCE_LOW`. Its join therefore carried `c.signal_strength =
e.signal_strength`.

ADR 102 established that cut cannot exist. `core/signals.py:242` sets
`signal_strength = len(signal_types_all)`, and `confluence_*` fires exactly
when both primitives fire, so the value goes 1 to 3 with no 2 reachable.
Session 12 accordingly writes `signal_strength = NULL` on every `cell_stats`
row, meaning pooled over strength.

`NULL = 1` is never true. **No Session 12 statistic could reach the
screener.** Measured 2026-08-11: `v_screen` returned 683,653 rows with zero
non-null `cell_id`. The view worked, returned rows, raised nothing, and
showed no numbers.

Confirmed against all 626,791 events under `1835688bf7d760ba`: strength is a
pure function of `signal_type`, six combinations, no exceptions.

| `signal_types_all` | `signal_strength` |
|---|---|
| `bb_lower_touch` / `bb_upper_touch` / `stoch_oversold` / `stoch_overbought` | 1 |
| `confluence_low + bb_lower_touch + stoch_oversold` | 3 |
| `confluence_high + bb_upper_touch + stoch_overbought` | 3 |

**Decision.**

`v_screen` pins `c.signal_strength IS NULL`, the exact parallel of the
`c.era IS NULL` line two rows below it. Both say the same thing: select the
pooled row, not a split one. `era` pins it for time, `signal_strength` for
strength.

ADR 102 is **not** amended. It removed strength as a *cut* — a dimension
splitting one cell into several — and that claim holds. Reinstating strength
as a dimension would not produce one additional cell, because every cell's
events share a single strength value. This entry fixes the view that was
never updated to match, which is a different thing.

**Rationale.**

*Why not drop the condition entirely.* `cell_id` embeds the strength slot,
so a strength-split row and a pooled row are two distinct rows describing
one cell. A view with no strength condition matches both and duplicates
every screener row — the ADR 100 fan-out arriving through a different
column. `IS NULL` keeps the guard.

*Why not populate the column instead.* Writing `3 if confluence else 1`
satisfies the old equality join with no migration, and the claim would be
true today. It bakes today's arithmetic into the writer. More trigger
families are planned beyond Bollinger and stochastic, and a fourth primitive
outside the confluence definition makes strength 2 reachable: a
`bb_lower_touch` event would carry 1 or 2 depending on whether the new
trigger also fired. A cell then holds mixed strengths and the derived value
stamps it with one of them, silently. `IS NULL` describes how the cell was
constructed rather than what it happens to contain, so it stays true at any
number of triggers.

*What this does not fix.* Session 12's rows remain invisible to `v_screen`
because the view pins `c.split_key = 'validate'` and Session 12 measured
train. That is invariant 5b working as designed, not a defect. With the
strength predicate corrected, the join matches 35,281 events under a train
split, measured — so the remaining zero is the split filter alone.

**Alternatives rejected.**

Amend ADR 102 to reinstate `signal_strength` as a grid dimension. Records a
1-versus-2 split the detector cannot produce, and yields the same twelve
cells.

Populate `cell_stats.signal_strength` with the derived value. Covered above:
correct today, silently wrong at the first new trigger family.

Write both a pooled and a strength-split row per cell. Stores one
measurement under two identities, doubles the Benjamini-Hochberg family from
48 tests to 96 for no gain, and leaves the fan-out hazard live.

---

## 108. Close-confirmed detection, alongside intraday touch

**Status.** Pinned, 2026-08-13. Amends ADR 005's scope and ADR 057's specificity ranking.

**Context.**

Every signal in the system is an *intraday touch*: `detect(bar_t, ind_{t-1})` compares bar `t`'s `low` and `high` against bar `t-1`'s bands. ADR 005 pins that deliberately, and `tests/unit/test_signature_guarantee.py` enforces it structurally — `detect` may read only `low`, `high`, `ts`, and `ticker` from the bar. CLAUDE.md calls that probe "the real guarantee" and says never to widen it.

A new signal was requested (user's decision, 2026-08-13): **a down bar closing at or above the upper band**, `open > close AND close >= bb_upper`. It is a rejection pattern — the price pushed through the band and gave it back by the close — and it cannot be expressed as an intraday touch, because it is a statement about where the bar *finished* relative to where it *opened*.

Two implementations were tried and the first was rejected.

**The rejected version: route it through the indicator row.** Compute the boolean in `core/indicators.py`, and let `detect` read it off the `ind` row it already receives. This keeps `PERMITTED_ON_BAR` untouched and needs no ADR. It was built, tested, and committed (`6be3cae`) before the flaw was traced.

Indicator rows are read at **t-1**. So a pattern completing at the close of day D produces an event dated **D+1**, and a `next_open` entry filling **D+2**. Every existing signal is dated D and fills D+1. The signal would have been measured as a strategy one full session slower than the one a person would actually run, for no reason other than where the condition was evaluated.

**Decision.**

The system carries **two detection models**, named and separated:

| Model | Condition reads | Fires | ADR |
|---|---|---|---|
| Intraday touch | bar `t`'s `low`/`high` vs `ind_{t-1}` bands | during session D | 005 |
| Close-confirmed | bar `t`'s close-derived boolean vs `ind_{t-1}` bands | at close of D | 108 |

Both are dated **D** and fill `next_open` at **D+1**. A close-confirmed signal is not surfaced by the poller until the session closes, which is a real difference in *when a person learns of it*, not in how it is measured.

`PERMITTED_ON_BAR` gains exactly one field: `bear_close_above_upper`, the precomputed boolean. **Raw `open` and `close` remain forbidden on the bar.** This is the load-bearing part of the decision. The probe's purpose is not to keep `detect` ignorant of the close for its own sake — it is to make an intraday condition written against the close *impossible to express*. A precomputed, close-confirmed boolean cannot be misused that way: it carries its own causality in its name and in its dtype. Handing `detect` raw `close` would restore the hazard in full.

The pattern itself is still computed in `core/indicators.py`, against `bb_upper[t-1]`. Today's band is a 20-day mean and standard deviation *ending at today's close*, so testing today's close against today's band is circular — the close helps set the level it is measured against. The shift is what makes the flag a statement about a level fixed before the bar opened. Invariant 3 is untouched.

**`BEAR_CLOSE_ABOVE_UPPER` ranks first on the short side**, above `CONFLUENCE_HIGH`: it requires a band breach *and* a close-confirmed rejection of it, which is strictly more specific than a band touch plus a stochastic extreme. ADR 057's ranking becomes `BEAR_CLOSE_ABOVE_UPPER > CONFLUENCE_HIGH > BB_UPPER_TOUCH > STOCH_OVERBOUGHT`. The long side is unchanged and deliberately **not** mirrored — ADR 016's symmetry assumption is already rejected by ADR 106, and no bullish counterpart was requested.

**Entry kinds: `next_open` only.** `touch`, `touch_5m`, and `touch_30m` fill at an intraday band level, and this signal has no such level — the pattern is not confirmed until the close, so there is nothing to fill against during the session. This costs nothing where it matters: ADR 102's measured population is already `entry_kind = 'next_open'` (`GRID_ENTRY_KIND`), which is the filter Sessions 12 and 13 both read, so the signal lands directly in the population the statistics measure. A `close` entry kind filling at D's close is a coherent future addition and is deliberately not built now, since no current analysis reads one.

**Rationale.**

The alternative to a second detection model is refusing the signal, and the signal is well-motivated: ADR 017 makes the upper-band signal drive *trimming* a held position, and a close-confirmed rejection is a stronger trim trigger than a bare touch, precisely because the touch was given back.

The alternative to widening the probe by one field is the D+2 delay, which measures a strategy nobody would run. Between "the probe names one exception" and "every statistic describes a slower strategy than the real one," the exception is plainly the smaller cost.

**Consequences.**

- **A new `config_hash`.** `signal_strength` counts concurrent types, so every event on a day this fires shifts. Sessions 12 and 13's measurements under `1835688bf7d760ba` remain valid measurements *of that config* — ADR 096's composite key means a second config adds rows rather than replacing them — but the new config needs its own run of `rho`, `cell_stats`, and `benchmarks` to be described.
- **A full backtest**, roughly 2h48m including the harness.
- **`max_warmup()` moves 272 to 273**, which widens the indicators job's read window. Load-bearing rather than cosmetic: an unchanged 272 leaves the first flagged bar of every window null.
- **`indicators` gains a boolean column**, and `events` inherits the new `signal_type` value. One migration.
- **A structural guarantee worth recording.** `bars_check1` enforces `close <= high`, so `close >= bb_upper[t-1]` implies `high >= bb_upper[t-1]`. Every bar this flags necessarily also fires `BB_UPPER_TOUCH`, so the new type refines an existing population rather than creating a disjoint one. That is what makes its cell directly comparable to the `bb_upper_touch` cell beside it.
- **The signature probe must keep failing on raw `open`/`close`.** A test asserting only that the new field is permitted would pass on a probe with no restrictions at all, so the negative assertions are the ones that carry the guarantee.

**Amends ADR 005.** That ADR's decision text describes the band-touch family and stands unchanged for it. It is no longer a claim about every signal in the system.

---

## 109. The close-confirmed band is the same day's, not the prior day's

**Status.** Pinned, 2026-08-14. Amends ADR 108.

**Context.**

ADR 108 defines `BEAR_CLOSE_ABOVE_UPPER` as `open > close AND close >= bb_upper[t-1]`, and defends the shift on the grounds that today's band is a 20-day mean and standard deviation *ending at today's close*, so testing one against the other is circular.

The user found the defect by checking a signal against a chart. STT fired on 2026-08-13 with a close of 189.85. The prior band stood at 189.758 and the same-day band at 190.451: the close cleared the older level by nine cents and missed the current one by sixty. On the chart the signal exists to describe, that bar never closed above the band.

**The scale of it, measured over 2010-2026 before deciding.**

| Band | Fires |
|---|---|
| `bb_upper[t-1]` (ADR 108) | 44,114 |
| `bb_upper[t]` (this ADR) | 20,146 |
| Fire on the shifted band but **not** the same-day band | **24,104 (55%)** |
| Fire on the same-day band but not the shifted one | 136 |

Bands rise in an uptrend, so `bb_upper[t-1]` sits below `bb_upper[t]` and presents a systematically lower bar. More than half of the signal's history was firing on a level the chart had already moved past.

**Decision.**

The comparison is `close >= bb_upper[t]`. The `.shift(1)` is removed, and `bear_close_above_upper`'s warmup returns from 273 to 272 — the extra bar existed only to feed the shift.

**Rationale.**

*Invariant 3 was over-applied.* It exists to stop the close deciding an **intraday** event: bar t's bands embed bar t's close, so comparing an intraday price against them uses information the moment did not have. Here the event **is** the close. At the closing bell, `bb_upper[t]` is fully computable from information that already exists, so reading it consumes nothing from the future. The resulting position still enters at t+1's open.

*The circularity is conservative, not permissive.* A high close raises the band it is measured against, making the condition **harder** to satisfy — which is the whole reason the shifted version fired twice as often. Circularity that biases against firing is not the hazard invariant 3 guards.

*It is also the universal convention.* Every charting platform computes the band including the current bar. "Closed above the upper band" means today's close against today's band, everywhere. ADR 108's version was the non-standard one, and a detection signal that disagrees with the chart it describes has failed at its only job.

**A property worth recording, because it explains the shape of the change.**

With `bb_window=5`, `bb_std=2`, `ddof=0`, four flat values and one outlier `d`, the algebra collapses exactly:

```
mean  = c + d/5
std   = 0.4d
upper = c + d/5 + 0.8d = c + d = the close
```

A lone spike lands **precisely on** its own band for any spike size — `d` cancels. So it fires only because `_breach` is "at or beyond"; a strict `>` would never fire on that shape. What actually prevents a fire is a *second* elevated bar, which widens the standard deviation past the close. Both are asserted in `test_indicators.py`.

**Consequences.**

- **A new `config_hash`: `541f84a384b07ba2`.** The signal's population changes by more than half, so every event, cell, and arm measured under `697f3ae71428d392` describes the superseded rule. That hash is retained and stays reproducible (ADR 096's composite key); the new one gets its own run.
- **`IndicatorParams.bear_close_band_lag`, defaulting to 0**, is what actually moves the hash. This decision changed a *formula* in `core/indicators.py`, and `jobs.config.config_hash` hashes `dataclasses.asdict(Config)` — a formula is not a `Config` field, so the hash did **not** move on its own. A backtest would have written new-rule measurements over `697f3ae71428d392` in place, silently, and every Session 14 number would have stopped reproducing. This is the third instance of the same trap, after `stoch_source` and ADR 108's `enabled_signal_types`; the pattern is that any decision reachable without touching a `Config` field needs a field invented for it.
- **`bear_close_band_lag=1` reconstructs ADR 108's population** (`3f9b74da68e4573e`), which is what makes the superseded rule reproducible from a config rather than only from a database snapshot. `indicators` carries no `config_hash` column and stores one generation, so without the field the old values would exist nowhere once the table is recomputed. DESIGN §3.10 asks for an ablated criterion to be a config change rather than a code change.
- **A full backtest**, roughly five hours including the harness.
- **`max_warmup()` returns to 272**, which narrows the indicators job's read window back to its pre-ADR-108 value.
- **The subset guarantee gets stronger.** `bars_check1` enforces `close <= high`, so `close >= bb_upper[t]` implies `high >= bb_upper[t]` — now a statement about the same day's band on both sides rather than across two days.
- **ADR 108 is not withdrawn.** Its architecture stands entirely: the close-confirmed model, the precomputed boolean crossing to `detect`, the allowlist, the D-to-D+1 dating, and the specificity ranking. Only the band's date changes.

**What this says about the original reasoning.**

ADR 108 reached the wrong answer by applying a correct invariant outside its scope, and the error survived a passing test suite, a clean five-check harness, and a full session gate — because every test asserted the shifted behaviour it was written alongside. It was caught by one person comparing one signal against a chart. That is worth recording: the project's tests verify internal consistency, and internal consistency cannot detect a specification that disagrees with the world.

---

## 110. The raw %K is the trigger; the smoothed %K must agree within 5 points

**Date:** 2026-08-16. **Status:** accepted. **Supersedes** the 2026-08-05 note on `SignalParams.stoch_source` that called it "an A/B test, not a permanent swap."

**Decision.** `stoch_source = "k_fast"` and `require_fast_agreement = True`. Oversold and overbought are decided by the raw, unsmoothed %K, and a confluence additionally requires the `stoch_smooth_k`-smoothed %K to sit within `fast_agreement_tol` (5.0) of it.

**No code changed.** Both are `SignalParams` fields that already existed and were already honoured by `core/signals.py`. `_fast_agrees` compares `abs(k_fast - k_full)`, which is symmetric, so "the smoothed value within 5 of the raw one" and "the raw within 5 of the smoothed" are the same predicate — the requested rule needed no new comparison.

**Scope.** The agreement check is attached to the confluence definitions only (DESIGN §3.6). Bare `stoch_oversold` and `stoch_overbought` never consult it, so this narrows `confluence_low` and `confluence_high` while leaving the single-condition types untouched.

**Consequences.**

- **A new `config_hash`: `86e91448a65aa40b`**, superseding `1b97abf7e458d537`. Both fields are hashed `Config` fields, so the identity moves without any special handling — unlike ADR 108 and ADR 109, which each needed a field invented for them.
- **A full chain re-run**: backtest, then `path backfill`, `path peak-labels`, and the four `stats` commands. Roughly eight hours.
- **`k_full` stays one env var away.** `CAPSCAN_SIGNALS='{"stoch_source":"k_full","require_fast_agreement":false}'` reconstructs the pre-flip population, so it remains derivable from a config rather than only from a database snapshot.
- **On the sample measured** (2026-08-03 to 2026-08-14, universe members, bear-reversal rows): 13 rows under the old rule, 15 under `k_fast` alone, **7** with the agreement check added. The agreement check, not the column swap, does the narrowing.
- **`SignalHit.k_full` is now a reported value that is not the deciding one.** `core/signals.py` records it unconditionally, so a scan CSV's "Full Stochastic Value" no longer names the number that fired the signal. Both columns are stored and both are exported, so nothing is lost; the column labelling is what needs to say which is live.

**The rows the agreement check removes are not noise.** `k_full` is `k_fast` smoothed over `stoch_smooth_k`, so a wide gap means %K is accelerating. On the measured sample the dropped rows were APH (gap 9.5), AVGO (10.5), DAL (10.3), HPE (9.3), and UAL (8.0) — the sharpest momentum in the set. This decision deliberately trades those away for agreement between the two series. That is a preference about signal character, not a correctness fix, and it should be revisited against measured outcomes once this hash has a backtest.

**What this cost, and why it is recorded.** The decision was made on 2026-08-15 and took a day to land, because every test in `test_signals.py` set its extreme on `k_full` and read `SignalParams()` for the source. The file depended on `k_full` being the *default* rather than on `k_full` being the column under test, so flipping the default broke 21 tests that were about confluence rules, specificity ranking, and debounce keys — none of them about defaults.

The fix was to make those tests *follow* `stoch_source` rather than pin it, which then surfaced two further fixture defects that a conditional skip would have hidden permanently:

- The ADR 044 agreement tests wrote `k_full=15, k_fast=90`, pinning the roles. Under a `k_fast` source the 90 became the trigger, firing an overbought short beside the long band touch and returning two hits where the test unpacked one.
- `test_backtest_candidates` never spelled `k_fast` at all, so the trigger read a missing column and one test dropped from `confluence_low` to `bb_lower_touch` — which reads as a t−1 pairing bug and is not one.

The general lesson is the same one ADR 109 recorded from the other direction: a test that inherits a default is testing the default, whatever its name says. Both fixtures named a %K *column* where they meant a %K *value*.

---

## 111. `--actionable`: a long needs confluence, a short needs confluence and confirmation

**Date:** 2026-08-17. **Status:** accepted. Serving-layer only — no change to what is detected or stored.

**Decision.** `cscan scan --actionable` selects

```
confluence_low  OR  (confluence_high AND bear_close_above_upper)
```

A long qualifies on confluence alone. A short qualifies only when a close-confirmed reversal agrees with it.

**Why asymmetric.** This is ADR 016's position applied to serving rather than to exits. A bounce off the lower band is a single observable event: the price went down and turned. A push through the upper band is not the mirror image — it is ambiguous until the session ends, because a stock can ride the upper band for days in a genuine uptrend. `bear_close_above_upper` is exactly the disambiguator: the day opened above where it closed while still holding the band, which is the giveback that separates exhaustion from continuation.

So the two sides are asked different questions because they *are* different questions, not because the short side is arbitrarily held to a higher bar.

**Why a new flag rather than composing the existing two.** `--confluence-only` and `--bear-close-only` compose as an AND. No combination of them expresses an OR of two conditions, and the closest attempt (`--confluence-only --bear-close-only`) yields bear ∩ `confluence_high`, which drops every long.

**`--actionable` refuses to compose with either.** Intersecting an OR-of-two with an AND-of-two-others produces a set that cannot be stated in one sentence, and a filter whose meaning cannot be stated is one that gets misread. Passing them together exits 2 rather than silently returning something surprising.

**What it excludes, and the honest cost.** On 2026-08-03..2026-08-14 it selected 37 rows — 30 longs and 7 shorts — while excluding **73 `confluence_high` rows with no reversal to confirm them**. Those 73 are not noise; they are real confluence signals that this view deliberately withholds. Anyone reading `--actionable` as "every signal worth knowing about" will miss them. `--confluence-only` remains the way to see the full picture.

It also excludes bare `bear_close_above_upper` rows with no stochastic extreme, which `--bear-close-only` still surfaces. The flag is the "act on it" view, not the "it fired" view.

**What it leans on.** `core.signals.detect` builds `fired` as a dict keyed by `Side` and emits one hit per side, so `signal_types_all` never mixes long and short types. That is why the short clause needs no explicit side check. Measured across 2,541 `bear_close_above_upper` rows in the live population: zero carry `confluence_low`, and they span exactly one `side`. The property was structural all along and nothing asserted it; `test_scan_actionable.py` now does.

**Not a recommendation.** Per CLAUDE.md's sourcing rule, this flag narrows a view. It does not assert that the rows it keeps are good trades, and no claim about suitability attaches to it.

---

## 112. ADR 033's first kill criterion fired

**Date:** 2026-08-17. **Status:** Pinned.

**Context.**

ADR 033 fixed three kill criteria before any code existed, explicitly "before sunk cost exists." The first reads:

> No cell beats its per-ticker-year baseline by the power-adjusted threshold at sufficient `n_eff` after FDR correction: the two-indicator hypothesis is dead as a standalone claim.

Phase 4 closed 2026-08-15 with all five `TESTS.md` §10 gate criteria passing. The gate asserts the machinery is complete and correct, not that the strategy works, and Session 14's own `BUILD.md` entry says so.

Three configurations have now been measured end to end, each with a different signal definition.

| Config | Session | Tests | Min q | Survive FDR |
|---|---|---|---|---|
| `1835688bf7d760ba` | 12, 13 | 48 | 0.769 | 0 |
| `697f3ae71428d392` | 14 | 56 | 0.790 | 0 |
| `86e91448a65aa40b` | ADR 110 | 224 train / 224 validate | 0.849 / 0.706 | 0 / 0 |

Session 13 declined to fire the criterion on its own evidence, correctly: the criterion is worded about cells, and Session 13 measured arms. The ADR 110 run is the first to satisfy every clause of the criterion simultaneously.

| Clause | Train | Validate |
|---|---|---|
| Cells enumerated | 224 | 224 |
| At sufficient `n_eff` (unsuppressed) | 124 | 56 |
| Mean `n_eff` | 93.3 | 20.8 |
| Minimum q-value | 0.8492 | 0.7061 |
| Surviving FDR at α 0.05 | **0** | **0** |

**Decision.**

Kill criterion 1 has fired. The two-indicator hypothesis — Bollinger band touch plus stochastic extreme, alone or in confluence — is retired as a standalone returns predictor.

The measurement is recorded in `RESULTS.md` under "Kill criteria status" with the same detail a positive result would receive, per ADR 033's own instruction.

Kill criterion 2 is recorded **not applicable** rather than pending. Both splits were measured, so it is evaluable rather than unevaluated; it cannot fire because it presupposes a positive training edge to be half of, and the train signal arm sits 298 points behind buy-and-hold and below its own null's median.

Kill criterion 3 remains **unevaluated**, and holdout stays sealed pending a direction decision. See consequences.

**Rationale.**

Three independent lines of evidence point the same way on the same run.

*Cells.* 124 unsuppressed train cells at a mean `n_eff` of 93.3 is "sufficient `n_eff`" by any reading. The minimum q-value misses α by a factor of seventeen. This is not a near miss, and it is not a power problem at the sample sizes reached.

*Arms.* Train signal +85.75% against buy-and-hold's +383.66%, below the null's median of +102.50%. Validate's signal arm clears its null's 97.5th percentile for the first time, and is not read as an edge: it performs better out-of-sample than in-sample, which is backwards from a real effect, on a sample that just halved. When an aggregate looks better than every one of its components, the aggregate is the artifact — the arm is one number against 200 replications, the grid corrects across 224 tests.

*Costs.* Session 13 measured short-term tax removing the strategy's entire pre-tax return. Session 14 found every drawdown-slice interval crossing zero, which retires ADR 015's central claim at this sample.

Three different signal definitions produced this. ADR 110's flip to `k_fast` with agreement gating cut `confluence_low` from 19,701 events to 10,346 — a materially different population — and the answer did not move.

**The result is a measurement, not an artifact.** `stats self-validate` passes on the same run: the null test finds 0.42% of cells at q < 0.05 against a 5% threshold, the recovery test matches the analytical baseline within 0.039 pp against a 1.0 pp tolerance, and a deliberately broken variant computing standard errors on raw `n` instead of `n_eff` is caught at 11.67%. A pipeline that detects a planted bug of exactly the kind that manufactures false significance, and still reports zero, is reporting a fact about the data. The backtest harness passes 5/5 on every run.

**Consequences.**

*Retired.* The two-indicator hypothesis as a standalone returns predictor. ADR 015's drawdown-slice claim, at this sample. Any Phase 5 or Phase 6 work premised on a measured edge.

*Not retired, and the distinction matters.*

**Detection is not prediction.** The detector fires correctly and deterministically with verified lookahead handling across 630,592 events. "This event does not predict a 5-day return better than the ticker's own base rate" is a different claim from "this event is not worth seeing." Attention-directing use — surfacing events for a human to judge — is **untested rather than disproven**, and it stays untested, because nothing measured so far bears on it. Any such use is human judgment on an event feed, not a validated edge, and every surface must describe it that way. This ADR does not license reframing a null result as a weaker positive one.

**Phase 6's model surface is a related but distinct hypothesis.** The grid tests fourteen fixed cells on `p_hit` against a baseline. ADR 093's model predicts eleven heads over continuous features, including interactions no fixed grid expresses, and terminal-return quantiles as well as reachability. Criterion 1 does not test that directly.

ADR 093 wrote its own answer to this question into its status rationale before the measurement existed: *"Provisional rather than Pinned: ... ADR 033's kill criteria sit between here and there. If Phase 4 finds no cell survives FDR correction, there may be no model to expand."* That condition is now met. Fourteen cells at a mean `n_eff` of 93 showing nothing is weak prior support for a model conditioning on more features with less effective data per condition. ADR 093 and ADR 094 stay Provisional, and any Phase 6 decision must cite this measurement rather than route around it.

**The engine.** Per ADR 033: the event-study engine with correct look-ahead handling and MFE/MAE tracking, the tool-restricted chat layer, the calibration methodology, and the ingest and scheduling pipeline all survive. Four alternative signal families are testable in the same framework with no rewrite — volatility term structure, earnings drift, cross-sectional momentum residuals, volume-price divergence.

*Holdout stays sealed.* Era 2024+ is the holdout split and is the same date range whatever signal is tested. Spending it to confirm a hypothesis train and validate already retired buys little and costs the firewall for whatever replaces it. Per ADR 019 and ADR 033 it is evaluated exactly once. Opening it is a deliberate decision to close the two-indicator hypothesis permanently rather than pivot, and it requires its own ADR.

*Direction is not decided here.* This ADR records what was measured. Whether the project proceeds to Phase 5 on the current engine, pivots the input signal, or both, is a separate decision with its own entry.

**What this ADR is for.**

ADR 033 anticipated this outcome and named it in advance so that reaching it would not become a negotiation:

> Built for that outcome, a null result stops being a failure. A project reporting "I tested this rigorously and found no edge, here is the infrastructure proving it" reads better than a suspiciously profitable backtest.

The criteria were fixed before sunk cost existed precisely so they could be applied after it did. Recording the firing plainly, in the same file and the same format as every other decision, is the whole mechanism working.

---

## 113. Phase 6 opens; ADR 093's condition answered

**Date:** 2026-08-17. **Status:** Pinned. Answers ADR 093's Provisional condition. Amends ADR 064's head count and ADR 067's promotion gate.

**Context.**

ADR 093 made Phase 6 conditional in its own status line, written before any statistics existed:

> Provisional rather than Pinned: this constrains a schema decision Session 10 makes now (the path table's window), but the model surface itself is not built until Phase 6, and ADR 033's kill criteria sit between here and there. **If Phase 4 finds no cell survives FDR correction, there may be no model to expand.**

That condition triggered on 2026-08-16 and is recorded in ADR 112: three configurations, 630,592 events, zero cells surviving FDR correction on either split, minimum q-value 0.706.

ADR 093 wrote "there may be no model to expand," not "there is none." It deferred the judgment rather than making it in advance. This ADR makes it.

**Decision.**

Phase 6 opens. The model is built.

It is built smaller than ADR 093's amendment specifies, and gated harder than ADR 067 specifies. Both changes follow from ADR 112 rather than from anything about the model itself.

**1. The head count drops from ~56 to 20.**

| Family | ADR 093 amended | Here | Reason |
|---|---|---|---|
| Terminal quantiles $\hat{Q}_\tau(R_h)$ | 25 (5 τ × 5 h) | 10 (5 τ × h ∈ {5, 10}) | Horizons 1, 2, 3 are the thinnest signal at the shortest windows |
| Peak quantiles $\hat{Q}_\tau(M_h)$ | 25 | 10 (5 τ × h ∈ {5, 10}) | Same |
| Reachability | 4 | **0** | Retired. See below |
| Adverse excursion | 2 | 0 | Subsumed by the terminal fan's lower quantiles |
| **Total** | **~56** | **20** | |

**2. The reachability heads are retired, not kept.**

ADR 093's amendment left this open: "Phase 6 must either retire those heads or keep them explicitly as a calibrated, human-readable slice of the peak distribution. Keeping both without deciding means training six heads against one distribution and reporting them as independent evidence."

They are retired. $P(\max_t R_t \ge X)$ is the survival function of $M_5$, so the peak fan already expresses it. Keeping both would report one distribution twice, and after ADR 112 the last thing this project needs is a surface that makes one piece of evidence look like two.

**3. The promotion gate gains a fifth check.**

ADR 067's four checks compare a retrained model against an incumbent. They cannot answer the question ADR 112 raises, which is whether the model beats no model at all.

Fifth check: **the model's out-of-sample pinball loss must beat the unconditional baseline** — the same per-ticker-year empirical distribution the cell grid measured against, fit with no features. A model that cannot beat the base rate is not promoted, regardless of how it compares to an incumbent.

This is the model-layer analogue of the cell grid's baseline comparison, and it is the check that makes Phase 6 falsifiable in the same way Phase 4 was.

**4. A kill criterion, fixed in advance, in ADR 033's spirit.**

> If the model fails check 5 on the validation split — no better than the unconditional baseline in pinball loss at any horizon — the two-indicator hypothesis is retired at the model layer as well as the cell layer, and Phase 6 closes with that recorded.

Written now, before the model exists, for the same reason ADR 033's criteria were written before any code existed.

**Rationale.**

*Why the model is a distinct hypothesis.* The cell grid tests fourteen fixed cells on one quantity: $P(\text{hit})$ against a per-ticker-year baseline, at four fixed thresholds. Three things sit outside that test.

The grid conditions on three discrete dimensions. The model conditions on the continuous feature set — `bb_pctb`, `bb_width_pct`, `k_full`, `k_fast`, `dd_52w`, `sma200_slope_60`, `rv_pct_252d`, `vol_z_20d`, `days_to_earnings`, `vix_close`, `cofire_count` — which DESIGN §6.7 deliberately kept continuous precisely because bucketing them would have exploded the grid. An effect living in an interaction between bandwidth regime and days-to-earnings is expressible by a gradient-boosted model and inexpressible by a fourteen-cell grid.

The grid tests a binary hit rate. The model predicts a distribution. A signal that does not change $P(R_5 \ge 3\%)$ can still narrow or widen the spread of $R_5$, and the grid is blind to that by construction.

The grid's suppression floor discards data. 100 of 224 train cells fell below `n_eff < 30` and contributed nothing. A model fits on all 630,592 events at once, with the clustering handled by purged walk-forward CV rather than by discarding thin strata.

*Why smaller.* ADR 112 is the reason, and it cuts against ADR 093's expansion rather than for it. Fifty-six heads against a population where fourteen cells found nothing is a large surface fit to a weak prior, and ADR 067's gate would then run twenty-five coverage checks per fan — a multiple-comparison problem at the model layer of exactly the kind FDR exists to handle at the cell layer. Ten terminal and ten peak heads at the two horizons that carry the most data is the version whose results can be read without a second correction.

Horizons 1, 2, and 3 are dropped rather than 5 and 10 because the shortest windows carry the least movement relative to noise, and because ADR 093's own argument for reaching to day 10 was that peak timing is the information the label set discards. Two horizons preserve that contrast at a fifth of the surface.

*Why the fifth check is necessary.* ADR 067's four checks are all relative to an incumbent. On a first model there is no incumbent, so a model could pass all four by default and serve while being worse than a constant. That gap existed before ADR 112 and was harmless while a measured edge was expected. It is not harmless now.

*What this ADR is not.* It is not a claim that the model will find something. ADR 112's measurement is weak prior support and this ADR says so plainly: fourteen cells at a mean `n_eff` of 93 finding nothing means a model conditioning on more features with less effective data per condition is unlikely to find much. The argument for building it is that it tests a different hypothesis, not that the hypothesis is likely.

**Consequences.**

ADR 064's eleven heads and ADR 093's ~56 are both superseded on count. The definitions in both stand: quantile fans over entry-anchored returns, exit policy as a separate layer, $M_h$ from `path` rather than from `events.mfe`.

ADR 067's gate becomes five checks. The fifth is the only one evaluable on a first model, so it is the only one that gates the first promotion.

DESIGN §7.4's rewrite, which ADR 093 authorizes and does not perform, is performed by Phase 6 against the twenty-head surface here rather than ADR 093's fifty-six.

The cross-horizon monotonicity question ADR 093 defers is now two horizons rather than five, so $\hat{Q}_\tau(R_5) \le \hat{Q}_\tau(R_{10})$ is one comparison per τ. For the peak fan, $M_5 \le M_{10}$ is arithmetic and a violation is a bug, per ADR 093's amendment property 2.

The `path` table's eleven-day window, which ADR 093 exists to have forced, is still required. Dropping horizons 1 through 3 does not shorten it; day 10 still needs day 11 for a `NEXT_OPEN` entry.

`predict()` returns `NotFound` until this phase ships, per Session 15's contract, and the test asserting that is expected to fail when Phase 6 changes it. That failure is the deliberate signal, not an accident.

**Alternatives rejected.**

*Do not build Phase 6.* Defensible, and ADR 093 left room for it. Rejected because the model tests a hypothesis the grid could not, and because closing on an untested claim is weaker than closing on a tested one. ADR 033's framing applies: the deliverable is a rigorous engine and an honest result, and one more honest result costs one phase.

*Build all fifty-six heads as ADR 093 specifies.* A large surface against a weak prior, with a fifty-coverage-check gate that would need its own multiple-testing correction.

*Keep the reachability heads alongside the peak fan.* Reports one distribution twice as if it were two pieces of evidence. ADR 093's amendment named this trap explicitly.

*Skip the fifth check and use ADR 067 as written.* Would let a first model serve without ever being compared to no model.

---

## 114. The screener's default is the event feed; statistics are one action away

**Date:** 2026-08-18. **Status:** Pinned. Governs `screen_signals` and the `/` route. Follows from ADR 112.

**Context.**

`v_screen` returns twenty-six columns. Nine describe the event — ticker, date, type, strength, `%B`, `%K`, drawdown bucket, cofire count, sector. Six describe the cell the event lands in: `p_hit`, `baseline`, `edge`, `ci_low`, `ci_high`, `q_value`, plus `n_eff`, `suppressed`, and `suppress_reason`. The original design showed all of them.

ADR 112 changed what those six columns contain. Measured on the live config, `86e91448a65aa40b`:

| | Train | Validate |
|---|---|---|
| Cells suppressed at `n_eff < 30` | 100 of 224 | 100 of 224 |
| Cells surviving FDR correction | 0 of 124 | 0 of 124 |
| Minimum q-value | 0.8492 | 0.7061 |
| Edge intervals excluding zero | 0 | 0 |

So on a given screener day, roughly 45% of rows render four blanks and a reason string, and the other 55% render a hit rate whose interval spans zero next to a q-value of 0.85.

**Decision.**

The default screener view is the **event feed**: what fired, on what ticker, in what state.

```
Ticker | Signal | Str | %B | %K | DD | Cofire | Fired
```

The statistical fields sit behind a deliberate action — an expander on the web route, `with_stats=True` on the handler:

```
Cell hit rate | Baseline | n_eff | Interval | q-value | Suppressed reason
```

Three rules govern the expanded view:

- **Whole or nothing.** Every statistical field renders, or none does. A partial set invites a reader to fill the gap.
- **A suppressed cell renders its stored reason, never a number and never a blank.**
- **A q-value above `fdr_alpha` renders alongside the hit rate**, not instead of it and not hidden. The reader learns the cell did not survive correction from the row itself.

**Why not the other options.**

*Statistics as default columns.* Four columns that are blank or meaningless on every row, every day, teach a reader to stop looking at the row. The row is the part that carries information — a `confluence_low` on a name in the 10-20% drawdown bucket is a real observation about today's market whatever the cell says. Training the reader to skip it costs the product its only working surface.

*Drop the statistical fields entirely.* Overcorrects. The measurement is the honest half of this project (ADR 033), and a screener that never shows it is a screener pretending the question was never asked. It also makes `/research` the only place a number appears, which separates the number from the row it describes.

*Render "not significant" instead of the q-value.* A label is less informative than the number and reads as a verdict. `q = 0.849` says something specific about how far from significant this is; "not significant" says only that someone applied a threshold.

*Grey out a suppressed cell's `p_hit`.* `v_screen` already nulls it, which is why the handler reads `cell_stats` instead. A greyed number is still a number on a screen and gets read by someone in a hurry. `handlers/types.py` makes it impossible rather than discouraged: `Suppressed` has no probability field at all.

**Consequences.**

`handlers.screen_signals` defaults `with_stats=False` and does not query `cell_stats` at all in that mode — not merely hiding the result, but not paying for the join. `ScreenRow.stats` is `CellStats | Suppressed | None`, a union, so a consumer that forgets to branch gets a type error rather than a blank cell.

`ScreenResult.total_matched` reports the pre-`limit` count, because a page showing 200 of 640 rows and saying only "200" misstates how much fired.

This ADR is a display decision and changes no measurement. If a later config produces cells that survive correction, the default can be revisited — but the revisit should cite a measurement, not a preference.

---

## 115. `v_positions` reads a settings row, not a generated DDL

**Date:** 2026-08-18. **Status:** Pinned. Resolves ADR 095's deferred Phase 5 rebuild. Chooses ADR 095's *first* option over its stated preference.

**Context.**

ADR 095 found a second exit implementation in SQL: `v_positions` compared `k_full` against a bare `80` and `CURRENT_DATE - entry_date` against a bare `5`, which are `ExitParams.exit_stoch_threshold` and `ExitParams.max_hold_days` written as constants. It deferred the rebuild to Phase 5 and offered two fixes:

> Pass the thresholds in through a settings table the view joins, which keeps the view a plain view but adds a row-existence dependency to every read. Or generate the view DDL from `ExitParams` inside the migration, which keeps the numbers single-sourced at the cost of making the DDL a build artifact rather than a checked-in file. **The second is the better fit for this codebase's "one implementation" rule**; the first is easier to sweep without a migration.

**Decision.**

The settings row. ADR 095's preference is reversed, and the reason is a thing that did not exist when ADR 095 was written.

`jobs/threshold_lint.py` shipped in Session 14 as ADR 092's replacement matcher. It scans checked-in Python and SQL for a numeric literal adjacent to a comparison on a threshold-bearing column, and it carries a `KNOWN_EXCEPTIONS` list with this note:

> Remove this entry the moment `v_positions` is rebuilt (Phase 5) — its continued presence past that point is itself a signal the rebuild missed a spot.

**A generated DDL cannot satisfy that.** Generating the view's SQL from `ExitParams` at migration time still writes `80` into the database. `pg_dump` then writes `(80)::numeric` back into `db/schema.sql`, the linter finds it, and the `db/schema.sql` exemption has to stay forever. The defect class would remain permanently allowlisted in the file most likely to grow the next instance of it — and the exemption would no longer be describing a known defect, but hiding a working one, which is worse because nobody would think to look.

The settings row leaves no literal in any checked-in SQL. The exemption was deleted on 2026-08-18 rather than renewed.

**What was built.**

`serving_config`, a single-row table (`only_row boolean PRIMARY KEY DEFAULT true CHECK (only_row)`) holding `exit_stoch_source`, `exit_stoch_threshold`, `exit_stoch_threshold_short`, `exit_on_stoch_80`, `exit_on_upper_band`, `exit_on_mid_band`, `max_hold_days`, and the `config_hash` they came from. `v_positions` joins it `LEFT ... ON true`.

Four defects fixed in the same rebuild:

1. **Thresholds come from the row.** Sweeping `exit_stoch_threshold` to 70 now moves the position page with the backtest, via `cscan db sync-config` and no migration.
2. **The stochastic exit respects `p.side`.** The old view applied the long threshold to every row, so an open short read its exit off the wrong number — and wrong in the direction that *suppresses* the exit. `exit_stoch_threshold_short` exists precisely so the two sides sweep independently (ADR 016, ADR 092).
3. **The `%K` column follows `exit_stoch_source`.** ADR 110 moved the entry trigger to `k_fast`. The view read `k_full` unconditionally, so the position page and the backtest could disagree about what "overbought" means.
4. **`exit_signal_mid_band` is gated on `exit_on_mid_band`**, which defaults False (ADR 046). Gated to NULL, not to false: "this rule is not in force" and "this rule is in force and has not fired" are different facts and a reader acts differently on each.

**A fifth defect, not in ADR 095, found while writing the parity fixture.** `days_held` was `CURRENT_DATE - p.entry_date` — **calendar** days — while `max_hold_days` counts bars: `core/exits.py` walks `fwd_bars` and `holding_days` equals `exit_idx + 1`. A position opened on a Thursday reads 4 calendar days and 2 sessions on the following Monday, so `exit_signal_timeout` fired a session early over every weekend and by two over a holiday weekend. The view now counts `trading_days`.

`exit_stoch_k` is exposed as a new trailing column so the comparison is auditable from the row: a reader sees which `%K` produced the flag without knowing what `exit_stoch_source` currently says. It is appended last so every existing column keeps its ordinal.

**The cost, stated rather than minimised.**

ADR 095 named the row-existence dependency and it is real. Bounded three ways:

- The join is `LEFT ... ON true`, so a missing row renders every exit flag NULL and the position still appears. "Unknown" is the honest failure; a plain join would return zero rows, which reads as "you have no positions".
- The migration seeds the row from `ExitParams()` defaults, so a freshly migrated database is never in that state.
- `test_v_positions_config.py::test_the_stored_row_matches_the_live_config` fails when `ExitParams` moves and the row does not, naming `cscan db sync-config` in the failure message. Without it the row would go stale silently — which is ADR 095's own defect, one indirection further out.

**Why the migration imports application code.** `capitalscan/jobs/views.py` holds the DDL and the row payload so the staleness test above can compare the deployed policy against the live `ExitParams`. A migration runs once; the test is what makes the single-sourcing durable rather than momentary. The import is narrow — `views.py` imports only `core/config.py`, which imports only `dataclasses`.

**Rejected.**

*Generate the DDL from `ExitParams` in the migration.* ADR 095's preference. See above: it does not remove the literal from `db/schema.sql`, so it does not let the linter exemption be deleted, and a threshold sweep still needs a migration.

*Leave the view alone and document the discrepancy.* ADR 092 and invariant 9 exist because a documented discrepancy is one nobody reads at the moment it matters.

*Drop the exit-signal columns from the view entirely and compute them in `handlers/`.* Attractive — it would put the one implementation in Python where `core/exits.py` already lives. Rejected because `v_positions` is a Phase 2 surface with existing consumers, and the change is a rewrite of the position page rather than a fix to a view. Worth reconsidering when session 17 builds `/positions` against handlers.

---

## 116. `v_ticker_state` reads one row per ticker instead of sorting three million

**Date:** 2026-08-18. **Status:** Pinned. A performance change to a view ADR 076 makes a shared contract, with no change in output.

**Context.**

ADR 076 makes Postgres views the contract both consumers read, so a view's cost is a cost every surface pays. `v_ticker_state` is read by `v_positions`, by the ticker page Session 17 will build, and by `cscan poll`.

It joined `bars`, `tickers`, `market_days`, and a LATERAL over `universe` across every daily indicator row, then applied `DISTINCT ON (ticker)` to the result. 2,912,426 rows in, 612 out.

Measured 2026-08-18, `max_parallel_workers_per_gather = 0`:

| Query | Before |
|---|---|
| `SELECT count(*) FROM v_ticker_state` | 23.8 s |
| `SELECT * FROM v_positions WHERE id = 44` | 24.5 s |
| `SELECT * FROM v_ticker_state WHERE ticker = 'TSM'` | **17 ms** |

**That third row corrects a claim Session 15 made.** `RESULTS.md`'s Session 15 note said "nothing pushes the position's ticker down through the `DISTINCT ON`", generalising from one measurement of the *whole* view. It is wrong: Postgres pushes a **constant** predicate down through `DISTINCT ON` and the single-ticker read was already fast. What it cannot push down is a **correlated** one, which is why `v_positions` — joining on `p.ticker` — paid the full 24.5 s to return one row, and why the ticker page was never in danger. Session 17's plan repeated the wrong version and is corrected with this ADR.

**Decision.**

Rewrite the view as a loose index scan: drive off `tickers` (712 rows) and take one indicator row per ticker with `ORDER BY ts DESC LIMIT 1`, supported by a new partial index `indicators (ticker, ts DESC) WHERE interval = '1d'`.

| Query | After |
|---|---|
| `SELECT count(*) FROM v_ticker_state` | 27 ms |
| `SELECT * FROM v_positions WHERE id = 44` | 23.5 ms |
| `SELECT * FROM v_ticker_state WHERE ticker = 'TSM'` | 1.4 ms |

**Two rejected attempts, both measured rather than reasoned about.**

*A LATERAL over the unchanged view.* Replacing `v_positions`' `LEFT JOIN v_ticker_state s ON s.ticker = p.ticker` with a correlated `LEFT JOIN LATERAL (SELECT * FROM v_ticker_state WHERE ticker = p.ticker)` produced a byte-identical plan at 22.7 s. A correlated subquery with no volatile function and no `LIMIT` is pulled up and the lateral flattened away. **The `LIMIT` in the shipped version is load-bearing twice** — it prevents that flattening, and it is what makes the index scan stop at the first qualifying row instead of reading all ~4,800 rows for that ticker.

*Moving the joins inside a `DISTINCT ON`.* Correct, and only 1.7x faster at 13.7 s. It reintroduced the 2.9M-row join to `bars` and an external merge sort of 74 MB to disk. Being correct is not the same as being fast, and this version was almost shipped on the strength of a 62x measurement taken against a variant that had dropped the join entirely.

**Why the rewrite is necessary at all.** Postgres cannot apply `DISTINCT ON` before the joins on its own. Semantically the distinct applies to the joined row, and although these particular joins can neither multiply nor eliminate rows, nothing in the schema tells the planner that. Saying it requires rewriting the query.

**The elimination case, kept structurally.**

The lateral filters on `EXISTS (bars ...)` rather than selecting from `indicators` alone. The old view inner-joined `bars` and *then* took the latest surviving row per ticker, so a ticker whose newest indicator row had no matching bar fell through to the next one down. A rewrite without the `EXISTS` would drop that ticker entirely.

Measured across all 2,912,426 daily indicator rows: **zero** lack a matching bar, **zero** lack a matching ticker. The filter is kept anyway. `indicators` is derived from `bars`, so the invariant is real, and it is enforced by nothing — no foreign key, no constraint. Relying on a measurement that is true today to justify a behaviour change tomorrow is how this class of defect gets in, and the `EXISTS` costs nothing because the index serves it.

**Equivalence is measured, not argued.** `tests/integration/test_v_ticker_state_rewrite.py` rebuilds the pre-116 view from `jobs/views.py::V_TICKER_STATE_DDL_PRE_116` under a second name and diffs both directions with `EXCEPT` over whole rows. Zero differences across all 612. It also re-derives the expected `as_of` from `indicators` and `bars` independently, so the test does not merely confirm that two views agree.

**Consequences.**

`v_positions` inherits the fix with no change of its own — it was 24.5 s per row for the same reason. Session 17's ticker page no longer needs the mitigation its plan called for; the "measure before building an interactive page on it" instruction stands, but the number it was reacting to is gone.

The index costs one entry per daily indicator write. `cscan indicators` writes ~600 rows a night, so the maintenance is negligible against a 62x read.

Migration `a3c8e15d40b7`, reversible. `downgrade()` restores the slow view verbatim and drops the index, because a downgrade that quietly kept the optimisation would not be a downgrade.

**Rejected.**

*A materialized view.* Faster still, and it introduces a refresh that can be stale, a `REFRESH` to schedule, and a second definition of "current". 27 ms does not justify any of that.

*A foreign key from `indicators` to `bars`.* Would make the `EXISTS` provably redundant and let the lateral read `indicators` alone. It is the right long-term shape of the invariant and it changes ingest behaviour — deletes and rejects on `bars` would start blocking or cascading — which is a larger change than a read optimisation should carry. Worth revisiting on its own terms.

---

## 117. The poller reports every confluence and says how far it is from a reversal

**Date:** 2026-08-18. **Status:** Pinned. Amends the display half of ADR 108. Deliberately diverges from ADR 111.

**Context.**

ADR 111 gave `cscan scan` an `--actionable` filter: a long needs confluence, a short needs confluence **and** the close-confirmed reversal. The poller kept notifying every `confluence_high`, and the reversal appeared only as a tag when it was confirmed.

That divergence was noticed on 2026-08-18 (user's observation): five `confluence_high` alerts fired, none tagged, and there was no way to tell from the alert whether a name had missed the reversal narrowly or was running hard away from its open. MPC fired at 364.70 against a band of 358.56 while trading a little above its open. The user's judgement was that it was "good enough to buy puts". The alert could not have supported that judgement either way, because it contained neither the open nor any measure of distance.

**Decision.**

Three parts.

**1. The poller keeps alerting on every confluence.** No `--actionable` equivalent, and this is a deliberate divergence from ADR 111 rather than an oversight. The two surfaces answer different questions. `cscan scan --actionable` is a decision surface and should be narrow. The poller is where a person watches the session and makes the call, so it needs to show the near misses. A reversal that has not formed yet is not the same as one that will not.

**2. A short-side confluence always says where it sits relative to the rule.** The subject line carries one of four states rather than a tag-or-silence:

| State | Tag |
|---|---|
| Confirmed | `[bear reversal: above band, below today's open]` |
| Not confirmed | `[no reversal: +0.39 ATR vs today's open]` |
| Open unknown | `[no reversal: today's open unavailable]` |
| Back inside the band | `[no reversal: back inside the band]` |

The confirmed wording is unchanged from ADR 108's live half, so anything grepping notification history for it keeps matching.

**3. The gap is measured in ATR, and the sign carries the verdict.** `open_gap_atr = (price - day_open) / atr_14`. Negative means price is below the open, which *is* the reversal. Small positive is a near miss. Large positive is a name trending away from the rule.

ATR rather than dollars or percent because the reader is comparing five tickers at once: on 2026-08-18 the same five alerts spanned MPC at $364 and WBD at $28, and a dollar gap is meaningless across them. `atr_14` is already on the band the poller holds, so it costs nothing to compute.

**What is stored.**

`signal_reports.state_json` gains `day_open` and a `bear_reversal` block (`above_band`, `confirmed`, `band_gap`, `open_gap`, `open_gap_atr`). No migration: the column is already `jsonb`.

This matters more than the alert text. Without `day_open` the stored report carried the band and the price but not the third number the rule compares, so "how close was that?" could only be answered from a quote feed that no longer exists by the evening. `scripts/wait_and_poll.ps1` reads the three new fields into its console line and its session CSV.

**What did not change.**

The signal definitions. `breach_live` still cannot emit `bear_close_above_upper` — the stored type is close-confirmed and mid-session there is no close — and `is_bear_reversal` is still the live analogue, `price >= bb_upper AND price < day_open`. `reversal_state` is presentation and is kept separate from `is_bear_reversal` so a display change cannot alter a signal definition; a test asserts the two agree on every combination it checks.

Every confluence still fires, is still written to `events`, and is still notified. Nothing about what reaches the database moved, which is what keeps the poller's day reproducible by that night's `run_events`.

**Rejected.**

*Filter the poller to actionable shorts (option A when this was raised).* It would make the two surfaces agree, and it would hide exactly the names this ADR exists to surface. The live reversal flag is unstable intraday by construction: a name can satisfy it at 10am and fail it at the bell, or the reverse. Suppressing on an unstable flag drops signals that confirm later.

*Report the gap in dollars or percent.* Not comparable across the five names that fire on the same morning.

*Report only "near" or "far" rather than a number.* A threshold nobody chose, applied to a judgement the reader is making. The number is the input to their decision, not a verdict to be pre-computed.

---

## 118. MCP is for LLM callers; deterministic reads go straight to the views

**Date:** 2026-08-18. **Status:** Pinned. Resolves the Session 17 blocker. Confirms ADR 070 and ADR 076 as written; corrects `session16-18-phase5.md` §17.1.

**Context.**

Session 15 built the Python handler layer and Session 16 wrapped it in an MCP server. `session16-18-phase5.md` §17.1 then said the web routes should call those handlers:

> Routes call handlers. No route constructs SQL or imports `db_io`.

That is ADR 072's arrangement, and **ADR 076 had already withdrawn it** in favour of views as the shared contract, with ADR 070 fixing the routes in TypeScript on Vercel. The session plan and three Pinned ADRs disagreed, and Sessions 17 and 18 were stopped on 2026-08-18 rather than picking one (CLAUDE.md: "if a task appears to require contradicting one, stop and ask").

Three options were put up, plus a fourth raised in discussion: route the web UI through the MCP server, so the handler layer serves every surface.

**Decision.**

Option A. TypeScript routes select from the Postgres views. The handler layer and the MCP server serve LLM callers only.

```
/  /ticker  /research   ──SELECT──►  v_screen, v_chart, v_events, v_ticker_state
                                            ▲
/chat, Claude Code, Claude Desktop          │
        └── MCP ──► handlers/ ──────────────┘
```

**The rule, in one line: MCP is for LLM callers, not for deterministic retrieval** (user's decision, 2026-08-18).

*Why that line and not another.* A screener query is deterministic. It has one right answer, no tool-selection step, and no model in the path. Sending it through a protocol built for LLM tool calls means an `initialize` handshake, a session id, an SSE frame, and a tool-call envelope, in order to run a `SELECT` that Postgres already answers in 27 ms. The protocol earns its overhead when a model is choosing which tool to call and needs a schema to choose from. It earns nothing when a route already knows.

MCP stays valuable exactly where that is true: `/chat`, and driving the engine from Claude Code or Claude Desktop. Session 16 is not diminished by this. It is the surface for the callers that need it.

**The fourth option, and why not.**

Routing the web UI through the handlers was argued on the facts as they stand: the database is `localhost:5432`, `DATABASE_URL_SERVING` is unset, nothing is on Vercel or Neon, so ADR 076's "would have required hosting a Python service" costs nothing today, and in-process calls would also void ADR 072's "no network hop".

That reasoning is sound about today and wrong about the intent. The Vercel deployment is still the plan, and building the serving layer against a topology nobody intends to keep would mean rewriting it at the moment it first mattered. ADR 070 and ADR 076 are confirmed as written rather than amended.

**Consequences.**

*`session16-18-phase5.md` §17.1 is corrected*, along with the §0 blockers in `session17-screener-and-ticker.md` and `session18-research-and-chat.md`. `capitalscan/web/` stays empty; the Next application lives at the repo root.

*Invariant 8 changes form on the web surface and this is the real cost.* In Python `handlers/validate.py` raises. In TypeScript the guarantee is that `n_eff`, `ci_low`, `ci_high`, and `q_value` are columns on `v_screen` and `v_stats`, so returning a bare probability requires deliberately dropping columns (ADR 076). That is structural but weaker than a raise, and it is the price of A. **A test asserts the serving views carry the four companion columns**, so "structural" is checked rather than assumed.

*ADR 114's event-feed default gets a second implementation.* The handler's `with_stats=False` does not help a route that never calls it, so the TypeScript screener must default to the feed on its own. Named here so it is not discovered as a bug.

*Session 18's chat layer routes through MCP*, which answers that session's own open question. Tool results reach the model having passed `handlers/validate.py`, because the MCP server calls the handlers. One validator on the path that carries a model, which is the path that needs it.

**Nothing else blocks Session 17.**

This ADR originally closed by naming a second blocker: that the `frontend-design` skill CLAUDE.md requires was unavailable. **That was wrong, corrected 2026-08-18 the same day.** It is a plugin skill, installed and enabled, living under `~/.claude/plugins/` rather than `~/.claude/skills/`; the claim came from checking one directory and generalising.

Reading it surfaced a second error, in CLAUDE.md and `DESIGN.md` §11.7 rather than here: both said the skill "carries this environment's design tokens". It does not. It is general design guidance and holds no palette, type scale, or spacing system. The design constraints were always in `DESIGN.md` §11.6-11.9 and CLAUDE.md's own Frontend section.

**Rejected.**

*B, a Python web layer on the handlers.* Contradicts ADR 070 and needs a Python host that is not Vercel.

*C, Next.js over a Python API.* ADR 076's hosting cost plus the network hop ADR 072 rejected.

*D, the web UI over MCP.* Above. Cleanest single-contract story, wrong protocol for a deterministic read, and it bets on a topology that is not the plan.

---

## 119. The screener shows what fired today; `market_date()` defines "today"

**Date:** 2026-08-19. **Status:** Pinned. Resolves the Session 17 open item. Amends ADR 100's predicate on `v_screen`.

**Context.**

DESIGN §11.1 calls `/` "today's screener, the default landing route". Building it showed it could not be one, and two further defects behind that.

**`v_screen` filters `entry_kind = 'next_open'`, and only `cscan backtest` writes that kind.** `run_events` writes `touch` (`compute.py:801`) and so does the poller. The screener therefore trailed the last full backtest — a five-hour job. Measured 2026-08-18: newest `next_open` was 2026-08-13 while **67 events had fired that day**, all `touch`.

**`v_screen` also showed events from every config.** ADR 100 says it carries a `config_hash` predicate, and it did — on the `cell_stats` join only, never on `events`. `v_events` filters correctly; this one did not. Measured on the newest date it could show: 46 rows, of which **17 belonged to a superseded config**, mixed in with nothing distinguishing them. Across the view, 23 distinct hashes and 799,455 rows; with the predicate, 40,819.

**`CURRENT_DATE` is not the market's date.** The database runs `Etc/UTC`. At 2026-08-19 02:15 UTC it returned **2026-08-19** while the session that had just closed was **2026-08-18**. Every use of it to mean "today" is wrong from 00:00 UTC until midnight ET — about seven hours a day, 5pm to midnight Pacific, which is exactly when someone reviews the session that just ended.

**Decision.**

Three parts.

**1. `v_screen_live` is the feed.** `entry_kind = 'touch'`, config-scoped, joined to statistics on the grid's `next_open` cell. `/` reads it.

**The feed's grain and the statistics' grain differ, on purpose.** A feed answers "what fired", which is a detection-time question. A hit rate answers "what followed an entry we simulated", and `GRID_ENTRY_KIND` is `next_open`. Forcing one grain on both would either report statistics against an entry nobody measured, or show a screener that trails a five-hour job. This is the one place ADR 076's "one view, one contract" is deliberately two views, and the reason is that they answer different questions rather than the same question twice.

**2. `is_cluster_head IS NOT FALSE`, not `is_cluster_head`.** The poller writes one row per breach and *cannot* cluster: ADR 054's gap window needs the whole session, which does not exist at 09:35. Its rows carry NULL. `WHERE is_cluster_head` therefore returns **zero rows intraday** — measured, 0 of today's 67. NULL means "not yet clustered", which is not "not a head", and the honest treatment is to show it and hide only the known non-heads. The column is projected so a consumer can tell the two apart.

**3. `market_date()` is the one definition of today.** `SELECT (now() AT TIME ZONE 'America/New_York')::date`, `STABLE` because it reads the clock. `v_positions` adopts it, which fixes `days_held` and `exit_signal_timeout` over-counting by one session every evening.

**Consequences.**

`v_screen` keeps its `next_open` grain and is now correctly config-scoped, so `handlers/screen.py` and the MCP `screen_signals` tool stop returning superseded-config rows. That is a behaviour change to a shared contract and it is a fix, not a regression: those rows were never supposed to be there.

The screener can now show signals *ahead* of bars — the poller writes today's events before that night's ingest. The status strip carries both dates rather than one.

**Rejected.**

*Widen `v_screen` to prefer `next_open` and fall back to `touch`.* Both kinds exist for backtested days, so it double-counts every historical row unless the fallback is written as a lateral per event. Achievable and harder to read than two views.

*Put the join in the route.* Considered, and it was the original lean. Rejected once the config-filter defect surfaced: the fix belonged in SQL either way, and having made one view correct there was no reason to put the second one somewhere else.

*Use `CURRENT_DATE` and set the database timezone to ET.* Moves the problem into cluster configuration, where nothing in the repository records it and a restored dump silently reverts it.

---

## 120. `v_chart` returns one row per bar; markers are arrays

**Date:** 2026-08-19. **Status:** Pinned. Applies ADR 119's three predicates to the last serving view missing them. Amends DESIGN §8.2's `v_chart` DDL.

**Context.**

DESIGN §8.2 introduces the view as "bars + indicators + event markers, **one row per bar**". Building `/ticker/[sym]` was the first time anything read it. Measured 2026-08-19 on TSM's last 400 sessions: **963 rows for 275 trading days.**

Four causes, three of them the ones ADR 119 had just found next door.

**No `config_hash` predicate.** The events join matched every sweep config, and there are **22** of them on `next_open`. A bar that ever produced an event joined once per config, so a chart would stack 22 candles and 22 markers on one date. `v_events` has always filtered config and ADR 119 fixed `v_screen`; this was the third and last serving view missing it.

**`entry_kind = 'next_open'`.** Only `cscan backtest` writes that kind, so markers stopped at 2026-08-13 while events had fired through 2026-08-18. A chart whose newest marker is five sessions old is not showing what fired.

**`AND e.is_cluster_head`.** The poller cannot cluster — ADR 054's gap window needs the whole session — so its rows carry NULL and a bare truth test drops every one of them.

**And one that is only a chart's problem: a bar can carry two events.** Measured, **116 dates** hold both a long and a short head under the live config. ADBE 2016-06-22 is `bb_lower_touch` (long) and `stoch_overbought` (short) on the same bar. Both fired. No predicate removes them, because removing either would be dropping a signal.

**Decision.**

The three predicates change to match `v_screen_live`: config-scoped, `entry_kind = 'touch'`, `is_cluster_head IS NOT FALSE`.

The marker columns become arrays — `event_ids`, `signal_types`, `sides` — aggregated in a `LEFT JOIN LATERAL`, and the bar stays one row. An aggregate with no `GROUP BY` returns exactly one row over zero input, so a bar with no events is one row of NULLs rather than a missing row.

`exit_date`, `exit_reason` and `net_ret` are **dropped**. They are per-event outcomes, and carrying per-event columns on a bar grain is the shape mismatch that produced the duplication. `v_events` has them keyed by event, and the ticker page reads it for the history table under the chart.

**Why the grain matters more here than on a table.** A duplicated row in a table is visible: you see the same ticker twice. A charting library indexes its series by time and keeps the last value for a duplicate key, silently. The 22x duplication would have rendered as a chart that looked entirely correct and drew whichever config's marker sorted last. That is the failure this view has to be structurally incapable of, not merely free of today.

**Consequences.**

The column change breaks no caller: grep across `capitalscan/`, `web/` and `db/` at the time of writing finds no consumer other than this session's ticker page.

The ticker page needs two queries where the plan assumed one — series from `v_chart`, outcomes from `v_events`. Measured at 9.7 ms for 275 bars with markers, against `events_config_hash_ticker_signal_date_signal_type_entry_kin_key`, so the second query is not the cost.

**Rejected.**

*Pick one event per bar with a deterministic ranking.* One line, and it drops a real signal on 116 dates while the chart still looks complete. The 116 are exactly the bars where both sides fired, which is the most interesting thing a bar can do.

*Keep the scalars and let the page deduplicate.* Puts the grain contract in TypeScript, where the next consumer will not know it exists. ADR 076 puts query logic in the view for this reason.

*A `jsonb` marker column.* One column instead of three and it reads well, but it takes every marker out of the type system and out of `\d v_chart`, which is where someone looks first.

---

## 121. The ticker chart pages its own history through an API route

**Date:** 2026-08-19. **Status:** Pinned. First application of ADR 076's "TypeScript API routes select from those views". Does not amend ADR 118.

**Context.**

`/ticker/[sym]` server-renders a fixed window — 252 sessions by default — and a chart is a thing people drag. Two complaints, both correct.

Dragging right ran off the end of the data into blank future, which reads as missing data rather than as the edge of the series. Dragging left stopped at the oldest server-rendered bar with nothing to say it had stopped.

The same shape, one axis over, in the event table: TSLA has **272 `touch` events** and the page rendered 40, so five of six were unreachable and nothing on the page said how deep the list went.

**Decision.**

Three API routes — `/api/chart`, `/api/events`, `/api/tickers` — each a `SELECT` against the same views the page reads, with a bound the page does not have.

**ADR 118 is unaffected.** It says MCP is for LLM callers and deterministic reads go straight to the views. These *are* deterministic reads going straight to the views; they run in the Next process, not through a handler. ADR 076 names this shape explicitly.

**The right edge is pinned, the left edge is not.** `rightOffset: 0` with `fixRightEdge` stops the scroll at the newest bar. `fixLeftEdge` stays off, because the left edge is where more history arrives, and pinning it would pin the thing that is supposed to move.

**Paging is `OFFSET`, not a keyset cursor.** A keyset is the right answer when the offset can reach the millions. This is one ticker's own history and the deepest in the database is a few hundred rows, so `OFFSET 200` on an index-ordered scan costs nothing and the two-column cursor costs a tuple comparison in the SQL and in the client, forever.

**The trigger is a negative logical `from`, not a positive threshold.**

This is the part worth recording. The common recipe for lazy-loading this library is `if (logicalRange.from < 10) loadMore()`. It is wrong for a chart that calls `fitContent()`: fitting puts the whole loaded array on screen, so `from` is 0 at rest and the test is true the moment the chart mounts. Measured in the network log — `?range=6m` fetched a full extra year before anyone touched it, which makes the range switch decorative.

A negative `from` means the viewport extends left of the first bar: the reader is looking at empty space where older data belongs. It cannot fire at rest, it needs no "has the user interacted yet" flag, and it costs a moment of blank before the page lands against a ~10 ms query.

**Consequences.**

The chart component became stateful: built once per mount, with the bar array in a ref rather than in state, because the scroll handler reads it every frame and a stale closure would page from the wrong cursor. Prepending shifts every logical index, so the visible range is captured before the repaint and restored by the shift — without that the chart jumps backwards under the cursor each time a page lands.

Three client components now exist where there was one. `test_boundary` asserts the list whole rather than counting, so a fourth is a decision someone makes deliberately.

Pages merge on **event id**, not on index. A concurrent write between two requests shifts every offset by one, and a duplicate React key is a silent rendering fault rather than an error.

**Rejected.**

*Server-render the whole history.* TSLA's 272 events is nothing; a ticker with fifteen years of daily bars and no range limit is 3,800 rows of chart data in the RSC payload on every navigation, for a reader who will look at one year.

*A "load more" button.* Honest and slower. The chart already has a continuous gesture — the drag — and a button would ask the reader to leave it.

*Infinite scroll on the screener too.* The screener is a one-day view (ADR 119); there is nothing below it to load.

---

## 122. Detection records trade-universe membership instead of being filtered by it

**Date:** 2026-08-19. **Status:** Pinned. Amends DESIGN §4.7 step 3. Does not amend ADR 001.

**Context.**

Building `/ticker/[sym]` made a ten-year-old behaviour visible for the first time. Pull up SMCI and the event history stops at **2010-03-24**, while the chart above it shows price clearing the upper band repeatedly through 2026. Measured on SMCI since 2024-01-01: **659 bars, 72 lower-band touches, 120 upper-band touches, 0 events.**

`run_events` skipped any bar where the ticker was outside the trade universe that day:

```python
# Step 3: skip if not in the trade universe.
if not core_universe.in_trade(universe_flags, ticker, bar_date):
    continue
```

SMCI has **never** been in the trade universe — 0 of 66 quarterly snapshots. It is `in_train`, which is why it has bars and indicators at all.

Two consequences, one obvious and one not.

**The ticker page is unusable for 481 of 622 names.** 141 tickers are in the trade universe now. The page exists to look at a ticker, and for the rest it showed a full price series under an empty history, which reads as a broken job rather than as a policy.

**The 2010 block is an artifact.** The earliest `universe` snapshot is 2010-03-31 and `core.universe.in_trade` returns `True` when no evaluation exists on or before the bar — the documented v1 fail-open simplification. So every bar before that date passed a filter that had nothing to evaluate. That is why 187 tickers have a dense block of 2010 Q1 events and nothing after, and why **17,919 events, 11.4% of the live config's `touch` rows across 512 tickers**, entered the training population under a vacuous check.

**Decision.**

Membership stops being a filter on detection and becomes a column on the detection. `events.in_trade`, stamped point-in-time from the same `universe_flags` lookup the skip used.

**A signal that fired is a fact about the ticker. Whether you would have traded it is a different fact.** Storing the second lets every consumer decide, instead of one decision being frozen into what the table is able to contain.

**Point-in-time, not current.** A name that left the trade universe in 2019 carries `true` on its 2015 events and `false` on its 2021 ones. Current membership lives in `v_universe` and answers a different question; only the stored flag lets a historical population be reconstructed from the table.

**Nothing else changes, and that is enforced rather than intended.** `cscan scan`, `cscan poll`, `wait_and_poll.ps1`, the screener, and every statistic keep exactly the population they had. The measured numbers must not move, so every read that decides a population carries the predicate.

**Consequences.**

*The guarantee moved from one place to eighteen, so it became a test.* Before this, `events` could not contain an out-of-trade row and no consumer needed a predicate. After it, every read widens by roughly 4.4x without one, and **nothing about the output looks wrong**: `cell_stats` returns more events per cell, `n_eff` rises, and every number stays internally consistent. `test_events_in_trade_filter.py` sweeps `jobs/`, `research/` and `handlers/` and fails on any read of `events` that neither filters nor appears on an allowlist with a stated reason — the `threshold_lint.KNOWN_EXCEPTIONS` pattern, including the test that every allowlist entry still describes something real.

*`jobs/compute.py::scan` was the trap.* Its docstring named this skip as the reason it accepted a `universe` argument without filtering on it. `cscan scan` would have started listing out-of-trade names on the first run after this change, silently. It now carries `e.in_trade` explicitly, and a test asserts it by name rather than leaving it to the sweep.

*`v_screen` and `v_screen_live` take the predicate too.* Both consumers already join `v_universe` and filter there, so this is defence in depth — but `v_universe` answers "in the universe now" and the column answers "in the universe on that bar", which is the right question for a historical row. `v_chart` and `v_events` deliberately do **not**: they are what the ticker page reads. A test asserts the negative, because adding the predicate there is the obvious thing to do and would undo this ADR entirely.

*The fail-open branch stays, and the 17,919 rows stay in `train`.* Closing it is a separate decision with its own blast radius — it would drop 11.4% of the training population and move every measured cell. Recorded in `RESULTS.md` with the number, not fixed here.

*Cost.* `events` grows by roughly 4.4x on the live config's `touch` rows. `ADD COLUMN ... NOT NULL DEFAULT true` is a catalog-only change on Postgres 11+, so the migration is instant on 13.5M rows, and `true` is not a guess: every pre-existing row was written by the gated path.

**Rejected.**

*A second table for the wider detections.* Zero risk to the eighteen consumers, and it makes "which one is authoritative" a question someone has to ask forever. The predicate plus a lint test buys the same safety without splitting the meaning of "an event".

*Gate on `in_train` instead of `in_trade`.* Narrower blast radius, and it just moves the same wall: the next name someone wants to look at is the one outside the train universe.

*Recompute the statistics over the wider population.* A different study, not a fix. ADR 001's two-universe split exists so what you look at is narrower than what you measure on; this ADR widens neither of those, it widens what is *recorded*.

---

## 123. The screener shows the poller's intraday reversal, marked as intraday

**Date:** 2026-08-19. **Status:** Pinned. Surfaces ADR 117's live judgement. Does not amend ADR 108, ADR 111, or ADR 117.

**Context.**

Two different things carry the word "reversal", and the screener could only ever see one of them.

`bear_close_above_upper` is **close-confirmed** (ADR 108, ADR 109): `open > close AND close >= bb_upper[t−1]`, resolvable only once the session ends. It reaches `events.signal_types_all` when `cscan events` runs that night.

`poll.py::reversal_state` is the **live analogue** (ADR 117): price above the band but below today's open, evaluated on every quote and written to `signal_reports.state_json->'bear_reversal'`.

`v_screen_live` joined `signal_reports` for `min(fired_at)` and never touched `state_json`. So during a session the poller's terminal printed `no reversal (+0.42 ATR vs open)` and the home page could say nothing at all. The badge appeared the following morning, about a session that had already closed.

Measured on OKE, 2026-08-18: open 96.54, low 96.40, close 97.07, prior `bb_upper` 95.62. The intraday window is (95.62, 96.54) and **the low sits inside it** — price was in reversal territory during the session. The close-confirmed flag is correctly false, because it closed at 97.07, back above its open. One bar, two honest answers.

**Decision.**

`v_screen_live` projects `rev_confirmed`, `rev_above_band`, `rev_open_gap_atr` and `rev_ts` from the newest `signal_reports` row for the event.

**The newest report, not the first.** `fired_at` keeps `min()` — when the signal was first detected — while the reversal takes the latest row, because it describes where price is *now* and the session's earliest quote is the least useful one. Two laterals, for exactly that reason.

**Three renderings, not two.** Close-confirmed is a solid badge. Live-confirmed is the same badge dashed and prefixed `live`. A row the poller evaluated and found *not* reversing renders its distance in ATR — muted, unbordered, no badge.

That third state is the whole point. ADR 117 chose to show every confluence and say how far each was from confirming rather than hide the near-misses, and a badge that appeared only on confirmation would quietly put that decision back.

**Close-confirmed wins when both exist.** It is a settled fact about a finished session; the poller's is a statement about a moment, and once the close has spoken the moment no longer matters.

**Consequences.**

`state_json ? 'bear_reversal'` guards the lateral. ADR 117 merged 2026-08-18 11:18 PT and the last poller run wrote at 08:34 PT, so **every existing report lacks the key**. Without the guard a missing key casts to NULL and renders as "not reversing", which is a claim the data does not support — the distinction between *evaluated and false* and *never evaluated* is the one this view has to preserve, and it is why presence is decided by `rev_ts` rather than by `rev_confirmed`.

The ticker page does not get this. Its chart is a history of closed sessions and its event history is close-confirmed outcomes; a live intraday judgement on that page would be the only thing on it that changed between refreshes.

`v_screen` is untouched. It is the `next_open` statistics grain and has no live half.

**Rejected.**

*One badge, whichever reversal is available.* Simpler, and it hides which kind of claim the reader is looking at. ADR 111 makes the close-confirmed one the actionable condition; a reader deciding on a short needs to know whether the badge in front of them is settled or provisional.

*Store the live judgement on `events`.* It would need a write per quote against a 13.5M-row table, and it is a property of a moment rather than of the event. `signal_reports` is already the per-quote record.

*Recompute the reversal in the view from `quotes_live` and `bars.open`.* Second implementation of a rule `core`/`jobs` already owns, and it would drift the first time `is_bear_reversal` changed. Invariant 2's reasoning applies to the live half too.

---

## 124. The screener is a record of the session, not a clustered sample

**Date:** 2026-08-19. **Status:** Pinned. Amends ADR 054's reach, not its rule. Amends ADR 119's `v_screen_live` predicate.

**Context.**

`v_screen_live` filtered `is_cluster_head IS NOT FALSE`. That predicate was correct intraday and wrong the next morning, and the gap between the two is visible to anyone watching.

The poller **cannot** cluster: ADR 054's gap window needs the whole session, which does not exist at 09:35. So its rows carry NULL, `IS NOT FALSE` admits them, and every fire is on the screener while the session runs. Overnight `cscan events` clusters, the repeats become `false`, and they disappear.

Measured on Thursday 2026-08-06: **19 confluence fires, 4 heads, 15 repeats.** A reader watching live saw 19 and came back the next morning to 4, with nothing on the page accounting for the other 15. The report that prompted this was "i remember having way more".

**Decision.**

The predicate leaves the view. `is_cluster_head` is still projected, so nothing is lost, and the screener shows every fire with repeats marked.

**ADR 054 is untouched.** Clustering exists so a name hugging a band for three weeks is not counted as fifteen independent observations — that reasoning is about *measurement*, and `v_screen`, `cell_stats`, `benchmarks` and the rest keep it. What this ADR says is narrower: **a feed is not a sample.** The screener answers "what happened today", and the second day of a cluster happened.

Two things fall out and both are improvements.

**The `v_universe` join goes too.** The screener query joined `v_universe` and filtered `u.in_trade`, which is `DISTINCT ON (ticker) ORDER BY as_of DESC` — membership *now*. So a historical row whose ticker had since left the universe was silently dropped. ADR 122 put point-in-time `in_trade` on the event itself, which answers the right question: was it tradeable *on that bar*. The join was redundant and worse.

**The neighbour and calendar queries take the same predicates.** A date the arrows or the calendar call populated must be populated under the filters the reader is using, or a click lands on an empty screen.

**Consequences.**

Row counts on historical dates rise. On 2026-08-18: 5 poller rows plus 3 repeats the nightly added, where before only the heads showed. That is the intended effect and it makes the page agree with the poller's own log.

**A poller CSV and the screener are still not comparable across a config change**, and this ADR does not fix that. Measured on 2026-08-05: the CSV records 30 confluences detected under `1835688bf7d760ba`; the live config finds 13 on the same bars, because ADR 110's `require_fast_agreement` refuses to call it a confluence when raw and smoothed %K differ by more than `fast_agreement_tol`. NUE that day was 99.1 against 81.8. Both records are honest; they answer questions asked under different rules.

**Rejected.**

*Keep heads-only and add a toggle, defaulting to heads.* The safe change, and it preserves the defect: a reader would still watch 19 become 4 overnight unless they knew to flip something. The default is the thing that was wrong.

*Cluster the poller's rows intraday.* Impossible without the session, which is ADR 054's own reasoning.

*Show heads and count the repeats in a badge.* Considered. It compresses well and it hides which ticker repeated, which is the part a reader wants when a name fires three times in a morning.

---

## 125. A migration carries its SQL as a literal, never as an import

**Date:** 2026-08-19. **Status:** Pinned. Corrects a pattern used by seven existing migrations.

**Context.**

`jobs/views.py` holds each view's DDL as a module constant, and migrations imported them:

```python
from capitalscan.jobs.views import V_SCREEN_LIVE_DDL

op.execute(V_SCREEN_LIVE_DDL)
```

That reads as DRY and is a latent break. **The constant is the current definition; a migration is a statement about one point in history.** The two are the same only until the next time the view changes.

ADR 122 added `events.in_trade` in `f2d16b47c093`. Four migrations that run *before* it had imported `V_SCREEN_LIVE_DDL`, and all four immediately began emitting `AND e.in_trade` against a table without the column. Every from-scratch replay died:

```
ProgrammingError: column e.in_trade does not exist
```

**It could not have been caught locally, and that is the important part.** A developer applies only the new migrations; the broken path is never taken. Only a full replay from an empty database hits it — which is precisely what CI does, and what a new deployment would do. It ran green on the developer machine and failed on the first CI run.

**Decision.**

A migration carries the SQL it emits as a **literal**, named `_*_AT_THIS_REVISION`. It may import from `jobs/views.py` only a constant whose name pins it to a superseded form — the existing `_PRE_115`, `_PRE_119`, `_PRE_120` convention — because those exist to record something that has already stopped changing.

`test_migrations_freeze_ddl.py` parses every migration's imports and refuses a live name. A second test asserts that anything named `_AT_THIS_REVISION` is `literal_eval`-able, so the name cannot be attached to a computed value and keep the defect.

**Applied to all seven**, not only the four that broke. The other three — `a3c8e15d40b7`, `c4a7e91b53d8`, `d7f4b91c26ea` — were the same defect waiting on the next edit to `v_ticker_state`, `v_chart`, or `v_positions`.

`d7f4b91c26ea` also called `serving_config_values()`, the live builder, to seed the settings row. Frozen to a literal dict for the same reason: a field added to `ExitParams` would change what a past migration inserts, and a field removed would make it insert a key the frozen upsert does not name.

**Consequences.**

The duplication is real and is the point. `views.py` and the migrations will diverge, and that is correct — one describes now, the others describe then.

**Verified by replay, not by reading.** A scratch database, `alembic upgrade head`, and an md5 over `pg_get_viewdef` for every view compared against production: `fac6d6b13ea438277600a88f8d6dfc0e` both ways. Then `downgrade -4` and back up, same digest.

That comparison is worth keeping as a habit. It is the only check that proves the chain reproduces the live schema, and no amount of reading a migration establishes it.

**Rejected.**

*Version the constants in `views.py` — `V_SCREEN_LIVE_DDL_V3`, `_V4`.* Keeps them in one file and puts the history somewhere nobody reads it. It also leaves the trap intact: the unversioned name still exists and is still importable.

*A CI step that replays migrations from empty.* Worth adding on its own merits and does not replace this. It catches the failure; the test catches the *cause*, names the file, and says what to do.

*Generate migrations from a schema differ.* A larger change, and it does not address this: a generated migration that referenced a live constant would have exactly the same problem.

---

## 126. `v_stats` projects `arm`

**Date:** 2026-08-19. **Status:** Pinned. Closes a gap ADR 105 opened.

**Context.**

`v_stats` predates `cell_stats.arm`. ADR 105 added the column to separate a *measured* arm from a *recommended* one; the view was written before that and DESIGN §8.2's DDL still omitted it.

So the serving surface for statistics could not express the one predicate that keeps the control and benchmark arms out of a rate.

**Nothing caught it because every path that mattered carried its own copy of the filter.** `v_screen` and `v_screen_live` join `cell_stats` directly and pin `arm = 'signal'` themselves, so the view nobody had queried yet was the only one missing it.

**Found by running the page.** `web/lib/screen.ts` filters `arm = 'signal'` on `v_stats`, so every `?stats=1` request returned `column "arm" does not exist` and rendered the error state. **The screener's statistics toggle had been broken since Session 17 shipped** — `states.test.tsx` covers the component with a `CellStats` fixture and never runs the query behind it, which is exactly why a fixture test is not a substitute for one round trip against the real view.

It surfaced now rather than later because `/research` needs the same predicate for its cell grid.

**Decision.**

`arm` is projected, positioned with the other grain columns rather than appended.

`live.test.ts` gains a round trip: `screen({ withStats: true })` against the live view, asserting that a returned cell is either suppressed with a reason or carries `n_eff`, both interval bounds, and a q-value — invariant 8 checked against the database rather than against a fixture.

**Consequences.**

`DROP`/`CREATE` rather than `CREATE OR REPLACE`, which cannot insert a column mid-list.

The lesson generalises and is worth stating: a view is only as tested as its callers, and a caller that is tested against a fixture tests nothing about the view. Every serving view now has at least one live-database assertion.

---

## 127. The poller clock is timezone-aware

**Date:** 2026-08-19. **Status:** Pinned.

**Context.**

`poll.py::_now_et` returned a **naive** datetime holding ET wall clock. It is written to `signal_reports.fired_at` and `quotes_live.ts`, both `timestamptz` on a database running `Etc/UTC`, so Postgres read the naive value as UTC and stored an offset it never had. Every poller timestamp landed four hours early, five under EST.

One moment, two tables, measured 2026-08-13:

    runs.started_at          13:30:41+00   (SQL wrote it: correct)
    signal_reports.fired_at  09:30:43+00   (the poller wrote it)

Two seconds apart in reality, four hours apart in storage. On the screener a 09:30 market open rendered as **05:30**, which is how it was noticed.

`wait_and_poll.ps1` compensated with a three-step conversion — strip the false UTC label, reinterpret as ET, convert to Pacific — so **its CSV was correct while the page was not**. Its own comment said: *"delete this chain if `_now_et` is fixed to return an aware datetime; it becomes wrong the moment the stored data is right."*

**Decision.**

`return datetime.now(ZoneInfo("America/New_York"))`.

The manual offset arithmetic goes with it. `time.daylight` is true when a zone *observes* DST at all, not when DST is *in effect*, so `et_offset = -4 if time.daylight else -5` was an hour wrong every January in any DST-observing zone.

**The three changes are coupled and must land together**: the clock, the backfill of stored rows, and the script's chain. Fixing any one alone moves the operator's CSV four hours. This was briefly committed apart and reverted before it bit — nothing broke only because PowerShell had read the script at startup.

**Consequences.**

`scripts/backfill_poller_timestamps.py` corrected **1,752 rows** — 876 `signal_reports`, 876 `quotes_live`. It refuses to write while a poll run is `running`, because it cannot tell an uncorrected row from a correct one; the dry run is not blocked, since a plan you cannot see until the moment of applying it is a plan nobody reads.

Verified from both consumers afterwards: the CSV query reads `06:30:40 PT` and the screener reads `09:41` ET for the same session.

**It broke the scheduler, correctly.** `scheduled_runs._scheduled_for` compared the now-aware value against a naive `datetime.combine` and the poller died on its first tick with `can't compare offset-naive and offset-aware datetimes`. That is the failure worth having — the alternative is a naive comparison silently treating ET as UTC, which is this bug one module over. Every candidate now inherits `as_of`'s tzinfo; a naive caller is unaffected.

---

## 128. Today's session is a candle in its own table

**Date:** 2026-08-19. **Status:** Pinned. Adds `bars_live`. Does not amend invariant 3 — it exists to keep it.

**Context.**

The ticker chart stopped at yesterday's close, because `bars` gains today's row only after the nightly ingest.

**The data was already being fetched and thrown away, twice.** `fetch_quotes` calls Yahoo's batch quote endpoint with `params={"symbols": ...}` and **no field restriction**, so every response carries `regularMarketDayHigh`, `regularMarketDayLow` and `regularMarketVolume`. `_QUOTE_COLUMNS` kept four fields and dropped the rest at parse time. Then `quotes_live` rows were written **inside the breach loop**, so only a ticker that fired got one at all — measured 2026-08-19, 128 rows across 86 tickers, at most 2 per ticker.

So a live candle needed no new data source and no new request. It needed the parser to stop discarding, and the writer to run before the filter.

**Decision.**

`bars_live`: one row per `(ticker, session_date)`, upserted every tick.

**A separate table, and that is the entire design.** The obvious place is a partial row in `bars`, and it would be a silent look-ahead bug. `cscan indicators` computes on whatever is in `bars`; a partial row gets an indicator row; `run_events` and `poll` read the latest indicator *strictly before* the bar — so today's unfinished values become tomorrow's t−1. Every band would tighten around a price that had not finished happening, every stochastic would read a close that was still moving, and **nothing would raise**.

**Rejected: an `is_partial` flag on `bars`.** Smaller, and it needs eighteen readers to carry a predicate that fails silently when one forgets. ADR 122 is the cautionary case — that guarantee moved from one place to eighteen and needed a lint test to hold it. A separate table needs no predicate anywhere.

**One row per session, not a tape.** Yahoo's `regularMarketDayHigh`/`Low` are cumulative session extremes rather than interval values, so each tick overwrites with strictly better information. Nothing accumulates, nothing reconstructs a gap: a poller down for an hour still writes the correct session high on its next quote. ~141 rows a day instead of ~11,000.

**`close` is `NOT NULL`, everything else nullable.** `close` is the current price and a row without one describes nothing. A pre-market quote can carry a price and no high, and invariant 4 says absent stays absent — a high defaulted to the price would assert a range that never happened.

**Consequences.**

The chart appends the partial candle in the data layer rather than unioning it into `v_chart`. The view joins `indicators`, so a row with no indicator row would arrive with null bands that read as a data gap rather than an open session; and keeping the join out of SQL keeps `bars_live` invisible to anything that computes an indicator.

It renders **hollow** — transparent body, coloured border — as a second candlestick series, because body colour is per point in `lightweight-charts` while border and wick styling is a series option. Its bands and stochastic are null and the lines simply stop at yesterday. That is correct rather than missing: yesterday's bands are exactly what a live signal compares against.

Across the nightly handover both rows exist for a moment. The closed bar wins — it is settled and it carries indicators.

`test_bars_live_isolation.py` holds the separation: no module under `core/` or `research/` may name `bars_live`, only `poll.py` and `views.py` may under `jobs/`, and the poller's `db_io.upsert` targets are parsed to assert `bars` is not among them.

**A second bug fell out of the same work.** ADR 127 made `_now_et` aware, and `scheduled_runs._scheduled_for` compared it against a naive `datetime.combine` — the poller died on its first tick with `can't compare offset-naive and offset-aware datetimes`. That is the right failure: the alternative is a naive comparison silently treating an ET wall clock as UTC, which is the four-hour bug ADR 127 had just fixed, reappearing one module over. Every candidate now inherits `as_of`'s tzinfo, and a naive caller still works unchanged.

---

## 129. `in_trade` fails closed: no universe evaluation means not tradeable

**Date:** 2026-08-19. **Status:** Accepted, not yet executed. Closes ADR 122's open item. Amends `core/universe.py`.

**Context.**

`core.universe.in_trade` returns `True` when no universe evaluation exists on or before the bar — the documented v1 simplification, so `run_events` worked before `run_universe` had ever run for a name.

**It is not only the pre-2010 window, which is how it was first measured and reported.** The check is per *ticker*: a name with no snapshot on or before a given bar fails open on that bar, so a ticker that entered the universe late fails open across all its earlier history. Measured on the live config's `touch` slice:

| Split | Events | Tickers | Range |
|---|---|---|---|
| train | **18,805** | 566 | 2010-01-04 → 2021-09-23 |
| validate | 45 | 3 | 2022-02-18 → 2023-12-29 |
| holdout | 35 | 3 | 2024-09-13 → 2025-03-21 |

18,805 of 158,156 in-trade events is **11.9% of the training population**. An earlier note recorded 17,919 and said validate and holdout were clean; both were artifacts of measuring only `signal_date < 2010-03-31`.

Across every config and entry kind the same predicate covers **1,672,092 rows**.

**Decision.**

Fail closed. No evaluation on or before the bar means not tradeable.

**Rationale, in the user's words: "why train on tickers I'm not trading".** The training population is supposed to be the trade universe; a name admitted because the universe job had not reached it yet is in the sample by accident of scheduling, not by criteria.

**ADR 122 makes this cheap.** Membership is now *recorded* on the event rather than *filtering* detection, so flipping the default changes a stamp rather than deleting rows. The 18,885 events stay in the table with `in_trade = false`, and every statistical consumer already carries the predicate that excludes them (ADR 122, `test_events_in_trade_filter.py`). Nothing needs a new filter and nothing is destroyed — the events remain visible on the ticker page, which is what ADR 122 built.

**Consequences.**

**Every measured cell moves, on all three splits.** `cell_stats`, `benchmarks`, `rho`, `peak_labels` and `reachability` all re-derive from a population 11.9% smaller on train. ADR 112's result — zero cells surviving FDR correction — must be re-established rather than assumed; it is likely to hold and is not entitled to.

**Holdout is touched, and that needs care.** 35 events across 3 tickers. Holdout is evaluated once and published whatever it says (ADR 019/033); re-stamping is a change to the *population definition* rather than a look at the data, which is legitimate, but it must happen before any holdout evaluation rather than after.

**Execution.** Change the fallback in `core/universe.py`, then re-run `cscan events` for the full window — roughly three hours, and it must not overlap the poller. Then `cscan cell-stats` and the benchmark arms. The `cell_stats` digest is expected to move; that is the point, and it should be recorded before and after.

**Rejected.**

*`UPDATE events SET in_trade = false WHERE ...`.* Same end state in seconds, and it makes the stored value disagree with what the code would derive. The next rebuild would silently revert it. Re-deriving is slower and is the only version that stays true.

*Keep failing open and document it.* What ADR 122 did, as a holding position. The user's reasoning retires it: a training population that includes names outside the trade criteria measures something other than the strategy.

---

## 130. The chat route holds the tool loop, and holds nothing else

**Date:** 2026-08-19. **Status:** Pinned. Implements ADR 118 for `/chat`. Does not amend ADR 070 — no Python runs in the request path.

**Context.**

ADR 118 settled where `/chat` reads from: the MCP server, which calls the handlers, which validate. That leaves the harder question, which is what the route is allowed to *hold*. A chat route is a natural place to accumulate things: a copy of the tool schemas so the model can be given them, a system prompt string, a parse of the tool result so the answer can be shaped, a rounding helper so a rate reads as a percentage. Each is one line and each is a second copy of a contract that already exists.

**Decision.**

Four things the route does not hold, each with the thing that would otherwise drift.

**No tool schemas.** They are read from the server on every request via `listTools`. `mcp/tools.py::SplitArg` has two members and `holdout` is not one of them; a copy in TypeScript would be a second contract, and the way a copy fails is that it keeps working after the original changes. `test_mcp_schemas.py` already asserts the schema is generated from `core.types.SignalType` — reading it at runtime extends that guarantee to the web layer for free.

**No prompt text.** `lib/prompt.ts` reads `docs/SYSTEM_PROMPT.md` and extracts the fenced block under `## The prompt`. The document is where the reasoning behind each rule lives, and Session 18.3 requires the prompt's changes to be reviewable — which holds only while there is one text. The loader **refuses to start** on a prompt that no longer names ADR 112's result, whitespace-normalised so a reflowed paragraph does not read as a deletion. Gate item 6 is enforced rather than checked.

**No parse of a tool result.** `contentToText` joins the server's text blocks and nothing else touches the payload. It reaches the model byte-identical, which is how `n_eff`, the interval, and the q-value survive: not by being carried carefully, but by never being read. A `JSON.parse` round trip would narrow a `numeric` the database stores with more precision than a double holds — the same reason `lib/db.ts` has one `num()` rather than a `parseFloat` per component. A test asserts the module never calls `JSON.parse`, over source with comments stripped, because the comment explaining the rule failed the test checking it.

**No arithmetic, and no arithmetic to reach for.** DESIGN §10.2 forbids the model computing; the loop has no calculator to offer and the handlers return finished numbers.

**Conversation state across a request boundary is text only.** `sanitizeHistory` drops every block that is not a plain string and every role that is not user or assistant. Tool results exist inside one call to `runTurn` and nowhere else, so a browser cannot post a fabricated `tool_result` and have it read with a tool's authority. This is a security property rather than a tidiness one, and it costs the model its tool context between turns — the right trade, because the alternative is trusting the client with the one thing on the page that carries the handlers' guarantee.

**A tool budget of eight per turn, with a documented ending.** At the limit the tools are withdrawn — one final turn with `tool_choice: none` — rather than the request being cut off. The model answers from what it has or says it cannot; both are honest, and neither requires it to invent the fetch it did not get. Every `tool_use` block still receives a `tool_result`, because the API rejects the next request otherwise, and the refusal in that slot names the limit and says *do not estimate the missing number*. The transcript says so too: a reader who cannot see that an answer stopped early has no way to tell it from one that was complete.

**Consequences.**

`tests/boundary.test.ts` gained a carve-out. Session 17's rule was "no web module calls the MCP server", correct while no LLM caller existed; ADR 118 always had two halves and only one was testable. Six files are now exempt, listed by name rather than matched by directory, and the exemption is **asserted from both sides** — a test checks that `lib/mcp.ts` still reaches the server, so deleting the client and querying Postgres from `/chat` cannot leave the suite green by simply not using the exemption.

**A duplicate key in `.env.local` broke this before any of it ran.** The file assigns `MCP_BEARER_TOKEN` twice with different values. `python-dotenv` takes the last, so `cscan mcp serve` came up on one token; `next.config.ts` took the first and skipped every later line for that key, so `/chat` presented the other and got a flat 401 — which the MCP SDK surfaces as a transport failure, reading like a server that is down. Both readers were behaving correctly and neither said the file was ambiguous. The parser moved to `lib/env.ts` (testable, which a config file is not), now resolves last-wins to match `python-dotenv` exactly, and prints the duplicated keys at startup. The process environment still wins over the whole file, so an injected secret is never overwritten.

**Live verification is opt-in, in `tests/mcp.live.test.ts`.** Fakes cover the loop; they cannot show that the generated schemas are ones a model can be given, or that a holdout request raises rather than merely being absent from a `Literal`. Six assertions against a running server, skipped unless `MCP_LIVE=1` so CI stays hermetic. Writing it found that `get_stats` refuses `target_pct=3` and names the four measured values — the handler validating, which is the layer this whole ADR exists to avoid duplicating.

---

## 131. What moves during a session is polled by the client, not re-rendered by the server

**Date:** 2026-08-19. **Status:** Pinned. Completes ADR 128.

**Context.**

ADR 128 put today's session in `bars_live` and drew it on the chart. It rendered correctly and then never changed again.

Every page in this app is a server component with `dynamic = "force-dynamic"`, which means *rendered per request* and not *kept current*. The poller rewrites `bars_live` and `quotes_live` every five minutes; a tab left open all session showed a candle and a live price that were both right when they were drawn and progressively wronger after, **with nothing on screen saying which**. Reported by the user, 2026-08-19: "I don't think the live prices are updating properly in the graph view."

That is the worst shape of stale. `meta.stalenessDays` exists because a database that stopped being updated has to say so; a number that is 40 minutes behind and looks identical to one that is current says nothing at all.

**Decision.**

`GET /api/live?sym=&bar=` returns today's partial candle and the last quote. Two client components poll it every 45 seconds and update in place.

**One endpoint for both, because they must move together.** Refreshing the candle alone would put a close on the chart that disagrees with the number printed above it, and two numbers that disagree read as broken data rather than as a race between two fetches. Two numbers stale in agreement are merely old.

**45 seconds against a five-minute write.** Deliberately faster than the writer rather than matched to it: matching would put the worst-case age at ten minutes. The cost is a primary-key lookup on a 139-row table.

**Only while the tab is visible**, with an immediate refresh on `visibilitychange`. A backgrounded tab polling forever is a request every 45 seconds against a database `cscan backtest` also wants (ADR 039), and returning to the tab is then current rather than up to a poll behind.

**`update()` on the two series that carry it, not a repaint.** `setData` across eight series to move one candle rebuilds the price scale on every tick, and the reader is usually mid-drag somewhere else on the chart.

**Rejected: `revalidate` on the route.** It re-renders the whole page — the chart remounts, the loaded history is discarded, and a reader who dragged back to 2019 is returned to today every 45 seconds. The stale thing is one candle and one number; re-rendering an event table and a 1,300-bar series to move them is the wrong unit.

**Rejected: a websocket or SSE push.** The write cycle is five minutes. A push channel would hold a connection per open tab to deliver twelve messages an hour, and the failure mode of a dropped socket is silence, which is the bug being fixed.

**Consequences.**

`LivePrice` is a new client component, and the ticker page's client boundary is now six files rather than four. That list is asserted whole in `boundary.test.ts` so adding one stays a decision.

The chart's footer says **when** it last re-read, in the accent colour. That line is the actual fix. Polling makes the number current; the timestamp is what makes a *failed* poll legible — the price holds at the last good value and the clock beside it stops advancing, which is an honest report rather than a frozen number pretending to be live.

`liveBar` was extracted from `chart()` so the first paint and every refresh return the same shape from the same query. A second read written separately is a second thing to keep in agreement, which is how the header and the candle would have started disagreeing.

`quotes_live` is still written inside the poller's breach loop, so `quote` is null for most tickers and the header simply omits the live price. ADR 128 fixed exactly this for bars and not for quotes. It is a two-line change to `_write_live_bars` and it is not made here, because it needs a poller restart and the poller is running.

---

## 132. The caller names the grain; the default is the compatible one

**Date:** 2026-08-19. **Status:** Pinned. Closes backlog item 2. Amends no ADR — `GRID_ENTRY_KIND` is unchanged.

**Context.**

`/chat` answered "what fired today" with **2026-08-13** while the poller had already recorded 63 events on 2026-08-19. The model named the date it used, so the answer was honest; it was still the wrong answer to the question.

`handlers/screen.py` read `v_screen` unconditionally. That view is `entry_kind = 'next_open'` and only `cscan backtest` writes it, so it ends at the last backtest. `v_screen_live` is the `touch` grain the poller writes continuously and reaches the current session. The screener has a `trails bars by N` badge for exactly this gap; a chat route has no layout to put one in.

**Decision.**

`screen_signals` takes `grain`, one of `next_open` or `touch`, defaulting to `next_open`.

**The default is the compatible one, not the most recent one.** MCP clients outside this repository call this handler. A default that silently moved them to a different entry timing would change every outcome they had already reported, and would do it without an error anywhere. The caller who wants today says so.

**The view is a dict lookup keyed by a parsed enum, never interpolated.** `_BASE` is a format string with a `{view}` hole, which is the shape that would be an injection site if caller input reached it. `parse_grain` runs first and only two keys exist; a test passes `grain="v_screen; DROP TABLE events"` through the argument and asserts the refusal.

**Rejected: switching the default to `touch`.** It answers "what fired today" correctly and answers "what did this historically do" against a population no statistic was computed on.

**Rejected: a freshness badge in the tool result.** It puts the fix in the model's reading of a field rather than in the query, and `meta` already carries staleness — which describes the *database*, not the feed, and was correct throughout the bug.

**What was checked and turned out to be a non-issue.** The stated risk was that `touch` rows would pair with statistics measured on `next_open`. `v_screen_live` already joins `cell_stats` on the literal `entry_kind = 'next_open'`, deliberately and documented, because those are the only cells measured. A live row's statistics describe what that *kind* of setup historically did, identically on both grains. Now asserted by test rather than assumed.

**Consequences.**

`v_screen_live` gained `bb_pctb` (migration `c1f7d92a6b45`) — the one column that differed between the two feeds. A handler whose row shape changes with the grain would be two contracts wearing one name.

The MCP tool description states the tradeoff, because the model is the caller most likely to want `touch` and least able to discover it: *"`grain` decides how recent the feed is, and the default is not the most recent one."*

---

## 133. The ticker history reads a grain that is defined for every signal type

**Date:** 2026-08-19. **Status:** Pinned. Adds `v_ticker_events`.

**Context.**

Reported by the user: old events, horizon long past, still showing a blank entry and exit. Measured across in-trade cluster heads at the `touch` grain:

```
stoch_overbought  11,780 rows  11,780 with no entry
stoch_oversold     7,438 rows   7,438 with no entry
bb_upper_touch     8,876 rows       0 with no entry
confluence_low     1,377 rows       0 with no entry
```

19,218 of 41,065 — **47%** — and every one a stochastic signal.

**Not a data fault.** A `touch` entry means *enter at the level you touched*. A stochastic threshold crossing has no level, so `touch_level` is NULL on every such row by construction, no entry price can be assigned, and no exit can follow. The same events carry complete outcomes at the other three grains, where entry does not need a band:

```
AMZN 2024-12-31 stoch_oversold
  next_open  entry 2025-01-02 @ 222.0966  exit 2025-01-10 @ 218.94  timeout  −1.48%
  touch      —                             —                         —        —
```

The page read a grain undefined for two of the seven signal types and rendered the undefined half as an em-dash — indistinguishable from data that should be there and is not.

**Decision.**

`v_ticker_events`: `next_open` rows, union the `touch` rows that have no `next_open` sibling.

`next_open` is `GRID_ENTRY_KIND`, the grain every Phase 4 statistic used, so the history's outcomes now match the numbers the screener quotes. That closes the "same event, two entries, two outcomes" wart the previous code apologised for in a comment.

The union adds back the poller's fires from sessions `cscan backtest` has not reached — 246 of 41,065. Reading `next_open` alone would drop today's fires off the page, which is the row a reader most wants.

**Marker alignment survives.** `v_chart` marks bars at `entry_kind = 'touch' AND is_cluster_head IS NOT FALSE`, and `(config_hash, ticker, signal_date, signal_type, entry_kind)` is the natural key — so every historical touch row has an exact sibling and a marker with no history row under it stays impossible.

**Three states, and the first cut got that wrong.**

`pending` initially meant "no `next_open` sibling", which counted **47,310** rows where it should have counted 246. The other 179,286 are `in_trade = false`: events ADR 122 records so they stay visible here, and that the backtest deliberately never measures. Labelling those "not yet backtested" promises a number that is never coming — a different lie from the blank it replaced, but still a lie.

Corrected in `a4b8f2e619c3` twenty minutes after `a8d3e5c17f92` applied. `pending` is `in_trade AND no sibling`; `in_trade` is projected beside it; the page distinguishes **measured**, **not backtested**, and **outside universe**.

**Found by verification, not by a test.** The count after applying was 47,310 against an estimate of 246, and the two orders of magnitude were the whole signal. Nothing in the suite would have caught it: the view was valid, the join was right, and every row rendered.

**Consequences.**

78 in-trade rows still settle with no entry. 77 are the last-backtest boundary — the entry is the *next* open, which had not happened when the backtest ran — and self-heal. The one historical is AET 2018-11-29, acquired by CVS days later, where no next open ever existed. Both are correct and neither is worth a fourth state.

**Amended 2026-11-01: same rows, one scan (migration `c5d9e2a7b384`).** The decision above, `next_open` rows plus the `touch` rows with no `next_open` sibling, is unchanged. The view no longer spells it as a `UNION ALL`. The two branches never overlap, so the view is one scan filtered on `entry_kind = 'next_open' OR (entry_kind = 'touch' AND NOT EXISTS (sibling))`, with `pending` as a `CASE` on the same condition. The reason is the planner: Postgres does not carry an outer `ORDER BY ... LIMIT` into `UNION ALL` branches with their own `WHERE`, so the ticker page read every event a ticker had to show 40. Verified identical on research across the whole live generation (2,758,552 rows, id sum, 14 `pending`, 99 `touch`) before the migration was written. A full read of the view is slower for it (5 min 36 s on research), and nothing reads it without a ticker.

---

## 134. A live price exists only during the session

**Date:** 2026-08-19. **Status:** Pinned. Adds `market_is_open()`. Completes ADR 131.

**Context.**

Reported by the user: TSLA showed **349.58** as its live price at 15:25 PT against an official close of **351.12**.

```
bars_live  TSLA  last tick 15:55:46 ET  349.58
bars       TSLA  official close         351.12
now                          18:25 ET
```

The poller's final tick landed five minutes before the bell and TSLA moved $1.54 after it. `bars_live` was correct and the page was presenting a session snapshot two and a half hours after the session ended, with nothing on screen to say so.

ADR 131 fixed *staleness within* a session by polling. It did not ask what a live price means once there is no session, and the answer is that it means nothing: after 16:00 ET the poller stops, the row freezes, and the label keeps claiming currency the number no longer has.

**The date half was already handled and the clock half was not.** `market_date()` is the ET calendar date, so a weekend or holiday leaves `session_date = market_date()` unmatched and the price disappears by itself. A weekday evening matches — which is every evening, on every ticker.

**Decision.**

`market_is_open()`: ET `09:30 <= now < 16:00`. `live_price` is NULL outside it, on both surfaces.

**The bounds are the poller's**, `poll.py::MARKET_OPEN` and `MARKET_CLOSE`. They exist twice and cannot be shared — one is a Python `time` the poller compares against its own clock, one is SQL a view evaluates — so `test_market_hours.py` asserts they agree rather than trusting two literals to stay in step. That test also pins `AT TIME ZONE 'America/New_York'`: this machine runs on Pacific, and a missing cast would open the session at 06:30 local, which is a plausible-looking number wrong by three hours (ADR 127's failure, one module over).

**The close is exclusive and the open is not**, deliberately asymmetric with the poller's inclusive bounds. The poller may write one tick at 16:00:00 and that print belongs in the bar; a price *labelled live* may not outlast the session.

**`STABLE`, not `VOLATILE`.** Volatile re-evaluates per row, so one screener scan crossing 16:00:00 could give some rows a live price and others none.

**The candle keeps the row.** It is a real record of the session's OHLCV and remains the only representation of today until the nightly ingest writes the closed bar. Only the *price* goes, because "live" is a claim about now and OHLC is a claim about the day.

**Consequences.**

`live_price_ts` survives the guard, so a reader who wants to know when the last tick landed still can. What goes away is the number pretending to be current.

Both clients stop polling once the database reports the session closed. Nothing rewrites `bars_live` until tomorrow, so a timer left running is a query every 45 seconds for a row that cannot change for seventeen hours.

**Half-days are not modelled.** The market closes at 13:00 ET on roughly nine afternoons a year, and on those the live price stays visible for three hours after trading ends. Modelling them needs a holiday calendar carrying session lengths, which nothing here has. Recorded rather than silently accepted.

---

## 135. A universe evaluation must rest on data from inside the period it describes

**Date:** 2026-08-20. **Status:** Pinned. Gives `UniverseParams.rebalance_freq` its first consumer. Does not change `config_hash`.

**Context.**

`jobs.compute._latest_indicator_row` filtered `ts <= as_of` with **no lower bound**, so a ticker that stopped trading kept returning its final row for every later quarter and passed every criterion on frozen data.

AET (Aetna, acquired by CVS 2018-11-29):

```
as_of        in_trade  mcap  above_sma  slope  rel_return
2026-06-30      t        t       t        t        t      <- November 2018 data
2018-12-31      t        t       t        t        t
```

**31 consecutive quarters `in_trade` with no bars behind any of them.** The only ticker in that state, found while checking two backlog items that both turned out to be symptoms of it.

`QuarterNotEnded`'s docstring describes the *mirror* of this defect — an `as_of` in the future silently reading whatever the latest real data is — in the same file, about the same query, without noticing the past-facing version.

**Decision.**

An indicator row older than one rebalance period does not evaluate the quarter. `core.universe.evaluation_max_age_days` maps `rebalance_freq` to days; `_latest_indicator_row` gains `AND i.ts > :floor` and returns `None`, which already means "skip this ticker" — so an unevaluable name simply gets no row, which is what "we did not look" should always have meant.

**Derived from `rebalance_freq`, not declared as a new parameter.** That field existed in `core/config.py` since Session 9 and had **no consumer anywhere** until this ADR. A new `max_evaluation_staleness_days` would have been more explicit and would have changed `config_hash` (ADR 060), orphaning every measured row under the old hash and requiring ~8 hours of rebuild to re-key numbers that are provably identical.

**Provably identical, and this is the load-bearing claim: no event can change.** An event requires a bar; staleness means no bars; the two sets cannot intersect. Measured before the change at **0 rows**, so `events`, `cell_stats`, and ADR 112's result are untouched by construction rather than by luck.

`universe` has no `config_hash` column, so re-running it creates no ambiguous key. `benchmarks` does, and its rows *will* move — recorded below.

**One final quarter of membership is correct, not a rounding error.** AET's last bar is 2018-11-29; at `as_of` 2018-12-31 it traded inside the quarter and stays, and at 2019-03-31 it did not and drops. `core/arms.py` sells at the next rebalance rather than immediately, and this matches that rule exactly.

**Unknown frequencies raise.** A silent fallback would restore the unbounded behaviour this closes.

**Consequences.**

**The benchmark arms were the only thing actually harmed, and the harm was invisible.** `core/arms.py:588` selects `[t for t in members[i] if last_price.get(t, 0.0) > 0]`, and `last_price` persists once a price has been seen — so AET stayed a *priced* member and was **rebalanced into every quarter for seven years** at a frozen 2018 price. In an equal-weight book that is roughly 1/140th of capital that can neither gain nor lose, dragging every buy-and-hold and DCA measurement. `cscan stats benchmarks` must re-run, and this is a candidate explanation for the record-versus-database disagreement then open in `BACKLOG.md`. **It was not the explanation.** Re-measured 2026-08-20: the record and the database never disagreed — both figures were right and neither carried its `config_hash`. Recorded in `RESULTS.md`; the backlog item is closed and gone.

**`ArmWindow.delisted_on` is a dead field.** `research/benchmarks.py:195` selects `WHERE delisted_on IS NOT NULL` to resolve delisted positions, `arms.py:504` documents the mechanism in prose — and `delisted_on` is **read nowhere in the code and written nowhere in the tree**, so all 712 rows are NULL and the query returns zero every time. The mechanism was documented, plumbed, and never connected. This ADR does not fix that; it makes it redundant for the case that mattered. **Connected 2026-08-20**, after this ADR: `is_active` and `delisted_on` are derived from each ticker's `last_bar`, 18 names carry a date, and the sentence above stopped being true that day. `RESULTS.md` has the numbers.

---

## 136. No edge interval is stored, and the rate interval answers the question

**Date:** 2026-08-20. **Status:** Pinned. Rejects DESIGN 11.2's edge bar as specified. Closes the last open item in `BACKLOG.md` 5.

**Context.**

DESIGN 11.2 asks for edge rendered "as a bar with CI width, not a number". `cell_stats` stores `edge` as `p_hit - baseline` and a Wilson interval on `p_hit`. There is no interval on `edge`.

**Decision.**

Do not store one, and do not derive one.

**Deriving is the tempting half and it is wrong.** Differencing the two rates' bounds — `(ci_low - baseline, ci_high - baseline)` — treats the baseline as a constant. It is not: it is itself estimated, from the same ticker's own history, over a window that overlaps the cell's events. The two are positively correlated by construction, so a differenced interval is too wide by an unknown amount and its coverage is not 95% or anything else nameable. An interval whose coverage nobody can state is worse than no interval, because it will be read as one.

**Storing one is possible and buys nothing here.** It means a bootstrap over the clustered event set, a new column, a migration, and a full `cell_stats` recompute. The result would be an interval on a quantity that is already reported: `/research` draws the rate interval with the baseline marked *inside* it, so "does the edge exclude zero" is read directly as "does the baseline fall outside the interval".

**Verified rather than asserted, 2026-08-20**: across every reported cell on the live config, the baseline falls inside the rate interval — **48 of 48 on train, 28 of 28 on validate**. Zero cells separate from their baseline. The edge bar would have shown, for every cell, a bar crossing zero.

**Consequences.**

DESIGN 11.2's edge bar is not built. The rate interval with an inline baseline marker is the rendering, and `/research` already does this.

Revisit only if a cell ever separates from its baseline, at which point the width of that separation becomes a question worth a bootstrap. On the current data that question has no instances.

---

## 137. The served subset is three years, and ADR 053's sizing predates the chart

**Date:** 2026-08-20. **Status:** Pinned. Amends ADR 053's estimate, not its decision. Implements `cscan sync`.

**Context.**

ADR 053 sized the serving store at "roughly 200k rows, under 150MB" and justified it: *"The serving layer never queries a raw bar: the screener reads `events`, charts read roughly 45k indicator rows."*

That was true when written and has not been true since Session 17. `v_chart` reads `FROM bars`, because indicators cannot draw a candle. Measured 2026-08-20, full history:

```
events       1,452,564 rows   1027 MB
indicators   1,847,034 rows    745 MB
bars         1,847,034 rows    367 MB
reference data                  12 MB
                              --------
                              2,149 MB
```

**14x the estimate**, and 4.2x Neon's 512MB free tier. Three features landed after the estimate, each adding a multiple: the candlestick chart made `bars` a serving table, the chart's paging made indicators full-history rather than three years, and ADR 122 records out-of-trade events so the ticker page stays complete.

None of those were mistakes. The estimate simply describes a system that no longer exists.

**Confirmed against the live store, 2026-08-20.** The synced three-year
subset is **410MB, 80% of the 512MB free tier** — `pg_database_size` on
Neon, matching the estimate. A momentary reading of "5 GB" was misread and
briefly recorded here as a correction; it was wrong and is withdrawn. The
limit is 512MB and three years is a constraint, not a preference.

**80% is tight, and `run_sync` never deletes.** The cutoff bounds what is
*sent*, not what is *stored*, so rows that age past three years stay on
serving forever and the store grows with every nightly. See `BACKLOG.md`.

**Decision.**

`ServingParams.history_years = 3`. Measured against the free tier:

```
1 year   139 MB      3 years  393 MB      full  2,149 MB
2 years  266 MB      5 years  638 MB
```

Three fits with 23% headroom, covers every chart range through 1y and most of 2y, and spans the validate split (2022-2023) so `/research` is fully backed. The 5y range degrades by stopping early, which the chart already handles — it pages until the server returns nothing and marks the start of history.

**The cut is in dates, never in answers.** `cell_stats` and `benchmarks` ship whole because they are computed locally against full history. A reader of the deployed site sees fewer sessions on a chart; they never see a different hit rate. This is the property that makes a serving subset acceptable at all — the alternative, recomputing statistics from the subset, would publish numbers no local run could reproduce.

**`ServingParams` is not a `Config` field**, following `BaselineParams`. `jobs.config.config_hash` hashes `dataclasses.asdict(Config)`, so folding a deployment constant in would move the hash for every config already written to `events` in order to name a number the backtest never reads. Invariant 9 holds: the value is in `core/config.py` and `jobs/sync.py` contains no literals.

**Consequences.**

**One direction, always.** Local research is the source of truth; the cloud copy is derived and can be dropped and rebuilt at any time. That is what makes it safe to point a public site at.

**`DATABASE_URL_SERVING` unset raises rather than falling back.** Every other resolver here falls back to the research URL with a warning, which is correct for a read — the worst case is a developer reading local data. Here the worst case is a *write*: a sync that upserted the serving subset into the research store, on top of the rows it had just read.

**Upserts, never truncates, never deletes.** A truncate-and-reload leaves the site empty for the duration, and an interrupted one leaves it empty until the next run — a public page showing no signals is indistinguishable from a day when nothing fired. A row ageing past the cutoff stays until someone prunes it deliberately, because the alternative is a bug in the cutoff arithmetic silently emptying the served history.

**Amended 2026-11-18: "never deletes" now reads "never deletes by cutoff or by absence".** `sync.prune_serving` is the deliberate prune this paragraph leaves room for. It deletes only rows research itself deleted, by keys research records: a daily bar or indicator row at a `bar_rejects` reject research holds no row for, and a superseded slot event in the generation being synced (never a referenced or poller row). Nothing ageing past the cutoff and nothing merely absent from research is touched, so the reason above still holds. BACKLOG, "Serving holds rows research does not".

**Amended 2026-12-06 (ADR 215): the events prune also reads research's delete record.** A slot research emptied left no row to key on, so its serving rows stayed: 36,300 slots on 2026-12-06. `events_deleted`, written by a trigger on every delete, is the record. Still keyed on what research recorded, never on absence.

**The table list is written down, not discovered.** It came from `pg_depend` on the serving views, but a table appearing in a view is not consent to publish it: `bar_rejects`, `runs` and `quotes_live` are local diagnostics. Adding a table is a deliberate edit, asserted by test.

**`cscan sync --to-serving` is gone.** The stub carried that flag, implying a second destination that never existed — ADR 053 defines exactly one serving store. A flag whose only valid value is `true` is one that eventually gets passed `false`.

---

## 138. The deployment authenticates itself, and opening it is an explicit act

**Date:** 2026-08-20. **Status:** Pinned. Currently disabled by request — see below and `BACKLOG.md`.

**Context.**

`capitalscan.vercel.app` went up carrying the screener, the ticker page, `/research` and `/chat`. Vercel Authentication cannot protect a production URL on the Hobby plan — the API refuses outright:

```
invalid_sso_protection: Vercel Authentication is not available
on your plan for production deployments
```

Enabling it for `prod_deployment_urls_and_all_previews` gated only the immutable deployment URL. The two URLs anyone would actually use, `capitalscan.vercel.app` and the branch alias, stayed open. That is not a lockdown, and the alternative was $20/month for a plan whose other features this project does not use.

**Decision.**

HTTP Basic auth in `web/middleware.ts`, so the control sits where the hosting plan has no say.

**Middleware runs before any page, route handler or server component**, which is the property that matters: an unauthenticated request never reaches `lib/db.ts` and never opens a connection. Authentication that runs after the query has already paid for the thing it was protecting.

**It fails closed.** An unset `SITE_PASSWORD` returns 503, not 200. Treating "no password configured" as "no password required" turns a deployment that forgot a variable into a public one, silently — and that is the exact state this exists to prevent. The site locked itself the moment it first deployed and stayed locked until the variable existed, which is the correct default for a control whose absence is invisible.

**It matches every path**, with two exemptions: `/_next/static` and `/favicon.ico`, both immutable build assets containing no data. A matcher enumerating protected routes goes stale the day someone adds one, and the new route is the unprotected one. `/_next/image` is deliberately not exempt — it proxies arbitrary URLs.

**Comparison is constant-time and every failure is identical.** `===` returns as soon as two bytes differ, so rejection latency leaks how many leading characters were right. A different response for "wrong password" than for "no header" tells an attacker which half they got.

**Opening it is its own variable.** `SITE_AUTH_DISABLED=1`, and only that exact string — `0`, `true` and `yes` are refused, because a truthiness check would make `=0` mean "open", the opposite of what someone typing it intends. It is not "unset `SITE_PASSWORD` means open", because forgetting a password and deciding against one are different intents and only one of them is safe to infer.

**Consequences.**

**Currently disabled**, at the user's request, 2026-08-20: a deployment URL is hard to discover and the content is public market data plus one operator's own analysis — no PII, no credentials, no user model at all. `BACKLOG.md` carries the decision and its reasoning.

**The thing to re-check before that becomes permanent is `/api/chat`.** It spends Anthropic tokens per request and is harmless today only because it reaches MCP on `127.0.0.1` and fails *before* any model call — an open page, not an open wallet. If ADR 118's boundary ever moves, restore auth or carve that route out of the opt-out **in the same change**.

**38 tests**, and the ones that matter are not "a good password works". They are the failure modes: an unset secret, a route nobody remembered to list, six near-miss flag values, and a response that differs depending on why it failed. The route sweep walks `app/` rather than a written list, so a new page joins it automatically.

---

---

## 139. The screener links out to a stored chart, and the indicators live on someone else's server

**Date:** 2026-08-20. **Status:** Pinned.

**Context.**

Reading a signal against a third-party chart meant re-entering `20,2.0` and `14,3,3` by hand, per ticker, every time. None of this project's parameters are a charting site's defaults, so the chart a reader reached for by habit was drawn with the wrong windows unless they remembered to fix it.

StockCharts retired the inline chart-args format that used to encode overlays in a URL. `def/servlet/SC.web?c=TSLA,uu[...][pb20!b50]` now returns nothing, and no current parameter names an indicator. What does exist is their split between symbol and style: a ChartStyle is documented as "everything about a chart except its ticker symbol", stored server-side behind an opaque key.

Measured 2026-08-20: `s=DAL&id=p79286883726` renders DAL as candlesticks with `BB(20,2.0)` and `MA(200)`, over a `Full STO %K(14,3) %D(3)` panel carrying lines at 20/80, from a cookieless request, with no account on either side. Their "Reload with Link" button mints that key and is available to anonymous visitors — the paid feature is *saving* a chart to an account, which this does not use.

**Decision.**

`web/lib/stockcharts.ts` builds the URL. `OpenSelected` puts a checkbox on each screener row and opens the selected charts.

**The interaction is two clicks.** The first arms selection and the checkboxes appear; the second opens what is ticked (user's request). On the common visit nobody is selecting anything, so the default is one button and a table with no checkbox column. The column is always in the server-rendered markup and revealed by a class on the form, so arming costs a CSS state change rather than a re-render of every row — and `display: none` rather than `visibility` keeps a hidden checkbox out of the tab order.

**Candlesticks, stochastic below price** (user's request). Layout rather than measurement, so neither can disagree with a config value and neither is pinned by a test. `p18455069802` is the superseded id: OHLC bars, panel above.

**The chart id is a source constant, not an environment variable.** It decides which indicators a reader sees beside this project's signals, so changing it changes what the page claims and belongs in a diff someone reads. It also lets a test assert which settings are being pointed at.

**`p=D` is pinned rather than inherited.** The stored chart's period lives somewhere this project does not control. A chart that silently became weekly would draw 20-*week* bands beside a signal computed on 20 days.

**Class-share symbols are translated.** The database follows Yahoo and writes `BRK-B`; StockCharts writes `BRK/B`. Asking for `BRK-B` does not error — it returns a 305x176 "not found" image where a 990x664 chart should be. Two of 712 tickers, which is few enough to never notice.

**Consequences.**

**This is a reference to a row in someone else's database, and that is the real cost.** If the stored chart is edited or expires, every link keeps resolving and quietly draws the wrong indicators. There is no error to catch and nothing in this repo changes.

`stockcharts.test.ts` closes the half that is checkable: it reads `core/config.py` and fails if `bb_window`, `bb_std`, `stoch_window`, `stoch_smooth_k`, `stoch_smooth_d`, `stoch_oversold`, `stoch_overbought` or `sma_long` moves away from what the stored chart draws. Sweeping `bb_std` to 2.5 fails there rather than silently mismatching a reader's screen. The fix is to rebuild the chart and move the id, never to edit the expected numbers. The other half — the chart changing while the config holds — is unobservable from here and stays a manual check.

**The table stayed a server component.** The checkboxes are plain form inputs it renders; the client island wraps them without rendering the table, so `/` grew about 1 kB rather than shipping the screener to the browser.

**Browsers allow one `window.open` per gesture.** Opening six tabs opens one and drops five, which reads as a broken button rather than a browser policy, so the refused tickers fall back to ordinary links — a direct click is its own gesture. `noopener` is not passed as a window feature, because Chrome then returns `null` whether it succeeded or was blocked, and that return value is the only way to detect the block; `opener` is severed on the handle instead.

**The numbers will not match, and that is invariant 3.** The screener shows indicators at t-1, the row the signal compared against. StockCharts draws bar t. DAL on 2026-08-20 reads `82.57 / 88.65 / 94.72` on the screener and `82.32 - 88.60 - 94.89` on the chart. Both are right.


---

## 140. The nightly is authoritative for every grain, and the poller's observation is not an entry price

**Date:** 2026-08-20. **Status:** Pinned.

**Context.**

Three jobs write `events`, all upserting on `(config_hash, ticker, signal_date, signal_type, entry_kind)`. `run_backtest` owns `touch_5m`, `touch_30m` and `next_open`. `run_events` hardcodes `entry_kind='touch'` (`jobs/compute.py:721`). So does the poller. Two writers share one grain, and `entry_price` is in `_RUN_EVENTS_UPDATE_COLUMNS`, so the nightly rewrites it every time.

Ruling C4 sanctioned two jobs owning the same column on the grounds that both derive it from the same t-1 indicator row and therefore cannot disagree. That reasoning holds for `run_events` against `run_backtest`. It does not extend to the poller, which is a third writer that means something different by the word:

| Writer | `entry_price` |
|---|---|
| `run_events` | where a touch order **would have filled** — the band level, or the open when the bar gapped through it (`core/returns.py::entry_price_for`) |
| `poller` | what the price **was** when the breach was seen, from a five-minute quote |

A modelled fill and an observation, in one column. Measured on 2026-08-20: of 210 poller-reported touch rows across the history, **46 still carry a `poll` run_id and 164 have been reassigned to the nightly.**

**Decision.**

**The nightly is authoritative for every grain, including `touch`.** The poller's row is provisional — written mid-session against a partial bar, by a process that samples every five minutes — and it yields to the version computed from the completed session.

**The observation is not lost and is not an entry price.** It lives in `signal_reports.state_json -> 'live_price'`, alongside the bands and the open that produced the call, and in that session's `reports/poller/*.csv`, which is written before the nightly runs and never rewritten.

**A `NULL` here is honest.** `run_events` sets no entry price when `touch_level` is `None`, and a `stoch_oversold` signal has no band touch — 30 of that day's 80 rows. "Where would a touch order fill" has no answer for a signal that is not a touch. The poller had put a real observed price in that column, and replacing it with `NULL` is the column becoming correct, not data being lost.

**The objection, and why it does not change this.**

Raised by the user, and it is the right question: the detected price is closer to what you could actually transact. A notification arrives, you act, and you fill near the price that fired it — where filling at the exact band needs a resting limit order sitting at a level you chose in advance.

**The answer is that an entry price is a measurement input, not an execution record**, and the user reached it first: this column exists to train and evaluate, and nothing in the system places an order.

That settles it on reproducibility rather than on preference. ADR 060 and TESTS.md 3.3 require that the same config over the same database produce the same output, asserted by `test_identical_config_identical_output` and run with ordering randomisation on. A poller-sourced entry price is a network quote taken at a wall-clock instant on a five-minute sampling grid. It cannot be reconstructed from `bars` and a config, so it cannot be recomputed — rebuild the table tomorrow and the number is different or absent, with an unchanged `config_hash` asserting it is the same. That is the failure ADR 034's provenance guarantee exists to prevent, reached through a column nobody was watching.

The population makes the same point from the other side. Measurement runs over the full history, and the poller has existed for a few weeks of it — so an observed price is available for a rounding error's worth of rows and undefined for the rest. A field that is real when a background process happened to be running and null otherwise is not a variable a model can be trained on; the presence of the value would encode "was the workstation on that morning".

Three further things follow.

**A modelled series has to stay one model.** `touch` exists to be compared against `touch_5m`, `touch_30m` and `next_open` across the whole history. Observed prices exist only for days the poller ran. Letting them into the grain would make recent rows mean something different from every row before them, and the comparison the four grains exist for would quietly stop being valid.

**The model is not flattering, which was the worry.** Signed against each side, where positive means the modelled fill is the better price:

| Side | n | Model advantage |
|---|---|---|
| long | 24 | **+1.0 bps** |
| short | 26 | **−10.8 bps** |

Roughly neutral for longs and conservative for shorts, because a short fires *above* its band and the poller usually saw a better price than the band the model fills at. The gap between the two is not small — 14.3 bps on average and 107.8 at the extreme — but it does not run in the direction that would flatter a result. One session, 50 rows: enough to answer the worry, not enough to be a finding.

**And nothing measured reads it.** `GRID_ENTRY_KIND` is `next_open`. No cell, baseline or benchmark has ever consulted a touch-grain entry price.

**Consequences.**

**A `touch` row's `run_id` names the job that last wrote it, not the one that detected it.** Invariant 6 is satisfied — the row carries a `run_id` and a `git_sha` — but the provenance question "who saw this first" is answered by `signal_reports`, not by the event.

**Two places hold the live price**, and a reader has to know that. `state_json` is the durable one; the CSV is the convenient one.

**If the notification workflow is ever worth measuring, it needs its own entry kind.** `EntryKind.NOTIFIED`, filled at the price the poller saw plus a reaction delay, sitting beside the other four rather than redefining one of them. That is a real question — it is the only entry timing that describes what a person using this system actually does — and it is a Phase 6 question, not a reason to blur `touch` now.

**It would have to be modelled too**, for the reason above: a reaction delay applied to the bar, not a replayed quote. "The price a notified reader could have got" is computable from `bars` for every event in the history; "the price the poller saw" is not computable for any event before the poller existed. The first is an entry timing. The second is a log line.


---

## 141. The screener sorts in SQL over the whole day, and shows all of it

**Date:** 2026-08-20. **Status:** Pinned.

**Context.**

Two user requests on the same surface, and they turn out to be one decision.

The screener rendered at most `DEFAULT_LIMIT = 50` rows. Measured over 4,108 trading days: the largest day is **134 rows**, the mean 34, the 95th percentile 79. So the cap truncated roughly one day in twenty, and on 2026-08-20 the page said `Showing 50 of 85` while 35 rows sat unreachable behind a parameter nobody types.

Sorting had to decide where to run. In the browser it is instant and needs no round trip — and it would have sorted **the 50 rows the previous ordering happened to select**. "Sort by volume" would then return the heaviest of an arbitrary 50 rather than of 85: a wrong answer that renders perfectly, which is the failure this codebase spends most of its effort on.

**Decision.**

**Every row for the date renders.** `clampLimit(undefined)` returns `null`, which Postgres reads as `LIMIT ALL`. An explicit `?limit=` still works and is still clamped.

**ADR 074's 200-row cap is the MCP tool surface, not this page.** That ADR closes the seven tools' enums and bounds their `limit` argument; ADR 118 makes `/` a separate surface that selects from the views directly. `MAX_LIMIT` stays as the ceiling for a hand-typed parameter, and stops being a default.

**Sorting runs in `ORDER BY`, carried in the URL.** `?sort=volume&dir=desc`, the same mechanism as `?date=`, `?stats=1` and `?all=1`. It sorts before it limits, survives a refresh, and can be shared. Headers are links, so the table stays a server component and `/` grew from 2.65 kB to 2.68 kB.

**The sort key is a closed enum, and that is what makes the interpolation safe.** `feedSql` interpolates its `ORDER BY` — `boundary.test.ts` permits `${order}` by name — and the string it interpolates comes from `SORT_COLUMNS`, a frozen map of twelve entries. A request chooses a *key*; `isSortKey` uses `hasOwnProperty` and rejects everything else, including inherited properties like `constructor`. Nothing a caller sends reaches the query. This is ADR 074's closed-enum discipline applied to a different surface for the same reason.

**Signal order, specified by the user**: confluence above single conditions, band above stochastic, short side above long within each pair. `bear_close_above_upper` was not in that list and takes rank 0 — ADR 057 makes it the most specific type and ADR 111 makes the close-confirmed reversal the actionable short condition, so "high above low" puts it above `confluence_high`.

**Consequences.**

**An unsorted page is byte-identical to before.** No `?sort=` yields `DEFAULT_ORDER`, still confluence rank then `fired_at DESC` then ticker.

**`NULLS LAST` in both directions.** Postgres puts nulls first on `DESC`, which would open a descending sort with the rows that have no value — an absent close is not a large close. `s.ticker` is the tiebreaker everywhere, so equal values never reorder between two renders of the same data.

**Every control carries the sort.** The date arrows, the calendar, the statistics toggle and the confluence toggle all rebuild the URL; any one of them dropping `sort` would reorder the table as a side effect of an unrelated click, and a reader would read the new order as new data. A `clear sort` link appears once a sort is active, because otherwise a sort can be changed but never removed.

**Two columns are ambiguous and were chosen deliberately.** Bollinger is three numbers in one cell and sorts on `bb_lower`; the stochastic is two and sorts on `k_fast`, because ADR 110 makes the raw %K the trigger. Both say so in their `title`.

**The headers do not look like links.** Twelve underlined words above a dense table would be the loudest thing on the page, and the header row is chrome. They inherit the header's own type and colour; only a 7px caret marks the active column, in a fixed-width slot so switching columns does not shift the row.


---

## 142. Agreement means agreeing about the state, not being close

**Date:** 2026-08-20. **Status:** Pinned. Supersedes ADR 044's rule as the sole test. Forces a `config_hash` move and a full rebuild.

**Context.**

ADR 044 defined fast/full Stochastic agreement as a tolerance band: `|k_fast - k_full| <= fast_agreement_tol`, default 5. The user noticed it rejects a case it should accept — %K_fast 99 with %K_full 89 is 10 points apart, so no confluence fires, while both columns are deeply overbought and saying the same thing as loudly as they can.

The rule measures **numeric proximity**. The question it is asked is whether the two columns *agree the stochastic is extreme*. Those come apart in both directions:

| %K_fast | %K_full | Both overbought? | Fired before this ADR? |
|---|---|---|---|
| 99 | 89 | yes | **no** — 10 apart |
| 81 | 77 | no, 77 is not | **yes** — 4 apart |

Measured across the daily indicator history, 2026-08-20:

| | bars |
|---|---|
| both overbought, rejected by the tolerance | **216,298** |
| both oversold, rejected by the tolerance | **140,653** |
| fired anyway with %K_full *not* overbought | 14,728 |
| fired anyway with %K_full *not* oversold | 11,058 |

So the rule was refusing agreement roughly fifteen times more often than it was granting it to a disagreeing pair.

**Decision.**

A second limb, additive. The two columns agree when **either** is true:

1. `|k_fast - k_full| <= fast_agreement_tol` — ADR 044, untouched.
2. Both beyond the same threshold, at any distance apart.

**Additive was the user's requirement**: nothing that fired before this stops firing. The 14,728 + 11,058 rows in the table above still fire on limb 1. This ADR is about what was being missed, not about tightening what was not.

**The second limb reads a side, and that is the part worth pinning.** Proximity is symmetric and needs no direction; "both extreme" does. %K_fast 15 with %K_full 90 has both columns beyond a threshold and is the most opposed pair they can produce — a rule phrased without naming *which* threshold would read maximal disagreement as agreement and fire a confluence on it. `_fast_agrees` therefore takes the `Bound` the price is already being tested against, and `_types_fired` asks it once per side.

**`SignalParams.fast_agreement_both_extreme` is what moves `config_hash`.** The change itself is a comparison inside `core/signals.py`, and `jobs.config.config_hash` hashes `dataclasses.asdict(Config)` — a formula is not a field. Without the flag the hash would not have moved and the backtest would have overwritten 139,253 measured rows in place. This is the fourth time that trap has been reached: ADR 108 through a new enum member, ADR 109 through a changed formula, ADR 115 through a threshold in SQL, and now this. Setting the flag to `False` reconstructs every event measured before today.

**`UniverseParams.min_price` was deleted in the same commit.** Dead config since Session 9 — declared, resolvable, read nowhere. `BACKLOG.md` scheduled its removal for "the next change that moves `config_hash` for a reason that stands on its own", and this is that change. Market cap subsumes it: SBNY trades at $0.64 with a $0.03B cap and fails `crit_mcap` by three orders of magnitude.

`config_hash` moves `86e91448a65aa40b` -> **`bbc99a02ebdc999f`**.

**Consequences.**

**The row count does not change; the labels do.** `detect` returns one hit per side, the most specific type, so a bar that gains agreement is not a new event — its existing row is relabelled from `bb_upper_touch` to `confluence_high`, and `signal_types_all` and `signal_strength` move with it. 10,172 short and 6,606 long events are affected, which is **+59%** and **+71%** on the two confluence populations against an unchanged ~139,253 rows.

**ADR 112 must be re-measured and republished.** Its result — no cell survives FDR correction — was computed over a confluence population this change grows by roughly 60%. It may still hold. It may not. It gets published either way, which is the standing rule for this project's headline result.

**The Postgres GUC moves only after the backtest has written rows under the new hash.** `v_screen` and `compute.scan` both read `capitalscan.default_config_hash`, and pointing them at a config with no events yet returns an empty screener rather than an error — invariant 5b's deliberate behaviour, and the reason the order matters.

**Nine tests**, and the ones that carry the weight are not "99/89 now fires". They are the 15/90 case, which is the only thing separating this rule from one that fires on contradiction; the tolerance limb still firing alone; and the flag-off case, which is what keeps the superseded population reachable from a config rather than only from a database snapshot.


---

---

## 143. The universe is seeded from two sources, and the floor drops to $20B

**Date:** 2026-08-21. **Status:** Pinned. Moves `config_hash` to `f66729c7eda212a4`.

**Context.**

NBIS did not resolve on the screener. It is not excluded by a criterion -- it is Netherlands-domiciled, so it is not an S&P 500 constituent, so it never enters `tickers` and is never evaluated at all. Investigating that turned up something the docs had wrong: **the universe was already not S&P-500-only.** QQQ had been added by hand and was participating fully -- 5,280 bars, 66 universe evaluations, `in_trade` true at $289B, 29,343 events -- with market cap resolved through a Yahoo fallback that already served 68 tickers without a CIK.

So "S&P 500" described where the ticker list was *seeded*, not what the engine accepted. Index membership was enforced nowhere: the four criteria in `required_criteria` read price, SMA200, slope and relative return.

**Decision.**

**A second seed source.** `jobs/fetch/nasdaq.py` reads the exchange screener, which returns every listed security with a market cap in one request, and keeps those at or above `INGEST_MIN_MCAP_USD`. Measured 2026-08-21 across 4,193 listings: 158 clear $30B, 212 clear $20B, 336 clear $10B, 529 clear $5B, and rank #1000 sits at **$1.60B**. A "top 1000" rule and a market-cap floor are therefore not the same request, and the floor is the one that binds.

**The ingest floor is $5B and the trade floor is $20B, deliberately apart.** `min_mcap_usd` decides tradeability quarter by quarter from point-in-time shares and price; the ingest floor decides only which tickers are worth holding bars for. A name at $6B today may have been above $20B earlier in the window, and ingesting it is the only way those quarters can ever be measured. Equal floors would silently delete that history.

**`min_mcap_usd` 30e9 -> 20e9**, the third value ADR 014's threshold has taken.

**Preferred series, warrants and units are excluded.** The screener gives every security the *issuer's* market cap, so AGNC Investment appears seven times -- the common plus six depositary-preferred series, each reporting the same $10B+. 29 of 176 new names were this shape. BTSGU is the clearest case: a "Tangible Equity Unit" whose reported cap ($38.8B) exceeds its own common's ($11.8B). **Ordinary ADRs survive**, because ADR 011 admits non-US exposure through exactly those, and matching on "depositary" alone dropped all 16 of ARM, ARGX, BNTX and the rest on the first attempt.

**Consequences.**

**Survivorship is weakened, knowingly.** The S&P union is *complete* -- every historical member, including the failures -- which is what ADR 035 depends on. A current-listings snapshot is a list of things that survived, so a company worth $60B in 2013 and $400M now never enters and contributes nothing to 2013. The user accepted this, and the reasoning is worth recording because it is not merely a shrug: `crit_above_sma200` and `crit_sma200_slope` exclude names in structural decline, so a Cisco-2000 collapse leaves the trade universe as it falls rather than sitting in it; and the model is trained on percent returns rather than prices. The $5B ingest floor is the other mitigation -- it carries names currently *below* the trade floor precisely so the quarters when they were above it remain measurable.

**The expansion was inert until shares ran, and nothing said so.** `cscan universe` succeeded across 66 quarters with 296 rows carrying a NULL market cap -- every new ticker failing `crit_mcap` for want of `shares_outstanding`. No error, no warning, and the only tell was a count nobody prints by default. The order is: bars, indicators, **shares**, then universe.

**Scale after ingest**: 1,029 tickers (929 active, 316 tagged NASDAQ), 1,024,046 new daily bars from 2005-10-11, 58,213 share rows with 79 tickers served by the Yahoo fallback, `null_mcap` 296 -> 2, and **541 tickers ever `in_trade`** against 378 before.

**ORKA is excluded** (`is_active = false`, nothing deleted). Oruka Therapeutics reverse-merged into ARCA biopharma's listing, and Yahoo back-adjusts the whole history through the accumulated reverse splits: $1,632,960 in 2005 decaying smoothly to $30 by 2022. It caused a `numeric(12,6)` overflow that aborted a 34-ticker batch. No reject rule catches it -- `unexplained_split_like_move` looks for a jump, and a back-adjustment cascade is smooth at every consecutive pair.

**`UniverseParams.min_price` was deleted** in the same rebuild window (see ADR 142), dead config since Session 9. Note that a *live* `price_below_min` rule exists in the ingest rejects and fired 5,454 times on the new bars -- same idea, different layer, and unaffected.


## 144. The long side gets its own close-confirmed type, defined dormant

**Date:** 2026-08-21. **Status:** Pinned, **not enabled**. Mirrors ADR 108/109 onto the long side.

**Context.**

ADR 108 added `bear_close_above_upper` and ADR 109 corrected its band to bar *t*'s own:

```
open > close  AND  close >= bb_upper[t]
```

No bullish counterpart existed, and `core/cells.py` said so in a comment: "no bullish counterpart was requested and ADR 106 already rejects long/short symmetry as an assumption." One was requested on 2026-08-21.

**Decision.**

```
close > open  AND  close <= bb_lower[t]
```

A mirror in every respect that could otherwise drift: the same `bear_close_band_lag` field governs both, the same same-day band, the same `_breach` call, the same null-through-warmup treatment. Where the two differ it is only by `Bound` and by the direction of the open/close comparison.

**ADR 106 is not contradicted, and the distinction matters.** That ADR forbids *assuming* the two sides pay alike. Ranking them alike in `_SPECIFICITY`, and giving them matching labels, is a statement about how rows are named -- not about what they return. Nothing here asserts the sides are symmetric in outcome; measuring that is still the open question ADR 016 poses.

**It is defined and deliberately not enabled.** `SignalParams.enabled_signal_types` does not list it, so `enabled_types` never resolves it and `_types_fired` filters it out before it reaches a hit.

**This is ADR 108's trap, used on purpose.** `config_hash` is taken over `dataclasses.asdict(Config)`, and an enum member is not a field -- ADR 108 records that adding `BEAR_CLOSE_ABOVE_UPPER` did *not* move the hash, which was the defect that ADR forced into the open. Here the same property is the feature: the type could be written, tested and reviewed while a five-hour backtest ran under `f66729c7eda212a4`, without invalidating a row of it. Enabling it is a one-line config change that moves the hash deliberately and requires a rebuild.

**Consequences.**

**The signature probe was widened, and this is the session's most consequential edit.** `detect` now reads a sixth bar field. CLAUDE.md calls that probe "the real guarantee" and says never to widen it, so the justification is written into the test rather than left to review:

- The field is a **boolean whose causality was fully resolved in `core/indicators.py`** before `detect` saw the bar -- the category ADR 108 already admitted, not a new one.
- It is **structurally forced**: the flag compares bar *t*'s close against bar *t*'s band, while `ind` carries t-1, so the bar is the only route.
- `FORBIDDEN_PRICES_ON_BAR` is unchanged. `open`, `close`, `adj_close` and `volume` remain unreachable, and that is the half of the pair that does the work.

The revert, if this is judged wrong: remove the field from `PERMITTED_ON_BAR` in both places it is pinned, drop `bull_close` from `_types_fired` and `detect`, and leave the indicator computing but unread.

**The headline grid grows 14 cells to 16**, and the BH family 56 to 64. Two of the new cells cannot fire while the type is dormant, and that costs the other cells nothing: an empty cell falls below `min_n_eff` and is suppressed, and BH corrects over *measured* cells rather than declared ones -- ADR 112 reports 48 measured of 56, not 56 of 56. If suppressed cells ever entered the family, adding tests that cannot produce a signal would make every real cell's q-value worse for nothing.

**The two sides are positionally paired again.** ADR 108 broke that pairing; this restores it. `headline_grid` still iterates the tuples independently and never zips them, so an asymmetry stays expressible.

**The live half mirrors too.** `is_bull_reversal` is `price <= bb_lower AND price > day_open`, and `bull_reversal_state` reuses `ReversalState` rather than defining a second shape. Two fields there are worth knowing: `above_band` means "beyond the band **on this signal's own side**", so for a long state it is true when price is *below* the lower band; and `open_gap_atr` keeps one sign convention, always `(price - open) / ATR`, so *negative* confirms a bear reversal and *positive* confirms a bull one. Negating it per side would make one column mean two things depending on a sibling field.

**A migration exists and was not applied.** `c3f91a70b8d4` adds `indicators.bull_close_below_lower`, nullable, no server default -- a default would populate every existing row with False, asserting a negative that was never measured. It was written while a backtest held the table and `cscan db migrate` takes an ACCESS EXCLUSIVE lock.


---


## 145. Market cap prices split-adjusted closes against split-adjusted shares

**Date:** 2026-08-21. **Status:** Pinned. Extends ADR 014's filter; same defect class as `adr_adjusted_shares`.

**Context.**

`jobs/compute.py` priced every quarter's market cap as:

```python
mcap = shares * float(ind_row["close"])
```

`close` comes from `bars` and is **split-adjusted**. Yahoo re-adjusts the
entire price history whenever a new split lands, so every close is expressed
in today's share basis. `shares` comes from `shares_outstanding` and is the
count **as filed** that quarter. The two agree only while no split has
occurred between the filing and today.

Found while explaining why CHRW carried only two months of events. It does,
and correctly — CHRW is in-trade for one of 66 quarters — but checking the
criterion that decides that surfaced this.

**Measurement.** AAPL, whose splits bracket the study window:

| `as_of` | Priced | Actual | Ratio | Splits after the filing |
|---|---|---|---|---|
| 2011-06-30 | $11.1B | ~$310B | 28x | 7:1 (2014-06-09), 4:1 (2020-08-31) |
| 2016-06-30 | $130.9B | ~$523B | 4x | 4:1 (2020-08-31) |
| 2021-06-30 | $2,285B | ~$2,285B | 1x | none |

The ratio is exactly the cumulative split factor and vanishes once the filed
count has absorbed those splits. KLAC shows the same signature at 10x (split
2026-06-12, latest filing 2026-04-30): $9.4B priced against ~$95B.
**446 of ~929 tickers carry at least one split.**

**Decision.**

`core.universe.split_adjusted_shares(shares, ratios)` restates the filed
count onto the price series' basis before pricing, alongside the existing ADR
correction. `jobs/compute.py::_latest_shares` now returns `(shares,
filed_on)`, and `_split_ratios_since` reads every split with `ex_date >
filed_on`.

**`ratios` includes splits dated after `as_of`, and that is not look-ahead.**
Market cap is split-invariant: adjust price and shares by the same factor and
the product does not move. The price side has *already* absorbed those later
splits, so the only requirement is that both sides share one basis. Filtering
to `ex_date <= as_of` would leave price adjusted further than shares, which
is the bug. `test_split_adjusted_shares.py` states this as a property rather
than as prose.

**Consequences.**

- **The historical trade universe was undersized and biased.** `crit_mcap`
  decides `in_trade`, `in_trade` gates `apply_eligibility` (DESIGN §5.2 step
  4), and eligibility decides which events the backtest writes at all. The
  bias favoured names that never split, and grew with distance into the past.
  AAPL's first in-trade quarter was 2012-09-30; it should be in-trade from
  the start.
- **Every published result predates the fix**, ADR 112 included. This does
  not by itself overturn ADR 112 — a larger, less biased universe can move a
  negative result either way — but ADR 112's third confirmation was measured
  on a distorted membership and must be re-measured before it is quoted
  again.
- **`mcap_usd` and `mcap_rank` are stored on every event as context tags**,
  so anything conditioning on company size inherited the error. Same
  consequence ADR 014's TSM defect had, at far greater scope.
- The fix changes no config field, so `config_hash` does not move. The
  universe must be rebuilt and the backtest re-run for the corrected
  membership to reach `events`.

**What this does not fix.** `bars.close` remains the split-adjusted series
and should: indicators depend on it (CLAUDE.md, Price series). The correction
belongs on the share count, which is the side that was stale.

---

## 146. The x1,000 share-scale class is caught by local shape, not by bounds

**Date:** 2026-08-22. **Status:** Pinned. Closes the gap `SharesPlausibility` documented and left open; extends ADR 145's rebuild.

**Context.**

`SharesPlausibility` tests one filing against an absolute band and states its
own blind spot precisely: *"a x1,000 error on a company with real shares in
the tens of millions (tens of billions after corruption) now lands inside
`[min_shares, max_shares]` and is accepted undetected."* It enumerates the
casualties by ticker — 26 filings across 12 tickers — and the widening from
32B to 320B that created the gap was itself deliberate and correct, because a
real 10:1 split on Citigroup would otherwise freeze that ticker forever.

`BACKLOG.md` deferred the fix to "the next rebuild, where it costs nothing
extra". This is that rebuild.

**The obvious fix is already refuted, in the code.** `SharesPlausibility`
argues against a test relative to the ticker's own history and gives the
counterexample: PSKY's median **is** the corruption (two of its three filings
are a placeholder-shaped `1,000`), so a median test flags its one genuine
filing. That argument stands and is not overturned here.

**Decision.**

`core.universe.scale_error_indices(shares, bounds)` compares each filing to
the median of its four nearest neighbours *per side* and flags it only when
both hold:

1. it exceeds that local median by more than 50x, and
2. dividing by **exactly 1,000** puts it back within 5x of its neighbours.

Tickers with fewer than 8 filings are not judged at all. `jobs.ingest`
applies it per ticker after the `(ticker, filed_on)` dedup and **rejects**
the rows to `bar_rejects` under rule `shares_scale_error_x1000`. Nothing is
divided or corrected: condition 2 is a precondition for rejection, not a
repair.

**Why a local window survives PSKY and a global one does not.**

- **PSKY has three filings.** The minimum-filings gate declines to rule
  rather than out-voting it. Silence is the correct answer from two data
  points.
- **WULF is the case a global test gets backwards.** TeraWulf diluted from a
  tiny base, so 16 consecutive **genuine** filings sit up to 247x its global
  median and a global rule would reject every one. Locally each is 1.0-1.3x
  its neighbours and no window looks at it twice.
- **A real split persists; a tagging error returns.** NVDA's 10:1 is the
  largest real step in the tracked universe and holds at ~1.8x a straddling
  window. The errors spike ~1,000x and drop back three to four filings later.

**Naming the factor is what keeps this inside invariant 4.**
`_implausible_shares_reason` refuses to infer a scale factor from the data's
own shape, because "a wrong guess turns into a plausible-looking wrong
number". Condition 2 tests one hard-coded factor and rejects the row when it
fits. An anomaly a x1,000 scale does not explain is left alone — a ~100x
spike is not touched, because removing it would require inferring some other
factor. The guard only removes rows whose corruption it can name.

**Measurement.** Swept over all 142,278 rows of `shares_outstanding`:
**33 filings across 17 tickers**, every one ending in exactly `000` and every
one recovering to a plausible count.

It reproduces the docstring's hand-curated list exactly — AAP (4), GRMN (5),
PKG (3), ALK (3), FTNT (2), SWKS (2), MAA (2), and one each for AIZ, CNX,
EOG, PNR, REG — and adds 7 across 5 tickers ingested after that note was
written: BNTX (2), ENSG (2), CRNX, SANM, WWD. BNTX and WWD had already been
confirmed by hand in `BACKLOG.md` as "the same class ... not in the note's
list", so the detector found them independently.

Zero false positives. WULF, PSKY, BRK-B and EXE are all absent.

**Consequences.**

- The four new fields live on `SharesPlausibility`, which is deliberately
  **not** a `Config` field, so `config_hash` does not move (same rationale as
  `SweepParams`). Propagating the fix still needs a `universe` rebuild and a
  backtest re-run, which is why it is done inside this one.
- **Ingest is fixed from now; the 33 rows already stored are not.** A future
  `run_shares` never re-offers a rejected accession, so the existing rows
  need a one-off delete before the universe rebuild that follows.
- This closes the `crit_mcap` half of the defect. Six `in_trade` quarters
  passed the market-cap criterion on a number wrong by three orders of
  magnitude.
- **The ADR-ratio class is untouched** and remains the more damaging of the
  two, being systematic rather than a rare filer error. It stays open in
  `BACKLOG.md`.

**Relationship to the `McapPlausibility` ceiling.** The $6T ceiling stays.
It is a last-resort catch on the *output* and covers corruption classes this
does not (the x10^5/x10^6 rows above 320B). This guard removes the cause;
that one logs whatever still gets through.


---

## Open items

| Item | Options | Current lean |
|---|---|---|
| ~~**Which rate the reliability table publishes: per cluster or per signal**~~ (2026-12-21, RESULTS, BACKLOG "The shipped probabilities are level-biased") | A: keep the table's rate cluster-weighted. B: count every signal once in the rate, keep the interval's `n_eff` per cluster. C: B for longs only | **Resolved: B, owner 2026-12-21 (ADR 220).** "That might be my original intention with the model." |
| ~~**Show `p_touch` conditional on the market's move**~~ (2026-09-29, BACKLOG 3c) | A: nothing; the transition error stays documented and unfixed. B: publish two or three scenario probabilities beside each long's `p_touch_3` ("S&P flat", "S&P −3% over the hold"), from a logistic layer on `logit(p)` plus the S&P's signed move, fitted on the calibration window. C: B, and suppress the unconditional number on longs | **Resolved: A, owner 2026-11-03.** Nothing ships and the transition error stays documented. The owner's reasons: nobody knows the market's next move, a better model cannot supply it (RESULTS 2026-09-29), and a trader already reads a long's odds as depending on the market. The lean had been B. No t-1 input forecasts the market (RESULTS 2026-09-29), so a better point estimate is not on offer; a conditional one is, and it is sourced, since the layer is fitted on history. Fitted on 2024-26 and applied to 2022, that layer halves the long-side transition bias. The evidence is one episode, 38 days, so B needs its own reliability check before it ships. Condition on the S&P only: scaling its move by each stock's beta or adding the Nasdaq's gains nothing (RESULTS 2026-11-03). Moves no `config_hash` |
| ~~**Where the quarterly universe evaluation runs**~~ (2026-11-03, BACKLOG "No timer evaluates a new quarter's universe") | A: a step in the nightly chain, after `indicators`, that evaluates the latest completed quarter when the live generation has no rows for it. B: `monthly`, on the 1st at 03:00, evaluating the quarter that just ended | **Resolved: B, owner 2026-11-03.** Four evaluations a year belong in the monthly slot, and membership does not wait on earnings: the four rules read prices plus a share count, which moves 0.46% per filing at the median. Built the same day: `cscan monthly` evaluates the latest completed quarter when the live generation has no rows for it, then re-stamps `touch` events since the quarter's last day. It refuses while another job runs (ADR 060), and the unit retries hourly. The lean had been A. It runs at the first premarket after a quarter ends, on bars that run just re-fetched, and the same chain's `events` step stamps the new membership. A failed night retries the next night, where B waits a month. ADR 014 already makes the evaluation automatic, so only the slot is open. Moves no `config_hash` |
| ~~**ADR 083's backups were never built, and its GitHub half no longer fits**~~ (2026-11-03, BACKLOG "Backups were never built") | A: ADR 083 as written: a nightly full dump to a second disk, 7 daily and 4 weekly, plus a monthly copy to a GitHub Release. B: a nightly dump of only what no rerun rebuilds, to a second machine: `predictions`, `signal_reports`, `runs`, `outcomes`, `poller_sessions`, `positions`, and hourly bars older than Yahoo's 730-day window. C: no backup, accepting the forward log is lost with the machine | **Resolved: B, to a folder on the Pi, owner 2026-11-04 (ADR 206).** Built the same day: `cscan backup`, daily at 16:30 PT, through a key whose forced command reaches only `~/backups/capitalscan`. The owner asked whether the three existing copies suffice: they cover losing one machine, and none is a snapshot. The lean had been B. The research database is 30 GB on 2026-11-03, 21 GB of it `events`, and all of that rebuilds from bars and code. A Release asset caps at 2 GiB a file and the repo is public, so A's monthly copy would publish the database. B is under 200 MB of table data today (`predictions` 115 MB, `signal_reports` 32 MB, `runs` 12 MB, `outcomes` 2 MB) plus 262,359 hourly bars Yahoo no longer serves, a count that grows every day. ADR 083 also leaned on Neon's point-in-time restore for serving, and serving has since moved to the Pi. No job backs up either database today. ADR 083 is pinned, so B needs an ADR of its own |
| ~~**A symbol change splits or doubles a company's history**~~ (2026-11-04, BACKLOG "A symbol change splits or doubles a company's history") | A: one symbol per company: the new symbol keeps or gets the full history, and the old one is marked inactive and delisted at its last bar, with its events, universe rows and paths deleted except the rows the forward log references. B: the old symbol keeps its history, and the new one keeps full bars and indicators but its events and universe rows start after the old one's last bar. C: leave both | **Resolved: A, owner 2026-11-04 (ADR 207).** Applied the same day: SKYD built from 2005, EQR and PSKY retired on all three stores, their 22 and 30 predicted events kept. The lean had been A. EQR became VMRK on 2026-08-17 and both hold the same bars back to 2010, so the live generation counts Equity Residential twice: 9,036 events each through that day, 95 of them `in_trade`. PSKY became SKYD in October, and SKYD holds 23 bars, so Paramount Skydance has fired nothing since 2026-10-16 and stays silent until SKYD reaches 280 sessions, about November 2027. A puts each company's whole chart and history under the symbol the site shows today, as Yahoo does. It keeps the forward log whole: EQR's 22 predictions and PSKY's 30 stay with their events. SKYD first needs `cscan add-ticker SKYD` (Yahoo serves it from 2005-12-05). B splits the ticker page at the change. Either way, the seed refresh should then flag a new symbol that shares a CIK with one whose bars stopped, rather than add a second company. Share classes (GOOG and GOOGL) share a CIK too and are not this case. Moves no `config_hash` |
| ~~**21 exchange-traded notes sit in `tickers` as companies**~~ (2026-11-04, BACKLOG "Notes and debentures were ingested as companies") | A: delete the 21 rows and every row derived from them, on both stores: the state the listing filter intends. B: mark them `is_active = false`, which stops new bars, evaluations and events and keeps their history. C: leave them | **Resolved: A, owner 2026-11-04.** Deleted the same day on research, serving and the workstation copy, every row saved first (`~/backups/notes-deletion-2026-11-04/` on `wivie` and the Pi). Two rows stay: CCZ's signal report and order intent from the 2026-09-09 session, permanent poller records with no key to `tickers`. The lean had been A. The filter that let them in is fixed (2026-11-04), and nothing the forward log needs references them: 0 predictions, 0 outcomes. They hold 145,296 events across all generations, none ever `in_trade`, so training never read one. 8,110 reached `in_watch`, which the site shows, and CCZ (Comcast's ZONES, read as $137.1B) is on the 2026Q3 watch list. B leaves all of that in place until the next evaluation and in every past quarter. A is hard to reverse, which is why it waits for the owner. Moves no `config_hash` |
| ~~**Quarter-end signals take that day's close for membership**~~ (2026-11-03, BACKLOG Closed) | A: leave it. B: apply each evaluation from the session after the quarter's last day | **Resolved: A, owner 2026-11-03.** One session a quarter: 1,966 `touch` events would flip, against 305,858 in-trade `touch` events. The live path is causal regardless, because `monthly` evaluates on the 1st, so on a quarter's last day the poller still holds the previous quarter's lists. Only the stored history of that one session carries the new ones. A knowing exception to ADR 014's t-1 rule. Moves no `config_hash` |
| ~~**Hold longs longer**~~ (2026-09-30) | A: leave `max_hold_days` 5, `target_pct` 0.05, `stop_atr_k` 2.0. B: `max_hold_days` 10 with the same target and stop. C: `max_hold_days` 10, 3 ATR stop, no target. Either change applies to shorts too unless `ExitParams` gains per-side fields, and a longer hold costs shorts about 0.03% a day | **Resolved: A, owner 2026-11-03.** The exit stays at 5 days, 2 ATR stop, 5% target. Measured 2026-10-01: both arms raise the long return per trade (+0.270% now, +0.411% for B, +0.581% for C) and all three earn the same **0.070% per day held**: the gain is time in the trade, not a better exit. Shorts lose more under both (−0.150% to −0.200% and −0.260%). A longer hold pays only if capital would otherwise sit idle, and it moves `config_hash` and the forward log's basis. RESULTS 2026-10-01, `scripts/hist/long-hold-2026-09-30/` |
| ~~**What to do about the short book**~~ (2026-09-29, BACKLOG item 10) | A: enable only the close-confirmed short, `bear_close_above_upper` (+0.471% net), and disable `bb_upper_touch` and `confluence_high` as short entries. B: gate every short on the S&P below its 200-day (+0.126% net there, interval spans zero, n=6,162). C: keep the book, and show a hedged or relative return beside `net_ret` for shorts. D: leave it and document the drift | **Resolved: D, owner 2026-09-30.** Shorts keep firing as they are and the drift is documented. An exit change was tested first and does not rescue them: across 180 simulated exits the best is break-even (RESULTS 2026-09-30). The lean recorded on 2026-09-29 was A with C on the display; the owner chose otherwise |
| ~~**Add breadth as a model feature**~~ (2026-09-27) | A: adopt `breadth_ma_above` and `breadth_chg_60d` at t-1 as features. B: leave them out | **Resolved: A, ADR 204 (owner, 2026-09-28).** |
| ~~**ADR 166's validation diverges: shipped `n_eff` is ~35-70x too small**~~ (2026-11-18, RESULTS, BACKLOG "A serial `n_eff`") | A: adopt ADR 166, two-way cluster-robust intervals over every fire, `n_eff` derived; migration plus coordinated handler and view change, then re-run ADR 112's correction on the new intervals. B: keep the shipped estimator and fix only `k_bar`'s scale (the cell's own same-day count in place of the generation-wide `cofire_count`); a smaller change, amends Pinned ADR 098. C: test first, read-only: robust p-values and Benjamini-Hochberg against `baseline_empirical`, plus a time-block bootstrap, before choosing A or B | **Resolved: C, then A amended, owner 2026-11-18 (ADR 209).** C ran first: under estimators that handle dependence across dates, 0 validate cells survive and 4-6 train cells do. A placebo graded the estimators and month x cluster won; date blocks, ADR 166 as written, were overconfident. Validate carries a placebo inflation of about 1.18 |
| ~~**Live poller events and pre-floor predictions exist only on serving**~~ (2026-11-17, BACKLOG "Serving holds rows research does not") | A: leave them serving-only. Research stays the end-of-day record, and the poller's evidence reaches it through `signal_reports`. B: pull poller `touch` events into research under their own `run_id`, so analysis there sees what the site showed. C: B plus adopt the 15 pre-floor predictions under new ids | **Resolved: A, owner 2026-11-17.** They stay serving-only. A live detection the close did not confirm is not a backtest event, and mixing them into research's `events` changes what every backtest-side count means. 333 poller events and 15 predictions today |
| ~~**Wire `P(stop)` into `expected_net_return`**~~ (2026-09-27) | A: leave it unwired. B: use the historical stop-rate table by stop-distance decile. C: use the trough head's CDF at each event's stop | **Resolved: A, owner 2026-12-13.** B was scored on 6,639 resolved forward-log predictions: the formula states +1.31% per trade against +0.36% realised (date-clustered CI −0.04 to +0.77), and 95% of rows state a positive E, including September and October, which lost money. The table's P(stop) holds its level (0.202 against 0.201); the gap is `p_touch_5`'s level and payoff drift in about equal parts. The probabilities, with the modal's recent stated-against-realised rows, carry more than one number whose level is off fourfold. RESULTS 2026-12-13. Deferred 2026-09-28 for the same reason, then unmeasured. The per-row stop payoff (stop distance plus ~0.55%) is not built either: its only consumer is `expected_net_return`, which nothing calls. Build it with the first caller (owner, 2026-12-13). |
| ~~**`cscan nightly` never ingests the session it runs after**~~ | Pass `end + 1 day` to the fetcher, or make `_download_daily`'s `end` inclusive to match every other date range in the codebase | **Resolved 2026-08-17 (`b50afa1`): the fetcher passes `end + 1 day`, since yfinance's `end` is exclusive.** Audited 2026-09-26: the 2026-09-25 nightly ingested bars through 2026-09-25 |
| ~~**`v_screen` carries prediction columns that can never fill**~~ (2026-09-25) | A: retire the `next_open` grain -- drop `v_screen` and `grain` from `screen_signals`, leaving `v_screen_live` as the one feed. B: keep the grain, drop the five dead prediction columns from `v_screen` (a `DROP VIEW` + recreate, since `CREATE OR REPLACE` cannot remove columns). C: join the prediction of the same signal's `touch` event, so a `next_open` row shows the model's number -- but beside an outcome measured from a different entry | **Resolved: B + C, owner 2026-09-25.** Migration `f4a9c2e71b58` drops the eleven dead columns and adds the same signal's `touch` prediction as `touch_p_touch_2/3/5/10`, `touch_p_adverse_3`, `touch_ci_low/high`, `touch_n_eff`, `touch_model_version`, `touch_calibration_json`. The prefix keeps a touch-entry probability from reading as a forecast of the row's `next_open` outcome. Measured on the workstation copy: row count unchanged (72,861), 564 rows filled (all its predictions cover), values equal `v_screen_live`'s for the same signal, undated feed 1.55 -> 1.15 s |
| ~~**`v_forward` exposes probabilities with no interval or q-value**~~ | Add `cell_ci_low`/`cell_ci_high`/`cell_q_value` to the view, or have the model carry its own interval | **Resolved 2026-09-27, migration `b6d1e8f30a27`.** `v_forward` projects `n_eff` (`calib_n_eff`), `ci_low` and `ci_high` from each prediction, and `q_value` as NULL (one calibrated probability is not a hypothesis test). On the workstation copy all 32,807 rows carry the companions and every `p_touch_3` lies inside its own interval. `KNOWN_GAPS` is empty |
| ~~Point-in-time index membership~~ | Scrape Wikipedia history, or accept survivorship bias and state it | **Resolved: ADR 035 + ADR 198.** The universe is the frozen 2010-2026 union (`data/universe_union.csv`); the membership scraper is retired. The residual survivorship bias is stated in BACKLOG, "Data walls" |
| ~~Historical earnings dates~~ | Finnhub free tier, Nasdaq scrape, or drop the feature | **Resolved: ADR 036.** SEC 8-K for history, Finnhub for the forward calendar. Audited 2026-09-26: `earnings` holds 176,450 `sec_8k` rows (1994-2026) and 1,954 `finnhub` rows |
| ~~Point-in-time market cap~~ | Shares outstanding from filings, or price-times-current-shares approximation | **Resolved: filings.** Shares outstanding from SEC XBRL by CIK, Yahoo fallback for names with none (68 tickers); ADR 145 and ADR 146 fix the scale and split handling. History starts 2008-12-31, the XBRL floor (BACKLOG, "Data walls") |
| ~~Polling home~~ | Actions cron with internal loop, or persistent Modal function | **Resolved: ADR 158.** Neither option: the poller runs on the Raspberry Pi and writes serving directly, since 2026-08-28 |
| ~~Non-US mega-caps~~ | Add ASML, SAP, Novo, Toyota, Samsung, LVMH for lower correlation | **Resolved: ADR 035.** Non-US exposure through exchange-listed US ADRs only. Checked 2026-09-26: ASML, SAP, NVO and TM (Toyota) are in `tickers`, active, as is TSM. LVMH trades in the US only over the counter (LVMUY) and Samsung has no US ADR, so both stay out by the same rule |
| ~~**The forward log scores probabilities calibrated on their own outcomes**~~ | A / B / C | **Resolved: A, ADR 195** |
| ~~**Ten tickers stopped trading and stay active**~~ (2026-11-08, BACKLOG "Ten tickers stopped trading and stayed active") | A: retire them by hand: inactive, `delisted_on` at the last bar, history kept. B: deactivate whatever leaves the S&P scrape. C: leave them | **Resolved: A, owner 2026-11-17.** Applied the same day on research, serving and the workstation. B is wrong because the universe is seeded from the index, not restricted to it: QQQ and the hand-added tickers were never constituents. A nightly flag for an active ticker with no bar in 10 sessions is the follow-up, with retirement kept manual. Moves no `config_hash` |
| ~~**The research newest-date query seq-scans `events`**~~ (2026-10-13, BACKLOG "The screener's newest date query") | A: recreate `events_feed_watch` on research, reversing part of ADR 159. B: point the live web test at serving, which has the index | **Resolved: B, owner 2026-11-17.** `web/tests/live.test.ts` reads `DATABASE_URL_SERVING` when set. 19 of 19 pass against the Pi. Research keeps ADR 159 as it is. Moves no `config_hash` |

### The forward log is in-sample for calibration — RESOLVED by ADR 195, option A

**Measured on `wivie`, read-only.** `predict` upserts on `event_id` and
rewrites every column except `id`, including `p_touch_3` and `created_at`.
`nightly` rescores a 45-day lookback. ADR 193 moved the validate window, which
fits the isotonic tables, to `today - 6mo` through `today - 5d`. Put together:

| | value |
|---|---|
| live artifact `fitted_at` | 2026-09-14 07:35 UTC |
| its validate window | 2026-03-13 to **2026-09-09** |
| resolved live-generation predictions | 2,143 |
| of those, last written more than 7 days after `as_of` | **2,078 (97%)** |
| rewritten 2026-09-16 with that artifact | 1,706, `as_of` 2026-08-03 to 2026-09-09 |

So a forward-log row for the live generation holds a probability whose
reliability table was fitted on a validate set that includes that row's own
event and label. ADR 174 calls the forward log "the one kind of evidence
nothing can contaminate", and CLAUDE.md forbids recalibrating on it. This
configuration does that without anyone choosing to.

**The numbers it produces, stated with that caveat.** Rolled back, not
written: 2,032 live-generation rows would resolve, Brier skill +8.33%, AUC
0.6625, mean predicted 0.609 against 0.550 realised. That is 5.9 points
**high**, the opposite sign from the "about 5 points low" on record for
`0523841076f47293`. Neither reading is clean evidence until this is decided.

**Why this is not fixed in place.** Each option changes a decided behaviour.
A stops `nightly` refreshing a row after a weekly refit, so each prediction keeps the model it was first scored with. B
narrows ADR 193's validate window and moves its measured result. C adds a
column and leaves a rewritten `p_touch_3` on the page. The owner picks.

### Who serves `/` and `/ticker/[sym]` — RESOLVED by ADR 118, 2026-08-18

**Answered the same day: option A.** MCP is for LLM callers; deterministic
reads go straight to the views. ADR 070 and ADR 076 are confirmed as
written and the session plan was what needed correcting. The account below
is kept because it is how the question was framed and what each option
cost.


**Sessions 17 and 18 are blocked on this, and nothing in either was built.**
CLAUDE.md: *"If a task appears to require contradicting one [ADR], stop and
ask. Do not work around it."*

`session16-18-phase5.md` §17.1 says routes call the Python handler layer:

> Routes call handlers. No route constructs SQL or imports `db_io`,
> enforced by the same import test Session 16 uses.

That is ADR 072's arrangement. **ADR 076 refines ADR 072 and withdraws it:**

> ADR 072 named a Python handler layer as the shared contract, which would
> have required either duplicating queries in TypeScript **or hosting a
> Python service**. Views achieve the same guarantee at the database level.

ADR 070 says where the routes run — "every endpoint is an indexed SELECT
executed by Next.js against Neon through the Postgres driver. **No Python
functions on Vercel**" — and DESIGN §8.1, §11.8, and the architecture
diagram all agree. `lightweight-charts` and `recharts` are JavaScript.

**Session 15's handler layer is not in conflict** and does not need
revisiting. It already complies with ADR 076: `screen_signals` reads
`v_screen`, `get_events` reads `v_events`, `get_universe` reads
`v_universe`. Session 16's MCP server is the "Python MCP handlers" half of
ADR 076, built and passing. The conflict is confined to who serves the two
web routes.

| Option | Follows | Costs |
|---|---|---|
| **A.** Next.js + TypeScript selecting from the views | ADR 070, 076, DESIGN as written | A second toolchain and a third CI job. ADR 114's event-feed default is re-implemented in TypeScript. `handlers/validate.py`'s raise guards two of three surfaces instead of three |
| **B.** A Python web layer calling the handlers | The session plan, ADR 072 | Contradicts two Pinned ADRs and needs a Python host that is not Vercel — the cost ADR 076 named and declined |
| **C.** Next.js frontend, Python API behind it | Neither cleanly | ADR 076's hosting cost plus the network hop ADR 072 rejected |

**Current lean: A**, because ADR 070 and ADR 076 are Pinned and DESIGN was
written to them, and because the views genuinely do carry `n_eff`,
`ci_low`, `ci_high`, and `q_value` as columns. The honest cost of A is that
"no probability without its companions" becomes structural-by-column rather
than enforced-by-raise on the web surface, and ADR 114's default has a
second implementation. Both should be stated in whatever ADR resolves this
rather than discovered in session 19.

**A second blocker was claimed here and was not real.** The
`frontend-design` skill is installed and enabled; it is a *plugin* skill
under `~/.claude/plugins/`, and the claim came from checking
`~/.claude/skills/` alone. Corrected 2026-08-18. Reading it then showed that
CLAUDE.md and `DESIGN.md` §11.7 both described it wrongly: it carries no
CapitalScan tokens, only general design guidance.

**Chat has a version of the same question.** §18.2 requires tool results to
pass through `handlers/validate.py` before reaching the model. Under ADR 070
the chat route is TypeScript and cannot call it. Calling the MCP server —
built, authenticated, and passing since Session 16 — is the reading the
existing code most nearly supports, and it makes Session 16 load-bearing
rather than a side surface. Recorded in
`sessions/session18-research-and-chat.md` §0.

### `/` cannot show today's signals — RESOLVED by ADR 119, 2026-08-19

**Answered: `v_screen_live`, a detection-time feed on `touch` rows.** Two further defects surfaced with it: `v_screen` was not config-scoped, and `CURRENT_DATE` is not the market's date. The account below is how the question was framed.


**The screener route renders, and it structurally cannot render today.**

`v_screen` filters `is_cluster_head AND entry_kind = 'next_open'`. Only
`cscan backtest` writes `next_open` rows: `run_events` writes
`EntryKind.TOUCH` (`compute.py:801`) and so does the poller. So the
screener trails the last full backtest, which is a five-hour job.

Measured on 2026-08-18:

| | |
|---|---|
| Newest `next_open` in `events` | 2026-08-13 |
| Newest daily bar | 2026-08-17 |
| Events for 2026-08-18 | 67, all `entry_kind = 'touch'` |
| Events for 2026-08-17 | 76, all `entry_kind = 'touch'` |

DESIGN §11.1 calls `/` "today's screener, the default landing route". It is
currently a five-day-old screener, and would be a months-old one in normal
operation.

**The page does not hide this.** The status strip carries two dates,
`signals` and `bars`, with a badge when they diverge. That was added after
the first render showed `2026-08-17 · fresh · 0 sessions` above rows from
2026-08-13 — one label reporting the fresher of two different facts.

Three fixes, none taken yet because `v_screen` is the shared contract under
ADR 076 and changing it moves `handlers/screen.py` too:

- **Widen the view** to prefer `next_open` per event and fall back to
  `touch`. Keeps one view. Needs care: both kinds exist for backtested
  days, so a naive `IN (...)` double-counts.
- **A second live view.** Clean separation, two things to keep in step.
- **Change what the route reads.** The feed comes from `touch` rows, the
  statistics join on the `next_open` cell. This needs no view change and
  matches what `cscan scan` already does, which is the surface the operator
  uses daily. ADR 114 makes the default the *feed*, and a feed is a
  detection-time question, so the two grains are arguably right to differ.

The third is the current lean. It brushes against ADR 076's "query logic
lives in views" and that tension should be settled in whatever ADR resolves
this rather than left implicit.

### `events.sector` has never held a value — RESOLVED 2026-08-19

**Fixed in migration `b8f31c204e7a`.** Both screener views now join
`tickers` and select `t.sector`, matching `v_events`. Sector went from 0
to 38,685 of 40,906 rows with no change in row count, so the inner join
dropped nothing. `events.sector` stays in the table unread; dropping a
column is a separate decision.

`test_serving_view_contract.py` now fails on **any** serving-view column
that is null on every row, with an allowlist for the `predictions`
columns that wait on Phase 6. That guard is the durable part: this one
survived because nothing checked, not because it was hard to see.


`v_screen` and `v_screen_live` both project `e.sector`. It is **NULL on all
13,479,819 rows** — measured, not sampled. `tickers.sector` carries 502
populated rows, so the data exists and was simply never copied onto the
event.

`v_events` gets this right: it joins `tickers` and selects `t.sector`. The
two screener views select the events column instead, so any consumer reading
sector off them gets null and has no way to tell that apart from a ticker
whose sector is genuinely unknown.

Not fixed on the spot because it is a view change and `cscan nightly` was
running — CLAUDE.md forbids migrating against a live writer. The web route's
dead read was removed the same day so nothing depends on the null.

The fix is a join, not a backfill: copying sector onto 13.5M existing rows
would be a large write for data that a join already has, and it would go
stale the next time a ticker is reclassified.

### The nightly ingest gap, found 2026-08-17

**`cscan nightly` is scheduled for 16:30 local, after the close. It never ingests the session it just ran after.** Every scan, every screener read, and every poller band is one trading session stale.

`cli.py::nightly` sets `end = date.today()` and passes it to `ingest.run_bars_daily`, which reaches `jobs/fetch/yahoo.py::_download_daily`:

```python
yf.download(tickers, start=start, end=end, ...)
```

**yfinance's `end` is exclusive.** Run at 16:30 on 2026-08-17, it requests bars *through 2026-08-16*.

Measured that evening, after a clean 10-phase nightly:

| | |
|---|---|
| `max(bars.ts)` | 2026-08-14 |
| `bars` rows for 2026-08-17 | **0** |
| `max(indicators.ts)` | 2026-08-14 |
| `max(events.signal_date)` | 2026-08-14 |

2026-08-17 is a full trading day in `trading_days` and not an early close. The weekend explains 08-15 and 08-16; nothing explains 08-17 except the exclusive bound.

**Why it survived this long.** Nothing fails. Every phase reports `ok`, `bar_rejects` is empty, and `cscan scan --date <today>` prints "no events found" — which reads as *nothing fired today* rather than *today was never fetched*. The two are indistinguishable from the output, and the second is the one that keeps being true.

**The fix.** Make `_download_daily`'s `end` inclusive by adding a day internally, rather than patching `date.today() + 1` into every caller. Every other date range in this codebase is inclusive on both ends — `run_events`, `run_indicators`, `scan`, `split_key_for` — so the fetcher is the one place that disagrees, and fixing it there stops the disagreement from leaking further.

This is deferred rather than applied because it changes what data lands, and because a same-day daily bar from Yahoo is not always final immediately after the close. Whether to also shift the schedule later is a separate question from the off-by-one.

---

## Phase gates

**Corrected 2026-08-06.** This block previously described a six-phase plan
(Phase 3 quantile model, Phase 4 frontend and chat, Phase 5 synthetic options
plus MCP, Phase 6 real option chains). That numbering predates ADR 018
("Options deferred to Phase 7"), which sits in this same file and contradicts
it, and it was never updated when the plan shifted to seven phases. Every
other document — BUILD.md §"Later phases", DESIGN.md, RESULTS.md, TESTS.md
§10 — already used the seven-phase numbering below. `docs/BUILD.md` remains
the authority on session-level scope; this block states the gate for each
phase.

Phase 1 — Data and detection. Ingest the union universe from 2009 (ADR 040),
compute indicators, apply the health filter to build the trade universe,
detect events, expose `scan()`. Produce the three-arm comparison, the
drawdown slice, and the time-to-MFE distribution. Nothing downstream matters
if this shows no separation. Sessions 0-7.

Phase 2 — Poller and notifications. Live intraday breach detection, the
notifier, the positions surface, and the call overlay, all reading the one
signal implementation the backtest reads. Session 8.

Phase 3 — Engine validation. Full event table with MFE/MAE and four entry
timings. Target-by-stop exit sweep surface. Look-ahead, parity, determinism,
exit-invariant, and split-leakage tests all passing. Session 9. **Passed
2026-08-02.**

Phase 4 — Statistics. Baselines, effective sample size, three benchmark arms
against the 200-replication randomization null, trim-and-redeploy variant,
DCA comparison, headline cell grid with BH correction on the validation
split, era breakdown, cluster-sequence comparison, long-vs-short asymmetry,
pre/post-tax reporting, `cell_stats`. The random-walk null test (DESIGN
§6.12) runs before any real result is trusted.

Phase 5 — Frontend, tools, MCP. Screener, ticker page, research page, the
`handlers/` layer, the seven tools, the response validator, and the MCP
server (ADR 027), built after Phase 4 results exist.

Phase 6 — Model. Quantile heads on shares only, long and short, both on the
same universe and criteria (ADR 106; this block previously read "regime-filtered
short", a category ADR 016 defined and 106 superseded). Purged walk-forward CV,
isotonic calibration, the four-check promotion gate, forward log, live inference
in the poller. Calibration curves and pinball loss are the gate. ADR 093 expands
the terminal-quantile surface to five horizons here.

**Conditional on ADR 112.** ADR 093's own status rationale made this phase
contingent: "If Phase 4 finds no cell survives FDR correction, there may be no
model to expand." That condition was met on 2026-08-16. Phase 6 is not cancelled
— the model is a distinct hypothesis class from the fixed cell grid — but it no
longer proceeds by default, and any decision to open it must cite ADR 112's
measurement rather than route around it.

Phase 7 — Options. Synthetic Black-Scholes pricing, labeled synthetic. Then
one month of real Polygon chains to measure and publish the synthetic pricing
error. Deferred to this phase by ADR 018.

Holdout evaluation runs once, at the end, and gets published whatever it says.

---

## 147. ETFs do not train; a missing sector stops the build

**Date:** 2026-08-23. **Status:** Pinned. Implements ADR 068's granularity rule for Phase 6's training population. Blocks Session 22. No `config_hash` move.

**Amended 2026-11-04 by ADR 208:** the clause "`predict()` returns not-available for them" is withdrawn. Funds are scored and flagged cosmetic. They still never train.

**Context.**

DESIGN §7.3 lists `sector` among the twenty-two features, categorical. ADR
068 pins why: "One model per head, with `sector` as a categorical feature. No
per-sector models." The same section excludes `ticker` identity outright —
"60 names over 40k events permits memorizing individual histories. Sector is
the right granularity."

LightGBM gives a NULL its own categorical level. A level with one member is
ticker identity restored through a feature the design includes, which is
exactly what excluding `ticker` was meant to prevent. Treating NULL as
acceptable because the library handles missing natively gets this backwards:
it handles it by *learning the missing branch*.

**The framing this ADR was given was too narrow, and the measurement is why.**

The question posed was what to do about ETFs, on the premise that `sector` is
NULL for the three in `SEC_NON_FILER_TICKERS` (`QQQ`, `VOO`, `IBIT`). Two
facts measured 2026-08-22 against the live database:

- **Only QQQ exists.** `VOO` and `IBIT` have no `tickers` row and have never
  been ingested. The set names three; one is real.
- **32 tickers reach the training population with a NULL sector, and 31 are
  ordinary equities.** 11,826 priced in-trade events under
  `f66729c7eda212a4`, of which QQQ is 1,910. The rest are ASML, TSM, NVO,
  SAP, ILMN, VFC, MTCH, ENPH, M, EPAM, BBWI, ETSY, DXC, AAL, KMX, PAYC, CAG,
  NOV, FTI, CZR, MOH, BIO, QRVO, ATI, CPB, MHK, PRGO, POOL, NWL, MKTX, LUMN.

So an ETF decision alone cannot deliver a training frame free of NULL
sectors. Either option, implemented by itself, leaves 3.1% of training events
carrying the level this ADR exists to eliminate.

**Root cause of the 31.** `jobs/ingest.py::run_tickers_refresh` populates
`tickers.sector` solely from `wikipedia.fetch_current_constituents()` — the
**current** S&P 500 table. Constituents that have since been removed (kept
deliberately by ADR 035, because the historical union is what removes
survivorship bias) and the Nasdaq additions (ADR 143) therefore arrive blank.
`jobs/fetch/nasdaq.py` already returns a sector per listing and it is not
written to the column.

**Decision.**

Two rules, and they are deliberately not the same rule.

**1. ETFs are excluded from training and remain fully tradeable.** Option B.
The filter is an explicit ticker set in `core/training.py::ETF_TICKERS`,
never `sector IS NULL`. ETFs keep firing signals, keep appearing on the
screener, and keep carrying cell statistics. They do not train the model, and
`predict()` returns not-available for them.

**2. A NULL sector on an equity stops the build.** It is not filtered. The
training-frame builder raises, naming the tickers, and the sector is
backfilled from a real source before Session 22 proceeds.

`core.training.training_exclusion_reason` returns `'etf'` and
`'missing_sector'` as distinct values precisely so a caller cannot collapse
them.

**Rationale.**

*Why ETFs are excluded rather than given a sector value.* Option A — writing
`'ETF'` or `'Index Fund'` into the column — was rejected because naming a
level does not make it a category. It would hold one member today. Even at
its intended three, QQQ tracks the Nasdaq-100, VOO the S&P 500, and IBIT
holds spot Bitcoin; they share a legal wrapper and nothing about how they
move. A one-member level is ticker identity with a label on it, and ADR 068's
rule is about granularity, not about the column being populated.

The deeper point is that an ETF has **no** sector, while a blank equity has an
*unpopulated* one. The attribute does not apply to a fund. Both render as
NULL and only an explicit list can distinguish them.

Exclusion costs nothing at serve time. QQQ is `in_trade` at $289B across 66
universe evaluations and keeps every one of them; it simply does not
contribute training rows. Returning not-available for a fund is honest, where
returning a number learned from a one-member category would not be.

*Why the 31 equities are not excluded with them.* This is the load-bearing
half. A single `sector IS NULL` filter is the obvious implementation and it
is wrong: it would silently drop 9,916 events — **84% of the affected
population** — off names that are overwhelmingly *removed* S&P constituents.
The model would then train only on companies still in the index when the
table was last scraped, which is precisely the survivorship bias ADR 035
exists to prevent and ADR 015 depends on being absent. Trading one
identity-leak for a survivorship bias is not a fix.

It would also be a decision taken by accident. Any future ticker whose sector
lookup fails would leave the training population with no record that it had,
which is the same silent-narrowing failure as stage 7's stale-event sweep.

*Why raising rather than filtering.* A missing sector is a data defect with a
known source and an available fix. Filtering hides it; raising forces it to
be repaired. Nothing imputes a sector — under invariant 4 a guessed sector is
a fabricated one, and `is_depositary_listing` already records why inferring a
value from the data's own shape produces "a plausible-looking wrong number".

**Consequences.**

- `core/training.py` is new: pure, no IO, holding `ETF_TICKERS`, `is_etf`,
  `training_exclusion_reason`, `may_train`, `partition_for_training`.
- Session 22 task 22.4 must call it and must raise on `missing_sector`.
  Session 22's gate gains: the built frame carries no NULL `sector`.
- **A prerequisite Session 22 did not have: backfill `tickers.sector` for the
  31.** `jobs/fetch/nasdaq.py` already returns sector, so this is a lookup
  against a real source rather than an imputation. It is a `tickers` update
  only — sector is not in `config_hash`, is not read by any
  `UniverseParams.required_criteria`, and is not a component of `cell_id`
  (see below). **No universe rebuild and no backtest re-run.**
- `ETF_TICKERS` duplicates `SEC_NON_FILER_TICKERS` today and is kept
  separate. That set answers "does SEC serve companyfacts for this?"; this
  one answers "is this an instrument rather than a company?". They agree now
  and need not: a foreign private issuer can file nothing useful and still be
  a company.
- Phase 4 statistics are **unaffected and need no re-measurement.**
  `core/cells.py::cell_key` takes nine arguments — `signal_type`, `side`,
  `dd_bucket`, `strength`, `entry_kind`, `split`, `era`, `horizon`, `target`
  — and sector is not among them. `BACKLOG.md` claimed an ETF lands in a
  NULL-sector cell; that claim was wrong and is corrected there.
- `crit_rel_return` is untouched. `jobs/compute.py::_sector_median_return`
  already folds `sector is None` into its "too few members" fallback
  deliberately.

**Alternatives rejected.**

*Give ETFs a sector value (Option A).* A one-member category is ticker
identity renamed, and it does not address the 31 equities, so it fails the
training-frame gate on its own.

*Filter on `sector IS NULL`.* Drops 84% of the affected events off removed
index members and reintroduces survivorship bias. It is also indistinguishable
in code from the ETF decision, so the two could never be varied separately.

*Accept NULL because LightGBM handles missing values natively.* It does, by
learning the missing branch. That is the defect, not a mitigation.

---

## 148. `tickers.sector` speaks one vocabulary, and it is GICS

**Date:** 2026-08-24. **Status:** Pinned. Completes ADR 147 and tightens its gate. Unblocks Session 22. No `config_hash` move.

**Context.**

ADR 147 decided that ETFs do not train and that a NULL sector stops the
build, and left one prerequisite: backfill `sector` for the 31 equities that
reach the training population without one.

Writing that backfill surfaced a second defect, larger than the one it was
meant to fix. **`tickers.sector` held two vocabularies at once.** Measured
over the training population under `f66729c7eda212a4`:

| GICS | events | duplicate | events |
|---|---|---|---|
| Information Technology | 53,031 | `Technology` | 4,513 |
| Financials | 61,846 | `Finance` | 1,429 |
| Communication Services | 15,468 | `Telecommunications` | 791 |

That is not three pairs of related sectors. It is three sectors written down
twice, so the categorical feature carried fourteen levels where there are
eleven, with the smaller half of each pair holding four to eighteen tickers.
ADR 068 makes `sector` the granularity that replaces ticker identity, and a
level of four tickers is most of the way back to identity — the same defect
ADR 147 addresses, arriving from the other direction.

The Nasdaq-vocabulary rows are the ADR 143 additions, all with `cik IS NULL`.
No job writes them: `run_tickers_refresh` writes only Wikipedia's
`gics_sector`, so they were populated by a one-off path during that
expansion.

**ADR 147's gate did not catch this**, and would not have. It tested for a
NULL sector only, so a frame carrying both `Technology` and `Information
Technology` passed it while holding a split category.

**Decision.**

**1. GICS is canonical.** `tickers.sector` may hold only the eleven GICS
sector names, spelled as Wikipedia's constituent table spells them. That is
what `run_tickers_refresh` has always written and what the majority of the
population already carried, so canon follows the incumbent rather than
introducing a third vocabulary.

**2. Yahoo is the source of record for anything Wikipedia does not cover**,
crosswalked to GICS by `core.sectors.normalize_yahoo_sector`. Yahoo's scheme
has the same eleven top-level sectors and assigns membership the way GICS
does, so the crosswalk is a rename.

**3. A non-canonical stored value is re-resolved, never crosswalked.** This
is the load-bearing rule and the reason the function is named for its source.

**4. Anything that does not resolve stays blank**, and ADR 147's training
frame keeps raising on it.

**5. ADR 147's gate is tightened.** `training_exclusion_reason` returns a new
`non_canonical_sector` alongside `missing_sector`.

**Rationale.**

*Why stored values are re-resolved rather than mapped.* Nasdaq and Yahoo both
emit the string `"Technology"`, and **they do not mean the same set of
companies.** Nasdaq files NTES (Electronic Gaming & Multimedia) and BILI
(Internet Content & Information) under it; GICS and Yahoo both call those
Communication Services.

So a general `normalize(stored_value)` cannot exist. Given `"Technology"` it
cannot know whether the row came from Nasdaq, where NTES belongs in
Communication Services, or from Yahoo, where it belongs in Information
Technology. Mapping the stored label would move 473 NTES events and 89 BILI
events into the wrong sector on the strength of a matching string — a
fabricated classification, which invariant 4 forbids and which
`is_depositary_listing` already records as the way inference from the data's
own shape produces "a plausible-looking wrong number".

Treating the stored value as *unknown* and looking the ticker up again costs
one request per row and cannot make that error.

*Why Yahoo, given `fetch_shares_full` rejected `Ticker.info`.* That rejection
is specific and does not generalise. `info["sharesOutstanding"]` is one
number true only today, so stamping it onto every historical `as_of`
reproduces the "current constant held backward" error DESIGN §2.4 names.
Sector is not a series: DESIGN §7.3 lists it under **Static**, and a GICS
sector is a classification rather than a measurement. There is no as-of to
get wrong. `fetch_sector` records this next to the rejection so the two are
not read as contradictory.

*Why unresolved rows stay blank.* 98 of 352 candidates did not resolve, and
essentially all are delisted or renamed — YHOO, FB (now META), PCLN (now
BKNG), TWTR, ATVI, CERN, FRC, SIVB. Yahoo 404s on them. None reaches the
training population, so the correct outcome is a blank column and a build
that keeps refusing, not a plausible label.

**Measurement.**

`cscan`-invoked `run_sector_backfill`, 2026-08-24: **254 resolved of 352
candidates** (211 NULL, 142 non-canonical, less QQQ). Training population
after:

- Exactly **eleven** sector levels, all GICS.
- `Technology`, `Finance` and `Telecommunications` are gone; their events
  merged into the correct GICS levels (Information Technology 53,031 →
  61,757; Financials 61,846 → 63,318; Communication Services 15,468 →
  17,319).
- The ADR 147 partition over all 386,208 live training rows: **384,298
  trainable, 1,910 filtered as ETF, 0 must-fix.** The only remaining NULL is
  QQQ, which ADR 147 excludes by decision.

**Consequences.**

- `core/sectors.py` is new: pure, no IO. `GICS_SECTORS`, `is_canonical`,
  `normalize_yahoo_sector`, `needs_resolution`.
- `jobs/fetch/yahoo.py::fetch_sector`, cached under `yahoo_sector_v1`.
- `jobs/ingest.py::run_sector_backfill`. Writes `tickers.sector` and nothing
  else. Sector is not in `config_hash` and is not a component of `cell_id`.

  **CORRECTION, 2026-08-24.** This entry also claimed sector "is not read by
  any `UniverseParams.required_criteria`, so no universe rebuild and no
  backtest re-run". **That was wrong.** `crit_rel_return` is
  `_cmp(rel_return_756d, sector_median_return)`, and
  `_sector_median_return` compares a ticker against **its own sector's**
  median, falling back to the universe-wide median only when the sector has
  fewer than five members. Populating 254 sectors therefore changed which
  median those tickers are measured against, and `crit_rel_return` *is* in
  `required_criteria`.

  Measured after re-running all 66 quarters: `in_trade` moved **6,295 ->
  6,641** (+346), spread across every year rather than concentrated in
  recent data. Every GICS sector now holds 34-163 members, all above the
  five-member threshold, so the fallback that previously applied to most
  tickers no longer does.

  `config_hash` still does not move and `events` rows stay correctly keyed,
  so nothing is corrupted -- the criterion now measures what it was always
  meant to measure. What is stale is the **measurement**: ADR 112's stage 7
  result was computed on the pre-backfill population and must be re-run. Verified: `config_hash`
  unchanged at `f66729c7eda212a4`.
- **Session 22 is unblocked.** ADR 147's prerequisite is met.
- `run_tickers_refresh` still writes Wikipedia's `gics_sector` directly,
  which is already canonical. A future re-run cannot reintroduce the Nasdaq
  vocabulary, because no job ever wrote it.
- **Known gap, deliberate.** The backfill is a single transaction at the end
  of a ~20-minute network job rather than checkpointed, against CLAUDE.md's
  "checkpoint anything over 10 minutes". It is atomic, so a failure writes
  nothing rather than half a taxonomy, and the job is re-runnable because
  `needs_resolution` re-selects exactly the rows still unfixed. Checkpoint it
  before running it over a materially larger candidate set.

**Alternatives rejected.**

*Crosswalk the stored Nasdaq labels.* Cheaper, no network, and wrong: it
misclassifies NTES and BILI, and it cannot be made right because the two
vocabularies disagree on membership rather than spelling.

*Adopt Nasdaq's vocabulary as canonical.* It has no `Communication Services`,
carries a `Miscellaneous` bucket with no GICS equivalent, and would require
relabelling the 198 GICS rows Wikipedia maintains on every refresh.

*Leave the collision and fix only the NULLs.* What ADR 147 asked for, and it
fails on its own terms: the frame would satisfy the NULL gate while feeding
the model a category split in half.

---

## 149. The watch universe is a sibling of the trade universe, not a relaxation of it

**Date:** 2026-08-24. **Status:** Pinned. Extends ADR 001's two universes to three. Does not move `config_hash`; does not alter `in_trade` for any row.

**Context.**

`in_trade` requires all four of `UniverseParams.required_criteria`, and
`is_tradeable` treats `None` as failing — deliberately, with the comment
*"None must fail, not raise or pass"*. That rule is right in isolation:
admitting a name judged on three criteria would silently put weaker-filtered
rows in the same population.

Its consequence was never written down. `crit_rel_return` needs 757 daily
bars, so every large new listing is excluded for roughly three years
regardless of how it trades. Measured 2026-06-30: **$1.18T across five
names** — ARM $377.3B (IPO 2023-09), SNDK $336.7B (spun from WDC 2025-02),
GEV $315.7B (spun from GE 2024-04), ALAB $82.8B, NBIS $69.9B — each passing
every criterion that *can* be evaluated.

**This is the mirror of the bias ADR 035 exists to prevent.** That ADR keeps
delisted and removed names on purpose, because dropping them is survivorship
bias and ADR 015 depends on their presence. Careful work at one end of the
population. The other end — entrants — was silently truncated for three
years, and nothing recorded it.

**Decision.**

A third membership column, `universe.in_watch`, alongside `in_train` and
`in_trade`, with `universe.watch_reason` recording *why*.

`in_watch` is a **sibling** of `in_trade`, not a relaxation. The two are
disjoint by construction, so a name graduates from watch to trade and never
holds both, and "which population is this row in" always has one answer.

```
in_watch = NOT in_trade
       AND crit_mcap AND crit_sma200_slope       -- never waived
       AND evaluation is not stale               -- ADR 135
       AND ( (crit_above_sma200 AND crit_rel_return IS NULL AND bars < 757)
           OR (crit_above_sma200 IS FALSE AND crit_rel_return IS TRUE) )
```

Two reasons, stored not derived:

- **`history`** — every judgeable criterion passes and `crit_rel_return` is
  `None` because the ticker is too new. GEV has 603 bars; its trailing
  three-year return is *undefined*, not bad.
- **`pullback`** — `crit_sma200_slope` holds while `crit_above_sma200` does
  not, so price sits below a **rising** 200-day average. 22 names, $2.75T:
  WMT, COST, WFC, TJX, GILD.

**Everything is computed for these rows** — events, indicators, entries,
exits, paths — because the backtest processes `in_trade ∪ in_watch`. A name
that graduates therefore arrives with measured history rather than starting
from zero.

**Nothing statistical or model-facing reads them.** Every statistical read
hardcodes `in_trade` and `test_events_in_trade_filter.py` fails any read
that does not. Phase 6 training filters `in_trade` as well. ADR 112's
population is untouched and stays homogeneous — which is the property that
makes this affordable.

**Rationale.**

*Why not "any three of four".* Measured 2026-08-24 at the latest evaluation:
three passing with one `None` is **6 tickers, $1.18T**; three passing with
one `False` is **247 tickers, $14.85T**. The second is not a wider
watchlist, it is the universe with the filter switched off, and it admits
names *because* they failed the test that would have excluded them. `None`
is the absence of evidence; `False` is evidence.

*Why the pullback carve-out survives that objection.* It is not "any
failure". It is one specific failure conditioned on the trend gate still
passing, and the two are mechanically distinguishable. TSLA shows the
discrimination in both directions on the same ticker:

| `as_of` | `above_sma200` | `slope` | reading |
|---|---|---|---|
| 2024-06-30 | false | **false** | real downtrend, stays out |
| 2026-03-31 | false | **true** | $1.4T dip in an intact uptrend, admitted |

A rising 200-day average with price beneath it is a pullback inside an
uptrend, which for a Bollinger mean-reversion study is the canonical setup
rather than a risk.

*Why `crit_mcap` is never waived.* It is a designed floor, not a signal, and
it is already what excludes the genuinely dangerous names. CHGG has no
`universe` row **at all** — $20B filters it before any criterion runs — so
the "penny stock after a collapse" case never reaches this decision.

*Why `crit_sma200_slope` is never waived.* It is the gate that separates a
pullback from a collapse. Waiving it collapses the two cases the pullback
reason exists to distinguish.

*Why staleness is never waived.* A sibling universe inherits every
safeguard. ADR 135 exists because Aetna, acquired 2018-11-29, passed all
four criteria at 2026-06-30 on an indicator row frozen in November 2018 —
**31 consecutive quarters `in_trade` with no bars behind any of them**.
Without this clause the watchlist fills with delisted companies that look
like discoveries.

*Why the reason is stored rather than derived.* The two populations are
admitted by different arguments and will behave differently. One flag would
make it impossible to measure whether one works and the other does not, and
it would make the notification dishonest — "too new to judge" and "pullback
in an uptrend" are different things to read at 07:00.

*Why two shortfalls is not admitted.* A new name **also** below its average
has `crit_rel_return` unknowable and `crit_above_sma200` false: two of four,
not three. Either reason returned would be a claim the row does not support
— `history` implies the trend test passed, `pullback` implies the
relative-strength test did.

**Consequences.**

- `core.universe.watch_reason` is new: pure, no IO, with `WATCH_HISTORY` and
  `WATCH_PULLBACK`.
- Migration adds `universe.in_watch` (boolean) and `universe.watch_reason`
  (text). `cscan universe` must be re-run over all 66 quarters to populate
  them — ~15 minutes, and **not** a backtest rebuild.
- **`config_hash` does not move.** The predicate is derived from criteria
  that already exist; nothing enters `Config`.
- **`jobs/poll.py`'s allowlist entry becomes false and must be rewritten in
  the same change.** It currently reads *"the poller only ever polls
  `_load_in_trade_tickers`, so every row it can reach is in trade by
  construction"*. That stops being true the moment the poller polls watched
  names — the identical failure mode as the `path_backfill` allowlist going
  stale when ADR 122 changed `run_events`.
- **One invariant changes and is restated deliberately.** Today "priced ⇒
  `in_trade`" holds and is measured at zero violations. It becomes "priced ⇒
  `in_trade` OR `in_watch`". The backtest really does price these rows; what
  changes is the population the proxy names. `test_entry_price_single_writer
  .py` and the four allowlist reasons are updated with the new sentence
  rather than left to drift.
- Notifications for watched names must say which reason admitted them. A
  watch alert that looks identical to a tradeable one is how the distinction
  is forgotten.
- **This does not reopen ADR 112.** No measured row changes population, and
  no statistic reads `in_watch`.

**Alternatives rejected.**

*Relax `required_criteria` so these names become `in_trade`.* Moves
`config_hash`, forces a full rebuild, and makes the study population
heterogeneous: "zero cells survive FDR" would then be measured over rows
admitted by two different standards.

*Poll them and price them while leaving them out of `universe` entirely.*
Produces rows that look tradeable and are labelled ineligible — the same
"two meanings in one column" defect ADR 140 diagnosed for `entry_price`.

*Derive the watchlist at read time instead of storing it.* Cheaper, and it
loses the reason. It also puts the definition in whichever view happens to
need it, which is how two definitions eventually disagree.

---

## 150. A provisional poller row is superseded at the nightly, not indefinitely

**Date:** 2026-08-24. **Status:** Pinned. Completes ADR 140, which declared the poller's row provisional without saying when the provisionality ends. Does not move `config_hash`.

**Context.**

ADR 140 decided the nightly is authoritative for every grain and the
poller's row "is provisional -- written mid-session against a partial bar,
by a process that samples every five minutes -- and it yields to the version
computed from the completed session."

**It yields only when the two rows share a key.** `events` conflicts on
`(config_hash, ticker, signal_date, signal_type, entry_kind)`. When the
nightly writes a row under a *different* `signal_type`, nothing is
overwritten: both rows survive, and the poller's keeps its observed
`entry_price`, no exit, and no cluster tagging.

**The harness then judges it as engine output**, because
`_load_events_for_config` scopes on `config_hash` alone. Found 2026-08-24,
when the harness failed three of five checks on 1,109,993 events:

```
FAIL (8)  entry_sanity      `_pre_slippage_price` divides 3bps out of a
                            price that never had slippage added
PASS      exit_sanity
FAIL (2)  return_identity
FAIL (4)  non_overlap       32 rows with NULL cluster columns
```

Every violation came from **31 poller rows written that day**, none from the
ADR 149 watch universe the same run introduced. It had never surfaced
because the previous harness run was on a Saturday, with no poller session
behind it.

**Three causes, and only the third is the one that looks obvious.**

| | rows | cause |
|---|---|---|
| Different primary type from the same fired set | 23 | AEE fired `bb_lower_touch` and `stoch_oversold`. The backtest wrote one row, `signal_type = bb_lower_touch`, `signal_types_all = {both}`. The poller wrote a second under `stoch_oversold`. |
| A close-confirmed type the poller cannot emit | part of the 23 | DE: the backtest resolved to `bear_close_above_upper` (strength 3); the poller emitted `bb_upper_touch`. DESIGN 4.8 forbids the poller writing close-confirmed types, since it cannot see the close. |
| No bar at all | 8 | DLR's 2026-08-24 bar was **rejected** by `open_outside_range` -- 35 were that day, invariant 4 working. No bar, so no detection to reconcile against. |

The first two are not price disagreements. The live quote is inside the
day's range in every case; the writers simply choose a different *primary*
from the set of types that fired.

**Decision.**

`cscan nightly` deletes rows still carrying a `poll_` `run_id` for the
session it just processed, immediately after `run_events`.

By that point the authoritative pass has had its say. A poller row that
survives it is one the nightly did not reproduce under the same key, and
under ADR 140 that row was never the authority.

**Nothing is lost, and ADR 140 already says so**: *"The observation is not
lost and is not an entry price. It lives in `signal_reports.state_json ->
'live_price'`, alongside the bands and the open that produced the call, and
in that session's `reports/poller/*.csv`, which is written before the
nightly runs and never rewritten."* All 31 rows on 2026-08-24 had a
`signal_reports` row; the CSV is committed.

**Rationale.**

*Why not change the primary key.* Dropping `signal_type` from the conflict
key would make the two rows collide and supersede naturally. It also
destroys the cell grid: `core.cells.cell_key` conditions on `signal_type`,
so `bb_lower_touch` and `stoch_oversold` are measured separately by
construction, and merging them in the key merges two genuinely different
signals into one row.

*Why not make both writers agree on the primary type.* Attractive --
invariant 2 already insists on one signal implementation, and one shared
"pick the primary from the fired set" function would fix the 23. **It cannot
fix DE.** The poller's fired set is genuinely smaller, because
`bear_close_above_upper` requires a close it does not have. Different
inputs, not different logic, so a shared rule still selects a different
primary. A fix that cannot cover its own second case is not the fix.

*Why not narrow the harness instead.* Scoping
`_load_events_for_config` to backtest-written rows would make the symptom
go away in one line. Rejected: the harness would then stop looking at rows
that really are in the study population, and the same failure returns
whenever it runs mid-session. Fix the data, not the instrument.

*Why the sweep is unconditional rather than "delete only rows a backtest
row covers".* The conditional version leaves the 8 no-bar rows behind, and
those are the least defensible of the three: a signal with no bar has no
validated event at all. The uniform rule is also the one that can be stated
in a sentence, which is what makes it checkable a year from now.

**Consequences.**

- The sweep runs inside the nightly, after `run_events`, scoped to that
  session's date and to `run_id LIKE 'poll_%'`. Same-day only: an older
  poller row is a different question and is not silently swept by a job
  that says it processes today.
- **`signal_reports.event_id` is cleared by the sweep, not left dangling.**
  Measured rather than assumed: there is **no foreign key** from
  `signal_reports.event_id` to `events.id` -- only `prediction_id` has one
  -- so a delete neither cascades nor raises. It would simply leave the
  column pointing at an id that no longer exists, and **106 rows are already
  in that state** from the ADR 145/146 stale-event sweeps.

  The observation survives regardless: `ticker`, `fired_at` and `state_json`
  are all NOT NULL, so the report is self-contained. `event_id` is nullable,
  so the sweep sets it to NULL first. A report saying "no surviving event"
  is honest; one pointing at a deleted id is a reference that reads as
  meaningful and is not.
- A poller row for a name whose bar was rejected disappears at the nightly.
  That is correct and is the same reading invariant 4 already applies to
  the bar itself.
- The harness's population is unchanged in scope. It still validates every
  row for the config, which is the property that made this defect visible
  rather than silent.

---

### Consequence found in production, 2026-08-28

**Nulling `event_id` is only safe if every reader stops using it, and one
did not.** The sweep's justification is that `signal_reports` is
self-contained — `ticker`, `fired_at` and `state_json` are NOT NULL — so
clearing the link "preserves the observation". That is true of the table.
It was false of `v_screen_live`, which resolved `fired_at` through
`r.event_id = e.id` and therefore showed nothing for any swept report.

The visible symptom was that **every intraday detection disappeared from the
site after each nightly**, leaving only the opening burst, so the screener
looked like the poller only ever fired at 06:45. Of 175 reports on
2026-08-28: 90 resolved (all 06:45), 61 nulled by this sweep (06:45–12:52),
24 dangling (07:04–12:37).

Fixed in `d5e91a7c3b48` by matching on `(ticker, signal_date)` instead.

**The general rule this earns:** a cleanup that deliberately breaks a
reference must name the readers of that reference, because "the row still
holds the information" and "the query can still find it" are different
claims, and only the first was checked here. No error is raised on either
side — the view simply returns NULL, which renders as a blank cell.

## 151. `run_events` does not tag clusters

**Date:** 2026-08-24. **Status:** Pinned. Enforces Ruling C5, which already assigned the cluster columns to the backtest exclusively. Does not move `config_hash`.

**Context.**

Ruling C5 gives `cluster_id`, `seq_in_cluster`, `is_cluster_head` and
`days_since_head` to `run_backtest` **exclusively**. `run_events` was
tagging them anyway, by calling `_tag_clusters` over its own detections
before the upsert.

The columns are correctly absent from `_RUN_EVENTS_UPDATE_COLUMNS`, so an
existing backtest-tagged row was never overwritten. **Rows this job
*inserts* were another matter**: their tags came from `_tag_clusters` run
over the nightly's five-day window, which cannot see a head that fired
before it.

Found 2026-08-24 by `_check_non_overlap`, the last failing check in a
harness run where the other four passed:

```
DKNG  short  2026-08-17 -> 2026-08-24   5 trading bars
EXR   long   2026-08-17 -> 2026-08-24   5 trading bars
NTNX  short  2026-08-17 -> 2026-08-24   5 trading bars
STZ   short  2026-08-17 -> 2026-08-24   5 trading bars
```

Each pair sits exactly at `ExitParams.max_hold_days`, the boundary the check
fails on. In every case the 08-24 head was inserted by `run_events`, blind
to the 08-17 head the backtest had already tagged.

All eight rows are `in_trade = false`, unpriced ADR 122 detections. That is
why only one check caught it: `entry_sanity` and `exit_sanity` skip unpriced
rows and `return_identity` skips rows with no `gross_ret`, so
`_check_non_overlap` -- which keys only on `is_cluster_head` -- was the sole
check reaching this population.

**Decision.**

`run_events` does not tag clusters. `_tag_clusters` is no longer called from
it, and the four columns are absent from the rows it writes rather than
written NULL.

An insert therefore takes the column default (NULL), and the backtest tags
the row when it next runs. `_tag_clusters` itself stays -- the backtest is
its real caller.

**Rationale.**

*Why not widen the window instead.* `run_events` could load each ticker's
prior heads and tag correctly. It is the most faithful fix and it was
rejected as work in the nightly's hot path to maintain a column the job does
not own. Ruling C5 already says who owns it; the defect is that the ruling
was not enforced.

*Why not scope the harness check instead.* Narrowing `_check_non_overlap` to
`in_trade` would have passed the run and left the mis-tagging in place.
Rejected for the reason ADR 150 gives: fix the data, not the instrument. It
would also have been the second check narrowed in one day.

*What this does not cost.* The screener reads `v_screen_live` (ADR 119),
which filters `entry_kind = 'touch' AND in_trade` and has never looked at
`is_cluster_head` -- its own documentation notes the column is "null while
the poller has written the row and clustering has not run", so NULL is
already an expected state there. `v_screen` does filter it and is read by
nothing; it survives only in comments.

*What this does cost, and it is worth stating plainly.* `cell_stats` filters
`AND is_cluster_head`, so the cluster columns **are** load-bearing for
ADR 112 -- DESIGN 5.3's "non-overlapping, clean standard errors" depends on
them, and without the filter one market move is counted many times and the
standard errors shrink for no real reason. Nothing here weakens that: the
statistics read priced backtest rows, and the backtest still tags them.

**Consequences.**

- 2,102 existing rows had their tags cleared, scoped by writer rather than
  by the four that collided: every tag this job wrote came from the same
  too-narrow window and is unreliable for the same reason. Overlapping
  pairs afterwards: **0**.
- A fresh nightly detection carries no cluster tag until a backtest runs.
  That is honest -- the tag would have been a guess made from five days of
  context -- and invisible to every consumer.
- `_check_non_overlap` keeps its full scope, so it still reaches rows the
  other four checks skip. That property is what surfaced this.

**A related question, raised and deliberately left where it was.**

The user's original intent for `events` was that every fire is a separate
observation -- averaging down is real, bleeding out of a long is real, and
different entries against a shared exit produce genuinely different returns.
That intent was never recorded, and cluster-head filtering in `cell_stats`
quietly encodes the opposite.

Decided 2026-08-24 to keep the filter, on the grounds that it changes
nothing today and the alternative is not free. `n_eff = n / (1 + rho(c_bar -
1))` already corrects **cross-sectional** dependence, when many tickers fire
on one market move. Cluster-head filtering corrects **serial** dependence,
one ticker firing repeatedly inside a single holding window. Dropping it
without building the serial equivalent would raise `n` and narrow every
interval -- the direction that manufactures significance, and with no way
afterwards to tell a real edge from one move counted four times.

Measuring both arms is the honest way to answer it, and is left for when the
answer is wanted rather than folded in here.

---

## 152. Postgres on the Pi waits for the network rather than binding a wildcard

**Date:** 2026-08-25. **Status:** Pinned. Enforces PI_MIGRATION §2, which already forbade a wildcard listener. Does not move `config_hash`.

**Context.**

PI_MIGRATION §2 sets `listen_addresses = 'localhost,192.168.1.30'` so the
serving database is reachable from the LAN and nowhere else, and says
plainly: *"Do not use `0.0.0.0` or `0.0.0.0/0` here."*

The first unattended reboot broke that. `postgresql@17-main` starts before
wlan0 has its address, so the named address does not exist yet:

```
01:23:35 LOG:      could not bind IPv4 address "192.168.1.30": Cannot assign requested address
01:23:35 WARNING:  could not create listen socket for "192.168.1.30"
01:23:35 LOG:      listening on Unix socket "/var/run/postgresql/.s.PGSQL.5432"
```

**Postgres does not abort when one of several listen addresses fails.** It
warns, binds what it can, and starts. `systemd` therefore reports the unit
`Started`, `pg_lsclusters` reports `online`, and the cluster is up on
loopback only. Every LAN client fails with connection refused while every
local check says the database is healthy.

The immediate fix was `listen_addresses = '*'`, which works and gives up the
property §2 exists to protect. `*` binds `0.0.0.0` **and** `::`, and the Pi
holds a globally routable `2600:6c50:...` address with no NAT in front of
it. `pg_hba.conf` covers `192.168.1.0/24`, so an IPv6 connection fails
closed on authentication -- but that leaves one layer where the design
called for two, and the surviving layer is the router's inbound firewall.

**Decision.**

`listen_addresses` stays narrow. A systemd drop-in makes the unit wait for
the network instead:

```ini
# /etc/systemd/system/postgresql@17-main.service.d/override.conf
[Unit]
After=network-online.target
Wants=network-online.target
```

The stock template orders on `network.target`, which means "networking is
configured", not "an address is assigned". `network-online.target` is the
one that waits for the second.

**Rationale.**

*Why not keep `'*'` and rely on `pg_hba`.* It is one line and it works. It
also converts a two-layer control into a one-layer one, on the one interface
family that has no NAT. The failure mode is not "someone guesses the
password" but "a router firmware update changes an inbound default", and
that is exactly the class of event §2 was written against.

*Why not `ExecStartPre` polling for the address.* More robust, since it
tests the actual precondition rather than a target that approximates it. Held
in reserve: it is a retry loop in a boot path, and `network-online.target`
turned out to be sufficient here. Reach for it if this recurs on wifi.

*Why the diagnosis took four wrong turns, which is the durable lesson.* The
outage presented as "the site is down", and the site was never down -- the
web unit reached `Ready in 6.8s` at boot and the browser was holding stale
chunk hashes. Avahi was restarted by hand at the same time as the Postgres
fix and got the credit for it; its log later showed it registering
`192.168.1.30` eight seconds into boot, unprompted, on the failing run. The
proposed Avahi drop-in and an IPv6 disable were both fixes for problems that
did not exist.

What settled it was reading the writer's own log rather than the
supervisor's. `journalctl -u postgresql` shows `Finished` because Debian's
`postgresql.service` is an empty oneshot wrapper; `journalctl -u
postgresql@17-main` shows `Started` because Postgres genuinely did start.
Only `/var/log/postgresql/postgresql-17-main.log` records that it started
degraded. This repeats the pattern CLAUDE.md already records for `psql`
exiting 0 on a shared-memory failure: **a success status from the process
supervisor is not evidence about what the process accomplished.**

**Consequences.**

- Verified by reboot on 2026-08-25, not by inspection. Booted 01:57:05;
  `grep -c 'could not bind'` stayed at **1** (the pre-fix occurrence), and
  the workstation reached `192.168.1.30:5432` 29s after the machine dropped.
  Web over IP and over `capitalscan.local` both answered 200 at 39s with
  nothing restarted by hand.
- The Pi's full boot to serving is **~39 seconds**. Anything checked inside
  that window reads as an outage. Two dead ends in this session came from
  exactly that.
- `192.168.1.30` is still a DHCP address, so this breaks the day the lease
  moves -- now with a clean `could not bind` line naming the cause. The
  reservation is still open in PI_MIGRATION's closing section.
- The verification is `grep -c 'could not bind'` on the cluster log after a
  reboot. Not `systemctl is-active`, which was true throughout the failure.


---

## 153. The poller pushes to serving every tick

**Date:** 2026-08-25. **Status:** Pinned. Extends ADR 053 with a second sync path and gives ADR 150's sweep a second target. Does not move `config_hash`.

**Context.**

The serving store updated once a night. `cscan nightly` ends with
`run_sync`, and nothing else wrote to it, so the deployed site showed the
previous night's state all day while the workstation showed live signals.

That was correct while serving was Neon and the site was a public copy. It
stopped matching intent when serving moved to a Pi on the LAN (ADR 152):
the user's stated reason for the migration was *"having live updates on a
website not locally served here."*

**Three things had to be true before this was safe, and two were already.**

`sync.py` excluded `bars_live` and `quotes_live` deliberately, and said
why: a nightly copy of a five-minute table is a price frozen at the last
sync wearing a live label, *"and worse remotely because nobody there can
see the poller is not running."* That is ADR 131 and ADR 134's failure.

Re-reading both: their protections live in the **view and API layers**, not
in sync. ADR 131 polls `GET /api/live` every 45 seconds client-side and
prints when it last re-read, so a failed poll is legible -- the price holds
and the clock beside it stops. ADR 134's `market_is_open()` NULLs
`live_price` outside ET 09:30-16:00 and keeps `live_price_ts`. Both apply
on the Pi unchanged, because the Pi runs the same Next.js app against the
same views.

So the objection was to the **frequency**, not the tables. At one copy per
tick the serving store is in the position the workstation is already in.

The third thing was missing: **nothing could distinguish a quiet session
from a dead poller.** `stale_after_days = 2` is day-grained, built for a
missed nightly, and cannot see a poller that died at 07:15. Without it, an
empty screen and a stopped writer look identical -- which is the ADR 131
failure arriving by another route.

`poller_sessions` already had the shape and was written once at session
end. Moving that upsert into the tick loop makes it a heartbeat at no
schema cost.

**Decision.**

`run_live_sync` copies the poller's own footprint to serving after every
tick: `poller_sessions`, the `runs` row `events.run_id` points at,
today's `touch` events, their `signal_reports`, `bars_live` and
`quotes_live`.

`poller_sessions` ships first. `ended_at` now means "last tick", not
"finished".

**The nightly sweep gains a second target.** ADR 150 deletes this session's
unreconciled poller rows from research; those rows are now already on
serving, and `run_sync` never deletes. So `_sweep_provisional_poll_rows`
runs against the serving engine too, before `run_sync`.

**Rationale.**

*Why a separate table list rather than widening `_tables()`.* The nightly
exclusion is still right for the reason it documents. Widening it would
ship the live tables at nightly frequency as well, which is the original
bug. Two lists, two frequencies, one test holding the line.

*Why an `id` watermark on `events` and `signal_reports` and not on the
other four.* Neither has an `updated_at`, both `id` columns are bigint
sequences, and the poller never rewrites a key it has already fired
(`_already_fired`) -- so a high-water id is exact, and a tick ships what it
produced rather than the session so far.

`bars_live` takes no watermark: it is keyed `(ticker, session_date)`, so a
tick overwrites each ticker's row and the table must ship whole. A
watermark there would send each ticker once and never again, freezing the
deployed candle at the day's first tick while everything else moved. That
is worse than not shipping it, because it looks live.

`quotes_live` is keyed `(ticker, ts)` and is therefore **append-only**, so
it takes a clock watermark instead. The first version of this design
assumed it behaved like `bars_live`; `pg_constraint` said otherwise. Left
alone it would have re-shipped every quote written so far on every tick,
growing quadratically across a 78-tick session. Checking the six conflict
keys against the catalogue is what caught it, which is the habit `sync.py`'s
own docstring already recommends after three keys were guessed wrong.

*Why no `run_job` and no `_pin_config_hash` on the live path.* The poll's
own run row already accounts for the work; ~78 ticks a session would
otherwise write 78 `runs` rows describing a copy. The GUC does not change
intraday.

*Why a failed push never fails the poll.* Research is the source of truth
and is written before the push runs. A sleeping Pi, a moved DHCP lease, or
an unset `DATABASE_URL_SERVING` degrade to "the site is behind", not to
"the session lost a tick". The watermark does not advance on failure, so
the next tick re-ships what this one could not and no catch-up path is
needed.

*What was nearly built and was not.* A new one-row `live_heartbeat` table
with its own migration, before noticing `poller_sessions` already existed
and was merely written at the wrong moment. Recorded because the reflex to
add schema ahead of reading what is there cost the better part of a design
pass.

**Consequences.**

- The deployed site matches the workstation to within one sync round-trip.
  The lag the reader actually sees is the poller's own five-minute write
  interval, which is the same locally.
- Serving now holds rows ADR 140 classifies as provisional, visible before
  the nightly confirms them. That is the intended trade and the user's
  stated reading: *"not authoritative also doesn't mean not useful."* The
  sweep is what keeps it bounded to one session.
- **The serving sweep is load-bearing and silent if dropped.** Without it
  the serving store keeps every row the nightly rejected -- the no-bar
  rows, the wrong-primary-type rows -- accumulating a few a day forever,
  diverging in exactly the population research judged unreliable.
  `test_sync_live.py` asserts both sweeps exist and their order.
- A serving `runs` row carries status `'running'` mid-session; the
  nightly's full sync corrects it.
- Volume: 9 to 85 `touch` rows a session, measured over six sessions, plus
  ~450 `bars_live` rows a tick.


---

## 154. An ETF is in the trade universe unconditionally

**Date:** 2026-08-25. **Status:** Pinned. Amends ADR 149's hard `crit_mcap` requirement for funds only. Completes ADR 147 by giving the same list a membership meaning. Does not move `config_hash`.

**Context.**

ADR 001's four criteria ask a **company-shaped** question. `crit_mcap` is
shares times price, which for a fund is net assets rather than
capitalisation. `crit_rel_return` needs 757 sessions, which a fund launched
last year cannot have and cannot acquire by being right about anything.

Applied to funds, they produced an outcome decided by **data availability
rather than by the funds**. Measured 2026-08-25 after ingesting all four:

    QQQ    5,282 bars   mcap $289B   in_trade
    SPY    5,510 bars   mcap $685B   in_trade
    VOO    4,013 bars   mcap NULL    excluded
    IBIT     656 bars   mcap NULL    excluded

QQQ and SPY qualify because Yahoo happens to serve their share counts.
`cscan shares` resolves neither VOO nor IBIT, and SEC serves no
companyfacts for an ETF by design.

**VOO failed on nothing else.** `crit_above_sma200`, `crit_sma200_slope`
and `crit_rel_return` all passed. A ~$600B S&P 500 tracker was excluded
from a study *seeded from S&P 500 membership* by one missing number.

ADR 149 makes this worse rather than better: `watch_reason` requires
`crit_mcap` to be true, so a fund with no share count falls out of the
watch universe as well. Neither population, on a data gap.

**Decision.**

An ETF is in the trade universe unconditionally. `ETF_TICKERS` membership
alone admits it: polled, full history of bars and indicators, events
generated, no criteria applied.

`core.universe.is_tradeable_instrument(ticker, criteria, required)` is the
new entry point. `is_tradeable` is unchanged and stays ticker-blind.

`in_train` is now False for a fund, agreeing with ADR 147 rather than
leaving the row telling two stories.

**The `crit_*` columns are still written as measured.** VOO's row says
`in_trade = true` and `crit_mcap = NULL` together. The row records both
that the fund was admitted and that it did not pass, which is the honest
shape; a row claiming `crit_mcap` where none was computed is the quiet lie
invariant 4 exists to refuse.

**Rationale.**

*Why not find a third source for ETF units outstanding.* It fixes the
cause and was the preferred option until the criteria themselves were
examined. Net assets is not market capitalisation, and 757 sessions is not
a thing a 2024 fund can have. A better share count would admit VOO and
leave IBIT excluded for a reason that is about the calendar rather than
about IBIT. The criteria are the wrong instrument here, not the data.

*Why not exempt only `crit_mcap`.* It admits VOO and not IBIT, which is
the same availability-driven split one criterion further down. If the
criteria do not apply to funds, they do not apply.

*Why this is safe, and it rests entirely on one distinction.*
`ETF_TICKERS` and `SEC_NON_FILER_TICKERS` were deliberately separated in
ADR 147: the first answers "is this an instrument rather than a company",
the second "does SEC serve companyfacts". That first question is exactly
the one this exemption turns on, and it is answered by explicit membership
rather than inferred from a missing field -- which ADR 147 already insists
on, because an ETF has *no* sector while an equity with a blank sector has
an unpopulated one, and both render as NULL.

*Why the exemption lives in `core/` and not at the call site.* Invariant 2.
`jobs/compute.py` and `research/candidates.py` both decide membership, and
ADR 129 records what two copies of `_in_trade` cost when they drifted.

*What this does not do.* It does not admit an equity on a missing input.
`test_etf_universe_exemption.py::test_an_equity_still_has_to_pass` is the
guard, and ADR 129 is why it matters: `in_trade` failing open admitted
18,805 events on 566 tickers that had never been evaluated.

**Consequences.**

- All four ETFs are `in_trade` as of 2026Q2 and will be polled from the
  next session.
- **The study population grows, so ADR 112 wants re-measuring**, for the
  same reason ADR 148's sector backfill did. QQQ's 34,687 events were
  always in it; SPY, VOO and IBIT now join as their events are generated.
  A fund's events entering `cell_stats` is a real change to what the cell
  grid measures, and it should be measured rather than assumed neutral.
- **Only 2026Q2 is evaluated.** The other 65 quarters are unevaluated for
  all three new tickers, so they contribute no history yet. Measured at
  2m23s per quarter for a four-ticker subset, that backfill is ~2.6 hours
  and belongs in an overnight slot. Recorded in `BACKLOG.md`.
- IBIT is admitted while sitting below its SMA200 with a negative slope.
  That is the intended reading of the decision -- membership is not a view
  -- and DESIGN's entry rules still govern whether anything fires.
- `universe_watch_consistent` is satisfied without change: `watch_reason`
  returns `None` for anything `in_trade` accepts, so an admitted fund is
  never also watched.


---

## Open item (2026-08-25): ADR 113's check 5 names a baseline that cannot be built

**Not a decision made here.** Recorded with its cost so it can be made.

ADR 113's fifth promotion check reads:

> the model's out-of-sample pinball loss must beat **the unconditional
> baseline** -- the same **per-ticker-year** empirical distribution the cell
> grid measured against, fit with no features.

Those two phrases describe different objects, and the second one cannot be
constructed across ADR 019's split. Measured 2026-08-25:

    train years      2010-2021        1,649 ticker-year keys
    validate years   2022-2023          430 ticker-year keys
    overlap                              0

The split is **temporal**, so no ticker-year appears on both sides. A
per-ticker-year quantile fitted on train has nothing to look up for any
validation event; every row falls back to a global value. Measured both
ways, the twenty head losses agree to five decimal places -- which is the
symptom, not a coincidence.

The phrase is inherited from the cell grid, where per-ticker-year baselines
were computed **within** sample (`research/baselines.py`, ADR 062). That is
a coherent thing to do for a hit rate measured in the same period. It does
not transfer to an out-of-sample check.

**The reading taken for now** is the global unconditional quantile of the
training labels: strictly no features, fitted on train, scored on validate.
It is the loss-minimising constant, so a model that cannot beat it has
extracted nothing from twenty-one features that one number does not carry.
`core/pinball.py::unconditional_quantile` implements it.

**The bar it sets**, weighted by `1/|cluster|`, on 125,714 train and 26,788
validate rows:

| head | τ=0.05 | τ=0.25 | τ=0.50 | τ=0.75 | τ=0.95 |
|---|---|---|---|---|---|
| `fwd_ret_5d` | 0.00573 | 0.01457 | 0.01693 | 0.01376 | 0.00541 |
| `fwd_ret_10d` | 0.00806 | 0.02110 | 0.02437 | 0.01945 | 0.00736 |
| `peak_ret_5d` | 0.00301 | 0.01033 | 0.01529 | 0.01488 | 0.00648 |
| `peak_ret_10d` | 0.00358 | 0.01314 | 0.01985 | 0.01922 | 0.00811 |

**The alternative, and why it is not obviously wrong.** A per-ticker
baseline *without* the year -- fitted on each ticker's training history and
applied to its validation events -- is constructible, since tickers do
overlap across the split. It is a harder bar, and arguably the fairer one:
a model that only learns "AAPL moves more than KO" has learned something a
per-ticker constant already knows.

Choosing it would make check 5 stricter and make the ADR 113 kill criterion
more likely to fire. That is a reason to consider it, not a reason to avoid
it -- but it is a change to a pre-registered criterion and so belongs to
whoever set the criterion, not to the session that noticed the wording.


---

## 155. Quantile coverage fails and DESIGN §7.6 has no repair for it

**Date:** 2026-08-25. **Status:** Provisional — **a decision is required and is not made here.** Four options with their costs. Blocks the Phase 6 gate.

**Context.**

Measured on validate 2026-08-25, realised fraction at or below
$\hat{Q}_	au$:

| | τ=0.05 | τ=0.25 | τ=0.50 | τ=0.75 | τ=0.95 |
|---|---|---|---|---|---|
| **target** | 0.05 | 0.25 | 0.50 | 0.75 | 0.95 |
| `terminal_h5` | 0.087 | 0.328 | 0.553 | 0.760 | 0.935 |
| `terminal_h10` | 0.090 | 0.335 | 0.544 | 0.761 | 0.937 |
| `peak_h5` | 0.077 | 0.297 | 0.527 | 0.738 | 0.934 |
| `peak_h10` | 0.073 | 0.285 | 0.503 | 0.724 | 0.925 |

Both tails err **outward**: too much mass below $\hat{Q}_{0.05}$ and too
little below $\hat{Q}_{0.95}$. A nominal 90% band covers about 85%. The
lower half is worse — every head over-covers at τ=0.05 and τ=0.25 by 45–75%
in relative terms.

This is the failure DESIGN §7.6 names: *"The product **is** the
probability, so calibration is the metric."* Pinball loss rewards being
close on average; coverage asks whether the number means what it says.
**Eighteen of twenty heads won check 5 while failing this.**

**§7.6's repair does not apply.** It specifies isotonic regression fitted
on validation, *"applied to every binary head"*, and says quantile heads
are **"checked by coverage rather than recalibrated"**. ADR 113 retired
every binary head. So the design prescribes a repair for heads that no
longer exist and prescribes none for the heads that do — the same staleness
class as DESIGN §7.4 and the Phase 6 gate's Brier-score item.

**A likely cause, not yet tested.** DESIGN §7.5's hyperparameters are
deliberately conservative for an effective sample near 8,000:
`num_leaves=15`, `max_depth=4`, `min_child_samples=100`, `lambda_l2=5.0`.
Every one of those shrinks predictions toward the centre of the training
distribution. **Under-dispersion is the expected consequence of heavy
regularisation on a quantile fit**, and the observed error is exactly
under-dispersion. That makes "the fan is too narrow" a plausible artifact
of the fit rather than a property of the data — and it is cheap to test.

**The options.**

**A. Test the cause before patching the symptom.** Relax regularisation
(`lambda_l2` down, `num_leaves` up) and re-measure coverage. Costs one
re-run — ~5 minutes for the fan, measured. Consumes no data split, and if
it works the model is calibrated rather than corrected. Risk: relaxing
regularisation on a thin effective sample is what the conservative
parameters were chosen to prevent, so it may buy coverage at the cost of
out-of-sample loss. Both are measurable in the same run.

**B. Quantile recalibration.** Learn a monotone map $	au \mapsto 	au'$
on a calibration split such that realised coverage at $	au'$ equals
$	au$, then serve $\hat{Q}_{	au'}$. Cheap, standard, preserves the
fitted shape. **Consumes a calibration split.**

**C. Conformalised quantile regression.** Widen each interval by the
empirical quantile of the conformity score on a calibration split. Gives a
finite-sample marginal coverage guarantee, which is stronger than anything
else here. **Consumes a calibration split**, and widens uniformly, so it
repairs marginal coverage without fixing conditional coverage.

**D. Ship nothing until the fit meets coverage unaided.** Strictest and
most faithful to §7.6's stated position that quantile heads are checked
rather than recalibrated. Costs whatever A takes, with no fallback if A
fails.

**The cost B and C share, and it is the real constraint.** Both need a
calibration set that is neither train nor the thing coverage is verified
on. Validate is **26,788 rows**. Splitting it gives ~13,400 to calibrate
and ~13,400 to verify, halving the precision of both. The holdout is not
available — it is evaluated once, at the end, and spending it here would
end the study's only unbiased estimate on a calibration step.

**Recommendation, which is not a decision.** Run **A** first. It is the
only option that addresses the cause, it consumes no data, it takes
minutes, and its result narrows the choice: if coverage comes right, B and
C are unnecessary and D is satisfied. If it does not, the miss is a
property of the data and **C** is the honest repair, with the validate
split halved and that stated wherever the numbers appear.

---

### Measured 2026-08-25, after the options above were written

**Option A was tested and is ruled out.** Four regularisation settings,
coverage and validation loss measured together so a setting buying coverage
by predicting worse could not hide:

| variant | mean abs coverage error | sum loss |
|---|---|---|
| baseline (§7.5) | 0.0386 | 0.05497 |
| `lambda_l2=1.0` | 0.0384 | 0.05497 |
| `lambda_l2=0`, 31 leaves, depth 6 | 0.0394 | 0.05501 |
| `lambda_l2=0`, 63 leaves, depth 8, `min_child=20` | **0.0399** | 0.05513 |

Relaxation does not improve coverage. It degrades it slightly and degrades
loss slightly. `peak_h5` worsens monotonically, 0.0258 → 0.0285. The
regularisation hypothesis in this ADR was wrong.

**The root cause is a regime shift, and the proof is a model with no
features.** Applying the train-fitted *unconditional quantile* — a
constant, no inputs at all — to validate reproduces almost exactly the same
miss:

| τ | fitted model | constant, no features |
|---|---|---|
| 0.05 | 0.087 | 0.087 |
| 0.25 | 0.328 | 0.333 |
| 0.50 | 0.553 | 0.536 |
| 0.75 | 0.760 | 0.730 |
| 0.95 | 0.935 | 0.926 |

**So the coverage failure is not the fit, the regularisation, or the
features.** The label distribution moved between the two splits:

    fwd_ret_5d      train      validate      shift
      q05         -0.05790    -0.07603     -0.01812
      q95          0.05915     0.07049     +0.01133
      sd           0.04156     0.04713     +13%

Train is 2010–2021, validate is 2022–2023. Validate is 13% more volatile
with both tails pushed outward. A fan fitted on the calmer era is too
narrow in the more violent one, necessarily, and that accounts for the
entire observed miss.

**The uncomfortable part.** `vix_close`, `rv_pct_252d` and `bb_width_pct`
are all features, so the model *can* see contemporaneous volatility and
still under-disperses. It learned the map from those features to future
dispersion during a low-volatility decade, and the map did not transfer.
Conditioning on volatility is not the same as conditioning on the level of
volatility being unprecedented in the training data.

**Corrected 2026-08-25, later the same day.** Three further diagnostics
show "entirely a regime shift" was too strong.

Coverage measured **inside train**, on fold-validation years 2015–2021,
gives mean absolute error **0.018** against **0.039** on validate. Half the
miss exists within the training era. Split by validate year, **2023 scores
0.018 and 2022 scores 0.047**: 2023 is as well calibrated as a normal
in-train year and the failure is almost entirely 2022. And training saw VIX
from 9.1 to 82.7 while validate spans 12.1 to 36.5, so nothing here is
out-of-range volatility.

So there are **two** components: a stable fit-induced under-dispersion of
about 0.018 present every year, and a 2022-specific excess on top. The
first is consistent and therefore correctable. The second is a mid-VIX
grinding drawdown the features do not describe.

**The options are re-cast by this.**

**A is closed.** Measured, not argued.

**B and C are stronger than the first correction suggested, if fitted on
the right period.** The stable 0.018 component is consistent across 2015–
2021 and 2023, so a calibration fitted on normal years repairs it and
transfers. What must **not** happen is fitting on 2022: that absorbs a
shock into the band and leaves it too wide for a year resembling 2023,
where the model is already nearly right. The calibration period is now the
decision, not the technique.

**D means something different now.** "Wait for a fit that meets coverage
unaided" is, given this finding, waiting for a model that anticipates
volatility-regime change. That is a much larger claim than the one Phase 6
set out to test, and nothing in ADR 112's evidence suggests it is
available.

**A fifth option this measurement creates.** Report coverage **as a
property of the era** rather than repairing it: serve the fan with its
measured train-era calibration stated, and treat a coverage miss on new
data as a *regime signal* rather than a model defect. This is the only
option that does not claim something untrue, and it is the least useful to
a reader who wants a number. It should be considered precisely because it
is the honest one.

**Recommended sequencing, still not a decision.** The choice is now between
C (marginal coverage, era-bound, useful, and requiring the validate split
be halved) and E (honest, weaker, no data cost). B is dominated by C, which
offers a finite-sample guarantee for the same data cost.

---

**What must not happen.** Serving any head at its current calibration. A
reader told "5% chance of a move below X" who sees it 8.7% of the time has
been handed a wrong number, and invariant 8 exists because that claim has
to hold.

---

### Decided 2026-08-26 — **option C, calibrated on normal years, excluding 2022**

**Status: pinned.** User decision, taken against the measurements above.

Conformalised quantile regression. Each interval is widened by the
empirical quantile of the conformity score, giving a finite-sample marginal
coverage guarantee -- the only option here that guarantees anything.

**The calibration period is part of the decision, not an implementation
detail.** Fit on **2015-2021 and 2023**; **exclude 2022**.

That follows from the decomposition: a stable fit-induced under-dispersion
of ~0.018 is present in every ordinary year, and 2022 carries a further
excess on top (2022 scores 0.047, 2023 scores 0.018, in-train years score
0.018). Calibrating on the stable component repairs it and transfers.
Calibrating on 2022 absorbs one regime's shock into the band permanently,
leaving it too wide for a year resembling 2023 where the fan is already
close to right.

**What this costs and what must be said wherever the numbers appear.**

- Validate is **26,788 rows** and gets split. Both the calibration estimate
  and the coverage verification lose precision, and that halving is stated
  beside any coverage figure derived from it.
- The guarantee is **marginal, not conditional**. Coverage holds on
  average across the fan; it does not promise coverage within any
  particular cell, drawdown bucket or volatility regime.
- The calibration is **era-bound by construction**. It repairs the
  component that was stable across 2015-2021 and 2023. It does not
  anticipate the next 2022, and nothing here claims it does.

**Holdout is not touched.** It is evaluated once, at the end. Spending it
on calibration would end the study's only unbiased estimate on a
preprocessing step.

**Option E is not adopted, and its point is kept.** Reporting coverage as
an era property claims nothing untrue, and the reason to prefer C is that
Phase 6 exists to produce a calibrated number rather than a caveat. The
honest part of E survives as the disclosure requirements above: a coverage
miss on new data is still evidence of regime change, and is to be read that
way rather than as a bug.


---

## 156. ETF market cap: `netAssets` disagrees with `sharesOutstanding`

**Date:** 2026-08-26. **Status:** Provisional — **a decision is required and is not made here.** Investigated in response to VOO and IBIT carrying no market cap.

**Context.**

ADR 154 admits ETFs to the trade universe unconditionally, because
`crit_mcap` could not be judged for VOO and IBIT: `cscan shares` resolves
neither, so `mcap_usd` is NULL. The obvious repair was to read `netAssets`
instead, which Yahoo publishes for all four funds.

Measured 2026-08-26:

    SPY    sharesOutstanding 917,782,016   netAssets   $795.3B
    QQQ    sharesOutstanding 393,100,000   netAssets   $452.8B
    VOO    sharesOutstanding None          netAssets $1,686.9B
    IBIT   sharesOutstanding None          netAssets    $46.5B

**The two fields do not agree.** For a fund, price times shares *is* net
assets by construction -- that identity is what a NAV means. It does not
hold here:

    SPY    netAssets/price = 1,038,381,651   vs shares   917,782,016   ratio 1.131
    QQQ    netAssets/price =   637,101,310   vs shares   393,100,000   ratio 1.621

Thirteen percent apart for SPY and **sixty-two percent** for QQQ. One of the
two numbers is wrong, or they are measured at different times, or
`netAssets` for QQQ counts something the share class does not.

**This is what makes it a decision rather than a patch.** Switching to
`netAssets` would not merely fill two NULLs. It would move QQQ's recorded
market cap from **$289B to $453B**, a 57% change to a value that already
exists, is stored across 66 quarters, and feeds `crit_mcap`.

**What is not at stake.** Neither fund's membership changes: ADR 154 already
admits all four regardless, and `max_mcap_usd` is $6T so nothing trips the
plausibility guard. `mcap_rank` is NULL on all 51,950 universe rows, so no
ranking is affected. The change is to a recorded quantity, not to who is
in the study.

**The options.**

**A. Do nothing.** VOO and IBIT keep NULL market caps and stay admitted by
exemption. Honest, and the exemption already exists precisely because the
criteria ask a company-shaped question. Costs nothing and hides nothing.

**B. Use `netAssets` for every ETF.** Fills the two NULLs and changes SPY
and QQQ by 13% and 57%. Defensible only if `netAssets` is the more reliable
of the two fields, which this measurement does not establish -- it
establishes that they disagree.

**C. Use `netAssets` only where `sharesOutstanding` is absent.** Fills VOO
and IBIT, leaves SPY and QQQ untouched. Attractive, and wrong in a specific
way: two funds would then carry market caps computed by different methods
that demonstrably differ by up to 62%, with nothing in the row saying which
was used. That is the `events.sector`-shaped problem again -- a column whose
meaning varies by row.

**D. Find out which field is right first.** The 62% gap on QQQ is large
enough to be a data defect rather than a timing difference, and neither
number has been checked against the issuer. Invesco publishes QQQ's shares
outstanding daily; one comparison settles it.

**Resolved the same day, from data already held.** Option D turned out not
to need the issuer. `shares_outstanding` answers it:

    SPY   917,782,016   on 2020-08-28, 2020-11-26 and 2021-03-17
    QQQ   393,100,000   on 2020-08-28, 2020-11-26 and 2021-03-17
          99 and 96 rows respectively, every one ending 2021-03-17

**The number never changes.** The same value is stamped on every date, the
series stops in March 2021, and it is the identical figure Yahoo's `info`
returns today. That is not a time series; it is one stale constant repeated.

An ETF's share count moves **daily** through creation and redemption -- that
mechanism is what holds the price near NAV. A constant share count is
therefore not a disagreeing measurement, it is a wrong one.

So the 62% gap on QQQ is not ambiguity between two plausible figures. It is
a current number against one frozen five years ago, and **QQQ's recorded
$289B is computed from a 2020 share count**.

**Recommendation: B, use `netAssets` for every ETF.** Not because it fills
two NULLs, but because the alternative is provably stale for all four. The
SPY and QQQ revisions are corrections rather than changes.

**What implementing it still needs.** `mcap_usd` is `shares * close`, so
`netAssets` cannot simply be stored in `shares_outstanding.shares` without
that column meaning two different things. Either it carries the derived
share count `netAssets / close` with a `source` that says so -- the
identity is exact for a fund, which is what makes the derivation honest
rather than a fabrication -- or `universe` learns to read an ETF's market
cap from a different place. The first is smaller and keeps one code path;

---

### Decided 2026-08-26 — **option B, implemented as (i)**

**Status: pinned.** User decision.

`shares_outstanding` carries the **derived share count** `netAssets /
close`, with `source` recording that it was derived rather than reported.
For a fund the identity `price x shares = net assets` is exact by
definition of NAV, so the division is a change of units and not an
estimate. One code path; `mcap_usd = shares * close` keeps working
unchanged and every consumer of it does too.

Rejected: teaching `universe` to read an ETF's market cap from a second
place. It is more explicit about the two being different quantities, and it
adds a branch to a path that currently has none -- for a value that the
identity makes equivalent anyway.

**Consequences, and this is not a routine backfill.**

- **QQQ's stored `mcap_usd` moves $289B -> $453B across 66 quarters, and
  SPY's by 13%.** These are corrections, not revisions: the existing
  figures are computed from a share count frozen at 2021-03-17 and repeated
  identically on every one of 96-99 rows.
- **VOO and IBIT stop being NULL**, which is what prompted the
  investigation.
- **No membership changes.** ADR 154 admits ETFs unconditionally,
  `max_mcap_usd` is $6T, and `mcap_rank` is NULL on all 51,950 universe
  rows.
- **It wants its own migration and a `RESULTS.md` note**, not a ride along
  in a nightly. Rewriting a recorded quantity across ten years of history
  should be a dated, reversible act that a reader can find later.
the second is cleaner and costs a migration.

**Also worth recording:** this is why the ETF market caps stopped being
trustworthy in 2021 without anything reporting it. `run_shares` kept
succeeding, `crit_mcap` kept passing, and the number behind it had been
constant for five years.

**What must not happen.** Option C, or any variant where `mcap_usd` is
derived one way for some rows and another way for others without the row
recording which. `SharesPlausibility.source` exists on
`shares_outstanding` for exactly this reason; whatever is decided, the
provenance has to travel with the number.

---

## 157. `events.sector` is a current snapshot, and that is accepted look-ahead

**Status.** Accepted, 2026-08-28. Amends ADR 135's look-ahead note; moved
out of `BACKLOG.md` because it is a standing trade-off rather than work
waiting to be done.

`tickers.sector` holds **one current value per ticker with no history**. A
company GICS-reclassified in 2018 therefore carries its post-2018 sector on
its 2010 events, and a model conditioning on sector is reading a fact that
did not exist at signal time. That is look-ahead, of the mild kind ADR 135
names.

**Accepted, for three reasons.** Reclassifications are rare; the
alternative is dropping the only categorical feature DESIGN §7.3 asks for;
and point-in-time GICS history is a paid data source this project does not
have. Inventing one is worse than recording the limit.

**`universe.mcap_usd` does not have this problem**, and the contrast is the
useful part: that table is evaluated quarterly and every lookup is bounded
`as_of <= signal_date`, so an event gets the market cap that was on file
when it fired. Sector has no such table to read from. Any future fix looks
like giving sector the same shape -- a dated table with an `as_of` bound --
not like patching the lookup.

**`c2b91e4a7d08` made it more visible, not worse.** That migration
populated `events.sector` from the snapshot, so the value now sits on the
event row where it reads as authoritative. The caveat is recorded in the
database itself:

    COMMENT ON COLUMN events.sector IS
      'GICS sector from tickers.sector, which has NO history: a company
       reclassified in 2018 carries its post-2018 sector on its 2010
       events. Mild look-ahead, accepted (ADR 135, ADR 157).'

so a reader who finds the column populated learns the limit from `\d+
events`, not only from this file.

**Not to be confused with the other sector entry.** "123 tickers have no
sector" is a different thing: those are preferred shares and baby bonds,
which have no GICS sector to begin with. This ADR is about the tickers that
*do* have one.

**What would reopen this.** A point-in-time GICS source, or evidence that
sector materially moves a result -- ADR 112 found nothing surviving FDR, so
the feature is not currently carrying weight that would justify buying data
for it.

---

## 158. The poller should write serving directly, not research

**Status.** Proposed, 2026-08-28. Not implemented. Amends ADR 153's
direction of travel; consistent with ADR 140's "poller rows were never
authoritative".

**The problem this solves is scheduling, not performance.** `cscan poll`
runs on the workstation and writes the **research** store, so the
workstation must be awake and free of conflicting writers for the whole
session. That single fact decides when a rebuild can run, when the machine
can be shut down, and when it can be updated. It is the binding constraint
on the development day, and it exists for no reason the data requires.

**Correction, 2026-08-28, before implementation.** The paragraph below
originally read "every poller row is provisional". That is false, and the
distinction is the hard part of this ADR.

`_sweep_provisional_poll_rows` deletes only `events` rows whose `run_id`
begins `poll`, same-day. It explicitly **preserves `signal_reports`** --
nulling `event_id` while `ticker`, `fired_at` and `state_json` stay, so
"the observation survives and says plainly that no event survived it". It
does not touch `poller_sessions` at all.

Those two tables are the durable record of what the poller saw: 1,656
reports and 18 sessions spanning 2026-08-03 to 2026-08-27, and they are why
a past date still shows fired-at timestamps. They currently live in
research and are **synced research -> serving**, which is the opposite of
the direction this ADR proposes.

**So the poller has two kinds of output, not one**, and only the first can
move:

| output | nature | may be born on serving? |
|---|---|---|
| `events` (`run_id` like `poll%`) | provisional, swept nightly | yes |
| `bars_live`, `quotes_live` | per-tick, rewritten | yes |
| `signal_reports` | **permanent observation** | no -- research needs it |
| `poller_sessions` | **permanent**, ADR 084 reads `coverage_pct` | no -- research needs it |

**The fix is a reverse path, and it must be part of the change**: nightly
gains a serving -> research pull for `signal_reports` and `poller_sessions`
before its own sweep runs. Without it, moving the poller silently stops
research accumulating the record Phase 6 is meant to analyse -- and the
loss would be invisible until someone asked a question of data that was
never there.

The alternative -- have the poller write those two to research directly and
everything else to serving -- reintroduces the research dependency and
defeats the purpose, since the workstation would still need to be awake.

**Why the `events` write is not load-bearing.** Every poller *event* row is
provisional. `_sweep_provisional_poll_rows` deletes them from research on
the next nightly, which then recomputes the authoritative version from
bars. So research receives rows, uses them as the source for the serving
push, and deletes them hours later. Nothing downstream depends on their
having been in research.

`_push_live`'s own docstring states the current direction: *"the research
store is the source of truth and has already been written by the time this
runs"*, and `run_live_sync(..., source=engine)` reads research to write
serving. This ADR inverts that for live rows only.

**Feasibility, checked rather than assumed.** The poller reads four things,
and serving carries all four:

| poller reads | on serving |
|---|---|
| `universe` — membership and `watch_reason` | yes, synced |
| `indicators` — the t-1 row | yes |
| `market_days` | yes |
| `events` — existence and id checks for dedupe | yes |

It writes `poller_sessions`, `bars_live`, `events`, `quotes_live`; serving
holds all four, because `v_screen_live` already joins `bars_live` there.

**What it removes.** The live push (ADR 153) and its failure path; the
research sweep; the concurrent-writer conflict on research during market
hours; and nightly's per-tick sync overhead. The serving sweep stays and
gets simpler.

**What it costs.**

- **A staleness contract.** The poller would read `universe` and
  `indicators` from serving, which is one sync behind. During a session
  both stores hold the previous night's data, so it is equivalent *today* —
  but a missed sync would silently poll a stale universe, and that must be
  detected rather than assumed. The serving store already has a watermark;
  the poller should refuse to start if it is older than the last trading
  day.
- **`events.run_id` references `runs`.** Serving carries a narrow subset
  (ADR 053's note in `sync.py`), so the poller's own run row has to be
  written there.
- **Losing a session's live rows if the Pi dies.** Acceptable: they are
  provisional by construction and nightly recomputes them.

**What it does not buy, stated so it is not oversold.** Not CPU or heat —
the poller sleeps five minutes between sub-second bursts. Not the ability
to move the research database, which is 22 GB against 27 GB free on the
Pi's SD card. The rebuilds remain the real load and remain on the
workstation.

**Not to be confused with running `wait_and_poll.ps1` on the Pi unchanged.**
That variant still writes research over an SSH tunnel originating from the
workstation, so it frees nothing. The value is entirely in removing
research from the live write path.

### The trading-day guard, verified against a real firing 2026-08-29

The timer fires `*-*-* 00:00:00`, every day, and `cscan poll` checks only the
time of day rather than the date, so a weekend would otherwise have polled a
closed market and written signals off Friday's stale quotes into the store
the site serves.

First real weekend under ADR 158, and it held:

    00:00:05  Started capitalscan-poller.service
    00:00:05  sudo ... psql -c 'SELECT 1 FROM trading_days WHERE d = '2026-08-29''
    00:00:05  [SKIP] 2026-08-29 is not a trading day. Nothing to poll; exiting cleanly.
    00:00:08  capitalscan-poller.service: Deactivated successfully.

Three seconds, and `Deactivated successfully` rather than `Failed`, so
`Restart=on-failure` did not retry it. **Zero `poller_sessions` rows exist
for 2026-08-29**, which is the outcome that actually matters — a session row
on a non-trading day would also have polluted ADR 084's `coverage_pct`.

### Consequence discovered in production, 2026-08-28

**A second writer makes a surrogate `id` ambiguous, and nothing announces
it.** The first live session under this ADR died at 06:56, one tick after
the open:

    duplicate key value violates unique constraint "signal_reports_pkey"
    DETAIL:  Key (id)=(21) already exists.

Serving held **1,829 `signal_reports` with `signal_reports_id_seq` at 21**.
The cause is mechanical and was invisible for as long as the design had one
writer: `run_sync` copies every row with its own explicit id, and an INSERT
that supplies an id **does not advance the sequence**. Serving had been
copied into for months and never inserted into, so its sequences had never
moved. `events_id_seq` sat at 21 against a max of 39,167,955 by the same
route.

**The crash is not the damage.** Before reaching the collision the poller
wrote **18 real reports into ids 1-18** — rows whose ids say nothing about
when they were written. They committed and survived. What kept that from
destroying history was luck rather than design: research's own ids begin at
**19**, because everything below had been purged, and `pull_live_records`
upserts on `id`. One more fire before the collision would have silently
replaced a real 2026-08-03 row on the next nightly.

Three fixes, at three different distances from the cause:

1. `run_sync` now resets every sequence on the target from the catalogue
   after copying. This is the actual repair — a sequence fixed by hand
   goes stale on the next sync, because the next sync copies the ids again.
2. `poll.assert_sequences_are_ahead` refuses at startup, because (1) only
   runs at night and a store can be wrong all day. It reads the catalogue
   rather than a list of the poller's tables, so `events` was covered
   without being named.
3. The 18 rows' `event_id` values, which pointed at provisional events
   present in neither store, were set NULL and backed up to
   `reports/poller/signal_reports_id1_18_backup_20260828.csv`.

**The 977 other dangling `event_id`s on serving were left alone, and the
distinction matters.** They point at real ids in 7.6M–30M whose events were
swept by nightly or purged by generation cleanup — a normal steady state,
since `signal_reports` is durable and poller `events` are provisional.
Those ids carry information. Ids 1-18 never identified anything.

**A caution about the shape.** `pull_live_records` keying on `id` is safe
only while the two stores' id spaces stay disjoint, which fix (1) maintains
by construction: serving's sequence is set past research's max on every
sync, so new poller rows land above anything research holds. If a future
change ever lets research allocate `signal_reports` ids again, that
assumption breaks and the key must become natural rather than surrogate.

### Consequence discovered in production, 2026-08-31

**The staleness guard counted calendar days, so it refused every Monday.**
The Pi timer fired, `wait_and_poll.sh` waited to 06:45, and `cscan poll
--serving` aborted:

```
poll target is stale: newest data 2026-08-28, last trading day 2026-08-31
(3 days behind, max 1). ... Run `cscan sync` first.
```

Nothing was wrong. Friday's data is the newest that can exist on a Monday
morning, the universe is quarterly and had not changed, and no sync was
missed. The guard did `lag = (last_trading_day - watermark).days`, which is
three across a weekend, against a `max` of one. The docstring already said
"one day" meaning one *session*; the code subtracted dates.

Fixed by measuring lag in trading sessions. `assert_target_is_current` now
takes the target's own trading calendar and counts the days in it that
fall in `(watermark, last_trading_day]`. `MAX_TARGET_LAG_DAYS` ->
`MAX_TARGET_LAG_SESSIONS`, still 1. Friday-watermark-on-Monday is one
session and passes; Friday-watermark-on-Tuesday is two and still refuses,
because a Monday-night sync really would have been missed. A Friday before
Labor Day to the Tuesday after is also one session.

The calendar is read in the same preflight connection as the watermark, so
a weekend or an exchange holiday can never inflate the count and the guard
stays a pure function testable with literal date lists.

**The `2026-08-31` session was lost regardless.** The guard fired at 06:45;
by the time it could have been made current the 13:00 close had passed. The
authoritative Aug 31 events come from that night's nightly, as always for
provisional poller rows.

**Second finding, same session: the sequence bug is not serving-only.**
Running `scripts/wait_and_poll.ps1` on the workstation as a fallback hit

```
duplicate key value violates unique constraint "signal_reports_pkey"
DETAIL:  Key (id)=(1832) already exists.
```

against **research**. `sync.pull_live_records` copies `signal_reports`
serving -> research with explicit ids, and an INSERT that supplies an id
does not advance the sequence, so research's `signal_reports_id_seq` froze
at 1832 while `max(id)` climbed to 1863 through the nightly pull. The
fix from the 2026-08-28 consequence, `assert_sequences_are_ahead`, guards
only the `--serving` path (`cli.py`, inside `if serving:`), so the
research-writing path has no equivalent check. `run_sync`'s sequence reset
also targets serving, not research.

Unblocked by hand:
`SELECT setval('signal_reports_id_seq', (SELECT max(id) FROM signal_reports), true)`
(1832 -> 1863). The durable fix is either to run `assert_sequences_are_ahead`
on the research path too, or to have `pull_live_records` bump research's
sequences after it copies — tracked in `BACKLOG.md`. It only surfaces when
the workstation poll path is used, which ADR 158 exists to retire.

**Follow-up, same day: the workstation wrapper now uses `--serving` too.**
The point of a manual `wait_and_poll.ps1` run is to stand in for the Pi on
a day its timer skipped. It could not, because it ran `cscan poll` bare —
research write plus per-tick push — a path with no staleness guard, no
sequence guard, and a research->serving push that fails atomically on an
orphan run row from a crashed-then-restarted session (all three hit on
2026-08-31, in sequence). `scripts/wait_and_poll.ps1` now runs
`cscan poll --serving` and reads serving for its monitor, matching
`scripts/pi/wait_and_poll.sh` step for step, and gained the trading-day
guard it never had. The two must never run concurrently — both write
serving directly — but the Pi unit is a `oneshot` done by ~13:00, so a
later manual run on the workstation is safe. This does not retire the
research-path sequence gap above; it removes the only caller that reaches
it.


## 159. Superseded sweep generations are archived out of the database, not kept in it

**Status.** Decided 2026-08-31, applied the same day. Narrows ADR 096's
"sweep results coexist in one table" to "coexist until the question they
answered is settled, then move to cold storage". Does not move
`config_hash`.

**The problem is storage, and it had a specific size.** The research
database reached 48 GB, `capitalscan-data` 55.6 GB. `events` and `path`
were 44 GB of that across **23 `config_hash` generations**, and only about
nine were load-bearing: the live config, the earlier configs of record
each pinned by an ADR, and the prior serving generation. The rest were the
2026-08-28 to 2026-08-30 exit and holding-window sweep grid. They back the
reference tables in `RESULTS.md`, but nothing recomputes from them on any
schedule, and `cell_stats` / `rho_era` for those arms are equally static.

**The tension with ADR 034 and ADR 096.** Both require every published
number to trace to a reproducible event population. Deleting a generation
outright breaks that silently: the `RESULTS.md` row keeps its
`config_hash`, the rows it names are gone, and nothing detects the gap.

**Resolution: preserve the population, move it off Postgres.** Before any
delete, each arm's `events`, `path`, `cell_stats` and `rho_era` rows are
written to gzipped CSV under `reports/archive/sweep_arms_<date>/`, with a
`config_hashes.txt` manifest. `gzip -t` verifies each file and the line
counts are checked against the pre-delete `count(*)`. Restore is a manual
`\copy ... FROM` in FK order (`events`, then `path`, then the stats
tables) followed by `VACUUM (FULL, ANALYZE)`. ADR 096's composite key
still governs what stays resident.

**First application, 2026-08-31.** Twelve arms removed:

    753813ea1b7bb09f  a56d05a752a217ee  f2a56c9e8aa5c810  fcc6df7649798127
    6e7b11fc1c6ee599  0fdd15e962436b72  f7b31c5443d30948  0bdf21eba0ff2e34
    8dcdc265a0509005  ccfde27281981436  49fc87114751f32a  c74e355184fea7bb

16,546,848 `events` rows, 78,679,504 cascaded `path` rows, 6,144
`cell_stats`, 48 `rho_era`. Archive is 2.7 GB. Database 48 GB -> 19 GB,
volume 55.6 GB -> 24.2 GB. The same pass dropped three unused `events`
indexes (`events_feed_latest`, `events_feed_watch`, `events_cluster`) and
four stale pre-migration backup tables.

**Kept resident:**

| generation | why |
|---|---|
| `0523841076f47293` | live config (`serving_config`, arm `t5_atr20`) |
| `1835688bf7d760ba` | RESULTS Sessions 12-14, `rho_era`, ADRs 096/098/109 |
| `86e91448a65aa40b` | ADR 110, live config 2026-08-16 to 08-29 |
| `697f3ae71428d392` | ADR 111 |
| `f66729c7eda212a4` | ADR 143 |
| `bbc99a02ebdc999f` | ADR 145 |
| `a38d3ca6b58295e8` | prior serving generation, 81 runs |
| `fda16796c6e82ee4`, `185bba9a239c18f4` | full Phase 4 with benchmarks |
| `d750336f30551cab`, `f7d7bcd52ec48c22` | 2026-08-30 holding-window arms; hold until that sweep closes |

**Not touched.** `runs` keeps every job row, including the deleted arms'
`backtest_compute` / `harness` provenance. `benchmarks` had no rows for
these hashes. `universe` is keyed by `config_hash` but shared in spirit
and small; left alone.

**What it costs.**

- **A restore is an operation, not a query.** Auditing a `RESULTS.md`
  number whose generation was archived means reloading the archive first.
  The `config_hash` in the doc still identifies it; the rows are just not
  online.
- **The archive is one copy on one disk.** Until it is backed up
  elsewhere, the reproducibility guarantee for those arms is exactly as
  durable as the workstation's filesystem. `reports/archive/` is in
  `.gitignore` deliberately (2.7 GB), so git is not that backup.
- **`VACUUM FULL` took an ACCESS EXCLUSIVE lock** on `events` and `path`
  for the duration. Run only in a no-writer window: market closed, no
  nightly, no backtest, poller idle on the Pi.

**The rule going forward.** A sweep generation may be archived and deleted
once the decision it informed is recorded in `RESULTS.md` and any config
change it produced is shipped. Until then it stays resident. The live
generation and every ADR's config of record are never archived.

---

## 160. Scheduled jobs resume on boot and retry on failure

**Status.** Implemented, 2026-09-01. Applies to `nightly` and `weekly` on
the research machine (Debian + systemd) and to the Pi poller. Does not
move `config_hash`.

**Context.**

Three failure modes left a scheduled job silently skipped for a day:

1. **A crash mid-run.** A systemd timer with `Persistent=true` re-fires a
   run that was *missed* while the machine was off. It does **not** re-fire
   one that started and then died: the timer's stamp records that it
   elapsed, so a power loss at 13:40 and a reboot at 13:50 get no
   catch-up. The poller had the same gap between `00:00` (its stamp write)
   and the `06:45` open (ADR 158's wrapper does its own waiting).
2. **A transient failure.** `Type=oneshot` ignores `Restart=`, so a
   nightly that failed because the Pi was asleep during the sync step, or
   Yahoo returned a 5xx, stayed failed until the next day's timer. Nightly
   feeds the served site; a full day stale is not acceptable.
3. **A re-fire redoing completed work.** Adding a boot trigger naively
   would re-run a nightly that had already finished, every reboot.

**Decision.**

- **`OnBootSec=`** on `capitalscan-nightly.timer` (3 min),
  `capitalscan-weekly.timer` (5 min) and `capitalscan-poller.timer`
  (2 min). Covers the crash-mid-run case (1).
- **`Type=simple` + `Restart=on-failure`**, `RestartSec=15min`,
  `StartLimitBurst=5` per `StartLimitIntervalSec=90min` on the nightly and
  weekly services. About four retries over an hour, then the unit gives up
  until the next timer fire. `RuntimeMaxSec` (4h / 6h) replaces
  `TimeoutStartSec`, which does not bound runtime for a non-oneshot
  service. Covers (2).
- **A second `OnCalendar=*-*-* 19:00:00`** on the nightly timer: one fresh
  full retry burst the same evening if the 13:15 one is exhausted. A total
  failure then costs an evening, not a day.
- **`cscan resume-check <job>`**, called by `scripts/run_job.{sh,ps1}`
  before any work. Exit 3 when `scheduled_runs` holds a `status='ok'` row
  inside the current period (today / since Sunday / since the 1st); the
  wrapper logs "skip" and exits 0. Exit 0 to run. Any other exit is
  treated as "run": redoing an idempotent chain is cheaper than skipping a
  needed one. Covers (3), and makes every extra trigger cheap.
- **An exclusive lock** (`flock -n` on Linux, `FileShare.None` on Windows)
  in the wrapper, taken before the day's log is truncated. `OnBootSec` and
  `OnCalendar` can fire close together; the loser logs and exits 0 rather
  than starting a second writer.

**Rationale.**

*Why comparison on naive wall-clock digits.* `scheduled_runs.record`
writes `actual_start = datetime.now()`, a naive Pacific timestamp, into a
`timestamptz` column. It reads back tz-aware with the Pacific digits
intact but a tzinfo that depends on the reading session (`Etc/UTC` on the
old Docker Postgres, Pacific on wivie's native cluster). Trusting the
tzinfo pushed a Sunday-02:00 weekly run onto the wrong side of the period
boundary. `resume_decision` drops tzinfo from both sides and compares
Pacific wall clocks, which both values are by construction.

*Why not `OnFailure=` handler units.* They work but need external state to
count retries (a dated marker file the wrapper checks). `Type=simple` +
`StartLimitBurst` is the native bounded retry, no marker files.

*Why `Type=simple` is safe here.* `run_job.sh` runs to completion and
exits; nothing orders on the unit reaching "started". The only visible
change is that `systemctl start capitalscan-nightly.service` returns
immediately instead of blocking until the job finishes.

**Consequences.**

- `systemctl start` on a nightly/weekly service no longer blocks. Watch
  with `journalctl -fu capitalscan-nightly` instead of waiting on the
  command.
- `StartLimitBurst` counts every start, timer- and boot-triggered
  included. The 90-minute interval is wider than any two real triggers
  (13:15, 19:00, a boot) are apart, so only a genuine restart storm
  accumulates toward the limit. If a machine reboots several times inside
  90 minutes while a job is also failing, the burst can trip early and the
  job waits for the next timer.
- The first weekly read on wivie after the cutover may re-run once: an
  old weekly row written under the UTC-session Postgres, read back on
  wivie's Pacific-session cluster, shifts to the previous Saturday
  evening and reads as "previous period". Self-corrects after wivie
  writes its own weekly row. "Run" is the safe direction anyway.
- `cscan resume-check` is read-only. It queries one `scheduled_runs` row
  and never writes.

---

## 161. The shipped exit policy is 5% + ATR k=2.0, chosen against the sweep winner

**Status.** Decided 2026-08-29, shipped, recorded here 2026-09-01. Config
of record `0523841076f47293` (arm `t5_atr20`, commit `42ae20a`). Moves
`config_hash`; it already moved on 2026-08-29 and this ADR is the record,
not the change.

**Context.**

Fourteen arms swept `target_pct` and `stop_atr_k` over 2026-08-28 and
2026-08-29. The stop turned out to be the dominant exit parameter by an
order of magnitude: **~9 bp from tightest to none, against ~1 bp for the
target**, and it had never been varied before. All five stop settings at a
5% target, validate `net_ret`:

| stop | train | validate | stopped out | hit target | timed out |
|---|---|---|---|---|---|
| **none** | **+2.2** | **+11.0** | 0.0% | 23.7% | 72.6% |
| ATR k=2.0 | −2.8 | +7.5 | 21.4% | 23.5% | 51.5% |
| ATR k=1.5 (prior live) | −4.1 | +4.4 | 33.5% | 23.1% | 39.8% |
| fixed 3% | −6.2 | −1.2 | 41.3% | 21.0% | 34.3% |
| fixed 2% | −6.8 | −2.6 | 55.2% | 19.2% | 22.3% |

**Monotonic on both splits with no turnover**, and no stop is the only one
of fourteen arms positive on train. The era split, run afterwards, did not
rescue the stop either: no stop wins in all four periods including
2020-2021, where it is *less bad* (−15.6 against k=2.0's −17.3) rather than
worse.

So the sweep's answer was "remove the stop", and that is not what shipped.

**Decision.**

**Ship 5% target + ATR k=2.0. Do not ship the stopless arm**, despite it
winning on mean in aggregate and in every era.

**Consequences.**

**The mean was not the only thing measured, and the tail decides it.**
Validate `net_ret`:

| stop | mean | p1 | p0.1 | worst | sd |
|---|---|---|---|---|---|
| k=1.5 | +4.4 bp | −9.11% | −15.33% | **−39.55%** | 4.01% |
| k=2.0 | +7.5 bp | −10.35% | −18.81% | **−39.55%** | 4.20% |
| none | +11.0 bp | −12.61% | **−22.62%** | **−50.34%** | 4.40% |

Going stopless buys 6.6 bp of mean and costs **11 points of worst case**
and 3.8 points at p0.1. The sweep optimised means and the arms were never
ranked on tail risk, so its winner is the winner of a question narrower
than the one being decided.

**k=2.0 is where that trade is free.** Its worst trade is *identical* to
k=1.5's — the same trade gapped through both stops — so widening 1.5 → 2.0
gains 3.1 bp of mean at **no cost in the extreme tail**. That is the whole
case for this config: it takes most of the available gain and pays nothing
measurable for it. Every looser setting starts charging.

**The stopless result is not rejected, it is unresolved.** 72.6% of its
trades exit on the five-day timeout, so at that setting the policy is
barely an exit policy — it is "hold five days and take 5% if you get it",
and `max_hold_days` is doing the work. **That parameter has never been
swept.** Until it is, "the stop is costing money" and "five days is the
wrong window" are not separable, and shipping stopless would be acting on
a limit case whose behaviour is attributed to the wrong knob. The
`max_hold_days` sweep at 3 / 5 / 10 is what settles it and is scheduled in
`BACKLOG.md`.

**Two arms were deliberately not run, and neither is a gap.** `stop_atr_k`
at 2.5 duplicates the no-stop arm — at a 5% target its 6.82% stop almost
never fires. k=1.0 was never tested, and is predicted worse by a slope with
five points on it; confirming a monotonic trend is not worth an arm
(decided 2026-09-01).

**Every figure above is measured on cluster heads only**, which is 26% of
fires (ADR 151, and the 2026-08-29 cluster measurement). The discarded
fires are better by 7-9 bp, so the whole sweep ran on the worse quarter of
the population. That does not change the *ordering* of the arms, which is
what this decision rests on, but it means the absolute numbers here are not
the strategy's returns. See `BACKLOG.md`, "Scheduled later".

**The exit thresholds are config, not literals** (invariant 9), and
`v_positions` reads its policy from `serving_config` rather than SQL
literals (ADR 115). So this change required `cscan db sync-config` to reach
the position page, and `test_v_positions_config.py` fails when the stored
row and the live config disagree.

---

## 162. Site auth stays off while the deployment is LAN-only

**Status.** Decided 2026-09-01 (user). Narrows ADR 138, which stays pinned
as the mechanism. No `config_hash` move, no code change.

**Context.**

ADR 138 built the auth and made opening the site an explicit act:
`SITE_AUTH_DISABLED=1`, and only that exact string. It has been set since
2026-08-20, and the reason recorded then was that a Vercel deployment URL
is hard to discover, the content is public market data plus one operator's
analysis, and there is no user model at all — no PII, no credentials, no
accounts.

`BACKLOG.md` then argued the Pi migration invalidated that reasoning: a LAN
service is not obscure to anything on the LAN, and `/api/chat` spends
Anthropic tokens per request, so an open page becomes an open wallet.

**Decision.**

**Leave `SITE_AUTH_DISABLED=1` in place.** The backlog entry is rejected,
not deferred.

**Consequences.**

**The premise the entry attacked was not the operative one.** Its argument
was "obscurity stops working on a LAN". The actual protection is that the
deployment is **not reachable from outside the LAN at all** — there is no
port forward, no tunnel and no public hostname. Obscurity was never
load-bearing; reachability is, and reachability did not change when the
site moved to the Pi. A LAN-only service protects against the internet by
not being on it.

**The `/api/chat` wallet argument survives but does not bite.** It is real
that the route spends tokens per request and that MCP is now local. It
needs an attacker already on the LAN, which is the same trust boundary
every other unauthenticated service on this network sits behind, including
Postgres on 5432.

**What would reverse this**, and it is a single condition: **the site
becoming reachable off-LAN.** A port forward, a tunnel, a VPS proxy, or a
Vercel deployment pointed at the Pi all qualify. Any of them makes this ADR
stale immediately, and the correct move then is to delete the key rather
than set it to `0` — ADR 138's middleware opens only on the exact string
`"1"`, so `=0` is already refused, but a key lying about is a decision
waiting to be flipped by accident.

**The fail-safe direction is unchanged.** With `SITE_PASSWORD` unset the
site returns 503 rather than falling open. Nothing here weakens that.

---

## 163. `events.id` is local to its store; the natural key is the identity

**Status.** Decided and implemented 2026-09-01. Narrows ADR 158. No
`config_hash` move, no migration -- a behaviour change in `sync.py` only.

**Context.**

The 2026-09-01 nightly sync failed:

```
duplicate key value violates unique constraint "events_pkey"
DETAIL:  Key (id)=(61797210) already exists.
```

Two unrelated rows holding one id, verified on both stores:

| store | id 61797210 |
|---|---|
| serving | ADM, 2026-09-01, `bb_upper_touch` — that day's **poller** |
| research | AA, 2026-09-01, `stoch_oversold` — that night's **`run_events`** |

**ADR 158 created the condition and nothing noticed.** With the poller
writing serving natively, serving mints `events.id` from its own sequence
while research mints from its own, so the two databases allocate
independently out of one numeric range. Before ADR 158 serving was
copy-only: every id arrived from research and the spaces could not diverge.

`run_sync` matches `events` on the natural key `(config_hash, ticker,
signal_date, signal_type, entry_kind)`, which is correct. But
`db_io.upsert`'s default overwrites every non-key column, so it also issued
`SET id = EXCLUDED.id` -- stamping research's surrogate id onto serving's
matching row, colliding with whatever unrelated row already held it.

**Decision.**

**`events.id` is local to the database it was written in.** The identity of
an event is its natural key, which already agrees across both stores.
Nothing may assume the id names the same row on both sides.

Three changes, all in `sync.py`:

1. `_drop_surrogate_id` removes a surrogate `id` the conflict key does
   not name from the frame entirely, so the target's `nextval` default
   assigns its own. Applied on both push paths (`run_sync` and
   `run_live_sync`).
2. `pull_live_records` nulls `signal_reports.event_id` on arrival.
3. `pull_live_records` resets the target's sequences, which `run_sync` has
   done for serving since 2026-08-28 and the reverse direction never did.

**Consequences.**

**Alternatives, and why each was rejected.** The instinct to make the two
id spaces agree is right in general and expensive here:

- **Disjoint ranges** (serving allocates from 10^12+) works, but `run_sync`
  resets serving's sequences every night by design, so the reset and the
  offset would each own the sequence and fight.
- **UUID or ULID keys** genuinely fix it -- ids become globally unique by
  construction. It is a type change on `events.id` plus every foreign key
  and every reader, on a 61.8M-row table. Correct and out of proportion.
- **Serving never mints ids** is the pre-ADR-158 design, which ADR 158
  exists to remove.

The chosen fix is smaller because it does not make two id spaces agree --
it stops asking them to. The natural key was already doing the work.

**Excluding `id` from `DO UPDATE SET` is half a fix, and the first attempt
stopped there.** Recorded because the failure re-ran identically and the
reason is not obvious: the collision has two halves. Removing `id` from the
update set stops an existing row's id being overwritten, but a source row
that is **new** to the target under the natural key raises no conflict at
all -- `ON CONFLICT` never fires and the INSERT carries the source id
straight into the target's primary key. Verified live: after the first fix
the sync failed on the identical id, 61797210.

The column is therefore not shipped. Both stores default `events.id` to
`nextval('events_id_seq')`, so an omitted id is assigned by the target and
an update through the natural key leaves the existing one alone. Confirmed
on the repair sync: the research row that had been blocked (AA,
`stoch_oversold`) landed on serving as **61801782** while serving's ADM row
kept 61797210.

**`signal_reports.event_id` loses a link on research, and it was already
losing it.** ADR 150's nightly sweep nulls that column by design for every
provisional row, and `d5e91a7c3b48` moved `v_screen_live` off it for
exactly that reason. Nothing reads it. Copying it across stores produced
something worse than NULL: a link that resolves and points at a different
ticker. The report stays self-contained -- `ticker`, `fired_at` and
`state_json` are all NOT NULL -- which is ADR 150's own argument.

**The sequence reset closes the third instance of one class in two days.**
The other two: serving's sequences frozen at 21 against 39M rows
(2026-08-28, ADR 158) and research's `signal_reports_id_seq` 211 behind
`max(id)`, which failed the 2026-08-31 fallback poll. All three are
"an explicit-id INSERT does not advance a sequence". `cscan poll`'s guard
now backstops it on both target paths rather than gating it.

**What this does not license.** A surrogate id remains a legitimate
conflict key where a table has no natural one -- `predictions`,
`positions`, and `signal_reports` itself all key on `id` and are
unaffected, because `db_io.upsert` never writes a conflict column.

---

## 164. The two research machines are functionally identical, not literally

**Status.** Decided 2026-09-01 (user). Documentation and expectation only;
no code change.

**Context.**

`wivie` was staged to take the scheduled research role when the workstation
leaves the house. Measured on 2026-09-01, the two boxes differ:

| | workstation | `wivie` |
|---|---|---|
| Postgres | 16.14 (Docker) | 17.11 (native) |
| Python | 3.14.3 (`spawn`) | 3.13.5 (`fork`) |

`pyproject.toml` pins only `requires-python = ">=3.11"`, so `uv` resolved
whatever each machine already had.

**Decision.**

**Accept both differences. Do not align the versions.** The bar for the
migration is that the two machines are *functionally* interchangeable, not
that they carry identical software.

**Consequences.**

**The code already supports the range.** `>=3.11` is the declared contract
and CI runs against it. The start-method difference is covered by an
existing rule rather than by luck: `CLAUDE.md` requires every job module to
be importable with no side effects and every entry point to guard
`__main__`, which is what `spawn` demands and `fork` tolerates. Code
written for the stricter platform runs on both.

**Nothing in the cutover copies an interpreter.** The migration is a
`pg_dump`/`pg_restore` plus repointing the Pi's `.env.local`. A version
that differs on two machines that never exchange bytecode costs nothing.

**Postgres carries the one real constraint, and it is directional.** 16.14
restores into 17.11; the reverse does not. So a dump taken on `wivie`
cannot be loaded back onto the workstation's container without a downgrade
path. That is a fact about the cutover order, not a reason to align.

**Neither machine is being retired.** The workstation keeps the
heavy-research role permanently -- it is the faster box, and sweeps and
rebuilds stay there. So this is a standing two-machine arrangement rather
than a handoff with an end date, and "which machine" remains a live
question in `CLAUDE.md`.

**What would reopen this.** A defect that reproduces on one machine and not
the other, traced to the interpreter or the server version. Then align the
one that matters and say which, rather than aligning on principle.

**Reopened and partly amended 2026-09-03 by ADR 171.** The clause above
fired: mypy failed in CI and nowhere else, traced to the interpreter
selecting numpy 2.4.6 rather than 2.5.1. The machine that mattered was
**CI**, not either research box, and `requires-python` moved to `>=3.13`
with it -- so the `>=3.11` contract described above is historical. **The
decision this ADR actually made is unchanged:** the workstation and
`wivie` still run different Pythons deliberately, and are still required
to be functionally interchangeable rather than identical.

**Addendum 2026-10-15: the restore direction was never tested, and it
works.** "The reverse does not" above was stated, not measured. A `wivie`
dump (`pg_dump` 17.11, `-Fd -j 4 -O -x`, 3.5 GB) restored into the 16.14
container with the workstation's `pg_restore` 18 in 7m43s. Two ignored
errors, both `SET transaction_timeout = 0`, a 17-only setting with no effect
on the data. All 30 tables matched `wivie` row for row, and so did index,
constraint, view, function, trigger and sequence counts. **The decision
stands**: the versions still differ deliberately. What changes is that the
workstation can be refreshed from `wivie` without aligning them.

---

## 165. Returns count every fire; `cell_stats` keeps the cluster-head filter

**Status.** Decided and implemented 2026-09-01. Adds
`capitalscan/research/returns.py` and `cscan stats returns`. Does **not**
change `cell_stats`, `benchmarks`, any view, or any published probability.
No `config_hash` move, no migration.

**Context.**

`events` is read to answer two questions that want opposite populations,
and one filter was answering both.

`cell_stats` selects `is_cluster_head AND entry_kind = 'next_open'`, keeping
only the first fire of a cluster. Measured 2026-08-29 on the shipped
config, that discards **74.1% of train fires and 74.2% of validate**, and
the discarded ones are the *better* trades -- train −7.9 bp kept against
−1.0 bp dropped, validate +0.8 against +9.7. A 7-9 bp gap, against the 11 bp
the entire target × stop grid spans. **Every number in both exit sweeps is
measured on the worse quarter of the population.**

**Decision.**

**Return figures count every fire. Statistical figures keep the filter.**

- **Returns** -- "what would this policy have made" -- are the returns of
  the trades the strategy takes. Excluding three quarters of them
  understates the strategy and, worse, is not a fixed offset.
- **`cell_stats` and `benchmarks`** -- "is this cell distinguishable from
  its baseline" -- keep `is_cluster_head` until a serial `n_eff` exists.
  Dropping it takes train `n` from 78k to 311k and narrows every interval
  roughly twofold, while the added observations are serially dependent by
  construction. That is the direction that manufactures significance, and
  ADR 098's `rho` corrects only the cross-sectional half.

**Consequences.**

**The decisive argument is invariance, not magnitude.** The 7-9 bp gap says
the filter is *biased*. The `max_hold_days` sweep showed something worse:
the filter is **not invariant to the parameter being swept**. Cluster
membership derives from `days_since_head`, which derives from
`max_hold_days`, so a filtered comparison of those arms measured
104,460 / 78,432 / 51,832 rows -- three different populations -- and read as
non-monotonic with the splits disagreeing. Counting every fire gave all
three the same 163,424 and the effect vanished. A filter that can invent an
effect is a correctness problem for future sweeps, not only an accounting
one.

**One implementation, because two hand-written ones were already wrong.**
Every strategy-return figure in `RESULTS.md` before this date was
hand-rolled SQL. The `max_hold_days` table was written that way twice: the
first filtered cluster heads, the second omitted `in_trade` and averaged
`next_open` and `touch` together (n 310,749 against 163,424, train mean
−2.77 bp against −1.94). Neither error was arithmetic; both were about
which rows were averaged. `BASE_PREDICATES` is therefore a module constant
and `entry_kind` carries a default, so a caller cannot omit them by
forgetting. This is the same reasoning as invariant 2 for signals.

**Nothing that carries a probability changes**, so invariant 8 is
untouched. No view, no handler, no serving surface reads this module. It
adds a reader, not a rule.

**`cluster_heads_only=True` is kept** so a pre-2026-09-01 figure can be
reproduced rather than merely contradicted. New work should not pass it.

**What would revisit this.** A serial `n_eff` -- the correction that makes
overlapping observations countable in an interval, matching what `rho`
already does cross-sectionally. Until that exists, the two paths stay
split, and that work is in `BACKLOG.md`.

---

**Addendum, 2026-09-01 — the disagreement was staleness, not units.**

ADR 156 recorded that `netAssets` and `sharesOutstanding` "disagree with
each other" and could not say which was right, since for a fund price ×
shares *is* net assets by construction:

    SPY   netAssets/price = 1,038,381,651  vs shares   917,782,016  ratio 1.131
    QQQ   netAssets/price =   637,101,310  vs shares   393,100,000  ratio 1.621

Re-measured against what is now on file, the ratios hold and the reason is
visible:

| | frozen count | frozen at | `netAssets`-derived | ratio |
|---|---|---|---|---|
| QQQ | 393,100,000 | 2021-03-17 | 639,874,291 | **1.628** |
| SPY | 917,782,016 | 2021-03-17 | 1,044,011,250 | **1.138** |

**Both share counts are frozen at the same date and both ratios exceed 1 by
*different* amounts.** A unit mismatch would give one consistent factor
across funds. Five years of differing fund growth gives exactly this: QQQ
grew ~63%, SPY ~14%. So `netAssets` is the current quantity and
`sharesOutstanding` is stale for these tickers, which is what option B
assumed and could not then demonstrate.

**No action follows.** `_latest_shares` orders by `filed_on`, so the
`netAssets` rows apply from the next quarterly evaluation forward and no
historical row moves. Backdating them would let a current count answer a
historical `as_of`, which DESIGN §2.4 and that function's own contract
forbid. The 2021Q2-2026Q3 quarters stay priced on the 2021 count, which is
wrong as a recorded figure and changes no eligibility call: `min_mcap_usd`
is $20e9 and both funds sit more than tenfold above it.

---

## 166. Cluster-robust variance replaces the mean-size `n_eff` correction

**Status.** **Amended and implemented by ADR 209, 2026-11-18**: month
blocks, not dates, plus a placebo inflation. The text below is the
2026-09-02 proposal. **Proposed 2026-09-02, not implemented and deliberately not
started.** It changes what a stored `cell_stats` column means, and
`cell_stats`, the handlers and the serving views all read it — not work to
have in flight while the research machine is moving. Phase 6 comes first
(BUILD.md); this is Phase 4 statistics and blocks nothing there.

**Context.**

`events` carries two kinds of dependence. The system corrects one with an
approximation and the other by deletion.

**Cross-sectional** — many tickers firing on one market move — is corrected
by ADR 098:

    n_eff = n / (1 + rho_bar * (k_bar - 1)),   k_bar = mean(cofire_count)

**Serial** — one ticker firing repeatedly inside its own holding window —
has no correction at all. `cell_stats` filters `is_cluster_head` instead,
keeping the first fire of each cluster and discarding the rest. Measured
2026-08-29: that is **74% of fires**, and the discarded ones are the better
trades by 7-9 bp.

**Three measurements make the current arrangement hard to defend.**

**1. The filter is not invariant to a swept parameter.** Cluster membership
derives from `days_since_head`, which derives from `max_hold_days`. A
filtered comparison of the 2026-09-01 hold sweep measured 104,460 / 78,432
/ 51,832 rows — three different populations — and read as non-monotonic
with the splits disagreeing. Counting every fire gave all three 163,424 and
the effect vanished. A correction that can invent an effect is not
conservative, it is wrong (ADR 165).

**2. The mean is doing the most damage on the axis that is already
corrected.** Measured on the shipped config, train, `in_trade`,
`next_open`:

| axis | mean | median | p90 | max | CV |
|---|---|---|---|---|---|
| `cofire_count` (cross-sectional) | 28.5 | 22 | 59 | **185** | 0.85 |
| cluster size (serial) | 3.84 | 4 | 6 | **6** | 0.46 |

`k_bar` collapses a 1-to-185 distribution to its mean. The serial axis, by
contrast, is hard-capped at 6 by `max_hold_days`, so a mean-size serial
correction would have been roughly adequate — **the heterogeneity problem
is in what already ships, not in what is missing.** That is the opposite of
the assumption this work was scoped under, and it is why the case for
cluster-robust variance is that it *subsumes both* corrections rather than
that the serial axis most needs one.

**3. `cluster_id` spans entry kinds.** The same signal's `touch` and
`next_open` rows share a cluster, so raw cluster sizes reach 24 while the
measured population caps at 6. Any serial correction must be computed on
the measured population, or it corrects for overlap the measured rows do
not have.

**Decision.**

**Adopt two-way cluster-robust variance and stop maintaining two
approximations.** Cluster by date for cross-sectional co-firing and by
`cluster_id` for serial overlap, taking the interval from the observed
covariance on both axes rather than from a scalar built out of two mean
sizes.

**Two alternatives were considered and rejected.** An *overlap-aware
`n_eff`* — extending the existing formula with a serial term — fits the
current schema best, and was rejected for needing an invented composition
rule between the two corrections while leaving the `k_bar` problem
untouched. A *block bootstrap* assumes least, and was rejected on cost and
on explicability: an interval a reader cannot reconstruct is worse here
than one that is slightly conservative.

**Consequences.**

**`n_eff` becomes derived, not primary, and that is the real change.**
Invariant 8 requires every response carrying a probability to carry `n_eff`
and a confidence interval. Cluster-robust variance produces the interval
directly; `n_eff` is then recovered from the variance ratio — the
independent-sample size that would give the same width. The column keeps
its meaning for a reader and stops being the thing the interval is computed
*from*. `cell_stats`, `handlers/` and the serving views all read it, so
this is a migration plus a coordinated change, not a function swap.

**The filter can then retire from `cell_stats`, and only then.** ADR 165
already split returns from statistics; this removes the reason statistics
needed the filter. Until it lands, `cell_stats` and `benchmarks` keep
`is_cluster_head` — dropping it today would take train `n` from 78k to 311k
and narrow every interval about twofold on observations that are serially
dependent by construction, which is the direction that manufactures
significance.

**Validation is free and decides whether this is right.** Compute
cluster-robust intervals on every fire and compare against today's
cluster-head intervals. Close agreement means both measure the same thing
and the filter retires with evidence. Divergence means one of them is
wrong, which is worth knowing before it reaches a surface. **Run this
before writing the migration**, not after.

**It may widen intervals, and that is an acceptable outcome.** ADR 112's
house result is that no cell survives correction. A correction honest about
serial dependence can only make that harder to overturn, and a result that
survives it is worth more.

**One prerequisite, cheap.** The 2026-08-29 cluster-size finding — a ~300
bp spread, the largest effect measured anywhere in this system — rests on a
bucket of 10+ fires that **does not exist** in the measured population,
where clusters cap at 6. It was computed on a population mixing entry
kinds. Re-run it through `research/returns.py` before either this ADR or
Phase 6 builds on it.

---

## 167. Check 5's baseline is global, not per-ticker-year

**Status.** Decided 2026-09-02. Amends ADR 113's fifth promotion check and
the kill criterion attached to it. No `config_hash` move, no migration.
Unblocks Phase 6's next step.

**Context.**

ADR 113 added a fifth promotion check and a kill criterion in ADR 033's
spirit, both written before the model existed:

> Fifth check: the model's out-of-sample pinball loss must beat the
> unconditional baseline — **the same per-ticker-year empirical
> distribution the cell grid measured against**, fit with no features.

**That baseline cannot be built on the validation split, and the reason is
structural rather than an oversight.** ADR 019's split is temporal.
Measured 2026-09-02 on the shipped config, `in_trade`, `next_open`:

| | |
|---|---|
| train | 2010-03-31 → 2021-12-31, 163,424 events, 2,089 ticker-years |
| validate | 2022-01-03 → 2023-12-29, 35,125 events, 550 ticker-years |
| **ticker-year overlap** | **0** |
| ticker overlap | 336 of 392 validate tickers (86%) |

Zero overlap is not a data gap. A temporal split makes it a certainty: no
calendar year appears on both sides. So there is no train-estimable
per-ticker-year distribution to score a validate event against, and there
never could be.

**And the phrase carries a second problem the first one hides.** The cell
grid's per-ticker-year baseline was *contemporaneous* — it measured what a
ticker did during the same year it was being tested in, which is legitimate
for a within-sample descriptive comparison and is an oracle out of sample.
Rebuilding it faithfully would mean fitting the baseline on the labels the
model is being scored against. `research/train.py` already refuses that
inside CV, with the reason in the code: *"Fitting it on the validation
labels would make it an oracle and a harder bar than the honest one, so
check 5 would fire when it should not."*

So the inherited phrase is not merely unbuildable. It describes a bar that
would be wrong to build.

**Decision.**

**Check 5's baseline is the global unconditional quantile, fitted on train
and applied to validate.** This is what `research/train.py` already
computes per fold, promoted to the split-level check.

**The kill criterion binds on this bar and no other.** ADR 113: *"If the
model fails check 5 on the validation split ... the two-indicator
hypothesis is retired at the model layer as well as the cell layer."*
Retiring a hypothesis is the most consequential act available here, and it
must not turn on a bar the model was never given the information to clear.

**Two further baselines are reported beside it, and gate nothing.**

- **Per-sector, fitted on train.** `sector` is in the model's 21-feature
  set, so this asks the fair and interesting question: did conditioning on
  twenty other features beat conditioning on the one coarsest? A model that
  clears global but not per-sector has learned sector and little else, and
  that is worth seeing rather than hiding.
- **Per-ticker, fitted on train**, with the global value for the 56
  validate tickers absent from train. Context only.

**Consequences.**

**"Beats no model at all" is now literally what is tested.** ADR 113's own
justification for the check was that ADR 067's four checks are all relative
to an incumbent, so a first model "could pass all four by default while
being worse than a constant". A constant is exactly what the global
quantile is. The per-ticker-year phrasing was inherited from the grid's
vocabulary and pulled against that intent.

**The model does not condition on ticker, which settles the fairness
question.** Its features are `bb_pctb`, `bb_width_pct`, `k_full`, `d_full`,
`k_fast`, `k_cross_up`, `k_cross_down`, `rv_pct_252d`, `vix_close`,
`above_sma200`, `sma200_slope_60`, `dd_52w`, `vol_z_20d`, `spx_ret_1d`,
`cofire_count`, `signal_strength`, `seq_in_cluster`, `days_to_earnings`,
`sector`, `k_minus_d`, `mcap_log`. Ticker identity is absent. A per-ticker
gate would require the model to beat information it was never given, and
would fail it for that rather than for lacking skill.

**This does not weaken the gate relative to what ADR 113 intended**, and
the distinction matters because the change moves in the permissive
direction. The intended bar was "better than no model". The written bar was
unbuildable, and its faithful reconstruction was an oracle. Replacing an
unbuildable oracle with the honest constant is not a lowered standard; it
is the standard ADR 113 argued for, stated in terms that can be evaluated.

**The per-sector bar is where the real risk of a false positive now sits.**
`sector` is a 21st feature that partitions the population coarsely, and a
gradient-boosted model can clear a global constant by learning sector
alone. Reporting both is what keeps check 5 falsifiable in the way ADR 113
wanted, and it costs one extra fit of a features-free predictor.

**No change to CV.** `research/train.py`'s per-fold baseline is already the
global quantile fitted on the fold's training labels, so the in-CV bar and
the split-level bar are now the same construction at two scopes. That was
accidental before this ADR and is deliberate after it.

**What would revisit this.** A non-temporal split. ADR 019's is temporal
for look-ahead reasons that are not in question, so this is theoretical.
ADR 113's kill criterion otherwise stands unchanged in force and in
wording, on this baseline.

## 168. `watch_reason` gains `near_trade`: `crit_rel_return` alone barring `in_trade`

**Status.** Decided 2026-09-02. Amends ADR 149. Migration `e2c7a94b3d15`
widens `universe_watch_consistent`; no `config_hash` move.

**Context.**

ADR 149 gave `in_watch` two admission routes, each one *named* failure with
the other three criteria holding:

- `history` — `crit_above_sma200` true, `crit_rel_return` `None` because
  the ticker has fewer than 757 daily bars.
- `pullback` — `crit_sma200_slope` true, `crit_above_sma200` false: a dip
  below a still-rising average.

Both leave `crit_rel_return` failing outright (`False`, not `None`, with
757+ bars — the sector-median comparison ran and the ticker lost it) with
no route at all, even when `crit_mcap`, `crit_above_sma200` and
`crit_sma200_slope` all pass. TSLA carries exactly this shape across three
quarters of 2024 (`crit_above_sma200` true, `crit_rel_return` false), and
sits in neither `in_trade` nor `in_watch` for any of them.

**Decision.**

A third route, `near_trade`: `crit_mcap`, `crit_above_sma200` and
`crit_sma200_slope` all true, and `crit_rel_return` is not true (`False`
*or* `None`). The bar count that distinguishes `history` from a real
failure stops mattering here — both shapes mean the same thing under this
route, that relative return is the one thing standing between this name
and `in_trade`.

```
in_watch = in_watch (ADR 149's formula) OR
       ( crit_mcap AND crit_above_sma200 AND crit_sma200_slope
         AND crit_rel_return IS NOT TRUE )
```

`core.universe.watch_reason` checks `history` and `pullback` first, in that
order, so `near_trade` only ever catches what neither of them already
named — in practice, a ticker with 757+ bars whose `crit_rel_return` came
back `False`, or (rare, defensive) came back `None` for a reason other than
insufficient history.

**Why this is not "any three of four" in disguise.** `crit_mcap` and
`crit_sma200_slope` stay hard-required in every route — never the *named*
failure, in `pullback` or here. They are clean, near-binary gates (a
dollar-cap threshold, a trend direction) rather than judgment calls, so
there is no `pullback`-shaped discriminating reading of either failing
alone; ADR 149's own measurement (three-of-four on any criterion: 247
tickers, $14.85T, "admits names because they failed the test that would
have excluded them") is exactly the scheme this declines to reproduce.
`near_trade` names one specific criterion, the same way `pullback` names
`crit_above_sma200` — two exceptions, not four.

**Consequences.**

**No existing `universe` row changes.** The migration widens what
`watch_reason` may say on the *next* evaluation; it does not backfill
history. TSLA's 2024 rows stay `in_watch = false` until `cscan universe
--quarter` re-runs those quarters under this rule.

**Still a sibling, not a relaxation, of `in_trade`.** `in_watch` and
`in_trade` remain disjoint by the same CHECK constraint ADR 149 wrote;
`watch_reason` is computed only when `in_trade` is false
(`jobs/compute.py`).

**Everything ADR 149 said about the watch population still holds.** These
rows get events, indicators, entries and exits computed exactly as before;
`stats` is always `Suppressed` with reason `watch_universe`, and nothing
here changes that — `near_trade` widens *membership*, not what a member
row is allowed to claim statistically.

**What would revisit this.** Running `cscan universe --quarter` across
history and measuring how many ticker-quarters and how much market cap the
route actually admits, the same way ADR 149 measured `history` (6 tickers,
$1.18T) and `pullback` (22 tickers, $2.75T) before calling either settled.

## 169. TabFM evaluated against ADR 063's LightGBM baseline, gated on running on `wivie`

**Status.** Proposed 2026-09-03, not started. Does not amend ADR 063 or
ADR 028 — both stay Pinned until this is measured. No `config_hash` move.

**Context.**

Google Research released TabFM 2026-06-30: a zero-shot tabular foundation
model, alternating row/column attention over the whole table (training and
query rows together) in a single forward pass through frozen weights, no
per-dataset gradient training. Trained on synthetic data generated from
structural causal models. On TabArena (38 classification, 13 regression
datasets, 700-150,000 rows) it beat heavily-tuned XGBoost and LightGBM
zero-shot, including on every fold-matched regression dataset against
Optuna-tuned XGBoost. The `TabPFNRegressor` family it descends from
supports `output_type="quantiles"` natively — one call for a distribution,
not eleven separate heads.

**This directly contests ADR 063's stated basis, not just its conclusion.**
ADR 063 reads: *"Gradient boosting dominates tabular data at this
scale... The GPU stays idle through Phase 6. That is the correct outcome,
not a waste."* TabArena's own numbers are the strongest argument against
that claim as written, at a scale (40k rows sits inside 700-150,000)
matching this project's own event count. ADR 063 also excluded "sequence
models" — TabFM is a transformer, the family that ADR specifically ruled
out, but on the same pre-computed tabular features (`bb_pctb`, `k_full`,
`rv_pct_252d`, ...) this project already builds, not raw price sequences.
The objection ADR 063 actually argued — *"feeding raw sequences would
force the model to relearn indicators already computed"* — does not apply
to a model reading the same 20-odd tabular columns LightGBM does.

**Where the real objection lands: the deployment target, not the
architecture family.**

TabFM's own stated ceiling (Prior Labs / Google Research docs, measured by
others, not by this project): ~40,000 rows on a 24GB GPU with PyTorch and
activation chunking, ~10,000 rows on JAX before OOM, up to 500 features (no
issue here — this project uses ~21). ADR 063's own row count, "roughly
40,000 independent rows," sits at that ceiling, not comfortably under it.

`wivie` is the target research machine after the cutover (CLAUDE.md "The
three machines"), and per the user's requirement this model must run
there. Measured 2026-09-03, over SSH:

| | |
|---|---|
| CPU | Intel Core i5-7200U, 2 cores / 4 threads, 2.5GHz |
| RAM | 7.6GB total |
| GPU | Intel HD Graphics 620 (integrated; no discrete GPU, no CUDA) |
| Disk | 449GB, 396GB free |

No discrete GPU exists on this box at all, so TabFM's stated GPU path
cannot run there full stop. Whether CPU-only inference at any usable row
count fits inside 7.6GB RAM is **unmeasured** — the published ~10k-row JAX
ceiling "before OOM" was not measured on hardware this modest, and this
project has never needed to check, because LightGBM's cost here is already
known: ADR 028 measures "minutes on 16 CPU threads" for the 3M-row bar
pipeline, and ADR 063 says "seconds" for the ~40k-row model layer itself.
Both are comfortably inside `wivie`'s 4 logical CPUs and need no GPU at
all. That contrast — a measured, seconds-scale cost against an unmeasured,
possibly-infeasible one — is the actual tradeoff, not "gradient boosting
wins because deep learning doesn't fit tabular data," which TabArena
already rebuts.

**Decision.**

Evaluate TabFM as a measured arm, in this order, each gating the next:

1. **Does it run on `wivie` at all**, CPU-only, and at what row-count
   ceiling before OOM — attempted directly on the hardware above, not
   inferred from a better-provisioned benchmark machine. If it does not
   run, or only runs on a context small enough to undercut the sample size
   the shipped model already trains on, full adoption is closed here and
   the remaining items are moot.
2. **If it runs, wall-clock and peak RSS on `wivie`**, measured the same
   way ADR 028/063's "seconds"/"minutes" figures were — a real number
   against real hardware, not a published range.
3. **Quantile coverage against ADR 093/167's checks**, on the same
   validate split the shipped model is scored on. TabArena's aggregate
   result is not evidence about calibration on this specific dataset.
4. **Check 5 (ADR 167) and ADR 067's four promotion checks**, same gates,
   same bar — no separate standard for a foundation model.

**A softer outcome is explicitly in scope, and was the user's own framing:
salvaging a piece of TabFM rather than replacing the model wholesale.**
Candidates, unordered and unmeasured: its synthetic-SCM pretraining
approach as a data-augmentation idea for the existing LightGBM heads; its
row/column attention representation as a feature-engineering input rather
than a replacement predictor; using it only for the reachability/adverse
binary heads (ADR 064) where its zero-shot classification result was
strongest on TabArena, keeping LightGBM for the quantile heads. None of
these are decided — they are the fallback this ADR keeps open if item 1
above rules out full adoption but the underlying representation still
looks worth having.

**Consequences.**

**No change to the shipped model until measured.** ADR 028 and ADR 063
stay Pinned. This ADR does not amend either — it only authorizes the
measurement, the same posture ADR 166 already takes for cluster-robust
variance.

**The hardware constraint is real and specific to this project's own
choice to run the research pipeline on modest hardware** (ADR 164's "the
two research machines are functionally identical, not literally" already
accepts `wivie` as a real target, not a placeholder). A cloud GPU would
trivially clear TabFM's stated ceiling; that is not the question this ADR
asks, because it is not the deployment this project has chosen.

**What would revisit this.** Item 1 above, run for real: attempt TabFM
inference on `wivie` against the actual ~40k-row training set (or a
representative subsample if the full set does not fit), and record whether
it completes, and at what memory and wall-clock cost, before any of items
2-4 are worth spending time on.



### Addendum, 2026-09-03: measured, and two of the claims above were wrong

**Item 1 was the gate and item 1 fails.**

`wivie`, CPU only, PyTorch 2.14.0+cpu, 4 threads:

| context | fit | **one row** | 64 rows | peak RSS |
|---|---|---|---|---|
| model load alone | 198 s | — | — | **7.04 GB** |
| context = 250 | 0.63 s | **231 s** | 286 s | 7.04 GB |
| context = 500 | 0.33 s | **455 s** | 502 s | 7.04 GB |

The weights alone are 7.04 GB resident on a 7.6 GB machine, and the box was
2.5 GB into swap during the run. A 250-row context is **0.16%** of the
157,938 training rows; the smallest context that was competitive on the
workstation was 1,000, and even that lost badly.

For scale, on the same class of CPU, ADR 170's multi-task model scores
**all 34,195 validate events in 91 ms** — against 231 s for TabFM to score
*one*. That is not a tuning gap.

**ADR 063's conclusion survives, but not for the reason it gave.** ADR 063
argued "gradient boosting dominates tabular data at this scale". TabArena
is real evidence against that as a general claim, and this ADR was right to
contest it. What actually settles the question here is the deployment
target: a 1.64-billion-parameter model reading its whole training set as
context on every forward pass cannot run on a 2-core laptop, and `wivie` is
the research machine after the cutover.

**On the workstation GPU, where it does run, it also loses.** Measured on
validate against the same baselines (RESULTS 2026-09-03), at a 1,000-row
context TabFM scored −2.12% / +1.30% / −1.39% / +2.47% / −8.14% across
`terminal_h5`'s five τ, against LightGBM's +4.49 / +1.28 / −0.43 / +2.57 /
+12.02. So the hardware constraint is not the only thing standing in the
way.

**Two factual errors in the text above, corrected.**

1. **"supports native quantile output" is wrong.** That is `TabPFNRegressor`,
   which TabFM descends from. `TabFMRegressor` returns **point predictions
   only** — no quantiles, no distribution. A point is not a fan, so the
   quantile heads cannot be replaced by it at all. What made TabFM usable
   here was `TabFMClassifier` over binned returns, read as a discrete CDF,
   which is a workaround this ADR did not anticipate and which is capped at
   **10 classes by a hard architectural limit**.

2. **"~40,000 rows on a 24GB GPU" understates the real constraint.** The
   published figure is about the GPU path. There is no discrete GPU on
   `wivie` at all, so the number that matters is the CPU one, which nobody
   had measured. Now measured: unusable at 250 rows.

**The softer outcome this ADR kept open is also closed, for a specific
reason.** Salvaging "its representation rather than the whole model" needed
the model to run somewhere it could be queried cheaply. It cannot, on the
target machine. And the architectural idea that *did* move the result came
from the opposite direction — not a larger pretrained model, but a smaller
model that shares one trunk across ADR 113's four labels (ADR 170).

**What would revisit this.** A discrete GPU on the research machine, or a
TabFM distillation small enough to run on a CPU. Neither is planned, and
neither is worth planning until ADR 170's coverage gap closes, because that
is what currently blocks a promotion decision.

## 170. The distributional model is multi-task: one trunk, four heads, CRPS

**Status.** Measured 2026-09-03 on validate. **Not promoted.** Adds
`core/distributions.py` and `research/neural.py`; amends nothing. No
`config_hash` move. ADR 113's twenty LightGBM heads stay the incumbent
until the gate passes, which it does not.

**Context.**

ADR 113 fits twenty independent boosters: five $\tau$ by two horizons, for
the terminal and peak families. Three sessions of results agree on where
that fails. ADR 112 found no cell surviving FDR correction. Check 5 found
the *dispersion* heads beating a constant by 10-20% and the *directional*
heads — `terminal_h5_q50` and `terminal_h10_q50` — **losing** to one, at
−0.43% and −0.64%. Four refinements in Session 23 (volatility-scaled
baseline, volatility-normalised targets, breach depth, two-stage
dispersion-then-direction) moved the directional heads by less than a tenth
of a percent between them.

**What every one of those attempts had in common is the thing this ADR
changes.** They all kept twenty independent fits and looked for a better
feature, a better target scaling, or a better baseline. But
`fwd_ret_5d`, `fwd_ret_10d`, `peak_ret_5d` and `peak_ret_10d` are four
views of the *same price path after the same signal*. Twenty independent
fits discard that relationship twenty times, and the effective sample
after cluster weighting is near 8,000 — thin enough that discarding
structure is expensive.

**Decision.**

Fit one shared trunk with four distributional heads, jointly, on summed
CRPS. Each head emits a softmax over 32 equal-width return bins, so the
fitted object is a **distribution** rather than five points of one.

Three consequences follow from that shape, and each is a reason on its own:

1. **Multi-task learning regularises the representation.** The trunk must
   explain four outcomes with one set of features instead of memorising
   one. The arrangement is favourable rather than incidental: the peak
   heads work and the terminal q50 heads do not, so **the tasks that work
   supervise the representation the failing task has to use.**

2. **The fan cannot cross.** DESIGN §7.4 sorts because twenty independent
   heads carry no monotonicity constraint. A fan read off one CDF is
   monotone by construction, so `sort_quantiles` has nothing to repair.

3. **`Prediction`'s other fields become reachable.**
   `handlers.types.Prediction` has always asked for `p_touch_2/3/5/10` and
   `p_adverse_3/5` beside `q05..q95`. A quantile fan gives values at fixed
   probabilities; those fields need probabilities at fixed values.
   `distributions.exceedance` reads them off a predicted CDF. The
   twenty-head architecture cannot produce them without fitting more heads.

**Measured, on validate, against the incumbent.** Three seeds, ensembled by
averaging pmfs; the same purged walk-forward ladder for selection, the same
median-across-folds protocol `promotion._fit_and_predict` uses for
LightGBM's rounds; the same baselines and cluster weighting, scored by the
same `promotion.score_family`.

| | incumbent | multi-task |
|---|---|---|
| beats the global constant | 18/20 | 18/20 |
| beats the incumbent | — | 16/20, **14 beyond the seed spread** |
| coverage within 5 points | 14/20 | **17/20** |
| `terminal_h5_q50` | −0.43% | **+0.43%** |
| `terminal_h10_q50` | −0.64% | **+0.78%** |
| `peak_h10_q95` | 18.60% | **23.12%** |

**The directional heads beat a constant for the first time in Phase 6.**
Both, and both by more than the seed spread. Where the model loses is the
two `peak_*_q05` heads (−0.98%, −0.53%), which were the incumbent's weakest
too (+0.05%, +0.27%) — the extreme lower tail of a peak distribution is
close to a constant by construction.

**Three methodology errors were found and corrected by measurement**, and
they are recorded because each produced a plausible wrong answer first:

- **Equal-mass CRPS bins.** Reusing the quantile grid that is right for
  reading a fan put **71.5% of the integral's $dz$ in two outer bins**. The
  model matched the marginal tails in one pass and never improved.
- **Epoch-granular early stopping.** One pass over 158k rows at batch 1024
  is 154 steps, so the optimum sat *inside* the first epoch and the
  selector could not see there. Every configuration reported its best at
  epoch 1.
- **A single inner split for selection.** Train's last year is 2021, which
  is calm; validate is 2022-2023, which is not. Selecting there kept
  fitting until the fan was too narrow for the later regime — **−5.9%** on
  `terminal_h5_q05` where a shorter fit scored +1.6%. Copying LightGBM's
  model but not its selection protocol compares two procedures, not two
  models.

**Consequences.**

**Nothing is promoted, and the gate is the reason, not caution.** Coverage
is 17/20, not 20/20, so DESIGN §7.7 check 3 fails. ADR 067's failure path
leaves the incumbent serving. `handlers/predict.py` still returns
`NotFound`, `predictions` stays empty, and `v_screen_live` — which already
`LEFT JOIN`s that table — shows nothing.

**Selecting among challengers on the split the gate scores is itself
fitting.** Five architectures were compared on validate and this one won.
That comparison cost something, and only the holdout can price it. **The
holdout (2024-2026, 82,957 events) stays untouched** and is spent once.

**torch is an optional extra** (`uv sync --extra neural`). All the
arithmetic — grids, CDF inversion, exceedance, CRPS — lives in
`core/distributions.py` and imports only numpy, so it is covered by the
90% `core/` gate and CI needs no GPU stack. `research/neural.py` imports
torch lazily.

**Invariant 4 is respected, not bent.** Two features carry NaNs a network
cannot consume. They are mean-imputed **with a companion indicator
column**, so the fact of missingness survives into the matrix. The
invariant forbids inventing a value and then forgetting you invented it.

**What would revisit this.** Coverage reaching 20/20 — the three failures
are `terminal_h5_q25`, `terminal_h10_q25` and `terminal_h10_q50`, all
over-covering in the same direction, which is the residual regime shift
Session 23 already found irreducible from train data. If a fourth auxiliary
task or a longer horizon closes them, the gate becomes reachable and the
promotion question becomes real. Until then this is a recorded result and a
research module, not a model.

## 171. CI moves to Python 3.13 and the floor moves with it

**Status.** Decided 2026-09-03. **Invokes ADR 164's reopening clause**, which
asked for exactly this evidence before any version was aligned. Amends ADR
164's "do not align the versions" for CI only; the workstation/`wivie`
difference ADR 164 actually decided is untouched. No `config_hash` move.

**Context.**

ADR 164 accepted that the workstation runs 3.14.3 and `wivie` runs 3.13.5,
and closed with:

> **What would reopen this.** A defect that reproduces on one machine and
> not the other, traced to the interpreter or the server version. Then
> align the one that matters and say which, rather than aligning on
> principle.

Session 24 produced that defect. `Ensemble.predict_pmf` returned
`np.mean(...)` directly, and mypy's `no-any-return` fired **in CI and
nowhere else**. Clearing `.mypy_cache` and running `--no-incremental` did
not reproduce it, which is the misleading part: "passes locally, fails in
CI" invites suspecting the cache, and that suspicion was wrong.

**The interpreter selects the dependency set, and that is the whole
mechanism.** Measured:

| environment | Python | numpy |
|---|---|---|
| workstation | 3.14.3 | 2.5.1 |
| `wivie` | 3.13.5 | — |
| Pi | 3.13.5 | — |
| **CI** | **3.11** | **2.4.6** |

numpy 2.4.6's bundled stubs type `np.mean` as `Any`; 2.5.x's do not. Nothing
in the source differed.

**Decision.**

**Move CI to 3.13, and move `requires-python` to `>=3.13` with it.**

**CI was the outlier, not `wivie`.** Two of the three real machines already
run 3.13.5, including the deployment target after the cutover. The obvious
alternative -- drop `wivie` to 3.11 so it matches CI -- was considered and
rejected on three counts:

1. It relocates the mismatch rather than removing it. The Pi stays on 3.13.
2. 3.13.5 is Debian 13's *system* Python. Putting `wivie` on 3.11 means a
   separately managed interpreter on the box that runs the scheduled jobs.
3. It moves the defect the wrong way. The cause is an older numpy; that
   change would import it **into production** rather than retire it from CI.

**The floor moves because a floor nothing tests is not a floor.** CI at
3.11 was the only thing verifying `>=3.11`, and no machine in this project
has ever run 3.11. Keeping the claim while testing only 3.13 would assert
support that nothing exercises -- the same failure this repo keeps
recording elsewhere, where a documented guarantee turns out never to have
been run.

**Consequences.**

`ruff`'s `target-version` moves to `py313` and `[tool.mypy] python_version`
to 3.13. That last one was **3.12 against a 3.11 floor**, carrying a comment
about parsing numpy 2.5's PEP 695 `type` statements -- a rationale that
never applied in CI, because the 3.11 interpreter resolves numpy 2.4.6 and
never sees those stubs. `python_version` tells mypy which syntax to assume;
it does not change which numpy `uv` installs. Two separate knobs, and only
the interpreter moves the dependency set.

The `tomli>=2.0.0; python_version < '3.11'` dependency marker is removed as
unreachable. It was already dead at the 3.11 floor -- `tomllib` has been
stdlib since 3.11. The matching `try/except ModuleNotFoundError` in
`jobs/config.py` is left alone: it is harmless, and deleting it is code
cleanup rather than a version decision.

**ADR 164 is not overturned.** Its subject is whether the two *research
machines* must carry identical software, and the answer is still no. CI is
a third environment it did not consider, and the bar for a test rig is
different: it exists to predict what the deployment target will do, so it
should match the deployment target.

**What would revisit this.** The workstation moving to a Python that
resolves a different dependency set from `wivie`'s, reproducing the same
class of defect in the other direction. The rule that follows from this ADR
is the general one: **when a gate disagrees across environments, compare
the resolved dependency versions before the source.**

## 172. The holdout is spent: dispersion ships, direction does not

**Status.** Decided 2026-09-04. **The holdout is spent and cannot be reused
as a clean estimate.** Answers ADR 113's kill criterion at the model layer.
No `config_hash` move. Nothing is promoted to serving yet.

**Context.**

ADR 019 assigns splits at event creation and says the holdout is evaluated
exactly once, at the end, and published whatever it says. On 2026-09-04, at
the user's instruction, it was read: 79,956 events, 2024-01-02 to
2026-09-03, against ADR 170's multi-task model fitted on train alone.

**Decision.**

**The dispersion family is the deliverable. The directional family is
retired at the model layer.**

| | validate | holdout |
|---|---|---|
| beats the constant | 18/20 | 17/20 |
| coverage within 5 points | 14/20 | **17/20** |
| mean improvement | +7.98% | **+7.71%** |
| `peak_h5_q95` | 22.72% | **23.34%** |
| `terminal_h5_q50` | +0.36% | **−0.72%** |
| `terminal_h10_q50` | +0.66% | **−0.99%** |

Mean improvement fell 0.27 points on data never seen, and calibration was
*better* on the holdout than on validate. **How far price travels after a
signal is genuinely predictable and generalises.**

**Session 24's directional headline is withdrawn.** "Both directional heads
clear a constant for the first time" was chosen on validate from five
architectures scored on validate. It did not replicate.

**Consequences.**

**What may be published.** The peak family, as a range, with `n_eff` and an
interval (invariant 8). Not a directional call: `terminal_h*_q50` is
negative out of sample and must not be presented as a midpoint the reader
can lean on.

**Calibration decays and refits must be scheduled.** Mean absolute coverage
error by year: 2024 **0.0182**, 2025 **0.0311**, 2026 **0.0480**. At that
rate it crosses DESIGN §7.7's 0.05 tolerance during 2027.

**The estimate is now weaker for everything that follows.** Every later
model is selected against validate, which has been scored many times. ADR
019's "once" has been used. This is stated so no future session quotes a
validate figure as if it carried holdout weight.

**What this does NOT retire.** The directional question was **mis-posed**,
not answered — see ADR 173. This ADR retires the directional heads *as
currently specified*, on labels that are not position-relative and a feature
set that omits the side.

---

## 173. `signal_type` must be a feature: the model was never told the direction

**Status.** Decided 2026-09-04. Amends ADR 113's feature set. Does not move
`config_hash` (features are not config). Supersedes the directional reading
of ADR 172, which measured a mis-posed question.

**Context.**

The user's observation: a `confluence_low` is a long and a
`confluence_high` is a short, and the strategy assigns sides for exactly
that reason. Checked, and the model has never been told:

- **Neither `signal_type` nor `side` is in `FEATURE_COLS`.** `side` sits in
  `META_COLS`, used only to sign `breach_depth`; `signal_type` is absent.
- **`fwd_ret_*` is the raw price return, not the position return.** Train
  medians: longs **+0.549%**, shorts **+0.282%** — both positive, because
  the label measures price movement rather than profit.

So `terminal_h*_q50` predicts the median price move of a pool that is 38%
longs and 62% shorts, without being told which, while the study's premise
is that the two move oppositely. **The question has no answer as posed.**

**It also explains the dispersion result.** `peak_ret_*` *is*
side-adjusted — shorts average **+2.28%**, positive because a fall is
favourable to a short. The two families differ by whether the label is
position-relative, not by magnitude against sign.

**Decision.**

**Add `signal_type` to `FEATURE_COLS` as a categorical**, rather than
`side`. It encodes the side and also distinguishes `confluence_low` from
`stoch_oversold`, which the premise says are different signals; `side`
would collapse that. The existing `META_COLS` comment declining to make
`side` a feature — "`signal_type` already encodes direction" — is correct
about the encoding and wrong that anything therefore carries it, because
`signal_type` was never a feature either.

**Consequences.**

**Measurable only on validate.** The holdout was spent one commit earlier
(ADR 172), so a side-aware model has no clean out-of-sample estimate. Any
gain must be reported with that caveat attached. This ordering was the
user's call, made with the cost stated.

**Position-relative labels are deliberately NOT changed here.** Rewriting
`fwd_ret_*` to mean profit would change what every consumer reads --
`cell_stats`, the screener, `research/returns.py` -- and break the
convention that a DataFrame column means what the SQL column means. Giving
the model `signal_type` lets it learn the sign conditionally instead. If
that proves insufficient, a *separate* position-relative label is the next
step, not a redefinition of an existing one.

**What would revisit this.** A side-aware fit that still fails on the
directional heads. That would be evidence about the signal rather than
about the feature set, and it is the measurement ADR 113's kill criterion
actually wanted.

### Measured the same day: it fails

`signal_type` does not recover direction. On validate, blind against aware:
`terminal_h5_q50` **+0.356% -> +0.111%**, `terminal_h10_q50` **+0.579% ->
+0.061%**, coverage 17/20 -> 15/20. Both heads went *down*.

**The pre-registered prediction failed in the informative direction.** The
run said in advance that terminal should move and peak should not. Peak fell
0.245 and terminal fell 0.111 -- peak moved *more*, which is the signature
of added capacity rather than of a mechanism engaging.

The likely reason is redundancy: `bb_pctb` near 0 with a low `k_full` already
*is* a confluence-low. The feature told the model nothing it could not
derive, and a seven-level categorical on ~8,000 effective samples costs a
little to carry.

**`signal_type` is kept as a feature anyway.** It is free to compute,
faithful to what the strategy actually does, and its absence was a genuine
defect in the specification even though repairing it changed no outcome. The
cost is inside the run-to-run noise.

**ADR 172's retirement of the directional heads is therefore final**, not
provisional. Direction has failed across five architectures on validate, on
79,956 unseen holdout events, and with the side explicitly supplied.

## 174. `p_touch` is the shipped product, and its interval is empirical

**Status.** Decided 2026-09-05. Second checkpoint, after ADR 172's
dispersion result. Amends ADR 093's framing of what a `Prediction` carries.
Does not move `config_hash`.

**Context.**

ADR 172 shipped a dispersion model and retired the directional heads. The
product implied by that was a *fan* -- five quantiles, with the midpoint
suppressed because it is negative out of sample. That is an awkward object
to put in front of a reader: a range with a hole in the middle.

Measured 2026-09-05, a better one already exists and required no new model.
`touched_3pct` is **exactly** `peak_ret_5d >= 0.03` (agreement 1.000 on
163,424 train events), so `distributions.exceedance` on the fitted peak head
*is* `Prediction.p_touch_3` -- a field the contract has carried since Phase
5 and which nothing has ever filled.

| target | base rate | Brier skill | AUC |
|---|---|---|---|
| `p_touch_2` | 0.652 | +3.15% | 0.607 |
| `p_touch_3` | 0.516 | +5.54% | 0.638 |
| `p_touch_5` | 0.298 | **+9.33%** | **0.689** |
| `p_touch_10` | 0.071 | +4.32% | **0.771** |

Calibration is monotone across all ten deciles, 0.284 realised at the
bottom against 0.755 at the top on a 0.516 base rate.

**Decision.**

**Ship the probability, not the fan.** `p_touch_2/3/5/10` is the primary
output. The quantiles stay in the payload because they are computed anyway
and DESIGN §7.4 defines them, but the reader-facing claim is the
probability, which is the quantity that is calibrated.

**Invariant 8's interval is empirical, from the reliability table, not from
the model.** This is the substantive decision.

A probability read off a predicted CDF has no natural confidence interval:
the model emits a point, and the ensemble spread across three seeds
measures seed choice rather than uncertainty about the world. Reporting
that spread would be reporting the wrong quantity confidently.

Instead the interval comes from what was **measured**: bucket validate
predictions by decile, count the realised rate in each, and attach that
bucket's cluster-weighted `n_eff` with a Wilson interval on the realised
rate. The claim then reads as it should -- *"predictions in this band
historically resolved at 0.755, on n_eff observations, interval x to y"* --
rather than as an unearned statement about this one event.

**Wilson, not normal-approximation.** The bands near `p_touch_10`'s 0.071
base rate are far enough from 0.5 that a symmetric interval would cross
zero or exceed one.

**Consequences.**

**`handlers/predict.py` stops returning `NotFound`.** That refusal was
correct for as long as nothing was calibrated. `test_handlers_predict.py`
pins the old behaviour and must be edited deliberately, which is the intent
recorded in that module's docstring.

**Writing `predictions` displays it.** `v_screen` already `LEFT JOIN`s the
table. The user has accepted display (single-user, LAN-only, 2026-09-04),
so no shadow flag is built.

**The calibration table is fitted on validate, which is contaminated.**
Validate has been scored many times across many architectures, so the
reliability numbers are optimistic by an unknown amount, and the holdout
was spent under ADR 172. The interval is therefore a *lower bound on
uncertainty*, and must be labelled as measured-on-validate wherever it
surfaces. Rebuilding it on genuinely fresh data is what the forward log is
for.

**The known limitation travels with the prediction.** Coverage decays with
distance from the training window -- 2024 0.0182, 2025 0.0311, 2026 0.0480
-- so anything displaying this says so, and refits are scheduled rather
than assumed.

**What this does NOT claim.** No directional call. `terminal_h*_q50` is
negative out of sample and stays unpublished (ADR 172). `p_touch` is the
probability of a *favourable* excursion given the side the signal already
assigned; it is not a statement that the trade will be profitable, which
additionally needs the adverse side (ADR 175).

**Amended the same day: a prediction keys on `event_id`, not on
`(ticker, as_of)`.** The first implementation keyed on the pair, because
that is what both screener views join on. The real data refused it --
fourteen ticker-days in the two months to 2026-09-05 carry two `next_open`
events, and they are **opposite sides**: BNS on 2026-08-25 has a
`bb_upper_touch` short and a `stoch_oversold` long; DDOG on 2026-08-06 has
a `bb_lower_touch` long and a `stoch_overbought` short.

The loud symptom was a `CardinalityViolation` on the first real write. The
symptom that mattered was the one a dedupe rule would have produced
instead: `p_touch` is the probability of a favourable excursion *for the
side the signal assigned*, so collapsing a ticker-day to one row would let
the screener render a long row beside the short's probability. A number
confidently about the opposite trade is worse than no number, and nothing
on screen distinguishes them.

Both views now join `p.event_id = e.id` (migration `e7b4c92f1a08`).
`(ticker, as_of)` remains as a non-unique index because
`handlers.predict` still looks up that way, and that lookup is now
knowingly ambiguous: given a ticker and a date it cannot name a side and
resolves by `(as_of DESC, id DESC)`, which is deterministic rather than
correct. → `BACKLOG.md`

## 175. The adverse head reads a fixed window, not `mae`

**Status.** Decided 2026-09-05. Extends ADR 174. Completes ADR 093's
`p_adverse_*` fields, empty since Phase 5.

**Context.**

ADR 174 ships `p_touch` and says plainly what it does not claim: it is the
probability of a *favourable* excursion given the side the signal assigned,
and it is not a statement that the trade will be profitable. That needs the
other side, which is the expected value

    E[net_ret] ~ P(target) x +5.30% + P(stop) x -4.38% + P(timeout) x -0.05%

measured over 163,424 train exits. The model currently fits favourable
excursion and nothing adverse, so two of the three terms are unavailable.

**`events.mae` exists and is the wrong label.** It is the minimum adverse
excursion **until the trade exits**, and the exit is decided by
`ExitParams` -- `target_pct`, `stop_atr_k`, `max_hold_days`. A head fitted
on it would be predicting "how far against me before *this exit policy*
closes the position", so every sweep of a threshold silently redefines the
training target. `peak_ret_5d` has no such coupling: it is a fixed
five-session window, and the model's other three heads are all of that
shape.

Two labels that differ in whether a config parameter is baked into them
cannot be compared, and the asymmetry would not show up as an error. It
would show up as an adverse head that degrades whenever a sweep runs.

**Decision.**

**Add `trough_ret_{1,2,3,5,10}d`, the exact mirror of `peak_ret_*`.**

    m_h = min over t in [1, h] of the entry-anchored return

`path.adverse` already holds the per-day series and is **side-adjusted in
position convention** -- a long uses `(low - entry) / entry`, a short uses
`(entry - high) / entry`, so negative means "against the position" on both
sides. The label is therefore directly meaningful for longs and shorts
without a sign fix, exactly as `favorable` is.

`p_adverse_3 = P(trough_ret_5d <= -0.03)`, and 5% likewise. That is
`1 - exceedance`, read off the same predicted CDF, so the adverse
probability costs one head and no new machinery.

**Why not reuse `mae` anyway, given it is already there.** Because the
failure is silent and slow. A sweep of `stop_atr_k` moves the label, the
head refits against the moved label, calibration still looks fine, and the
number on screen changes for a reason no reader could infer. The extra
columns cost one migration and one set-based UPDATE over a table that
already exists.

**Consequences.**

**`peak_labels.py` generalises rather than gaining a sibling.** The two
families differ in one aggregate (`max(favorable)` against
`min(adverse)`) and share the entry-offset rule, the closed-at-both-ends
window, and the completeness gate. Two copies of that SQL is two places for
the `next_open` offset bug to be reintroduced -- the one that mislabelled
80,273 of 155,344 events before it was caught.

**`mae` stays on `events` and stays useful.** It is the right quantity for
measuring what actually happened to a trade under the policy that ran,
which is what the backtest reports. It is only wrong as a *model target*.

**The heads go from four to six**, so `model_version` changes and the ADR
174 reliability tables must be refitted rather than reused. A table fitted
against a different ensemble miscalibrates silently.

**This does not make the system predict profit.** With both sides fitted,
the expected value above becomes computable from model output rather than
from historical cell frequencies. Whether it is *accurate* is a separate
measurement, and validate is contaminated (ADR 174), so it is a lead until
the forward log can score it.

## 176. Predictions are gated on market breadth

**Status.** Decided 2026-09-07. Operational gate on ADR 174's product. Does
not change the model, the config hash, or any stored probability.

**Context.**

`p_touch` is calibrated everywhere and its ability to *rank* is not.
Measured on validate, discrimination depends on market breadth -- the
fraction of the universe whose 20-day average sits above its 200-day:

| breadth, trend rising | n | AUC | Brier skill |
|---|---|---|---|
| 0.55-0.60 | 564 | 0.6575 | +7.17% |
| 0.60-0.64 | 1,701 | **0.7055** | +10.59% |
| 0.64-0.68 | 1,648 | 0.6120 | +4.92% |
| **0.68-0.72** | 1,882 | **0.5194** | −1.07% |
| **0.72+** | 1,155 | **0.5372** | −1.10% |

Cumulatively: below 0.68 gives **AUC 0.6255, skill +5.62%** on 6,078
events; at or above gives **0.5154, −0.56%** on 3,037. Three consecutive
bins on one side, two on the other, thousands of events each. That is a
sustained drop rather than one noisy bin.

**AUC 0.515 is a coin flip and negative skill means the base rate wins.**
In that state the model adds nothing over "51.5% of signals touch +3%".
Worse, the low band inverts: predictions under 0.40 resolve at 0.458 while
those from 0.40-0.55 resolve at 0.417, so a low `p_touch` is not a negative
signal there.

The mechanism is not mysterious. This is mean-reversion on oversold names.
When 68% of the universe is above its 200-day average and climbing,
"oversold" mostly means an ordinary week and there is no dislocation to
revert.

**Decision.**

**Publish `p_touch` always; gate the *ranking* on breadth < 0.68.** Above
the line the probability still displays -- it is calibrated and honest --
but the surface says the ranking is not reliable and must not be used to
choose between names.

**A gate, not a suppression.** `Suppressed` answers a thin cell with a
reason instead of a number, because there the number would be
untrustworthy. Here the number is trustworthy and only the *ordering* is
not, so removing it would discard something correct. This follows invariant
8's habit of shipping the evidence rather than a verdict.

**Breadth is stored on `market_days`**, computed from `indicators` in ~4
seconds for the full history. It is market-level daily data and that table
already holds `spx_close`, `vix_close` and `vix_pct_252d`.

**Consequences.**

**The gate is open most days.** Over the 30 sessions to 2026-09-04, breadth
averaged 0.671 and 21 of 30 days were below 0.68. Across 2026, 20% of
sessions are in the dead zone. This is a daily state, not a market cycle.

**This was found by searching validate, and validate has been examined
dozens of times.** The boundary's robustness across adjacent bins is much
better evidence than a single cut, but it is still a lead discovered by
search. `cscan outcomes` is the clean test and it is already running.
**Nothing should be sized on 0.6255 holding.**

**No subset rescues the dead zone.** Roughly fifteen slices were tested
inside it -- signal type, ticker drawdown, volatility percentile, signal
strength. One flagged (`dd_52w` 10-20%, AUC 0.667, n=701), which is what
one search of fifteen produces by chance. Not adopted.

**What this does NOT claim.** The threshold 0.68 is where the measured drop
sits on this split; it is not a law. The gate is a display state and a
warning, not a trading rule, and ADR 001's advisory-only constraint is
untouched.

**AMENDED 2026-09-25: the forward log refutes the ranking claim, and this
ADR named that test itself.** The text above says "`cscan outcomes` is the
clean test and it is already running" and "Nothing should be sized on
0.6255 holding." It was not running -- the log stalled and resolved 0
predictions for four nights until ADR 200 -- and now that it is, it
disagrees.

Measured on **9,656 resolved predictions**, 2026-07-14 to 2026-09-17, each
joined to `market_days.breadth_ma_above` at its own signal date:

| | validate (above) | **forward log** | n | 95% CI |
|---|---:|---:|---:|---|
| AUC, breadth < 0.68 | 0.6255 | **0.6108** | 7,924 | [0.5985, 0.6231] |
| AUC, breadth >= 0.68 | **0.5154** | **0.6381** | 1,732 | [0.6112, 0.6650] |

**Above the floor ranks BETTER out of sample**, by +0.0273 AUC (z = +1.81).
The coin flip does not reproduce: 0.5154 sits far outside the measured
interval. The decision above rests specifically on ranking -- "`p_touch`
only *ranks* when breadth < 0.68" -- and that is the claim that failed.

**Something real is there, and this ADR attributed it to the wrong
mechanism.** Brier skill does split the way the original measurement found:

| | base rate | Brier | skill |
|---|---:|---:|---:|
| breadth < 0.68 | 0.5587 | 0.2313 | **+6.2%** |
| breadth >= 0.68 | 0.4042 | 0.2447 | **-1.6%** |

Brier mixes calibration with discrimination. AUC isolates ranking and says
ranking is fine. What differs across the floor is the **base rate** --
0.5587 against 0.4042 -- while the isotonic tables are anchored to one
level, so above the floor the published probabilities are systematically
too high. That is the non-stationary base rate `CLAUDE.md` already records
as the shipped-probabilities-run-low problem, not a ranking failure, and
ADR 179 already refuted the rolling window as its fix.

**Consequence: the gate stays dormant and is not wired to a surface.**
Displaying "Ranking unreliable" above 0.68 would print a warning on days
when ranking is measurably fine, which is worse than printing nothing.
`core/breadth.py`, `ranking_gate_open`, the labels and the copy all stay --
they cost nothing and the question may come back with a different
threshold -- but nothing consumes them, and that is now deliberate rather
than an oversight. The oversight is recorded in `BACKLOG.md`.

**`cscan breadth` stays scheduled** (added to `nightly` 2026-09-24, six
seconds). The column is honest, cheap, and it is what made this test
possible; it was 22 days stale when the test was first attempted.

**Two limits on this refutation, which is why the ADR is amended rather
than withdrawn.** The above-floor sample is 1,732 rows from a single
episode, so it is one regime rather than a cross-section of them. And the
scores come from **six different `model_version`s**, because `weekly`
refits -- a pooled AUC across six models is not a clean instrument for a
threshold question. **The honest reading is that the gate's evidence no
longer supports shipping it, not that the effect is proven absent.**


## 177. The model trains and serves on `touch` entry, not `next_open`

**Status.** Decided 2026-09-08. Changes what `research/features.py` selects
and therefore what every head is fitted on. Does not move `config_hash`:
both entry kinds already exist on `events` and neither row's meaning
changes.

**Context.**

`p_touch_3` has answered "if I buy at tomorrow's open, how likely is a 3%
favourable excursion within five sessions". That is not the question a
reader has. The poller notifies within five minutes of a signal, and
anyone acting on it buys near the price they are looking at, not after an
overnight gap.

**The first measurement of this was wrong and is corrected here.** It
included `breach_depth`, which is `(lower - low) / (upper - lower)` -- the
signal day's LOW against the t-1 band. Day t's low is final before day
t+1's open, so a `next_open` entry knows it; at the moment price crosses
the band intraday, the session's eventual low has not happened. Under
`touch` that feature is **look-ahead**, and
`test_it_is_causal_for_the_only_entry_kind_built` failed the instant the
entry kind changed. Invariant 3, caught by a test that says so in prose.

**Re-measured with `breach_depth` removed from every arm**, population held
constant (91,551 against 91,546 train, 19,141 validate each):

| field | `next_open_bands` | `next_open_bands_nodepth` | `touch_nodepth` | `touch_leaky` |
|---|---|---|---|---|
| `p_touch_3` | 0.6289 / +6.67% | 0.6286 / +6.57% | **0.6589 / +10.14%** | 0.6797 / +12.31% |
| `p_touch_5` | 0.6782 / +8.99% | 0.6789 / +9.11% | **0.7058 / +13.63%** | 0.7159 / +14.64% |
| `p_adverse_3` | 0.5943 / +3.75% | 0.5953 / +3.83% | **0.6283 / +7.17%** | 0.6774 / +11.91% |

**The decision survives; the size of the win does not.** `touch` still
beats `next_open` on every field with the leak removed -- `p_touch_3` skill
+6.57% to +10.14%. But `p_adverse_3` was inflated by two-thirds (+7.17%
honest against +11.91% leaked), which is exactly what a feature encoding
the session's low does to a *downside* probability. The originally reported
"more than triples" was mostly the leak.

**`breach_depth` is deleted, not merely dropped.** Removing it moves
`next_open` AUC by 0.0003, so it earns nothing where it is legal and is
unusable where it is not. Leaving the code in place invites someone to
re-add it to `FEATURE_COLS` and reopen an invariant-3 hole for no gain.

Restricting `next_open` to the band types changed almost nothing (0.6353 to
0.6289), so this is the entry convention and not the population.

**Why.** A `next_open` label measures a forward window from a price the
features never saw. The overnight gap between signal and fill carries news
and index moves nothing in the feature vector predicts, and that is noise
added to the *label*. Label noise caps discrimination regardless of feature
quality. Entering at the touch price removes it.

The base rates move the same way: `p_touch_3` base rises 0.516 to 0.548
while `p_adverse_3` falls 0.351 to 0.316.

**Decision.**

**`features.TRAINING_ENTRY_KIND = "touch"`.** A module constant beside
`FEATURE_COLS` and `LABEL_COLS`, not a `Config` field. It selects which
existing rows the model reads; it does not change what any row means, what
the backtest computes, or what a `split_key` is. Putting it in the hashed
config would move `config_hash` off `0523841076f47293` and orphan every
row keyed on it, which is the mistake ADR 176 already made once.

**Consequences.**

**Stochastic-only signals become unscoreable, and this is the deliberate
cost.** A touch entry needs a band level to fill at; `stoch_overbought`
and `stoch_oversold` have none and carry no `entry_price` in any split
(0.0%, against ~100% for every band type). That is 68,869 train events,
42% of the old population.

**Confluence loses nothing, which is why the cost is acceptable.**
`detect` fires `CONFLUENCE_LOW` when `lower_touch and oversold and
agrees_long`, and DESIGN §4.7's debounce then collapses the coincident
`bb_lower_touch` and `stoch_oversold` rows into that single slot (ADR 057).
Measured: **zero** of 68,869 stochastic rows share a ticker-date with a
confluence row. The stochastic *condition* is fully retained inside
confluence; what is dropped is only stochastic-fired-without-a-band-touch,
which the regime slices already showed to be the weakest setup
(`stoch_overbought` AUC 0.5189).

**Validate shrinks to 19,160 from 34,195**, so every estimate under this
configuration is noisier than the numbers it replaces. The gaps are large
enough to survive that; smaller future comparisons will not be.

**This does not repeal ADR 176.** The breadth gate was measured on
`next_open` and whether `touch` changes the regime dependence is **not yet
measured**. Until it is, the gate stays exactly as it is.

## 179. The model refits on a rolling window; the forward log is never trained on

**Status.** Decided 2026-09-08. Supersedes the fixed split bounds in
`SplitParams` for *training* purposes; ADR 019's assignment at event
creation is unchanged. Does not move `config_hash`.

**Context.**

The splits were fixed in advance and have not moved: train 2010-03-31 to
2021-12-31, validate through 2023-12-29, holdout after. That was right
while the question was "does this work at all". It is wrong now, for two
measured reasons.

**The model drifts from the market it scores.** Mean absolute coverage
error by year: 2024 **0.0182**, 2025 **0.0311**, 2026 **0.0480**. At that
rate it crosses DESIGN §7.7's 5-point tolerance during 2027. Nothing about
the architecture causes this; the training window simply recedes.

**46,232 labelled events sit outside the training window** -- 2024-01-02 to
2026-08-28, on the `touch` grain the model now uses (ADR 177). That is 49%
more data than the 94,054 currently trained on, and it is the most recent
2.7 years, including the only period resembling the market the model runs
in today.

**Decision.**

**Refit weekly on a rolling window**, all three bounds moving together:

    today - 5y  ->  today - 6mo    train
    today - 6mo ->  today - 5d     validate
    today - 5d  ->  today          forward log

**The forward log is never trained on, and that is the load-bearing half of
this decision.** `outcomes` holds predictions recorded before their results
existed -- the only estimate in this project that nothing has iterated
against. Training on it converts it into another contaminated split, and
the conversion is irreversible: once a row has taught the model, no later
run can un-teach it. The measurement instrument is worth more than the
marginal rows.

Newly closed labels do enter training, but only *after* they have served as
forward-log evidence. Nothing is wasted; the order is what matters.

**Purging is not optional here.** `core/folds.py` already implements the
embargo the walk-forward ladder needs, and a rolling refit uses the same
machinery. A 10-day forward window means the last 10 days of any train
period overlap the first days of validate, and without the purge the model
sees its own validation labels.

**Consequences.**

**No untouched historical split remains.** The holdout was spent on
2026-09-04 (ADR 172); training on it now spends it a second way. After this,
the forward log is the *only* clean evidence, which is precisely why the
rule above is absolute rather than a default.

**A refit is a new `model_version`**, and ADR 174's reliability tables must
be refitted with it. A table fitted against a different ensemble
miscalibrates silently -- plausible numbers, never an error.

**2022 eventually enters training.** Train's worst year is 2011 at 0.603 of
sessions above the 200-day SMA, against 2022's 0.151, and the coverage gate
fails on exactly that regime. A window reaching back into 2022 includes it.
That may close the gate without any architecture change, which is the
cheapest available test of the label-shift diagnosis.

**Amended 2026-09-08: the window is seven years, not five.** The first
version of this ADR said five, and five cannot select its own step count.
`core.folds.walk_forward_folds` needs `DEFAULT_MIN_TRAIN_YEARS = 5` of
training before its first validation year, so a five-year window builds
**zero** inner folds, six builds one, seven builds two. `neural.fit` then
fell through to `DEFAULT_STEPS = 300` and reported it in the same `steps`
field a real selection writes.

The test ran that way on 2026-09-08 and looked like a clean win -- the four
heads the fixed arm fails all improved sharply -- while the rolling arms had
simply trained 2.5x less than the fixed arm's [776, 909, 591]. Every one of
those heads fails in the **over**-coverage direction, which is what a
shorter fit produces. `RESULTS.md` carries the full retraction.

`neural.fit` now raises on an empty ladder rather than falling through. Two
folds against seven years is still a thin ladder and any re-run must say so.

**Amended again 2026-09-08, after the seven-year run: the rolling window is
REFUTED, and this clause is withdrawn.** Run twice, identical to four
decimals, step counts properly selected. Split by task family:

| family | shipped as | `fixed` | `roll7` |
|---|---|---|---|
| **peak** | `p_touch_2/3/5/10` | **10/10** | 6/10 |
| **trough** | `p_adverse_3/5` | **10/10** | 8/10 |
| terminal | **nothing displays it** | 6/10 | **10/10** |

Rolling inverts which family works. It takes `terminal` from 6/10 to 10/10
and `peak` from 10/10 to 6/10, and **every shipped probability reads `peak`
or `trough`** — the `terminal` head backs only `q05..q95`, negative out of
sample under ADR 172 and displayed nowhere. The window improves the family
nobody sees and degrades both the product ships.

The aggregate concealed it: 26/30 against 24/30 reads as a marginal loss
rather than an inversion.

**And the premise above is wrong.** All four heads the fixed arm fails are
`terminal` heads, so "the coverage gate fails on exactly that regime" was
true of a family no surface reads. `peak` and `trough` are 10/10 under the
shipped configuration. The label-shift diagnosis is not supported and the
window is not the fix.

**What survives of this ADR:** the forward log is never trained on, a refit
is a new `model_version` requiring refitted reliability tables, weekly
rather than nightly, and the rule that newly closed labels enter training
only after serving as forward-log evidence. Those stand. Only the rolling
*window* is withdrawn — refits continue on the fixed split.

The live calibration bias on `p_touch_3` is a separate open question, caused
by a non-stationary base rate (`RESULTS.md` 2026-09-08), and this result
rules out the rolling window as its remedy.

**Weekly, not nightly.** Labels close on a 5-10 day lag, so a daily refit
would train on almost the same rows and burn ~11 minutes doing it.
`weekly` already runs the backtest that produces the labels.

**What this does NOT do.** It does not make the model "learn from its
mistakes" in any online sense -- there is no feedback from a prediction's
error into the next fit beyond that row's label entering the training set
like any other. The gain is recency and volume, not correction.

---

## 180. Serving scores only the signal types the model was fitted on

**Status:** accepted, 2026-09-08. Supersedes nothing; corrects a defect in
ADR 174's serving path.

**48% of shipped predictions were extrapolation, and nothing said so.**

Measured on the live generation `0523841076f47293`:

| signal_type | predictions | in the training frame |
|---|---:|---|
| `stoch_oversold` | 2,438 | **none** |
| `stoch_overbought` | 1,769 | **none** |
| `bb_upper_touch` | 1,178 | yes |
| `confluence_high` | 1,119 | yes |
| `bb_lower_touch` | 1,055 | yes |
| `confluence_low` | 991 | yes |
| `bear_close_above_upper` | 149 | yes |

4,207 of 8,699 rows were for two signal types the model had never seen. The
screener rendered each with a calibrated probability, a confidence interval
and an `n_eff`, formatted identically to the 4,492 that were legitimate.
Invariant 8 was satisfied to the letter and the number still meant nothing.

### The cause is a correct safety measure, which is why it survived review

`build_training_frame` drops rows with NULL labels. Stochastic-only signals
carry no fill price under ADR 177's `touch` entry, so they have no forward
return, so they were dropped -- silently and for a good reason.

`build_serving_frame` drops `LABEL_COLS` **outright**. That is ADR 174's
guard: a serving frame that cannot see a label cannot be pointed at the
holdout by accident. Having dropped them, it has nothing left to filter on,
so it keeps every row.

Neither builder is wrong on its own. The population they disagree about is
created *by* the guard in one of them, and no test compared the two.

### What it cost, measured on the forward log

1,966 out-of-population predictions had resolved by 2026-09-08, against
4,020 in. Brier skill is scored against each population's own base rate, so
a different underlying hit rate cannot flatter either arm:

| | n | Brier | base-rate Brier | skill | predicted | actual | gap |
|---|---:|---:|---:|---:|---:|---:|---:|
| in population | 4,020 | 0.2256 | 0.2450 | **0.079** | 51.7% | 57.1% | −5.4pp |
| outside it | 1,966 | 0.2445 | 0.2499 | **0.021** | 52.3% | 49.0% | **+3.3pp** |

The model hands both groups about 52%. Their real rates differ by eight
points. It is not merely less accurate off-distribution, it is **blind to
the distinction** -- and the sign of the error flips. In population it
understates, which is the cheap direction. Outside it overstates by 3.3
points while skill falls to roughly a quarter, which is the direction that
costs a reader money.

A separate oddity, recorded and **not** built on: all 1,966 out-of-population
rows have a wholly NULL `q05..q95` fan, against 2,173 of 4,020 in population.
The rate differs sharply but the in-population nulls have no explanation
yet, so this is a `BACKLOG.md` item rather than a second guard.

### The decision

`build_serving_frame` takes `trained_types` and keeps only rows matching it.
`run_predict` passes `predictor.trained_signal_types`, read off the fit
itself.

**Not a hardcoded list.** Which types training contains moves as the
backtest prices more events: once stochastic rows carry fills they gain
labels, enter training, and become predictable -- in that order, which is
the correct order. A literal list would freeze that and drift silently.

**An empty sequence drops everything, and `None` means no filter.** A fit
that saw no signal types is a broken fit, and the natural `if not
trained_types` would read it as "no restriction" and score the whole
population off it. That is the exact failure this ADR exists to stop, so it
gets its own test.

### The 4,207 rows already written are flagged, not deleted

`predictions.model_scored` (migration `a1c7f3b09d84`) defaults to `false`,
is backfilled from `signal_type`, and is set explicitly by the writer.
`v_screen` and `v_screen_live` join on it.

They are kept because those 1,966 resolved outcomes are a third of the whole
forward log and the only direct measurement the project has of what this
model does off-distribution -- the evidence the table above rests on, and
exactly what ADR 179's rolling refit needs to keep scoring.

**`v_forward` is deliberately not filtered.** It is the scoring log. What
the model does outside its training population is what that log is for.

**`false` is the safe default** rather than a convenience. A row written by
some future path that has not been filtered stays out of the screener until
someone looks at it.

---

## 181. A fitted predictor is persisted, and refused on any mismatch

**Status:** accepted, 2026-09-09. Amends ADR 174/175's "refit, never load
a pickle".

**A signal should carry a prediction by the time it reaches the screen.**
It cannot today: the screener shows a poller fire the moment it lands, and
the probability appears at the next `nightly`.

### Why the obvious fix does not work

Run `cscan predict` on a short cadence during the session. Measured, that
is **24 model fits per run** — three seeds, each a seven-fold inner
walk-forward ladder plus a final fit — for about eleven minutes. At a
fifteen-minute cadence it is roughly **4h45m of CPU per day** to produce a
few hundred forward passes.

And it buys nothing. The refit differs from last night's only by one more
day of closed labels on ~91,000 training rows. The features being scored
are identical either way: both paths read the live fire.

**The eleven minutes is training. The forward pass is milliseconds.**

### What the old rule protected

"Refit, never load a pickle" existed so a fit could never outlive the
feature code that built it. That danger is real and specific: reorder a
feature column, load the old weights, and every number produced is wrong
against the new design, with no error anywhere.

**But that failure is not caused by persisting. It is caused by loading
without checking.** The rule prevented it by making the artifact
impossible, which also made per-fire scoring impossible.

### The decision

Persist the fit; refuse to load it whenever `config_hash` **or** `git_sha`
has moved. Same guarantee, enforced at load rather than by never writing.

Both hashes are needed and neither is redundant:

- `config_hash` catches a threshold sweep, which moves the **population**
  the calibration was fitted on. The weights would still load and still
  produce probabilities — about a different population.
- `git_sha` catches a feature reordered or redefined in **code**. That
  does not touch the config, so its hash is unchanged. Only `git_sha`
  notices.

A refusal is loud and recoverable. A silent mismatch is neither.

**`.npz` and JSON, not pickle.** A pickle executes on load and encodes
Python classes, so it runs arbitrary code from disk and breaks on a
refactor that renames a dataclass. The artifact travels to the Pi, which
makes both properties unacceptable. It is read with `allow_pickle=False`,
and a test asserts the written file is actually readable that way.

### The forward pass is reimplemented in numpy, and that needs a guard

`core/inference.py` runs the network without torch: the model is a
three-layer MLP with linear heads, so it is four matmuls, a GELU and a
softmax. Dropout is the identity at inference. This is what lets the Pi
score a fire — numpy is already there via pandas, against a 2GB ARM torch
wheel that has no business on that board.

**A second implementation that drifts from the first is worse than no
second implementation**: it produces plausible numbers that are wrong, on
a surface a reader looks at. So the contract is not "numpy inference
works", it is "numpy inference is the same arithmetic", and
`test_inference_parity.py` holds it — GELU to 1e-9, softmax to 1e-12, the
full pmf to 1e-5 on random input (float32 in torch against float64 here,
so tighter would fail on precision rather than on disagreement).

Three specifics have their own tests because each is a way to be quietly
wrong:

- `torch.nn.GELU()` defaults to the **exact erf** form, not tanh. They
  differ by ~1e-3 near the elbow, a hundred times the tolerance, so the
  wrong choice fails loudly. A test asserts we are *not* the tanh form.
- `softmax` shifts by the row max before exponentiating. Without it a
  logit near 750 overflows to `inf` and the row returns NaN, which reaches
  the screen as a *missing* probability rather than an error.
- The ensemble averages probability **mass**, not logits. Averaging logits
  then softmaxing is a different, sharper distribution.

`export_weights` walks `nn.Linear` children in order rather than naming
layers, so a change to `_build_module` is picked up instead of silently
exporting a stale architecture.

### What this does not change

`nightly` still refits every run, and the forward log is still never
trained on (ADR 179). The artifact is a **cache of tonight's fit**, not a
model that persists across code changes — which is precisely what the two
hashes enforce.

`core/inference.py` performs no IO, per invariant 1. `jobs/artifact.py`
owns the file.

---

## 182. Phase 6's two remaining gates, restated

**Status:** accepted, 2026-09-09. Amends the Phase 6 gate list in
`docs/TESTS.md` §10.

Two of the four Phase 6 gates are met: the forward log accumulates and
resolves (5,986 rows, all scored), and the model beats its base rate. The
other two were written before ADR 180 and 181, and this session found the
reasons both are under-specified.

### "Model beats cell-lookup Brier score on validation"

**Under-specified in two ways, and both were hit for real.**

*Which population.* ADR 180 found 48% of shipped predictions were for
signal types the model was never fitted on. In-population Brier skill is
**0.079**; outside it, **0.021**. A gate that pools them reports something
between two numbers that mean different things.

*Which family.* The seven-year rolling test showed the aggregate hides an
inversion. Split by task family under the shipped configuration: `peak`
**10/10**, `trough` **10/10**, `terminal` **6/10** — and every shipped
probability reads `peak` or `trough`, while `terminal` backs only
`q05..q95`, which no surface displays. A pooled "26/30 heads pass" reads as
a mild problem when it is a total inversion of which family works.

**Restated:** the model beats the base rate **on the fitted population**
(ADR 180's `model_scored` rows), reported **per task family**, and a family
that reaches a surface must pass before one that does not.

### "Reliability diagram renders"

**"Renders" is a UI gate for what is an evidence gate.** The diagram
already exists as data, and what it shows is the finding: bucketing
`p_touch_3` eight ways over the forward log gives a monotone realised rate
(41.6% to 87.1%, nothing crossing) while the **shipped value falls outside
the bucket's own 95% Wilson interval in six of the eight**, always low.

A gate satisfied by a chart appearing would have passed without anyone
checking that.

**Restated:** the reliability table is computed from the forward log,
published with Wilson intervals on Kish `n_eff`, and a bucket whose shipped
probability lies outside its own interval is **visible as such**. Rendering
is how it is delivered, not what is being asserted.

### "Promotion gate rejects a deliberately flattened model"

**Left exactly as written, and it is now the most important of the four.**
`test_promotion_gate.py` has 45 passing tests and not one of them makes the
gate refuse anything. A gate never shown to reject is a gate nobody has
tested.

This session's recurring failure was a broken measurement agreeing with
itself: a void rolling test that looked like a clean win, a coverage gate
guarding a family nothing displays, 48% of predictions extrapolating with a
calibrated number attached. Feeding the promotion gate a model flattened to
the base rate and asserting refusal is cheap, and it is the only evidence
the gate does its job.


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

### What this does not change

The other two Phase 6 gates stand as written and are met. Holdout is still
evaluated exactly once, at the end, and published whatever it says.

---

## 183. `in_watch` events are scored cosmetically, and say so

**Status:** accepted, 2026-09-09.

**A reader clicking any ticker expects a number.** Today 8,780 recent
`in_watch` events carry none, because `features._SQL` filters `AND
e.in_trade` and both the training and serving frames read it.

### Why this cannot be fixed by training on them instead

That was the first thing checked, and the population is not there.
`peak_labels.py:120` writes labels for `in_trade` rows only, so measured
2026-09-09 on the live generation:

| universe | events | filled | **labelled** | trainable |
|---|---:|---:|---:|---:|
| `in_trade` | 160,821 | 160,757 | **160,473** | 94,335 |
| `in_watch` | 107,533 | 107,501 | **443** | **347** |

347 trainable rows against 94,335. Path capture prices these events, so
they have entry prices; nothing computes their labels. Removing the
`in_trade` filter from `peak_labels` and rebuilding would produce them,
and that is a **model change** — it moves the training population and
needs measuring, not a display change made in passing.

### The decision

Serve them, flagged. `build_serving_frame(include_watch=True)` widens the
filter to `TRADE_OR_WATCH`; the training frame keeps `TRADE_ONLY` and a
test asserts both.

**`predictions.cosmetic` is a separate column from ADR 180's
`model_scored`, and the distinction is the point.** `model_scored` answers
"was this signal *type* in the training frame". `cosmetic` answers "was
this *population*". A row can be a fitted type — `confluence_low`, say —
on a population the model never saw, so one overloaded flag would leave the
reader unable to tell which caveat applies.

`in_trade` joins `META_COLS` so `build_rows` can read it. **Carried, never
a feature**: it is constant across the training frame by construction, so a
model splitting on it would split on nothing, and on a widened serving
frame it would let the network read universe membership the fit never saw
vary.

### The caveat replaces the normal one rather than appending to it

The standing caveat says "use these to rank, not as exact odds", which
still asserts the ordering means something. For a cosmetic row it does not:
there is no measured ranking claim either, because nothing here has been
checked against what happened to names in this state.

So a cosmetic row gets its own text, **opened by default** rather than
collapsed. The normal caveat collapses because it qualifies a working
number. A reader who never expands this one would take an extrapolation for
a measurement.

### Extended to every event, 2026-09-09

The first version scored `in_watch` only. Measured in the 45-day serving
window:

| universe | events | **tickers** |
|---|---:|---:|
| `in_trade` | 2,104 | 246 |
| `in_watch` | 1,224 | 133 |
| **neither** | **9,545** | **1,040** |

**Most tickers live in neither.** 1,040 of roughly 1,419 have events only
outside both universes, so "a probability for any ticker you click" was
false for three quarters of them with `in_watch` alone.

`--universe` replaces the boolean: `trade` (fitted, the default), `watch`,
`all`. `ANY_UNIVERSE` is the empty string rather than `AND TRUE`, so the
generated SQL reads as though the clause was never there — someone
auditing what the serving frame selects should not have to work out
whether a filter is deliberately inert.

**No third caveat.** `cosmetic` already means "not in the trade universe
when scored", which is true of both cases, and the caveat text does not
claim the model is *nearly* right about `in_watch` and *very* wrong about
the rest. It says the model never saw this population and nothing here was
checked, which is equally true either way. Splitting it would imply a
gradient the evidence does not support.

### The scheduled jobs score every universe too, 2026-09-09

`--universe all` on the CLI is not enough. `nightly` and `weekly` both call
`run_predict` directly, and both defaulted to `trade` — so the cosmetic
coverage would have survived exactly until the next scheduled run and then
vanished.

**The weekly case is the worse one.** The refit scores as well as fits, so
a `trade`-only weekly would blank every cosmetic ticker until the next
nightly filled them back in. A page that empties and refills on a weekly
cycle reads as a bug, and the likely response is to "fix" it by narrowing
something else.

Both now pass `ANY_UNIVERSE`, pinned by tests — including one asserting the
constant is genuinely unrestricted, because the other two are source checks
that would still pass if it were quietly redefined.

**Training is untouched and stays `TRADE_ONLY`**, asserted separately.
Widening serving is this ADR; widening training would be ADR 180 again.

### What keeps this from being ADR 180 again

ADR 180 was 48% of predictions silently extrapolating. The difference is
not the extrapolation, it is the silence: this is off by default
(`include_watch=False`, asserted by test, so `nightly` cannot start writing
it because a default flipped), restricted to serving, marked on the row,
and stated in the dialog before the reader sees the number.

---

## 184. The refit is weekly; everything else scores from the artifact

**Status:** accepted, 2026-09-09. Corrects the wiring ADR 181 left behind.

`cscan predict` does two things — **refit** the model and **score** events
with it — and ADR 181 put the whole command in `nightly`. That was wrong,
and the reason is not cost.

**A refit replaces the model.** Running it nightly means the probability a
reader compares between Monday and Tuesday came from two different models.
The number moved and nothing on the surface says whether the signal changed
or the model did. That is a worse property than a week-old model.

The cost is the smaller argument and still real: 24 model fits, ~11
minutes, to learn one more day of closed labels on ~91,000 training rows.

### The split

| job | does | costs |
|---|---|---|
| `weekly` | **refit**, after the backtest that wrote this week's labels | ~11 min |
| `nightly` | score today's events from the saved artifact | milliseconds |
| live / poller | score a fire as it lands, on the Pi | milliseconds |

**Order inside `weekly` is load-bearing.** The refit runs *after*
`run_backtest`, because that is what closes the forward windows and writes
the labels the fit trains on. Refitting first would train on last week's
population and stamp a `model_version` implying otherwise.

### Failure handling differs by job, on purpose

A `StaleArtifact` in `nightly` is **reported and skipped**, not fatal.
Everything above it is already committed to research, and the weekly refit
is what fixes a stale artifact — failing the night would not, and would
mark a good ingest bad.

A failed refit in `weekly` is **reported and skipped** too. The label
refresh is the weekly's contract; last week's artifact keeps serving until
the next attempt. **A week-old model is a known quantity; no model is
not.**

### What this makes possible

Per-fire scoring. With the refit on a weekly cadence the artifact is stable
for days at a time, so the Pi can score a poller fire the moment it lands
without waiting on anything. That was ADR 181's stated purpose and it could
not work while the model was being replaced every night.

---

## 185. The fitted model travels in the database

**Status:** accepted, 2026-09-09.

The Pi scores poller fires from a saved artifact (ADR 181), so the artifact
has to reach the Pi. `scp` from the research machine was the obvious route
and is the wrong one.

**It makes the autonomous path depend on ssh keys between two boxes**, and
it breaks differently after the `wivie` cutover, when the machine doing the
pushing changes. The Pi already holds a serving connection and reads
everything else it needs through it. One row rides that connection.

`weekly` publishes after the refit; `predict --serving` fetches before
scoring. A no-op when the local copy already matches, which matters because
the poller asks on a 20-second cadence and the payload is 3.6 MB.

**One row per `config_hash`, replaced.** Not an append-only log: two
artifacts for one generation is not a state anything wants to resolve at
read time, and a scorer picking "the newest" would silently prefer a
half-written row over a good one.

**`bytea`, not a path.** The bytes are the `.npz` exactly as
`savez_compressed` wrote them, so the reader is `np.load` on a buffer and
nothing has to agree about filesystem layout across three machines.
`STORAGE EXTERNAL` because the payload is already compressed and TOAST
would spend CPU re-compressing incompressible bytes.

**Publishing failure is reported, never fatal.** The refit already
succeeded and the previous artifact keeps serving. The same rule as ADR
184: a week-old model is a known quantity.

---

## 186. The staleness guard is a design fingerprint, not `git_sha`

**Status:** accepted, 2026-09-09. Corrects ADR 181.

ADR 181 refused an artifact whose `git_sha` did not match the running code.
The intent was right and the mechanism was wrong.

**Measured 2026-09-09.** The Pi refused a perfectly good artifact because
the only intervening commit added a `--serving` flag to `predict`:

```
refused: artifact git_sha 38bf331 != c33b178: the feature code moved
```

A CLI option cannot reach the design matrix. `git_sha` is a proxy for "did
the feature code move" and a poor one — it changes on a docs commit, a CSS
tweak, a comment. With the refit on a weekly cadence (ADR 184) and commits
landing daily, the Pi would spend most of the week unable to score.

**A guard that fires on changes it can prove are irrelevant gets worked
around, and then it guards nothing.**

### What replaces it

A hash of what actually decides the matrix: the feature column list **in
order**, every categorical's levels **in order**, the network shape, and
`IMPUTE_COLS`.

This is **stricter** where it matters. A reordered column changes it; so
does a dropped sector level, a new feature, or a layer added to the trunk.
`git_sha` catches those only because they coincide with a commit, and would
miss them entirely on an amended one.

Ordering is the point, so the parts are joined positionally and never
sorted — `(bb_pctb, k_full)` and `(k_full, bb_pctb)` are different matrices
and must hash differently.

**`git_sha` is still recorded**, because a reader asking which commit
produced a model has no other answer. It is simply not what `load` refuses
on. `config_hash` still gates, unchanged: it catches a sweep moving the
population, which the fingerprint cannot see.

`ARTIFACT_VERSION` goes to 2, so an artifact written before this refuses
rather than loading without a fingerprint.

---

## 187. The harness validates the universe, not the cosmetic rows

**Status:** accepted, 2026-09-09.

The harness failed on 2026-09-09 with `entry_sanity` 2, `exit_sanity` 7,
`non_overlap` 328. It last passed 2026-08-30 over 1,379,144 events; the
table now holds 10,824,053.

**The engine is not the problem, and that was worth proving before
touching anything.** Run per slice:

| slice | events | verdict |
|---|---:|---|
| `in_trade` | 1,129,486 | **all five PASS** |
| `in_watch` | 769,089 | **all five PASS** |
| everything | 10,824,053 | entry 2, exit 7, non-overlap 328 |

Every violation comes from the **8,925,478 out-of-universe rows**, which
ADR 178's cosmetic backfill priced so a ticker page would not be blank.
Those were never produced by the backtest engine whose invariants these
checks assert.

### Why this is a boundary and not a convenience

**The harness validates rows that enter a statistic.** Cosmetic rows never
do: they are excluded from every cell, flagged `cosmetic` (ADR 183), and
rendered with a caveat saying the model never saw their population.
`non_overlap` in particular asserts that two cluster heads on one
`(ticker, side)` do not overlap — which exists so a position is not counted
twice. For a row nothing counts, the assertion has no content.

**`in_watch` is included on evidence, not on principle.** Those rows are
shown to a reader as guidance, so a wrong entry price there is misleading
rather than merely untidy. They stay in scope because they pass, and if
they ever stop passing that is a finding about the guidance rather than a
reason to narrow the scope again.

### The alternative that was rejected

Keeping the full population and accepting known failures. **A gate expected
to fail is a gate nobody reads.** It would still cost 26 minutes, and the
next real `entry_sanity` regression would look like the usual noise. The
scope moves or the failures get fixed; leaving both is the one option that
degrades the check.

### Cost

The narrowing is also most of the runtime. 10.8M events took 235s of loads
and 1,199s of checks; `in_trade` alone took 171s and 722s. Scoping puts the
harness back near its historical ~11 minutes, on top of the memory fix that
made it runnable at all.

---

## 188. `json_safe` recurses, and both reversals reach the screener

**Status:** accepted, 2026-09-09.

Two findings, one root cause, and the second is only visible because of the
first.

### The bug

`db_io.json_safe` coerces one value into something `json.dumps` accepts. It
was written on 2026-08-26 for a `bar_rejects` payload whose `filed_on` was a
`date`, and it handled scalars: `None`, `str`, `bool`, `int`, `float`,
`NaT`, `datetime`, `date`, and the four numpy scalar types. Anything else
fell through to `return str(value)`.

A `dict` is anything else.

`append` routes every dict-valued field through `json_safe_payload`, which
walks the **top** level and calls `json_safe` on each value. So the column
itself was a valid JSONB object and every nested container inside it became
a Python repr:

```
"{'above_band': True, 'confirmed': False, 'band_gap': -24.049838}"
```

### Why nothing caught it for two weeks

Four layers each declined to complain:

- **`json_safe` cannot fail.** Its last resort stringifies anything, so a
  missing type branch is silent data loss rather than a traceback. This is
  the design flaw; the missing `dict` branch is only the instance of it.
- **JSONB accepts a string.** It is a legal JSON value, so the write
  succeeded and the column type was still `jsonb`.
- **`->>` on a JSON string returns NULL**, not an error. `v_screen_live`
  casts `(state_json -> 'bear_reversal') ->> 'confirmed'` to boolean and got
  NULL on every row.
- **The tests asserted presence, not type.** `state_json` did carry a
  `bear_reversal` key, and a repr string satisfies that.

The result reached the reader as *"no reversal fired today"*, which is
indistinguishable from a quiet market. A failure that renders as a plausible
absence has no reporter.

### Scope, measured

2,415 reports carry a `bear_reversal` block. **1,871 broken, 544 correct**,
with an exact boundary: 2026-08-25 and earlier are objects, 2026-08-26
onward are strings. The commits at that boundary (`bd8cbc5`, `f63a449`,
both touching the COPY write path) were the obvious suspects and both were
innocent — the same day's `json_safe` was the cause.

The sweep found more than the reversals:

| column | broken values |
|---|---:|
| `signal_reports.state_json` (`bands`, `bear_reversal`, `bull_reversal`) | 5,613 across 1,871 rows |
| `signal_reports.call_overlay_json` (`strikes`, and the `payoff_at_reach` inside each) | 1,042 |
| `runs.params` (`config` — the entire resolved config of 106 backtests) | 106 |
| `bar_rejects.payload` | 0 |

### Repaired, not accepted

`scripts/backfill_json_reprs.py` parses each repr with `ast.literal_eval`
and rewrites it. 6,761 values, 0 parse failures, ~5 seconds.

**Parsed rather than recomputed.** The reversal blocks are pure functions of
`(price, day_open, bands)` and all three are in the same row, so a recompute
was available. Parsing restores what the poller actually decided at the
time; a recompute would silently paper over any case where today's rule
disagrees with the rule that ran that morning. This is a serialisation bug
and the fix belongs at the serialisation layer.

**`literal_eval`, never `eval`.** Zero rows contain `nan` or `inf` (measured
before writing the script), which `literal_eval` would reject, and the
script counts a parse failure rather than skipping it.

### The second finding

With the data readable, ADR 144's bull reversal turned out to have been
computed on every poll tick since 2026-08-21 and displayed nowhere:
`v_screen_live` projected the bear block and not the bull one. EXPE closed
back inside its lower band on 2026-09-09 — the exact mirror of VOD and BE
the same day — and the page could not say so.

Four columns added, mirroring the bear four, appended rather than reordered
because `CREATE OR REPLACE VIEW` permits additions only at the end. A
separate lateral rather than a widened one: a wide bar can break both bands
and the poller stores the blocks side by side for that reason, so sharing a
lateral would drop the bull side whenever `state_json ? 'bear_reversal'`
missed.

`bull_close_below_lower` — the close-confirmed long-side type — is wired in
the badge and **dormant**: it is not in `SignalParams.enabled_signal_types`,
so that branch is correct code that does not fire yet. The live poller badge
does.

### What changes in the code, beyond the branch

**`aboveBand` is `beyondBand` in TypeScript.** `bull_reversal_state` reuses
`ReversalState` and documents `above_band` as "the band condition holds on
this signal's own side", which for a long is *below* the lower band. That
works in Python because the docstring travels with the dataclass. A bare
`aboveBand: boolean` in a React prop has no docstring at the call site, and
the rename is what stops the next reader writing `if (rev.aboveBand)` and
getting the long side backwards. The view names the side too:
`bull_rev_below_band`.

**`openGapAtr` keeps one sign convention and gains a `side` field.** It is
always `(price - open) / ATR`, so negative confirms a bear and positive
confirms a bull. Negating the bull's for display would put a number on the
page that does not match `state_json`, which is the column a reader checks
it against.

**One badge component, parameterised.** The bull half is rendered by the
same code as the bear half rather than a parallel component, so the two
cannot drift: same states, same classes, same wording, arrow flipped. The
tests mirror one for one for the same reason.

### The rule this leaves behind

**A coercion function whose fallback is `str()` needs a test per container
type, not per scalar type.** The scalars were all covered. The gap was a
shape nobody enumerated, and the fallback guaranteed it would never
announce itself. `test_json_safe.py` asserts on `jsonb_typeof` and on
readback rather than on key presence; 10 of its 11 tests fail against the
old function, verified by removing the branch and re-running.

---

## 189. Only a confirmed reversal gets a label

**Status:** accepted, 2026-09-09. **Amends ADR 117.**

ADR 117 chose option B: show every confluence and say how far each is from
confirming, rather than showing only the ones that confirmed. This reverses
the display half of that, on the user's call the evening the column first
became visible.

### Why the original reasoning was sound and still lost

The case for option B was real and is unchanged. MPC on 2026-08-18 fired
6.14 above its band and 0.39 ATR above its open — a reversal that had not
happened *yet*, as against one that was not going to — and the yes/no answer
alone cannot separate those. The number is the only thing that can.

What ADR 117 could not weigh is how it reads **in place**, because the
column had never rendered: the JSON bug (ADR 188) made every reversal field
NULL from 2026-08-26, so the badge was blank on every row until this
evening. The decision was made against a mock-up and reviewed against a
blank column.

In place, `0.42 ATR vs open` is a bare number sitting where a badge should
be, on the **majority** of rows — 20 near-miss cells against 9 confirmed on
the first page that rendered. A column whose common case is an unlabelled
float is not communicating a near miss; it is noise that the eye has to
skip to find the two labels that mean something.

### The decisive argument, and it is the user's

*"It wasn't showing up before the fix with the reversal JSON, so I'd rather
keep it out."* (2026-09-09, confirming after seeing it live.)

This is stronger than the reasoning above and worth stating plainly:
**nobody has ever had this label.** It was specified on 2026-08-18 and NULL
from 2026-08-26, so the readers of this tool have never once seen a
near-miss distance on the page. Removing it takes nothing away from anyone;
it declines to add something new. That reframes the decision from "is this
worth removing" — which would have needed evidence about a habit people had
formed — to "is this worth adding", which needs a positive case that the
first live look did not produce.

### What is not lost

**Only the promotion.** `open_gap_atr` is still written to
`state_json.{bear,bull}_reversal` on every tick, still projected by
`v_screen_live` as `rev_open_gap_atr` and `bull_rev_open_gap_atr`, and still
carried in the `ScreenRow` payload. Restoring the badge is a display change
against data that never stopped being collected — which is the property that
made this reversible enough to just do.

### What deliberately did not change

**The `beyondBand` guard stays.** It is what stops a long-side row reporting
a short-side measurement — DAL fired `confluence_low` on 2026-08-20 showing
`-1.99 ATR vs open`, which on a row above its band is a confirming reversal
and on that one is meaningless. That guard is about correctness, not about
how loud the badge is, and it survives untouched.

`test_states` now asserts the contract directly: of the four states that can
reach the cell — close-confirmed, live-confirmed, near miss, not applicable
— only the first two render. Asserted as a negative over all three
non-rendering states, because a per-side test would not notice a fourth
state being added later.

---

## 190. A probability label names its own direction

**Status:** accepted, 2026-09-09.

`p_touch_*` is side-adjusted at the source and the label said `+`.

### The defect

`research/peak_labels.py` builds `path.favorable` as `(high - entry)/entry`
for a long and `(entry - low)/entry` for a short, and the `peak` family
takes `max` over it. So `p_touch_3` is the probability of a **favourable**
excursion for the side the signal assigned — on a short, the probability of
a *fall*.

The label read `Reaches +3% in 5 days`.

Found by the user on VOD, 2026-09-09: `bear_close_above_upper`, side short,
`p_touch_3` 47.8%. They read it as the model expecting a 3% rise and asked
why a confirmed bear reversal — a short setup — carried a bullish forecast.
It did not. It was saying 48% chance of a 3% fall, which is what they
expected the signal to mean.

### Why this one matters more than a wording nit

**It is wrong in the worst available direction.** A reader acting on a short
signal, seeing a number that reads bullish, either abandons a good setup or
takes the opposite position. This is an advisory tool whose entire output is
probabilities attached to directions; a probability with the direction
inverted is worse than no probability.

**Three layers were already correct**, which is what let it survive:

- the tooltip: *"in the signal's own direction"* (`touchHelp`)
- the modal's group header: *"In the signal's direction"*
- `p_adverse_*`, which carries a comment explaining it avoids saying
  "falls" **because** the quantity is side-adjusted

So the convention was understood and documented at three points around the
label. The touch labels simply never got the same treatment, and the
accurate wording sat one hover away from a label contradicting it. **The
hover is the half nobody reads.**

### The fix

`modelFieldLabel(field, side)` names the real direction where the side is
known — `Falls 3% in 5 days` on a short, `Rises 3% in 5 days` on a long, and
the adverse rows flip the other way.

**"In favour" was rejected as the primary wording.** It is accurate and it
still makes the reader translate: a short-side reader has to remember that
favour means down before the number means anything, and not making that
translation is precisely the failure. Where the row knows its side, say the
direction and delete the step. It survives as the side-less fallback, which
is honest rather than a guess — **a missing direction is recoverable, a
wrong one is not.**

`side` reaches the graph page by joining `events` on the natural key rather
than by a `CASE` on `signal_type`: `events.side` is the authority and a
second derivation would violate invariant 2. Joined on the natural key
rather than `event_id` because that column does not survive the sync.

### What this does not change

The numbers. Nothing about the model, the labels it trains on, or the
calibration moved — `path.favorable` was side-correct the whole time. This
is a display fix, and the only thing that was ever wrong was the sentence
next to the number.

---

## 191. A surrogate reference is remapped at the sync boundary

**Status:** accepted, 2026-09-09.

`predictions.event_id` was copied verbatim into a store that mints
`events.id` from its own sequence.

### The defect

`events` syncs on a natural tuple `(config_hash, ticker, signal_date,
signal_type, entry_kind)`, so serving allocates its own ids and the two
stores hand out integers from one range independently. `predictions` syncs
on `("id",)` and carried `event_id` unchanged — a research id, interpreted
on serving.

Measured before the fix, on 20,200 serving predictions:

| | |
|---|---:|
| `event_id` matching no event | 7,403 |
| `event_id` matching the **wrong** event | **3,035** |

PRGO's 2026-08-05 prediction pointed at an SMTC event from 2020-07-13;
NRG's at PKX from 2018. **Those links resolve.** They join cleanly, return a
row, and describe a different security in a different year.

The same logical event carried id 75022087 on research and 72728015 on
serving — verified directly on AA, 2026-09-09.

### Why it was invisible

`v_screen_live` stopped joining on `event_id` in `d5e91a7c3b48` and matches
the natural key instead, so nothing on the site read the broken column. The
codebase already knew the hazard in the other direction —
`pull_live_records` nulls `signal_reports.event_id` with a comment saying
the stores mint ids independently, and `_drop_surrogate_id` exists because
this exact collision failed the 2026-09-01 nightly on `events_pkey`. The
push direction for `predictions` was the one place the rule was not
applied.

**A dangling id is findable with one outer join. An id that resolves to the
wrong row is invisible to every check that asks whether it joins**, which is
why the count that mattered was the one nobody had measured.

### The fix

`Remap` rewrites a surrogate into the target's id space at write time,
resolving the natural key against the target. `predictions.event_id` is its
first user. A key that resolves to nothing becomes NULL, matching what
`pull_live_records` already does — **an id from the other store is not a
worse answer than NULL, it is a confidently wrong one.**

Bounded by the keys present rather than by the table: serving holds
5,413,083 events for the live generation and the predictions being written
span 41 distinct dates.

**`predictions` still keys on `("id",)`.** Only the reference is remapped,
not the identity, which is what lets `outcomes` keep keying on
`prediction_id` — the constraint its own comment already warned about.
Verified after the repair: 5,986 of 5,986 outcomes still resolve.

### The collision the fix creates

Two writers reach serving and identify a prediction differently:
`jobs/predict.py` upserts on `event_id`, the sync on `id`. Before the remap
they never collided, because the ids came from different stores and never
matched — the same reason the links were wrong. Making `event_id` correct
makes the collision real, and `predictions_event_id` is UNIQUE.

`_clear_remap_collisions` resolves it in research's favour: research is the
authority for a row it has scored, and its id is the one the forward log can
reference. The pairs were checked first and carry identical probabilities,
so the second copy is all that is lost. A prediction the Pi wrote for an
event research has not scored yet is not a collision and is left alone.

A foreign key pointing at a deleted row raises rather than cascades. That is
the failure worth having: `outcomes` is the only clean out-of-sample
evidence the project has, and a sync that silently deletes it is worse than
one that stops.

### Repaired, not left to drift

`nightly` syncs incrementally, so historical rows would have kept their
wrong ids until someone ran a full sync — 2h48m to repair a column no query
reads. `scripts/repair_prediction_event_ids.py` did it in one pass: 498
duplicate keys collapsed, 10,438 ids rewritten, **0 dangling and 0 wrong**
afterwards, and `v_screen_live` unchanged at 163 rows.

### What this does not do

It does not make the natural key UNIQUE, and it should not. `predictions`
holds one row per `(natural key, entry_kind)` and `next_open` and `touch`
are genuinely different events for one signal — KO on 2026-08-24 carries
`p_touch_3` of 28.2% and 39.6% for exactly that reason. The uniqueness that
matters is on `event_id`, and it already existed.

---

## 192. Calibration interpolates, and the interval interpolates with it

**Status:** accepted, 2026-09-10. **Amends ADR 174.**

`core/calibration.py` argued against this in its own docstring and the
argument was half right.

### What forced it

Measured on serving 2026-09-09, 498 predictions for one session:

| quantity | distinct values |
|---|---:|
| `p_touch_3_raw` | **498** |
| `q50` | **498** |
| `p_touch_3` (published) | **9** |

The model discriminated every ticker. The published number collapsed to
nine values, and one pooled block put **142 tickers on exactly 0.4780**
across raw scores from 0.375 to 0.495.

Found by the user comparing two rows on the page and asking whether
inference had actually run per ticker. It had. **Inside that block the
model's ordering was not coarse, it was gone** — and `CLAUDE.md` already
says ranking is the durable output precisely because the level is not
(ADR 179: the base rate ranges 36.5-65.0% year to year, exceeding the
model's whole Brier skill of 0.079). The old design protected the level and
destroyed the thing it had already conceded was more trustworthy.

### The objection ADR 174 made, and why it does not survive

> Interpolating between bucket centres ... quietly breaks the one property
> that matters for display: the published point must lie inside its own
> published interval.

**Correct about interpolating the point alone**, which is what it assumed
and what any naive implementation does. It broke exactly as predicted:
`test_predict_pipeline` failed on the first run at raw 0.2726, publishing
0.3486 against a bucket ceiling of 0.3464.

`band()` interpolates `p_hat`, `ci_low` and `ci_high` **together**. Since
`ci_low <= p_hat <= ci_high` holds at every anchor, a convex combination of
two anchors preserves it — containment holds everywhere, not only at
anchors, and is asserted across 501 points of the range for two fixtures.
The property is kept rather than traded.

### Anchors are per block, not per bucket

PAVA merges violating neighbours and every bucket in a merged block reports
the block's rate. Anchoring per bucket would put two anchors at the same
height and interpolate a flat segment between them — **reproducing the
exact 142-ticker tie this exists to remove**. Anchors are one per block, at
the block's midpoint in predicted space; the half-open outer blocks borrow
the median finite block width rather than averaging an infinity.

### What is deliberately unchanged

**The edges clamp, they do not extrapolate.** Beyond the outermost anchor
the nearest block's values are used unchanged. Inventing a rate where the
calibration sample never went is the one thing this module exists to
refuse, and the tails hold 5 and 3 rows.

**`n_eff` takes the smaller bracketing block.** An interpolated point is
supported by neither block alone, so the weaker claim is the honest one.

**The level is still worth about a bucket half-width**, ~2.7pp at `n_eff`
near 1,300. Interpolation does not buy precision in the level and does not
claim to — the margin beside the number says so, and it widens where the
blocks are least sure. The extra decimal place the display now shows
(user, 2026-09-10) separates rows that genuinely differ; it does not assert
the third digit is meaningful, which is what the interval is for.

**It costs no skill**, and that is asserted rather than assumed:
`test_interpolation_did_not_cost_calibration` compares weighted Brier for
the interpolated map against the step map it replaces on the same fixture,
and requires the new one to be no worse while producing strictly more
distinct values.

### Consequence

Existing rows keep their stepwise values until re-scored. `predict` writes
the new map on its next run; nothing needs a refit, because the reliability
tables are unchanged — only how they are read.

---

## 193. The training window expands; the refit finally learns something

**Status:** accepted, 2026-09-10. **Amends ADR 179**, which withdrew the
rolling window. The withdrawal was right about the window it tested and
wrong about the idea underneath it.

### What was actually broken

`split_key` is assigned at event creation and never moves (invariant 5), so
the fixed bounds meant **the weekly refit trained on identical rows every
week** and differed only by seed:

| split | events | range |
|---|---:|---|
| train | 1,815,728 | 2010-01-05 -> **2021-12-31** |
| validate | 374,869 | 2022-01-03 -> 2023-12-29 |
| holdout | 516,615 | 2024-01-02 -> 2026-09-09 |

516,615 events since 2024 never entered training. ADR 184 split refit from
score and was right to; nobody noticed the refit half had become a no-op in
information terms. Found because a user asked whether a model can be
trained once and never given new information.

### Why ADR 179's refutation did not settle it

`roll7` changed two things at once:

    fixed   train 2010-2021 -> 12 years, validate 2022-2023
    roll7   train 2019-2025 ->  7 years, validate 2026

It moved the window forward **and cut it by 42%**, then scored a different
period. The `peak`/`trough` damage was read as recency. A shorter fit is
the other explanation, and it had already produced one false result in this
same test when a five-year window fell through to `DEFAULT_STEPS`.

**And no arm held the validation period constant**, so "2026 is an easier
year" and "the model improved" were indistinguishable in every comparison
made.

### The measurement

Four arms, `fixed_v26` being the control that never existed before: today's
exact training window, scored on 2026. `expand` keeps the 2010 start and
moves only the end.

| arm | train | validate | heads | mean \|err\| | steps |
|---|---|---|---:|---:|---|
| `fixed` | 2010-2021 | 2022-23 | 25/30 | 0.0300 | [578, 702, 694] |
| `fixed_v26` | 2010-2021 | **2026** | **14/30** | 0.0518 | [578, 702, 694] |
| `expand` | 2010-**2025** | **2026** | **25/30** | **0.0338** | [1042, 863, 880] |
| `expand_purge` | same, 10d embargo | 2026 | 24/30 | 0.0358 | |

**Drift is real and large.** `fixed` and `fixed_v26` are the same fit --
identical step counts -- differing only in what they score. 25/30 on
2022-23, **14/30 on 2026**. ADR 179's premise was right.

**Expanding recovers most of it.** Same 11,690 validation rows, only the
training window differs: 14/30 -> 25/30, mean error down 35%. Step counts
*rose* to [1042, 863, 880], so selection happened on more data rather than
falling through to the default -- the failure that voided the five-year run.

**The boundary does not leak.** `expand_purge` costs one head and 0.002
error. Without that arm the headline number would be unsafe, because a
10-day label window crosses a 2025-12-31 / 2026-01-01 boundary.

### The caveat the aggregate hides, stated because last time it did not get stated

| family | ships as | `fixed` (22-23) | `fixed_v26` (26) | `expand` (26) |
|---|---|---:|---:|---:|
| **peak** | `p_touch_2/3/5/10` | 10/10 | 4/10 | **6/10** |
| **trough** | `p_adverse_3/5` | 9/10 | 4/10 | **9/10** |
| terminal | nothing | 6/10 | 6/10 | **10/10** |

Expanding improves **all three** families on identical data -- no inversion,
which is precisely what killed `roll7`. But `expand` reaching 25/30 is not
the same 25/30 as `fixed`: `fixed` got there with `peak` at 10/10, `expand`
with `peak` at 6/10, and `peak` backs every shipped `p_touch_*`.

**Peak remains the weakest family and does not return to 10/10.** Whether
that residual is 2026 being genuinely harder or the model still lagging,
this test cannot separate, and no arm here is capable of separating it.

### Decision

Adopt the expanding window for the weekly refit: keep the start, move the
end to `today - 6mo`, validate `today - 6mo` to `today - 5d`, forward log
untouched.

**Implemented as a training-time filter on `signal_date`, never a rewrite
of `split_key`.** That keeps invariant 5 and does **not** move
`config_hash` -- the population a statistic is computed over is unchanged;
only which rows the fit reads. Editing `SplitParams.train_end` would move
the hash and is the wrong lever.

The 10-day embargo is applied, on evidence it costs almost nothing and on
principle that the boundary moves every week.

### What this does not fix

**The ~5pp calibration bias**, though it moves the number that causes it.
The isotonic anchor measured per arm: **0.5482** on 2022-23 against
**0.6330** on 2026 -- an 8.5-point shift in the base rate the tables are
fitted to. Recalibrating on a recent period is now the obvious next
candidate and remains untested. Recalibrating on the *forward log* stays
forbidden.

---

## 194. `bull_close_below_lower` is enabled, and the hash moves with it

**Status:** accepted, 2026-09-10. Completes ADR 144. Moves `config_hash`
from `0523841076f47293` to **`f183b0f5209a4677`**.

### What was dormant, and what it cost

ADR 144 defined the long-side mirror of the close-confirmed reversal and
deliberately left it out of `SignalParams.enabled_signal_types`, so it
could be reviewed and tested while a backtest ran under the existing hash.
It had an indicator column (`core/indicators.py`), an enum member
(`core/types.py`), a signal rule (`core/signals.py`), a frontend label, and
a badge branch. Everything except the one tuple that makes it fire.

**The cost was asymmetric and nobody had noticed.** The bear side has two
badges: a live one from the poller, and a close-confirmed one the next
morning. A bear reversal that develops *after* its signal fires is caught
by the second. The bull side had only the live badge, which freezes at fire
time (`poll.py::_already_fired` writes one report per ticker per day), so a
bull reversal developing later was caught by nothing at all.

EXPE, 2026-09-09, is the worked example: it fired 09:46 at 265.12 against a
266.95 open, below its lower band but still below its open -- a near miss.
It closed above the open. Nothing re-evaluated it, no close-confirmed type
existed to catch it the next morning, and the page showed nothing.

The user accepted the frozen live badge on the reasoning that `live` and
`reversal` are two different claims. That reasoning is sound **and depends
on both badges existing**, which is what made the dormancy a defect rather
than a deferral.

### Measured before committing to a rebuild

`bull_close_below_lower` fires **41,997** times on the daily corpus against
`bear_close_above_upper`'s 52,803, and **311** times since 2026-07-01 --
EXPE among them on 2026-09-09. A real signal at comparable frequency, not a
rarity worth a two-hour rebuild only for symmetry.

`enabled_types` resolves 8 members and the hash lands on
`f183b0f5209a4677`, both confirmed against a constructed config before any
file changed.

### The guards fired, and one design decision paid off

Twelve tests failed. Eleven were the `config_hash` pins, and `conftest.py`
had been built for exactly this:

> The pin now lives here, so a deliberate config change is one edit and an
> accidental one still fails every guard.

One line. The two that needed judgement:

- **`TestItIsDefinedButDisabled` asserted the opposite of what is now
  true.** Inverted to `TestItIsEnabled`, keeping the "disabling still
  suppresses it" half -- dormancy must stay reachable from a config
  (DESIGN 3.10), and ADR 108's population stays reconstructible only if
  that path works. It now asserts the hash **moved**, rather than that some
  value is stable.
- **`DORMANT_BY_DESIGN` became empty**, which would have made
  `test_a_dormant_type_cannot_fire` pass on an empty loop. A test that
  asserts nothing while reading as coverage is worse than a deleted one, so
  emptiness is asserted explicitly and the loop reactivates the moment any
  type is made dormant again.

### The rebuild step that was missing from the runbook

**`universe` is keyed on `config_hash`.** A new generation starts with zero
eligibility rows, so the first rebuild attempt dispatched 1,463 tickers,
wrote **zero events**, and recorded `status = 'ok'` with exit 0 -- the
harness declining, correctly, to validate an empty generation. The only
signal was `tickers=0/1463` in output nobody reads when the exit code is
green.

It is easy to miss twice, because `universe` is not empty: it holds the
previous generation's 78,204 rows and simply nothing under the new hash.
`cscan universe --quarter` must run for all 66 quarters first, ~20 minutes,
and there is no all-quarters flag. The nine-step runbook in
`OPERATIONS.md` now carries it.

### Ordering, which is not negotiable

The Pi resolves config from its own checkout, so a Pi pulled before the new
generation reaches serving writes rows `v_screen_live` cannot see -- a
blank page with every job reporting success. `cscan sync` ships the data,
**then** `cscan db sync-config` flips serving, then the web service
restarts to drop its per-connection hash (ADR 115), and the Pi is pulled
last. Running `db sync-config` early blanked the site for four minutes on
this date; see `OPERATIONS.md`.

---

## 195. A prediction is written once

**Status:** accepted 2026-09-19, by the owner, choosing option A from the
open item "The forward log is in-sample for calibration".

### Context

`run_predict` upserted every column but `id` on `event_id`, and `nightly`
rescored a 45-day lookback with the current artifact. ADR 193 ends the
validate window, which fits the isotonic tables, at `today - 5d`. Together
they rewrote forward-log predictions with a model calibrated on those same
events: 2,078 of 2,143 resolved live-generation rows on `wivie` had been
written more than 7 days after their signal. ADR 174 calls the forward log
the one measurement nothing can contaminate, and CLAUDE.md forbids
recalibrating on it.

### Decision

`predictions` is insert-only on `event_id`: `db_io.insert_new`,
`ON CONFLICT DO NOTHING`. The first score a signal receives is its record.
`PredictReport.rows_kept` counts rows left as written, so a quiet night
reports "0 new, N kept" instead of a warning.

### Consequences

- **A row keeps the model that first scored it**, including after a weekly
  refit. The page shows that number until the row leaves the lookback.
- **`created_at` means what it says again.** It was restamped on every
  rewrite. A clean forward-log query filters on `created_at` falling before
  the signal's window closed.
- **Rows written before this ADR stay contaminated.** For `f183b0f5209a4677`
  the clean log starts at the first `nightly` running this code on `wivie`.
  Nothing is backfilled or rewritten to fix them, for the same reason.
- `cscan predict --clear` is still the deliberate way to rescore, and it
  still refuses once `outcomes` references a row.
- ADR 193's validate window is unchanged. It may overlap the forward log's
  dates; with no rewrite, the overlap no longer reaches a recorded
  prediction.

---

## 196. Serving mints prediction ids above a floor; research adopts below it

**Status:** accepted 2026-09-20. Follows ADR 195 and repairs ADR 191's
assumption. No `config_hash` move.

### Context

ADR 191 keys the `predictions` sync on `id`, which is correct only while
serving receives ids rather than minting them. ADR 158 put the poller on the
Pi, and `cscan predict --serving` has minted from serving's own sequence ever
since -- out of the same numeric range research uses.

Measured across both stores on 2026-09-19:

| | value |
|---|---:|
| rows sharing an id, same signal | 35,292 |
| rows sharing an id, **different signal** | **3** |
| serving-only predictions research never held | **100** |

`cscan sync` failed every night from 2026-09-17 with
`duplicate key value violates unique constraint "predictions_event_id"`, so
serving received no research data for four days while the site kept serving
the Pi's own writes and looked healthy.

### Decision

A floor splits the id space. Serving mints at or above
`ServingParams.serving_id_floor`; research stays below it. `ServingParams`
is not part of `Config`, so the hash does not move -- the same reasoning it
already carries for `history_years`.

`_reset_sequences` enforces the split per store, at the start of a sync as
well as the end, so a reflashed or restored serving store cannot mint a
whole poller session below the floor. `pull_live_records` adopts serving-born
rows with `insert_new` (ADR 195), remapping `event_id` backwards through the
events natural key and nulling it rather than colliding. The pull runs before
`predict`, so research keeps what the reader saw.

### What the rollout taught, recorded because the spec had it wrong

**"Serving-born" is two classes, not one.** The repair first moved only rows
research had never seen, and then failed its own postcondition with the same
three ids. `_clear_remap_collisions` protects any serving row whose id is in
the incoming set, so the Pi's ECHO row at 174759 was shielded by research's
MPC row at the same id and collided when research's own ECHO row claimed its
`event_id`. Rows whose id research reuses for a different signal must move
too.

**A duplicated prediction is not a duplicate number.** All 18 cross-store
pairs disagreed, by up to 12.3 points on `p_touch_3`, because a weekly refit
had rewritten research's copy. `_clear_remap_collisions` claimed otherwise
and now says so correctly. The owner chose the newer fit; the pairs cannot
recur once adoption precedes scoring.

---

## 197. Inbound adoption resolves on the debounce slot, not the label

**Status:** accepted 2026-09-20. Follows ADR 196, which built adoption and
keyed it on the wrong thing. No `config_hash` move.

### Context

The 2026-09-20 nightly adopted 100 of the Pi's predictions and left every
one with a NULL `event_id`. `_pull_predictions` remapped `event_id` through
predictions' natural key, `(config_hash, ticker, as_of, signal_type,
entry_kind)`, against research's `events` on `(config_hash, ticker,
signal_date, signal_type, entry_kind)` — the same key ADR 191 built for the
outbound sync, reused inbound on the assumption that a signal's label is
part of its identity on both sides.

Measured on serving, poller-written events since 2026-09-08:

| measurement (2026-09-20) | value |
|---|---:|
| poller-written events on serving since 2026-09-08 | 338 |
| of those, exact natural-key match in research | **0** |
| of those, research has any event for that ticker+date | 114 |
| adopted rows in research carrying a NULL `event_id` | 100 of 100 |

**Provenance.** Measured 2026-09-20, read-only, against `wivie`'s research
store and the Pi's serving store — not reproduced by this ADR's own script
(`scripts/verify_slot_adoption.py`), which proves the *mechanism* on `zz_`
scratch data, never these specific counts, and never connects to either
live store. Reproduce each number this way:

- **338, by `signal_type`** (`stoch_oversold` 171, `stoch_overbought` 75,
  `confluence_low` 41, `bb_lower_touch` 29, `confluence_high` 12,
  `bb_upper_touch` 10): SERVING, `SELECT config_hash, ticker, signal_date,
  signal_type, entry_kind FROM events WHERE run_id LIKE 'poll%' AND
  signal_date >= '2026-09-08'`.
- **0 exact / 114 ticker-date**: those 338 rows left-joined in pandas
  against RESEARCH `events` over the same date bound — exact match on
  `(config_hash, ticker, signal_date, signal_type, entry_kind)`,
  ticker-date match on `(config_hash, ticker, signal_date)`.
- **100 of 100 NULL**: RESEARCH, `SELECT count(*), count(event_id) FROM
  predictions WHERE id >= 1000000000` after the 2026-09-20 13:15 `nightly`;
  corroborated by that run's own log line, "100 adopted predictions could
  not be matched to a research event (event_id left NULL)".
- **The worked example, USB 2026-09-18**: serving held `bb_lower_touch` /
  `touch` under a `poll_` `run_id`; research held only
  `bull_close_below_lower`, across all four `entry_kind`s.

**Why the labels cannot be made to agree.** DESIGN §4.7 and
`core/signals.py::debounce_key` define the slot as `(ticker, signal_date,
bound)` — one event per ticker, per side, per day — and the label attached
to it is whichever hit filled it first. The two detectors cannot fill it
the same way: `breach_live`, the Pi's intraday path, has no session close
to confirm against, so it emits `bb_lower_touch` on a live read; the
end-of-day pass sees the close still inside the band and writes
`bull_close_below_lower` for the same bar (ADR 194, enabled 2026-09-10,
which is why this surfaced only now). There is no fix that makes
`breach_live` emit the close-confirmed label, because the information the
close-confirmed label depends on — the session close — does not exist yet
when the live path fires. The two labels are both correct descriptions of
what each path could see at the moment it wrote, and will keep disagreeing
for as long as one path runs intraday and the other runs end of day.

### Decision

Adopt on the debounce slot, not on the label. `_apply_slot_remap`
(`jobs/sync.py`) resolves `(config_hash, ticker, signal_date, side,
entry_kind)` — `debounce_key` plus the fill convention — where `side` is
derived from `signal_type` through `core/cells.py`'s `LONG_SIGNALS` /
`SHORT_SIGNALS`, the existing single source `side_for_signal_type` already
reads. `side` is stable across the label disagreement: `bb_lower_touch`
and `bull_close_below_lower` are both `LONG_SIGNALS`, so the slot resolves
where the natural key cannot.

Nothing is relabelled. The adopted row keeps the live `signal_type` the
reader saw; the research event it links to keeps its own end-of-day label.
The disagreement becomes joinable data rather than a silent mismatch.
~~Outbound sync is untouched~~ — withdrawn the same day; see "Amended
2026-09-20: outbound resolves through the research event" below.

### What review found: the slot is coarser than the key it replaced

A natural key of five columns including `signal_type` cannot collide within
one ticker-day-side; a slot key of four columns without it can, on both
sides of the join. Two consequences, neither present in the design as
first written:

- **Two research events can share one slot.** Measured: 15 of 182,921
  events since 2026-08-01 hold a second event in the same slot under a
  different `signal_type`, all prior-generation, long side, `touch`.
  Provenance, same read-only pass as above, against RESEARCH: `SELECT
  config_hash, ticker, signal_date, side, entry_kind, count(*) FROM events
  WHERE signal_date >= '2026-08-01' GROUP BY 1,2,3,4,5 HAVING count(*) > 1`
  (15 rows, all config `0523841076f47293`, long side, `touch`), against
  `SELECT count(*) FROM events WHERE signal_date >= '2026-08-01'`
  (182,921). A slot resolving to more than one event adopts with
  `event_id = NULL` —
  picking one would be a guess, and ADR 191 already established that a
  confidently wrong link is worse than an absent one.
- **Two incoming predictions can resolve to the same research event.**
  `predictions.event_id` is unique per *serving* event, not per slot, so
  the Pi can legitimately hold two predictions — one per serving event —
  that both resolve to the one research event research recorded for that
  slot. `predictions.event_id` is also unique on research, so writing both
  unguarded would raise on the same pair every night. `_null_duplicate_
  slot_targets` nulls both rather than picking one, run after the
  existing collision check (`_null_inbound_remap_collisions`) so an
  already-adopted owner from a prior night is not nulled alongside a new
  sibling.

Because of this, an unlinked row now has **four** distinct reasons, not
the two ("no slot" / "ambiguous slot") the design first named: no research
event for the slot, more than one research event for the slot, a
collision with a row already adopted on the target, and a collision
between two incoming rows resolving to the same event within one pull.
`pull_live_records` reports all four separately rather than one combined
"unmapped" count, because "100 adopted, 100 unmapped" said nothing about
which of these happened.

### Amended 2026-09-20: outbound resolves through the research event

The whole-branch review found that "outbound sync is untouched" took
probabilities off the live site. An adopted row A keeps the Pi's label
(`bb_lower_touch`) and links to research event E
(`bull_close_below_lower`). `predict` then skips E (ADR 195), so research
writes no row of its own for it. Outbound, `_apply_remap` re-resolved A
through A's OWN natural key, live label included, and found P, the Pi's
provisional poller event on serving, not E', serving's copy of E. The
serving sweep then deleted P, and E' rendered with no probability. With 0
of 338 poller events matching research's label, that is the normal case.

**Decision.** Outbound, a prediction resolves through the natural key of
the research event its `event_id` names. The predictions `SyncTable`
left-joins research `events` on `e.id = p.event_id` and carries that
event's `(config_hash, ticker, signal_date, signal_type, entry_kind)` under
`src_event_*` helper names; `_PREDICTIONS_OUTBOUND_REMAP` maps them onto
serving's `events`, and `SyncTable.helper_columns` drops them before the
write. A NULL research `event_id` resolves to NULL. For a research-written
row the event's key equals the row's own key, so its result is unchanged.
Pinned by `test_adoption_composition.py`, which crosses pull, predict,
outbound sync and sweep, and on real Postgres by
`scripts/verify_slot_adoption.py` step 5.

**The legacy 100 are the only casualties, and the backfill will not save
most of them.** On 2026-09-20 `predict` ran after the pull while those 100
rows still carried NULL links, so wherever a slot resolves research already
owns E through its own row R. `scripts/backfill_prediction_event_ids.py`
leaves such a row NULL and reports it as `collision`, and it is expected to
link few of the 100. Those forward-log entries keep research's number, not
the one the reader saw live, and nothing recovers it: ADR 195 forbids
rewriting R. The true split is known only from the backfill's dry run.
From the first nightly after this branch merges, NEW signals are adopted
before `predict` runs, so research keeps the Pi's number.

**Run order for the backfill.** After a nightly has finished and before the
Pi's 06:45 PT session starts. The backfill reads research rows with
`event_id IS NULL`; the pull reads every serving row at or above the floor,
adopted or not. Run in the other window, an old NULL row and a new serving
row resolving to one event can be linked by one and nulled by the other.

### Verification

Unit, against fakes: `test_slot_remap.py`, every rule above. Against real
Postgres, on `zz_` scratch tables: `scripts/verify_slot_adoption.py` — see
that script's own docstring for what it proves and why `_apply_slot_remap`
needed a keyword-only `table` parameter to be reachable from it.

---

## 198. The S&P membership-changes scraper is retired; the frozen union stands

**Status:** accepted 2026-09-21, recording the owner's decision of
2026-09-04. **Amends ADR 035 and ADR 055** in how the union was produced,
not in what it contains. The code removal is not yet done.

### Context

`capitalscan/jobs/fetch/wikipedia.py::fetch_membership_changes` scraped the
"Selected changes to the list" table from the S&P 500 article. Wikipedia
deleted that section, so `tables[1]` is now a sector navigation box and the
function returns 11 rows of it. Its only caller is
`ingest.run_membership` (`cscan membership --backfill`), which raises a
clear error rather than writing anything. **Nightly is unaffected**:
`run_tickers_refresh` uses only `fetch_current_constituents` and the SEC
CIK lookup.

The scraper had one job, and it finished. ADR 055 has `run_membership`
build `data/universe_union.csv` once, review it by hand, and freeze it.
That file was last changed on 2026-08-01 and holds **759 rows, 248 of them
with a removal date, and 0 still flagged for review**. `run_membership`
already refuses to regenerate a reviewed file without `--force`, because a
regeneration would reset every review flag.

The premise has also moved on. CLAUDE.md records that the universe is
*seeded* from S&P 500 membership, not restricted to it: QQQ was added by
hand and participates fully, and expansion to other US listings and more
ETFs is planned. A scraper for one index's membership changes no longer
describes how the universe grows.

### Decision

Retire `fetch_membership_changes`, `run_membership`, and the
`cscan membership` command.

`data/universe_union.csv` becomes the **permanent record** of the
2010–2026 S&P 500 union. It has no regeneration path. A correction is a
hand edit, reviewed as a diff, which is the property ADR 055 wanted from
the file in the first place.

From here the universe grows in two ways, neither of them this scraper:

- **`run_tickers_refresh`** adds current constituents and keeps every name
  it has ever seen. A name removed from the index stays in `tickers` with
  `is_active = false` (the historical union CLAUDE.md describes: 1,561
  rows, 1,463 active, measured 2026-09-21).
- **By hand**, for anything outside the index, following QQQ.

### What this does not change, stated because it is easy to confuse

ADR 035's survivorship guarantee holds for every name in the frozen CSV and
every constituent the refresh has seen since. It **never** extended to
names that left the index before the scrape could capture them, and this
ADR does not make that worse. That gap is a separate, already-recorded data
wall: Lehman, Bear Stearns, Washington Mutual and the other 2008 failures
are absent, only 18 of 1,561 `tickers` rows carry a `delisted_on`, and
symbol reuse (`WM` was Washington Mutual, now Waste Management) is a live
hazard. Closing that needs a survivorship-free data source, not a scraper.
→ BACKLOG, "Data walls that block the history work".

### Consequences

- The code is dead but present until removed. Until then `cscan membership`
  keeps raising its existing clear error, so nothing can use it by accident.
- Removal touches `wikipedia.py`, `ingest.py`, the `membership` CLI
  command and their tests. `fetch_current_constituents` stays: the nightly
  refresh depends on it.

---

## 199. The reliability table is not split by market regime

Status: Decided 2026-09-22

Decision. ADR 174's reliability table stays **pooled**. It is not fitted
separately above and below the index's 200-day SMA, and no other regime
partition of the calibration sample is adopted without evidence that clears
the bar this one failed.

Context. `BACKLOG.md` item 3c observed that coverage error separates by a
factor of three within 2022 once the year is held fixed: mean absolute
error 0.0778 with SPX above its 200-day SMA against 0.0236 below it. The
model fails during the *transition*, not during the bear market. Item 3c
proposed sidestepping the model entirely with a per-regime calibration
layer, on the reasoning that a table is cheap and the model is not.

Measurement. One model fit, two calibration schemes, `capitalscan_hist`
(`scripts/hist/regime-calibration-2026-09-22/`). Raw probabilities are held
fixed, so any difference is the calibration layer and cannot be a different
model. Trained 2010-01-01..2021-12-31; both evaluation windows are unseen
by that fit, so both directions are legitimate and both were run:

    W1  2022-01-01 .. 2023-12-31   12,408 events, 7,698 above / 4,710 below
    W2  2024-01-01 .. 2026-09-03   26,897 events, 25,326 above / 1,571 below

All metrics Kish-weighted over `cluster_id`.

| calibrate -> evaluate | arm | mean \|bias\| | ECE | Brier |
|---|---|---:|---:|---:|
| W1 -> W2 | POOLED | 0.0150 | 0.0198 | 0.1892 |
| W1 -> W2 | SPLIT | 0.0185 | 0.0218 | 0.1896 |
| W2 -> W1 | POOLED | 0.0157 | 0.0245 | 0.1864 |
| W2 -> W1 | SPLIT | 0.0237 | 0.0292 | 0.1869 |

**The split is worse in both directions**, on every aggregate, and wins
only 10 of 36 field x cell x direction combinations. Brier is flat to four
places, so it is not trading calibration for resolution -- it is adding
noise.

Rationale. The cause is sample, and it is `core/calibration.py`'s own
argument turned on this proposal. Equal-mass buckets with Kish weights need
rows; splitting halves them, and the thinner side is very thin. The
sharpest case: the below-the-line table fitted on W2 carries `n_eff` 1,090
against the pooled 18,353, and applying it to W1's below-the-line rows
moves bias from 0.0143 to 0.0431, a threefold degradation caused by nothing
but the split. The one apparent gain -- above-the-line fitted on W2, bias
0.0165 -> 0.0154 -- reverses in the other direction (0.0140 -> 0.0179), so
it is noise rather than an effect.

Scope, stated because the numbers invite a wider reading than they earn.
Reliability tables cover the six binary published fields only
(`p_touch_*`, `p_adverse_*`), and those already pass coverage 10/10 by
family. Item 3c's four failing heads are `terminal` heads backing
`q05..q95`, which no reliability table touches. **This refutes the fix item
3c proposed. It does not explain the transition**, and the transition
remains open.

Consequences.

- Item 3c's calibration-layer proposal is closed. A regime-aware *quantile*
  adjustment for the `terminal` fan is untested and is a different thing;
  if it is ever attempted it needs its own falsifier, and ADR 172 already
  says that fan is negative out of sample.
- The general form of the finding binds beyond regime: **any partition of
  the calibration sample must show its gain net of the `n_eff` it costs.**
  Splitting by sector, by drawdown bucket or by signal type meets the same
  objection and needs the same two-direction test to answer it.
- `CLAUDE.md`'s standing note holds unchanged -- the shipped probabilities
  run about 5 points low, ranking is the durable output, the level is not,
  and recalibrating on the forward log stays forbidden.

Cost of being wrong. Low and reversible. The tables are refitted on every
`weekly`, so adopting a split later costs one refit and no migration. The
cost of having adopted it now would have been a published number that is
noisier in exactly the regime a reader cares about most.

---

## 200. Labels cover what path capture priced, and that is not a model change

Status: Decided 2026-09-23. Amends ADR 183's rationale; its decision stands.

Decision. `peak_labels` writes labels for `(in_trade OR in_watch)`, the same
population `path_backfill` prices, instead of `in_trade` alone. The training
frame keeps `features.TRADE_ONLY`. ADR 178's cosmetic rows stay out of both.

Context, and how it surfaced. `cscan outcomes` reported **0 resolved
predictions on four consecutive nights** (2026-09-20 to 2026-09-23) with
`already scored` frozen at 8,293 and `windows still open` climbing ~400 a
night, while every step of `nightly` reported `ok`. Nothing had broken. The
forward log resolves a prediction only when its event carries
`peak_ret_5d` and `fwd_ret_5d`; `predict` scores both universes, and only
one of them could ever be labelled.

Measured that evening on the live generation, of 29,354 unresolved
predictions:

| in_trade | in_watch | entry price | pending | has `path` |
|---|---|---|---:|---:|
| f | **t** | t | 2,767 | **2,767 (100%)** |
| f | f | t | 21,251 | 3,741 |
| t | f | f | 2,557 | 60 |
| f | f | f | 1,716 | 0 |
| t | f | t | 848 | 848 |

The first row is the whole defect: every input present -- a complete path,
an entry price, a written prediction -- and no label, because one query
said `in_trade` where the query feeding it said `(in_trade OR in_watch)`.

**Why this is not the change ADR 183 declined.** That entry considered
removing the `in_trade` filter here and rejected it: "Removing the
`in_trade` filter from `peak_labels` and rebuilding would produce them, and
that is a **model change** -- it moves the training population and needs
measuring." That reasoning was sound when written and is now superseded by
ADR 183's own remedy. The same entry introduced the split that makes the
frame carry its own filter: `build_serving_frame(include_watch=True)`
widens serving to `TRADE_OR_WATCH` while **the training frame keeps
`TRADE_ONLY`**, asserted by tests in `test_model_features.py` and
`test_nightly_chain.py`. The training population is pinned by the frame,
not by which rows happen to hold labels. Verified before this change:
`training_sql` and `windowed_training_sql` (ADR 193's second entry point)
both interpolate `TRADE_ONLY`, and no other consumer reads
`peak_ret_*`/`trough_ret_*` outside a frame that carries it -- `features`,
`predict` and `promotion` all do; no serving view touches those columns.

So widening writes labels onto rows the training query does not select. The
population the model fits is unchanged, and `config_hash` does not move.

**What still binds.** The boundary that protects the frame is *cosmetic*
exclusion, not the `in_trade` narrowing. ADR 178's rows are in neither
universe, have no `path` to aggregate, and fail the new predicate anyway --
which is the same guard `test_outcomes.py` already asserts on
`path_backfill` after 3,609,960 cosmetic rows took `path_capture` from 97 s
to over an hour on 2026-09-08. Generation scoping is also untouched: the
label query stays on one `config_hash` (user's decision, 2026-08-09), so
the 3,741 path-carrying rows in the superseded generation stay unlabelled
deliberately.

Consequences.

- The forward log resumes. 2,767 predictions become resolvable immediately
  and future `in_watch` predictions resolve on the same schedule as
  `in_trade` ones.
- `peak_labels` widens from 495,730 to 828,627 events on the live
  generation, a 67% larger UPDATE. It ran 3.0 min at the old scope; the
  first run also backfills the history in one pass.
- **BACKLOG item 7's estimate was wrong and is corrected there.** "Roughly
  2026-12 at ~15k events a month" assumed the whole prediction stream
  accumulated. Only the labelled population ever resolved, so the true rate
  was 8,293 rows total and latterly zero.
- The general lesson, which is the reusable part: **two queries in separate
  modules that must describe the same population, with nothing connecting
  them, fail silently.** A job asked for a narrower population and
  delivering it exactly is not failing, so no error appears anywhere.
  `test_label_scope_matches_path.py` ties the two together and names which
  side moved when they diverge.

Cost of being wrong. Recoverable. Labels are recomputed from `path` on
every run and are idempotent, so narrowing the predicate again restores the
previous state on the next nightly; no row is destroyed. The exposure is
that a later change could route `in_watch` labels into training without
noticing -- which is what the `TRADE_ONLY` tests exist to catch, and why
this ADR names them rather than leaving the dependency implicit.

## 201. Incremental sync reads a write watermark as well as a date watermark

Status: Decided 2026-09-25. Closes the BACKLOG item "`sync --incremental`
cannot see backwards".

Decision. `events` gains `modified_at`, stamped by a `BEFORE INSERT OR
UPDATE` trigger whenever a row really changes. `cscan sync --incremental`
ships the events at or after the target's `max(signal_date)` minus
`SYNC_OVERLAP_DAYS`, as before, **plus** any older event whose
`modified_at` is at or after the previous successful sync's start minus
`SYNC_MODIFIED_OVERLAP` (one day). Migration `e6b3d9a1f472`.

Context. The date watermark sees forward only. On 2026-09-08 a cosmetic
backtest rewrote history and an incremental sync reported "synced 118,340
rows" while serving sat at 699,402 events against research's 10,823,948.
The workaround was "run a full sync after any historical rewrite", and it
was not being followed for the writer nobody thought of: `peak_labels`
labels an event about fourteen calendar days after its signal, past the
seven-day overlap. Measured 2026-09-25, August signals on the live
generation: **6,327 `peak_ret_10d` labels on research, 4,025 on serving.**

Why a trigger rather than any of the three options the backlog listed.

- **Each writer recording what it touched** (option 2) needs all seven
  writers to cooperate: two `copy_upsert` paths, three `UPDATE`s in
  `db_io`, `finalize_cofire`, `peak_labels`, `path_backfill`. The bug is a
  writer nobody listed, so a design that depends on the list repeats it.
- **A row-count divergence warning** (option 3) cannot see a value rewrite.
  `finalize_cofire` and `peak_labels` change no counts.
- **A `computed_at` watermark** (option 1) is this decision. `events` had no
  such column, and a column the application sets is option 2 again. A
  trigger sets it for every writer, including ones not yet written.

**Stamped on a real change only.** The trigger compares `NEW` to `OLD` with
`modified_at` and `run_id` carried over. Every backtest re-touches its rows
and rewrites `run_id` (Ruling C4). Stamping those would re-ship the whole
generation after each `weekly` for nothing. Test 3 (determinism) is what
makes an unchanged re-run stamp nothing.

**`UNION ALL` of two disjoint arms, not an `OR`.** Measured on the
workstation copy: the `OR` form planned as a sequential scan of the 20 GB
table. Each arm alone uses its own index, `events_ticker_date` and the new
partial `events_modified_at (config_hash, modified_at) WHERE modified_at IS
NOT NULL`. The arms must be disjoint because a key twice in one `COPY`
chunk fails the upsert.

**The line comes from the source.** The target's rows say how far forward
it has got. Only research's `runs` knows when the last `ok` sync started.
No prior sync, or an unreadable `runs`, turns the `events` pass full rather
than guessing.

Consequences.

- Rows rewritten **before** this migration carry `modified_at = NULL` and
  are invisible to the new arm. **One full `cscan sync` after deploying**
  heals them, including the August label gap. From then on, a historical
  rewrite reaches serving on the next nightly with no manual step.
- The trigger costs one row comparison per written row. A real rewrite of
  the whole generation (a config change) makes the next incremental sync
  ship all of it, which is correct and is what the manual full sync did.
- The trigger also runs on serving (ADR 053: same migrations on both),
  where `modified_at` carries no meaning.

Cost of being wrong. Low. Dropping the trigger restores the old behaviour
exactly, and a full sync always converges.

## 202. The poller skips a stale band; the screener stops borrowing another signal's reversal

Status: Decided 2026-09-28 (user). Four changes, one defect chain.
**Amended the same evening: the diagnosis in item 1 and the "Measured"
paragraph below was wrong. See ADR 203.** The 2026-09-25 bar was not
missing from the fetch. Yahoo returned it with an open outside its own
high/low, and `open_outside_range` rejected it (`bar_rejects`, run
`bars_daily_20260925T201548`). The 63 gaps after the 14:41 rerun were the
same rejection, not a cache read. The cache bypass and the in-chain
refetch stay because they are harmless and correct in principle, but
neither recovers these bars: Yahoo still serves them inconsistent 15
minutes after the first fetch. ADR 203 recovers them. The poller guard
and the view change stand as written, and the undercount matters: 49 to
101 tickers per session were rejected, not 5 to 16. The smaller figure
counted only tickers that fired.

Context. ADI on 2026-09-28 showed `confluence_high` on the home page with
no fire time and a "live reversal" badge. All three were wrong in a way
that looked right:

1. **Yahoo had not published ADI's 2026-09-25 bar when Friday's nightly
   fetched it** at 13:15 PT. The batch did not fail; it returned history
   without the last row, so nothing logged a miss. Sunday's nightly skips
   price fetchers, so no pass refetched it before Monday's session.
2. **The poller read 2026-09-24 as t-1.** `_load_indicator_rows` takes
   each ticker's newest row, which is t-1 only when the bar arrived. It
   compared 392.07 against a 389.24 band and reported a confirmed bear
   reversal, where the correct band, 392.83, puts price inside it. It
   also fired `bb_upper_touch` where the settled night wrote
   `confluence_high`.
3. **The screener attached that reversal to the wrong row.** The
   `fired_at` lateral matches `signal_type` (`b7f3c5d21a94`), and the two
   reversal laterals did not. The type mismatch blanked the timestamp and
   kept the badge.

Measured on serving before building: 5 to 16 tickers polled against t-2
bands in every session from 2026-09-15 to 2026-09-28, a different set
each day. 3 to 28 screener rows per day carried a reversal borrowed from a
different signal's report, 1 to 5 of them a confirmed one. Today's first
nightly left 63 of 1,454 tickers without the session bar, and a 14:41
rerun wrote the same 63 gaps by reading the 13:15 cache files back.

Decision.

- **The poller skips any ticker whose newest indicator row predates the
  previous trading day** (`poll.drop_stale_indicator_rows`), naming them in
  the run's `notes`. The previous day comes from the target's
  `trading_days`, and an empty calendar refuses to start rather than
  assuming every band is fresh.
- **`v_screen_live`'s reversal laterals match `r.signal_type IS NULL OR
  r.signal_type = e.signal_type`**, the same predicate as `fired_at`.
  Migration `e4b7a2c9d160`.
- **Bar fetches whose window ends within `RECENT_WINDOW_DAYS` (7) of today
  bypass the fetch cache**, read and write (`cached(bypass_fn=...)`). No
  source bump: what the fetcher returns for given arguments is unchanged,
  and old windows still cache.
- **Nightly refetches tickers that had yesterday's bar and lack today's**
  (`ingest.tickers_missing_session`) as the last step before
  `indicators`, about 14 minutes after the first pass.

Also: `scripts/run_job.sh` truncated the day's log on every run, so the
19:00 resume-check skip replaced the 13:15 log with a 182-byte notice. It
appends now, as `run_job.ps1` always did.

Why skip rather than substitute. There is no correct band for a ticker
whose t-1 bar is missing, and invariant 4 forbids filling one. A skipped
ticker is a named, bounded loss. A stale band is a wrong signal on the
surface the reader acts on.

Consequences.

- A skipped ticker fires nothing live that day. Nightly still writes its
  settled events once the bar arrives, so the screener shows them the
  next morning without a fire time, which is the truth.
- The screener shows fewer reversal badges: the borrowed ones go.
- Nightly spends one extra batch download when a bar is missing and none
  otherwise.

Cost of being wrong. Low. Each change reverts on its own: the migration
downgrades to the exact prior view definition, and the other three are
code.

## 203. A second nightly at 05:30 PT recovers the bars Yahoo corrects after the close

Status: Decided 2026-09-28 (user). Corrects ADR 202's diagnosis.

Context. ADR 202 blamed a missing bar. The bar was rejected. Right after
the close, Yahoo's session bar often has an open outside its own high and
low, and `ingest.validate_bars` rejects it under `open_outside_range`
(invariant 4: drop and log, never repair). Measured from `bar_rejects` and
`runs` on `wivie`:

- **49 to 101 tickers per session** rejected at the 13:15 PT fetch,
  2026-09-10 to 2026-09-28. 325 of the rejected tickers are NYSE-listed and
  35 NASDAQ, which fits the opening auction print arriving late in the
  consolidated high/low.
- **The open is right and the range is late.** 871 of 872 rejected bars
  from 2026-09-10 to 09-25 were accepted by a later run, every one with the
  same open. In 589 the final high/low is exactly the provisional range
  stretched to include the open. The other 282 moved about 6 bps further.
- **Yahoo corrects them the same evening.** On the two days with an
  off-schedule fetch, 95 of 98 were accepted at 17:30 PT (2026-09-15) and 87
  of 90 at 19:00 PT (2026-09-11). At 16:00 PT on 2026-09-28, 80 of 89 were
  still inconsistent.

Every nightly fetches at 13:15 and next at 13:15 the following day, so the
poller used t-2 bands for all of these tickers in every session.

Decision. Run the nightly chain a second time at **05:30 PT, Mon-Fri**
(`capitalscan-premarket.timer`, `run_job.sh premarket`, `cscan nightly
--slot premarket`). The 13:15 run stays: it is the one that sees the
session's signals, and the 05:30 run is only data catch-up.

- **Its own `scheduled_runs` key**, `premarket` at 05:30 daily, so it
  neither overwrites the 13:15 row nor inherits its resume period (nightly's
  period starts at 13:15, so a 05:30 run under that key would always skip).
- **Nightly's lock**, so the two can never overlap.
- **Never into the session.** The wrapper refuses to start at or after
  06:30, the unit has no `Restart=`, the timer has no `Persistent=` or
  `OnBootSec=`, and `RuntimeMaxSec=105min` kills a run still going at
  07:15. Measured nightly runs take 37 to 55 minutes, so 05:30 leaves
  about 25 minutes before the poller loads its bands at 06:45.
- **Not Saturday.** `weekly` starts Sat 00:00 and runs about 12 hours.
  Monday's run recovers Friday's session.
- **`end` is the last closed session** (`cli._nightly_end`): today at or
  after 16:00 ET, else the previous trading day from `trading_days`, else
  yesterday. With `date.today()` a pre-market run would have fetched a
  session that had not traded, reported every ticker as missing its bar,
  and swept that morning's provisional poller rows from serving.

Why not relax `open_outside_range`. Accepting the provisional bar would
work (the open is right, and indicators read only high, low and close), but
it stores a bar the project's own validation calls inconsistent, and it is
an amendment to invariant 4's enforcement. A second run keeps the rule and
costs only compute on an idle machine.

Consequences.

- About 97% of the rejected tickers get their t-1 bar and indicator row
  before the poll. The rest are skipped by ADR 202's poller guard and named
  in the poll run's `notes`.
- Serving is synced twice a day. The 05:30 sync ships the recovered bars,
  indicators and events.
- The sweep and the in-chain refetch now target the same closed session in
  both slots.

Cost of being wrong. Low. Disabling the timer restores one run a day, and
`_nightly_end` returns `date.today()` for every run after the close, which
is every run the 13:15 slot makes.

## 204. Market breadth enters the model as previous-session features

Status: Decided 2026-09-28 (owner). Supersedes BACKLOG 3b's retirement.

Decision. `breadth_ma_above` and `breadth_chg_60d` join the model's features
(`features.MARKET_FEATURE_COLS`), read from `market_days` for exactly the
last `trading_days` session before `signal_date`. Rows with no breadth for
that session are dropped and counted (`FrameReport.dropped_no_breadth`),
never filled from an older session.

Evidence (RESULTS 2026-09-27). Production's refit at T = 2025-09-26, scored
on the following twelve months, on two seed triples: every `p_touch` field
gains Brier skill (`p_touch_3` +0.003, about twice the base arm's
seed-to-seed difference), the `p_touch_3` level gap shrinks 1-1.5 points,
and the monthly level miss falls in 10 of 13 months. AUC is flat.
`p_adverse` is flat on one triple and worse on the other
(`p_adverse_3` -0.0425 -> -0.0535).

Why adopted on a small gain. The owner's reasoning: small calibration gains
compound across building blocks, and breadth is already computed every
night (`cscan breadth` in `nightly` since 2026-09-24, ~4 s) and was read by
nothing. The adverse cost is the known risk and is watched through the
weekly refit's gate and the forward log.

Why t-1 and exact. A touch fires intraday, before that day's breadth exists
(invariant 3). "The latest row before the signal" would silently reuse an
older day whenever a nightly failed, which is a forward fill (invariant 4);
the exact previous session makes that day's rows drop visibly instead.

Consequences.

- `features.FEATURE_COLS` goes from 22 to 24. `config_hash` does not move:
  the feature list is a module constant, like `TRAINING_ENTRY_KIND`
  (ADR 177).
- **The published artifact goes stale the moment this code is deployed**,
  by design: `jobs/artifact.py` refuses a model whose feature list does not
  match the running code. Deploy order: research machine first, refit and
  publish (`cscan predict --publish`), then pull the Pi. The Pi pulled
  first would refuse the old artifact and score nothing.
- The live path needs yesterday's breadth on serving before the session.
  The nightly computes it and `cscan sync` ships `market_days`, so it is
  there by ~14:00 the previous day.

## 205. `nightly` fills `fwd_ret_*d` so the forward log resolves daily

Status: Decided 2026-09-30 (owner).

`research/fwd_labels.py`, called inside the `peak_labels` step of `nightly`.

The problem. `cscan outcomes` resolves a prediction only when its event has
both `peak_ret_5d` and `fwd_ret_5d`. `peak_labels` writes the first every
night. Only `run_backtest` wrote the second, and `nightly`'s backtest step
covers the few tickers holding an open `next_open` position, so every
other ticker waited for Saturday's `weekly`. Measured 2026-09-30:
`outcomes` resolved 0 predictions on eight consecutive runs, with 432
predictions dated 09-21 to 09-23 holding a peak label and no `fwd_ret_5d`.
The modal's trailing realised rate (PR #127) reads that log and lagged with
it.

The decision. A set-based, NULL-only fill:
`adj_close[entry bar + h] / adj_close[entry bar] - 1` from the daily bars,
for `(in_trade OR in_watch)` events of the live `config_hash`, written only
when bar `h` exists.

Why not widen the nightly backtest. About 18 s a ticker on `wivie` and
roughly 300 tickers a day: 90 minutes, twice a day under ADR 203. The
fill is one statement, 31 s measured from the workstation.

Why a second writer is tolerable. The backtest stays the authority:
`COALESCE` never replaces a stored value, and `weekly` still writes every
row. The arithmetic is `core.returns.forward_returns` restated in SQL, the
same product-and-oracle pairing `peak_labels` has. Checked before it was
written, on 833k events from 2025-09-01: 99.97% of the backtest's stored
values reproduce to six decimals. The remainder are rows whose `adj_close`
was revised after the backtest wrote them, which is also the one way a
nightly-filled value can differ from what `weekly` would have written.

Consequences.

- `outcomes` resolves each night what closed that day. A read-only dry run
  on 2026-09-30 found 434 predictions that become resolvable at once.
- Resolved outcomes are never rewritten, so a prediction resolved on a
  nightly-filled `fwd_ret_5d` keeps that value if a later bar revision
  moves it. `fwd_ret_5d` feeds `realized_ret_5d` and the pinball loss only;
  `brier_3pct` and the touch flags read `peak_ret_5d`.
- No migration, no `config_hash` change, no new `runs` step: the count
  joins `peak_labels`' `rows_written`.

---
## 206. The irreplaceable tables are copied daily to a folder on the Pi

Status: Decided 2026-11-04 (owner). Supersedes the backup tiers of ADR 083,
which stays as the record of the plan it was.

`jobs/backup.py`, `cscan backup`, `capitalscan-backup.timer` on `wivie`.

The problem. ADR 083 planned a nightly dump to a second disk and a monthly
copy to a GitHub Release, and relied on Neon's point-in-time restore for
serving. None of it was built, and two halves no longer fit: the research
database is 30 GB (21 GB of it `events`), a Release asset caps at 2 GiB,
the repository is public, and serving moved from Neon to the Pi.

What a loss costs. Almost everything in research rebuilds from public data
and code. Three things do not: the forward log (ADR 029), the poller's
records, and hourly bars, which Yahoo serves for 730 days. The three
machines already hold live copies of most of it (measured 2026-11-04:
serving matches research row for row on `predictions`, `outcomes` and
`signal_reports`, and the workstation copy holds every hourly bar to
2026-10-27). None is a snapshot. A mistake reaches serving at the next
sync, and `cscan predict --clear` clears both stores by design.

The decision. Once a day, `cscan backup` dumps `predictions`, `outcomes`,
`signal_reports`, `poller_sessions`, `runs`, `positions` and
`order_intents` with `pg_dump --format=custom`, and every hourly bar as
gzipped CSV, and copies them to `~/backups/capitalscan` on the Pi.

- **Every hourly bar, not only the ones past Yahoo's window.** A restore
  can come weeks after the last copy, and any bar can age out by then.
- **The key reaches one folder.** A dedicated key on `wivie`, authorized
  on the Pi with a forced command (`scripts/pi/capitalscan-backup-gate`)
  that runs fixed versions of five commands and refuses the rest:
  create the folder, receive a file, list it, prune dailies, prune
  weeklies. Regicide's backup key and gate are separate and untouched.
  `test_backup.py` reads the gate and checks every command the job sends.
- **Sizes are checked before anything is pruned**, so a short copy fails
  the run and leaves the old copies in place.
- **A week of dailies and four weeks of Sundays**, pruned by file age on
  the Pi.
- **No encryption.** Serving on the same Pi already holds these tables in
  plain form.
- **16:30 PT**, after the 13:15 nightly has pulled the session's poller
  records. Read-only on research, so it needs neither `run_job.sh`'s
  config-hash guard nor its lock. The unit retries hourly, six times a day.

Measured 2026-11-04 before building: the dump 26 MB in 4 s, hourly bars
older than 730 days 5 MB.

Consequences. The forward log survives a mistake that spreads to serving,
for a week of dailies and a month of Sundays. The Pi's card now holds the
only off-`wivie` snapshot, so a lost card loses the snapshots and serving
together; research and the workstation copy still hold the live tables.
A restore is by hand (OPERATIONS.md, "Restoring from the Pi backup").

---
## 207. A company keeps one symbol, and the new one carries the history

Status: Decided 2026-11-04 (owner), option A of that day's open item.

The problem. No ADR covered a symbol change, and two reached the store two
different wrong ways. EQR became VMRK (Equity Residential, now Vivmark
Residential) on 2026-08-17. Yahoo serves the whole history under the new
symbol, so both rows held the same bars back to 2010 and the live
generation counted the company twice: 9,036 events each through that day.
PSKY became SKYD (Paramount Skydance) in October, and the seed refresh
added SKYD with the nightly's 5-day window: 23 bars, no indicators, no
signals.

The decision. The new symbol carries the company's full history. The old
symbol is marked `is_active = false` with `delisted_on` at its last bar,
and its events, universe rows and paths are deleted, except events a
prediction, signal report or order intent references: those stay as
written (ADR 029). Its bars and indicators stay, so its own ticker page
still draws.

Applied 2026-11-04. `cscan add-ticker SKYD` built SKYD from 2005-12-05
(5,261 bars, 2,345 touch signals, in trade in none of 67 quarters, like
PSKY at $11.6B). EQR and PSKY were retired on research, serving and the
workstation copy, keeping 22 and 30 predicted events. Every deleted row
was saved first (`~/backups/renames-2026-11-04/` on `wivie` and the Pi).

Why a rebuild does not undo it. `cscan universe` and `cscan events` select
`is_active` tickers, so neither writes rows for a retired symbol again.

What remains. The seed refresh should flag a new symbol that shares a CIK
with one whose bars stopped, rather than add a second company (BACKLOG).
Share classes (GOOG and GOOGL) share a CIK too, with current bars on both,
and are not this case.

---

## 208. Funds and indexes are scored, always cosmetic, and still never train

Status: Decided 2026-11-04 (owner). Amends ADR 147's serving clause. No
migration. No `config_hash` move.

The problem. The "predict movement" button renders only for a ticker with a
scored prediction, and ADR 147 said `predict()` returns not-available for a
fund. So the button never appeared on any of the eleven `ETF_TICKERS`. On
`wivie` that day SOXL held 9,354 live-generation events, ^IXIC 10,587 and
QQQ 10,446, and every one had zero predictions. The owner wants the button
on every ticker.

The options put to the owner:

- A. Score funds and flag every fund row cosmetic, as ADR 183 does for rows
  outside the trade universe.
- B. Always show the button, and have the dialog say the model does not
  cover funds.
- C. Fit a separate fund model with no sector feature.

The owner chose A.

Decision.

1. `build_serving_frame` keeps fund rows. `core.training.partition_for_serving`
   differs from `partition_for_training` in one way: a fund is scorable. An
   equity with a blank or non-canonical sector is still dropped, because
   that is a data defect with a fix (ADR 147 rule 2, ADR 148).
2. `build_rows` writes `cosmetic = true` for every fund, inside the trade
   universe or not. ADR 154 puts funds in `in_trade`, so ADR 183's
   `not in_trade` alone would publish a fund's number with the normal caveat.
3. A fund's sector stays NULL and encodes as all-zero, the encoding
   `neural.Standardiser.transform` already gives any level unseen in train.
   Nothing writes a sector for a fund. ADR 147's argument against a
   one-member level still holds, and it binds training, which is unchanged.
4. The cosmetic caveat names both causes, the trade universe and a fund,
   since no column records which one applies. The screener reads
   `predictions.cosmetic` beside `v_screen_live`, which does not carry it.

Why this does not reopen ADR 147. That ADR's harm was a fund *training* the
model through a one-member category. Nothing here trains on a fund. The
remaining risk is a reader taking a fund's number as a measurement, and the
cosmetic flag answers it: the caveat opens by default and the realised-rate
rows are hidden, as for any ADR 183 row.

Measured before merge, read-only on `wivie` with the published artifact and
the serving frame from 2026-10-20: 21 fund rows scored across QQQ, SOXL,
SPY, ^GSPC and ^IXIC, all cosmetic. AAPL's rows stayed non-cosmetic. The
frame dropped 29 blank-sector equity rows, as before.

What remains. A fund gets a prediction only when it fires a signal type the
model was fitted on, like any equity. A fund that fired only stochastic
signals in the lookback still shows no button.


## 209. `cell_stats` takes its interval from a month x cluster robust variance, inflated by a placebo factor

**Status.** **Decided 2026-11-18 (owner).** Amends ADR 166 (month blocks,
not dates; a placebo inflation). Supersedes ADR 098's `k_bar` correction as
the source of every `cell_stats` interval; `rho_era` stays as a diagnostic.
Restates ADR 112 on the new p-values: its verdict holds. Migration
`d7e3b1a94c52`. No `config_hash` move.

**Context.** ADR 166's validation (RESULTS 2026-11-18) found the shipped
interval 5-8x too wide, because `k_bar = mean(cofire_count)` counts every
ticker in the generation firing that signal type that day (about 170) where
a cell's own events share a date with 4 to 7. A placebo with a known zero
edge (RESULTS 2026-11-18, 127,787 draws) graded the candidates:

| estimator | train SE/SD | train false rejections | validate SE/SD | validate false rejections |
|---|---|---|---|---|
| ADR 098 (shipped) | 5.42 | 0% | 5.44 | 0% |
| ADR 166 as written, date x cluster | 0.79 | 11.5% | 0.65 | 17% |
| month x cluster | 1.04 | 4.7% | 0.85 | 10.5% |
| Driscoll-Kraay lag 5 | 0.99 | 5.4% | 0.84 | 10.5% |

The shipped interval never rejected a true null, so ADR 112's "zero
survive" measured nothing. The date block ADR 166 proposed is
overconfident. Month blocks and Driscoll-Kraay tie; month blocks are two
group sums and an intersection, which a reader can rebuild.

**Decision.**

1. **Every fire counts.** `cell_stats` drops the `is_cluster_head` filter
   (ADR 166's condition for retiring it is met). `benchmarks` keeps it for
   now (BACKLOG). **Amended 2026-12-03 (owner): `benchmarks` keeps it
   permanently.** A cell measures a hit rate, where a later fire is one
   more observation. An arm trades: a cluster chains fires on one
   (ticker, side) within `max_hold_days` of each other, so a later fire
   usually lands while the head's position is open, and taking every fire
   would pyramid into a ticker the arm already holds. That is a different
   trading rule, not a better estimate. The arms carry no `n_eff` or
   interval to move to `core.variance`: their test is the 200-replication
   randomization null (ADR 061).
2. **The variance of `p_hit` is Cameron-Gelbach-Miller two-way**, clustered
   by calendar month and by `cluster_id`, minus the intersection, falling
   back to the larger one-way term when the sum is not positive
   (`core.variance.cluster_robust_variance`).
3. **The variance is inflated by a factor the placebo measures each run**,
   per split and per era (`research.placebo.measure_inflation`), floored at
   1.0 so it never narrows an interval. An era within 5% of its split
   inherits the split's factor. On 2026-11-18: validate 1.181, train 1.000
   (eras 1.062, 1.000, 1.072). Two years of validate hold about 24
   independent months, and no in-sample estimator sees regime variation;
   a t critical value would add only 1.06x.
4. **`n_eff` is derived**: `p (1 - p) / V` on the inflated variance. It
   keeps its column and its meaning for a reader (invariant 8). The
   interval is Wald, clipped to [0, 1]. The p-value is the test the
   placebo calibrated: each fire's edge `d = hit - its ticker-year
   baseline`, `p = norm.sf(mean(d) / sqrt(V_d))` with `V_d` the same
   inflated month x cluster variance of `d`
   (`core.variance.one_sided_p_from_edge`). A z-test at the baseline's SE
   runs about 13% liberal when `p > b`, so it is not used here.
   Suppression stays `n_eff < min_n_eff`. A cell with no variance (every
   fire hit, or every fire missed) suppresses with that reason.
5. **Provenance on the row**: `variance_method = 'cgm_month_cluster'`,
   `n_time_blocks`, `n_clusters`, `se_inflation`. Null on ADR 098 rows.
6. **Settings live in `VarianceParams`**, standalone like `RhoParams`, so
   the live generation keeps its hash and nothing rebuilds.

**ADR 112 restated.** Measured on the workstation copy (bars to
2026-11-17), generation `f183b0f5209a4677`, 64 cell-targets per split:

| | before (ADR 098) | after (ADR 209) |
|---|---|---|
| validate suppressed | 64 | 5 (1 at 3%: `bear_close_above_upper` short 10-20, 36 fires) |
| validate survivors at q < 0.05 | 0 (family empty) | **0** |
| train suppressed | 40 | 1 (10% target, every fire missed) |
| train survivors at q < 0.05 | 0 | 6 |

The six train survivors are long: `bb_lower_touch` 0-10 at 3% (q 0.034),
and in the 10-20 drawdown bucket `bb_lower_touch` at 5% (0.030),
`stoch_oversold` at 2% and 3% (0.009 each) and `confluence_low` at 2% and
3% (0.010, 0.009). They match the month-block count of the read-only
re-run (RESULTS 2026-11-18). None survives on validate. Kill
criterion 1 stays fired, now on intervals with power. The 10-20 longs are
the one thread with the same sign in both splits.

**Rejected.** ADR 098 with `k_bar` rescaled to the cell's own same-day
count (option B): it ignores dependence across dates, which the placebo
measured. A block bootstrap as the shipped interval: right size, but a
reader cannot rebuild it (ADR 166's reason, unchanged).

**Consequences.** The site's validate grid, kill banner, era table,
drawdown slice and the screener's Cell column show numbers where they
showed suppress reasons. `cscan stats cells` runs the placebo (about 1 min
validate, 2 min train on the workstation at 8 workers;
`--placebo-workers`).

---

## 210. Corrupt forward-log rows are excluded by a separate table, never edited

Status: Decided 2026-11-24 (owner). Migration `a3c9e1f7b204`. No
`config_hash` move. Leaves ADR 029 and ADR 195 standing.

The problem. The forward log keeps what it first wrote. On 2026-11-24 it
held rows whose prices were wrong when they were scored or resolved, and
the bars were repaired afterwards:

- EMBJ split 4-for-1 on 2026-11-16 and Yahoo never adjusted it. The split
  repair divided its history by 4 nine times before the rebuild at 11:32 PT
  on 2026-11-22 (OPERATIONS, 2026-11-21). Outcomes resolved in that window
  read 5-day returns up to 17,892, and the mean 5-day return of the
  2026-11-10 cohort read 35,514%. Predictions written in the window scored
  26 events the corrupt history produced and the rebuild did not.
- SNDK: four predictions written 2026-11-20 on events from the partial
  vendor adjustment (a fake 89% fall).
- MNST, APH and CTVA resolved against unadjusted splits in August and
  September. `split_history_refetched` repaired their bars on 2026-11-23.

Two audits against current bars found them, and agree on the set. The
first recomputes each resolved 5-day return from `adj_close` with the entry
kind's base bar. The second bounds every stored return, MFE and MAE by the
high/low range of the bars it covers, so it flags only impossible values.
Of 16,195 resolved outcomes, nothing outside these five tickers fails
either. MRNA's 177% move on 2026-08-19 and P's August rally are real
(199M shares that day; hourly bars agree) and stay.

The options put to the owner: exclude with a reason, recompute the rows,
or leave them. The owner chose exclusion: "EMBJ is basically corrupted
data, no use to anyone".

Decision.

1. `forward_log_exclusions(prediction_id, reason, detail, excluded_at,
   run_id, git_sha)`, one row per excluded prediction, `ON DELETE CASCADE`
   from `predictions`.
2. `predictions` and `outcomes` are not changed. Recomputing would let a
   repair quietly improve the recorded track record, which ADR 195 exists
   to make impossible; an exclusion says what happened and keeps the row.
3. Every reader that measures the model skips excluded rows:
   `outcomes.score`, the web reliability table, the recent realised rate,
   and the ticker page's latest prediction. The clause is spelled once in
   Python (`jobs/exclusions.py::NOT_EXCLUDED`) and once in the web
   (`lib/reliability.ts`), and a test pins the two to the same text.
4. Ids are named by hand (`cscan outcomes-exclude`), never matched by a
   rule that would re-run and start matching rows nobody looked at.
5. A table, not a column: `predictions` syncs insert-only, so a column set
   on research would never reach serving's existing rows. The table syncs
   on `prediction_id` and is in the daily backup.

What it does not fix. The 30 stale EMBJ and SNDK events are still in
`events` on both stores, and the 26 EMBJ ones are `in_trade`. Deleting them
is a separate decision (BACKLOG).

## 211. `cofire_count` reaches serving through its own table, and a moved count stops re-shipping events

Status: Decided 2026-11-29 (owner). Migration `d5e81c3a7f02`. No
`config_hash` move. Leaves ADR 059 (finalize owns the count) standing.

The problem. `cofire_count` is a cross-ticker aggregate: how many tickers
fired this signal type on this date. It is stored on every event row, so a
change to one ticker's history moves the count on every row of every date
that ticker fired. The `modified_at` trigger (migration `e6b3d9a1f472`)
stamps each of those rows, and the incremental sync re-ships every stamped
row to the Pi.

Measured `finalize_cofire` writes per weekly: 10,990,356 (2026-11-07) and
11,002,314 (2026-11-14), both before the 2026-11-18 guard that skips an
unchanged count; then 409,116 (2026-11-22) and 5,893,689 (2026-11-28). The
last followed the 2026-11-23 split repairs of MNST, APH and CTVA (ADR 210):
on 2015-06-01 research holds APH where serving holds MNST, and that one
swap moved the count on every row of the date. A normal sync takes 3.5
minutes. The 5.9M-row sync ran past the nightly unit's `RuntimeMaxSec=4h`
at 17:15 PT on 2026-11-29, again on the retry, and was replaced by a
manual uncapped run. The guard cannot help: these counts did move.

The size follows how many dates a weekly changes, so it recurs with any
repair, retirement, symbol change or added ticker that reaches history.

Decision.

1. `event_cofire(config_hash, signal_date, signal_type, cofire_count)`,
   about 44k rows per generation. `finalize_cofire` rebuilds the config's
   rows from the same grouping in the same transaction as its `UPDATE`.
2. The `modified_at` trigger ignores `cofire_count`, as it already ignores
   `run_id`. A row whose only change is the count is not re-shipped.
3. `cscan sync` ships `event_cofire` whole, after `events` and before the
   `serving_config` pin.
4. `v_screen`, `v_screen_live` and `v_watchlist` read the count through a
   `LEFT JOIN event_cofire` on the event's natural key. An event no
   weekly has counted shows NULL, as it did before.
5. Research keeps `events.cofire_count`, still written by `finalize`, so
   statistics, features, `rho` and the handlers are unchanged. Serving's
   copy of that column goes stale and nothing on serving reads it.

The views are rewritten from `pg_get_viewdef` with two exact edits, each
required to match once, because their text is spread across a dozen
migration snapshots. A drifted view fails the migration.

Deploy. Migrate both stores outside any job, run `cscan backtest --phase
finalize` once on research for the live hash to fill the table, then the
next sync ships it. Until then the three views show NULL counts.

Amended 2026-11-29 22:40 PT. The trigger change stops new re-stamps, but
the 5.9M rows already stamped still sat behind the incremental watermark,
and re-shipping them ran 10 to 45+ minutes per 500k-row chunk on the Pi:
serving's `events` has ten indexes and the restamped `modified_at` is one
of them, so no rewrite is HOT. The sync's unchanged-row check now ignores
`cofire_count` on `events` only (`sync._skip_compare`). A row whose only
change is the count is read and left alone, and a row with any other change
still ships whole. `event_cofire` compares the column as before.

## 212. The site can request a ticker, behind a server-checked password

Status: Decided 2026-11-30 (owner). Migration `e9c47a1b3d26`. No
`config_hash` move. The web app's first write; ADR 118 (routes read the
views) stands for every other route.

The problem. A name outside the seed (CRSR, 2026-11-24) could only be added
by someone with a shell on `wivie` running `cscan add-ticker`. The owner
wants to ask for one from the search box, at any hour, without the public
Funnel letting anyone else do it.

Decision.

1. Search offers "Request this ticker" when the typed symbol is not
   tracked. The popup takes a password and nothing else.
2. `POST /api/ticker-requests` checks the password on the server against
   a scrypt hash in `TICKER_REQUEST_PASSWORD_HASH`. Only the hash is
   stored, in the Pi's `.env.local`; the plain text is in no file, no
   repository and no memory. A missing or malformed hash fails closed.
3. Five wrong passwords per client per hour, twenty from everyone, and
   twenty accepted requests per hour. A blocked client is told so before
   its password is checked.
4. The write goes through its own role (`DATABASE_URL_REQUESTS`) with
   `SELECT, INSERT` on `ticker_requests` only. The site's read-only role
   stays read-only.
5. `ticker_requests` lives on serving. One open request per symbol, by a
   partial unique index.
6. `cscan ticker-requests` on `wivie`, every two minutes under the nightly
   lock, takes up to two pending rows: it defers while another job runs
   (ADR 060), marks a ticker research already has `done`, rejects a fund
   or index `ETF_TICKERS` does not list (ADR 147, 154, 208: added as a
   company it could reach `in_trade` and training), and otherwise runs
   `add-ticker SYM --ship` and records the exit and its last lines.
7. The popup polls the request and links to the ticker when it is built.

What it does not do. It cannot add a fund: that still needs the two lists
changed in a PR. It does not bias statistics: a requested name joins
training only if it passes the same `in_trade` criteria as every other
ticker, and most requested names, like CRSR, fail the market-cap floor.

**Amended 2026-11-30 (owner): a requested fund becomes a PR.** Point 6's
rejection of an unlisted fund is replaced when the worker can reach
GitHub. `jobs/fund_lists.py` adds the symbol to `ETF_TICKERS`,
`SEC_NON_FILER_TICKERS` and the test that pins the second, in a throwaway
worktree off `origin/main` (never the checkout the jobs run from), pushes
`fund/<symbol>` and opens a PR. The request stays `pending` with the PR's
link in `detail`, which the popup shows. The worker follows the PR each
tick: open, it waits; merged, it waits for `wivie` to run the merged code
and then builds with `--etf`; closed unmerged, the request is `rejected`.
A fund waiting on a PR does not use a build slot. Opening the PR is the
only thing automated: **the owner's merge is still the decision ADR 147
and 154 require**, and nothing pulls `wivie` after it. A failure to open
the PR fails the request rather than retrying every tick.

---

## 213. A live prediction whose event another prediction owns is scored through its slot

Status: Decided 2026-12-02 (owner), choosing "score live rows by slot" from
three options. Migration `b5d2f8e41a97`. No `config_hash` move. Leaves ADR
195 and ADR 210 standing.

The problem. The Pi scores a signal live during the session, and the
nightly adopts that row into research (ADR 197). When research had no event
for the slot at adoption, because Yahoo revised a bar after the 13:15 fetch,
the row was adopted with `event_id` NULL. A later run wrote the event, and
research's own `predict` scored it. From then on the live row could not
link: `predictions_event_id` allows one prediction per event, and ADR 195
forbids rewriting either row. The nightly retry added on 2026-11-28 counts
these as `collision`. On 2026-11-29, 489 live rows sat this way, unscored,
while the forward log scored research's end-of-day number for the same
signals, which no reader saw.

The options put to the owner: leave it; let the live row replace research's
(a rewrite ADR 195 forbids); or score the live row by its slot without
rewriting anything. The owner chose the third.

Decision.

1. `forward_log_slot_links(prediction_id, event_id,
   superseded_prediction_id, linked_at, run_id, git_sha)`, one row per live
   prediction, insert-only, `ON DELETE CASCADE` from `predictions` on the
   live row.
2. The nightly relink writes a link for a collided row when its slot names
   exactly one event, that event has exactly one owner, no second live row
   names the same event, the live row was written before the owner, and no
   outcome exists for the live row. An owner written first stays the
   record and the row is counted as `owner_first`.
3. `outcomes` resolves each prediction against its link's event when a link
   exists, else its own `event_id` (`outcomes.RESOLVED_EVENT_JOIN`).
4. Every reader that measures the model skips the superseded row:
   `outcomes.score`, the web reliability table, the recent realised rate and
   the ticker page's latest prediction. The clause is spelled once in
   Python (`jobs/exclusions.py::NOT_SUPERSEDED`) and once in the web
   (`lib/reliability.ts`), pinned to the same text, beside ADR 210's
   `NOT_EXCLUDED`.
5. The table ships to serving keyed on `prediction_id`, after
   `predictions`, with `event_id` NULL: event ids are minted per store (ADR
   163), and serving's readers need only the two prediction ids, which sync
   keeps. It is in the daily backup (ADR 206).

Why the earlier row. ADR 195 makes the first score a signal receives its
record. The live row is that score, and it is the number a reader saw. Both
rows were written before the outcome existed, so neither choice contaminates
the forward log; this one keeps one measured row per event and makes it the
one shown.

What it does not change. Neither prediction row is edited. A row an outcome
already resolved is never linked. Research's superseded row stays in
`predictions` and keeps any outcome it has; only the measurement passes it
by. The recent realised rate joins `events` on `p.event_id` for the side, so
a live row whose serving event was swept drops out of that panel as it did
before; the reliability table, which needs no side, counts it.

## 214. The holdout placebo runs inside the holdout, floored at validate's factor

Status: Decided 2026-12-03 (owner), choosing "own placebo, validate floor"
from three options. No migration. No `config_hash` move. Leaves ADR 033,
ADR 103 and ADR 209 standing.

The problem. ADR 209 inflates each scope's variance by a factor a placebo
measures on the bars the cells read. Its window, `placebo_window`, ends
2023-12-15, and `panel_bounds` caps the panel one month past
`validate_end`, so a holdout run would carry a factor measured on another
split, or none. `run_cell_stats` refused `split_key = 'holdout'` until a
design existed. The factor moves with the period: on 2026-11-18 validate
measured 1.1811 pooled and train 1.0000 (eras 1.0618, 1.0000, 1.0720), so
carrying one split's factor to another is a guess.

The options put to the owner:

| | holdout factor | reads holdout bars in the placebo | can narrow below validate |
|---|---|---|---|
| A. own placebo, validate floor | max(holdout placebo, 1.1811) | yes, in the one run | no |
| B. own placebo only | max(holdout placebo, 1.0) | yes, in the one run | yes |
| C. carry validate forward | 1.1811 | no | no |

Decision: A.

1. **The window moves inside the holdout.** It runs from the first bar
   after `validate_end` to the last bar whose `horizon`-day forward window
   closes on bars the panel holds (`cell_stats.holdout_variance`). The
   end is data-dependent because the holdout end is open (ADR 033); the
   run logs the window it used.
2. **The floor is validate's pooled factor, 1.1811**, measured on
   `wivie` 2026-11-18 for `f183b0f5209a4677` and pinned as
   `VarianceParams.holdout_inflation_floor` on 2026-12-03, before any
   holdout bar entered a placebo. `inflation_factor` already floors, so
   the factor is max(measured, 1.1811), and the fallback for a scope with
   no usable draws is 1.1811.
3. **Pooled rows only.** The holdout's one era, 2024+, is the split
   itself, which `compute_grid` refuses as an era row (ADR 103).
4. **Once per generation, on purpose.** `run_cell_stats` takes the
   holdout only with `spend_holdout=True` (`cscan stats cells --split-key
   holdout --spend-holdout`), refuses `write=False` because the result is
   published whatever it says, and refuses when `cell_stats` already holds
   a holdout row for the `config_hash`.

Why reading holdout bars is not a peek. The placebo shifts each cell's
fires to random dates and scores them against their ticker-year baseline,
so its expectation is zero by construction: it measures how far the
month x cluster variance understates the noise, never the signal's edge.
It runs inside the one evaluation, so no one sees the factor before the
result. The baselines read holdout bars in the same run already.

Why the floor. A milder holdout would otherwise narrow the interval below
what validate's calibration supports, on one evaluation that cannot be
repeated. The floor is fixed before the data, so it cannot be chosen to
suit the result. It only widens, so the cost is power, never a false
positive.

What it does not do. It does not run the holdout. That stays the last act
of the project (`BUILD.md`, kill criteria), and the floor holds only for
the generation it was measured on: a new `config_hash` needs its own
validate factor before its holdout runs.

## 215. Research records every event delete, and the sync prunes emptied slots from that record

Status: Decided 2026-12-06 (owner). Migration `c7e4a2d91b58`. No `config_hash` move.

Amends ADR 137's prune paragraph (2026-11-18) and keeps its rule: the sync deletes on serving only by keys research recorded, never by absence.

**The finding.** The ADR 211 check after the 2026-12-05 weekly compared live-generation `next_open`/`touch` events slot by slot. Every research key was on serving. Serving held 36,621 rows research did not, in 36,617 slots:

| | |
|---|---|
| slots research holds nothing in | 36,300 |
| slots research holds another type in | 317 |
| rows written by the poller (stay by design) | 311 |

About 40,000 of them came from one night: the 2026-12-02 `add-ticker` rebuilds of APH, MNST, RUSHA, RUSHB, CTVA and SOXX, which repaired split-corrupted histories. `drop_unreproduced_events` deleted each ticker's old history on research, about 6,700 rows per ticker. Serving kept them, so the site still served a long `bb_lower_touch` on SOXX every session of April 2020, which research no longer produces, and nine `event_cofire` rows behind them.

**The cause.** `PRUNE_SLOT_KEYS_SQL` found slots by reading research rows stamped since the last sync. A slot research emptied has no row left to stamp, so the prune could not see it. It handled a slot that changed type and missed one that lost every type. Every research delete path that can empty a slot had the gap: a ticker rebuild, the rejected-bar cascade in `db_io`, an ADR 207 retirement, a hand delete.

**Options weighed.**

1. **Each delete path reports its keys.** Misses hand deletes and every future path. Rejected.
2. **Compare every slot at each sync.** It works (the comparison above took about two minutes on `wivie`), but it deletes by absence, which ADR 137 forbids because serving legitimately holds rows research does not. It also reads 5.5M keys from the Pi twice a day. Rejected for the sync; used once for the backfill below.
3. **A delete record written by the database.** Chosen.

**Decision.**

1. `events_deleted(config_hash, ticker, signal_date, side, entry_kind, signal_type, deleted_at)`, indexed on `(config_hash, deleted_at)`. A statement-level `AFTER DELETE` trigger with a transition table fills it, so a 40,000-row rebuild delete costs one `INSERT ... SELECT`. It records `next_open` and `touch` rows of the generation `capitalscan.default_config_hash` names, so dropping a superseded generation records nothing. An unset setting records every generation: the filter fails toward recording.
2. `PRUNE_SLOT_KEYS_SQL` takes the union of slots stamped since the line and slots in `events_deleted` since the same line and cutoff, and `LEFT JOIN`s research's current types. An emptied slot arrives with a NULL type.
3. `PRUNE_EVENTS_SQL` aggregates the kept types with `FILTER (WHERE signal_type IS NOT NULL)` and `COALESCE` to an empty array. `<> ALL` against an empty array is true; against NULL it is NULL, which would keep every row and repeat the bug. The guards are unchanged: poller rows and referenced rows stay.
4. **Backfill, once, by hand.** `scripts/one_shots/adr215_seed_emptied_slots.sh` repeats the slot comparison and writes each serving-only non-poller key into `events_deleted`. The next sync prunes them through the guarded path. Dry run first, `--write` after the owner reads it. This is the one delete decided by absence, and it is a reviewed one-shot, not sync behaviour.

**What it does not change.** `event_cofire` is not pruned: a row with no event behind it is read by nothing, since the three views join it from `events`. `tickers` is still never pruned. `run_ticker_sync` still does not prune; the next nightly does. The trigger exists on serving too, because `cscan db migrate` applies to both stores; nothing reads serving's copy.

**Retention.** None yet. A rebuild records about 40,000 rows and a week's superseded-slot drops a few thousand. Revisit if the table passes a few million rows.

Migration `c7e4a2d91b58`. Tests: `test_sync_prune.py`, `test_events_deleted_migration.py`. Checked against a scratch database on `wivie` 2026-12-06: the trigger recorded only the live generation's shipped kinds, an emptied slot reached the delete with a NULL type, and the delete kept the poller's rows.

## 216. A monthly audit compares every stored daily close with Yahoo's, and reports only

Status: Decided 2026-12-09 (owner). No migration. No `config_hash` move.

**The finding.** On 2026-12-08 a hand audit compared every stored daily close with Yahoo's current series (OPERATIONS, "Every stored daily close checked against Yahoo"). Three histories sat on two price scales: SITM, MSGS and AVB. Nothing in the pipeline looks further back than 120 days after an ex-date (`split_quarantine`, `reconcile_daily_splits`) or at more than the two bars beside one, and AVB's seam had sat in `bars` since an 08-27 fetch. On the proposal to run the audit monthly, the owner said: "yahoo comparison makes sense, i like that."

**What found what.** The comparison alone found neither MSGS nor AVB: Yahoo keeps no MSGS history before 2026-07-17 and one row of AVB's. A second step found both, one-day moves in the rows Yahoo does not serve checked against recorded split ratios. On the workstation's copy from before the repair, `cscan vendor-audit` on six tickers flagged exactly the three: SITM as a span (1,769 rows at 3.0000), AVB and MSGS as seams on 07-17 (steps 2.8361 and 1.2963, volume steps 2.35 and 1.33).

**Decision.**

1. `cscan vendor-audit` fetches Yahoo's full daily series for every ticker with a daily bar, active or retired, in batches of 100 from each batch's earliest stored bar to today. A window ending today bypasses the fetch cache both ways (ADR 202).
2. **Where Yahoo has a row, it compares closes.** A run of days at a steady ratio more than 1% off 1.0 is a span, and the splits after it name the side. Stored/Yahoo = R, their product: the stored rows lack them, and the span needs a look. 1/R: Yahoo lacks them, and the span is listed, never flagged. That is EMBJ and LBRDA, which the owner left as they are on 2026-12-09 because the stored rows are the correct ones. Anything else is unexplained, flagged from two days.
3. **Where Yahoo has no row for a step's earlier day, it looks for seams.** A one-day step within 0.05 in log of the running product of the splits after that day is a seam, flagged with the volume step beside it. Products under 0.14 in log, about a 15% split, are never matched: a real day's move covers them.
4. **Report only.** One `runs` row (`job = 'vendor_audit'`), `reports/vendor_audit/<date>.md` with CSVs of the spans and seams, and one notification through the configured channels (ADR 054) when anything needs a look. It never writes `bars`. Two of the three tickers more than 1% off on 2026-12-08 were Yahoo's error, so a repair toward the vendor would break a correct history. A repair stays a reviewed hand step with a ledger row (OPERATIONS).
5. A whole-universe run with under 95% of stored closes answered fails as a degraded vendor day (exit 1) and writes no report. The unit retries hourly, four starts a day. A run on named tickers skips the floor, since one delisted name sinks a short list.
6. `capitalscan-vendor-audit.timer` on `wivie`: the first Sunday of each month at 03:00 PT, under `nightly.lock`, waiting up to 6 h for a running job. Nothing else runs then, and on a weekend the Pi's poller is not fetching from Yahoo on the same connection.

**Options weighed.**

1. **A step in `cscan monthly`.** Rejected: that unit retries hourly for three days so a quarter is evaluated despite a running backtest (ADR 060), and a Yahoo outage would tie the two together.
2. **A seam check at every recorded ex-date.** Rejected: 15 of 721 decidable ex-dates read as unadjusted, every one a spin-off or odd ratio Yahoo shares.
3. **Every stored move of 25% or more against any recorded split.** Rejected: it matched 143, mostly 2008 and 2020 crash days. Requiring the split after the step and Yahoo's absence left MSGS and AVB.

**What it does not see.** A split neither side applied where Yahoo serves the rows, because the two series then agree. `split_quarantine` covers that case for 120 days after an ex-date. After that, `add-ticker` on a ticker Yahoo serves unadjusted (EMBJ, LBRDA) would write the vendor's scale back, and the only sign would be the ticker leaving the report's Yahoo's-side list (BACKLOG).

Tests: `test_vendor_audit_core.py` (every ratio from the real cases), `test_vendor_audit_job.py` (read-only queries, one `runs` row, the report, notification only on a finding, the degraded-day failure, the unit under the lock).

**Amended 2026-12-21: the comparison also runs before a history fetch writes.** "What it does not see" named `add-ticker` writing Yahoo's scale back over EMBJ or LBRDA once the split is 120 days old. `run_bars_daily` now treats any window longer than `SPLIT_RECONCILE_DAYS` as a history fetch and plans its write with this ADR's spans (`core.vendor_audit.plan_history_write`): rows Yahoo serves without a split the stored rows apply stay unwritten up to that split's ex-date, and a fetch that would change any stored close's scale must cover 95% of the stored rows it replaces, or nothing of the ticker is written. The audit itself still never writes `bars`; this keeps a write from going toward the vendor, which is the reason the audit does not repair. BACKLOG, "`add-ticker`'s own history fetch has no coverage check".

## 217. The workstation copies `wivie`'s research database once a week, unattended, after the weekly

Status: Decided 2026-12-13 (owner). No migration. No `config_hash` move.

**The finding.** Nothing feeds the workstation's research copy after the 2026-09-10 cutover, so it falls a day behind per nightly. Five hand refreshes since 2026-10-15 each took 35 to 45 minutes of machine time and a person at every step (OPERATIONS, "Refreshing the workstation from `wivie`"). On 2026-12-13 the copy was four sessions behind and still held the SITM, MSGS and AVB histories `wivie` repaired on 2026-12-08. The owner asked for a refresh that checks whether the week has done one, runs at the next convenient moment, survives restarts and shutdowns of the workstation by resuming, and starts over when a resume lands past the next refresh date: run after the weekly, outside its chain, so it is atomic and the weekly has room to grow.

**Decision.**

1. A Task Scheduler task on the workstation, `CapitalScan ws-refresh`, starts `cscan ws-refresh run` at logon (after five minutes) and every two hours. Each start reads `reports/ws_refresh/state.json` and exits in seconds unless there is work. It is not a step of `wivie`'s weekly: the workstation is the machine that restarts, so it owns the resume.
2. **A refresh week opens at Saturday 00:00 PT**, the weekly's slot. A run starts once `wivie`'s `scheduled_runs` shows that week's weekly `ok` or `failed`, or 36 hours after the week opens if it never does, and at most once a week (`--force` runs another). Not in parallel with the weekly: a dump taken mid-weekly holds a half-built backtest.
3. **Nine steps, each safe to kill**: dump, copy, restore, verify, compare, vacuum, swap, grants, finish. The state file is replaced atomically after each. The dump redoes itself unless its manifest exists, the copy resumes each file at the byte it reached and checks every file's md5, the restore starts over into a fresh `capitalscan_refresh`, and the swap reads which databases exist before it renames anything. A run from an earlier week is discarded and the current week starts from scratch, unless it had reached the swap: then it finishes first, since its copy may already be the only one under the research name.
4. **The dump runs on `wivie` under `nightly.lock`** (`flock -w 60`; a held lock defers the run to the next start), inside one exported snapshot, and counts every table inside the same snapshot. The restored copy must match those counts and the schema object count exactly, whatever `wivie` writes after the dump. `pg_dump -Z zstd:3`: on the three largest tables 3.07 GB against gzip level 1's 3.74 GB, both in 221 s, and the copy crosses both homes' internet links at about 20 Mbit/s.
5. `bars_5m`'s rows are not copied (ADR 218): `wivie` holds the only copy, and research reads it there.
6. **The swap waits for a quiet database.** A connection that is active, inside a transaction, or idle under five minutes defers it; older idle ones are closed. Then two renames, `capitalscan.default_config_hash` set from `wivie`'s value, and the read-only role's grants (`-x` restores none).
7. **The outgoing copy is compared with the incoming one**: tables with more rows, tables, config generations and `runs` rows only on the workstation. When there are none it is dropped. Otherwise it is kept as `capitalscan_pre_refresh_<date>` and an attention file is written to `reports/ws_refresh/attention/`; no notification channel is configured yet, so the file is the notification (owner, 2026-12-13). A headless Claude Code run then reviews it: it may read files, edit only that file, and query both copies through `cscan ws-refresh query`, which runs one SELECT as `capscan_ro`. `cscan ws-refresh resolve <date>` drops the backup; nothing drops it unasked. A `SessionStart` hook in `.claude/settings.json` lists unresolved files in every Claude Code session in the project.
8. A step that fails three times in a row writes one attention file, and so does a start that finds the lock held while the state file has not moved for eight hours: `Stop-ScheduledTask` ends only the PowerShell wrapper, so a run can carry on as an orphan (measured 2026-12-13). There is no `runs` row: the database it would be written to is the one the run replaces, and a row written after the swap would read as workstation-only data in the next run. `reports/ws_refresh/history.jsonl` is the record.

**Options weighed.**

1. **A step at the end of `wivie`'s weekly.** Rejected by the owner: the refresh should be atomic and leave the weekly's chain free to grow, and the side that shuts down is the workstation.
2. **Starting with the weekly.** Rejected: the snapshot would hold a half-built backtest, and the dump's reads would compete with the backtest's.
3. **The hand procedure's `ssh | tar` stream.** Replaced by one `ssh tail -c +N` per file, which resumes at the byte; a cut stream starts again from zero.
4. **Keeping every backup.** Rejected: 22 GB each, and a clean refresh has nothing to keep. The owner's rule: keep it while something needs a look, drop it as soon as that is resolved.

**What it does not do.** Rows only the workstation had are kept in the backup, never copied forward: reloading them, as the October arm events were with fresh ids, stays a reviewed hand step. Sequences sit outside the snapshot, so a difference from the manifest is logged rather than failed.

Tests: `test_ws_refresh_core.py` (the plan for every week boundary, the copy's resume offsets, exact counts, leftovers from the 2026-12-08 and 2026-12-13 refreshes, the swap from every state a kill leaves, the review's query guard), `test_ws_refresh_job.py` (step order, deferral, failure counting, a kill, a stale run before and after the swap, one instance, the task and its installer).

## 218. Yahoo's 5-minute bars are captured nightly into their own table, on `wivie` only

Status: Decided 2026-12-13 (owner). Amended 2026-12-16, see the dated note at the end. Migration `223e1aa23b0f`. No `config_hash` move.

**The gap.** Yahoo serves 5-minute bars for the last 60 days and no longer, so every session not captured inside the window is gone. The finest intraday series research held was hourly (730 days). The poller checks prices every 5 minutes, but `bars_live` keeps one running bar per ticker per session, overwritten each check: 27,314 rows over 78 sessions on the Pi on 2026-12-13. Offered three ways to keep intraday history (BACKLOG), the owner chose Yahoo's 5-minute bars for every ticker, held on `wivie` alone: "since wivie has a ton of space it would probably live on there as the only copy though. future research can just stream the information as needed."

**What Yahoo serves, probed 2026-12-13.** A start 59 days back works and 60 fails ("The requested range must be within the last 60 days"). 78 bars a regular session, 09:30 to 15:55 ET, and 42 on the half day of 11-27. Prices are split-adjusted through the day of the fetch: SOXX (3:1), SNDK (8:1) and SITM (3:1) sat at 1.0000 of the stored daily highs and lows on every day before their ex-dates, and CBSH's 1.05 left one day 1.05 high. Volume is as traded: 0.30, 0.11 and 0.30 of the adjusted daily volume on the same days. Zero-volume bars are real moves (17 for AAPL in 41 sessions, none flat).

**Decision.**

1. **`bars_5m`, a table of its own**: `(ticker, ts)` key, `bars`' three CHECKs and its foreign key to `tickers`, `fetched_on`, and `run_id`. Invariant 6 holds as it does for `bars`, `indicators` and `events`: the row names its run, and the run carries `git_sha`. A per-row `git_sha` would add 40 bytes to about 28M rows a year for nothing the join lacks.
2. **A nightly step after `bars_hourly`**, inside the trading-day block, wrapped so a failure is reported and the chain goes on: nothing downstream reads the table. It plans per ticker from the latest stored bar (`core.bars_5m.plan_fetch`): a ticker holding the closed session's last bar (15:55, or 12:55 on a half day) is complete, and when every ticker is the step writes a `runs` row saying it skipped. So of the three daily chains, only the first after the close fetches. A finished session starts the next fetch the day after it, a partial one at its own start, and nothing starts before Yahoo's window. A ticker with nothing stored gets the whole window, which makes the first run the backfill and a new ticker's first night its own. A ticker whose stored bars end before the window is named in `notes`: those sessions are lost.
3. **`cscan bars --5m`** runs the same capture by hand, for the backfill.
4. **Stored as fetched, with `fetched_on`.** Prices sit on the fetch day's scale and volume on the bar's own. `core.bars_5m.to_current_scale` divides prices by every split recorded after `fetched_on` and multiplies volume by every split after the bar's session. The rule is exact, so `bars_5m` needs no repair step: `hourly_split_repair` infers each hourly day's scale from its ratio to the daily bar because an hourly bar carries no fetch date.
5. **A split between a bar and its fetch**, which only a backfill sees, is settled day by day against the stored daily bar: the high and the low must both sit within 0.005 of one known factor (1.0 for a day Yahoo adjusted, the split's ratio for one it did not, as `hourly_split_repair` matches). A day naming none or two, or with no daily bar, is rejected to `bar_rejects` (`bars_5m_split_unmatched`), never guessed. A day with no split pending is not tested, since the nightly fetches on the session's own day, when its daily bar has not always settled (ADR 202). The hourly path's 50% range guard against the daily bar catches a split nobody recorded (`bars_5m_daily_range_escape`).
6. **Unstorable bars are rejected, quiet ones kept**: a missing or non-positive price, a high under the low, an open or close outside the range, and zero-volume filler (open = high = low = close = the prior close). Every reject carries `interval: 5m` in its payload. No flags: a quiet 5-minute interval is ordinary. A multi-ticker download's NaN padding rows are not Yahoo's bars and are dropped before validation.
7. **One copy, on `wivie`.** `cscan sync` never ships the table and `cscan backup` never copies it. The workstation refresh dumps it without its rows (`--exclude-table-data=bars_5m`, ADR 217). The table exists empty on serving and on the workstation, because the two schemas must not differ. A lost `wivie` disk loses every captured session older than Yahoo's window, and the owner accepted the risk.

**Options weighed.**

1. **Keep the poller's 5-minute checks.** About 1.4 GB a year, but only the ~336 polled tickers, snapshots rather than bars, and a gap wherever the Pi missed a check. Rejected for Yahoo's bars.
2. **Yahoo's 1-minute bars.** About 29 GB a year, and Yahoo keeps 7 days, so one missed week is lost for good. Rejected.
3. **Rows in `bars` with `interval = '5m'`.** Every reader of `bars`, the sync's chart tables and its prune, and the refresh's dump would each have to learn to exclude them. Rejected for a table of its own.
4. **Extending `hourly_split_repair` to `bars_5m`.** It reads every stored bar before each split, nightly, and snaps days by ratio. `fetched_on` makes the scale exact without it. Rejected.

**What it does not do.** It reads nothing older than 59 days, so a ticker absent for longer keeps a permanent gap. A split recorded late, after a backfill fetched across its ex-date, leaves those days on Yahoo's scale. The range guard catches only a ratio near 2 or more. Mid-session gaps inside a stored session are not refetched, only a session's unfinished tail.

Tests: `test_bars_5m_core.py` (the plan, the split match with the probe's ratios, validation, the current scale), `test_bars_5m_fetch.py` (the 15:55 cut, the padding, the per-ticker retry), `test_bars_5m_job.py` (the skip, the backfill, chunked writes, rejects, the nightly placement, sync and backup never naming the table, `cscan bars --5m`), `test_nightly_chain.py` (the call and its arguments).

**Amended 2026-12-16 (owner): the step captures the session before the last closed one.** Point 2's "only the first after the close fetches" stored provisional volume. Fetched at 13:24 PT, 24 minutes after the close, the 12-14 and 12-15 sessions held inflated volume in 27,122 of 220,574 bars, 10 to 33 a ticker among the five checked: NVDA summed to 1.29B and 1.98B shares against 306M and 255M settled, and 28.5% of tickers summed past 1.2x their daily volume against 1.3% to 4.5% on the backfill's sessions. Prices matched to the stored precision. The same sessions read again 12.5 and 36.5 hours after their closes matched Yahoo exactly, as did every backfill session, all fetched days late. ADR 203 is the daily bars' half of the same lesson.

1. `run_bars_5m` takes `end`, the last closed session, and targets the session before it in `trading_days`. So the 13:15 PT chain after the next close fetches a session, about 24 hours late and 72 over a weekend, and the 19:00 and 05:30 chains skip. No request reaches past the target session: an end of today would bring today's provisional bars in beside it. A calendar with no earlier session skips the run. `cscan bars --5m` follows the same rule.
2. Point 5's "which only a backfill sees" no longer holds. A split whose ex-date is the fetch day now sits between a session and its fetch on the nightly too, and `split_divisors` settles it as it settles the backfill's.
3. The 12-14 and 12-15 rows, 220,582 of them, were deleted and fetched again on 2026-12-16, with no backup kept: they held bad volume (OPERATIONS).

Tests: `test_bars_5m_job.py` (the closed session waits a session, the fetch ends at the target, an empty calendar skips).

## 219. Research and serving stay on the regular session while the overnight session stays small

Status: Provisional. Decided 2026-12-16 (owner). No code change. No migration. No `config_hash` move. Revisit when a trigger below fires.

**The change.** On Sunday 2026-12-06 Nasdaq, NYSE Arca, Cboe EDGX, MEMX and 24X moved US equities to 23 hours a day, five days a week. An overnight session runs 21:00 to 04:00 ET, Sunday night through Thursday night, after a one-hour pause at 20:00. The NYSE floor kept its hours. Overnight orders are limit-only, inside temporary 20% price bands, and a trade between 21:00 and midnight ET carries the next calendar day's trade date.

**How much trades there.** About 0.9% of NMS share volume on an average trade date in August 2026, with the ten most active names taking 43.4% of it (SEC staff memo for the overnight trading roundtable). Exchange-traded products made up 61% of overnight volume in NYSE's 2025 figures, against 21% in core hours. Published studies put overnight quoted spreads at 1.4x to 2x regular hours, and retail orders paid about 3x the effective spread. The owner, 2026-12-16: "volume still kinda moves the most in between 630 AM and 1 PM PST so it might be fine to just leave out the new data", and on the 0.9%: "theres no point putting work into this right now anyway."

**Decision.**

1. Every stored bar and every live comparison stays on the regular session, 09:30 to 16:00 ET. Nothing fetches or stores the overnight session.
2. No code changes. No path reads overnight prices today: hourly bars cut at 16:00 (`_shape_hourly`), 5-minute bars at 15:55 (ADR 218), live quotes read Yahoo's `regularMarket*` fields, and `trading_days` comes from the `NYSE` calendar in `pandas-market-calendars`, whose session did not change.
3. Measured on `wivie` 2026-12-16: the stored daily high and low of AAPL, SPY and NVDA match the maximum and minimum of their 09:30 to 15:55 five-minute bars within $0.05 on every session from 2026-12-01 to 2026-12-15, before the launch and after it. Yahoo's daily bars carry no overnight prints.

**Revisit when any of these holds.** The owner made this decision provisional on purpose: if overnight trading grows, a later investigation replaces it.

- Overnight volume reaches 5% of consolidated share volume in a month, by the SEC's or an exchange's published figures.
- The check in decision 3 fails: Yahoo's daily bars or `regularMarket*` fields start to include overnight prints.
- Opening gaps after 2026-12-07 differ from those before, in size or frequency, enough to move an outcome measured from the open (`next_open`).
- The NYSE floor extends its hours, or a `pandas-market-calendars` release lengthens the `NYSE` calendar's session. `ingest.run_calendar` sets `is_early_close` from the session's length, so a 23-hour session would change the flag on every day.

**What it costs.** News released after the close now trades overnight, so more of it lands in the 09:30 open, and a band comparison sees the gap without the path inside it. Events and forward-log rows from 2026-12-07 on come from a market with an overnight session. A comparison across that date splits there.

**Options weighed.**

1. **Store overnight bars in a table of their own**, as ADR 218 did for 5-minute bars. Rejected for now: under 1% of volume at wider spreads, and every reader would need a session filter.
2. **Compute indicators over all 23 hours.** Rejected: bands built on thin overnight prints would move on quotes few act on, and the stored history has no overnight session to match.

Sources:

- Nasdaq, "U.S. Stock Trading Now Runs 23 Hours a Day, Five Days a Week", 2026-12-07: https://www.nasdaq.com/press-release/us-stock-trading-now-runs-23-hours-day-five-days-week-2026-12-07
- SEC staff memo, overnight trading roundtable, 2026: https://www.sec.gov/files/2026_TM_Overnight_Trading_Roundtable_Memo_090926.pdf
- NYSE, "Night Moves: What Trades and When in the Overnight Market": https://www.nyse.com/data-insights/night-moves-what-trades-and-when-in--the-overnight-market

---

## 220. The reliability table publishes the per-signal rate; its interval keeps counting runs

Status: Decided 2026-12-21 (owner). Amends ADR 174's implementation. No
migration. No `config_hash` move. First published by the 2026-12-26 weekly
refit.

**The finding.** ADR 174 calibrates each published field with a
reliability table: bucket the model's raw score, publish the bucket's
realised rate with a Wilson interval on its Kish `n_eff`. The code weighted
the rate with the same cluster weights it used for `n_eff`, so each run of
overlapping signals on one ticker (`cluster_id`) counted once. A run's
length is set by its outcome. A stock that bounces stops touching its band
after one signal, and one that keeps falling fires again:

| 2024-2026 in-trade longs, run of | runs | signals | reached +3% in 5 sessions |
|---|---|---|---|
| 1 signal | 1,980 | 1,980 | 79.2% |
| 2-3 | 3,073 | 7,576 | 63.7% |
| 4-6 | 2,729 | 13,199 | 35.7% |

Position inside a run does not matter (48.3% for the first fire, 49.1% for
the second, 48.7% to 49.2% after). The whole run's length does, and that
length is unknown when a signal fires. Weighting each run once gave the
short, bouncing runs the say of a long falling one: the tables stated
about 55% where published signals reached 49%.

**Measured** in RESULTS 2026-12-21: production's refit at twelve quarterly
anchors, 152 weekly calibrations, raw probabilities identical across arms.
Counting every signal once in the rate took the long-side gap per signal
from +8.1 and +9.8 points (2024-25, 2025-26) to -1.3 and +1.2, and lowered
per-signal Brier in both halves (0.2329 to 0.2269, 0.2390 to 0.2337).
Weighted by run, Brier rose 0.0020 and 0.0037, which is the same disagreement
read from the other side.

**Decision.**

1. Each bucket's rate counts every signal once. Every published signal is a
   signal, and the forward log, the modal's trailing realised rate and a
   reader all count signals.
2. The interval keeps the cluster weights. Signals in one run share one
   price path, so the run stays the unit of evidence; `n_eff`, the Wilson
   interval and invariant 8 are unchanged.
3. Isotonic pooling orders buckets by the published (per-signal) rate.
4. `core.calibration.build_reliability` takes the rate's weights separately
   (`rate_weights`, default: every signal once). Passing the cluster weights
   rebuilds a pre-ADR-220 table, for comparisons only.

**What it does not fix.** About half the level gap: the calibration window
anchors the level to its own six months, and the market's 3% touch rate
swings 37% to 65% month to month. The caveat keeps saying so, and ranking
stays the durable output.

**Consequences.** Every published probability moves, longs down by
several points, from the first refit after merge (the 2026-12-26 weekly;
`--from-artifact` scoring keeps the old tables until then). Predictions
already written keep their values (ADR 195), so the forward log reads the
change as a step at that refit's `model_version`. The caveat is reworded
(owner-approved) in `core.calibration.MODEL_CAVEAT` and `web/lib/format.ts`.
ADR 174's text ("count the realised rate in each") now describes the code
literally.

Tests: `test_calibration.py::TestPerSignalRate` (the rate, the interval,
the old table on request, pooling on the per-signal order).

