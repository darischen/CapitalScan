# Backlog

Work that is understood but deliberately not done, with the reason. An item
leaves this file by being built or by being rejected in an ADR — not by
being forgotten.

Ordered by when it blocks something, not by size.

**Audited 2026-08-24.** Three entries were deleted because they were
finished: the serving store's growth ceiling (closed by moving serving to a
Raspberry Pi and widening `history_years` to 30), `mcap_usd`'s two bad
inputs (ADR 146 for the x1,000 scale class; source-switching for the
ADR-ratio class), and the single-threaded harness (parallelised, 3h58m35s ->
48m21s). The reasoning behind each lives in the ADR that closed it, so
deleting the entry loses nothing.

# HIGHEST PRIORITY

## The Pi must be pulled LAST across a `config_hash` change

Written 2026-09-10 while sequencing the bull-reversal rebuild, before it
could bite.

`cscan poll` resolves config from the Pi's own checkout, so a Pi holding
new code writes events under the **new** hash. `serving_config` still pins
the old one until `cscan db sync-config` and `cscan sync` have run, and
`v_screen_live` filters on `current_setting('capitalscan.default_config_hash')`.
A Pi pulled early therefore writes rows the site cannot see, and **the page
goes blank with every job reporting success** -- the same failure CLAUDE.md
records for an ablation-arm config left on the Pi.

The order is not negotiable:

```
1. config change, then the full rebuild        (research machine)
2. ALTER DATABASE ... SET default_config_hash  (research)
3. cscan sync                                  (ships it, THEN pins it last)
4. cscan db sync-config                        (exit policy; pin again)
5. restart capitalscan-web, verify RENDERED rows
6. only now: git pull on the Pi
```

**Steps 3 and 4 were the other way round here until 2026-09-10**, when
that ordering blanked the live site -- `db sync-config` writes serving's
`serving_config` too, and so does `cscan sync`, which had it as table 5
of 15. Writing the pin before the rows arrive is the outage; it is now
the last table a sync writes. -> `OPERATIONS.md`

**Only steps 4 and 6 are time-constrained, and the distinction is easy to
get wrong.** The rebuild in step 1 writes *research*, which has no live
writer during market hours -- that is the whole point of the poller writing
serving instead. `cscan sync` is the step that writes serving and must not
overlap a live poller session. Steps 1-3 can run any time; step 4 waits for
the 13:00 close, and step 6 waits for step 5.

Recorded because the first pass at this sequencing held the *rebuild* back
for the poller, which costs half a day for no reason.

**The poller runs the day on old code against the generation serving
actually holds**, and picks up the new one after the close. Rushing the Pi
pull to "keep it in sync" is the mistake.

## Open

### Yahoo's split list misses stock dividends, and no check sees a 5% step (found 2026-12-21)

CBSH paid a 5% stock dividend every year, and Yahoo's split list lacks eight
of them; six left a fake ~5% fall in `bars` that stood for up to sixteen
years (repaired 2026-12-21, Closed below). Nothing in the pipeline could
see it: the vendor audit compares against Yahoo, which carries the same
gap, and its seam check never matches a step under 15%; the large-move
validation starts far above 5%; `reconcile_daily_splits` and
`split_looks_unapplied` treat ratios within 0.15 of 1.0 as undecidable.

What found it: each overnight gap set against the median gap of eleven
regional-bank peers. A real 5% dividend left unadjusted reads about -4.8
points; an applied one about 0, with noise near 1 point. Any other ticker
that pays small stock dividends can carry the same steps. A check would
need a peer set per ticker and an independent record of the dividend
(SEC 8-K or the company's own release), because Yahoo's is the record that
failed. Not built.

### Two hourly bars carry a stale vendor print (found 2026-12-08)

FTNT 2025-08-07 (12:30 ET, high 96.58 against a daily high of 75.35) and
SWKS 2025-02-06 (14:30 ET, 87.08 against 67.30). Both are gap-down
sessions, and each bad high equals the prior session's close exactly: a
stale print, not a split. `hourly_split_repair` reads only tickers with a
split pending after their bars, and no factor explains these, so they stay
as stored. The backtest reads them when it orders that day's exits.

### Model research open since Session 26 (2026-09-05)

**2026-09-05. The target was the problem, not the features.** The median
5-day return is unpredictable (SNR 0.100, ceiling +0.281%). `p_touch` --
the same already-fitted peak head, read through
`distributions.exceedance` -- is **calibrated, monotone and skilful**:
AUC 0.607/0.638/0.689/0.771 at the 2/3/5/10% thresholds, Brier skill up to
+9.33%, and `p_touch_3` deciles run 0.284 realised at the bottom to 0.755
at the top against a 0.516 base rate. **No retraining was involved.**

**Session 27 shipped items 1 and 2** (ADR 174 and ADR 175, 2026-09-05).
`cscan predict` fits, calibrates and writes `predictions`;
`handlers.predict` returns a real `Prediction` instead of `NotFound` for
the first time since Phase 5; the screener shows `P(+3%)` with its
interval; and the adverse half now exists as two more heads.

**ADR 175 did not use `events.mae`, and that was the decision.** `mae` is
adverse excursion *until the trade exits*, so `ExitParams` is baked into
it and every sweep of `stop_atr_k` would silently redefine the training
target. `trough_ret_{1,2,3,5,10}d` was added instead as the exact mirror
of `peak_ret_*`, computed from `path.adverse` (already side-adjusted).
Backfill: 489,914 rows in 67s, and peak/trough NULL patterns agree
exactly, so the training population did not change.

**Session 28 (2026-09-06) built the forward log and diagnosed the coverage
failures.** `cscan outcomes` resolves predictions against what actually
happened; 3,482 resolved on the first run. The coverage diagnosis refuted
the market-regime hypothesis and located the real cause. See `RESULTS.md`.

**Next, in cost order:**

Items 1 and 2 closed 2026-09-17: the arm comparisons each ran on a single label state, and `outcomes` now runs nightly (ADR 195, ADR 197). What follows is still open or recorded as refuted.

3. **~~Add market-level trend features~~ -- RUN 2026-09-07, AND IT DOES NOT
   FIX THE TRANSITION.** Index state plus breadth moves the target cell
   0.0778 -> 0.0550 and **triples the error everywhere else** (2023_above
   0.0199 -> 0.0608, heads passing 25/30 -> 16/30). The five index-state
   features do nothing alone (0.0778 -> 0.0771); breadth carried the whole
   gain, and breadth alone leaves the target cell at 0.0715. There is no
   combination here that fixes the transition without losing more than it
   gains. **Do not retry index-state features.** Full numbers in
   `RESULTS.md`.

3b. **~~Ship the two breadth features~~ -- ADOPTED 2026-09-28 as ADR 204** (owner), after the Brier and level test this entry asked for replicated on two seed triples (RESULTS 2026-09-27). Retired 2026-09-24 on a coverage argument; the history below is kept. Original heading: **Ship the two breadth features -- RETIRED 2026-09-24, owner's
   call. Its headline benefit was obsolete one day after it was written.**

   The claim was that `breadth_ma_above` and `breadth_mean_dd` take 30
   heads from 25 passing to **26** and halve the 2023 error (0.0199 ->
   0.0085), with ALL-cell mean abs error 0.0262 -> 0.0225.

   **On 2026-09-08 -- the day after -- the gate was split by task family
   for the first time, and that inverted the priority.** `peak` (every
   `p_touch_*`) is **10/10** and `trough` (every `p_adverse_*`) is
   **10/10**; all four failures are `terminal` heads backing `q05..q95`,
   which ADR 172 has negative out of sample and which nothing displays. The
   base model already sits at 26/30. So 3b buys one more head in the one
   family that reaches no surface, on a metric already maxed out in the two
   families that ship -- against CLAUDE.md's own rule, "fix a displayed
   head before an undisplayed one".

   **It would not touch the thing that is actually wrong.** The live ~5
   point calibration bias is measured on `p_touch_3`, a `peak` head,
   against the forward log. RESULTS 2026-09-08 is explicit that this is "a
   different question from the coverage gate, and still open". Breadth was
   never measured against it.

   **What the scoping found, kept because it is the real cost.** The entry
   said "two columns on `events`, a backfill, and `RAW_FEATURE_COLS`". That
   is incomplete: `cscan breadth` is not in `nightly` (see the item below),
   `breadth_mean_dd` **does not exist** -- only `breadth_ma_above` and
   `breadth_chg_60d` do -- and the live path needs breadth resolved at t-1,
   because the poller writes events during a session whose breadth cannot
   be computed until its indicators are complete.

   **Run 2026-09-27 (RESULTS):** measured against Brier skill and the level gap, breadth gives a small, consistent `p_touch` gain on one seed triple (`p_touch_3` skill 0.0465 -> 0.0496, level gap -5.7 -> -4.2 points, AUC flat). A second seed triple is queued; adoption is in DECISIONS.md Open items.

   **What would revive it:** breadth measured against Brier skill or the
   forward-log bias rather than against coverage. That is a different
   experiment, it is cheap now the forward log is unstalled, and it has
   never been run.

3c. **MEASURED 2026-09-29: the transition is a long-side failure in one
   episode, half of it is the market's next move, and nothing at t-1
   predicts it.** RESULTS 2026-09-29, `scripts/hist/transition-2026-09-29/`.
   On the production model (24 features), the cell is **38 market days,
   58% of its events in January 2022**. Longs there were promised
   `p_touch_3` 64.8% and got 32.7%; `p_adverse_3` 32.9% against 75.0%.
   Shorts in the same cell are within 5 points. A recalibration layer that
   is handed the S&P's actual forward move (an oracle, not a proposal)
   removes about half the long bias (mean |bias| 0.293 -> 0.163); one
   handed t-1 market state makes it worse (0.315), and t-1 state forecasts
   the S&P's next 3-10 days worse than a flat mean out of sample (R^2
   −0.005 to −0.020, 2012-2026). **So capacity and sample are the wrong
   questions: the input that would fix it does not exist at t-1.** The
   other half is not beta and not the Nasdaq (RESULTS 2026-11-03): a
   beta-scaled oracle takes the long bias from 0.155 to 0.146, the Nasdaq's
   move does worse than the S&P's (0.162), so the rest is stock-specific.
   The live long gap in the modal (61.5% stated, 39.0% realised) is not
   this: the S&P sat 5-9% above its 200-day through those 20 sessions.
   **Closed 2026-11-03: the owner chose A, so nothing ships** (DECISIONS.md
   Open items). Nobody knows the market's next move, and a better model
   will not supply it.

   Earlier text, kept: **The transition is still unexplained, and the calibration fix is now
   refuted too.** The model can be told what the market is doing and does
   not convert that into a wider distribution at the top without
   over-widening everywhere. Open questions, none tested: is it capacity,
   too few transition-with-bad-outcome examples, or a real limit?

   **The per-regime calibration layer -- ADR 174's reliability table fitted
   separately above and below the 200-day line -- was MEASURED 2026-09-22
   AND IS WORSE.** One fit, two calibration schemes, both time directions
   on `capitalscan_hist`: mean |bias| 0.0150 -> 0.0185 calibrating on
   2022-23, and 0.0157 -> 0.0237 calibrating on 2024-26. ECE up both times,
   Brier flat, winning 10 of 36 field x cell x direction. The cause is
   sample, not regime: the below-the-line table carries `n_eff` 1,090
   against the pooled 18,353 and triples that cell's bias on its own.
   **Do not retry it**, and note the general form -- any partition of the
   calibration sample must show its gain net of the `n_eff` it costs, in
   both directions. ADR 199, RESULTS 2026-09-22,
   `scripts/hist/regime-calibration-2026-09-22/`.

   **It also does not touch the failing heads**, which is worth stating
   because the numbers read wider than they are. Reliability tables cover
   the six binary published fields only, and those already pass coverage
   10/10 by family. The four failures are `terminal` heads backing
   `q05..q95`. A regime-aware *quantile* adjustment is a different and
   untested thing, and ADR 172 has that fan negative out of sample.

   Measured as a 2x2 with the year held fixed, the regime separates by a
   factor of three within 2022:

   | | SPX above 200-SMA | SPX below 200-SMA |
   |---|---|---|
   | mean abs error, 2022 | **0.0778** | 0.0236 |
   | `terminal_h5_q0.25` | +0.2364 | +0.0713 |
   | `trough_h5_q0.25` | +0.1272 | +0.0055 |

   **The model fails during the transition, not during the bear market.**
   Once the index is clearly below its 200-day average the per-ticker
   features have caught up and coverage is inside tolerance. The failure is
   concentrated where the index is still above its average while the
   decline is underway and every per-ticker feature looks ordinary -- which
   matches 2026-08-25's independent finding that error was +0.118 for
   tickers down 0-5% and +0.039 for tickers down 25%+.

   (Since ADR 204, 2026-09-28: 24 features, with `breadth_ma_above` and
   `breadth_chg_60d` added as market-level.) Of 22 features only three
   were market-level: `vix_close` (a level),
   `spx_ret_1d` (**one day**), `cofire_count` (same-day breadth). Every
   trend feature is per-ticker.

   **The test:** add index-against-its-own-200-SMA, index drawdown from the
   252-day high, and days spent below -10%. One fit. `market_days` already
   holds `spx_close` back to 2004 and `vix_pct_252d` unused.

4. **Give the model decline-regime exposure -- lower priority than item 3
   now.** Still worth testing, but the 2x2 above says the model's problem
   is not that it lacks bear-market rows; it handles established bears
   fine. It lacks the ability to *recognise* one starting.

   **Verified 2026-09-06: `capitalscan_hist` has what is needed.** Events
   back to 2002-01-02 (6.7M rows), bars to 1998, and two declines worse
   than 2022:

   | year | frac above 200-SMA | in-trade events |
   |---|---|---|
   | 2002 | 0.071 | 23,867 |
   | 2008 | **0.000** | 19,808 |
   | 2009 | 0.575 | 14,465 |
   | *(2022, for scale)* | *0.151* | — |

   **But extending the window helps less than it sounds.** 2003-2007 is
   another ~200k mostly-uptrend events that dilute the declines:

   | window | events | frac uptrend |
   |---|---|---|
   | train 2010-2021 | 564,748 | 0.899 |
   | extended 2002-2021 | 809,905 | **0.844** |
   | validate 2022-23 (target) | 75,753 | 0.623 |

   The mix barely moves. **The number that does move is the absolute count
   of decline-regime examples: 57,085 -> 126,252, a 2.2x increase.** If the
   problem is that 57k is too few to fit regime-dependent behaviour, that
   matters more than the fraction. If the problem is the ratio, extending
   will disappoint.

   **2a. ~~Reweight first~~ -- MEASURED 2026-09-06, AND IT MAKES THINGS
   WORSE.** Three arms: base 4/30 heads failing (mean |err| 0.0230), x3
   7/30 (0.0267), balanced 6/30 (0.0311). The four terminal failures *grow*
   monotonically with the multiplier, +0.0737 -> +0.1018 at
   `terminal_h5_q0.25`. The training frame holds only **14,535 decline
   events against 143,403 uptrend**, so balancing needs a 9.82x multiplier
   that collapses the effective sample without adding information. **This
   is evidence for count over ratio. Do not retry it.**

   **Post-mortem, 2026-09-07: the experiment was aimed at the wrong
   rows.** It upweighted events with SPX below its 200-day SMA --
   exactly the rows the model already handles well (mean abs error
   0.0236). It multiplied the easy cases 9.82x and left the hard ones
   (0.0778, above the line) alone. So it was never a test of the regime
   hypothesis, and its failure says nothing about count versus ratio.

   **2a (superseded, kept so it is not retried).** Upweight decline-regime
   events inside the existing window and refit. It costs ~11 minutes
   against ~2 h for a rebuild, and it separates the two explanations: if
   ratio is what matters, reweighting moves coverage; if absolute count is
   what matters, it will not and 2b is required.

   **2b. ~~Rebuild on 2002-2021~~ -- RUN 2026-09-22, AND THE FALSIFIER
   FAILS. Count is refuted too.** Roughly doubling the decline examples
   (57,085 -> 126,252) moved the 2022 start-of-decline cell by 7-10% per
   family and left `trough` at 0.083 against a +/-0.05 tolerance. A second
   run then matched BOTH arms to production's window (train to 2026-03,
   validate 2026-03..2026-09) and the remaining gap collapsed to ~0.002 per
   family, inside seed noise, with skill slightly LOWER for the deeper arm.
   So yesterday's gain was training staleness, not depth. -> RESULTS
   2026-09-22, `scripts/hist/rerun-2026-09-22/`.

   **By this item's own falsifier, that ends the label-shift line**: 2a
   refuted ratio, 2b refutes count, and the text below says if neither moves
   coverage the cause is still unfound. Regime-aware calibration was the
   last idea standing and **it fell on 2026-09-22** (item 3c, ADR 199), so
   nothing on this list is now untested. The cause is unfound and no
   proposal on the table addresses it.

   **Falsifier for both:** coverage errors should shrink toward zero with
   no architecture change. If neither moves them, label shift is wrong too
   and the cause is still unfound. Measured 2026-09-06:
   every coverage failure follows from the label distribution moving
   between train and validate, with each sign forced rather than fitted.

   | quantity | train (2010-21) | validate (2022-23) |
   |---|---|---|
   | `peak_ret_10d` q75 | 0.0539 | 0.0710 (+32%) |
   | `fwd_ret_5d` q50 | 0.00366 | 0.00074 (-80%) |
   | `trough_ret_5d` q25 | -0.0362 | -0.0456 (26% deeper) |

   Train contains no period like it: worst year 2011 at 0.603 of sessions
   above the 200-day SMA against 2022's 0.151, and **2008 (0.000) is
   excluded because `ingest_start` is 2010**. `capitalscan_hist` (11 GB) is
   still on disk, built for exactly this and shelved after being judged
   against a different question -- that negative result does not transfer.

   **Checked 2026-09-10: it holds 2008, and does NOT hold 2000-2001.**
   `events` begin **2002-01-02** (6,749,793 rows to 2026-09-03); `bars`
   reach 1998-09-30 but events do not. So the 2008 decline -- the one this
   item needs, and the year `ingest_start` excludes -- is available, and
   the dot-com decline is only partly so. **A 2002-2021 rebuild is
   therefore possible as specified; a 1999-2021 one is not** without
   re-running events over the existing bars.

   Falsifier unchanged: refit on a window containing those declines and the
   coverage errors should shrink toward zero with no architecture change.
   If they do not, the label-shift story is wrong too.

   **Do NOT spend time on these -- all four are measured and refuted:**
   a market-regime feature (error is the same size above and below the
   200-day line), CRPS grid truncation (0.50% exceeds the top edge, `q0.75`
   sits at bin 9 of 32), volatility scale (`peak_h10_q0.75` misses in both
   2022 and 2023, opposite regimes), and multi-task interference (5/30
   heads fail multi-task, 5/30 fail single-task; shrinkage 4-15%, and
   `trough` is *better* shared). Bin resolution does not separate the
   families either: the q25-q75 body spans 3.7-5.0 bins for all six.

5. **~~Measure `P(stop)`~~ -- MEASURED 2026-09-27 (RESULTS); CLOSED, NOT WIRED (owner, 2026-12-13).** On the forward log the formula states +1.31% per trade against +0.36% realised, half from `p_touch_5`'s level and half from payoff drift; the ranking survives and the probabilities stay the product (RESULTS 2026-12-13). The per-row stop payoff (stop distance plus ~0.55%) is not built either: its only consumer is `expected_net_return`, which nothing calls. Build it with the first caller (owner, 2026-12-13). Earlier: wiring it deferred, low priority (owner, 2026-09-28). 92.3% of trades whose trough crosses the stop exit on it; `p_adverse_3` has no skill at the stop out of sample (AUC 0.496) and points the wrong way across volatility; nothing tested beats the historical stop-rate table by more than +0.4% Brier skill. `expected_net_return` stays unwired; whether to wire it with that table is in DECISIONS.md Open items. Original: **Measure `P(stop)`, which is not `p_adverse_*`.** A trade can reach its
   target before its stop, so the two are not independent and
   `P(stop) != P(trough <= stop)`. The ordering is already in `path`, so
   this is a measurement over existing rows.
   `research.predict.expected_net_return` is written and takes both
   probabilities from its caller so it cannot pretend otherwise; nothing in
   the serving path calls it.

6. **~~Adopt arm D's config~~ -- RE-DERIVED 2026-09-27, NOT ADOPTED (RESULTS).** On the six-head model and the expanding window, arm D moves Brier skill within about ±0.3 points in no consistent direction. Original: **Adopt arm D's config, with a caveat.** Sector-relative features plus
   `net_ret`/`mae` tasks beat base on Brier skill at all three thresholds
   (t3 +5.54% -> +6.22%) and do not interfere, **but AUC is flat**
   (0.6379 -> 0.6411), so it is better calibration rather than new
   predictive power, on one seed-triple each. Re-derive against the
   six-head model; the four-head numbers no longer describe the code.

7. **~~Refit the reliability tables on clean data~~ -- SUPERSEDED by ADR 193,
   recorded 2026-09-27 (owner's correction).** The weekly refit already does
   this. `core/folds.training_window` rolls every week: train from
   `event_start` to today-6mo-10d, calibrate on today-6mo to today-5d, and
   hold the last 5 days out as the forward log. `research/predict.py` fits the
   reliability tables on that rolling validate frame (`expanding=True`, the
   production default), so each refit calibrates on a week's newer labels.
   The forward log stays clean because a prediction keeps its first-written
   number (ADR 195); a label enters training only after it has served as
   forward-log evidence (ADR 179). **Do not refit the tables on `outcomes`**:
   that is the recalibration CLAUDE.md forbids, and nothing here needs it.

   Measured the same day, for the record: ~350 in-population predictions a
   week (211 to 475 since August), 2,314 resolved on the live generation,
   837 pending. The "28,233 windows still open" in the `outcomes` log line
   is mostly cosmetic rows that never resolve by design.

   Original text: **Refit the reliability tables on clean data.** Blocked until the
   forward log has accumulated enough resolved rows. The current intervals
   are fitted on validate and are a lower bound on the true uncertainty.

   **The old estimate here -- "roughly 2026-12 at ~15k events a month" --
   was wrong, and the way it was wrong is worth keeping.** It counted the
   prediction stream, but only the *labelled* population ever resolved:
   `peak_labels` wrote labels for `in_trade` rows while `predict` scored
   `in_trade` and `in_watch` both. Measured 2026-09-23: **8,293 rows had
   ever resolved and the current rate was zero**, with 29,354 predictions
   waiting and 0 resolved on each of four consecutive nights. ADR 200
   widened the label predicate to match path capture, which unblocks 2,767
   immediately and puts `in_watch` on the same footing going forward.
   **Re-estimate from the measured rate after a week of nightlies rather
   than from the prediction count** -- that substitution is what produced a
   date nothing supported.

### Model research open since Session 25 (2026-09-04)

**2026-09-04.** The holdout was spent (ADR 172) and the directional question
turned out to be mis-posed (ADR 173). Priorities, in the user's order:

1. **~~Side-blindness fix~~ — MEASURED, AND IT DOES NOT HELP.** `signal_type`
   is now a feature (23 features, two categoricals) and the A/B is done:
   `terminal_h5_q50` **+0.356% -> +0.111%**, `terminal_h10_q50` **+0.579% ->
   +0.061%**, coverage 17/20 -> 15/20. Both target heads went *down*, and
   the pre-registered prediction failed in the informative direction (peak
   fell more than terminal, the capacity signature rather than the mechanism
   one). Likely redundancy: `bb_pctb` near 0 with a low `k_full` already *is*
   a confluence-low. **The feature is kept anyway** -- free, faithful to the
   strategy, and its absence was a real defect in the spec. **ADR 172's
   retirement of the directional heads is now final.** RESULTS 2026-09-04 §4.

   **The ceiling was 0.281% all along**, computed rather than fitted:
   per-`signal_type` medians from train applied to validate, which is the
   best any predictor using that feature could reach at tau=0.5. Your
   hypothesis IS in the data and correctly ordered -- `confluence_low`
   +0.672%, `confluence_high` +0.226%, longs above shorts -- but the spread
   is 0.446 pp against a 5-day sd of 4.66%, a signal-to-noise ratio of
   **0.096**. **Do not re-open this by adding another directional feature**
   unless it carries information `signal_type` does not; the prize is
   bounded and small. RESULTS 2026-09-04 §5.

   **Why width is predictable and location is not** (§6): the terminal
   family is U-shaped on the holdout -- +7.49 / +0.32 / **−0.72** / +3.22 /
   +13.30 across tau. The model reads the *spread* of the signed return and
   not its *centre*, because volatility is autocorrelated and returns are
   not. **This does not mean the strategy has no edge**: asymmetric exits
   (5% target, ATR x2 stop) turn predictable dispersion into P&L without
   predictable direction.
2. **More history — measured, real, second priority.** RESULTS 2026-09-04
   has the numbers: 2022 coverage error falls 23% (0.0503 -> 0.0385) when
   train starts 2002 instead of 2010. Blocked from reaching production by
   the two data walls below.

**The dispersion model is the shipping checkpoint.** It held out of sample:
+7.71% mean improvement on 79,956 unseen events, coverage 17/20. What must
not ship with it is a directional midpoint -- `terminal_h*_q50` is negative
out of sample as currently specified.

**`capitalscan_hist` (11 GB) still exists — and is now KEEP, not
"drop freely".** Re-inspected 2026-09-10 during a disk cleanup.

Contents, measured rather than remembered:

| table | size | span |
|---|---|---|
| `events` | 5,655 MB | 6,749,793 rows, **2002-01-02 to 2026-09-03** |
| `indicators` | 2,502 MB | |
| `bars` | 1,431 MB | 7,230,415 rows, **1998-09-30 to 2026-09-03** |
| `path` | 1,151 MB | |
| `universe` | 22 MB | 99 quarters |

`config_hash 70b036b3660f21dc`, `crit_mcap` dropped, alembic
`e2c7a94b3d15` (production is `a7c2e9f4b105`, so its schema is stale).

**It answers the check item 2b above asks for.** That item says to confirm
the store holds 2008 and 2000-02 events before re-running anything. It
**holds 2008 and does not hold 2000-2001**: `bars` reach 1998 but `events`
begin 2002-01-02. The 2008 decline, which is the one item 2b actually
needs, is present.

**This line used to say "drop it freely, since `scratchpad/hist/*.sh`
rebuilds it". That is false and was the reason to check.** `scratchpad/`
does not exist, was never tracked in git, and those scripts are gone.
`dropdb capitalscan_hist` is therefore **irreversible** short of
re-deriving the scripts and re-ingesting 28 years of bars.

Nothing references it -- zero hits in code, zero in `.env.local`, no
process connects to it -- so "unused" is true and "disposable" is not.
11 GB against 344 GB free buys an open experiment that is no longer cheap
to reconstruct.

**Re-verified 2026-09-13, workstation Docker volume growth (28 GB -> 40
GB) traced.** Asked because the container volume grew visibly; the growth
is entirely in the live `capitalscan` database (26 GB: `events` 17 GB,
`path` 4.7 GB -- ordinary growth from ingestion and backtest writes, this
week's included) plus ~3.1 GB of `pg_wal`, both expected. `capitalscan_hist`
itself is unchanged: still 11 GB, still frozen (`max(path.computed_at) =
2026-09-04`, no write since), still the only source for the 2002-2021
window item 2b needs. Free space is now 355 GB (was 344 GB). Confirms the
KEEP decision above still holds -- nothing about today's growth touched it.

**Correction, 2026-09-14: "those scripts are gone" was false.** They were
never in the project repo, but they were never deleted either --
`build_events_chunked.sh` and the rest of the `scratchpad/hist/` toolchain
(`build_hist.sh`/`2`/`3`, `build_labels.sh`, `chain.sh`,
`chain_score.sh`/`2`, `score_arms.py`, plus `events_chunks_done.txt`, the
restart marker, and every build/arms/labels log from the original 2026-09-03
to 09-04 run) were sitting untouched in a past Claude Code session's own
temp working directory the whole time -- a location outside the repo that
nobody thought to check because it isn't part of the project. Found by
searching for the literal filename after being asked directly whether a
Claude Code scratchpad could hold it. Copied into the repo at
`scripts/hist/` (2026-09-14) so this stops being true.
`capitalscan_hist` is therefore reconstructable without re-ingesting 28
years of bars from scratch -- the KEEP decision above still holds (it is
still the only *currently populated* source for the 2002-2021 window, and
rebuilding costs real time), but "irreversible" no longer describes the
downside of losing it.

### Bugs found in flight and NOT fixed

- **~~`fetch_membership_changes()` returns a navigation box~~ -- REMOVED
  2026-09-24.** Wikipedia deleted the "Selected changes to the list"
  section, so `tables[1]` became a sector navbox returning 11 rows of
  garbage. Retired per the owner's 2026-09-04 call and ADR 198: the
  universe has expanded past the S&P 500 into NYSE, Nasdaq and ETFs, so an
  S&P-membership-changes scraper is vestigial. Gone now:
  `fetch_membership_changes`, `run_membership`, `UniverseFrozenError`,
  `is_reviewed`, the `cscan membership` command and
  `test_membership_freeze.py`. **`fetch_current_constituents` stays** --
  `run_tickers_refresh` needs it, and nightly never touched the removed
  path. `data/universe_union.csv` stays as the permanent record of the
  2010-2026 union. **The ADR was written 2026-09-21 and the code lived
  three more days**; a decision is not a deletion.

- **~~CLAUDE.md says `cscan indicators` "writes nothing until it
  finishes"~~ -- FIXED 2026-09-24.** Measured 2026-09-04: it writes
  incrementally (270k -> 614k -> 7.2M rows observed mid-run), because
  `run_indicators` moved to per-chunk writes on 2026-08-26. The stale
  warning survived **twenty days** after being recorded here as false,
  which is the part worth keeping: an entry that names a defect in
  another document does not fix it, and nobody re-reads the entry.

- **All model numbers before 2026-09-04 came from unseeded initialisations.**
  `_run` called `module_factory()` *before* `torch.manual_seed(seed)`, so
  seeds controlled only the batch shuffle. Fixed, with cuDNN pinned. **The
  ADR 170 validate figures (17/20 coverage) were measured under the bug and
  a re-run gave 14/20**, so the recorded spread understates run-to-run
  variance. `docs/model_spec_adr170.json` needed re-recording against the
  fixed code -- **done 2026-09-27** (`remeasured_2026_09_27`: 24/30, reproducible).

### Data walls that block the history work

- **`shares_outstanding` starts 2008-12-31** -- the SEC XBRL mandate floor,
  not a fetcher setting (`yahoo_shares_full` carries 181,662 rows with a
  NULL `period_end`: current shares, no history). `crit_mcap` is in
  `required_criteria`, so **nothing before 2009 can ever be `in_trade`** in
  production. The hist store works around this by dropping `crit_mcap`,
  which is why its numbers are internal to that store.

- **The pre-2010 universe is survivorship-biased and the bias runs the wrong
  way.** Lehman, Bear Stearns, Merrill, Wachovia, Fannie, Freddie, Ambac,
  MBIA and CIT are absent from `tickers`; only **18 of 1,561** rows carry a
  `delisted_on`. Training on that 2008 shows a bear market with the zeroes
  removed. **Symbol reuse is a live hazard**: `WM` is Waste Management
  today and was Washington Mutual until 2008.

- **Both walls are cleared by the same purchase** (Norgate ~$70-100/mo,
  Sharadar, or CRSP): historical fundamentals *and* delisted securities.
  The user's decision 2026-09-04 is **free sources only for now**, so this
  stays closed.

- **Tested 2026-09-22 with the free proxy, and it does not justify buying.**
  Re-running the 2010-vs-2002 training-window test on `capitalscan_hist`
  under today's model: adding 2002–2009 cuts the 2022 start-of-decline
  cell's error by only 7–10% per family, leaving `trough` at 0.083 against
  a ±0.05 tolerance. It clearly helps the downside family overall (`trough`
  0.0228 → 0.0146) and **hurts the headline `peak` family in the 2023 bull
  market** (0.0183 → 0.0253). Clean data would sharpen `p_adverse_*`; it
  would not fix the transition. → RESULTS 2026-09-22. The lever for the
  transition is regime-aware, not more years.

### Operational, small

**~~Unchanged `events` rows rewritten on every run~~ -- FIXED 2026-11-18.**
On 2026-11-17 `wivie` held 21.8M events in 22 GB against 13 GB for the
same rows freshly restored on the workstation, about 9 GB of dead tuples,
and the Pi carried 3-4 GB the same way. `VACUUM` marks that space
reusable without returning it, so it stayed. Five writers updated rows to
the values they already held, and a rewritten row is a dead tuple whether
or not it changed. Each now writes only a row whose values move.
Measured on the refreshed workstation copy:

- **`peak_labels`, both families, every nightly** (twice a day): 881,418
  rows each, every run. Guarded with `IS DISTINCT FROM` over the value the
  `SET` assigns, as `fwd_labels` already was: **0 rows**, 65 s against
  158-206 s.
- **The weekly's backtest write**: `ON CONFLICT DO UPDATE` on all ~10.9M
  rows. `run_backtest(skip_unchanged=True)` compares every updatable
  column but `run_id`, so three tickers' 17,116 recomputed rows updated
  **0**, against 17,116. On only for the chunked compute path, whose
  harness reads by `config_hash`. The single-call `cscan backtest` still
  stamps every row, because its harness reads by `run_id`. A skipped row
  keeps the `run_id` of the run that computed the same values.
- **`finalize_cofire`**: all ~10.9M rows each weekly. Guarded: 380,182
  counts had actually moved since the last weekly.
- **`fill_event_sector_and_mcap` and `fill_event_derived_state`**:
  rewrote a row with no source value back to NULL on every run, 952 rows
  per three-ticker run. Both now compute first and write only a gained or
  changed value. Under the skip they scope by ticker rather than
  `run_id`, so a NULL on a skipped row is still retried. Checked by
  blanking one AAPL row's `mcap_usd`, `bb_mid` and `close`: both fills
  restored the exact values.

Tests: `test_skip_unchanged_events.py`. The existing bloat needs `VACUUM
FULL` once (done 2026-11-18).

**~~`nightly` and `weekly` deadlock on `events` when they overlap~~ -- FIXED
2026-11-17 (found the same day).** They take different locks (`nightly.lock` against the
weekly's own), so the Saturday weekly's 12-hour backtest runs beside the
nightly and premarket. On 2026-11-14 that gave four `DeadlockDetected`
failures: `peak_labels` at 06:59, 08:50 and 14:15 PT, and one
`backtest_compute` chunk at 14:53. Nothing was lost. Each nightly's
`peak_labels` succeeded on a later attempt, the failed chunk re-ran `ok`
at 15:22, and the weekly finished (finalize 15:34, refit published 16:42).
The nightly restarts that day came from the stuck sync, which multiplied
the overlap.

**Fix.** `run_job.sh` (and `run_job.ps1`) make the weekly take
`reports/nightly/nightly.lock` as well as its own, for its whole run. It
waits up to 4h30m for a nightly already running, longer than that unit's
`RuntimeMaxSec=4h`, and exits 1 for a retry if the wait runs out. While the
weekly holds it, a nightly or premarket trigger exits 0 at its existing
non-blocking `flock`, and the 19:00 slot or the next day's run catches up
with nothing lost, since `resume-check` sees the slot still open. Chosen
over a deadlock retry in `db_io` because the overlap was the fault: an
overlapping nightly also rewrites labels under the refit and syncs serving
mid-backtest, which a retry would leave in place. Checked on `wivie` with
stub jobs: the weekly waited for a running nightly, a nightly during the
weekly exited 0, a nightly after it ran, and a 1-second wait exited 1.
Tests: `test_weekly_nightly_lock.py`.

**Serving holds rows research does not (compared 2026-11-17).** After the
catch-up sync, research and serving were compared table by table over the
live generation. Serving ships `next_open` and `touch` events and daily
bars only, by design. Within that scope:

- **Fixed on serving the same day.** 13,197 daily bars on 56 tickers that
  research rejected as `flat_zero_volume_bar` (every one has a `reject`
  row in research's `bar_rejects`) were still on serving, because `cscan
  sync` upserts and never deletes. Deleted, saved to
  `~/backups/retire-2026-11-17/serving-rejected-bars.csv.gz` on the Pi.
  155 bars and 155 indicator rows on FLG, HRI, IESC and NLY (2026-08-27
  to 2026-10-22) were on research and never reached serving: older than
  the incremental bound, and `_backfill_tickers` covers only a ticker with
  no rows. Copied across. ORKA's `tickers` row, inactive with no bars or
  events, was on serving only. Deleted.
- **Left as they are.** 352 `touch` events since 2026-09-01 exist only on
  serving: 333 written by the poller (live detections the close did not
  confirm), 19 by research jobs and superseded there since. And 15
  serving-born predictions from 2026-09-11 to 09-16, minted before ADR
  196's id floor, so `pull_live_records` never adopts them. They stay
  serving-only (owner, 2026-11-17, DECISIONS Open items), so a parity
  check expects these two differences.

The cause of the first group recurred: anything research deleted stayed
on serving. **Built 2026-11-18: `sync.prune_serving`**, run inside every
`run_sync` before the `serving_config` write (`--no-prune` skips it). It
deletes on serving by keys research reads from the sync's own snapshot,
never by "what research lacks":

- **`bars` and `indicators`:** daily rows at a `(ticker, ts)` with a
  research `bar_rejects` row of `severity = 'reject'` and no research row
  at that key. An incremental sync reads rejects logged since the last
  `ok` sync minus `SYNC_MODIFIED_OVERLAP`; a full sync reads every reject
  from the cutoff.
- **`events`:** live-generation `next_open`/`touch` rows in a debounce
  slot research rewrote since the last `ok` sync (`modified_at`, the same
  line the incremental events arm ships by), of a `signal_type` research
  does not hold in that slot. So the key set never exceeds what the sync
  itself read. Rows referenced by `predictions`, `signal_reports`,
  `order_intents` or `quotes_live` stay, and so does any row whose
  `run_id` belongs to a `poll` job. With no prior `ok` sync the events
  prune skips.
- **Not pruned: `tickers`.** Research retires a ticker in place (ADR 207)
  and records nothing when one is deleted by hand, so there is no key to
  bound by. The tickers foreign keys are `NO ACTION`, not `CASCADE`, so a
  delete would fail on any ticker serving still has rows for. ORKA-style
  rows stay a hand delete.

The 19 research-written `touch` events above sit in slots no recent write
touched, so the prune leaves them until their slot is rewritten.

**The prune missed every slot research emptied (found 2026-12-06, fixed by
ADR 215).** A slot-by-slot comparison after the 2026-12-05 weekly found
36,621 live-generation events on serving that research does not hold,
in 36,300 slots research holds nothing in and 317 it holds another type in. Most are the split-corrupted
histories the 2026-12-02 rebuilds of APH, MNST, RUSHA, RUSHB, CTVA and
SOXX deleted on research, about 6,700 per ticker. The prune found slots by
`modified_at`, and an emptied slot has no row left to stamp. Research now
records every delete in `events_deleted`, and the prune reads it.
**Done 2026-12-07.** Both stores migrated at 01:08 PT;
`scripts/one_shots/adr215_seed_emptied_slots.sh --write` recorded 36,310
keys (the 36,621 minus 311 poller rows); the 05:30 PT premarket sync
pruned 36,283 in 18m42s. The dry run afterwards reports 29, every one a
`touch` row `quotes_live` references, which the prune keeps by design.
SOXX's April 2020 `bb_lower_touch` rows on serving: 0.

**`/` waits on 3.75 KB of server-components payload per screener row, not on
its queries (measured 2026-11-02).** The queries take ~60 ms. Rendering
costs ~4.3 ms a row on the Pi (loopback: 10 rows 0.14-0.16 s, 40 rows
0.27-0.35 s, 95 rows 0.48-0.62 s). Of the 380 KB raw payload on a 95-row
day, the rows are 357 KB:

- `InferenceCell` receives the whole `ScreenRow`, 1,713 B a row, though
  `InferenceSubject` declares four fields (`ticker`, `signalDate`, `side`,
  `prediction`) and the dialog reads no others. Passing only those saves
  ~856 B a row, ~79 KB a day. Within `prediction`, `bands` is 566 B a row:
  seven horizons the dialog shows only after a click.
- The other ~1.9 KB is the payload's copy of the row's own markup: Signal
  593 B, Bollinger 241 B, Ticker 168 B, Stochastic 145 B, each price cell
  75-95 B.

**Streaming the rows in Suspense batches does not help here, and was
reverted (`53776f5`, `3b19151`).** With gzip on, `pipeToNodeResponse`
waits for `drain` after any write that fills zlib's 16 KB buffer
(`next/dist/server/pipe-readable.js`). The HTML render pauses with it,
while `createFlightDataInjectionTransformStream` keeps queueing payload
scripts. So all 180 payload scripts reached the browser before the first
row's HTML (37 without gzip), and every batch landed in one burst. On the
Pi, row 1 arrived at 924-1,470 ms against 608-695 ms before, and the page
grew from 593 KB to 783 KB. Without gzip the batches do stream (the first
20 rows ~40 ms after row 1, the last 105-131 ms after), but `compress:
false` would send four times the bytes over the Funnel. The lever is a
smaller payload.

**First cut shipped 2026-11-17 (PR #164, `4d4ba2c`).** `compactPrediction`
rounds the dialog's probabilities and bands to six digits and drops
`modelVersion`, which the dialog never reads. Median row payload on the Pi
went from 3,045 B to 2,772 B, 9%. The next lever is the per-row data
labels, about 235 B a row.

**Second cut 2026-11-18 (`perf/screener-payload-labels`): the labels and
the column classes, 316 B a row.** Each row's 13 `<td>`s wrote a constant
`data-label` (for the phone card layout) and a constant `className` into
the payload. `components/ScreenCell.tsx` is a stateless client component
that holds both per column, so a row now carries `"col":"bb"` and its own
values. The HTML is byte for byte what it was, attribute order included.
In `tests/row-payload.test.tsx`'s model of the Flight encoding a row went
from 2,400 B to 2,084 B, 13%; the test fails above 2,150 B. Applied to the
Pi's 2,772 B median that is about 2,456 B, ~30 KB raw off a 95-row day.
Not yet measured on the Pi. What remains per row is mostly the dialog's
`prediction` (bands ~566 B before rounding) and the row's own varying
markup; the constant `type="checkbox" name="ticker"` and the rail cell are
~60 B and the next smallest lever.

**~~`/ticker/X` renders "No indicator history" for 688 active tickers~~ --
FIXED 2026-11-01 (`25f48c8`).** `cscan sync` now ships `bars` and
`indicators` for every ticker, and an incremental pass ships the whole
history of any ticker the target has no rows for (`_backfill_tickers`):
the incremental bound is one date per table, so without that a name
entering scope gets the overlap window and nothing older. The first run
after the change shipped 2,484,669 bars and 2,491,457 indicator rows in
~19 minutes. Afterwards, on serving: **1,435 active tickers with a state
row, up from 784**, and DVA, GXO, HLI, LEG, LGN, CART, LAMR, IREN and GVA
all render a chart and a history. Serving grew to 14.8 GB, 22 GB free on
the card.

**37 active tickers still show the empty state, correctly.** All are
recent listings with 21 to 259 daily bars (SOLS, NAVN, BETA, ...), under
`MIN_BARS_FOR_INDICATORS = 280`, so research holds no indicators for them
either. They render once they pass 280 sessions and the nightly computes
them. Two look odd and were not chased: HUBB and FISV have 57 and 49 bars
from 2026-08-12, which reads like a symbol change splitting their history.

Original entry: serving held no daily bars and no indicators for them, and
`v_ticker_state` needs both, so `state()` returned nothing and the page
fell through to `NoTicker`. Measured on the Pi the same day, every
`is_active` ticker:

| page | bars | indicators | state row | live-config events | tickers |
|---|---|---|---|---|---|
| renders | yes | yes | yes | yes | 784 |
| `NoTicker` | none | none | none | yes | 651 |
| `NoTicker` | none | none | none | none | 37 |

Examples: DVA, GXO, HLI, LEG, LGN, CART, LAMR, IREN, GVA. Nine of twelve
active tickers drawn at random while profiling the page rendered the empty
state.

**The cause, confirmed against research.** `jobs/sync.py::_tables`
shipped `bars` and `indicators` only for tickers with a live-config `universe`
row where `in_trade OR in_watch`. Research held bars for all 692 active
tickers outside that scope and indicators for 655. None of the 688 has one: 643 have universe
rows and every row fails both flags. `events` is not scoped that way, so
serving carries 651 tickers' event history with no price series to draw it
on. The page was built to show such names: `TickerHeader` has an "outside
both universes" tag (ADR 149's third state) and `SEARCH_SQL` says "the
ticker page is where you go to look at a name you are not trading". The
2026-09-03 widening in the same function fixed this for watch names and
left the third state behind.

Both questions this entry left open are answered above: research held the
rows, and they cost the Pi about 2.5M rows in each chart table.

**~~The screener's "newest date" query seq-scans `events` on research~~ --
RESOLVED 2026-11-17: the live test reads serving (owner's call).**
`web/tests/live.test.ts` now sets `DATABASE_URL_MCP` from
`DATABASE_URL_SERVING` when that is set, so it tests the store the site
reads. Research keeps ADR 159's dropped indexes. First run: 19 of 19 pass
against the Pi. The original finding (found 2026-10-13): `web/lib/screen.ts`
`LATEST_DATE_SQL` is `max(signal_date)` over `FEED_DOMAIN`. Measured the
same day with `EXPLAIN ANALYZE`:

| store | plan | time |
|---|---|---|
| Pi serving | `events_feed_watch` | 1.5 ms |
| workstation research | `Seq Scan on events` | 11.8 s (14.2 s with `jit = off`) |
| `wivie` research | `Parallel Seq Scan on events`, 19.1M rows | 27.9 s |

**The indexes are missing on research on purpose.** ADR 159 (2026-08-31)
dropped `events_feed_latest`, `events_feed_watch` and `events_cluster`
there as unused (`idx_scan = 0`), "recreatable from their migrations"
(`b41f8ac9027e`, `e7b3f052c19a`). Serving kept them. So both research
stores report the migrations applied and neither has the index, and
nothing compares the two.

The public site is unaffected: it reads serving. What it costs:

- `web/tests/live.test.ts > attaches cell statistics` runs **23-24 s of a
  30 s budget** on the workstation and times out when anything else
  contends (twice on 2026-10-13). Its own comment still quotes 4,280 ms
  from 2026-09-02. CI skips the block, so nothing red ever shows.
- Any `next dev` or `next start` pointed at research waits 12-28 s for
  `/` before the feed query starts.
- `SPAN_SQL` and `NEIGHBOURS_SQL` share `FEED_DOMAIN` and were not timed
  on research. Expect the same plan.

Not measured: whether an MCP handler on `wivie` reaches the same
predicate.

**Recreating `events_feed_watch` on research reverses part of ADR 159**,
so it is a decision and not a cleanup. The cost side is a partial index
on a 19M-row table that every backtest write maintains. The alternative
is to leave research as is and point the local test at a store that has
the index.

Found while profiling the Pi home page (7.2 s to 0.47 s, migration
`f2a6c84d1b39`). That fix is unrelated: it indexed `signal_reports`.

**~~The ticker range links hang on a local production build~~ -- MOOT
2026-11-02.** Every in-app link is a plain `<a>` now (user's rule: a page
loads the same way however you reach it, guarded by
`web/tests/navigation.test.ts`), so the client router this race lived in is
off the path. The original finding, kept for the record: it is not
our bug (found 2026-10-12, not fixed, no fix planned). On `next start`
against localhost, a click on `5d`/`1m`/`3m`/... on `/ticker/[sym]` does
nothing 4 to 6 times in 12: no URL change, no error, no reload, the browser
idle. It does not reproduce under `next dev`, on the Pi (8 of 8) or on the
public site, and the owner's phone is clean. Measured on Next 15.5.23:

- The server answers in ~25 ms and the payload is complete; every row in it
  resolves. The hang is in the client router.
- It is a race on how fast the **body** arrives. Throttled to 40 KB/s, 12
  of 12 clicks work. Unthrottled, the whole body lands inside ~35 ms and
  about half hang. A 300 ms delay *before* the request leaves changes
  nothing (6 of 12 still hang).
- Only the range links do it. `?all=1` and the back link never hang. The
  range request carries the `refetch` marker: the router reuses the cached
  `/ticker/SYM` entry and fetches the page lazily during render
  (`layout-router.js`), then suspends until a server patch lands.
  `server-patch-reducer.js` drops a patch whose tree does not match and
  returns the old state, which would leave the segment suspended forever.
  **That last step is inferred, not proven** -- the bundle is minified.

Nothing to fix in `RangeSwitch`: it is a plain `<Link>`. A plain `<a>`
would trade the race for a full reload on every click on the real site.
**It starts to matter if serving gets fast enough** to deliver a ticker
page in a few tens of milliseconds (a faster box, a cache in front of the
route). **Re-test after any Next upgrade:** local `next build` and
`next start`, 12 fresh loads of `/ticker/NVDA`, one range click each, all
12 must change the URL. The first guess, slow home-page queries holding
the pool, was wrong: one home render does not slow the ticker route.

**`actions` and `shares` stop repeating per-ticker fetches -- BUILT
2026-09-27 (`fetch_ledger`, migration `c3e7a9d15f40`).** The two steps were
13.7 and 10.1 of a ~55-minute nightly and had never been profiled.
Measured causes: `actions` re-fetched the full history of 286 tickers that
have never split or paid a dividend (no row ever landed, so they looked
new every night), ~9.5 min at the 0.5/s rate limit; `shares` spent ~575 of
its 621 seconds on the Yahoo fallback for ~280 tickers, whose cache key
carries today's date. The ledger records each fetch per `(source, ticker)`;
`actions` skips a ticker's full refetch for 30 days, `shares` its Yahoo
call for 7. On the workstation copy the second `shares` run took **19.8 s**
(277 skipped) against 621 s uncached. **Confirmed in production
2026-09-28:** four nightly-chain runs that day took `actions` 3m28s-3m58s
(was 13m40s) and `shares` 16.9-18.9 s (was 10m09s). CLAUDE.md's budget
updated.

~~**Reserve DHCP leases**~~ — **done 2026-09-01.** All three reserved:
workstation 192.168.1.14, `wivie` 192.168.1.12, the Pi 192.168.1.30. The
addresses are written into configuration (the Pi's `pg_hba.conf`,
connection strings on every end), so a reshuffle would have broken the sync
with an error that reads like an auth failure.

**~~`cscan weekly` and `monthly` are still manual~~ -- SUPERSEDED by the 2026-09-10 cutover.** All three timers run on `wivie` (`systemctl list-timers`, checked 2026-09-27; the 2026-09-26 weekly ran 12h22m on its own). Original text: `cscan weekly` and `monthly` are still manual, and stay that way until
the cutover** (user's decision, 2026-09-01). `nightly` runs from Task
Scheduler on the workstation (13:15 daily, now through
`scripts/run_job.ps1`, which refuses if the resolved config hash is not the
serving one) and the poller from `capitalscan-poller.timer` on the Pi.
Neither `weekly` nor `monthly` has a Windows task and every `runs` row for
them was hand-typed.

**Deliberate rather than pending.** `monthly` is a universe-membership pass
and `weekly` is the backtest plus stats; a sweep is a `weekly` in all but
name, so they have been running whenever research ran. Both will be
`systemctl enable`d on `wivie` at the cutover, where the units already
exist. `scripts/install_schedule.ps1` would register them here and
deliberately has not been run.

**Corrected 2026-11-03:** `monthly` was never a universe pass. ADR 080
planned it for retrain, calibrate and promote, which moved to `weekly`
(ADR 184/185), and no slot ever ran the quarterly evaluation. See "No timer
evaluates a new quarter's universe" under Open.


~~**`core.exits.resolve_exit` builds three pandas Series per forward bar**~~
— **DONE 2026-11-18 (`perf/resolve-exit-arrays`): 4.05-4.28x per call,
output identical.** The 2026-08-29 attempt below made it slower and was reverted.

**Profiled first this time**, cProfile over 4,000 calls on frames shaped the
way `research.backtest` passes them (`ts` kept as a column, a `ticker`
string, so every row is an object Series). Of the call's time:

| where | share |
|---|---:|
| `.iloc`: three Series per bar plus three frame slices per call | 59% |
| `mfe_mae`: a frame slice and four Series operations | 24% |
| `_exit_on_bar`'s own decisions, `_breach` included | 12% |

So the rows were the cost, and `mfe_mae` was the second hypothesis worth
acting on. `_exit_on_bar`'s float conversions were not.

**What changed.** `resolve_exit` reads each column it needs once, as a list,
and passes scalars to `_exit_on_values`, which holds the DESIGN §5.5 order
unchanged. The loop and its first-exit `break` are untouched. Only the
indicator columns `ep` turns on are read, and every cell converts only on
the branch that reads it, as before. `mfe_mae_arrays` reduces the two numpy
arrays already in hand through the same `_excursions` formula `mfe_mae`
uses. It runs only for float64 without NaN, because `Series.max` skips NaN
and `ndarray.max` does not; anything else takes the old frame path.
`_exit_on_bar` stays as a row-shaped wrapper for the unit tests.

**Measured** with `scripts/bench_resolve_exit.py --events 4000`, best of 5
on the workstation, mean holding 2.98 bars, two runs: **5.514s to 1.289s
(4.28x) and 5.457s to 1.348s (4.05x), ~1,370 to ~330 us per call.** The two run in one process on the same
inputs, and the script refuses to time them unless their results match.

**Proven identical** by `tests/property/test_resolve_exit_equivalence.py`,
which freezes the 65f3b8d implementation and compares every `ExitResult`
field exactly (type, value, sign of zero, NaN against NaN only, and the
exception type where the old code raised). Hypothesis drives prices onto
and a sub-tick either side of the stop and target, gapped opens, both
sides, every reason, NaN and `None` cells, missing columns, all three shapes
of `ind_at_entry`, and an indicator frame shorter than the bars. It passed
10,000 cases at `full`. Six deliberate mutations of the new code were run
against it; it caught five, and the sixth (removing the explicit
`IndexError`) is equivalent, since the list access raises the same type.

**End to end is an estimate, not a measurement.** The saving is ~1.06 ms of
CPU per call on the workstation, so ~18 CPU-minutes per million calls and
~2.2 wall-minutes per million at 8 workers; multiply by ~3.5 for `wivie`.
If the 2026-08-28 figure of 7,428 entries per ticker still holds, that is
~7.8s per ticker. Amdahl still bounds it: the backtest's serial tail and
the harness do not move.

The reasoning was that `path_metrics` had the same pattern and vectorising it
paid, so replacing `.iloc[i]` with `to_dict("records")` should too. Measured
on 3,940 real `resolve_exit` calls: **7.24s before, 8.26s after**, with
run-to-run noise around 0.6s. No improvement, possibly a small loss.

**Why the analogy failed.** `path_metrics` scans the *entire* forward window
every call, so building the rows once amortises. `resolve_exit` **breaks on
the first exit** -- mean holding is 4.0 bars of a 5-bar window, and most exits
land on bar 1 or 2. `to_dict("records")` materialises every row in the window
up front, so it builds five dicts to use two. Six cheap `.iloc` calls beat
that.

**The general lesson, which is the part worth keeping:** an optimisation that
pays in a full scan can lose in an early-exit loop, and "same pattern, same
fix" is a hypothesis rather than a conclusion. The profile said
`resolve_exit_for_entry` was 18.8s per ticker; it did not say the Series
construction was the expensive part of it, and I did not check before
rewriting.

`capitalscan/tests/unit/test_exits_row_access.py` is kept: it pins that dicts
and Series produce identical results across every branch of the DESIGN 5.5
order, which is worth having whether or not anyone optimises here again.

**If revisited**, profile inside `resolve_exit` first to find where the 18.8s
actually goes -- `mfe_mae`, the slicing in `resolve_exit_for_entry`, and
`_exit_on_bar`'s float conversions are all untested hypotheses.

*(Answered 2026-11-18, above: the rows and `mfe_mae`, not the float
conversions. The slicing in `resolve_exit_for_entry` sits outside
`resolve_exit`, the benchmark pre-slices, and it remains unmeasured.)*

Superseded text follows.

**`core.exits.resolve_exit` builds three pandas Series per forward bar.**
Measured 2026-08-28 while profiling compute after the `path_metrics`
vectorisation: `resolve_exit_for_entry` is 18.8s per ticker and is a thin
slicer, so the cost is inside `resolve_exit`'s loop, which does

    bar        = window.iloc[i]
    prior_ind  = ind_window.iloc[i - 1] if i > 0 else ind_at_entry
    own_ind    = ind_window.iloc[i]

`max_hold_days` is 5, so that is up to 15 Series per entry and roughly
111,000 per ticker at 7,428 entries. It is the same pattern
`path_metrics` had, tripled.

**The safe version keeps the logic untouched.** `_exit_on_bar` reads its
rows by string key (`bar["open"]`, `high`, `low`, `close`), so plain dicts
built once from numpy columns substitute exactly, at a fraction of the
construction cost. That preserves the pinned DESIGN §5.5 evaluation order
and the early `break`, which a fully vectorised rewrite would not.

**Do not vectorise the loop itself.** It terminates on the first exit and
the order of checks is the specification, not an implementation detail;
`core/exits.py` is the single exit implementation (invariant 2) and is
pinned by the property tests, including `mfe >= realized_return`. Any
change here is test-first per CLAUDE.md.

Expect less than the microbenchmark suggests: `path_metrics` was 11.5-27.5x
faster in isolation and 1.14x end to end. At 18.8s of a ~36s per-ticker
budget the ceiling is real but Amdahl-bounded.

**~~`signal_reports` has no `signal_type`, so `v_screen_live` matches on
`(ticker, signal_date)`~~ -- FIXED 2026-09-28.** Three migrations closed it.
`a4c8d19f6e02` (2026-08-29) added `signal_reports.signal_type`, and the
poller writes it on every report. `b7f3c5d21a94` (2026-09-01) made the
`fired_at` lateral match `r.signal_type IS NULL OR r.signal_type =
e.signal_type`. `e4b7a2c9d160` (2026-09-28, ADR 202) applied the same
predicate to the bear and bull reversal laterals. The 1,831 reports
written before 2026-08-29 keep `signal_type` NULL by design: nothing
records their type, so they use the `(ticker, signal_date)` fallback
match. `jobs/views.py::V_SCREEN_LIVE_DDL` still matched on `event_id`
until 2026-11-18, when it was synced to `e4b7a2c9d160`'s text and pinned
by `test_views_screen_live_matches_migration.py`. History follows.

Original problem: migration `d5e91a7c3b48` had to stop resolving
`fired_at` through `event_id`, because ADR 150's nightly sweep nulls that
column by design. The columns the sweep guarantees are `ticker`, `fired_at`
and `state_json`, and `state_json` carries no signal type, only `ticker`.
A ticker firing two different signal types on the same day gave both
events the **same** `fired_at`. Exact at the time (all 157 linked events
on 2026-08-28 had exactly one report), and far better than the NULL it
replaced, but wrong in principle.

~~**The fix is a `signal_type` column on `signal_reports`**~~ — **built
2026-08-29** (`a4c8d19f6e02`). The column exists on both databases and the
poller writes it from the next session. It is nullable and deliberately not
backfilled: `state_json` carries indicator state but no signal type, and the
events that would have supplied it are the ones ADR 150 deleted, so a guessed
value would be fabrication where NULL is true.

**~~One step remains~~ -- DONE 2026-09-01, recorded 2026-09-25.** Migration
`b7f3c5d21a94` (`screen_live_prefers_signal_type`) made the `fired_at`
lateral match `r.signal_type IS NULL OR r.signal_type = e.signal_type`, and
every later rebuild of the view kept it (checked on `wivie`). 4,383 of 6,214
`signal_reports` rows carry the type, all since 2026-08-31. This entry was
never updated. Original text: `v_screen_live` still resolves `fired_at` by
`(ticker, signal_date)`. It should prefer `signal_type` where the column is
populated and fall back to the match where it is NULL. Deferred because no
row carries the value yet — the view has nothing to prefer until the poller
runs. Worth doing after Monday's session, when real rows exist to test
against.

Superseded text: the fix is a `signal_type` column on `signal_reports`, written by the
poller and matched on in the view. It is a schema change plus a poller
change plus a view change, which is why it is here rather than in that
migration.

**The workstation is 1.58x faster than the Flow X13 laptop, and the laptop
does not throttle.** Measured 2026-08-28 with `scripts/cpu_bench.py`, which
drives the real hot path (`bollinger`, `stochastic`, `atr`, `detect`,
`resolve_exit`) on synthetic bars for ten minutes at 8 workers, both
machines otherwise idle:

| | workstation (3700X, 65W, DDR4-3600) | Flow X13 (5950HS, 35W, LPDDR4X-4266) |
|---|---|---|
| steady | **2.138 units/s** | 1.352 units/s |
| sustain | 1.171 | **1.012** |
| one unit, cold | 3.8s | 5.8s |

Two independent measurements agree: the steady ratio is 1.58 and the cold
single-unit ratio is 1.53.

**The mechanism is power budget, not heat.** The prediction going in was
thermal decay -- a 13-inch chassis giving back its 4.6 GHz boost over a
two-hour arm. That did not happen: `sustain` 1.012 is flat across the whole
run, flatter than the desktop's own 1.171. The laptop is simply slower from
the first bucket, because 35W split eight ways cannot hold the all-core
clocks a 65W desktop does. Zen 3's IPC advantage is real and the power
envelope eats it.

**The laptop's first number was taken before its power plan was fixed, and
the corrected picture is more interesting.** Re-run the same day:

| | steady | plateau 150-480s | final 2 min | decay |
|---|---|---|---|---|
| laptop, before | 1.352 | 1.467 | 1.375 | 0.938 |
| laptop, after | 1.971 | **2.267** | 1.650 | **0.728** |
| workstation | 2.131 | **2.270** | 2.283 | 1.006 |

**At its plateau the laptop equals the workstation exactly** -- 2.267 against
2.270 -- and holds it for five or six minutes before falling 27%. The
workstation never falls. So the thermal decay predicted at the start does
exist; it was invisible in the first run only because the laptop was capped
so low it never got warm. Fixing the power plan traded "slow and flat" for
"fast then decaying", and for a 2h40m arm the floor is what matters. Ten
minutes does not establish the floor -- it was still declining in the last
bucket.

**The benchmark predicted the real workload well, which is worth recording
because it was not obvious it would.** `cpu_bench` deliberately drives
`core/` only, which performs no IO (invariant 1), while a real compute chunk
also reads bars and indicators from Postgres -- over the LAN, for the laptop.
The prediction was 1.58x and the measured chunk times came in at 1.42-1.62x
(workstation 90-97s, laptop 133-152s). The database reads did not dominate.

**One caution learned the hard way.** A dead runner looks exactly like a slow
one: the laptop's first launch was killed when its ssh session closed, and
the stale `runs` row -- `status='running'`, no process behind it -- read as a
chunk taking 361s and counting. That produced a confident "the laptop is 10x
slower on the real workload" which was entirely wrong. Check for a live
process before believing a duration, exactly as the `status='running'` note
in CLAUDE.md says.

**The Pi is 9.1x slower and cannot take even one arm.** Measured the same
way, 2026-08-28, 4 workers (it has 4 cores):

| machine | workers | steady |
|---|---|---|
| workstation 3700X | 8 | **2.138** units/s |
| laptop 5950HS | 8 | 1.352 |
| Raspberry Pi 4 Model B | 4 | **0.234** |

One arm is ~2h40m on the workstation, so ~24h on the Pi -- longer than the
whole rest of the sweep. Handing it a single arm moves the finish from ~17h
to ~24h, because the sweep ends when the *slowest* machine does. Both 5/4/1
and 6/3/1 are strictly worse than 6/4.

The intuition that a third machine is free parallelism is right in general
and wrong here: free only holds while the extra machine finishes inside the
others' runtime. It has 2.4 GB free as well, against 24-ticker chunks that
hold gigabytes on the workstation.

**What that means for splitting a sweep.** The laptop is worth ~63% of a
workstation. Balancing 10 arms gives roughly 6 to the workstation and 4 to
the laptop, for ~16h wall clock against ~27h on the workstation alone. It
needs no Postgres and no data copy -- point `DATABASE_URL_RESEARCH` at the
workstation over the LAN, since arms write disjoint `config_hash` rows and
cannot collide.

**`sustain` measured the wrong thing first, and the fix is the interesting
part.** It compared the last minute against the *first* and reported 1.75 on
a machine that was not throttling at all. `ProcessPoolExecutor` uses spawn
on Windows, so eight workers each pay an interpreter start plus
pandas/numpy imports -- about 90 seconds of ramp, all of it inside the
baseline. Any machine looks like it accelerates against that. The baseline
now excludes `--warmup` (default 120s).

### The coverage gate watches a family the product does not display

Established 2026-09-08 by the seven-year rolling test (`RESULTS.md`), run
twice and identical to four decimals.

Under the shipped configuration, split by task family:

| family | shipped as | heads within 5% |
|---|---|---|
| `peak` | `p_touch_2` / `_3` / `_5` / `_10` | **10/10** |
| `trough` | `p_adverse_3` / `_5` | **10/10** |
| `terminal` | **nothing** | 6/10 |

**All four heads the model fails are `terminal` heads.** The `terminal` head
backs only `q05..q95`, which ADR 172 established is negative out of sample
and which no surface displays. Every probability that reaches a reader comes
from `peak` or `trough`, and both are perfect.

That is the whole coverage failure: five hypotheses, four refutations, ADR
179, and two 22-minute runs chasing a miscalibration in the one family
nobody sees.

**The rule this leaves: weight coverage work by whether a head reaches a
surface.** A head that no view reads is worth fixing only after every head
that is displayed is already right. The aggregate "26/30 heads pass" hides
exactly this, and reading it as a single number is what kept the wrong
target in view for so long — split by family before drawing any conclusion
from it.

**RE-MEASURED 2026-12-21 (RESULTS): it fails at most anchors.** Twelve
quarterly refits, 2024-01 to 2026-10, each scored on its own quarter: 4 to
10 of the ten heads within 0.05, mean 7.0. The upper quantiles sit too low
(q75 and q95 coverage 2.5 to 3.5 points under nominal), so realised returns
land above the fan more often than it says. The 2026-09-27 answer below
rested on one anchor that happened to pass. Still displayed nowhere (ADR
172), so it stays below every displayed head in priority. If the fan ever
reaches a surface, the first thing to test is a per-tau shift fitted on the
calibration window, the quantile version of the reliability table.

**ANSWERED 2026-09-27 (RESULTS):** per-family re-run at T = 2025-09-26 on ADR 193's window. No interference: the six-task model covers all ten `terminal` heads (10/10 in the calibration window, 10/10 out of sample); a `terminal`-only model does worse in window (7/10). The 6/10 was a fixed-split result. Original text:

**Open question this raises and does not answer:** why the `terminal` head
alone is miscalibrated when it shares a trunk with the other two families.
Multi-task interference was tested and refuted earlier, but that test was
pooled across families and this result says pooling is exactly what hides
the signal. Worth re-running per family.

Not urgent. Nothing a reader sees is wrong because of it.

### The shipped probabilities are level-biased, and the sign follows the market

**Updated 2026-09-27: the direction has flipped, and the text below is the
pre-ADR-193 state.** Since ADR 193 (2026-09-10) the isotonic tables are
refit weekly on the six months ending today-5d, not on the 2022-23 split.
Measured on 2,314 resolved in-population forward-log predictions, all from
post-ADR-193 models (created 2026-09-11 to 09-25): mean `p_touch_3`
**0.615**, realised **0.548**, so the shipped level runs **~6.7 points
high**. Ranking holds across quintiles:

| quintile | mean `p_touch_3` | realised |
|---|---:|---:|
| 1 | 0.466 | 0.393 |
| 2 | 0.519 | 0.428 |
| 3 | 0.586 | 0.486 |
| 4 | 0.671 | 0.605 |
| 5 | 0.833 | 0.827 |

The mechanism is the one below with a new anchor: the last six months
touched 3% more often than the weeks these predictions resolved in. The
lesson generalises -- any calibration window anchors the level to its own
base rate, and a rolling one moves the anchor, it does not remove it.
Sample note: 2,314 rows over about two weeks of signals, heavily clustered,
so the effective sample is much smaller; re-measure as the log grows.

**`MODEL_CAVEAT` rewritten 2026-09-27 (owner-approved wording).** It said
the numbers were "anchored to a 43% period" and "ran low", which predated
ADR 193. It now says the model recalibrates weekly on the last six months,
so the level runs high when the market cools and low when it heats up, and
gives the 2026-09-27 measurement. Same change in `web/lib/format.ts` and
the MCP `predict` description.

Original entry (pre-ADR-193):


Measured 2026-09-08 on 4,020 resolved in-population forward-log rows
(`RESULTS.md` has the full table).

Ranking is sound: bucket `p_touch_3` eight ways and the realised rate is
**monotone across all eight**, 41.6% to 87.1%. Nothing crosses.

The level is not: the shipped value falls outside the bucket's **own** 95%
Wilson interval in most bands, always too low. **The exact count depends on
the partition** — six of eight with equal-width buckets, **four of eight**
with the equal-count buckets the shipped page uses, one of which sits 0.3pp
from its edge. `RESULTS.md` 2026-09-09 carries the reconciliation. The
direction is the durable part; the count is not.

The cause is a base rate that will not sit still:

| population | 3% touch rate |
|---|---:|
| train (2010-2021) | 35.1% |
| **validate (2022-2023)** — where ADR 174 fits the isotonic tables | **43.2%** |
| holdout (2024-2026) | 44.1% |
| last twelve months | ~49.5%, ranging **36.5% to 65.0%** |
| forward log (Aug-Sep 2026) | 57.1% |

**The month-to-month swing is larger than the model's entire Brier skill of
0.079.** So the ordering is the durable part of the output and the level is
not: expect understatement in a rising market and overstatement in a falling
one.

**What is ruled out.** ADR 179's rolling window was the obvious fix and is
refuted — it degrades `peak`, which is the family `p_touch_3` comes from.

**What must not be done.** Recalibrating on the forward log would correct the
level and destroy the only clean evidence the project has. ADR 179 forbids
it, and this measurement is why that rule is absolute rather than a default.

**What is shipped instead.** The modal says it in plain terms: "Use these to
rank signals, not as exact odds." Honest, and not a fix.

**Tested 2026-12-21 (RESULTS), and refuted:** a recency-weighted
calibration sample (half-lives 30 and 60 days), a table split on the ADR
176 breadth reading, and a table split by side. Over 152 weekly anchors
none beats production in either half of 2024-2026: recency trades the
average gap for weekly noise, and both splits pay more in sample than they
explain. **What the same run found instead:** about half the long-side gap a
reader sees is how a signal is counted. The table weights each cluster
once, and a cluster is a run of overlapping signals on one ticker; counted
per signal, the long-side gap is +9.0 points against +4.0 per cluster. A
run's length is set by its outcome (a bouncing stock stops firing), so
weighting each run once states the bounces' rate to every signal. **ADR 220
(owner, 2026-12-21): the table now counts every signal once in the rate,
first published by the 2026-12-26 weekly refit.** Re-measure the long-side
level on the forward log a month after it.

**Ideas, before 2026-12-21.** A recency-weighted calibration sample that
still never touches the forward log. Conditioning the reliability table on
a regime feature such as the ADR 176 breadth reading, which is already
computed and already known to separate. Publishing the trailing realised
rate beside the model's number so a reader can see the gap themselves.

**DONE 2026-10-01: VGT added** (owner). The procedure, and the three
things that went wrong, are in OPERATIONS.md, "Adding a ticker by hand".
**DONE 2026-11-03: `cscan add-ticker`** runs the whole procedure for the
named tickers, and `cscan path backfill --tickers` exists. The incremental
sync has shipped a new ticker's full `bars`/`indicators` since 2026-11-01,
so no hand step is left. OPERATIONS.md, "Adding a ticker".

**BUILT 2026-09-30: the forward log resolves nightly (ADR 205).**
`outcomes` had resolved 0 predictions on eight runs because `fwd_ret_5d`
came only from the weekly backtest. `nightly` now fills it from the daily
bars inside the `peak_labels` step, NULL-only. **Confirmed on the first run, 2026-10-01 05:59
premarket: `resolved 436 predictions`.** The count should now move every
night.

**BUILT 2026-09-29: the trailing realised rate.** The inference modal now
shows, for the signal's side, what the model stated on average against how
often +3% was actually reached, over the last 20 resolved signal dates
from the forward log (`web/lib/reliability.ts::recentRealised`; window and
floor in `ServingParams.realised_rate_sessions` / `_min_n_eff`). The
interval is Wilson on a day-clustered effective sample, since same-day
signals share one market move. **First real reading, serving, 2026-08-21
to 09-18: longs stated 61.5%, realised 39.0% (848 signals); shorts 61.5%
against 58.9% (394).** The level bias is almost entirely a long-side
problem, which the pooled "~7 points high" hid. Item 10 (the short book)
and this gap point in opposite directions and are worth reading together.

## Scheduled later

### Broker position sync — intended, and it collides with invariant 7

**Decided 2026-09-26 (owner): build both paths, later.** Not started;
positions will not be added for a while. When they are:

- **A. CSV import first.** `cscan positions import <file>` loads Schwab's
  positions CSV export with `source = 'broker_import'`. No credentials, no
  token, invariant 7 untouched. It needs a new `source` value (ADR 048
  anticipated `user_declared` and `broker_synced` only) and a parser
  mapping Schwab's export columns onto `positions`.
- **B. Live API sync second.** Needs, in this order: an ADR amending
  invariant 7; authentication on the public site before any positions
  page; stored tokens; a weekly re-login and an alert when the token
  lapses; a test that no Schwab order endpoint is referenced anywhere.
  A's parser and column mapping carry over.

**Measured facts about Schwab's API (checked 2026-09-26, recheck at build
time):**

- **There is no read-only access level.** Positions come only with the
  "Accounts and Trading Production" product, which also places orders.
  The other product, "Market Data Production", cannot see an account. So
  the stored key could trade, and "read-only" would be enforced by code
  alone, not by the credential. That is weaker than invariant 7 today and
  is why the order-endpoint test in B is required, not optional.
- **Refresh tokens expire after 7 days and cannot be extended.** Access
  tokens last 30 minutes. After day 7 Schwab rejects the refresh with
  `invalid_client` and a browser login is needed. A nightly sync that
  nobody re-authorises fails on the eighth day.

Sources: schwab-py docs (auth, getting started), Schwab Developer Portal
("How API products are organized").

The original entry follows.


**Owner's intent, 2026-09-25:** hook up the Charles Schwab API later so
`positions` auto-populates from the account instead of being typed by
hand. That is the reason `positions` was kept rather than retired the same
day (see the entry above).

**The seam is already built and the schema needs no change.** ADR 048
point 2: *"`positions` table with a `source` column, valued
`user_declared` now and `broker_synced` later. All exit logic reads
position state from this table."* So this was anticipated from day one and
the column is waiting.

**What is NOT planned, and was unrecorded until now: the credential
conflict.** Invariant 7 reads *"No broker client, no order placement, **no
brokerage credentials**. The absence is the safety property, not a disabled
flag."* A read-only Schwab sync needs OAuth tokens, which are brokerage
credentials. **ADR 048 plans the seam and invariant 7 forbids the key**,
and nothing in the repo noted that the two disagree.

So this is not a "wire it up when convenient" task. It needs an ADR that
amends invariant 7 deliberately, along these lines:

- from *"no credentials exist"* to *"read-only credentials only, and no
  code path capable of placing an order"*
- the strong half stays and becomes **testable rather than asserted**: a
  test that no order-placing endpoint is referenced anywhere in the repo,
  the way `mcp/` is already pinned against importing `sqlalchemy`. The
  guarantee weakens from "we hold no key" to "the key is read-only and the
  code physically cannot trade", which is worth having only if it is
  enforced.
- confirm Schwab actually offers a read-only scope before relying on one.

**Settle authentication BEFORE real holdings land, not after.** The app is
public and unauthenticated by choice at
`https://capitalscan.tail397b3b.ts.net`. Today that is harmless: `positions`
is empty and **nothing in `web/` renders `v_positions`** (checked
2026-09-25). The moment the table holds real positions, any future
positions page publishes the portfolio to anyone with the link. Reordering
that after the fact is much harder than deciding it first.

**The practical unknown is token lifetime, not the API.** An unattended
nightly sync needs a refresh-token story; if Schwab's refresh cycle is
short, re-auth is the part that makes this annoying rather than the
endpoints. Check their current docs rather than any recollection here --
broker APIs move, and the Schwab API is itself the successor to TD
Ameritrade's.

## Closed, refuted or answered — do not reopen

### ~~CBSH's daily history sits on two scales at its stock dividends~~ REPAIRED 2026-12-21 (owner)

Found while closing the split bugs: CBSH read 54.16 on 2026-11-27, then
51.1714 on 11-30. Yahoo listed CBSH's 1.05 of 2026-12-01 on the day of the
12-01 nightly, which wrote 11-30 adjusted, and by the 12-02 premarket had
dropped it: its list now ends at 2025-12-02, its history is unadjusted,
and its 11-30 row is empty (prices NaN, volume 0), the IESC fault. Set
against peer banks, the stored history held the same unadjusted step at
six more ex-dates. The company's own records confirm every dividend (2026
release, Form 8937 for 2015-2025, FY2011 10-K's "18th consecutive").

The owner chose the full repair and the exclusion of every prediction on
the seam. Daily bars before each step divided by 1.05 (5,316 rows),
5-minute bars before 11-30 too (2,369), eight dividends recorded in
`corporate_actions`, 9 predictions excluded, then `add-ticker CBSH --ship`
and the hourly repair. OPERATIONS.md, "CBSH's stock dividends Yahoo never
applied".

### ~~`add-ticker`'s own history fetch has no coverage check~~ FIXED 2026-12-21

`run_bars_daily` treats a window longer than `SPLIT_RECONCILE_DAYS` as a
history fetch (`add-ticker`, `bars --daily --lookback` past 120, the
backfill) and checks it against `bars` before writing
(`ingest.guard_history_write`, `core.vendor_audit.plan_history_write`):

- It starts at each ticker's first stored bar when that is older than the
  window. Fourteen tickers held bars from before `add-ticker`'s 8,500 days.
- Fetched rows Yahoo serves without a split the stored rows apply stay
  unwritten up to that split's ex-date, one `vendor_unadjusted_rows_kept`
  flag per span. ADR 216's comparison, at write time.
- A fetch whose rows would change any stored close's scale (stored rows
  lacking a split, or two or more unexplained days) must return 95% of the
  stored rows after the kept split, or nothing of the ticker is written: a
  `history_refetch_incomplete` flag, `report.held`, and `add-ticker`
  rebuilds nothing. A short fetch that agrees with the store is written.

Read-only on the workstation copy and Yahoo's live series, 2026-12-21:
`add-ticker EMBJ` would keep 5,850 stored rows and write 23; LBRDA keeps
2,679 and writes 277; MSGS (Yahoo serves 109 of 2,828 rows, all agreeing)
writes 109 and is not held; APH's fetch starts 2003-08-25. Tests:
`test_history_fetch_guard.py`, `test_vendor_audit_core.py::TestHistoryWrite`.

The original entry: `refetch_is_complete` guarded the nightly's split
re-fetch only, so a repair run on a degraded vendor day could splice two
scales the way MSGS's did; and Yahoo serves EMBJ's 4-for-1 and LBRDA's
1.067 unadjusted, so `add-ticker EMBJ` would have written the vendor's
closes back over twenty years once the split was 120 days old.

### ~~`hourly_split_repair` cannot fix a day that mixes two scales~~ FIXED 2026-12-21

A day whose high and low name different factors is now matched bar by bar
(`ingest._per_bar_factors`): each bar takes the one factor that puts it
inside the daily range, and a bar two factors fit takes the one its run's
other bars share. The divided day must still land on the daily bar, and a
day given a divisor that misses it is left and counted.

A dry run on the workstation copy found 13 bars on four days still on two
scales, all of which the next nightly's repair settles: PANW 2024-12-05
(six bars at half the daily scale, divided twice for its 2-for-1, beside
one that was not), SNDK 2026-02-02 and 07-10 (four bars at 1/8, divided
twice for its 8-for-1, inside one run), and CBSH 2026-11-27 (three bars at
1/1.05). The repaired SNDK and CBSH bars equal Yahoo's live hourly bars
over the split ratio to the fourth decimal. The count of days "left as
stored" falls with it (RUSHB 56 to 0): days whose bars sat inside the daily
range at 1.0 without reaching its high or low were counted there before.
SITM's 2026-11-27, the day that found it, was repaired by hand on
2026-12-08. Test: `test_hourly_split_repair.py`.

### ~~Capture Yahoo's 5-minute bars on `wivie`~~ BUILT 2026-12-13 (ADR 218)

**Built** in PR #216 and backfilled on `wivie` the same morning: 4,474,645
bars for 1,440 tickers over 41 sessions, 2026-10-15 to 2026-12-11, in
24m47s, 672 MB with its index (OPERATIONS, TIMINGS). The nightly's
`bars_5m` step takes it from here. **Its first fetches, measured:**
5m02s for 110,266 bars on 2026-12-14 and 4m55s for 110,362 on 12-15
(13:15 PT chains), 1,434 tickers a session. The premarket chain tops up
a handful of late bars in about 26 seconds.

**Why now.** Yahoo serves 5-minute bars for the last 60 days and no
longer, so every session not captured within 60 days is gone for good. The
finest intraday series research holds is hourly (Yahoo keeps 730 days).
The poller checks prices every 5 minutes, but `bars_live` keeps one
running bar per ticker per session, overwritten each check: 27,314 rows
over 78 sessions on the Pi, 2026-12-13. Nothing stores the checks.

**Sizing** (owner, 2026-12-13), at the ~208 bytes a row `bars_live`
measures with its index:

| option | rows a day | a year | |
|---|---|---|---|
| keep the poller's 5-minute checks, ~336 polled tickers | 26k | ~1.4 GB | gaps when the Pi misses a check |
| **Yahoo's 5-minute bars, nightly, every active ticker** | **112k** | **~6 GB** | **chosen** |
| Yahoo's 1-minute bars, nightly | 562k | ~29 GB | Yahoo keeps 7 days |

**Decided.**

- A table of its own, `bars_5m`, not rows in `bars`. Research on `wivie`
  reads it in place.
- `wivie` holds the only copy. `cscan sync` never ships it, `cscan backup`
  never copies it, and the workstation refresh dumps it without its rows
  (`--exclude-table-data=bars_5m`, ADR 217).
- **The single-copy risk is accepted.** A session older than 60 days
  cannot be fetched again, so a lost `wivie` disk loses every captured
  session before the last 60 days.

**What Yahoo serves, probed 2026-12-13.**

- A start 59 days back works. A start 60 days back fails: "The requested
  range must be within the last 60 days." A backfill reaches 2026-10-15,
  41 sessions.
- 78 bars a regular session, 09:30 to 15:55 ET, none at 16:00. The half
  day of 2026-11-27 held 42.
- One HTTP request per ticker, about 0.5 s for 59 days.
- **Prices are split-adjusted through the day of the fetch.** SOXX (3:1,
  11-05), SNDK (8:1, 11-20) and SITM (3:1, 12-07) matched the stored daily
  highs and lows at 1.0000 on every day before the ex-date. CBSH's 1.05 of
  12-01 left one day 1.05 high.
- **Volume is not adjusted.** The same days' 5-minute volume summed to
  0.30, 0.11 and 0.30 of the stored daily volume, one over each ratio.
- Zero-volume bars are real price moves, not filler: 17 for AAPL in 41
  sessions, none flat.

### ~~SITM's false 12-07 signal is still in the forward log~~ EXCLUDED 2026-12-08 (owner)

Done on `wivie` at 19:29 PT: `cscan outcomes-exclude 1882834 --reason
split_corrupt_bars`. Event 389590933 stays. Original entry:

Prediction 1882834 (`bb_lower_touch`, `touch`, `p_touch_3` 0.885,
in-population) was scored on 2026-12-07 on an event the unadjusted SITM
history produced and the repaired one does not (OPERATIONS, "SITM's split
re-fetch returned one row"). It resolves around 2026-12-14. ADR 210's
precedent is `cscan outcomes-exclude 1882834 --reason split_corrupt_bars`
on `wivie`; the sync carries it to serving. Its event, 389590933, stays on
both stores with `touch_level` 368.71 and `in_trade` true, because the
prediction references it, as EMBJ's and SNDK's did. The 25 cosmetic SITM
outcomes resolved in the broken window match the pre-break `fwd_ret_5d`
exactly and need nothing.

### ~~MSGS holds a fake 23% fall on 2026-07-17~~ REPAIRED 2026-12-08, with AVB

Repaired by hand with AVB, the same seam found by the audit of every stored
close against Yahoo (OPERATIONS, "Every stored daily close checked against
Yahoo"). Two corrections to the entry below: the audit row is rule
`split_seam_hand_repaired`, and MSGS has 41 predictions, all cosmetic, of
which the 4 dated on or after the 10-27 ex-date were excluded. Original
entry:

The 2026-11-23 split re-fetch (1.328, ex 2026-10-27) wrote 90 adjusted rows
from 2026-07-17 over 2,811 unadjusted ones, because Yahoo's MSGS series
starts there: 387.41 on 07-16, 298.85 on 07-17. Its SMA200 and 52-week
drawdown still span both scales. No re-fetch repairs it. The repair is the
pre-07-17 daily rows divided by 1.328 and volume multiplied, with a
`vendor_split_unadjusted` audit row, then `_rebuild_history` for MSGS.
Display only: MSGS is in neither universe and its 8 predictions since
2026-11-23 are cosmetic.

### ~~Nine tickers stopped trading, were reused or traded OTC~~ RETIRED 2026-12-15 (owner)

Retired by hand on all three stores, the 2026-11-17 way: `is_active =
false`, `delisted_on` the last real session, `last_bar` each store's own
newest daily bar. Every deleted row was saved first to
`~/backups/retire-2026-12-15/` on each store; the owner had those copies
deleted on 2026-12-16, since every row in them was wrong data. No row
was referenced by the forward log, a prediction, a signal report, an order
intent or a live quote.

| ticker | `delisted_on` | what happened |
|---|---|---|
| AES | 2026-12-01 | acquired; the 12-01 bar (15.04, 74,496,917 shares) repeated on 12-03 and 12-04, deleted with their indicators, 2 hourly bars, 1 five-minute bar and 9 events that fired or entered on them |
| TECH | 2026-12-01 | acquired |
| VAL | 2026-11-30 | acquired; the stale report named it on 12-15 |
| BNT | 2026-12-02 | stopped trading |
| OGN | 2026-12-10 | stopped trading |
| CSRA | 2018-04-03 | CSRA Inc. (General Dynamics bought it) keeps its history and its 2018 universe rows. From 2026-08-12 the symbol was the Cohen & Steers Real Assets Active ETF: 88 daily and 226 hourly bars, 146 five-minute bars, 417 events, the 2026-09-30 universe row and a dividend deleted |
| NFX | none | Newfield's history was never stored. Every row was the Corgi NFLX 2x Daily ETF, from 2026-07-07: 113 daily, 144 hourly and 44 five-minute bars deleted, `first_bar` and `last_bar` cleared |
| SBNY | 2026-12-14 | OTC Pink, $0.08 to $0.25. **Data kept** |
| GJS | 2026-12-14 | a Goldman Sachs STRATS trust, about $23,700 a day. **Data kept** |

**SBNY and GJS keep every row** (owner): their 1,935 and 6,628 events stay
in the training statistics, so no measured number moves. Removing them would
need an ADR saying the study holds operating companies plus `ETF_TICKERS`.
Retiring only stops the fetches and keeps them out of future quarters.

`event_cofire` still counts the deleted events on their dates until the
next weekly finalize recomputes it. Research logged the 426 deleted events
in `events_deleted`; serving's were deleted directly.

### ~~INFO is a Harbor ETF, not IHS Markit~~ RETIRED 2026-12-16, rows deleted (owner)

Retired like NFX: inactive, `delisted_on`, `first_bar` and `last_bar` NULL,
every row deleted on all three stores. On `wivie`: 2,718 bars, 546
indicators, 981 `bars_5m`, 2,394 events (all generations, none referenced),
15 universe rows, 2 corporate actions. The workstation, on its 12-11
copy: 2,701 bars, 544 indicators, 2,392 events. The Pi: 546 bars, 546
indicators, 1,198 events, 22 universe rows. The backup taken first was
deleted the same day (owner): every row was the wrong security. The
finding as recorded:

The listing check's first live run named it: Yahoo's INFO is the Harbor
PanAgora Dynamic Large Cap Core ETF (NYSE). IHS Markit, the S&P 500 member
the symbol came from, merged into S&P Global in 2022, and its history was
never stored. Every INFO row on `wivie` is the ETF: 546 daily and 2,172
hourly bars from 2024-10-10, 1,258 live-generation events (2024: 80, 2025:
648, 2026: 530), `in_train` in the eight quarters 2024-12-31 to 2026-09-30,
no predictions. Active, no CIK, no `delisted_on`. The NFX case with a
longer tail. The owner chose deletion: the rows were the wrong security.

### ~~A reused symbol stays active~~ BUILT 2026-12-15: the nightly listing check

CSRA and NFX were ETFs for months under symbols the study holds as
companies, and SBNY traded OTC. Their bars never stopped, so the stale
report could not see them. After the stale report, every nightly asks
Yahoo's batch quote what each active ticker is, about 15 requests and 35
seconds for 1,432 tickers, and reports three kinds of finding: `type`
(Yahoo's `quoteType` is not `EQUITY` outside `ETF_TICKERS`, or not `ETF`
or `INDEX` inside it), `otc` (an over-the-counter venue code) and
`no_quote` (MSGS today). One `runs` row (`job = 'listing_check'`), one
`listing_check:` log line per finding. A report, never an action, and a
failure never fails the nightly. Under 90% of tickers answered fails the
run as a degraded vendor day instead of reporting absences. Logic in
`core/listing_check.py`, thresholds in `ListingCheckParams`, IO in
`jobs/listing_check.py`. What to do when it fires: OPERATIONS.md, "When the
nightly reports a listing finding".

Not caught by it: GJS, a trust Yahoo lists as `EQUITY` on NYSE. A name or
CIK rule would be needed for that, and one case does not justify it.

### Run the vendor audit on a schedule (BUILT 2026-12-09, ADR 216)

The 2026-12-08 audit compared every stored daily close with Yahoo's full
series in 7 minutes of fetching and 40 seconds of comparison, read-only.
**Correction (2026-12-09): the comparison did not find AVB or MSGS.**
Yahoo keeps one AVB row and no MSGS history before 2026-07-17. The second
step found both: one-day moves in the rows Yahoo does not serve, checked
against recorded split ratios. `cscan vendor-audit` runs both steps on the
first Sunday of each month (ADR 216, OPERATIONS). On the workstation's copy
from before the repair it flagged SITM, MSGS and AVB and nothing else in
those six tickers. The first full run on `wivie` (2026-12-09, 7m31s, after
the repair) found 0 findings across 1,462 tickers, with EMBJ, LBRDA and
AVB's 08-14 row under Yahoo's side. The timer's first run is
2027-01-03 03:00 PT.

### ~~Check the 2026-12-05 weekly against ADR 211~~ PASSED 2026-12-06

Finalize wrote `cofire_count` on 6,080,143 rows and restamped 0 events. The
deciding sync, Sunday 2026-12-06 13:15 PT, took 13m53s, and every one of
research's 33,041 `event_cofire` rows matched serving. The nine extra
serving rows it found led to ADR 215. The sync after the 2026-12-12 weekly
took 5m11s (2026-12-13 13:32 PT), and every sync since has taken 3m59s to
4m03s. Original entry:

The first weekly since `event_cofire` shipped. In the weekly journal
(`journalctl -u capitalscan-weekly --since 2026-12-05`) read
`weekly: finalize — cofire_count written on N rows`, then the next
nightly's `sync` row in `runs`. Pass: the sync takes minutes (3.5 to 12
is normal) whatever N is, because a moved count no longer restamps an
event.

### ~~Poller predictions adopted unlinked stay unlinked~~ DECIDED 2026-12-02 (ADR 213)

489 live-generation predictions the Pi wrote are permanently unlinked:
research's own `predict` row claimed each one's event first, and ADR 195
forbids moving it. Cause: a bar revised after the 13:15 fetch means research
writes the slot's event on a later run (DRI, ENIC and XPO on 2026-11-24 were
the night's three `no_slot` rows), and adoption resolved a row once and never
again. **Fixed going forward** (2026-11-28): `nightly` runs
`sync.relink_adopted_predictions` after the pull and before `predict`, over
`ServingParams.relink_lookback_days` (14). It also takes a dangling link and
skips resolved and ADR 210 rows. `scripts/backfill_prediction_event_ids.py`
shares its SQL for older rows. Its dry run that day: 571 examined, 0
linkable, 489 `collision`, 81 `no_slot`, 1 `ambiguous`. **Still open**: the
489 keep research's end-of-day score in the forward log, not the one the
reader saw. Recovering the live number would mean rewriting a recorded
prediction, which needs its own ADR.

**ADR 213, 2026-12-02 (owner).** No rewrite: `forward_log_slot_links`
records each collided live row, the event its slot names and the later
prediction on it; `outcomes` resolves the live row through the link, and
the readers that measure the model skip the later row (`NOT_SUPERSEDED`).
The nightly relink writes links from then on; the existing rows were linked
by one `relink_adopted_predictions(engine, since=None)` after the migration.

### ~~A ticker rebuild leaves the corrupt slots it did not reproduce~~ FIXED 2026-11-28

`cscan add-ticker EMBJ,SNDK` (2026-11-22) rebuilt both histories after the
split repair, and `events` upserts on its slot key, so 30 slots only the
corrupt history produced kept their rows: 26 EMBJ, all `in_trade`, 24
labelled by 11-28, and 4 SNDK. SNDK 2026-11-18 read `atr_14` 158.9 on a $97
close. **Deleted on research and serving on 2026-11-28 (owner)**, 02:42 PT,
during the weekly's backtest and ten hours before its refit. Serving matched
on the slot key, its ids differing (ADR 163). 250 `path` rows cascaded.
Saved first to `~/backups/stale-rebuild-2026-11-28/` on `wivie` and the Pi.
Every prediction referencing one was already excluded (ADR 210).

**Fix.** `add-ticker` now ends with `db_io.drop_unreproduced_events`: the
rebuilt tickers' live-generation rows whose `run_id` belongs to a run that
started before the rebuild, since `run_events` stamps `run_id` on every slot
it writes. A row a signal report, order intent, live quote or unexcluded
prediction references stays. Checked against research in a rolled-back
transaction with the 30 restored: it deleted those 30 and nothing else.
Test: `test_drop_unreproduced_events.py`.

### ~~Daily bars stopped for ROKU and KVUE~~ RETIRED 2026-11-28

Both acquired, not renamed: no other ticker shares KVUE's CIK, ROKU has
none, and each closed on volume far above its average (KVUE 66M on 10-30
against 22M, ROKU 11.5M on 11-06 against 2.5M). Retired by hand on research
and serving as the ten were on 2026-11-17: `is_active = false`,
`delisted_on` the last real session (KVUE 10-30, ROKU 11-06). ROKU's
2026-11-09 bar was a Yahoo placeholder, volume 0 and OHLC all 160.52, so it
was deleted with its indicator row and the one unreferenced `next_open`
event that entered on it. Saved to `~/backups/retire-2026-11-28-*` on both.
LEG and QRVO carry the same placeholder on their last day (BACKLOG
2026-11-17), left as they are.

### ~~A split's rewritten daily history kept its old indicators and events~~ FIXED 2026-12-02

The nightly backtest harness failed `no_lookahead` on 2026-11-30 and 12-01.
The violation was SOXX alone (jc 0.365, j5 0.613; EA, WBD and ROKU passed):
its daily bars were re-fetched for the 3-for-1 of 2026-11-05 while its
indicators before 2026-11-13 stayed on the pre-split scale, so close sat
below the lower band on nearly every bar and 23,574 events fired. A sweep of
every ticker's bb_mid/close found the same on APH and MNST (1.98), RUSHA and
RUSHB (1.548) and CTVA (6.62). `refetch_history_for_new_splits` and
`reconcile_daily_splits` rewrite every bar back to the first; the nightly
recomputes five days. `run_bars_daily` now reports `history_rewritten`, and
the nightly runs `_rebuild_history` for those tickers, the same steps
`add-ticker` runs after its fetch, with indicators from the first stored
bar. The six were rebuilt by hand with `cscan add-ticker` on 2026-12-02
(APH, MNST, RUSHA, RUSHB, CTVA: 10,224 events where ~99,800 stood).
**Closed 2026-12-16 (owner):** 181 predictions scored inside each split's
corrupt window, or on an event the rebuilt history no longer fires, were
excluded (`split_corrupt_bars`; 10 more were already excluded), and the 54
live-generation events the rebuild did not reproduce were deleted without a
backup: APH 4, CTVA 29, MNST 3, RUSHA 3, RUSHB 5, SOXX 10, all dated at
their split seams. Test:
`test_history_rebuild.py`.

**Same day, the hourly repair's agreement check.** HON's 14:30 bar of
2025-02-06 printed a 222.35 high beside ~210; the day-high ratio alone
matched 1/0.9535 and the repair divided the day 3.6% too far (found by
comparing each repaired day's factor with its neighbours against the
2026-11-29 backup: 1 lone day of 3,203, none near 1.0). The high and the low
must now name the same factor, and the written result must agree with daily
on both. The day was restored by hand to 1.0117 (run_id
`hourly_split_repair_manual_20261202_hon`). A dry run of the stricter rule
writes 0 rows and leaves 136 days with a stray print as stored.

### ~~Hourly bars stay unadjusted for a split recorded after them~~ FIXED 2026-11-28

`run_bars_hourly` adjusts at fetch time against the splits `corporate_actions`
holds then, and nothing revisited stored bars. SOXX's 3-for-1 of 2026-11-05
left 497 days of its hourly history at 3.000x its daily bars (not SOXL:
the ratio was exact on every day). 15 tickers carried the gap, CTVA at
6.665x over 540 days. `nightly` now runs `ingest.run_hourly_split_repair`
after `actions`, which scores each stored day against its daily bar with the
fetch path's own detection and writes a day only when the result agrees
within the detection margin. A dry run against research on 2026-11-28
re-adjusted 20,490 bars across 30 tickers, every written day 0.989x to
1.018x. Not run by hand: the weekly backtest was reading hourly bars, so the
first nightly after it, 2026-11-29 13:15 PT, does it. Touch_30m and touch_5m
events priced on the old bars correct at the next weekly.

**The first nightly run failed and the second fix followed, 2026-11-29.**
The upsert left out `bars.source`, and Postgres checks NOT NULL before `ON
CONFLICT` resolves the row (PR #187). Run by hand at 17:16 PT once the
nightly exited: 20,490 bars, 30 tickers, a rerun wrote 0. The line here
said the spin-off tickers "already agree with daily". They did not: a
gap check run apart from the repair found SPGI, CMCSA, HON and LEN 3% to
7% high on 1,034 days, because a ratio near 1.0 never clears the fetch
path's 0.10 margin, which also let an unadjusted 1.057 day pass the
agreement check. DD, HON and PANW carried 50 more days the vendor had
adjusted for one split of two, or the fetch had divided twice. The repair
now snaps each day to the one known factor within
`repair_match_tolerance` (0.005, measured: full-day noise p99 0.0018),
drawn from every subset product of the pending ratios and each one's
reciprocal. A dry run re-adjusted 10,856 bars across CMCSA, DD, HON, J,
LEN, PANW, SCCO and SPGI and left 26 days matching no factor, single
bad hourly bars such as CRWD's 1.037 of 2026-06-04. Residual risk: a
noisy clean day on a ticker with a ratio near 1.01 (SCCO's quarterly
stock dividends) could snap to it, an error under 1%. Test:
`test_hourly_split_repair.py`.

### ~~Two weekly refits never reached the Pi~~ FIXED 2026-11-04

`artifact.fetch` skipped the download when the Pi's file carried the
published `git_sha`, and `model_version` named only the config and the
commit. The 2026-10-10 and 2026-10-24 refits ran at the same commit as the
week before, so the Pi scored the following weeks on the old weights under
the new name: 716 and 570 live predictions (OPERATIONS.md). `fetch` now
compares bytes, and each refit's version ends in its fit time. Test:
`test_refit_identity.py`.

Found while closing "check the first scheduled runs on the ADR 204 model",
deleted the same day: on 2026-09-29 both nightlies ran every step `ok`,
`predict` scored under `adr175-f183b0f5-8528fa5` with 0 dropped, `actions`
took 3m35s and 2m54s and `shares` 18 s and 17 s, and the Pi wrote 260
predictions that week under the new model.

### ~~A symbol change splits or doubles a company's history~~ DONE 2026-11-04 (ADR 207)

The owner chose one symbol per company. `cscan add-ticker SKYD` built SKYD
from 2005-12-05, and EQR and PSKY were retired on all three stores, keeping
the 22 and 30 events predictions reference (OPERATIONS.md). **Still open:**
the seed refresh adds a renamed symbol as a second company with five days of
bars. It should flag a new symbol whose CIK matches a ticker whose bars
stopped, so the next rename is handled the same way and not found by chance.

Original entry:

No ADR covers a symbol change, and the store handled two of them two
different wrong ways:

- **EQR became VMRK** (Equity Residential, now Vivmark Residential) on
  2026-08-17. VMRK holds the full history Yahoo serves under the new
  symbol, identical to EQR's to the bar (2015-06-01 closes 75.02 on both).
  Both rows are `is_active`, so the live generation counts the company
  twice: 9,036 events each through 2026-08-17, 95 `in_trade` and 619
  `in_watch` on `touch` alone. EQR was still evaluated for 2026Q3, on its
  last bar from 2026-08-17, and is on the watch list.
- **PSKY became SKYD** (Paramount Skydance) in October. PSKY holds
  2005-12-05 to 2026-10-16. SKYD holds 23 bars and no indicators, which
  need 280 sessions, so the company has fired nothing since 2026-10-16.
  Yahoo serves SKYD from 2005-12-05, so a plain backfill would double it
  the way VMRK doubles EQR.

**How a new symbol gets its bars.** The seed refresh adds the row, and the
nightly fetches a 5-day window for every ticker (`cli.py`, `start = end -
timedelta(days=5)`). Nothing fetches the history of a ticker that has none;
`cscan add-ticker` does, by hand. Options in DECISIONS.md Open items. After
the decision, the refresh should flag a new symbol that shares a CIK with
one whose bars stopped (share classes share a CIK too, with current bars on
both).

### ~~Notes and debentures were ingested as companies~~ DELETED 2026-11-04 (owner)

Deleted from research, serving and the workstation copy, every row saved
first. CCZ's one signal report and one order intent stay as poller records
(OPERATIONS.md). Original entry:

`nasdaq._NOT_COMMON` excluded preferreds, warrants and units by name, and
named nothing about notes. 21 exchange-traded notes, debentures and
exchangeables of large issuers reached `tickers` through
`run_exchange_expansion`: SOJC, SOJD and SOJE (Southern), DUKB (Duke), TBB
(AT&T), CCZ (Comcast ZONES), CMSA, CMSC and CMSD (CMS), PRS, PFH and PRH
(Prudential), KKRS, BNH, BNJ, BEPJ, BIPH, BIPJ (Brookfield and KKR), SREA
(Sempra), AQNB (Algonquin) and CGABL (Carlyle). `crit_mcap` resolves by
CIK, so each carries its issuer's share count times a ~$25 note price: CCZ
read $137.1B and TBB $129.0B on 2026-09-30. None was ever `in_trade`;
8,110 events reached `in_watch`, and CCZ is on the 2026Q3 watch list.
**The filter is fixed** (2026-11-04, `test_nasdaq_fetch.py`): it now drops
`notes`, `debentures` and `zones` as whole words, which removes 24 rows
from the cached 2026-11-04 listings and no common stock. **The 21 rows
already in `tickers` remain**, with 145,296 events across all generations
and no predictions. Deleting them is the owner's call (DECISIONS.md Open
items). `run_exchange_expansion` has no caller, so nothing re-adds them.

### ~~Three companies held three months of history~~ REPAIRED 2026-11-04

HUBB, FISV and Q are in the committed seed (`data/universe_union.csv`,
2026-08-01), and each held daily bars only from 2026-08-12: 58, 51 and 59.
Yahoo serves 8,013 for HUBB and FISV, from 1995, and 257 for Q, from
2025-10-27. Why the first backfill missed them is not known. `cscan
add-ticker HUBB,FISV,Q` rebuilt them on `wivie` (OPERATIONS.md). Q stays
without indicators until it reaches 280 sessions, about 2026-12-07.
(Checked 2026-12-16: Q has SMA200 rows from early December and 14 events.)
The incremental sync would have shipped their events and kept serving's
three months of chart, because it shipped whole histories only for
tickers serving held no rows for. It now also ships a ticker whose first
row on serving is later than on research (`sync._backfill_tickers`).
The 2026-11-04 premarket sync shipped all three whole, and serving
matches research row for row (OPERATIONS.md).
An audit of all 1,472 active tickers against Yahoo the same day found no
other late start except SKYD (above). Do not re-audit the 40 with fewer
bars than Yahoo: `flat_zero_volume_bar` rejects account for them
(OPERATIONS.md).

### ~~No timer evaluates a new quarter's universe~~ DONE 2026-11-03: `monthly` runs it

The owner chose `monthly` (DECISIONS.md Open items): four evaluations a
year, and membership needs no earnings timing. `cscan monthly` evaluates
the latest completed quarter when the live generation has no rows for it,
then runs `events` from the quarter's last day to today, so those events
carry the new membership. It refuses while another job runs (ADR 060), and
the unit retries hourly, up to 60 times. The first scheduled evaluation is
2027-01-01, for 2026Q4. Test: `test_monthly_universe.py`.

Original entry: ADR 014 makes trade membership quarterly and automatic ("membership changes
on its own with no manual review"), and DESIGN §4.12 lists the `universe`
evaluation as quarterly. No timer ever ran it. ADR 080 planned `monthly` for
retrain, calibrate and promote, which moved to `weekly` (ADR 184/185), so
`monthly` is a no-op and every quarter in `universe` was evaluated by hand.
2026Q3 ended on 2026-09-30 and was evaluated on 2026-11-03, 33 days late
(OPERATIONS.md). The next quarter ends 2026-12-31.

Two places to wire it, **owner's call** (DECISIONS.md Open items):

- **A step in the nightly chain.** After `indicators`, evaluate the latest
  completed quarter when the live generation has no rows for it. The first
  premarket after a quarter ends runs it on freshly fetched bars, and the
  same chain's `events` step stamps the new membership. A failed night
  retries the next night.
- **`monthly` on the 1st.** Matches the original slot. It runs at 03:00,
  before the premarket re-fetches the quarter's last bar, and a failure
  waits a month.

Either way the step must not run while a backtest runs (ADR 060). Until it
is wired, run it by hand after each quarter end (CLAUDE.md, Scheduling).

### ~~Some debounce slots hold two `touch` events~~ FIXED 2026-11-17 (PR #163)

**Cause.** `signal_type` is in the `events` upsert key, so when a slot's
inputs change between runs the next run writes the new type as a new row
and the old one stays. Two ways the inputs change, both found on the live
generation:

- **A bar revised the morning after.** Ids settle the HWM question below:
  `bb_lower_touch` holds id 187,191,373, among the ids the 10-09 runs
  minted, so the 10-09 05:46 `events` run wrote it right after that
  morning's fetch revised the 10-08 close. The "inserted 2026-11-03" reading
  came from min and max ids by `run_id`, which a rerun moves onto old rows.
- **A history re-adjusted.** CTVA's whole series was rescaled on 2026-10-08
  (its 2022-08-15 close now reads 9.24), which reclassified old dates. CTVA
  held 411 of the duplicate slots, back to its first bar in 2019-06, which
  is why the duplicates started in 2019.

**Fix.** `run_events` and `run_backtest` call
`db_io.drop_superseded_slot_events` after each write. It deletes any other
type in a slot the write filled, keyed on `(config_hash, ticker,
signal_date, side, entry_kind)`, and keeps a row a prediction, signal
report, order intent or live quote references.

**Cleanup, 2026-11-17.** Research held 1,782 duplicate slots. In each, the
row from the newest run stayed. 1,743 older rows were deleted (423
`next_open`, 474 `touch`, 423 each `touch_30m` and `touch_5m`), saved to
`~/backups/retire-2026-11-17/stale-slot-events.csv.gz` on `wivie`. 39 stay
because the forward log references them, HWM's `bull_close_below_lower`
among them. No slot had a tie. The workstation got the same keys (1,715
rows, its fork being older). Serving got them after the catch-up sync:
878 rows, the other keys having no row there, saved to
`~/backups/retire-2026-11-17/stale-slot-events-serving.csv.gz` on the Pi.

Original entry:

DESIGN §4.7 allows one event per ticker, per band, per day
(`core.signals.debounce_key`). On the live generation, 168 slots in 2026
hold two `touch` rows with different `signal_type`, 35 to 60 a year in
2019-2025, and none before. Example: HWM on 2026-10-08 holds
`bull_close_below_lower`, written by that day's nightly, and
`bb_lower_touch`, written when `cscan events --lookback 35` re-ran the
window on 2026-11-03. Neither writer deletes, so a row the detector stops
producing stays. Cause not traced. Candidates: a bar revised after the
13:15 fetch, or the backtest keeping a slot `run_events` no longer fills.
Check what the site shows for one of these slots before deciding on a sweep.

**Traced further 2026-11-04, on HWM 2026-10-08.** The stored bar closes at
222.56, two cents above that day's own lower band (222.54), so the
close-confirmed flag reads false and the detector now gives
`bb_lower_touch`. The `bull_close_below_lower` row was written by the
10-08 13:33 nightly and by no run after it: every upsert sets `run_id`,
and that row's never moved. The `bb_lower_touch` row's id falls inside
the 2026-11-03 rerun's range, so that rerun inserted it, though nine
`events` runs covered 10-08 between 10-08 and 10-14, a full-history pass
among them. Why none of them wrote it is the open question. Also, "neither
writer deletes" is incomplete: ADR 150's sweep deletes a session's
unreconciled poller rows (`cli.py`), and `db_io` deletes the events on
dates whose bars are purged.

### ~~Ten tickers stopped trading and stayed active~~ RETIRED 2026-11-17 (found 2026-11-08)

EA, LBRDK, LBRDA, AVB, LEG, CRNX, APGE, QRVO, WBD and ACA stopped trading
between 2026-08-04 and 10-22, and Yahoo agreed on each. None is in the S&P
500 scrape, none shares a CIK with another ticker, so none is a rename (ADR
207's case). **Nothing in the code retires a ticker**: `run_tickers_refresh`
upserts `is_active = true` for current constituents and never sets it false,
so a company acquired after the 08-01 seed stayed active. Each nightly still
fetched all ten, AVB logged 2,590 `close_outside_range` rejects after
08-24, the poller skipped EA and WBD every session as stale, and with
`delisted_on` empty the ingest guard against a reused symbol (the FB and
PCLN case) did not cover them.

**Retired by hand on all three stores (owner, 2026-11-17).** `is_active =
false`, `delisted_on = last_bar` = the last daily bar on research. History
stays, unlike ADR 207's renames, because a delisting is the survivorship
case ADR 035 keeps. Also deleted, saved first to
`~/backups/retire-2026-11-17/` on `wivie` and the Pi: 8 stale daily bars
that only serving held (EA's four after 08-04 all read 209.70, LBRDA and
LBRDK repeat 08-19's close on 08-20 and 08-21) and the 8 indicator rows
computed from them, on research and serving. The nightly reads `WHERE
is_active` (`cli.py:68`), so it no longer fetches them.

**~~Still open: a flag, not a rule.~~ BUILT 2026-11-18.** An active ticker
with no daily bar in more than 10 sessions (`StaleTickerParams.
stale_after_sessions`, counted on `trading_days`) is reported by the
nightly, with a CIK check for a new symbol first (ADR 207): a stale ticker
whose CIK an active ticker with current bars shares is listed first as a
possible symbol change. The step runs after both bar passes and before
`indicators`, prints `stale_tickers:` lines in the nightly log, and writes
one `runs` row (`job = 'stale_tickers'`, `notes` = the count and the first
ten). Logic in `core/stale_tickers.py`, query in `jobs/stale_tickers.py`. It
writes nothing else and a failure never fails the nightly. Retirement stays
manual: a long trading halt looks the same, and a retired ticker is never
fetched again. What to do when it fires: `OPERATIONS.md`, "When the nightly
reports a stale ticker".

### ~~Backups were never built~~ BUILT 2026-11-04 (ADR 206)

`cscan backup`, daily at 16:30 PT on `wivie`, to `~/backups/capitalscan` on the
Pi through a key whose forced command reaches that folder only. The owner
chose the Pi after asking whether the three live copies suffice: they cover
losing one machine, and none is a snapshot. Original entry:

ADR 083 plans a nightly dump and a monthly copy to a GitHub Release. No
job backs up either database. On `wivie` the only dump is a hand copy of
serving's `predictions` and `outcomes` from 2026-09-20. The plan no longer
fits: the research database is 30 GB, and a Release on this public repo
would publish it. What no rerun rebuilds is small: the forward log and
poller records (under 200 MB) and hourly bars older than Yahoo's 730-day
window (262,359 rows, growing daily). Options in DECISIONS.md Open items.

### Session 30 handoff (2026-09-22/23)

Four things shipped, three of them measured rather than reasoned. All three
machines are at `d46ec80`.

**1. `cscan events` is 8.6x faster serial, 16.6x with `--workers`**
(2026-09-22, PR #82). Per-bar pandas overhead: membership re-resolved per
bar, close-confirmed flags assigned through pandas' missing-key insert path
(17.0 s of a 48.6 s profile), and the prior indicator row found by scanning
every date. Byte-identical output on both paths. Nightly's `events` step
went 3.5 -> 2.0 min in the wild. Full entry in *Closed*; timings in
`TIMINGS.md`.

**2. Regime-aware calibration is refuted** (ADR 199, PR #83). Item 3c's
proposal -- fit the reliability table separately above and below the
200-day line -- is **worse in both time directions** (mean |bias| 0.0150 ->
0.0185 and 0.0157 -> 0.0237), winning 10 of 36 field x cell x direction.
The cause is sample, not regime: the thin side carries `n_eff` 1,090
against the pooled 18,353. **Nothing on the 3c list is now untested**, and
the transition remains unexplained with no proposal on the table.

**3. The forward log was stalled and is not any more** (ADR 200, PR #86).
`cscan outcomes` had resolved **0 predictions on four consecutive nights**
with every nightly step reporting `ok`. `peak_labels` wrote labels for
`in_trade` rows; `path_backfill`, which produces the data it reads, prices
`(in_trade OR in_watch)`. One predicate of difference, and 2,767
predictions sat on events with a complete path, an entry price and no
label. Widening it resolved **1,350 on the first run** -- the log went
8,293 -> 9,643, +16% in one command.

**4. The bull close is badged like the bear one** (PR #85). Display only;
both types stay enabled and unchanged in the backend. `DESIGN.md` §11.2.

**What this session is a lesson about, and it happened twice.** Both real
defects were **two places that had to agree, with nothing connecting
them**: the reversal type list (excluded in two components, both naming the
bear side alone) and the label population (`in_trade` against
`(in_trade OR in_watch)`). Neither raised an error, because a job asked for
a narrower population and delivering it exactly is not failing. Both are
now tied together by a shared constant plus a test that names which side
moved -- `web/lib/format.ts::REVERSAL_TYPES` and
`test_label_scope_matches_path.py`.

**Continued 2026-09-24.** ADR 198's code removal landed (three days after
the ADR); the stale `cscan indicators` warning in CLAUDE.md was corrected
after surviving twenty days as a recorded-but-unfixed defect; **item 3b was
retired** as obsolete; and scoping it surfaced that **ADR 176's ranking
gate was never wired to a surface** -- see that item below.

**Open, small, and deliberate:**

- **22,967 unresolved predictions are `cosmetic = true` and will never
  resolve. That is correct.** They sit on events in neither universe
  (ADR 178), which are excluded from `path` on purpose -- 3,609,960 of them
  took `path_capture` from 97 s to over an hour on 2026-09-08. Verified
  2026-09-23: every row in that residual carries the flag. **Do not
  re-raise this as a forward-log gap.**
- **Nightly grows by ~5 minutes.** `peak_labels` goes 3.0 -> ~8 min at the
  widened scope (8m22s measured on the backfill run, which also swept
  history in one pass). Measured total is **49.9-51.0 min** across the last
  six 16-step nights, so expect ~55. Confirm against the 13:15 run before
  quoting it; one measurement is one regime. The dominant costs are
  elsewhere: `actions` 13.7 min and `shares` 10.1 min are half the run.
- **~~Item 7's completion date needs re-deriving~~ -- moot 2026-09-27:**
  item 7 is superseded by ADR 193's weekly rolling calibration (see item 7).
  Original text: **Item 7's completion date needs re-deriving from measured nightlies**,
  not from the prediction count. See that item for why the old estimate was
  wrong.

### Deferred from the slot-keyed adoption review (2026-09-20)

Six minors the branch's reviews found and deliberately did not fix. None
blocks adoption; each says what would make it matter.

1. **~~Nightly's unlinked counts cover the whole floor-scoped frame~~ --
   FIXED 2026-09-25.** `_pull_predictions` drops ids research already holds
   before the remap, so every count describes this pull's new rows. Writes
   are unchanged (`insert_new` skipped those ids anyway). The night before,
   nightly logged 115 unmapped across the whole 540-row selection while
   inserting 125. Original text: **Nightly's unlinked counts cover the whole floor-scoped frame**, not the
   rows written that night, so the 100 legacy adopted rows report
   `collision` or `no_slot` on every nightly forever. Scope the counts to
   rows actually inserted, or date-bound the selection, before anyone learns
   to ignore the line.
2. **~~`slot_side` raises on an unknown `signal_type`~~ -- FIXED 2026-09-27.** Worse than written: since #1 a never-inserted row returns every night, so one bad row would have blocked all adoption forever. `_apply_slot_remap` now leaves such a row unresolved, counted as `no_slot`, with a warning naming the type; an event with an unknown type cannot own a slot. `slot_side` itself still raises, and no side is ever guessed. Original: **`slot_side` raises on an unknown `signal_type`.** With no date bound on
   selection, one bad serving row would fail adoption every night, hidden by
   nightly's broad `except`. Low risk while `core/cells.py` covers every
   `SignalType`; it bites the day a member is added without a side.
3. **~~The test fakes restate the adoption SELECT's columns~~ -- FIXED 2026-09-27.** `sync.SLOT_REMAP_INPUT_COLUMNS` and `SLOT_EVENT_COLUMNS` name them once; the guard, the event SELECT and both test files' fakes build from them. Original: **The test fakes restate the adoption SELECT's columns** in
   `test_pull_predictions.py` and `test_slot_remap.py`, so a column added to
   the real query drifts silently. Derive both from one constant.
4. **~~`_apply_slot_remap`'s input guard omits `event_id`~~ -- FIXED 2026-09-27** (the guard enforces `SLOT_REMAP_INPUT_COLUMNS`, which includes it). Original: **`_apply_slot_remap`'s input guard omits `event_id`**, so a frame missing
   it raises `KeyError` rather than the guard's `ValueError`. Unreachable
   through `SELECT *`.
5. **~~The backfill takes no table lock~~ -- MOOT, measured 2026-09-27.** A dry run against `wivie` found 125 unresolved adopted rows and **0** it could link (81 `no_slot`, 44 `collision`); the script has nothing left to write, so there is no write to race. Sampled `no_slot` rows (ADI, L on 2026-09-25) have no event on either store: an intraday touch the end-of-day pass did not confirm, swept by ADR 150. Original: **The backfill takes no table lock.** A concurrent nightly can race it
   into a unique-index violation; the loser rolls back cleanly and a rerun
   converges. Documented as a run window instead: after a finished nightly,
   before the Pi's 06:45 session.
6. **~~The backfill replays the slot lookup once per unresolved row~~ -- MOOT** for the same reason as #5: 125 rows, one-off, nothing to link. Original: **The backfill replays the slot lookup once per unresolved row** to split
   `no_slot` from `ambiguous`. Fine for ~100 rows once; not for a hot path.

### Command audit, 2026-09-24 — every CLI command checked for a caller

Prompted by `cscan breadth` turning out to be scheduled nowhere. All 49
commands were checked against the three chains, `scripts/`, and the docs.

**One dead command, now removed.** `cscan logs logs-tail` was the last
survivor of the 23 `NotImplementedError` stubs in `Session 0: Scaffold`
(2026-07-31); the other 22 were implemented over the following two months.
Its only live effect was advertising a capability in `--help` that raised
on any invocation.

**It did have an origin, and the origin is why it is safe to delete**
(owner, 2026-09-24): the Session 0 planning asked for *logging everywhere*,
and this command was that requirement's CLI shape. The requirement was then
met properly and somewhere better -- **`runs` holds every job's history in
the database**, queried directly and read by `cscan system-status`, and
`journalctl -u capitalscan-*` holds the process output with following and
time filtering a wrapper would not have had. So the stub is superseded
rather than abandoned: the thing it stood for exists, and nothing was lost
by removing the placeholder. **Deleting an unimplemented stub needs this
check** -- an empty command can be a forgotten requirement rather than dead
code, and the two look identical in the source.

**`cscan positions open/close/list` works and has never been used --
DECIDED 2026-09-25: keep it, and it now has a doc line.** Zero rows in
`positions`; the sibling `order_intents` seam is alive at 1,926 rows.

**What it is for, from ADR 073, which is the argument for keeping it:** the
trade log is *"a second forward record measuring **user decisions** rather
than model predictions, and comparing the two is directly informative about
whether the system helps."* `outcomes` measures the model against what
happened; this would measure **you** against what happened, and the
comparison answers a question neither record answers alone -- when you
overrode the model, were you right? ADR 074 already reserves
`compare_positions` as the tool that joins them.

**Why retiring was rejected on cost, not merit.** `v_positions` reads the
table (`db/schema.sql:1228`), and `test_v_positions_config.py` uses that
view to enforce an **unrelated** invariant -- that `serving_config` matches
live `ExitParams` (ADR 115). Retiring therefore means a migration dropping
a table and a view, amending ADR 048 and ADR 073, and **rehoming a live
test guard that has nothing to do with trade logging**. That is a lot of
moving parts to remove something that costs nothing dormant. Zero rows is a
usage cost -- it needs a trade logged by hand -- not a design fault.

**Five commands are outside every chain and script by design** and stay
that way: `scan`, `preflight`, `backfill`, `validate`,
`verify-indicators`. All are documented research or ops tools.

**No other command writes something nothing reads** -- the `breadth` class
of defect. Every remaining command feeds a chain, backs a surface, or
prints for a human.

**A false positive worth recording, because the method produced it.** The
first pass reported a command registered as `syn` rather than `sync`. That
was the audit script's own bug -- `"sync".rstrip("_cmd")` strips the
trailing `c`, because `rstrip` takes a character *set*. `cscan sync` is
correct and all 52 doc references are right. **Verify a tooling finding
against the tool itself before believing it**, which is the same lesson as
`verify-with-a-different-instrument`.

### ~~ADR 176's ranking gate was built and never wired to anything~~ -- ANSWERED 2026-09-25: dormant by decision

**Closed 2026-11-18.** The gate stays unwired because the forward log refutes
its ranking claim (ADR 176 amendment, below). `core/breadth.py`'s module
docstring now says so first, so the next reader of that file does not take
the gate for pending work. The breadth series keeps running nightly as a
model input (ADR 204). Do not wire the gate without a new measurement.

**Found 2026-09-24 while scoping item 3b, and the staleness is the symptom
rather than the defect.**

`cscan breadth` fills `market_days.breadth_ma_above` and
`breadth_chg_60d`. Measured on `wivie`:

| | |
|---|---|
| newest `breadth_ma_above` | **2026-09-01** |
| newest `market_days` row | 2026-09-23 |
| NULL sessions since January | **17** |

**Why it stopped: nothing ran it.** `cscan breadth` had exactly one
caller -- its own CLI command. It was in no chain: not `nightly`, not
`weekly`, not `monthly`. It updated when someone typed it, and nobody had
since 2026-09-01.

**FIXED 2026-09-24: breadth now runs in `nightly`, after `indicators`.**
Six seconds for the full 5,333-session history against a ~55 minute
nightly, so the cost does not depend on the gate ever being displayed. The
backfill run that day took the column current (latest 0.571, gate open).
**The scheduling half is done. The wiring half is not, on purpose (see
ANSWERED below).**

**Why nobody noticed, which is the part worth keeping.** `ranking_gate_open`
is called from exactly one place: `jobs/breadth.py`, to print a line in that
command's own report. Checked across `handlers/`, `mcp/`, `web/lib`,
`web/components`, `web/app` and the serving views:

- no handler reads it
- no MCP tool reads it
- no serving view has a breadth column
- `InferenceModal.tsx` names the 0.68 threshold **in a code comment**
  explaining why the modal exists. It does not read live breadth; the
  caveat text beside every number is static.

So ADR 176 shipped the classification, `GATE_OPEN_LABEL` /
`GATE_CLOSED_LABEL`, the reader-facing copy in `GATE_CLOSED_DETAIL`, a
sweepable `breadth_rank_floor`, a migration and a test suite -- and the
gate reaches no reader. `core/breadth.py` says the labels live there "so
the web copy, the MCP tool description and the CLI cannot drift apart";
two of those three consumers were never built.

**A column nobody reads does not announce that it stopped updating.** That
is the whole mechanism, and it is the third instance this week of the same
shape: a thing that is correct in isolation, connected to nothing, failing
silently. See also the label population (ADR 200) and the reversal type
list.

**ANSWERED 2026-09-25: the gate stays dormant, and it is not an
oversight any more.** With `cscan breadth` scheduled (2026-09-24) and the
forward log unstalled (ADR 200), the out-of-sample test ADR 176 asked for
became possible for the first time -- and it **refutes the ranking claim**:
AUC 0.6381 above the floor against 0.6108 below, on 9,656 resolved
predictions. Wiring it would print "Ranking unreliable" on days when
ranking is measurably fine. What really splits across 0.68 is the base rate
(0.5587 / 0.4042) and therefore calibration. -> ADR 176 amended,
RESULTS 2026-09-25.

**Kept for the record, because the reasoning was right even though the
conclusion moved.** The original question was:

- **If yes** -- ADR 176's own evidence is strong (AUC 0.6255 below the
  floor against 0.5154 above it, and the low band *inverts* there, so a low
  `p_touch` above the floor is not evidence against a name) -- then wiring
  it and scheduling the job land together, in one change. The staleness
  fixes itself as a side effect.
- **If no**, then ADR 176 is superseded in practice and should say so, and
  `cscan breadth` becomes a research command with no schedule, which is
  what it already is. Write that down rather than leaving a gate that looks
  live in the code and is not.

**Not urgent, and nothing is currently wrong for a reader**: no stale
number is displayed, because no number is displayed. The exposure is that
the next person to read `core/breadth.py` will reasonably assume the gate
is live.

### ~~`exit_reason = 'timeout'` covers two different facts~~ -- FIXED 2026-09-25

`ExitReason.UNFINISHED` (`'unfinished'`) is what `core.exits.resolve_exit`
now returns when the loop falls through on a window shorter than
`max_hold_days`. Fill and return are unchanged. DESIGN §5.5 carries the
rule. Measured on the live generation that day: 7,569 of 2,263,549
timeouts held fewer than five bars.
**Stored rows change when a backtest next rewrites them**: `nightly`
relabels recent events as their windows complete, and the next `weekly`
relabels the historical ones. No migration, because the value is computed
by `core/` and a SQL backfill would be a second exit implementation
(invariant 2). Original entry kept:


**Found 2026-09-08 from a user question about SPG.** A trade closed because
the forward data ran out is labelled `timeout`, identically to one that
held its full `max_hold_days = 5`. SPG shows five consecutive signals all
exiting on 2026-09-04 -- the last bar -- with holding days 1, 2, 3, 4 and 5.
Only the last is a real timeout.

**Measured: 1,455 of 788,718 timeouts have `holding_days < 5`, or 0.18%.**
Small, and worth stating plainly because an earlier note in this session
implied it contaminated `net_ret` broadly. It does not.

But those 1,455 rows carry a return computed over an arbitrarily truncated
window, and they are counted as completed trades in every statistic that
groups by `exit_reason`. A signal from yesterday sits in the same bucket as
one that genuinely ran five sessions.

**The fix is a distinct reason**, `unfinished` or similar, set when the exit
bar is the last available rather than the horizon. It changes no return,
only what the row claims about itself. Cheap, and it makes the count of
"real" timeouts honest.

**Related, already fixed:** the UI said `N/A: awaiting entry` for a
`next_open` event whose following session has not happened. That read as
"not computed yet" when it means the opposite -- the backtest looked and
correctly wrote nothing. Now `N/A: awaiting next open`.

### ~~`sync --incremental` cannot see backwards~~ -- FIXED 2026-09-25, ADR 201

**Built as a trigger-stamped `events.modified_at`** (migration
`e6b3d9a1f472`). The incremental sync now also ships any older event
changed since the previous `ok` sync, whichever job changed it. The
measurement that made it urgent: August signals carried 6,327
`peak_ret_10d` labels on research and 4,025 on serving, because
`peak_labels` writes past the seven-day overlap. **One full `cscan sync`
after deploying heals the rows rewritten before the trigger existed.**
The rule below no longer binds after that. Original entry kept:


**Found 2026-09-08 the hard way.** `_incremental_bounds` computes
`events_from` as `max(signal_date)` **on the serving database**. Serving
already held 2026-09-08, so an incremental sync shipped only events on or
after that date and skipped every earlier row the cosmetic backtest had
rewritten -- and would have skipped them on every future run too.

The symptom was not an error. `cscan sync --incremental` reported
"synced 118,340 rows" and exited 0, while serving sat at **699,402 events
against research's 10,823,948** and 550 predictions pointed at events
serving had never seen. On the page that read as an empty `Inference`
column: 62 of 63 rows showing "no inference".

**The rule: any job that rewrites events with a `signal_date` in the past
needs a full `cscan sync` afterward.** The cosmetic backtest is one.
`--phase finalize` is another -- it rewrote `cofire_count` on 10.8M rows,
almost all of them historical.

**Worth fixing properly rather than remembering.** Options, cheapest first:

1. **Watermark on `computed_at` rather than `signal_date`.** A rewritten
   row gets a new `computed_at`, so the watermark advances with the write
   rather than with the event's date. Needs the column indexed.
2. **Make `run_backtest` and `finalize` record the oldest `signal_date`
   they touched**, and have sync read that.
3. **Warn when the row counts diverge** by more than some factor. Cheapest
   of all and catches every variant, including ones not thought of.

Until one lands, the workaround is a full sync, which is ~14 tables from
the 1996 cutoff.

### Session 29 corrections (2026-09-08)

Five things were stated wrongly during this session and corrected by the
user. They are recorded because each was wrong in a way that would have
shipped:

1. **`in_watch` rows are backtested.** They always were --
   `research/backtest.py` reads both flags from `universe` and writes both,
   and 192,545 watch-only touch events carry entry prices. The "outside
   universe" label was a *display* bug: `v_ticker_events` never exposed
   `in_watch` (fixed, migration `d8c40a5b71e9`). No backtest re-run was
   ever needed.

2. **"N/A: watch universe" was also wrong.** Membership is never the reason
   a result is missing. `entry_date` is: no entry means the window has not
   opened, no exit means it has not closed. AAPL is in the watch universe
   *with* a -4.27% return on 2026-08-31.

3. **Live inference in the poller is NOT superseded by the button.** Both
   ship. The poller and `nightly` populate the column; the button covers
   arbitrary tickers and past dates.

4. **"Not backtested" on TS, RPRX, QCOM, ADM, EXPE, CIEN was a false
   alarm** -- all `in_trade`, all with entry prices, missing only an exit
   because the five-day window opened on 09-03/09-04. `weekly` missed
   nothing.

5. **Stochastic-only signals cannot be touch-backtested, ever.** No band
   level means no fill price. That is structural, not a gap, and no full
   backtest changes it.

**The one real data gap** is 4,407 touch events with neither flag --
outside the universe entirely for that quarter, never backtested. That is
the cosmetic-backtest item, and it is a scoped change to the backtest's
candidate query rather than a re-run.

**Agreed in session 29 (2026-09-08), not yet built.** In build order --
each depends on the one above it.

1. **~~Persist the fitted model and serve it from numpy~~ -- SHIPPED, verified against the code 2026-09-27.** `jobs/artifact.py` saves and publishes the `.npz` artifact and raises `StaleArtifact` on a mismatch; `core/inference.py` runs the numpy forward pass; `weekly` publishes to serving (ADR 185) and the Pi scores with `--serving`. Original text: Persist the fitted model and serve it from numpy. ADR 174 refits
   every run so a fit cannot outlive the feature code that built it. A
   per-ticker button cannot wait 12 minutes, so the artifact has to be
   stored -- but keep the guarantee by stamping it with `git_sha`,
   `config_hash` and a hash of the ordered feature list, and **refusing to
   serve** when any disagrees with the running code. A stale artifact then
   fails loudly instead of scoring the wrong columns.

   **Export weights to `.npz` and do the forward pass in `core/` with
   numpy, not torch.** The model is a 3-layer MLP plus six linear heads --
   ~282k parameters, about 1.1 MB float32 -- and dropout is a no-op at
   inference, so a prediction is nine matmuls and a softmax. That keeps the
   2 GB ARM wheel off the Pi entirely and satisfies invariant 1, since it
   is arithmetic with no IO. Refresh **weekly**; a config change forces a
   refit through the hash check automatically.

2. **~~Rename `p_adverse_*` in the UI~~ -- DONE in PR #66 (`4e9510d`), recorded 2026-09-26.** The labels are side-aware (`web/lib/format.ts`: a short reads "Falls 2% in 5 days" in the signal's direction and "Rises 3% in 5 days" against it), and the modal groups them under "In the signal's direction" and "Against the position". Original entry: **Rename `p_adverse_*` in the UI. "Moves 3% against" did not read
   clearly -- user's words, 2026-09-08.** Shipped as a placeholder in
   `MODEL_FIELD_LABELS`, not as a settled name. It is side-adjusted -- against a short is *up* -- so "falls
   3%" would be wrong half the time and wrong in the expensive direction.
   No better phrasing agreed yet; the current wording ships as a
   placeholder. `MODEL_FIELD_LABELS` in `web/lib/format.ts` is the one
   place to change it.

3. **~~The inference column~~ -- SHIPPED, verified 2026-09-27.** `Screener.tsx` has the `Inference` column (`InferenceCell`, an ellipsis button with no number in the grid) opening `InferenceModal`; the `Str` column is gone. Original text: The inference column. Drop `STR`; tighten the Signal-to-bands gap;
   add an `Inference` column right of `Fired` whose cell is a small square
   with an ellipsis -- no number in the grid, which is what stops a reader
   eyeball-ranking a column the breadth gate says is not rankable. Clicking
   opens a modal with the full distribution, `p_touch_*`, `p_adverse_*`,
   the interval, `n_eff` and the gate tier. **Populated automatically on
   nightly and live poller runs.**

4. **~~Inference on the ticker/graph page~~ -- SHIPPED, verified 2026-09-27.** `PredictButton` ("Predict movement") on `Ticker.tsx` opens the same modal. Original text: Inference on the ticker/graph page, for any searched ticker and any
   past report. Deliberate click rather than automatic. Same panel as the
   modal.

   **This SUPPLEMENTS DESIGN 7.9's live inference, it does not replace
   it** (corrected 2026-09-08). Both ship: the poller and `nightly` run
   inference over their own rows so the `Inference` column is already
   populated when the page loads, and the ticker page adds on-demand
   inference for tickers and dates neither job covered. The button is the
   arbitrary-lookup path, not a substitute for the batch one.

   **This is what makes item 1 mandatory rather than convenient.** The
   poller runs on the Pi. Live inference there means the Pi must score a
   model, and a 2 GB torch wheel on ARM is not the way -- the numpy forward
   pass over exported weights is.

5. **~~`v_screen` still filters `next_open`~~ -- RESOLVED 2026-09-25, B + C.** Migration `f4a9c2e71b58`: the dead prediction columns are gone and the `touch` twin's prediction is exposed under a `touch_` prefix; see DECISIONS.md Open items. Original entry: **`v_screen` still filters `next_open`.** Harmless today -- every real
   query in `screen.ts` reads `v_screen_live` -- but it means the two views
   serve different entry conventions after ADR 177, and the next person to
   query `v_screen` directly will get the superseded model's rows.

   **Measured 2026-09-25, and it needs the owner's call rather than a
   patch.** On `wivie` the view holds 73,123 rows and **zero** carry a
   prediction: its `predictions` join matches `p.entry_kind =
   e.entry_kind`, the view selects `next_open`, and ADR 177 scores `touch`
   only. No handler reads those columns (`handlers/screen.py` takes the
   event and cell columns), so nothing a reader sees is wrong. The fix
   depends on whether `grain="next_open"` survives, which is a product
   decision: see DECISIONS.md, Open items.

6. **~~`breach_depth` should be deleted~~ -- DONE in ADR 177.** Removed
   from `DERIVED_FEATURE_COLS`, the `_breach_depth` function deleted, and
   `TestBreachDepthIsGone` asserts both. `docs/model_spec_adr170.json`
   records why under `features.removed`. **It was also a BUILD.md Phase 6
   deliverable** ("breach-depth features added after the base model
   exists"), which is now **void rather than pending**: the feature cannot
   exist under a touch entry. Worth an ADR note so nobody re-adds a
   look-ahead feature to satisfy a checklist.

**Three loose ends left by session 27**, none blocking:

- **~~`handlers.predict(ticker, as_of)` cannot name a side~~ -- FIXED
  2026-09-25.** Optional `side` argument (handler and MCP tool), filtered
  through the linked event, and the result now carries `side`. Verified on
  the workstation copy: PCG on 2026-08-28 holds a long and a short; with no
  side the handler returned the short silently, and each filter now
  returns its own row. Original text: `predictions`
  keys on `event_id`, because a name can fire a long and a short on one day
  and `p_touch` is directional. The handler takes a ticker and a date, which
  does not identify which, and returns the newest by `(as_of DESC, id DESC)`
  -- deterministic, not correct. Either add an optional `side` argument or
  return both. The screener is unaffected: it joins on the event.
- **~~`clear_predictions` does not clear serving~~ -- FIXED 2026-09-25.**
  `cscan predict --clear` now clears both stores, running every check on
  both before deleting from either. It refuses when serving holds Pi-born
  predictions research has not adopted (the only copy), whatever
  `drop_outcomes` says. Checked read-only that night: all 540 Pi-born
  live-generation predictions on serving were already on research.
  Original text: The foreign-key half was
  fixed 2026-09-08: it now refuses when predictions have resolved outcomes
  and names how many, instead of raising a raw `ForeignKeyViolation` the
  CLI swallowed. `drop_outcomes=True` is the deliberate override. **The
  serving half is still open**: `sync` copies `predictions` keyed on `id`,
  so clearing research and re-running produces new ids for the same event
  and the unique index on the serving side rejects them. Either clear both
  or teach `sync` to delete-then-copy for this table.

- **~~`cscan predict` is not in `nightly`, deliberately~~ -- REVERSED by the
  session-29 plan.** It has to be, and so does the poller: the `Inference`
  column is specified to be populated on load, which means both jobs score
  their own rows. What made it a workstation job was the 2 GB torch wheel
  and a 12-minute refit -- both of which the numpy weight export (item 1)
  removes. `nightly` will load a 1.1 MB artifact and do a forward pass, not
  fit anything.

- **~~Watch-universe rows never get a prediction~~ -- SHIPPED as ADR 183, verified 2026-09-27.** `in_watch` rows are scored with `cosmetic = true`, and the modal replaces the normal caveat with "Reference only. This name is outside the trade universe." (`web/lib/format.ts`). Original text: Watch-universe rows never get a prediction, and that is no longer
  what is wanted.** `build_serving_frame` filters `in_trade`, so watch rows
  carry no `p_touch`. The session-29 plan wants them scored for display:
  they are already fully backtested -- AAPL sits in the watch universe with
  a real -4.27% on 2026-08-31 -- and ADR 122 withholds them from
  *statistics*, not from the page. **Scoring them is still extrapolation**:
  the model trains on `in_trade` only, and a name below its SMA200 is a
  different population. So the number is displayable but must be marked as
  out-of-population, not presented as equivalent.

- **~~`p_touch_2/5/10` are written but only `p_touch_3` is displayed~~ --
  addressed by the session-29 modal.** All six fields plus the quantile
  fan, the interval, `n_eff` and the gate tier go in the modal; the grid
  cell is a button with no number, which is what stops a reader
  eyeball-ranking a column the breadth gate says is not rankable.

- **The signal times the market; it does not select stocks.**
  Cross-sectional demeaning collapses SNR from 0.100 to **0.024** and the
  ceiling from +0.281% to +0.003%, because the signal *is* the shared
  market move. **It cannot be run market-neutral.**
- **Relative weakness is momentum, not reversion.** A name doing much worse
  than its sector has `net_ret` **−0.165%**; one holding up has **+0.166%**,
  monotone across quintiles. "Everyone is down but this one is down more"
  is a reason to avoid, not to buy.
- **The short book loses money**: `net_ret` −0.175% over 101,153 short
  events against +0.233% over 62,271 longs, with stops firing at the same
  rate (0.219 vs 0.215) but targets at half (0.116 vs 0.198). A strategy
  question, measurable independently of any model.
  **MEASURED 2026-09-29: it loses to market drift, not to its signal.**
  On 91,413 exited in-trade touch shorts (live generation), the S&P rose
  0.315% on average across each hold; strip that out with a beta-1 hedge
  and the short book earns **+0.168%** [+0.117, +0.218], day-clustered.
  93% of shorts fire with the S&P above its 200-day. `bear_close_above_upper`
  alone makes **+0.471%** net; `bb_upper_touch` loses 0.260%. Costs match
  the long side. Options A-D for the owner are in DECISIONS.md Open items;
  every one but D moves `config_hash`. RESULTS 2026-09-29.
  **DECIDED 2026-09-30, owner: D. Shorts stay as they are and the drift is
  documented.** The owner's question was whether a better sell time would
  rescue them. Swept 2026-09-30 over 180 exits on the stored paths: the
  best is break-even (−0.010%, 1 ATR stop, 1 day), every extra day held
  costs about 0.03%, and `bear_close_above_upper` is the only short entry
  that wins under any exit. So the exit is not the problem; the entries
  are. **The same sweep says longs are sold too early**: 10 days with no
  target makes +0.65% a trade against +0.22% now, and the pre-2019 choice
  holds from 2019 on. **Measured 2026-10-01 with two real backtest arms,
  and the reading was too strong:** longs earn 0.070% per day held under
  the current exit and under both 10-day arms, so the larger return per
  trade is only more days in the trade. DECISIONS.md Open items, lean:
  leave the exit alone. RESULTS 2026-09-30,
  `scripts/hist/exit-sweep-2026-09-30/`.

### Deferred by the 2026-09-04 pivot

**Both entries here shipped and are deleted.** The dispersion model
reached the site as `p_touch` (ADR 174), and the calibration caveat is
`core.calibration.MODEL_CAVEAT`, written into every `predictions` row
and rendered on the screener. The coverage-decay figures it carried
(2024 0.0182, 2025 0.0311, 2026 0.0480) live on in that constant.

- **~~Re-measure the ADR 170 baseline under the seeding fix~~ -- DONE 2026-09-27.** Fixed splits, seeded, six heads: 24/30 coverage (peak 9/10, terminal 5/10, trough 10/10), beats constant 28/30, +8.351%, identical across two runs. Recorded in `model_spec_adr170.json` under `remeasured_2026_09_27`.

### A serial `n_eff` — **DONE 2026-11-18, ADR 209**

**Built.** `cell_stats` counts every fire and takes its interval from a
month x `cluster_id` robust variance, inflated by a placebo factor. The
notes below are the history: scoped as ADR 166, validated 2026-11-18, and
it diverged.

**Validation run 2026-11-18 (RESULTS).** The shipped intervals are 5-8x
wider than a two-way cluster-robust variance supports, at every time block
from a single date to a quarter, because `k_bar = mean(cofire_count)`
counts every ticker in the generation firing that signal type that day
(~170) where a cell's own events share a date with ~4-7. Shipped
suppression: 40/64 train and 64/64 validate cell-targets; robust: 0-3.
**Owner decision open in DECISIONS (closed 2026-11-18 by ADR 209, above):** whether to adopt ADR 166 (a migration
touching `cell_stats`, the handlers and serving views) and re-test ADR
112's correction on the new intervals. The cheap prerequisite below was
already done on 2026-09-02 (RESULTS, "Cluster size is real and almost
entirely hindsight"); this entry kept calling it pending.


**Ordering (user's decision, 2026-09-02): Phase 6 first, this after the
move.** It changes what a stored `cell_stats` column means and
`cell_stats`, `handlers/` and the serving views all read it — a
schema-adjacent change is the wrong thing to have in flight while the
research machine is relocating. It blocks nothing in Phase 6.

**The design shifted once it was measured.** The work was scoped as "add a
serial correction to match the cross-sectional one". The measurements say
the serial axis is the *tighter* of the two — cluster size caps at 6 under
`max_hold_days = 5`, CV 0.46 — while the axis already corrected runs 1 to
185 with CV 0.85 and is collapsed to `k_bar = mean(cofire_count)`. So the
heterogeneity problem is in what ships, not in what is missing, and the
answer is one estimator covering both axes rather than a second scalar.

ADR 166 has the full case, the two rejected alternatives, and the free
validation that decides it (cluster-robust intervals on every fire against
today's cluster-head intervals — agreement retires the filter with
evidence, divergence means one is wrong).

**One cheap prerequisite, worth doing before Phase 6 builds on it.** The
2026-08-29 cluster-size finding — a ~300 bp spread, the largest effect
measured anywhere here — rests on a 10+ fire bucket that **does not exist**
in the measured population, where clusters cap at 6. It was computed on a
population mixing entry kinds. Re-run through `research/returns.py`.

### ~~`benchmarks` still filters cluster heads~~ KEPT BY DECISION 2026-12-03 (ADR 209 amended)

Checked 2026-12-03: `research/benchmarks.py` computes no `n_eff`, `k_bar`
or interval, so nothing there comes from ADR 098. The arms are a capital
simulation tested against the randomization null. Taking every fire would
open a second position on a ticker whose head position is still open, a
pyramiding rule rather than a better estimate. The owner chose to keep
heads and record why. Original entry:


ADR 209 moved `cell_stats` to every fire with a robust variance.
`research/benchmarks.py` still reads `GRID_CLUSTER_HEADS_ONLY` and keeps
the head filter, so the three benchmark arms measure a different
population from the cells beside them, and their intervals still come from
ADR 098. Move them to `core.variance` and every fire, or record why the
arms keep heads. Moves no `config_hash`.

### ~~Holdout evaluation needs a placebo factor design~~ DECIDED AND BUILT 2026-12-03 (ADR 214)

The holdout run measures its placebo inside the holdout and floors the
factor at validate's 1.1811, pinned before any holdout bar was read.
`cscan stats cells --split-key holdout --spend-holdout` runs it once per
generation; it always writes and refuses a rerun. **Run 2026-12-04 on
`wivie` (owner): 0 of 64 survive, factor at the 1.1811 floor.** RESULTS
2026-12-04. Original entry:


ADR 209 inflates each scope's variance by a factor a placebo measures on
the same bars the cells read. That design covers train and validate only.
`panel_bounds` caps the adj-close panel at 2024-01-31, one month past
`validate_end`, and `VarianceParams.placebo_window` ends 2023-12-15, so no
holdout bar beyond the January forward windows is loaded and no placebo
draw lands in holdout. A holdout run would carry a factor measured on
another split, or none.

The holdout is evaluated once, at the end, and published whatever it says
(ADR 033). Spending that one shot on an interval whose inflation nobody
designed would waste it. So `run_cell_stats` refuses `split_key =
'holdout'` with a `ValueError` before it loads anything, and the refusal
stands until a factor design exists: either a placebo window inside the
holdout, which reads holdout bars before the evaluation, or the validate
factor carried forward with a stated reason. Pick one, record it in an
ADR, then lift the refusal. Moves no `config_hash`.


## LEFT AS IS 2026-11-03 (owner): quarter-end signals read that day's close for membership

ADR 014 evaluates membership on information available at t-1. But
`compute._latest_indicator_row` takes `ts <= as_of`, so a quarter's
evaluation uses its last day's close, and `core.universe.TickerMembership`
applies it to events on that same day. An intraday touch on 2026-09-30 is
stamped with membership decided by that day's close. 28,768 live-generation
`touch` events fall on a quarter's last day, and 1,966 of them would flip
under the previous evaluation, against 305,858 in-trade `touch` events in
all. A `next_open` entry decides after the close, so the same-day close is
known in time for it.

**The owner left it** ("it's only one day"). The live path is causal
regardless: `monthly` evaluates on the 1st, so on a quarter's last day the
poller still holds the previous quarter's lists, and only the stored
history of that one session carries the new ones. Recorded in DECISIONS.md
Open items as a knowing exception to ADR 014. Do not re-raise.

## DONE 2026-09-26: serving's `events.cluster_id` is exact

`cluster_id`, a 63-bit hash, was rounded through pandas `float64` by every
sync (research `648924461278083920`, serving `648924461278083968`). Fixed
in code by `sync.EXACT_INT_COLUMNS` (PR #102); serving's existing rows
corrected by a full sync after `weekly`, 2026-09-26 13:45 to 18:15 PT, `ok`,
12,618,505 rows. **Checked on both stores:** a 5,000-row random sample and
all 27,126 live-generation rows for CNI, EOG, AXP, LNG, DXCM and APO match
exactly, 0 differing lines. Compare `entry_kind IN ('next_open','touch')`
only: research also holds entry kinds serving never receives, and an
unfiltered comparison reports every one of those as a difference.

## DONE 2026-09-22: `cscan events` is 8.6x faster serial, 16.6x with `--workers`

Was the top item. Kept as the record of what the time actually was, because
the first lead was wrong and the second was not where anyone expected.

**Measured on `capitalscan_hist`, 20 tickers over 2002–2026**, the same
52,683 rows and the same fingerprint `bafaf852fc869334` every run:

| | seconds | vs original |
|---|---:|---:|
| original | 337.9 | — |
| serial, after | 39.4 | **8.6x** |
| `--workers 8` | 20.3 | **16.6x** |

A 5-ticker run confirms the same output against the original code
(`e6c4958fb12ee9bf`, 19,850 rows) on both paths.

**Where the time went**, from `py-spy` on the worker rather than reasoning.
The worker sat at 105% of one core with **no active Postgres query in 60
samples over 5 minutes**: CPU-bound in Python, not waiting on the database.

1. **Membership resolved per bar.** `in_trade` and `in_watch` each masked
   and sorted the whole `universe` frame, and `run_events` called both for
   every bar — 106,275 rows scanned twice per bar.
   `core.universe.membership_for` resolves one ticker's timeline once and
   answers by bisect; `in_trade`/`in_watch` delegate to it, so there is
   still one implementation and ADR 129's fail-closed contract is unchanged.
2. **Close-confirmed flags assigned inside the loop.** `bar[field] = ...`
   on a *new* label takes pandas' missing-key insert path: **17.0 s of a
   48.6 s two-ticker profile across 24,832 calls**. Now one vectorised pass
   per ticker, same source rows (ADR 108).
3. **The prior indicator row found by scanning every indicator date per
   bar.** The dates are sorted, so it is a bisect.
4. **`--workers`**, spawn-mode processes across tickers. Tickers are
   independent — the debounce key is `(ticker, signal_date, bound)` — so
   nothing crosses between them. Workers open their own connections and read
   their own slices; **the parent's reads moved inside the serial branch**,
   which is most of what held 8 workers to 1.3x. Rows are sorted before the
   write so parallel and serial send the same rows in the same order
   (ADR 060). **Default stays 1**: the nightly's five-day window is not
   worth process startup.
5. **Progress output** via the house `track`, so a long pass is no longer
   indistinguishable from a hang.

`detect`'s signature probe was not widened — it still reads only `low`,
`high`, `ts`, `ticker` from the bar and one indicator row (TESTS §3).

**A wrong lead, recorded so nobody repeats it.** One snapshot showed
Postgres running `UPDATE events ... WHERE e.run_id = $1` and neither store
indexes `events.run_id`, so an index was added to the throwaway
`capitalscan_hist` (`zz_events_run_id`, built in 18 s). **It changed
nothing**: the next chunks took 1,128 s and 1,180 s. The per-chunk fill-in
UPDATE is not the bottleneck. A `run_id` index on production is therefore
not worth a migration on this evidence.


Removed from this file on 2026-09-21 because each is built, refuted, or
answered. The full entries are in git history (`git log -p -- docs/BACKLOG.md`);
the reasoning that matters lives where each line points.

**Refuted or answered — the reason these stay listed is to stop a re-run:**

- **ADR 179's rolling refit window** — built, tested and refuted 2026-09-08; ADR 193's expanding window replaced it. → ADR 179, ADR 193
- **Phase 6 refinement, all four candidates** — tried and refuted 2026-09-02. → RESULTS 2026-09-02
- **Cluster size as a feature** — real, and not usable (2026-09-02). → RESULTS
- **Coverage 17/20** — superseded 2026-09-06/07 by the family split: `peak` and `trough` are 10/10, only the undisplayed `terminal` head fails.
- **Depositary listings' pre-2018 history** — the proposed fix would fabricate numbers (2026-09-02). Do not backfill.
- **123 tickers with no sector** — mostly not equities; not a gap to close.
- **675 tickers' `next_open` positions after a full `weekly`** — out-of-universe rows; no scheduled job may touch them (2026-09-15). → OPERATIONS
- **`wivie` behind on migrations** — a `pg_restore` carries schema and data together; never `db migrate` a store you are about to restore. → TIMINGS, cutover
- **Pi-only operation after the workstation goes away** — obsolete 2026-09-01; the workstation stays the heavy-research box.

**Built or fixed:**

- Reaching the app from off the LAN — Tailscale Funnel on `wivie` proxying to the Pi, live 2026-09-20 at `https://capitalscan.tail397b3b.ts.net`. → OPERATIONS
- The forward log calibrated on its own outcomes — predictions are insert-only. → ADR 195
- Serving and research minting one id range; the Pi's predictions adopted into research. → ADR 196
- Adoption keyed on the label, so every adopted row went unlinked — now keyed on the debounce slot. → ADR 197
- The weekly refit learning nothing from fixed splits — expanding window. → ADR 193
- `cscan predict --publish`; weekly publish checks the config hash (2026-09-17/19).
- The exit-invariant "flake" — a real sub-tick counterexample; bounds compare at 4 decimals. → TESTS §3.4
- The quantile-fan gap — one pre-writer run, not the CDF (2026-09-17). → RESULTS
- Dead `bars`/`indicators` joins in the feature frame — removed 2026-09-17.
- Nightly slot 16:30 → 13:15, and no Saturday nightly (2026-09-17/19).
- `predictions` upsert vs natural-key view, and `event_id` surviving a sync. → ADR 191, ADR 192
- `nightly` fetching the published artifact (2026-09-10).
- Path capture paused mid-flight on 2026-09-08 — resumed by every nightly since.
- Nightly's trading-day guard, the research poll path's sequence guard, `run_sync` overwriting `events.id`, research-machine portability, the `max_hold_days` sweep, counting every fire, ETF `mcap_usd`, the `wait_and_poll` harness — all 2026-09-01. → ADR 163, ADR 165, OPERATIONS
