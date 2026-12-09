"""The monthly vendor audit's IO half: its queries, its run, its schedule (ADR 216).

A report, never a repair. These tests pin that it reads only, records one
`runs` row, writes its report, notifies only when a span needs a look, and
fails without a report on a degraded vendor day. No database and no
network: a fake engine answers the three queries and a fake fetch stands in
for Yahoo.
"""

from __future__ import annotations

import inspect
import re
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import pytest

from capitalscan.core.config import VendorAuditParams
from capitalscan.jobs import cli, ingest
from capitalscan.jobs import vendor_audit as job
from capitalscan.jobs.fetch import yahoo

REPO = Path(__file__).resolve().parents[3]
AS_OF = date(2026, 12, 13)


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return list(self._rows)


class _Conn:
    def __init__(self, answers):
        self.answers = answers
        self.calls: list[tuple[str, dict | None]] = []

    def execute(self, stmt, params=None):
        sql = str(stmt)
        self.calls.append((sql, params))
        for needle, rows in self.answers.items():
            if needle in sql:
                if callable(rows):
                    return _Result(rows(params))
                return _Result(rows)
        raise AssertionError(f"unexpected query: {sql}")


class _Engine:
    def __init__(self, answers):
        self.conn = _Conn(answers)

    @contextmanager
    def connect(self):
        yield self.conn

    def begin(self):
        raise AssertionError("the audit must not open a write transaction")


@pytest.fixture
def _fake_runs(monkeypatch):
    recorded: list[ingest.IngestReport] = []

    @contextmanager
    def _run_job(engine, name, params):
        report = ingest.IngestReport(job=name, run_id="test-run-id")
        recorded.append(report)
        yield report

    monkeypatch.setattr(ingest, "run_job", _run_job)
    return recorded


class _Notifier:
    name = "fake"

    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, subject: str, body: str) -> bool:
        self.sent.append((subject, body))
        return True


# Real closes. EMBJ: Yahoo never applied its 4-for-1 of 2026-11-16 and
# serves no 11-16 row. AVB: stored rows before 2026-07-17 lacked its 2.793
# split until the 2026-12-08 repair. AAPL matches. TLAB: Yahoo serves nothing.
D = [date(2026, 7, 15), date(2026, 7, 16), date(2026, 7, 17), date(2026, 7, 20)]
E = [date(2026, 11, n) for n in (12, 13, 16, 17)]
STORED = {
    "AAPL": [(d, c) for d, c in zip(D, [210.0, 211.0, 212.0, 213.0])],
    "AVB": [(d, c) for d, c in zip(D, [559.39, 560.79, 200.5, 201.0])],
    "EMBJ": [(d, c) for d, c in zip(E, [19.87, 19.6825, 18.77, 18.90])],
    "TLAB": [(date(2013, 12, 2), 3.5), (date(2013, 12, 3), 3.5)],
}
VENDOR = {
    "AAPL": [(d, c) for d, c in zip(D, [210.0, 211.0, 212.0, 213.0])],
    "AVB": [(d, c) for d, c in zip(D, [200.28, 200.79, 200.5, 201.0])],
    "EMBJ": [(d, c) for d, c in zip([E[0], E[1], E[3]], [79.48, 78.73, 18.90])],
}
SPLITS = [("AVB", date(2026, 8, 17), 2.793), ("EMBJ", date(2026, 11, 16), 4.0)]
FIRST = {"AAPL": D[0], "AVB": D[0], "EMBJ": E[0], "TLAB": date(2013, 12, 2), "NOBARS": None}


def _stored_rows(params):
    return [(t, d, c, 1000.0) for t in params["tickers"] for d, c in STORED.get(t, [])]


def _split_rows(params):
    return [r for r in SPLITS if r[0] in params["tickers"]]


def _engine() -> _Engine:
    return _Engine(
        {
            "FROM tickers t": [(t, d) for t, d in FIRST.items()],
            "AS day": _stored_rows,
            "FROM corporate_actions": _split_rows,
        }
    )


class _Fetch:
    def __init__(self, served=VENDOR):
        self.served = served
        self.calls: list[tuple[list[str], date, date]] = []

    def __call__(self, tickers, start, end):
        self.calls.append((list(tickers), start, end))
        rows = [
            {"ticker": t, "ts": pd.Timestamp(d), "close": c}
            for t in tickers
            for d, c in self.served.get(t, [])
        ]
        return pd.DataFrame(rows, columns=["ticker", "ts", "close"])


def _run(tmp_path, fetch=None, notifier=None, send=True, **kw):
    return job.run_vendor_audit(
        _engine(),
        AS_OF,
        VendorAuditParams(min_row_coverage=0.5),
        fetch=fetch or _Fetch(),
        send=send,
        notifiers=[notifier] if notifier else [],
        report_dir=tmp_path,
        echo=lambda _line: None,
        **kw,
    )


class TestQueries:
    @pytest.mark.parametrize("sql", [job.TICKERS_SQL, job.STORED_SQL, job.SPLITS_SQL])
    def test_every_query_reads(self, sql: str) -> None:
        for verb in ("UPDATE", "INSERT", "DELETE", "TRUNCATE"):
            assert verb not in sql.upper()

    def test_the_universe_includes_retired_tickers(self) -> None:
        assert "is_active" not in job.TICKERS_SQL

    def test_stored_rows_carry_volume_for_the_seam_report(self) -> None:
        assert "volume::float8 AS volume" in job.STORED_SQL

    def test_daily_bars_only(self) -> None:
        assert "interval = '1d'" in job.STORED_SQL
        assert "interval = '1d'" in job.TICKERS_SQL

    def test_universe_drops_a_ticker_without_bars_and_takes_a_filter(self) -> None:
        got = job.fetch_universe(_engine())  # type: ignore[arg-type]
        assert [t for t, _ in got] == ["AAPL", "AVB", "EMBJ", "TLAB"]
        only = job.fetch_universe(_engine(), ["embj"])  # type: ignore[arg-type]
        assert only == [("EMBJ", E[0])]

    def test_universe_accepts_a_datetime(self) -> None:
        eng = _Engine({"FROM tickers t": [("EA", datetime(2005, 1, 3))]})
        assert job.fetch_universe(eng) == [("EA", date(2005, 1, 3))]  # type: ignore[arg-type]

    def test_vendor_rows_are_keyed_by_session_date(self) -> None:
        frame = pd.DataFrame(
            {"ticker": ["EMBJ"], "ts": [pd.Timestamp("2026-11-13")], "close": [78.73]}
        )
        got = job.vendor_days(frame)
        assert list(got["day"]) == [date(2026, 11, 13)]
        assert job.vendor_days(pd.DataFrame()).empty


class TestRun:
    def test_one_runs_row_that_writes_nothing(self, tmp_path, _fake_runs) -> None:
        result = _run(tmp_path)
        (report,) = _fake_runs
        assert report.job == "vendor_audit"
        assert report.rows_written == 0
        assert report.notes is not None
        assert report.notes.startswith("1 finding(s) need a look: AVB 2026-07-15..2026-07-16")
        assert "vendor side 1 (EMBJ)" in report.notes
        assert "not served 1 ticker(s)" in report.notes
        assert result.notes == report.notes

    def test_each_ticker_is_classified(self, tmp_path, _fake_runs) -> None:
        result = _run(tmp_path)
        kinds = {a.ticker: [s.kind for s in a.spans] for a in result.audits}
        assert kinds == {
            "AAPL": [],
            "AVB": ["stored_unadjusted"],
            "EMBJ": ["vendor_unadjusted"],
            "TLAB": [],
        }

    def test_the_fetch_ends_today_so_the_cache_is_bypassed(self, tmp_path, _fake_runs) -> None:
        fetch = _Fetch()
        _run(tmp_path, fetch=fetch)
        assert all(end == AS_OF for _, _, end in fetch.calls)
        assert yahoo._window_is_recent([], date(2000, 1, 3), date.today())
        assert "_today()" in inspect.getsource(cli.vendor_audit)

    def test_each_batch_starts_at_its_earliest_stored_bar(
        self, tmp_path, _fake_runs, monkeypatch
    ) -> None:
        monkeypatch.setattr(yahoo, "DAILY_BATCH_SIZE", 2)
        fetch = _Fetch()
        _run(tmp_path, fetch=fetch)
        assert [(b, s) for b, s, _ in fetch.calls] == [
            (["AAPL", "AVB"], D[0]),
            (["EMBJ", "TLAB"], date(2013, 12, 2)),
        ]

    def test_the_report_is_written(self, tmp_path, _fake_runs) -> None:
        result = _run(tmp_path)
        assert result.report_path == tmp_path / "2026-12-13.md"
        text = result.report_path.read_text(encoding="utf-8")
        assert "## Spans that need a look (1)" in text
        assert "| AVB | 2026-07-15 | 2026-07-16 | 2 |" in text
        spans = pd.read_csv(tmp_path / "2026-12-13-spans.csv")
        assert sorted(spans["ticker"]) == ["AVB", "EMBJ"]
        assert set(spans.columns) >= {"kind", "ratio", "split_ex_date", "reading"}

    def test_an_empty_section_still_writes_its_header(self, tmp_path, _fake_runs) -> None:
        # The first full run, 2026-12-09, found no seams and wrote a
        # one-byte seams CSV that `pd.read_csv` refuses to parse.
        _run(tmp_path, tickers=["AAPL"])
        for name, column in (("spans", "kind"), ("seams", "split_factor")):
            frame = pd.read_csv(tmp_path / f"2026-12-13-{name}.csv")
            assert frame.empty
            assert {column, "reading"} <= set(frame.columns)

    def test_a_finding_notifies_once(self, tmp_path, _fake_runs) -> None:
        n = _Notifier()
        result = _run(tmp_path, notifier=n)
        (sent,) = n.sent
        assert sent[0] == "CapitalScan vendor audit: 1 finding(s) need a look"
        assert "AVB 2026-07-15 to 2026-07-16" in sent[1]
        assert "EMBJ" not in sent[1]
        assert result.channels_sent == ("fake",)

    def test_no_notify_sends_nothing(self, tmp_path, _fake_runs) -> None:
        n = _Notifier()
        _run(tmp_path, notifier=n, send=False)
        assert n.sent == []

    def test_a_clean_audit_sends_nothing(self, tmp_path, _fake_runs) -> None:
        n = _Notifier()
        result = _run(tmp_path, notifier=n, tickers=["AAPL", "EMBJ"])
        assert n.sent == []
        assert result.notes.startswith("0 findings need a look")

    def test_a_degraded_vendor_day_fails_without_a_report(self, tmp_path, _fake_runs) -> None:
        n = _Notifier()
        with pytest.raises(job.VendorDegraded, match="degraded vendor day"):
            _run(tmp_path, fetch=_Fetch(served={}), notifier=n)
        assert not list(tmp_path.iterdir())
        assert n.sent == []

    def test_a_hand_run_on_named_tickers_skips_the_coverage_floor(
        self, tmp_path, _fake_runs
    ) -> None:
        # One delisted name sinks a short list: AVB and MSGS took six to 67%.
        result = _run(tmp_path, fetch=_Fetch(served={}), tickers=["TLAB"])
        assert result.notes.startswith("0 findings need a look")
        assert "not served 1 ticker(s)" in result.notes


class TestNeverWrites:
    def test_the_job_module_never_writes(self) -> None:
        src = inspect.getsource(job)
        for verb in ("UPDATE ", "INSERT ", "DELETE ", "db_io.upsert", "db_io.append"):
            assert verb not in src


class TestSchedule:
    def _unit(self, kind: str) -> str:
        return (REPO / "scripts" / "systemd" / f"capitalscan-vendor-audit.{kind}").read_text()

    def test_it_runs_under_the_nightly_lock(self) -> None:
        exec_start = re.search(r"^ExecStart=(.+)$", self._unit("service"), re.M)
        assert exec_start is not None
        cmd = exec_start.group(1)
        assert cmd.startswith("/usr/bin/flock -w ")
        assert "reports/nightly/nightly.lock" in cmd
        assert cmd.endswith("cscan vendor-audit")

    def test_it_runs_on_the_first_sunday(self) -> None:
        assert "OnCalendar=Sun *-*-01..07 03:00:00" in self._unit("timer")

    def test_the_installer_installs_it(self) -> None:
        install = (REPO / "scripts" / "systemd" / "install.sh").read_text()
        units = re.search(r"^UNITS=\((.+)\)$", install, re.M)
        assert units is not None
        assert "capitalscan-vendor-audit" in units.group(1).split()

    def test_a_degraded_day_exits_one(self) -> None:
        src = inspect.getsource(cli.vendor_audit)
        assert "except audit_job.VendorDegraded" in src
        assert "typer.Exit(code=1)" in src
