"""The nightly's listing check: its query, its fetcher, its `runs` row, its place.

A report, never an action. These tests pin that it reads only, that it
records one `runs` row with the findings in `notes`, that a thin vendor
answer fails the run instead of reporting absences, and that a failure
cannot fail the nightly.
"""

from __future__ import annotations

import inspect
from contextlib import contextmanager

import pandas as pd
import pytest

from capitalscan.core.config import ListingCheckParams
from capitalscan.core.listing_check import Listing
from capitalscan.jobs import cli, ingest
from capitalscan.jobs import listing_check as job
from capitalscan.jobs.fetch import yahoo


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return list(self._rows)


class _Conn:
    def __init__(self, rows):
        self.rows = rows
        self.sql: list[str] = []

    def execute(self, stmt, params=None):
        self.sql.append(str(stmt))
        return _Result(self.rows)


class _Engine:
    def __init__(self, tickers):
        self.conn = _Conn([(t,) for t in tickers])

    @contextmanager
    def connect(self):
        yield self.conn

    def begin(self):
        raise AssertionError("the check must not open a write transaction")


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


def _fetch(answers: dict[str, tuple[str, str]]):
    def fetch(tickers):
        return {t: Listing(t, qt, ex, t) for t, (qt, ex) in answers.items() if t in tickers}

    return fetch


class TestQuery:
    def test_reads_active_tickers_only(self) -> None:
        assert "WHERE is_active" in job.ACTIVE_SQL
        for verb in ("UPDATE", "INSERT", "DELETE"):
            assert verb not in job.ACTIVE_SQL.upper()

    def test_fetch_active_maps_rows(self) -> None:
        eng = _Engine(["AAPL", "QQQ"])
        assert job.fetch_active(eng) == ["AAPL", "QQQ"]  # type: ignore[arg-type]


class TestRun:
    def test_records_one_runs_row_with_findings(self, _fake_runs) -> None:
        eng = _Engine(["AAPL", "CSRA", "SBNY", "QQQ"] + [f"T{i}" for i in range(20)])
        answers = {"AAPL": ("EQUITY", "NMS"), "CSRA": ("ETF", "PCX"), "SBNY": ("EQUITY", "PNK")}
        answers |= {"QQQ": ("ETF", "NGM")} | {f"T{i}": ("EQUITY", "NYQ") for i in range(20)}
        lines: list[str] = []
        found = job.run_listing_check(
            eng,  # type: ignore[arg-type]
            ListingCheckParams(),
            echo=lines.append,
            fetch=_fetch(answers),
        )
        assert [(f.ticker, f.kind) for f in found] == [("CSRA", "type"), ("SBNY", "otc")]
        (report,) = _fake_runs
        assert report.job == "listing_check"
        assert report.rows_written == 0
        assert report.notes is not None
        assert report.notes.startswith("2 finding(s) in 24 active ticker(s)")
        assert len(lines) == 3

    def test_a_thin_vendor_answer_fails_instead_of_reporting(self, _fake_runs) -> None:
        eng = _Engine(["AAPL", "MSFT", "NVDA"])
        with pytest.raises(job.VendorDegraded):
            job.run_listing_check(
                eng,  # type: ignore[arg-type]
                echo=lambda _s: None,
                fetch=_fetch({"AAPL": ("EQUITY", "NMS")}),
            )

    def test_clean_prints_one_line(self, _fake_runs) -> None:
        eng = _Engine(["AAPL"])
        lines: list[str] = []
        got = job.run_listing_check(
            eng,  # type: ignore[arg-type]
            echo=lines.append,
            fetch=_fetch({"AAPL": ("EQUITY", "NMS")}),
        )
        assert got == []
        assert lines == ["listing_check: 0 finding(s) in 1 active ticker(s)"]


class TestFetcher:
    def test_batches_and_maps_the_quote_fields(self, monkeypatch) -> None:
        calls: list[list[str]] = []

        def fake(symbols):
            calls.append(list(symbols))
            return {
                "quoteResponse": {
                    "result": [
                        {"symbol": s, "quoteType": "EQUITY", "exchange": "NYQ", "longName": s}
                        for s in symbols
                        if s != "GONE"
                    ]
                }
            }

        monkeypatch.setattr(yahoo, "_download_quotes", fake)
        # `rate_limited` resolves `time.sleep` at call time.
        monkeypatch.setattr("capitalscan.jobs.fetch.base.time.sleep", lambda _s: None)
        tickers = [f"T{i:03d}" for i in range(yahoo.QUOTE_BATCH_SIZE + 5)] + ["GONE"]
        frame = yahoo.fetch_listings(tickers)
        assert len(calls) == 2
        assert list(frame.columns) == ["ticker", "quote_type", "exchange", "name"]
        assert len(frame) == len(tickers) - 1
        assert "GONE" not in set(frame["ticker"])

    def test_yahoo_listings_keys_on_the_echoed_symbol(self, monkeypatch) -> None:
        frame = pd.DataFrame(
            [{"ticker": "BRK-B", "quote_type": "EQUITY", "exchange": "NYQ", "name": "Berkshire"}]
        )
        monkeypatch.setattr(yahoo, "fetch_listings", lambda tickers: frame)
        got = job.yahoo_listings(["BRK-B"])
        assert got == {"BRK-B": Listing("BRK-B", "EQUITY", "NYQ", "Berkshire")}


class TestNightlyPlacement:
    def _src(self) -> str:
        return inspect.getsource(cli.nightly)

    def test_it_runs_after_the_stale_report_and_before_indicators(self) -> None:
        src = self._src()
        assert src.index("run_stale_ticker_report(") < src.index("run_listing_check(")
        assert src.index("run_listing_check(") < src.index("compute.run_indicators(")

    def test_a_failure_is_reported_not_fatal(self) -> None:
        lines = self._src().splitlines()
        call = next(i for i, ln in enumerate(lines) if "run_listing_check(" in ln)
        assert any(ln.strip() == "try:" for ln in lines[call - 4 : call])
        after = "\n".join(lines[call : call + 4])
        assert "except Exception" in after

    def test_the_job_module_never_writes(self) -> None:
        src = inspect.getsource(job)
        for verb in ("UPDATE ", "INSERT ", "DELETE ", "db_io.upsert", "db_io.append"):
            assert verb not in src
