"""`jobs.bars_5m`: the nightly 5-minute capture (ADR 218).

No database and no network: a fake engine answers the three reads, the
fetcher is a stub, and `db_io` writes are recorded. Prices are the
probe's shapes from 2026-12-13 (BACKLOG).
"""

from __future__ import annotations

import inspect
from contextlib import contextmanager
from datetime import date, timedelta

import pandas as pd
import pytest
from typer.testing import CliRunner

from capitalscan.core.config import DEFAULT_FIVE_MINUTE_BARS
from capitalscan.jobs import backup, cli, db_io, ingest, sync
from capitalscan.jobs import bars_5m as job

ET = "America/New_York"
MONDAY = date(2026, 12, 14)
FRIDAY = date(2026, 12, 11)
THURSDAY = date(2026, 12, 10)
# The nightly's shape since 2026-12-16: the 13:15 PT chain on Monday, with
# Monday's session closed, captures Friday's, which Yahoo has settled.
TODAY = MONDAY
FLOOR = TODAY - timedelta(days=59)
SESSION_BEFORE = {MONDAY: FRIDAY, FRIDAY: THURSDAY}


def _et(day: date, hhmm: str) -> pd.Timestamp:
    return pd.Timestamp(f"{day} {hhmm}", tz=ET)


def _session(ticker: str, day: date, base: float = 100.0) -> pd.DataFrame:
    """Two bars of one session."""
    return pd.DataFrame(
        {
            "ticker": ticker,
            "ts": [_et(day, "09:30"), _et(day, "15:55")],
            "open": [base, base + 1.0],
            "high": [base + 2.0, base + 1.5],
            "low": [base - 1.0, base + 0.5],
            "close": [base + 1.0, base + 1.25],
            "volume": [5000.0, 0.0],
        }
    )


class _Result:
    def __init__(self, rows: list | None = None, scalar: object = None) -> None:
        self._rows = rows or []
        self._scalar = scalar

    def fetchall(self) -> list:
        return self._rows

    def scalar_one_or_none(self) -> object:
        return self._scalar


class _Conn:
    def __init__(self, engine: _Engine) -> None:
        self.engine = engine

    def __enter__(self) -> _Conn:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, stmt: object, params: dict | None = None) -> _Result:
        sql = str(stmt)
        assert params is not None
        if "FROM bars_5m b" in sql:
            return _Result(rows=[(t, self.engine.latest.get(t)) for t in params["tickers"]])
        if "is_early_close" in sql:
            self.engine.sessions.append(params["d"])
            return _Result(scalar=self.engine.early)
        if "max(d) FROM trading_days WHERE d < :d" in sql:
            return _Result(scalar=self.engine.before.get(params["d"]))
        raise AssertionError(f"unexpected query: {sql}")


class _Engine:
    def __init__(self, latest: dict, early: bool = False, before: dict | None = None) -> None:
        self.latest = latest
        self.early = early
        self.before = SESSION_BEFORE if before is None else before
        self.sessions: list[date] = []

    def connect(self) -> _Conn:
        return _Conn(self)


class _Fetch:
    def __init__(self, frames: dict[str, pd.DataFrame]) -> None:
        self.frames = frames
        self.calls: list[tuple[list[str], date, date, int]] = []

    def __call__(self, tickers: list[str], start: date, end: date, batch: int) -> dict:
        self.calls.append((list(tickers), start, end, batch))
        return {t: self.frames[t] for t in tickers if t in self.frames}


@pytest.fixture()
def io(monkeypatch: pytest.MonkeyPatch) -> dict:
    """Records the `runs` params, every upsert and every reject."""
    seen: dict = {"runs": [], "upserts": [], "rejects": []}

    @contextmanager
    def fake_run_job(engine, job_name, params):  # noqa: ANN001, ANN202
        report = ingest.IngestReport(job=job_name, run_id="bars_5m_test")
        seen["runs"].append((job_name, params, report))
        yield report

    def fake_upsert(engine, table, frame, keys, update_columns=None):  # noqa: ANN001, ANN202
        seen["upserts"].append((table, frame.copy(), keys))
        return len(frame)

    def fake_append(engine, table, rows):  # noqa: ANN001, ANN202
        seen["rejects"].append((table, rows))
        return len(rows)

    monkeypatch.setattr(ingest, "run_job", fake_run_job)
    monkeypatch.setattr(db_io, "upsert", fake_upsert)
    monkeypatch.setattr(db_io, "append", fake_append)
    monkeypatch.setattr(
        ingest,
        "_read_corporate_actions",
        lambda engine, tickers: pd.DataFrame(
            columns=["ticker", "ex_date", "action_type", "ratio", "amount"]
        ),
    )
    monkeypatch.setattr(
        ingest,
        "_read_daily_range",
        lambda engine, tickers, *a: pd.DataFrame(columns=["ticker", "d", "high", "low"]),
    )
    return seen


def _run(engine: _Engine, fetch: _Fetch, tickers: list[str], **kw: object) -> ingest.IngestReport:
    """`end` is the last closed session, as the nightly passes it."""
    return job.run_bars_5m(engine, tickers, MONDAY, TODAY, fetch=fetch, echo=lambda _: None, **kw)  # type: ignore[arg-type]


class TestPrepare:
    def test_a_clean_session_becomes_rows_with_their_fetch_day(self) -> None:
        rows, rejects = job.prepare(
            _session("AAPL", FRIDAY), pd.DataFrame(), pd.DataFrame(), TODAY, "run-1"
        )
        assert list(rows.columns) == job.COLUMNS
        assert rejects == []
        assert list(rows["fetched_on"]) == [TODAY, TODAY]
        assert list(rows["run_id"]) == ["run-1", "run-1"]
        assert str(rows["volume"].dtype) == "Int64"
        assert list(rows["volume"]) == [5000, 0]

    def test_a_day_yahoo_left_unadjusted_is_divided_by_its_split(self) -> None:
        # CBSH, one day 1.05 high before its 1.05 split of 12-01.
        bars = _session("CBSH", date(2026, 11, 28), base=105.0)
        splits = pd.DataFrame({"ticker": ["CBSH"], "ex_date": [date(2026, 12, 1)], "ratio": [1.05]})
        daily = pd.DataFrame(
            {
                "ticker": ["CBSH"],
                "d": [date(2026, 11, 28)],
                "high": [107.0 / 1.05],
                "low": [104.0 / 1.05],
            }
        )
        rows, rejects = job.prepare(bars, splits, daily, TODAY, "run-1")
        assert rejects == []
        assert list(rows["high"]) == [round(107.0 / 1.05, 4), round(106.5 / 1.05, 4)]
        # Volume is never divided: Yahoo serves it as traded.
        assert list(rows["volume"]) == [5000, 0]

    def test_a_day_matching_no_factor_is_rejected_whole(self) -> None:
        bars = _session("SOXX", date(2026, 11, 3), base=100.0)
        splits = pd.DataFrame({"ticker": ["SOXX"], "ex_date": [date(2026, 11, 5)], "ratio": [3.0]})
        daily = pd.DataFrame(
            {"ticker": ["SOXX"], "d": [date(2026, 11, 3)], "high": [150.0], "low": [99.0]}
        )
        rows, rejects = job.prepare(bars, splits, daily, TODAY, "run-1")
        assert rows.empty
        assert [r["rule"] for r in rejects] == ["bars_5m_split_unmatched"] * 2
        assert all(r["payload"]["interval"] == "5m" for r in rejects)

    def test_an_unrecorded_split_trips_the_range_guard(self) -> None:
        # 5-minute bars three times the stored daily bar, no split on file.
        bars = _session("KLAC", FRIDAY, base=300.0)
        daily = pd.DataFrame({"ticker": ["KLAC"], "d": [FRIDAY], "high": [101.0], "low": [99.0]})
        rows, rejects = job.prepare(bars, pd.DataFrame(), daily, TODAY, "run-1")
        assert rows.empty
        assert {r["rule"] for r in rejects} == {"bars_5m_daily_range_escape"}
        assert all(r["payload"]["interval"] == "5m" for r in rejects)

    def test_an_unstorable_bar_is_rejected_and_the_rest_kept(self) -> None:
        bars = _session("AAPL", FRIDAY)
        bars.loc[1, "close"] = 200.0
        rows, rejects = job.prepare(bars, pd.DataFrame(), pd.DataFrame(), TODAY, "run-1")
        assert len(rows) == 1
        assert [r["rule"] for r in rejects] == ["close_outside_range"]

    def test_only_splits_on_or_before_the_fetch_day_count(self) -> None:
        actions = pd.DataFrame(
            {
                "ticker": ["A", "A", "A"],
                "ex_date": [date(2026, 12, 1), date(2026, 12, 20), date(2026, 12, 2)],
                "action_type": ["split", "split", "dividend"],
                "ratio": [2.0, 3.0, None],
            }
        )
        got = job._known_splits(actions, TODAY)
        assert list(got["ex_date"]) == [date(2026, 12, 1)]


class TestRun:
    def test_a_table_holding_the_session_skips_with_a_runs_row(self, io: dict) -> None:
        engine = _Engine({"AAPL": _et(FRIDAY, "15:55"), "MSFT": _et(FRIDAY, "15:55")})
        fetch = _Fetch({})
        report = _run(engine, fetch, ["AAPL", "MSFT"])
        assert fetch.calls == []
        assert io["upserts"] == []
        assert report.notes == "skipped: all 2 ticker(s) hold 2026-12-11 through 15:55 ET"
        ((name, params, _),) = io["runs"]
        assert name == "bars_5m"
        assert params == {
            "tickers": 2,
            "end": "2026-12-14",
            "session": "2026-12-11",
            "today": "2026-12-14",
        }

    def test_the_closed_session_itself_waits_a_session(self, io: dict) -> None:
        """2026-12-16: Yahoo's 5-minute volume stays provisional for hours
        after the close. The 13:15 PT fetches of 12-14 and 12-15 stored
        NVDA at 1.29B and 1.98B shares against 306M and 255M settled. A
        ticker holding Friday's last bar is complete on Monday, Monday's
        own session closed or not."""
        engine = _Engine({"AAPL": _et(FRIDAY, "15:55")})
        fetch = _Fetch({"AAPL": _session("AAPL", MONDAY)})
        report = _run(engine, fetch, ["AAPL"])
        assert fetch.calls == []
        assert io["upserts"] == []
        assert report.notes == "skipped: all 1 ticker(s) hold 2026-12-11 through 15:55 ET"

    def test_the_fetch_ends_at_the_target_session(
        self, io: dict, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Yahoo serves through the request's end, so an end of today
        would bring today's provisional bars in beside the settled ones."""
        daily_reads: list[tuple[date, date]] = []

        def read_daily(engine, tickers, start, end):  # noqa: ANN001, ANN202
            daily_reads.append((start, end))
            return pd.DataFrame(columns=["ticker", "d", "high", "low"])

        monkeypatch.setattr(ingest, "_read_daily_range", read_daily)
        engine = _Engine({"AAPL": _et(THURSDAY, "15:55")})
        fetch = _Fetch({"AAPL": _session("AAPL", FRIDAY)})
        _run(engine, fetch, ["AAPL"])
        assert fetch.calls == [(["AAPL"], FRIDAY, FRIDAY, DEFAULT_FIVE_MINUTE_BARS.batch_size)]
        assert daily_reads == [(FRIDAY, FRIDAY)]
        assert engine.sessions == [FRIDAY]

    def test_a_calendar_with_no_earlier_session_skips(self, io: dict) -> None:
        engine = _Engine({}, before={})
        fetch = _Fetch({"AAPL": _session("AAPL", FRIDAY)})
        report = _run(engine, fetch, ["AAPL"])
        assert fetch.calls == []
        assert io["upserts"] == []
        assert report.notes == "skipped: trading_days holds no session before 2026-12-14"
        ((_, params, _),) = io["runs"]
        assert params["session"] is None

    def test_a_half_day_is_complete_at_1255(self, io: dict) -> None:
        engine = _Engine({"AAPL": _et(FRIDAY, "12:55")}, early=True)
        report = _run(engine, _Fetch({}), ["AAPL"])
        assert report.notes is not None and report.notes.startswith("skipped")
        assert engine.sessions == [FRIDAY]

    def test_the_first_run_is_the_59_day_backfill(self, io: dict) -> None:
        engine = _Engine({})
        fetch = _Fetch({"AAPL": _session("AAPL", FRIDAY)})
        report = _run(engine, fetch, ["AAPL"])
        assert fetch.calls == [(["AAPL"], FLOOR, FRIDAY, DEFAULT_FIVE_MINUTE_BARS.batch_size)]
        ((table, frame, keys),) = io["upserts"]
        assert (table, keys) == ("bars_5m", ["ticker", "ts"])
        assert list(frame["fetched_on"]) == [TODAY, TODAY]
        assert report.rows_written == 2
        assert report.tickers == ["AAPL"]
        assert (
            report.notes == "2 bar(s) for 1 ticker(s), 2026-10-16 to 2026-12-11; 0 already complete"
        )

    def test_each_start_is_one_fetch_and_the_gaps_are_named(self, io: dict) -> None:
        engine = _Engine(
            {
                "DONE": _et(FRIDAY, "15:55"),
                "AAPL": _et(THURSDAY, "15:55"),
                "GONE": _et(THURSDAY, "15:55"),
                "OLD": _et(date(2026, 9, 1), "15:55"),
            }
        )
        fetch = _Fetch({"AAPL": _session("AAPL", FRIDAY), "OLD": _session("OLD", FRIDAY)})
        report = _run(engine, fetch, ["DONE", "AAPL", "GONE", "OLD"])
        assert [(c[0], c[1]) for c in fetch.calls] == [(["OLD"], FLOOR), (["AAPL", "GONE"], FRIDAY)]
        assert report.notes == (
            "4 bar(s) for 2 ticker(s), 2026-10-16 to 2026-12-11; 1 already complete; "
            "1 with no bars: GONE; 1 with sessions past Yahoo's window: OLD"
        )

    def test_rows_commit_per_chunk(self, io: dict) -> None:
        from dataclasses import replace

        engine = _Engine({})
        fetch = _Fetch({"AAPL": _session("AAPL", FRIDAY), "MSFT": _session("MSFT", FRIDAY)})
        params = replace(DEFAULT_FIVE_MINUTE_BARS, write_chunk=1)
        _run(engine, fetch, ["AAPL", "MSFT"], params=params)
        assert [sorted(set(f["ticker"])) for _, f, _ in io["upserts"]] == [["AAPL"], ["MSFT"]]

    def test_a_start_group_is_fetched_a_batch_at_a_time(self, io: dict) -> None:
        """The backfill checkpoints: a batch is fetched, prepared and
        buffered before the next is asked for."""
        from dataclasses import replace

        engine = _Engine({})
        fetch = _Fetch({"AAPL": _session("AAPL", FRIDAY), "MSFT": _session("MSFT", FRIDAY)})
        params = replace(DEFAULT_FIVE_MINUTE_BARS, batch_size=1, write_chunk=1)
        _run(engine, fetch, ["AAPL", "MSFT"], params=params)
        assert [c[0] for c in fetch.calls] == [["AAPL"], ["MSFT"]]
        assert len(io["upserts"]) == 2

    def test_rejects_carry_the_run_id_and_are_counted(self, io: dict) -> None:
        bars = _session("AAPL", FRIDAY)
        bars.loc[1, "close"] = 200.0
        engine = _Engine({})
        report = _run(engine, _Fetch({"AAPL": bars}), ["AAPL"])
        ((table, rows),) = io["rejects"]
        assert table == "bar_rejects"
        assert [r["run_id"] for r in rows] == ["bars_5m_test"]
        assert report.rows_rejected == 1
        assert report.notes is not None and report.notes.endswith("; 1 rejected")


class TestNightly:
    def test_it_runs_inside_the_trading_day_block_after_hourly(self) -> None:
        src = inspect.getsource(cli.nightly)
        gated = src[src.index("if trading_day:") : src.index("ingest.run_actions(")]
        assert (
            gated.index("run_bars_hourly") < gated.index("run_bars_5m") < gated.index("run_market")
        )

    def test_a_failure_is_reported_and_the_chain_goes_on(self) -> None:
        src = inspect.getsource(cli.nightly)
        block = src[src.index("run_bars_5m") - 400 : src.index("run_market")]
        assert "try:" in block
        assert "except Exception" in block
        assert "raise" not in block.split("except Exception")[1]


class TestTheOneCopy:
    """ADR 218: `wivie` holds the only copy, by the owner's choice."""

    def test_sync_never_ships_it(self) -> None:
        names = {t.name for t in sync._tables(date(2026, 1, 1), "86e91448a65aa40b")}
        assert "bars" in names
        assert "bars_5m" not in names
        assert "bars_5m" not in inspect.getsource(sync)

    def test_backup_never_copies_it(self) -> None:
        assert "bars_5m" not in backup.TABLES
        assert "bars_5m" not in backup.HOURLY_SQL
        assert "bars_5m" not in inspect.getsource(backup)


class TestCommand:
    def test_bars_5m_runs_the_capture_for_the_last_closed_session(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from datetime import datetime
        from zoneinfo import ZoneInfo

        from capitalscan.jobs import poll

        seen: list = []
        monkeypatch.setattr(db_io, "get_engine", lambda: "engine")
        monkeypatch.setattr(cli, "_resolve_tickers", lambda tickers: ["AAPL"])
        monkeypatch.setattr(
            poll, "_now_et", lambda: datetime(2026, 12, 14, 8, 0, tzinfo=ZoneInfo(ET))
        )
        monkeypatch.setattr(cli, "_nightly_end", lambda engine, now: FRIDAY)

        def fake_run(engine, tickers, end, today, **kw):  # noqa: ANN001, ANN003, ANN202
            seen.append((engine, tickers, end, today))
            return ingest.IngestReport(job="bars_5m", run_id="r", rows_written=7)

        monkeypatch.setattr(job, "run_bars_5m", fake_run)
        result = CliRunner().invoke(cli.app, ["bars", "--5m"])
        assert result.exit_code == 0, result.output
        # The command passes the last closed session; the job captures the
        # one before it, so the command cannot fetch a provisional session.
        assert seen == [("engine", ["AAPL"], FRIDAY, TODAY)]
        assert "bars --5m: 7 written" in result.output

    def test_bars_with_no_interval_names_all_three(self) -> None:
        result = CliRunner().invoke(cli.app, ["bars"])
        assert result.exit_code == 1
        assert "--5m" in result.output
