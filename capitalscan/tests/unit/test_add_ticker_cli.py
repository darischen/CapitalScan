"""`cscan add-ticker` (2026-11-03): the VGT procedure as one command.

Called directly as a plain function with every parameter passed, the
convention `test_path_cli.py` uses, and with every database and network
boundary stubbed. What these pin: the order of the steps, that each runs
for the named tickers only, the fund-list guards of ADR 147 and ADR 154,
and the refusal while another job runs (ADR 060).
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from datetime import date, datetime

import pandas as pd
import pytest
import typer

from capitalscan.core import training
from capitalscan.core.config import Config
from capitalscan.jobs import cli, compute, db_io, ingest
from capitalscan.jobs import sync as sync_mod
from capitalscan.jobs.fetch import yahoo
from capitalscan.research import path_backfill as path_backfill_mod
from capitalscan.research.path_backfill import PathBackfillReport

QUARTERS = ["2010Q1", "2010Q2", "2026Q2"]
# Symbols the stubbed Yahoo probe returns no bars for.
UNKNOWN_SYMBOLS = {"NOPE", "ZZQX"}
# What the stubbed `_nightly_end` answers: the last closed session.
LAST_CLOSED = date(2026, 11, 25)
# The earliest stored bar `_rebuild_history` reads, older than the lookback.
FIRST_BAR = date(1999, 1, 4)


@pytest.fixture
def calls(monkeypatch) -> list:
    log: list = []

    def rec(name, result=None):
        def _fake(*args, **kwargs):
            log.append((name, args, kwargs))
            if result is not None:
                return result
            return ingest.IngestReport(job=name, run_id="add_ticker_test")

        return _fake

    @contextmanager
    def _fake_run_job(engine, job, params):
        log.append(("run_job", (job,), params))
        yield ingest.IngestReport(job=job, run_id="add_ticker_test")

    monkeypatch.setattr(db_io, "get_engine", lambda: "fake-engine")
    monkeypatch.setattr(cli, "_resolve_config_or_exit", lambda cli_overrides=None: Config())
    monkeypatch.setattr(cli, "_jobs_running", lambda engine: [])
    monkeypatch.setattr(cli, "_live_quarters", lambda engine, chash: list(QUARTERS))
    monkeypatch.setattr(cli, "_first_daily_bar", lambda engine, tickers: FIRST_BAR)
    monkeypatch.setattr(cli, "_fill_missing_cik", rec("cik", 1))
    monkeypatch.setattr(cli, "_print_add_ticker_summary", lambda *a, **k: None)
    monkeypatch.setattr(ingest, "run_job", _fake_run_job)

    def _fake_probe(tickers, start, end):
        log.append(("probe", (list(tickers), start, end), {}))
        known = [t for t in tickers if t not in UNKNOWN_SYMBOLS]
        return pd.DataFrame({"ticker": known, "ts": [end] * len(known)})

    monkeypatch.setattr(yahoo, "fetch_bars_daily", _fake_probe)
    for name in (
        "ensure_tickers",
        "run_sector_backfill",
        "run_bars_daily",
        "run_bars_hourly",
        "run_actions",
        "run_shares",
        "run_earnings",
    ):
        monkeypatch.setattr(ingest, name, rec(name))
    for name in ("run_indicators", "run_universe", "run_events"):
        monkeypatch.setattr(compute, name, rec(name))
    monkeypatch.setattr(cli, "backtest", rec("backtest"))
    # Nothing held: the history is on one scale (`ingest.split_quarantine`).
    monkeypatch.setattr(ingest, "split_quarantine", rec("split_quarantine", {}))
    monkeypatch.setattr(db_io, "drop_unreproduced_events", rec("drop_unreproduced_events", 0))
    monkeypatch.setattr(
        path_backfill_mod, "run_path_backfill", rec("run_path_backfill", PathBackfillReport())
    )
    monkeypatch.setattr(cli, "_nightly_end", lambda engine, now_et: LAST_CLOSED)
    monkeypatch.setattr(cli, "_score_from_artifact", rec("score", "scored 3"))
    monkeypatch.setattr(
        sync_mod, "run_ticker_sync", rec("run_ticker_sync", sync_mod.SyncReport(rows={"bars": 9}))
    )
    return log


def _names(log: list) -> list[str]:
    return [name for name, _, _ in log if name not in ("run_job", "probe")]


def _run(
    symbols: str, etf: bool = False, force: bool = False, probe: bool = True, ship: bool = False
) -> None:
    cli.add_ticker(symbols=symbols, etf=etf, lookback=8500, force=force, probe=probe, ship=ship)


def test_a_fund_runs_every_step_in_order(calls):
    _run("vgt", etf=True)

    assert _names(calls) == [
        "ensure_tickers",
        "run_bars_daily",
        "run_bars_hourly",
        "run_actions",
        "run_shares",
        "split_quarantine",
        "run_indicators",
        *["run_universe"] * len(QUARTERS),
        "run_events",
        "backtest",
        "run_path_backfill",
        "drop_unreproduced_events",
    ]


def test_every_step_is_scoped_to_the_named_tickers(calls):
    _run("VGT,^GSPC", etf=True)

    by_name = {}
    for name, args, kwargs in calls:
        by_name.setdefault(name, []).append((args, kwargs))
    assert by_name["ensure_tickers"][0][0][0] == ["VGT", "^GSPC"]
    for name in ("run_bars_daily", "run_bars_hourly", "run_actions", "run_shares"):
        assert by_name[name][0][0][0] == ["VGT", "^GSPC"], name
    assert by_name["run_indicators"][0][0][0] == ["VGT", "^GSPC"]
    assert [a[0] for a, _ in by_name["run_universe"]] == QUARTERS
    assert all(k["tickers"] == ["VGT", "^GSPC"] for _, k in by_name["run_universe"])
    assert by_name["run_events"][0][0][0] == ["VGT", "^GSPC"]
    assert by_name["backtest"][0][1]["tickers"] == "VGT,^GSPC"
    assert by_name["backtest"][0][1]["sweep"] is False
    assert by_name["run_path_backfill"][0][1]["tickers"] == ["VGT", "^GSPC"]


def test_a_company_gets_its_cik_and_earnings_and_a_fund_does_not(calls):
    _run("ZZZZ,VGT")

    names = _names(calls)
    cik = [a for n, a, _ in calls if n == "cik"]
    earnings = [(a, k) for n, a, k in calls if n == "run_earnings"]
    assert cik == [("fake-engine", ["ZZZZ"])]
    assert earnings == [((["ZZZZ"],), {"historical": True, "forward_days": 0})]
    # Earnings land before indicators, which read them for `days_to_earnings`.
    assert names.index("run_earnings") < names.index("run_indicators")


def test_events_start_no_earlier_than_the_split_boundary(calls):
    _run("VGT", etf=True)

    (args,) = [a for n, a, _ in calls if n == "run_events"]
    assert args[1] == date.fromisoformat(Config().splits.event_start)


def test_etf_flag_refuses_a_symbol_not_on_the_fund_lists(calls):
    with pytest.raises(typer.Exit) as exc:
        _run("ZZZZ", etf=True)
    assert exc.value.exit_code == 1
    assert _names(calls) == []


def test_a_symbol_on_one_fund_list_only_is_refused(calls, monkeypatch):
    monkeypatch.setattr(ingest, "SEC_NON_FILER_TICKERS", ingest.SEC_NON_FILER_TICKERS | {"ZZZZ"})
    assert "ZZZZ" not in training.ETF_TICKERS
    with pytest.raises(typer.Exit):
        _run("ZZZZ")
    assert _names(calls) == []


def test_refuses_while_another_job_runs_unless_forced(calls, monkeypatch):
    monkeypatch.setattr(
        cli,
        "_jobs_running",
        lambda engine: [("backtest_compute_x", "backtest_compute", datetime(2026, 11, 7, 1, 0))],
    )
    with pytest.raises(typer.Exit):
        _run("VGT", etf=True)
    assert _names(calls) == []

    _run("VGT", etf=True, force=True)
    assert "run_path_backfill" in _names(calls)


def test_no_symbols_is_an_error(calls):
    with pytest.raises(typer.Exit):
        _run(" , ")


@pytest.mark.parametrize(
    ("as_of", "label"),
    [
        (date(2010, 3, 31), "2010Q1"),
        (date(2010, 6, 30), "2010Q2"),
        (date(2025, 9, 30), "2025Q3"),
        (date(2026, 12, 31), "2026Q4"),
    ],
)
def test_quarter_label(as_of, label):
    assert cli._quarter_label(as_of) == label


def test_a_company_gets_its_sector_resolved_and_a_fund_does_not(calls):
    # `ensure_tickers` writes a stub row with no sector, and nothing else in
    # the command filled it: a company added this way reached the training
    # frame as the `missing_sector` defect (core/training.py).
    _run("ZZZZ,VGT")

    names = _names(calls)
    sector = [(a, k) for n, a, k in calls if n == "run_sector_backfill"]
    assert sector == [((["ZZZZ"], "fake-engine"), {})]
    assert names.index("ensure_tickers") < names.index("run_sector_backfill")
    assert names.index("run_sector_backfill") < names.index("run_indicators")


def test_a_fund_only_run_skips_the_sector_step(calls):
    _run("VGT", etf=True)
    assert "run_sector_backfill" not in _names(calls)


def test_a_symbol_yahoo_does_not_know_is_refused_before_any_write(calls):
    with pytest.raises(typer.Exit) as exc:
        _run("ZZZZ,NOPE")
    assert exc.value.exit_code == 1
    # Not even the `tickers` stub: a typo must leave no row behind.
    assert _names(calls) == []


def test_the_probe_asks_for_a_recent_window_so_the_cache_never_answers(calls):
    _run("ZZZZ")

    (args,) = [a for n, a, _ in calls if n == "probe"]
    tickers, start, end = args
    assert tickers == ["ZZZZ"]
    assert end == LAST_CLOSED
    assert (end - start).days == cli.ADD_TICKER_PROBE_DAYS
    # The window ends at the last closed session, at most four days back
    # (the Wednesday close before Thanksgiving, read on Sunday). Inside
    # `RECENT_WINDOW_DAYS` the fetch cache is bypassed, so an empty answer
    # cached from an earlier typo cannot refuse a real symbol.
    assert yahoo.RECENT_WINDOW_DAYS > 4


def test_no_probe_lets_a_retired_symbol_through(calls):
    _run("ZZQX", probe=False)

    assert not [n for n, _, _ in calls if n == "probe"]
    assert "run_path_backfill" in _names(calls)


def test_every_fetch_and_build_ends_at_the_last_closed_session(calls):
    # Run mid-session, `date.today()` asked Yahoo for a bar still forming,
    # and indicators and events were then computed from it: bands the
    # poller would read as t-1 while they described t (invariant 3).
    _run("ZZZZ")

    by_name = {n: (a, k) for n, a, k in calls}
    assert by_name["probe"][0][2] == LAST_CLOSED
    assert by_name["run_bars_daily"][0][2] == LAST_CLOSED
    assert by_name["run_bars_hourly"][0][2] == LAST_CLOSED
    assert by_name["run_actions"][1]["end"] == LAST_CLOSED
    assert by_name["run_indicators"][0][2] == LAST_CLOSED
    assert by_name["run_events"][0][2] == LAST_CLOSED


def test_without_ship_nothing_is_scored_or_shipped(calls):
    _run("ZZZZ")
    assert "score" not in _names(calls)
    assert "run_ticker_sync" not in _names(calls)


def test_ship_scores_then_ships_the_named_tickers_last(calls):
    _run("ZZZZ,VGT", ship=True)

    names = _names(calls)
    assert names[-2:] == ["score", "run_ticker_sync"]
    (ship_args,) = [a for n, a, _ in calls if n == "run_ticker_sync"]
    assert ship_args[0] == ["ZZZZ", "VGT"]


def test_a_refused_symbol_ships_nothing(calls):
    with pytest.raises(typer.Exit):
        _run("NOPE", ship=True)
    assert _names(calls) == []


def test_indicators_start_at_the_first_stored_bar_when_it_is_older(calls):
    """A rebuilt ticker can hold bars older than the lookback (SOXX from
    2003), and an indicator row left from before the rebuild is on the old
    price scale."""
    _run("vgt", etf=True)
    (_, args, _), *_ = [c for c in calls if c[0] == "run_indicators"]
    assert args[1] == FIRST_BAR


def test_the_add_ticker_command_is_add_ticker():
    """A helper inserted between `@app.command` and its function takes the
    command over silently (2026-12-02: `_first_daily_bar` became
    `cscan add-ticker`, which then had no `--ship` or `--etf`). Every test
    above calls `add_ticker()` directly, so only the registration proves it."""
    commands = {c.name: c.callback for c in cli.app.registered_commands}
    assert commands["add-ticker"] is cli.add_ticker


def test_no_private_helper_is_registered_as_a_command():
    private = sorted(
        c.name or ""
        for c in cli.app.registered_commands
        if c.callback is not None and c.callback.__name__.startswith("_")
    )
    assert private == []


def test_add_ticker_accepts_its_flags_from_the_command_line():
    from typer.testing import CliRunner

    out = CliRunner().invoke(cli.app, ["add-ticker", "--help"], env={"COLUMNS": "200"})
    assert out.exit_code == 0
    # CI forces colour, and rich styles "-" and "-ship" separately.
    plain = re.sub(r"\x1b\[[0-9;]*m", "", out.output)
    assert "--ship" in plain and "--etf" in plain


def test_a_held_history_is_not_rebuilt(calls, monkeypatch):
    """SITM, 2026-12-07: a rebuild on a history still on two scales put a
    fake signal on the site. The fetch steps run; nothing derived does."""
    held = {"VGT": "split 3 on 2026-12-07: stored close 424.31 then 130.09 still reads unadjusted"}
    monkeypatch.setattr(ingest, "split_quarantine", lambda engine, tickers, end: held)

    with pytest.raises(typer.Exit) as exc:
        _run("VGT", etf=True)

    assert exc.value.exit_code == 1
    names = _names(calls)
    assert "run_shares" in names
    for step in (
        "run_indicators",
        "run_universe",
        "run_events",
        "backtest",
        "run_path_backfill",
        "drop_unreproduced_events",
        "run_ticker_sync",
    ):
        assert step not in names, step


def test_a_history_the_daily_fetch_held_is_not_rebuilt(calls, monkeypatch):
    """MSGS, 2026-11-23: 90 of 2,811 rows on a new scale. The daily fetch
    wrote nothing for it (`ingest.guard_history_write`); rebuilding on the
    rows it left would still serve a history the repair never reached."""
    why = "the fetch changes MSGS ... at 1.3280 but returned 90 of 2,811 stored rows"

    def held_fetch(*args, **kwargs):
        calls.append(("run_bars_daily", args, kwargs))
        return ingest.IngestReport(job="bars_daily", run_id="add_ticker_test", held={"VGT": why})

    monkeypatch.setattr(ingest, "run_bars_daily", held_fetch)

    with pytest.raises(typer.Exit) as exc:
        _run("VGT", etf=True)

    assert exc.value.exit_code == 1
    names = _names(calls)
    assert "run_shares" in names
    for step in ("run_indicators", "run_events", "backtest", "run_ticker_sync"):
        assert step not in names, step
