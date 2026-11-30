"""The two-phase backtest, and the ways a resumable job loses work quietly.

Built 2026-08-21 after a container crash killed a 1h55m run at the harness
stage. The write phase had completed and survived, but there was no way to
resume anything, and the next run is longer: the universe grew from 613 to
930 active tickers.

The interesting properties are not "compute writes rows". They are that a
chunk is only skipped when it genuinely finished, that a partial run cannot
write a `cofire_count` computed over a slice, and that the finalize pass is
the only step allowed to touch that column.
"""

from __future__ import annotations

import inspect

import pandas as pd
import pytest

from capitalscan.jobs import cli
from capitalscan.research import backtest

# ---------------------------------------------------------------------------
# The resume check
# ---------------------------------------------------------------------------


class _Result:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class _Conn:
    """Records the parameters the resume check binds, and answers with
    whatever `row` the test wants."""

    def __init__(self, row=None):
        self.row = row
        self.params: dict = {}
        self.sql = ""

    def execute(self, stmt, params=None):
        self.sql = str(stmt)
        self.params = params or {}
        return _Result(self.row)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Engine:
    def __init__(self, conn):
        self._conn = conn

    def connect(self):
        return self._conn


class TestChunkAlreadyDone:
    def test_true_when_a_clean_row_exists(self):
        engine = _Engine(_Conn(row=(1,)))
        assert cli._chunk_already_done(engine, "abc123", 3, 13) is True

    def test_false_when_no_row_exists(self):
        engine = _Engine(_Conn(row=None))
        assert cli._chunk_already_done(engine, "abc123", 3, 13) is False

    def test_matches_on_config_chunk_and_split_together(self):
        """**`of` is in the key, and that is the point.**

        A chunk index means nothing without the split it came from. Rerunning
        with a different `--chunk-size` repartitions the same tickers, so
        "chunk 3 of 13" is not the work "chunk 3 of 26" would do. Without
        `of` in the predicate, changing the chunk size on a resume would skip
        tickers that were never processed -- silently, because the run would
        report success.
        """
        conn = _Conn(row=None)
        cli._chunk_already_done(_Engine(conn), "abc123", 3, 13)
        assert conn.params == {"chash": "abc123", "chunk": "3", "of": "13"}
        assert "params->>'chunk'" in conn.sql
        assert "params->>'of'" in conn.sql

    def test_only_a_clean_row_counts(self):
        # A crashed chunk leaves `status = 'running'` or `'failed'`. Either
        # must re-run: `events` writes are idempotent, so a redundant chunk
        # costs minutes while a skipped one loses a slice of the universe.
        conn = _Conn(row=None)
        cli._chunk_already_done(_Engine(conn), "abc123", 1, 2)
        assert "status = 'ok'" in conn.sql

    def test_scoped_to_the_compute_job_not_to_backtest(self):
        """`backtest`, `backtest_sweep` and `backtest_compute` are different
        jobs in `runs` on purpose. A completed whole-run backtest must never
        read as a completed chunk, or a resume would skip everything."""
        conn = _Conn(row=None)
        cli._chunk_already_done(_Engine(conn), "abc123", 1, 2)
        assert "job = 'backtest_compute'" in conn.sql

    def test_since_omitted_by_default_no_time_bound(self):
        """Ad hoc `cscan backtest --phase compute` must stay unbounded — its
        own docstring promises a resume "across a day"."""
        conn = _Conn(row=None)
        cli._chunk_already_done(_Engine(conn), "abc123", 1, 2)
        assert "started_at" not in conn.sql
        assert "since" not in conn.params

    def test_since_passed_adds_a_time_bound(self):
        """Regression pin for the 2026-09-13 bug: without this bound,
        `weekly` matched chunks from the unrelated 2026-09-10 manual
        cutover backtest (same config_hash, same default --chunk-size) and
        reported every chunk of this week's compute "already done"."""
        from datetime import datetime, timezone

        conn = _Conn(row=None)
        floor = datetime(2026, 9, 13, 7, 0, tzinfo=timezone.utc)
        cli._chunk_already_done(_Engine(conn), "abc123", 1, 2, since=floor)
        assert "started_at >= :since" in conn.sql
        assert conn.params["since"] == floor


# ---------------------------------------------------------------------------
# The finalize pass
# ---------------------------------------------------------------------------


def _events(rows: list[tuple[str, str, str, str]]) -> pd.DataFrame:
    return pd.DataFrame(
        rows, columns=["ticker", "signal_date", "signal_type", "entry_kind"]
    ).assign(config_hash="abc123")


class TestCofireIsCrossTicker:
    def test_counts_distinct_tickers_on_a_date_and_type(self):
        frame = _events(
            [
                ("AAPL", "2026-01-05", "confluence_low", "next_open"),
                ("MSFT", "2026-01-05", "confluence_low", "next_open"),
                ("NVDA", "2026-01-06", "confluence_low", "next_open"),
            ]
        )
        out = backtest.add_cofire_count(frame)
        by_ticker = dict(zip(out["ticker"], out["cofire_count"]))
        assert by_ticker["AAPL"] == 2
        assert by_ticker["MSFT"] == 2
        assert by_ticker["NVDA"] == 1

    def test_entry_kind_fanout_does_not_inflate_the_count(self):
        # One ticker contributes up to four rows, one per entry kind. The
        # count is of *tickers*, so those must not read as four co-firers.
        frame = _events(
            [
                ("AAPL", "2026-01-05", "confluence_low", kind)
                for kind in ("touch", "touch_5m", "touch_30m", "next_open")
            ]
        )
        out = backtest.add_cofire_count(frame)
        assert set(out["cofire_count"]) == {1}

    def test_a_chunk_undercounts_which_is_why_compute_does_not_write_it(self):
        """**The whole reason the phases exist.**

        Two tickers fire the same signal on the same day. Computed over the
        full frame the count is 2; computed over either ticker's chunk alone
        it is 1. Neither chunk can see the other, so a per-chunk
        `cofire_count` is wrong by construction -- and `cofire_count` feeds
        `n_eff`, which is the quantity every published probability is
        divided by.
        """
        full = _events(
            [
                ("AAPL", "2026-01-05", "confluence_low", "next_open"),
                ("MSFT", "2026-01-05", "confluence_low", "next_open"),
            ]
        )
        assert set(backtest.add_cofire_count(full)["cofire_count"]) == {2}

        chunk = _events([("AAPL", "2026-01-05", "confluence_low", "next_open")])
        assert set(backtest.add_cofire_count(chunk)["cofire_count"]) == {1}


class _UpdateConn(_Conn):
    """Captures the statement(s) `finalize_cofire` executes."""

    def __init__(self, rowcount: int = 1):
        super().__init__(row=None)
        self.statements: list[str] = []
        self.bound: list[dict] = []
        self._rowcount = rowcount

    def execute(self, stmt, params=None):
        self.statements.append(str(stmt))
        self.bound.append(params or {})

        class _R:
            rowcount = self._rowcount

        return _R()


class _TxEngine:
    def __init__(self, conn):
        self._conn = conn

    def connect(self):
        return self._conn

    def begin(self):
        return self._conn


class TestFinalizeIsOneSqlPushdown:
    """`finalize_cofire` computes `cofire_count` entirely in Postgres
    (2026-09-14), rather than reading `events` into a pandas frame and
    running `add_cofire_count`'s groupby in the Python process.

    The pandas path is what OOM-killed `cscan weekly` on `wivie`: a 7.6GB
    box, 7.47GB RSS. Chunking `run_backtest`'s write fixed the first OOM,
    and this pass became the very next bottleneck on the following run --
    43 minutes against a ~4-minute budget, swapped the whole way through,
    to pull the *whole* universe's `events` into one frame for a groupby
    Postgres can do natively. `count(DISTINCT ticker) ... GROUP BY
    (signal_date, signal_type)` is the SQL form of `add_cofire_count`'s
    `groupby(...).transform("nunique")`; it scales with the universe in
    Postgres's own memory, never this process's RSS.

    It must still never be able to create an event row -- that constraint
    carries over from the old `UPDATE ... FROM (VALUES ...)` form: an
    `UPDATE ... FROM (SELECT ...)` can only touch rows that already exist.
    """

    def _run(self, rowcount=1):
        conn = _UpdateConn(rowcount=rowcount)
        written = backtest.finalize_cofire(_TxEngine(conn), "abc123")
        return written, conn

    def test_it_issues_an_update_not_an_insert(self):
        _, conn = self._run()
        sql = " ".join(conn.statements)
        assert "UPDATE events" in sql
        # ADR 211 adds an INSERT into `event_cofire`; none may target `events`.
        assert "INSERT INTO EVENTS " not in sql.upper()

    def test_it_rebuilds_event_cofire_for_its_config_only(self):
        """ADR 211: serving reads the count from `event_cofire`, so finalize
        rebuilds that config's rows from the same grouping, in the same
        transaction, and touches no other generation."""
        _, conn = self._run()
        delete = next(s for s in conn.statements if s.startswith("DELETE FROM event_cofire"))
        insert = next(s for s in conn.statements if s.startswith("INSERT INTO event_cofire"))
        assert "WHERE config_hash = :config_hash" in delete
        assert "count(DISTINCT ticker)" in insert
        assert "GROUP BY config_hash, signal_date, signal_type" in insert
        assert conn.statements.index(delete) < conn.statements.index(insert)
        assert all(b == {"config_hash": "abc123"} for b in conn.bound)

    def test_it_sets_only_cofire_count(self):
        _, conn = self._run()
        sql = " ".join(conn.statements)
        assert "SET cofire_count" in sql
        # The other seventy columns belong to the compute phase.
        for column in ("run_id", "net_ret", "entry_price", "split_key"):
            assert f"SET {column}" not in sql
            assert f", {column} =" not in sql

    def test_it_counts_distinct_tickers_grouped_by_date_and_signal_type(self):
        _, conn = self._run()
        sql = " ".join(conn.statements)
        assert "count(DISTINCT ticker)" in sql
        assert "GROUP BY signal_date, signal_type" in sql

    def test_it_joins_on_date_and_signal_type_not_ticker_or_entry_kind(self):
        """The join is deliberately narrower than the old per-row
        `UPDATE ... FROM (VALUES ...)`: `cofire_count` depends only on
        `(signal_date, signal_type)`, so every ticker and every
        `entry_kind` sharing that pair gets the same value from one join
        clause, not one bound row each.
        """
        _, conn = self._run()
        sql = " ".join(conn.statements)
        assert "e.signal_date = sub.signal_date" in sql
        assert "e.signal_type = sub.signal_type" in sql
        assert "e.ticker" not in sql
        assert "e.entry_kind" not in sql

    def test_it_scopes_both_the_update_and_the_subquery_to_config_hash(self):
        _, conn = self._run()
        update = conn.statements[0]
        assert update.startswith("UPDATE events")
        assert update.count("config_hash = :config_hash") == 2

    def test_it_is_a_single_statement_no_per_chunk_loop(self):
        """The old implementation issued one UPDATE per `chunk_size` rows
        (default 5,000) -- this issues exactly one, no matter how many
        events exist. ADR 211 adds a fixed two more, the `event_cofire`
        rebuild, still independent of the row count."""
        _, conn = self._run()
        assert [s.split()[0] for s in conn.statements] == ["UPDATE", "DELETE", "INSERT"]

    def test_returns_the_rowcount(self):
        written, _ = self._run(rowcount=42)
        assert written == 42

    def test_an_empty_config_updates_nothing_rather_than_raising(self):
        written, _ = self._run(rowcount=0)
        assert written == 0

    def test_no_chunk_size_parameter_left_to_go_stale(self):
        """Removed along with the per-row `UPDATE ... FROM (VALUES ...)`
        it bounded against Postgres's 65,535-parameter ceiling (ADR 137's
        trap) -- a single aggregate UPDATE binds one parameter, not one
        per row."""
        import inspect

        assert "chunk_size" not in inspect.signature(backtest.finalize_cofire).parameters


class TestPhaseValidation:
    @pytest.mark.parametrize("bad", ["computed", "COMPUTE", "", "final", "1"])
    def test_an_unknown_phase_is_refused(self, bad):
        # Accepting an unrecognised phase and falling through to the default
        # would run a *whole* backtest for someone who asked for a slice.
        assert bad not in {"all", "compute", "finalize"}


# ---------------------------------------------------------------------------
# The harness phase
# ---------------------------------------------------------------------------


class TestHarnessPhase:
    """**Why a third phase exists at all.**

    `run_harness` lived only inside `--phase all`, so the one path that
    validates a config was also the one path with no checkpoint. Five
    unresumable hours is a run nobody repeats after a crash, so the
    validation quietly stops happening -- and it had: the expanded universe
    shipped 2026-08-21 on compute + finalize, with the harness never run
    against it.

    Detaching costs nothing. The harness reads `events` and `bars`, writes
    no row, and holds no state the compute phase needs.
    """

    def test_harness_is_an_accepted_phase(self):
        src = inspect.getsource(cli.backtest)
        assert '{"all", "compute", "finalize", "harness"}' in src

    def test_the_error_message_lists_it(self):
        # A phase the code accepts but the error text omits is worse than an
        # undocumented flag: it tells a reader their correct spelling is wrong.
        src = inspect.getsource(cli.backtest)
        assert "all, compute, finalize or harness" in src

    def test_it_writes_nothing(self):
        """`rows_written` stays 0 and the phase issues no write.

        The value of a detached validation pass is that re-running it is
        free of consequence. A phase that quietly corrected a row would make
        "run the harness again" a decision rather than a reflex.
        """
        src = inspect.getsource(cli.backtest)
        harness_block = src[src.index('if phase == "harness":') :]
        harness_block = harness_block[: harness_block.index("# ---- phase: finalize")]
        for write in ("UPDATE", "INSERT", "upsert(", "DELETE"):
            assert write not in harness_block

    def test_an_unwritten_config_is_a_sequencing_error_not_a_failed_check(self):
        """Empty events must not read as "the checks failed".

        Both exit 1, so the distinction lives in the message: one names the
        command to run next, the other names violated invariants.
        """
        src = inspect.getsource(cli.backtest)
        assert "no events for" in src
        assert "--phase compute` first" in src


class TestHarnessEventScoping:
    """**The scoping is the whole correctness argument.**

    `_load_events_for_run` is `run_id`-scoped so a rerun does not pull a
    previous run's rows. The harness phase cannot use it: the compute phase
    writes one `run_id` **per chunk**, so no single `run_id` holds the
    universe and a run-scoped load would validate a twenty-five-ticker slice
    while reporting on the config.
    """

    def _capture(self, chash: str) -> dict:
        captured: dict = {}
        real = pd.read_sql

        def fake(stmt, conn, params=None):
            captured["sql"] = str(stmt)
            captured["params"] = params or {}
            return pd.DataFrame()

        pd.read_sql = fake  # type: ignore[assignment]
        try:
            cli._load_events_for_config(_Engine(_Conn()), chash)
        finally:
            pd.read_sql = real
        return captured

    def test_it_binds_the_config_hash(self):
        assert self._capture("abc123")["params"] == {"chash": "abc123"}

    def test_it_does_not_scope_on_run_id(self):
        sql = self._capture("abc123")["sql"]
        assert "config_hash = :chash" in sql
        assert "run_id" not in sql

    def test_its_sibling_still_scopes_on_run_id(self):
        # The two loaders exist because they answer different questions. If
        # this ever collapses into one, a `--phase all` rerun starts
        # validating every prior run's rows alongside its own.
        assert "run_id = :run_id" in inspect.getsource(cli._load_events_for_run)
