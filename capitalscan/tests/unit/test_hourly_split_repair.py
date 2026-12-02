"""`ingest.run_hourly_split_repair`: stored hourly bars catch up with a split.

The fetch adjusts against the splits it knows. SOXX split 3-for-1 on
2026-11-05, recorded after two years of its hourly bars were stored, and
they stayed at 3.000x the daily series. 15 tickers carried the same gap on
2026-11-28. A dry run against research that day re-adjusted 20,490 bars
across 30 tickers and every written day landed within 0.989x to 1.018x of
its daily high. DD's compounding splits and seven spin-off ratios near 1.0
(SPGI, HON, CMCSA and four more) stayed as stored.
"""

from __future__ import annotations

import inspect
from contextlib import contextmanager
from datetime import date
from types import SimpleNamespace
from typing import Any

import pandas as pd
import pytest

from capitalscan.jobs import cli, ingest


def _hourly(day: str, high: float, ticker: str = "SOXX") -> list[dict]:
    return [
        {
            "ticker": ticker,
            "ts": pd.Timestamp(f"{day} {h}:30", tz="UTC"),
            "open": high - 1,
            "high": high,
            "low": high - 2,
            "close": high - 1,
            "source": "yahoo",
        }
        for h in (14, 15, 16)
    ]


@pytest.fixture
def wired(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    state: dict[str, Any] = {"written": [], "stored": [], "daily": [], "splits": []}

    @contextmanager
    def fake_run_job(engine: Any, job: str, params: dict) -> Any:
        state["job"] = job
        yield SimpleNamespace(run_id="r1", rows_written=0, notes=None)

    def fake_read_sql(sql: Any, con: Any, params: Any = None) -> pd.DataFrame:
        if "corporate_actions" in str(sql):
            return pd.DataFrame(state["splits"], columns=["ticker", "ex_date", "ratio"])
        return pd.DataFrame(state["stored"])

    def fake_daily(engine: Any, tickers: list[str], start: Any = None, end: Any = None):
        return pd.DataFrame(state["daily"], columns=["ticker", "d", "high", "low"])

    def fake_upsert(engine: Any, table: str, frame: pd.DataFrame, keys: list, **kw: Any) -> int:
        state["written"].append((table, frame.copy(), kw.get("update_columns")))
        return len(frame)

    class _Engine:
        def connect(self) -> Any:
            return self

        def __enter__(self) -> Any:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

    monkeypatch.setattr(ingest, "run_job", fake_run_job)
    monkeypatch.setattr(ingest.pd, "read_sql", fake_read_sql)
    monkeypatch.setattr(ingest, "_read_daily_range", fake_daily)
    monkeypatch.setattr(ingest.db_io, "upsert", fake_upsert)
    state["engine"] = _Engine()
    return state


def _run(state: dict[str, Any]) -> Any:
    return ingest.run_hourly_split_repair(state["engine"])


def test_an_unadjusted_day_is_divided_by_the_split(wired: dict[str, Any]) -> None:
    wired["splits"] = [("SOXX", date(2026, 11, 5), 3.0)]
    wired["stored"] = _hourly("2026-10-30", 510.0)
    wired["daily"] = [("SOXX", date(2026, 10, 30), 170.0, 508.0 / 3)]
    report = _run(wired)
    assert wired["job"] == "hourly_split_repair"
    (table, frame, update_columns), *_ = wired["written"]
    assert table == "bars"
    assert frame["high"].tolist() == [170.0, 170.0, 170.0]
    assert (frame["adj_close"] == frame["close"]).all()
    assert set(frame["interval"]) == {"1h"}
    assert "volume" not in update_columns
    # NOT NULL is checked before ON CONFLICT, so the insert carries it.
    assert set(frame["source"]) == {"yahoo"}
    assert "source" not in update_columns
    assert report.rows_written == 3


def test_a_day_already_adjusted_is_left_alone(wired: dict[str, Any]) -> None:
    """A second run finds every day near 1.0 and writes nothing."""
    wired["splits"] = [("SOXX", date(2026, 11, 5), 3.0)]
    wired["stored"] = _hourly("2026-10-30", 170.0)
    wired["daily"] = [("SOXX", date(2026, 10, 30), 170.0, 168.0)]
    assert _run(wired).rows_written == 0
    assert wired["written"] == []


def test_a_day_with_no_daily_bar_is_never_divided(wired: dict[str, Any]) -> None:
    """The fetch path divides such a day naively, which on a stored bar
    that is already adjusted would adjust it twice."""
    wired["splits"] = [("SOXX", date(2026, 11, 5), 3.0)]
    wired["stored"] = _hourly("2026-10-30", 170.0)
    wired["daily"] = []
    assert _run(wired).rows_written == 0


def test_a_day_near_no_known_factor_is_refused(wired: dict[str, Any]) -> None:
    """0.353 is none of 1, 2.39, 1/3, their product or a reciprocal."""
    wired["splits"] = [("DD", date(2025, 11, 3), 2.39), ("DD", date(2026, 6, 24), 1 / 3)]
    wired["stored"] = [dict(r, ticker="DD") for r in _hourly("2025-10-30", 30.0)]
    wired["daily"] = [("DD", date(2025, 10, 30), 85.0, 80.0)]
    report = _run(wired)
    assert wired["written"] == []
    assert "1 day(s) left as stored" in report.notes


def test_a_spin_off_ratio_near_one_is_divided(wired: dict[str, Any]) -> None:
    """SPGI: 447 days at 1.057 for a ratio of 1.057, which the 0.10 margin
    could neither resolve nor refuse."""
    wired["splits"] = [("SPGI", date(2026, 7, 1), 1.057)]
    wired["stored"] = _hourly("2026-03-02", 528.5, "SPGI")
    wired["daily"] = [("SPGI", date(2026, 3, 2), 500.0, 526.5 / 1.057)]
    _run(wired)
    (_, frame, _), *_ = wired["written"]
    assert frame["high"].tolist() == [500.0, 500.0, 500.0]


def test_an_unadjusted_spin_off_day_never_passes_as_agreeing(wired: dict[str, Any]) -> None:
    """1.057 sat within the old 0.10 agreement margin of 1.0. A 1.03 day
    matches neither 1.0 nor 1.057 at the repair tolerance."""
    wired["splits"] = [("SPGI", date(2026, 7, 1), 1.057)]
    wired["stored"] = _hourly("2026-03-02", 515.0, "SPGI")
    wired["daily"] = [("SPGI", date(2026, 3, 2), 500.0, 490.0)]
    report = _run(wired)
    assert wired["written"] == []
    assert "1 day(s) left as stored" in report.notes


def test_a_day_adjusted_for_one_split_of_two_takes_the_other(wired: dict[str, Any]) -> None:
    """DD 2025-10-02 to 10-31 read 0.3333: the 2.39 applied, the 1-for-3 not."""
    wired["splits"] = [("DD", date(2025, 11, 3), 2.39), ("DD", date(2026, 6, 24), 1 / 3)]
    wired["stored"] = _hourly("2025-10-02", 30.0, "DD")
    wired["daily"] = [("DD", date(2025, 10, 2), 90.0, 84.0)]
    _run(wired)
    (_, frame, _), *_ = wired["written"]
    assert frame["high"].tolist() == [90.0, 90.0, 90.0]


def test_a_day_divided_twice_is_multiplied_back(wired: dict[str, Any]) -> None:
    """PANW read 0.500 for the six sessions before its 2-for-1."""
    wired["splits"] = [("PANW", date(2024, 12, 16), 2.0)]
    wired["stored"] = _hourly("2024-12-06", 100.0, "PANW")
    wired["daily"] = [("PANW", date(2024, 12, 6), 200.0, 196.0)]
    _run(wired)
    (_, frame, _), *_ = wired["written"]
    assert frame["high"].tolist() == [200.0, 200.0, 200.0]


def test_the_factors_cover_subsets_and_single_reciprocals() -> None:
    factors = {round(f, 6) for f in ingest._repair_factors([1.061, 0.9535])}
    assert factors == {
        1.0,
        1.061,
        0.9535,
        round(1.061 * 0.9535, 6),
        round(1 / 1.061, 6),
        round(1 / 0.9535, 6),
    }
    assert ingest._repair_factors([]) == {1.0}
    assert len(ingest._repair_factors([2.0, 0.5])) == 3  # 2 x 0.5 is 1.0, 1/2 is 0.5


def test_nightly_repairs_after_actions_and_before_the_backtest() -> None:
    source = inspect.getsource(cli.nightly)
    actions = source.index("ingest.run_actions(")
    repair = source.index("ingest.run_hourly_split_repair(")
    backtest = source.index("backtest(")
    assert actions < repair < backtest


def test_one_bad_print_does_not_choose_the_factor(wired: dict[str, Any]) -> None:
    """HON 2025-02-06: one hour printed a 222.35 high beside ~210. The high
    alone matched 1/0.9535 and divided the day 3.6% too far; the low still
    read the segment's 1.0117. High and low disagree, so the day stays."""
    wired["splits"] = [("HON", date(2025, 10, 30), 1.061), ("HON", date(2026, 6, 29), 0.9535)]
    rows = _hourly("2025-02-06", 210.5, "HON")
    rows[1] = dict(rows[1], high=222.35)
    wired["stored"] = rows
    daily_high, daily_low = 210.5 / 1.0117, 208.5 / 1.0117
    wired["daily"] = [("HON", date(2025, 2, 6), daily_high, daily_low)]
    report = _run(wired)
    assert wired["written"] == []
    assert "1 day(s) left as stored" in report.notes
