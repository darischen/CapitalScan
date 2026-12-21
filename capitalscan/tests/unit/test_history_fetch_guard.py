"""A daily fetch longer than the split window checks itself against `bars`.

`cscan add-ticker` re-fetches a whole history through `run_bars_daily` and,
until 2026-12-21, upserted whatever came back (BACKLOG, "add-ticker's own
history fetch has no coverage check"). Two ways that damages a history:

- **A short fetch that changes the scale splices two.** MSGS on
  2026-11-23: 90 of 2,811 rows came back adjusted for its 1.328 and the
  older rows did not, a fake 23% fall. The nightly's split re-fetch has
  refused that since 2026-12-08 (`refetch_is_complete`); `add-ticker`, the
  repair it prints, did not.
- **A whole fetch can be the vendor's error.** Yahoo serves EMBJ's 4-for-1
  of 2026-11-16 unadjusted (78.73 on 11-13 against a stored, correct
  19.6825). Inside 120 days `reconcile_daily_splits` re-divides the fresh
  rows; after 2027-03-16 nothing would.

No database and no network: the reads, the fetch and the writes are stubbed
at their module boundaries, and every number is the real one.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date, timedelta
from typing import Any

import pandas as pd
import pytest

from capitalscan.core.vendor_audit import Split
from capitalscan.jobs import ingest
from capitalscan.jobs import vendor_audit as audit_io
from capitalscan.jobs.fetch import yahoo

END = date(2026, 12, 18)
LOOKBACK_START = END - timedelta(days=8500)


def _days(start: date, n: int) -> list[date]:
    out: list[date] = []
    d = start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def _bars(ticker: str, days: list[date], closes: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ticker": ticker,
            "ts": [pd.Timestamp(d) for d in days],
            "open": closes,
            "high": [round(c * 1.01, 4) for c in closes],
            "low": [round(c * 0.99, 4) for c in closes],
            "close": closes,
            "adj_close": closes,
            "volume": 1000.0,
            "adj_factor": 1.0,
        }
    )


def _stored(ticker: str, days: list[date], closes: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"ticker": ticker, "day": days, "close": closes, "volume": 1000.0})


def _walk(start: float, n: int) -> list[float]:
    """Closes that move a little every day, as real ones do."""
    return [round(start * (1 + 0.001 * ((i % 5) - 2)), 4) for i in range(n)]


@pytest.fixture
def wired(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    state: dict[str, Any] = {
        "fetched": pd.DataFrame(),
        "stored": pd.DataFrame(columns=["ticker", "day", "close", "volume"]),
        "splits": {},
        "fetch_calls": [],
        "stored_reads": 0,
        "upserts": [],
        "appends": [],
    }

    @contextmanager
    def fake_run_job(engine: Any, job: str, params: dict) -> Any:
        yield ingest.IngestReport(job=job, run_id="bars_daily_test")

    def fake_fetch(tickers: list[str], start: date, end: date) -> pd.DataFrame:
        state["fetch_calls"].append((list(tickers), start, end))
        f: pd.DataFrame = state["fetched"]
        if f.empty:
            return f
        day = f["ts"].dt.date
        mine = f["ticker"].isin(tickers) & (day >= start) & (day <= end)
        out: pd.DataFrame = f.loc[mine].reset_index(drop=True)
        return out

    def fake_stored(engine: Any, tickers: list[str]) -> pd.DataFrame:
        state["stored_reads"] += 1
        s: pd.DataFrame = state["stored"]
        return s.loc[s["ticker"].isin(tickers)].reset_index(drop=True)

    def fake_actions(engine: Any, tickers: list[str]) -> pd.DataFrame:
        rows = [
            {"ticker": t, "ex_date": s.ex_date, "action_type": "split", "ratio": s.ratio}
            for t, splits in state["splits"].items()
            for s in splits
        ]
        return pd.DataFrame(rows, columns=["ticker", "ex_date", "action_type", "ratio", "amount"])

    def fake_upsert(engine: Any, table: str, frame: pd.DataFrame, keys: list, **kw: Any) -> int:
        state["upserts"].append((table, frame.copy()))
        return len(frame)

    def fake_append(engine: Any, table: str, rows: list[dict]) -> int:
        state["appends"].append((table, list(rows)))
        return len(rows)

    monkeypatch.setattr(ingest, "run_job", fake_run_job)
    monkeypatch.setattr(ingest, "_drop_delisted_before", lambda engine, tickers, start: tickers)
    monkeypatch.setattr(yahoo, "fetch_bars_daily", fake_fetch)
    monkeypatch.setattr(audit_io, "fetch_stored", fake_stored)
    monkeypatch.setattr(audit_io, "fetch_splits", lambda engine, tickers: state["splits"])
    monkeypatch.setattr(ingest, "_read_corporate_actions", fake_actions)
    monkeypatch.setattr(ingest.db_io, "upsert", fake_upsert)
    monkeypatch.setattr(ingest.db_io, "append", fake_append)
    monkeypatch.setattr(ingest, "_update_ticker_coverage", lambda engine, clean: None)
    monkeypatch.setattr(ingest, "refetch_history_for_new_splits", lambda *a, **k: [])
    monkeypatch.setattr(ingest, "reconcile_daily_splits", lambda *a, **k: [])
    return state


def _run(tickers: list[str], start: date = LOOKBACK_START) -> ingest.IngestReport:
    engine: Any = "fake-engine"
    return ingest.run_bars_daily(tickers, start, END, engine=engine)


def _written(state: dict[str, Any], ticker: str) -> pd.DataFrame:
    frames: list[pd.DataFrame] = [f for table, f in state["upserts"] if table == "bars"]
    if not frames:
        return pd.DataFrame(columns=["ticker", "ts", "close"])
    out = pd.concat(frames, ignore_index=True)
    return out.loc[out["ticker"] == ticker].reset_index(drop=True)


def _rules(state: dict[str, Any]) -> list[str]:
    return [r["rule"] for table, rows in state["appends"] if table == "bar_rejects" for r in rows]


EMBJ_EX = date(2026, 11, 16)


def test_yahoos_unadjusted_rows_never_overwrite_a_stored_split(wired: dict[str, Any]) -> None:
    pre = _days(date(2026, 10, 1), 30)
    post = _days(EMBJ_EX, 20)
    stored_pre = _walk(19.6825, 30)
    wired["stored"] = _stored("EMBJ", pre + post, stored_pre + _walk(18.77, 20))
    wired["fetched"] = _bars("EMBJ", pre + post, [c * 4 for c in stored_pre] + _walk(18.77, 20))
    wired["splits"] = {"EMBJ": [Split(EMBJ_EX, 4.0)]}
    report = _run(["EMBJ"])
    written = _written(wired, "EMBJ")
    assert written["ts"].min() == pd.Timestamp(EMBJ_EX)
    assert len(written) == 20
    assert ingest.VENDOR_UNADJUSTED_KEPT_RULE in _rules(wired)
    assert report.held == {}


def test_a_short_fetch_that_changes_the_scale_writes_nothing(wired: dict[str, Any]) -> None:
    """MSGS on 2026-11-23: the vendor's series starts 2026-07-17, so 90 of
    2,811 rows came back adjusted for the 1.328 of 10-27."""
    ex = date(2026, 10, 27)
    old = _days(date(2015, 3, 2), 2700)
    recent = _days(date(2026, 7, 17), 60)
    closes_old = _walk(300.0, 2700)
    closes_recent = _walk(390.0, 60)
    wired["stored"] = _stored("MSGS", old + recent, closes_old + closes_recent)
    wired["fetched"] = _bars("MSGS", recent, [round(c / 1.328, 4) for c in closes_recent])
    wired["splits"] = {"MSGS": [Split(ex, 1.328)]}
    report = _run(["MSGS"])
    assert _written(wired, "MSGS").empty
    assert "MSGS" in report.held
    assert ingest.HISTORY_INCOMPLETE_RULE in _rules(wired)
    assert "MSGS" not in report.tickers


def test_a_whole_fetch_that_fixes_the_scale_is_written(wired: dict[str, Any]) -> None:
    """SITM on 2026-12-08: 1,770 rows on the adjusted scale, the repair."""
    ex = date(2026, 12, 7)
    pre = _days(date(2026, 9, 1), 60)
    post = _days(ex, 9)
    stored_pre = _walk(424.31, 60)
    wired["stored"] = _stored("SITM", pre + post, stored_pre + _walk(130.09, 9))
    wired["fetched"] = _bars(
        "SITM", pre + post, [round(c / 3, 4) for c in stored_pre] + _walk(130.09, 9)
    )
    wired["splits"] = {"SITM": [Split(ex, 3.0)]}
    report = _run(["SITM"])
    assert len(_written(wired, "SITM")) == 69
    assert report.held == {}


def test_a_short_fetch_that_agrees_is_written(wired: dict[str, Any]) -> None:
    """A retired or short-served symbol (AVB, MSGS after their repairs):
    the few rows Yahoo has agree with the store, so writing them changes
    no scale and the rebuild can go ahead."""
    old = _days(date(2015, 3, 2), 2700)
    recent = _days(date(2026, 7, 17), 60)
    closes = _walk(290.0, 2760)
    wired["stored"] = _stored("MSGS", old + recent, closes)
    wired["fetched"] = _bars("MSGS", recent, closes[2700:])
    report = _run(["MSGS"])
    assert len(_written(wired, "MSGS")) == 60
    assert report.held == {}


def test_a_long_fetch_reaches_back_to_the_first_stored_bar(wired: dict[str, Any]) -> None:
    """Fourteen tickers hold bars from before `add-ticker`'s 8,500 days
    (APH from 2003-08-25). Rows the fetch does not reach keep their old
    scale, so a fetch that rewrote the rest would leave a seam there."""
    first = date(2003, 8, 25)
    assert first < LOOKBACK_START
    days = _days(first, 40)
    wired["stored"] = _stored("APH", days, _walk(20.0, 40))
    wired["fetched"] = _bars("APH", days, _walk(20.0, 40))
    _run(["APH"])
    (_, start, _), *_ = wired["fetch_calls"]
    assert start == first


def test_a_new_ticker_keeps_its_own_window(wired: dict[str, Any]) -> None:
    """Fetched beside an older ticker, a new one still starts at the lookback."""
    first = date(2003, 8, 25)
    days = _days(first, 40)
    wired["stored"] = _stored("APH", days, _walk(20.0, 40))
    wired["fetched"] = pd.concat(
        [_bars("APH", days, _walk(20.0, 40)), _bars("NEW", days, _walk(50.0, 40))],
        ignore_index=True,
    )
    _run(["APH", "NEW"])
    assert _written(wired, "NEW")["ts"].min() >= pd.Timestamp(LOOKBACK_START)


def test_the_nightlys_short_window_is_left_as_it_was(wired: dict[str, Any]) -> None:
    """`reconcile_daily_splits` covers a window inside its 120 days."""
    start = END - timedelta(days=5)
    days = _days(start, 4)
    wired["fetched"] = _bars("AAPL", days, _walk(250.0, 4))
    _run(["AAPL"], start=start)
    assert wired["stored_reads"] == 0
    assert wired["fetch_calls"] == [(["AAPL"], start, END)]


def test_coverage_counts_only_the_rows_left_to_write(wired: dict[str, Any]) -> None:
    """EMBJ with two corrected days after its split: a rewrite. The rows
    kept for the vendor's missing split are not written, so they are not
    owed either; counting them would hold a whole fetch as short."""
    pre = _days(date(2026, 10, 1), 30)
    post = _days(EMBJ_EX, 20)
    stored_pre = _walk(19.6825, 30)
    stored_post = _walk(18.77, 20)
    fixed = [*stored_post[:5], 19.5, 19.6, *stored_post[7:]]
    wired["stored"] = _stored("EMBJ", pre + post, stored_pre + stored_post)
    wired["fetched"] = _bars("EMBJ", pre + post, [c * 4 for c in stored_pre] + fixed)
    wired["splits"] = {"EMBJ": [Split(EMBJ_EX, 4.0)]}
    report = _run(["EMBJ"])
    assert report.held == {}
    assert len(_written(wired, "EMBJ")) == 20
