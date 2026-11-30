"""The poller re-reads its population each tick (2026-11-29).

`run_poll` loaded the tickers it watches once, before its loop, so a ticker
`add-ticker --ship` put on serving at 10:00 went unpolled until the next
session. It now re-reads `universe` at the top of every tick after the
first and admits any ticker it does not already watch.

Three rules, each a test below:

- **Additive only.** A ticker is never dropped mid-session. The universe
  moves quarterly, and a name vanishing between two ticks would be a
  half-applied rebuild, not a decision.
- **A new ticker is treated as one present at the open would be.** Its
  newest indicator row must be the expected t-1 (ADR 202), or it is
  watched with no bands, exactly as a stale ticker is at the start.
- **A failed re-read keeps the current list and the tick runs.** A guard
  that turns "could not tell" into "poll nothing" is the 2026-09-01 defect.

No database here: every boundary of `run_poll` is stubbed.
"""

from __future__ import annotations

import contextlib
from datetime import date, datetime

import pandas as pd
import pytest

from capitalscan.jobs import ingest
from capitalscan.jobs import poll as poll_mod

T1 = date(2026, 11, 25)  # the expected t-1 for this session
NOW = datetime(2026, 11, 26, 10, 0)


def _row(ticker: str, ts: date) -> pd.Series:
    return pd.Series({"ticker": ticker, "ts": pd.Timestamp(ts)})


@pytest.fixture
def poller(monkeypatch) -> dict:
    state: dict = {
        "populations": [],  # what each `_load_pollable_tickers` call returns
        "loads": 0,
        "ticks": [],
        "indicator_ts": {},  # ticker -> newest indicator date
        "report": None,
    }

    def _load_pollable(engine, chash):
        i = state["loads"]
        state["loads"] += 1
        answer = state["populations"][min(i, len(state["populations"]) - 1)]
        if isinstance(answer, Exception):
            raise answer
        return dict(answer)

    def _load_rows(engine, tickers):
        return {
            t: _row(t, state["indicator_ts"].get(t, T1))
            for t in tickers
            if t in state["indicator_ts"] or not state["indicator_ts"]
        }

    def _tick(engine, chash, sp, ep, stats, bands, ind_rows, tickers, *rest):
        population = rest[-1]
        state["ticks"].append(
            {"tickers": list(tickers), "bands": sorted(bands), "population": dict(population)}
        )
        return 0

    @contextlib.contextmanager
    def _run_job(engine, job, params):
        report = ingest.IngestReport(job=job, run_id="poll_test")
        state["report"] = report
        yield report

    monkeypatch.setattr(poll_mod, "_load_pollable_tickers", _load_pollable)
    monkeypatch.setattr(poll_mod, "_load_indicator_rows", _load_rows)
    monkeypatch.setattr(poll_mod, "_previous_trading_day", lambda engine, d: T1)
    monkeypatch.setattr(poll_mod, "_bands_from", lambda row: ("bands", row["ticker"]))
    monkeypatch.setattr(poll_mod, "_process_tick", _tick)
    monkeypatch.setattr(poll_mod, "_write_session_row", lambda *a, **k: None)
    monkeypatch.setattr(poll_mod, "run_job", _run_job)
    monkeypatch.setattr(poll_mod.scheduled_runs, "record", lambda *a, **k: None)
    return state


def _poll(ticks: int = 3, tickers: list[str] | None = None) -> None:
    poll_mod.run_poll(
        interval=300,
        tickers=tickers,
        engine="fake-engine",  # type: ignore[arg-type]
        notifiers=[],
        now_fn=lambda: NOW,
        sleep_fn=lambda s: None,
        max_ticks=ticks,
        push_live=False,
    )


def test_a_ticker_shipped_mid_session_is_polled_from_the_next_tick(poller):
    poller["populations"] = [
        {"AAPL": "trade"},
        {"AAPL": "trade"},
        {"AAPL": "trade", "CRSR": "history"},
    ]
    _poll(ticks=3)

    assert [t["tickers"] for t in poller["ticks"]] == [["AAPL"], ["AAPL"], ["AAPL", "CRSR"]]
    assert poller["ticks"][2]["bands"] == ["AAPL", "CRSR"]
    # The population label travels with it, so the alert says "watched".
    assert poller["ticks"][2]["population"]["CRSR"] == "history"
    assert "CRSR" in (poller["report"].notes or "")


def test_the_first_tick_does_not_read_the_population_twice(poller):
    poller["populations"] = [{"AAPL": "trade"}]
    _poll(ticks=1)
    assert poller["loads"] == 1


def test_a_ticker_never_leaves_mid_session(poller):
    poller["populations"] = [{"AAPL": "trade", "MSFT": "trade"}, {"AAPL": "trade"}]
    _poll(ticks=3)
    assert all(t["tickers"] == ["AAPL", "MSFT"] for t in poller["ticks"])


def test_a_new_ticker_with_a_stale_band_is_watched_without_bands(poller):
    poller["indicator_ts"] = {"AAPL": T1, "CRSR": date(2026, 11, 24)}
    poller["populations"] = [{"AAPL": "trade"}, {"AAPL": "trade", "CRSR": "history"}]
    _poll(ticks=2)

    last = poller["ticks"][-1]
    assert last["tickers"] == ["AAPL", "CRSR"]
    assert last["bands"] == ["AAPL"]
    assert "stale" in poller["report"].notes and "CRSR" in poller["report"].notes


def test_a_failed_reread_keeps_the_list_and_the_tick_runs(poller):
    poller["populations"] = [{"AAPL": "trade"}, RuntimeError("serving went away")]
    _poll(ticks=3)

    assert [t["tickers"] for t in poller["ticks"]] == [["AAPL"]] * 3
    assert "serving went away" in poller["report"].notes
    # Noted once, not once per tick.
    assert poller["report"].notes.count("serving went away") == 1


def test_named_tickers_are_never_reread(poller):
    poller["populations"] = [{"AAPL": "trade", "CRSR": "history"}]
    _poll(ticks=3, tickers=["AAPL"])
    assert poller["loads"] == 1
    assert all(t["tickers"] == ["AAPL"] for t in poller["ticks"])
