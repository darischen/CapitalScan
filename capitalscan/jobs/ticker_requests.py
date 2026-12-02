"""Tickers requested from the site, built on `wivie` (ADR 212).

The web app inserts a `pending` row into serving's `ticker_requests`. A
timer on `wivie` runs `cscan ticker-requests` every two minutes under the
nightly lock; this module is that command's body. For each pending row,
oldest first, it decides one of four things:

- **defer**: another job is running on research (ADR 060 forbids changing
  `universe` under it). The row stays `pending` and the next tick retries.
- **done, already tracked**: research already has daily bars for it. The
  search would have found it once the next sync shipped it; nothing to build.
- **proposed**: a fund or index Yahoo knows but `ETF_TICKERS` does not list.
  Adding it as a company would let it reach `in_trade` and the training
  population, which ADR 208 forbids, so listing it is a code change the
  owner reviews. The worker opens that PR (`jobs/fund_lists.py`) and the
  row stays `pending` with the link in `detail`. A merged PR builds it once
  `wivie` runs the merged code; a PR closed unmerged makes it `rejected`.
  Without a proposer it is `rejected` outright, as it was before.
- **run**: `cscan add-ticker SYM --ship` (with `--etf` for a listed fund) as
  a subprocess. Exit 0 is `done`; anything else is `failed` with the
  command's last lines, which is where the probe's "unknown symbol" lands.

A subprocess rather than a call into `cli.add_ticker`: the command already
owns every guard, its own `runs` row and its output, and a crash in it must
not take the worker's status write with it.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.engine import Engine

#: Funds and indexes as Yahoo labels them in `Ticker.info["quoteType"]`.
FUND_QUOTE_TYPES: frozenset[str] = frozenset({"ETF", "MUTUALFUND", "INDEX"})

#: Requests taken per tick. Each runs add-ticker (about five minutes for a
#: company with full history, measured on CRSR 2026-11-29), so a short queue
#: drains across ticks instead of one tick holding the nightly lock for an hour.
MAX_PER_TICK = 2

#: Characters of add-ticker output kept in `detail` on a failure.
DETAIL_CHARS = 600

#: add-ticker's own budget: a company's full history is ~5 minutes, so an
#: hour means something is wrong and the lock should be released.
ADD_TICKER_TIMEOUT_SEC = 3600


@dataclass(frozen=True)
class Outcome:
    request_id: int
    symbol: str
    status: str
    detail: str


#: (symbol, etf) -> (exit code, combined output)
Runner = Callable[[str, bool], tuple[int, str]]


class FundPR(Protocol):
    """A PR as the worker reads it. Read-only, so a frozen dataclass fits."""

    @property
    def number(self) -> int: ...

    @property
    def state(self) -> str: ...  # OPEN, MERGED or CLOSED

    @property
    def url(self) -> str: ...


class FundProposer(Protocol):
    """Looks up and opens the PR that lists a fund (`fund_lists.GitHubProposer`)."""

    def find(self, symbol: str) -> FundPR | None: ...

    def open(self, symbol: str, quote_type: str) -> str: ...


#: Pending rows read per tick. Funds waiting on a PR stay pending for days
#: and must not starve the companies behind them, so the read is wider than
#: `MAX_PER_TICK`, which bounds builds rather than rows.
PENDING_SCAN = 50


def pending(serving: Engine, limit: int = MAX_PER_TICK) -> list[tuple[int, str]]:
    """Oldest pending requests, `(id, symbol)`."""
    with serving.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT id, symbol FROM ticker_requests WHERE status = 'pending' "
                "ORDER BY requested_at, id LIMIT :n"
            ),
            {"n": limit},
        ).fetchall()
    return [(int(r[0]), str(r[1])) for r in rows]


def already_tracked(research: Engine, symbol: str) -> bool:
    """Research holds daily bars for it, so there is nothing to build."""
    with research.connect() as conn:
        return bool(
            conn.execute(
                text("SELECT EXISTS (SELECT 1 FROM bars WHERE ticker = :t AND interval = '1d')"),
                {"t": symbol},
            ).scalar_one()
        )


#: A `running` row older than this was orphaned by a killed worker.
STALE_RUNNING_HOURS = 2


def reap_stale(serving: Engine, hours: int = STALE_RUNNING_HOURS) -> int:
    """Fail `running` rows a killed worker left behind.

    Without this a request whose worker died stays `running` forever, and
    the one-open-request index then refuses every later request for that
    symbol. Two hours is past add-ticker's own one-hour timeout, and a
    normal run is about five minutes.
    """
    with serving.begin() as conn:
        result = conn.execute(
            text(
                "UPDATE ticker_requests SET status = 'failed', finished_at = now(), "
                "detail = 'the worker stopped before this finished; request it again' "
                "WHERE status = 'running' "
                "AND started_at < now() - make_interval(hours => :h)"
            ),
            {"h": hours},
        )
    return int(result.rowcount or 0)


def mark(serving: Engine, request_id: int, status: str, detail: str | None = None) -> None:
    """Move one request to `status`. `running` stamps `started_at`; every
    terminal status stamps `finished_at`."""
    stamp = "started_at = now()" if status == "running" else "finished_at = now()"
    with serving.begin() as conn:
        conn.execute(
            text(f"UPDATE ticker_requests SET status = :s, detail = :d, {stamp} WHERE id = :id"),
            {"s": status, "d": detail, "id": request_id},
        )


def note(serving: Engine, request_id: int, detail: str) -> None:
    """Change a pending request's `detail` only. No timestamp moves."""
    with serving.begin() as conn:
        conn.execute(
            text(
                "UPDATE ticker_requests SET detail = :d "
                "WHERE id = :id AND detail IS DISTINCT FROM :d"
            ),
            {"d": detail, "id": request_id},
        )


def subprocess_runner(symbol: str, etf: bool) -> tuple[int, str]:
    """`cscan add-ticker SYM --ship`, from this interpreter's venv."""
    cscan = Path(sys.executable).with_name("cscan")
    args = [str(cscan), "add-ticker", symbol, "--ship"] + (["--etf"] if etf else [])
    # A wide console so `rich` does not wrap add-ticker's verdict across
    # lines, and stderr first so that verdict (stdout) is what ends the text.
    env = {**os.environ, "COLUMNS": "400"}
    try:
        done = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=ADD_TICKER_TIMEOUT_SEC,
            check=False,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return 124, f"add-ticker ran past {ADD_TICKER_TIMEOUT_SEC}s and was stopped"
    return done.returncode, (done.stderr or "") + (done.stdout or "")


def summarize(symbol: str, code: int, output: str) -> str:
    """What the popup should say, in the site's words rather than the CLI's.

    The popup shows the last line of `detail`. For the failure people will
    actually hit, a mistyped symbol, add-ticker's probe message names a CLI
    flag and yfinance adds 404 noise around it (ZZQXNOPE, 2026-11-30), so
    that case gets a plain sentence. Anything else keeps the command's own
    tail, which is what someone debugging it on `wivie` needs.
    """
    if code != 0 and "Yahoo has no bars in the last" in output:
        return f"Yahoo has no recent prices for {symbol}. Check the spelling."
    return tail(output)


#: Characters `rich` draws its error panels with.
_BOX = "│─╭╮╰╯"


def unbox(output: str) -> str:
    """`output` with `rich` panel borders removed and each line trimmed.

    typer prints a usage error inside a panel, so the end of the output is
    a border line, and that border was all `detail` kept for IWM on
    2026-12-02 ("No such option: --ship" was inside the box).
    """
    lines = (line.strip().strip(_BOX).strip() for line in output.splitlines())
    return "\n".join(line for line in lines if line)


def tail(output: str, limit: int = DETAIL_CHARS) -> str:
    """The end of a command's output, where its verdict is."""
    output = unbox(output).strip()
    return output if len(output) <= limit else "…" + output[-limit:]


def process(
    serving: Engine,
    research: Engine,
    *,
    jobs_running: Callable[[], list[object]],
    quote_type: Callable[[str], str | None],
    etf_tickers: frozenset[str] | set[str],
    runner: Runner = subprocess_runner,
    proposer: FundProposer | None = None,
    limit: int = MAX_PER_TICK,
) -> list[Outcome]:
    """Take pending requests through the outcomes above, building at most `limit`.

    Returns what happened to each request it decided or moved. A deferred
    request, or a fund whose PR is still open, is not in the list.
    """
    outcomes: list[Outcome] = []
    built = 0
    reap_stale(serving)
    for request_id, symbol in pending(serving, PENDING_SCAN):
        if built >= limit:
            break
        if jobs_running():
            # Checked per request, not once: the previous request's
            # add-ticker is itself a job while it runs.
            break
        if already_tracked(research, symbol):
            detail = "already tracked; it reaches search with the next sync"
            mark(serving, request_id, "done", detail)
            outcomes.append(Outcome(request_id, symbol, "done", detail))
            continue
        etf = symbol in etf_tickers
        kind = "" if etf else (quote_type(symbol) or "").upper()
        if kind in FUND_QUOTE_TYPES:
            outcome = _fund(serving, request_id, symbol, kind, proposer)
            if outcome is not None:
                outcomes.append(outcome)
                built += outcome.status == "proposed"
            continue
        built += 1
        mark(serving, request_id, "running")
        code, output = runner(symbol, etf)
        status = "done" if code == 0 else "failed"
        detail = summarize(symbol, code, output)
        mark(serving, request_id, status, detail)
        outcomes.append(Outcome(request_id, symbol, status, detail))
    return outcomes


def _fund(
    serving: Engine,
    request_id: int,
    symbol: str,
    kind: str,
    proposer: FundProposer | None,
) -> Outcome | None:
    """An unlisted fund: propose it, or follow the PR already proposed."""
    if proposer is None:
        detail = (
            "a fund or index; adding one needs ETF_TICKERS and "
            "SEC_NON_FILER_TICKERS updated first (ADR 147, ADR 154)"
        )
        mark(serving, request_id, "rejected", detail)
        return Outcome(request_id, symbol, "rejected", detail)
    try:
        pr = proposer.find(symbol)
        if pr is None:
            url = proposer.open(symbol, kind)
            detail = f"A fund. Waiting for the owner to approve it: {url}"
            note(serving, request_id, detail)
            return Outcome(request_id, symbol, "proposed", detail)
    except Exception as exc:  # noqa: BLE001 - the request must not stay stuck
        detail = tail(str(exc)) + "\nCould not open the approval request. Try again later."
        mark(serving, request_id, "failed", detail)
        return Outcome(request_id, symbol, "failed", detail)
    if pr.state == "CLOSED":
        detail = f"The owner declined this fund: {pr.url}"
        mark(serving, request_id, "rejected", detail)
        return Outcome(request_id, symbol, "rejected", detail)
    if pr.state == "MERGED":
        detail = f"Approved. It builds once the research machine runs the new code: {pr.url}"
    else:
        detail = f"A fund. Waiting for the owner to approve it: {pr.url}"
    note(serving, request_id, detail)
    return None
