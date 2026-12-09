"""A split that rewrites a ticker's daily history rebuilds what was derived
from it (2026-12-02).

`refetch_history_for_new_splits` and `reconcile_daily_splits` rewrite every
stored bar back to the first, and the nightly window recomputes five days.
SOXX, APH, MNST, RUSHA, RUSHB and CTVA kept bands on the pre-split scale for
weeks, so close sat outside them on nearly every bar and SOXX failed the
nightly harness's `no_lookahead`. These pin the wiring, the way
`test_hourly_split_repair.py` pins its step: the behaviour is a call order.
"""

from __future__ import annotations

import inspect

from capitalscan.jobs import cli, ingest


def test_the_daily_fetch_reports_what_it_rewrote() -> None:
    source = inspect.getsource(ingest.run_bars_daily)
    assert "report.history_rewritten = sorted(set(refetched) | set(adjusted))" in source
    assert ingest.IngestReport(job="j", run_id="r").history_rewritten == []


def test_nightly_collects_both_daily_passes() -> None:
    source = inspect.getsource(cli.nightly)
    assert source.count(".history_rewritten") == 2


def test_nightly_rebuilds_after_its_window_and_before_the_backtest() -> None:
    source = inspect.getsource(cli.nightly)
    events = source.index("compute.run_events(derived, start, end")
    rebuild = source.index("_rebuild_history(")
    next_open = source.index("_tickers_with_open_next_open(")
    assert events < rebuild < next_open


def test_a_failed_rebuild_is_reported_with_the_command_to_rerun() -> None:
    source = inspect.getsource(cli.nightly)
    block = source[source.index("_rebuild_history(") :]
    assert "except (Exception, typer.Exit)" in block
    assert "cscan add-ticker" in block.split("_tickers_with_open_next_open(", 1)[0]


def test_add_ticker_and_nightly_share_one_rebuild() -> None:
    assert "_rebuild_history(" in inspect.getsource(cli.add_ticker)
