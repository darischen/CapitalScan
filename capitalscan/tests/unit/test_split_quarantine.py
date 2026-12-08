"""A split's history must be on one scale before anything is derived from it.

**The defect this pins, 2026-12-07.** SITM split 3-for-1 on a day Yahoo left
86 tickers without the session's bar. The nightly's full-history re-fetch
got **1 row of 1,770** and logged it done, because only an empty re-fetch
was retried. `reconcile_daily_splits` read 424.31 then 130.09 as
"unresolved" (8.7% off the ratio, against an 8% tolerance: SITM really fell
8% that day), and the nightly rebuilt SITM on the unadjusted history:

    bands 271/416/561 against a 130.09 close, a fake 12-07 bb_lower_touch
    scored into the forward log at p_touch_3 0.885, a market cap tripled
    into the trade universe, fwd_ret_1d -0.6934 on 12-04 for a real -0.0802,
    and 2,493 weekly-priced rows deleted back to 2019

The same short re-fetch had already happened once: MSGS on 2026-11-23, 90
of 2,811 rows, which spliced a fake 23% fall into 2026-07-17. Every other
re-fetch logged to that date covered 99.8% or more.

Every number below is the real one, read out of `bars`, `corporate_actions`
and `bar_rejects` on `wivie`. No database and no network: the two rules are
pure arithmetic, and the wiring is pinned the way `test_history_rebuild.py`
pins it, as source order.
"""

from __future__ import annotations

import inspect
import re
from collections.abc import Callable
from typing import Any

import pytest

from capitalscan.jobs import cli, ingest
from capitalscan.jobs.ingest import (
    MIN_DETECTABLE_SPLIT_DISTANCE,
    SPLIT_REFETCH_MIN_COVERAGE,
    daily_split_state,
    refetch_is_complete,
    split_looks_unapplied,
)
from capitalscan.research import fwd_labels, path_backfill, peak_labels


def _flat(fn: Callable[..., Any]) -> str:
    """Source with all whitespace removed, so a test pins the call and not
    how `ruff format` wraps it."""
    return re.sub(r"\s+", "", inspect.getsource(fn))


class TestRefetchCoverage:
    """`(fetched, stored)` pairs from `bar_rejects.payload` and `bars`."""

    @pytest.mark.parametrize(
        ("ticker", "fetched", "stored"),
        [
            ("EMBJ", 5854, 5855),
            ("SNDK", 445, 446),
            ("CTVA", 1885, 1886),
            ("SOXX", 5874, 5875),
            ("CBSH", 5317, 5319),
        ],
    )
    def test_every_complete_refetch_logged_so_far_passes(self, ticker, fetched, stored):
        assert refetch_is_complete(fetched, stored), ticker

    def test_sitm_one_row_of_1770_is_incomplete(self):
        assert not refetch_is_complete(1, 1770)

    def test_msgs_90_rows_of_2811_is_incomplete(self):
        assert not refetch_is_complete(90, 2811)

    def test_the_boundary_is_the_named_constant(self):
        stored = 1000
        at = int(SPLIT_REFETCH_MIN_COVERAGE * stored)
        assert refetch_is_complete(at, stored)
        assert not refetch_is_complete(at - 1, stored)

    def test_nothing_stored_is_completed_by_any_row(self):
        assert refetch_is_complete(1, 0)
        assert not refetch_is_complete(0, 0)


class TestUnappliedSplit:
    def test_sitm_as_the_nightly_left_it_reads_unapplied(self):
        assert split_looks_unapplied(424.31, 130.09, 3.0)

    def test_and_the_rewrite_check_could_not_say_so(self):
        """Why a second rule exists: the one that rewrites prices must stay
        cautious, and on SITM's real ex-date move it answers neither way."""
        assert daily_split_state(424.31, 130.09, 3.0) == "unresolved"

    def test_sitm_after_the_repair_reads_applied(self):
        assert not split_looks_unapplied(141.44, 130.09, 3.0)

    @pytest.mark.parametrize(
        ("ticker", "before", "after", "ratio"),
        [
            ("SNDK", 94.40, 79.24, 8.0),
            ("SOXX", 150.14, 131.90, 3.0),
            ("EMBJ", 19.68, 18.77, 4.0),
            ("CTVA", 11.65, 12.57, 6.665),
            ("APH", 80.04, 82.07, 2.0),
            ("MSGS", 289.45, 305.42, 1.328),
        ],
    )
    def test_every_applied_split_on_wivie_reads_applied(self, ticker, before, after, ratio):
        """All sixteen splits of the 120 days to 2026-12-08, as stored after
        their repairs. SOXX fell 12% and SNDK 16% on their ex-dates, past
        `daily_split_state`'s tolerance, and still read applied here."""
        assert not split_looks_unapplied(before, after, ratio), ticker

    def test_iesc_as_the_vendor_served_it_reads_unapplied(self):
        assert split_looks_unapplied(685.04, 313.23, 2.0)

    def test_a_reverse_split_left_unadjusted_reads_unapplied(self):
        assert split_looks_unapplied(1.0, 5.0, 0.2)

    def test_a_reverse_split_applied_reads_applied(self):
        assert not split_looks_unapplied(5.0, 5.1, 0.2)

    def test_a_near_unity_ratio_is_never_held(self):
        """SCCO's 1.012 on 2026-08-11: the two hypotheses are a day's noise apart."""
        assert not split_looks_unapplied(195.78, 192.55, 1.012)
        assert abs(1.012 - 1.0) < MIN_DETECTABLE_SPLIT_DISTANCE

    @pytest.mark.parametrize(
        ("before", "after", "ratio"),
        [
            (None, 130.09, 3.0),
            (424.31, None, 3.0),
            (424.31, 130.09, None),
            (0.0, 130.09, 3.0),
            (424.31, -1.0, 3.0),
            (424.31, 130.09, 0.0),
        ],
    )
    def test_a_missing_or_non_positive_input_holds_nothing(self, before, after, ratio):
        assert not split_looks_unapplied(before, after, ratio)


class TestRefetchWiring:
    def test_coverage_is_checked_before_anything_is_written(self):
        source = inspect.getsource(ingest.refetch_history_for_new_splits)
        check = source.index("refetch_is_complete(")
        assert check < source.index('db_io.upsert(engine, "bars"')
        # The ledger row is the last use: the first is the pending query's bind.
        assert check < source.rindex('"rule": SPLIT_REFETCH_RULE,')
        assert "SPLIT_REFETCH_INCOMPLETE_RULE" in source

    def test_the_quarantine_reads_the_ledger_the_refetch_writes(self):
        assert "r.rule = :rule" in ingest.SPLIT_QUARANTINE_SQL
        source = inspect.getsource(ingest.split_quarantine)
        assert '"rule": SPLIT_REFETCH_RULE' in source
        assert "split_looks_unapplied(" in source


class TestNightlyHoldsBack:
    def test_the_check_runs_after_both_daily_passes_and_before_indicators(self):
        source = inspect.getsource(cli.nightly)
        second_pass = source.rindex(".history_rewritten")
        check = source.index("run_split_quarantine_report(")
        indicators = source.index("compute.run_indicators(")
        assert second_pass < check < indicators

    def test_a_held_ticker_is_not_rebuilt(self):
        source = inspect.getsource(cli.nightly)
        assert "history_rewritten -= set(quarantined)" in source
        assert source.index("history_rewritten -= set(quarantined)") < source.index(
            "_rebuild_history("
        )

    def test_indicators_and_events_run_on_the_rest(self):
        flat = _flat(cli.nightly)
        assert "compute.run_indicators(derived,start,end" in flat
        assert "compute.run_events(derived,start,end" in flat

    def test_paths_and_both_label_fills_skip_it(self):
        flat = _flat(cli.nightly)
        assert "run_path_capture(engine,config,path_job.run_id,quiet=True,held_tickers=held" in flat
        assert "family,held_tickers=held" in flat
        assert "config.stats.fwd_ret_horizons,held_tickers=held" in flat

    def test_the_next_open_backtest_skips_it(self):
        block = inspect.getsource(cli.nightly).split("_tickers_with_open_next_open(", 1)[1]
        assert "if t not in quarantined" in block.split("if open_next_open:", 1)[0]


class TestTheLabelQueriesSkipHeldTickers:
    HELD = "AND NOT (ticker = ANY(CAST(:held_tickers AS text[])))"

    def test_fwd_ret_fill(self):
        assert self.HELD in fwd_labels.fwd_ret_fill_sql((1, 5))

    def test_both_extremum_families(self):
        for family in peak_labels.FAMILIES:
            assert self.HELD in peak_labels.extremum_label_sql((5,), family)

    def test_the_bound_parameter_is_always_supplied(self):
        for fn in (fwd_labels.backfill_fwd_returns, peak_labels.backfill_extremum_labels):
            assert '"held_tickers": list(held_tickers)' in inspect.getsource(fn)

    def test_path_capture_filters_the_same_tickers(self):
        assert "if t not in held" in inspect.getsource(path_backfill.run_path_capture)


class TestRebuildScope:
    def test_the_rebuild_backtests_the_weeklys_cosmetic_scope(self):
        """`cosmetic=False` let `drop_unreproduced_events` delete every row
        the weekly priced for a ticker in neither universe: 2,493 of SITM's."""
        flat = _flat(cli._rebuild_history)
        call = flat[flat.index("backtest(tickers=") : flat.index('"path_backfill"')]
        assert "cosmetic=True" in call
        assert "cosmetic=False" not in call

    def test_add_ticker_refuses_to_rebuild_a_held_history(self):
        source = inspect.getsource(cli.add_ticker)
        assert source.index("ingest.split_quarantine(") < source.index("_rebuild_history(")
