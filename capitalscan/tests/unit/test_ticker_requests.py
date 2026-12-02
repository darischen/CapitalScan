"""ADR 212: the worker that builds tickers requested from the site.

Engines are fakes that answer the module's few statements and record every
status write, so each test reads as a request's lifecycle.
"""

from __future__ import annotations

from typing import Any

from capitalscan.jobs import ticker_requests as tr


class _Result:
    def __init__(self, rows: list[tuple] | None = None, scalar: Any = None, rowcount: int = 0):
        self._rows = rows or []
        self._scalar = scalar
        self.rowcount = rowcount

    def fetchall(self) -> list[tuple]:
        return self._rows

    def scalar_one(self) -> Any:
        return self._scalar


class _Conn:
    def __init__(self, engine: _Engine):
        self.engine = engine

    def __enter__(self) -> _Conn:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, stmt: Any, params: dict | None = None) -> _Result:
        sql = str(stmt)
        params = params or {}
        self.engine.statements.append((sql, params))
        if sql.startswith("SELECT id, symbol FROM ticker_requests"):
            open_rows = [(i, s) for i, s, st in self.engine.queue if st == "pending"]
            return _Result(rows=open_rows[: params["n"]])
        if sql.startswith("SELECT EXISTS"):
            return _Result(scalar=params["t"] in self.engine.tracked)
        if sql.startswith("UPDATE ticker_requests SET status = :s"):
            self.engine.writes.append((params["id"], params["s"], params["d"]))
            self.engine.queue = [
                (i, s, params["s"] if i == params["id"] else st) for i, s, st in self.engine.queue
            ]
            return _Result(rowcount=1)
        if sql.startswith("UPDATE ticker_requests SET detail = :d"):
            self.engine.notes.append((params["id"], params["d"]))
            return _Result(rowcount=1)
        if sql.startswith("UPDATE ticker_requests SET status = 'failed'"):
            return _Result(rowcount=self.engine.stale)
        raise AssertionError(f"unexpected SQL: {sql}")


class _Engine:
    def __init__(
        self,
        queue: list[tuple[int, str]] | None = None,
        tracked: set[str] | None = None,
        stale: int = 0,
    ):
        self.queue = [(i, s, "pending") for i, s in (queue or [])]
        self.tracked = tracked or set()
        self.stale = stale
        self.statements: list[tuple[str, dict]] = []
        self.writes: list[tuple[int, str, str | None]] = []
        self.notes: list[tuple[int, str]] = []

    def connect(self) -> _Conn:
        return _Conn(self)

    def begin(self) -> _Conn:
        return _Conn(self)


def _run(
    serving: _Engine,
    research: _Engine | None = None,
    *,
    busy: bool = False,
    quote: dict[str, str] | None = None,
    etfs: frozenset[str] = frozenset(),
    exit_code: int = 0,
    output: str = "add-ticker: done",
    proposer: object | None = None,
):
    calls: list[tuple[str, bool]] = []

    def runner(symbol: str, etf: bool) -> tuple[int, str]:
        calls.append((symbol, etf))
        return exit_code, output

    outcomes = tr.process(
        serving,  # type: ignore[arg-type]
        research or _Engine(),  # type: ignore[arg-type]
        jobs_running=lambda: ["nightly"] if busy else [],
        quote_type=lambda s: (quote or {}).get(s),
        etf_tickers=etfs,
        runner=runner,
        proposer=proposer,  # type: ignore[arg-type]
    )
    return outcomes, calls


def test_a_company_is_built_and_marked_done() -> None:
    serving = _Engine(queue=[(1, "CRSR")])
    outcomes, calls = _run(serving, quote={"CRSR": "EQUITY"})
    assert calls == [("CRSR", False)]
    assert [w[:2] for w in serving.writes] == [(1, "running"), (1, "done")]
    assert outcomes[0].status == "done"


def test_a_failed_add_ticker_is_failed_with_its_last_lines() -> None:
    serving = _Engine(queue=[(1, "ZZQXNOPE")])
    outcomes, _ = _run(serving, exit_code=1, output="probe: no bars\nerror: ZZQXNOPE unknown")
    assert outcomes[0].status == "failed"
    assert outcomes[0].detail.endswith("ZZQXNOPE unknown")
    assert serving.writes[-1][1] == "failed"


def test_nothing_runs_while_another_job_holds_research() -> None:
    """ADR 060: `universe` must not change under a running job. The request
    stays pending and is not reported, because nothing happened to it."""
    serving = _Engine(queue=[(1, "CRSR")])
    outcomes, calls = _run(serving, busy=True)
    assert outcomes == [] and calls == [] and serving.writes == []


def test_an_unlisted_fund_is_rejected_before_anything_is_written() -> None:
    """ADR 208: added as a company, a fund could reach `in_trade` and the
    training population."""
    serving = _Engine(queue=[(1, "SCHD")])
    outcomes, calls = _run(serving, quote={"SCHD": "ETF"})
    assert calls == []
    assert outcomes[0].status == "rejected"
    assert "ETF_TICKERS" in outcomes[0].detail


def test_a_listed_fund_is_built_with_the_etf_flag() -> None:
    serving = _Engine(queue=[(1, "VGT")])
    _, calls = _run(serving, quote={"VGT": "ETF"}, etfs=frozenset({"VGT"}))
    assert calls == [("VGT", True)]


def test_an_index_quote_type_is_a_fund_too() -> None:
    serving = _Engine(queue=[(1, "^RUT")])
    outcomes, calls = _run(serving, quote={"^RUT": "INDEX"})
    assert calls == [] and outcomes[0].status == "rejected"


def test_an_unknown_quote_type_leaves_the_decision_to_add_tickers_probe() -> None:
    serving = _Engine(queue=[(1, "NEWCO")])
    _, calls = _run(serving, quote={})
    assert calls == [("NEWCO", False)]


def test_a_ticker_research_already_has_is_done_without_a_build() -> None:
    serving = _Engine(queue=[(1, "AAPL")])
    outcomes, calls = _run(serving, research=_Engine(tracked={"AAPL"}))
    assert calls == []
    assert outcomes[0].status == "done"
    assert "already tracked" in outcomes[0].detail


def test_requests_are_taken_oldest_first_and_capped_per_tick() -> None:
    serving = _Engine(queue=[(1, "AAA"), (2, "BBB"), (3, "CCC")])
    _, calls = _run(serving)
    assert [c[0] for c in calls] == ["AAA", "BBB"]
    assert serving.queue[2][2] == "pending"


def test_orphaned_running_rows_are_failed_first() -> None:
    serving = _Engine(queue=[(1, "CRSR")], stale=1)
    _run(serving)
    first_sql = serving.statements[0][0]
    assert first_sql.startswith("UPDATE ticker_requests SET status = 'failed'")
    assert "status = 'running'" in first_sql


def test_detail_keeps_the_end_of_long_output() -> None:
    long = "x" * 5000 + "the verdict"
    out = tr.tail(long)
    assert out.endswith("the verdict")
    assert len(out) <= tr.DETAIL_CHARS + 1


def test_a_mistyped_symbol_gets_a_plain_sentence() -> None:
    serving = _Engine(queue=[(1, "ZZQXNOPE")])
    noisy = chr(10).join(
        [
            "HTTP Error 404: Quote not found",
            "error: Yahoo has no bars in the last 14 days for ZZQXNOPE. Nothing was written.",
            "['ZZQXNOPE']: possibly delisted; no timezone found",
        ]
    )
    outcomes, _ = _run(serving, exit_code=1, output=noisy)
    assert outcomes[0].detail == "Yahoo has no recent prices for ZZQXNOPE. Check the spelling."


def test_other_failures_keep_the_commands_own_tail() -> None:
    assert tr.summarize("X", 1, "error: something else") == "error: something else"
    assert tr.summarize("X", 0, "add-ticker: done") == "add-ticker: done"


# ---------------------------------------------------------------------------
# An unlisted fund becomes a PR the owner reviews (ADR 212, 2026-11-30)
# ---------------------------------------------------------------------------


class _PR:
    def __init__(self, number: int, state: str):
        self.number = number
        self.state = state
        self.url = f"https://github.com/o/r/pull/{number}"


class _Proposer:
    def __init__(self, prs: dict[str, _PR] | None = None, fail: bool = False):
        self.prs = prs or {}
        self.fail = fail
        self.opened: list[tuple[str, str]] = []

    def find(self, symbol: str) -> _PR | None:
        return self.prs.get(symbol)

    def open(self, symbol: str, quote_type: str) -> str:
        if self.fail:
            raise RuntimeError("gh: not logged in")
        self.opened.append((symbol, quote_type))
        self.prs[symbol] = _PR(200 + len(self.opened), "OPEN")
        return self.prs[symbol].url


def test_an_unlisted_fund_opens_a_pr_and_stays_pending() -> None:
    serving = _Engine(queue=[(1, "SCHD")])
    proposer = _Proposer()
    outcomes, calls = _run(serving, quote={"SCHD": "ETF"}, proposer=proposer)
    assert calls == [] and serving.writes == []
    assert proposer.opened == [("SCHD", "ETF")]
    assert outcomes[0].status == "proposed"
    assert serving.queue[0][2] == "pending"
    assert serving.notes[-1][1].endswith("/pull/201")


def test_an_open_pr_is_not_opened_twice() -> None:
    serving = _Engine(queue=[(1, "SCHD")])
    proposer = _Proposer({"SCHD": _PR(7, "OPEN")})
    outcomes, _ = _run(serving, quote={"SCHD": "ETF"}, proposer=proposer)
    assert proposer.opened == [] and outcomes == []
    assert "Waiting for the owner" in serving.notes[-1][1]


def test_a_merged_pr_waits_for_the_new_code() -> None:
    """Merged is approved, but this process still runs the old lists. It
    must not build the fund as a company in the meantime."""
    serving = _Engine(queue=[(1, "SCHD")])
    outcomes, calls = _run(
        serving, quote={"SCHD": "ETF"}, proposer=_Proposer({"SCHD": _PR(7, "MERGED")})
    )
    assert calls == [] and outcomes == [] and serving.writes == []
    assert serving.notes[-1][1].startswith("Approved.")


def test_a_closed_pr_rejects_the_request() -> None:
    serving = _Engine(queue=[(1, "SCHD")])
    outcomes, _ = _run(
        serving, quote={"SCHD": "ETF"}, proposer=_Proposer({"SCHD": _PR(7, "CLOSED")})
    )
    assert outcomes[0].status == "rejected"
    assert "declined" in outcomes[0].detail


def test_a_proposer_failure_fails_the_request_instead_of_looping() -> None:
    serving = _Engine(queue=[(1, "SCHD")])
    outcomes, _ = _run(serving, quote={"SCHD": "ETF"}, proposer=_Proposer(fail=True))
    assert outcomes[0].status == "failed"
    assert "not logged in" in outcomes[0].detail


def test_funds_waiting_on_a_pr_do_not_starve_companies() -> None:
    serving = _Engine(queue=[(1, "SCHD"), (2, "VYM"), (3, "JEPI"), (4, "CRSR")])
    proposer = _Proposer({s: _PR(i, "OPEN") for i, s in enumerate(["SCHD", "VYM", "JEPI"])})
    quote = {"SCHD": "ETF", "VYM": "ETF", "JEPI": "ETF", "CRSR": "EQUITY"}
    _, calls = _run(serving, quote=quote, proposer=proposer)
    assert calls == [("CRSR", False)]


def test_once_the_lists_hold_it_a_requested_fund_builds_as_a_fund() -> None:
    serving = _Engine(queue=[(1, "SCHD")])
    proposer = _Proposer({"SCHD": _PR(7, "MERGED")})
    _, calls = _run(serving, quote={"SCHD": "ETF"}, etfs=frozenset({"SCHD"}), proposer=proposer)
    assert calls == [("SCHD", True)]


def test_a_rich_error_panel_keeps_its_message_not_its_border() -> None:
    """IWM, 2026-12-02: the popup showed only box-drawing characters."""
    panel = (
        "Usage: cscan add-ticker [OPTIONS] {engine} {tickers}...\n"
        "╭─ Error ───╮\n"
        "│ No such option: --ship (Possible options: --help) │\n"
        "╰────────╯\n"
    )
    detail = tr.summarize("IWM", 2, panel)
    assert detail.splitlines()[-1] == "No such option: --ship (Possible options: --help)"
