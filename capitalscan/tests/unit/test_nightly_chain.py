"""BUILD.md §9.0 prerequisite: `run_bars_hourly` had exactly one caller (the
`bars` CLI command), so nothing kept the hourly table current. A stale
hourly table makes `core.returns.entry_price_for` return NaN instead of
raising, which would silently drop two of four entry kinds in Task 5.

This test asserts `nightly()` calls `ingest.run_bars_hourly` with the same
`(tickers, start, end)` window it passes to `ingest.run_bars_daily`.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from capitalscan.jobs import breadth as breadth_mod
from capitalscan.jobs import cli, compute, db_io, ingest, scheduled_runs
from capitalscan.research import path_backfill as path_backfill_mod
from capitalscan.research.path_backfill import PathBackfillReport


@pytest.fixture(autouse=True)
def _no_real_nightly_io(monkeypatch):
    """Nightly touches the database directly (engine + ticker resolution)
    before it ever reaches the job functions under test. Stub those two
    entry points so this stays a unit test — none of the assertions below
    care what engine or ticker list is used, only that the same window
    reaches both bars calls.
    """
    monkeypatch.setattr(db_io, "get_engine", lambda: "fake-engine")
    monkeypatch.setattr(cli, "_resolve_tickers", lambda tickers: ["AAPL", "MSFT"])
    monkeypatch.setattr(scheduled_runs, "record", lambda engine, job: None)
    # `complete` closes the slot `record` opened (DESIGN §9.6, added
    # 2026-08-09). It is a second database boundary in the same chain, so it
    # needs the same stub — without it the real function runs against this
    # fixture's placeholder engine string.
    monkeypatch.setattr(scheduled_runs, "complete", lambda *args, **kwargs: 1)
    monkeypatch.setattr(
        path_backfill_mod, "run_path_capture", lambda *args, **kwargs: PathBackfillReport()
    )
    # ADR 093's peak refresh runs after path capture (added 2026-08-09) and
    # is a third database boundary in this chain. `nightly` imports it
    # inside the function body, so patching the module attribute is what
    # the call actually resolves against.
    from capitalscan.research import peak_labels as peak_labels_mod

    # ADR 175 moved the nightly chain onto the generalised writer so both
    # label families refresh. Stubbing the old peak-only name let the real
    # function run against this fixture's fake engine.
    monkeypatch.setattr(peak_labels_mod, "backfill_extremum_labels", lambda *args, **kwargs: 0)
    # The NULL-only `fwd_ret_*d` fill rides in the same step (2026-09-30).
    from capitalscan.research import fwd_labels as fwd_labels_mod

    monkeypatch.setattr(fwd_labels_mod, "backfill_fwd_returns", lambda *args, **kwargs: 0)

    # `predict` joined the chain 2026-09-08, between `peak_labels` and
    # `sync`. Unstubbed it runs for real and dies on `'str' object has no
    # attribute 'connect'` against this fixture's fake engine -- which is
    # the fixture working, not a bug: a unit test must not fit a model.
    from capitalscan.jobs import predict as predict_mod

    monkeypatch.setattr(
        predict_mod, "run_predict", lambda *args, **kwargs: predict_mod.PredictReport()
    )

    # `outcomes` joined the chain 2026-09-19, after `predict`. A fifth
    # database boundary, stubbed for the same reason.
    from capitalscan.jobs import outcomes as outcomes_mod

    monkeypatch.setattr(
        outcomes_mod, "run_outcomes", lambda *args, **kwargs: outcomes_mod.OutcomeReport()
    )

    # `nightly` wraps its path capture in `ingest.run_job` (2026-08-06) so
    # the rows it writes carry a `run_id` — `path.run_id`, ADR 034. The real
    # `run_job` inserts a `runs` row, which is exactly the database access
    # this fixture exists to keep out of a unit test.
    @contextmanager
    def _fake_run_job(engine, job, params):
        yield ingest.IngestReport(job=job, run_id="test-run-id")

    monkeypatch.setattr(ingest, "run_job", _fake_run_job)

    # **The ticker seed refresh joined the chain 2026-09-01, and it reaches
    # the network.** `nightly` wraps it in a `try`, so leaving it unstubbed
    # does not fail these tests -- it just quietly scrapes Wikipedia and the
    # SEC from a unit test, or reads their cache, which is exactly the IO
    # this fixture exists to keep out. Silent because the failure path is
    # the intended one.
    monkeypatch.setattr(
        ingest,
        "run_tickers_refresh",
        lambda **kwargs: ingest.IngestReport(job="tickers", run_id="test-run-id"),
    )

    # The session-bar catch-up (ADR 202) queries `bars` before
    # `indicators`. Stubbed to report nothing missing, so the chain's
    # recorded calls are the ones these tests were written against.
    monkeypatch.setattr(ingest, "tickers_missing_session", lambda *args, **kwargs: [])

    # The stale-ticker report (2026-11-18) reads `tickers` and `bars` after
    # the catch-up. It is wrapped in a `try`, so unstubbed it would only
    # print a warning, but a unit test must not reach for the database.
    from capitalscan.jobs import stale_tickers as stale_mod

    monkeypatch.setattr(stale_mod, "run_stale_ticker_report", lambda *args, **kwargs: [])

    # The `next_open` resolution step (joined 2026-09-15) queries `events`
    # directly, a fourth database boundary. Stubbed to report no open
    # positions so the step's `backtest()` call — itself a huge amount of
    # real IO — never fires from a unit test; the "no open positions" path
    # is exactly what an unstubbed fake engine would hit anyway.
    monkeypatch.setattr(cli, "_tickers_with_open_next_open", lambda *args, **kwargs: [])

    # The 5-minute capture (ADR 218) reads `bars_5m` and reaches Yahoo. It
    # is wrapped in a `try`, so unstubbed it would only warn against this
    # fixture's string engine, but a unit test must reach for neither.
    from capitalscan.jobs import bars_5m as bars_5m_mod

    monkeypatch.setattr(bars_5m_mod, "run_bars_5m", lambda *args, **kwargs: None)


def _ingest_result(name: str):
    """What a stubbed ingest step returns. `nightly` reads the daily fetch's
    `history_rewritten` (2026-12-02); the rest return nothing it reads."""
    return ingest.IngestReport(job=name, run_id="test") if name == "run_bars_daily" else None


def _record_call(calls: list, name: str, result=None):
    def _fake(*args, **kwargs):
        calls.append({"name": name, "args": args, "kwargs": kwargs})
        return result

    return _fake


def test_nightly_calls_run_bars_hourly_with_daily_window(monkeypatch):
    calls: list = []

    # Every ingest.run_* and compute.run_* function nightly() invokes,
    # patched on the module object per the caller's note: nightly() imports
    # `compute, db_io, ingest, scheduled_runs` inside the function body, so
    # patching the module attribute (not a name bound at import time) is
    # what actually takes effect.
    for name in [
        "run_bars_daily",
        "run_bars_hourly",
        "run_actions",
        "run_market",
        "run_shares",
        "run_earnings",
    ]:
        monkeypatch.setattr(ingest, name, _record_call(calls, name, _ingest_result(name)))
    for name in ["run_indicators", "run_events"]:
        monkeypatch.setattr(compute, name, _record_call(calls, name))
    monkeypatch.setattr(breadth_mod, "run_breadth", _record_call(calls, "run_breadth"))

    monkeypatch.setattr(
        cli, "_sweep_provisional_poll_rows", lambda *a, **k: 0
    )  # ADR 150; sentinel engine has no .begin()
    # **Pinned clock.** Since ADR 203 nightly's `end` is the last *closed*
    # session in ET (`_nightly_end`), not `date.today()`. Against the real
    # clock this test failed whenever CI ran in the evening Pacific time,
    # after UTC had rolled over to the next date. A Friday after the close
    # makes `_nightly_end` return that Friday without touching the database.
    after_close = datetime(2026, 9, 25, 17, 0, tzinfo=ZoneInfo("America/New_York"))
    # `nightly` imports `_now_et` from `jobs.poll` inside its body, so the
    # module attribute is what has to change.
    from capitalscan.jobs import poll as poll_mod

    monkeypatch.setattr(poll_mod, "_now_et", lambda: after_close)

    cli.nightly()

    names = [c["name"] for c in calls]
    assert "run_bars_hourly" in names, "nightly() never called run_bars_hourly"

    daily_call = next(c for c in calls if c["name"] == "run_bars_daily")
    hourly_call = next(c for c in calls if c["name"] == "run_bars_hourly")

    # tickers, start, end are passed positionally (`ingest.run_bars_daily(tickers,
    # start, end, engine=engine)`); args[1]/args[2] are start/end.
    daily_start, daily_end = daily_call["args"][1], daily_call["args"][2]
    hourly_start, hourly_end = hourly_call["args"][1], hourly_call["args"][2]

    assert hourly_start == daily_start
    assert hourly_end == daily_end

    # Pin the actual window too, so a future refactor that changes the
    # lookback silently can't slip through just because start == end holds.
    end = date(2026, 9, 25)
    assert daily_start == end - timedelta(days=5)
    assert daily_end == end


def test_nightly_captures_5m_bars_after_hourly_for_the_closed_session(monkeypatch):
    """ADR 218: the session `end` names, fetched on today's ET date, after
    the hourly fetch and before `market`."""
    calls: list = []
    for name in [
        "run_bars_daily",
        "run_bars_hourly",
        "run_actions",
        "run_market",
        "run_shares",
        "run_earnings",
    ]:
        monkeypatch.setattr(ingest, name, _record_call(calls, name, _ingest_result(name)))
    for name in ["run_indicators", "run_events"]:
        monkeypatch.setattr(compute, name, _record_call(calls, name))
    monkeypatch.setattr(breadth_mod, "run_breadth", _record_call(calls, "run_breadth"))
    from capitalscan.jobs import bars_5m as bars_5m_mod

    monkeypatch.setattr(bars_5m_mod, "run_bars_5m", _record_call(calls, "run_bars_5m"))
    monkeypatch.setattr(cli, "_sweep_provisional_poll_rows", lambda *a, **k: 0)
    after_close = datetime(2026, 9, 25, 17, 0, tzinfo=ZoneInfo("America/New_York"))
    from capitalscan.jobs import poll as poll_mod

    monkeypatch.setattr(poll_mod, "_now_et", lambda: after_close)

    cli.nightly()

    names = [c["name"] for c in calls]
    assert names.index("run_bars_hourly") < names.index("run_bars_5m") < names.index("run_market")
    call = next(c for c in calls if c["name"] == "run_bars_5m")
    assert call["args"] == ("fake-engine", ["AAPL", "MSFT"], date(2026, 9, 25), date(2026, 9, 25))


def test_nightly_calls_run_path_capture_after_run_events(monkeypatch):
    # Task 10.6: `cscan nightly` is what Task Scheduler actually runs
    # (scripts/nightly.bat -> `cscan nightly`) — a path-capture job that
    # only exists as a standalone CLI command never runs on a schedule.
    # Must fire after run_events: a signal fired tonight needs its events
    # row to exist before it's selectable as an incomplete-window event.
    calls: list = []

    for name in [
        "run_bars_daily",
        "run_bars_hourly",
        "run_actions",
        "run_market",
        "run_shares",
        "run_earnings",
    ]:
        monkeypatch.setattr(ingest, name, _record_call(calls, name, _ingest_result(name)))
    for name in ["run_indicators", "run_events"]:
        monkeypatch.setattr(compute, name, _record_call(calls, name))
    monkeypatch.setattr(breadth_mod, "run_breadth", _record_call(calls, "run_breadth"))
    monkeypatch.setattr(
        path_backfill_mod,
        "run_path_capture",
        _record_call(calls, "run_path_capture", result=PathBackfillReport()),
    )
    # ADR 150: the nightly sweeps unreconciled poller rows after
    # `run_events`. Stubbed here like every other real call in the chain --
    # these tests hand `nightly()` a sentinel engine, so a genuine
    # `engine.begin()` is an AttributeError rather than a query.
    monkeypatch.setattr(
        cli, "_sweep_provisional_poll_rows", _record_call(calls, "sweep_poll", result=0)
    )

    cli.nightly()

    names = [c["name"] for c in calls]
    assert "run_path_capture" in names, "nightly() never called run_path_capture"
    assert names.index("run_path_capture") > names.index("run_events")
    # ADR 150's ordering is the decision, not an implementation detail: the
    # sweep deletes rows the authoritative pass declined to reproduce, so it
    # is only correct *after* that pass has run.
    assert "sweep_poll" in names, "nightly() never swept provisional poller rows"
    assert names.index("sweep_poll") > names.index("run_events")


class TestTickerRefreshIsInTheChain:
    """Added 2026-09-01. `run_tickers_refresh` was reachable only through
    `cscan tickers --refresh`, so a new S&P 500 constituent entered the
    system when someone remembered a command -- `runs` showed it last
    executing 2026-08-25, and before that 2026-08-01.

    It compounded with a cache defect: all three seed fetchers keyed on a
    constant string, so even the hand-run command replayed a 2026-07-31
    snapshot. Both halves are fixed; this pins the scheduling half.
    """

    def test_nightly_refreshes_the_ticker_seed(self) -> None:
        import inspect

        from capitalscan.jobs import cli

        assert "run_tickers_refresh" in inspect.getsource(cli.nightly)

    def test_it_runs_before_the_ticker_list_is_resolved(self) -> None:
        """A ticker added after `_resolve_tickers` waits a full day for its
        first bar, which defeats the point of scheduling this at all."""
        import inspect

        from capitalscan.jobs import cli

        src = inspect.getsource(cli.nightly)
        assert src.index("run_tickers_refresh") < src.index("tickers = _resolve_tickers(None)")

    def test_a_failure_does_not_fail_the_chain(self) -> None:
        """Wikipedia is a scrape and nothing downstream depends on it. A
        night that cannot reach it should ingest the universe it already
        knows -- which is what every night before 2026-09-01 did."""
        import inspect

        from capitalscan.jobs import cli

        src = inspect.getsource(cli.nightly)
        head = src[: src.index("tickers = _resolve_tickers(None)")]
        block = head[head.index("run_tickers_refresh") :]
        assert "except Exception" in head, "the refresh must be wrapped"
        assert "raise" not in block.split("except Exception")[1].split("tickers =")[0]

    def test_it_does_not_call_run_universe(self) -> None:
        """The safety property against ADR 060. `tickers` is a reference
        table; membership is decided by `run_universe`. Refreshing the seed
        makes a name *eligible* to be evaluated at the next universe pass
        rather than entering the traded set overnight.
        """
        import inspect

        from capitalscan.jobs import cli

        # Comment lines stripped first: the word appears in the explanation
        # of why the call is absent, and matching the bare word failed
        # against correct code -- the same trap that caught
        # `test_nightly_is_not_short_circuited` on the word "return".
        code = [
            line
            for line in inspect.getsource(cli.nightly).splitlines()
            if not line.lstrip().startswith("#")
        ]
        assert "run_universe(" not in chr(10).join(code)


class TestTheRefitLivesInWeeklyNotNightly:
    """ADR 184. `cscan predict` refits *and* scores; only one belongs nightly.

    A refit is 24 model fits and ~11 minutes, and it **replaces the model**.
    Running it every night means two days' numbers came from two different
    models, and it spends eleven minutes to learn one more day of labels on
    ~91,000 training rows. Scoring is milliseconds and is what nightly
    needs.

    Pinned as source checks because the alternative is asserting on an
    eleven-minute fit, and the thing that would regress is the argument, not
    the arithmetic.
    """

    def test_nightly_scores_from_the_artifact(self) -> None:
        import inspect

        from capitalscan.jobs import cli

        src = inspect.getsource(cli.nightly)
        assert "from_artifact=True" in src

    def test_nightly_does_not_refit(self) -> None:
        """The bare call is the refit. Nightly must not make it."""
        import inspect
        import re

        from capitalscan.jobs import cli

        src = inspect.getsource(cli.nightly)
        bare = re.search(r"run_predict\(\s*engine,\s*chash\s*\)", src)
        assert bare is None, "nightly is refitting; the refit belongs in weekly"

    def test_weekly_refits(self) -> None:
        import inspect

        from capitalscan.jobs import cli

        src = inspect.getsource(cli.weekly)
        assert '"refit": True' in src

    def test_weekly_refits_after_the_backtest(self) -> None:
        """Order matters: the backtest writes the labels the fit trains on.

        Refitting first would train on last week's population and then
        record a model version implying it saw this week's.
        """
        import inspect

        from capitalscan.jobs import cli

        src = inspect.getsource(cli.weekly)
        assert src.index("_run_backtest_compute_chunked(") < src.index('"refit": True')

    def test_a_stale_artifact_does_not_fail_the_night(self) -> None:
        """Everything above it is already committed to research.

        The weekly refit is what fixes a stale artifact; failing the night
        would not, and would mark a good ingest bad.
        """
        import inspect

        from capitalscan.jobs import cli

        src = inspect.getsource(cli.nightly)
        assert "StaleArtifact" in src


class TestBothChainsScoreEveryUniverse:
    """ADR 183 coverage must survive the scheduled jobs, not just the CLI.

    1,040 of roughly 1,419 tickers only ever fire outside the trade
    universe. A chain that scores `trade` alone leaves three quarters of
    the ticker pages blank, and the failure is quiet: the page renders, the
    Inference cell is simply empty, and nothing says a probability was
    withheld rather than never computed.

    The weekly case is worse than the nightly one. The refit scores as well
    as fits, so a `trade`-only weekly would blank every cosmetic ticker
    until the next nightly filled them back in -- a page that empties and
    refills on a weekly cycle reads as a bug, and someone would eventually
    "fix" it by narrowing something else.
    """

    def test_nightly_scores_every_universe(self) -> None:
        import inspect

        from capitalscan.jobs import cli

        assert "universe=feat.ANY_UNIVERSE" in inspect.getsource(cli.nightly)

    def test_weekly_scores_every_universe(self) -> None:
        import inspect

        from capitalscan.jobs import cli

        assert "universe=_feat.ANY_UNIVERSE" in inspect.getsource(cli.weekly)

    def test_any_universe_really_is_unrestricted(self) -> None:
        """Guards the constant the two lines above depend on.

        Both assertions are source checks, so they would still pass if
        `ANY_UNIVERSE` were quietly redefined to a filter. This is the one
        that would fail.
        """
        from capitalscan.research import features as feat

        assert feat.ANY_UNIVERSE == ""
        assert feat.TRADE_ONLY == "AND e.in_trade"

    def test_training_still_is_not_widened(self) -> None:
        """Serving widens; training must not (ADR 183).

        `in_watch` has 347 trainable rows against `in_trade`'s 94,335 --
        there is no population to fit on. Widening training would be ADR
        180 again, with a calibrated number on a population the model never
        saw.
        """
        from capitalscan.research import features as feat

        assert feat.TRADE_ONLY in feat.training_sql(feat._select_columns())
        assert feat.TRADE_OR_WATCH not in feat.training_sql(feat._select_columns())


class TestOutcomesRunsNightly:
    """The forward log resolves every night (2026-09-19).

    `cscan outcomes` was run by hand only, so `wivie`'s log sat at 5,986 rows
    from 2026-09-08 while predictions and labels kept arriving. It runs after
    `predict`, so tonight's rows exist, and before `sync`, which ships
    `outcomes` to serving for ADR 182's reliability table. ADR 195 is what
    makes the result worth recording: a prediction is no longer rewritten
    after its outcome exists.
    """

    def _run(self, monkeypatch, outcomes_fn, pull_fn=None):  # noqa: ANN001, ANN202
        from capitalscan.jobs import outcomes as outcomes_mod
        from capitalscan.jobs import predict as predict_mod
        from capitalscan.jobs import sync as sync_mod

        calls: list = []
        for name in [
            "run_bars_daily",
            "run_bars_hourly",
            "run_actions",
            "run_market",
            "run_shares",
            "run_earnings",
        ]:
            monkeypatch.setattr(ingest, name, _record_call(calls, name, _ingest_result(name)))
        for name in ["run_indicators", "run_events"]:
            monkeypatch.setattr(compute, name, _record_call(calls, name))
        monkeypatch.setattr(breadth_mod, "run_breadth", _record_call(calls, "run_breadth"))
        monkeypatch.setattr(cli, "_sweep_provisional_poll_rows", lambda *a, **k: 0)
        monkeypatch.setattr(
            predict_mod,
            "run_predict",
            _record_call(calls, "run_predict", result=predict_mod.PredictReport()),
        )

        def _outcomes(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
            calls.append({"name": "run_outcomes"})
            return outcomes_fn()

        monkeypatch.setattr(outcomes_mod, "run_outcomes", _outcomes)

        if pull_fn is None:
            monkeypatch.setattr(sync_mod, "pull_live_records", _record_call(calls, "pull", {}))
        else:

            def _pull(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
                calls.append({"name": "pull"})
                return pull_fn()

            monkeypatch.setattr(sync_mod, "pull_live_records", _pull)

        def _no_serving(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
            calls.append({"name": "sync"})
            raise RuntimeError("serving not configured (test)")

        monkeypatch.setattr(sync_mod, "run_sync", _no_serving)
        cli.nightly()
        return [c["name"] for c in calls]

    def test_nightly_resolves_outcomes_after_predict_and_before_sync(self, monkeypatch) -> None:  # noqa: ANN001
        from capitalscan.jobs import outcomes as outcomes_mod

        names = self._run(monkeypatch, outcomes_mod.OutcomeReport)
        assert "run_outcomes" in names, "nightly never resolved the forward log"
        assert names.index("run_predict") < names.index("run_outcomes")
        assert names.index("run_outcomes") < names.index("sync")

    def test_a_failed_resolve_does_not_fail_the_night(self, monkeypatch) -> None:  # noqa: ANN001
        """Everything before it is committed to research, and the resolver is
        idempotent, so tomorrow's run picks up whatever tonight's missed."""

        def _boom():  # noqa: ANN202
            raise RuntimeError("outcomes exploded")

        names = self._run(monkeypatch, _boom)
        assert "sync" in names, "a failed outcomes step stopped the chain"

    def test_nightly_pulls_live_records_before_predict(self, monkeypatch) -> None:  # noqa: ANN001
        """`predict` has been insert-only since ADR 195: it never rewrites a
        prediction that already exists for an event. If `predict` ran before
        the pull, research would write its own row for a signal the Pi
        already scored, and the insert-only guard would then keep research's
        row over the one a reader actually saw intraday -- the forward log
        stops matching what was shown. Pulling first means an adopted row is
        already present when `predict` reaches that event, so it is skipped.
        """
        from capitalscan.jobs import outcomes as outcomes_mod

        names = self._run(monkeypatch, outcomes_mod.OutcomeReport)
        assert "pull" in names, "nightly never pulled the Pi's live records"
        assert names.index("pull") < names.index("run_predict"), (
            "the pull must land before predict, or an adopted row arrives "
            "too late for predict's insert-only guard to skip it"
        )

    def test_the_pull_still_precedes_sync(self, monkeypatch) -> None:  # noqa: ANN001
        """Moving the pull ahead of `predict` must not move it past `sync`:
        a night's adopted records still need to reach research before the
        outbound sync ships anything to serving."""
        from capitalscan.jobs import outcomes as outcomes_mod

        names = self._run(monkeypatch, outcomes_mod.OutcomeReport)
        assert names.index("pull") < names.index("sync")

    def test_a_failed_pull_does_not_stop_the_chain(self, monkeypatch) -> None:  # noqa: ANN001
        """Research already holds everything the night computed, so a pull
        that cannot reach serving is reported, not fatal -- the rest of the
        chain, including `predict` and `sync`, still runs."""
        from capitalscan.jobs import outcomes as outcomes_mod

        def _boom():  # noqa: ANN202
            raise RuntimeError("pull exploded")

        names = self._run(monkeypatch, outcomes_mod.OutcomeReport, pull_fn=_boom)
        assert "pull" in names
        assert "run_predict" in names, "a failed pull stopped predict from running"
        assert "sync" in names, "a failed pull stopped the chain before sync"


class TestBreadthIsInTheChain:
    """Added 2026-09-24. ADR 176 stores universe breadth on `market_days`,
    and until today nothing ran it on a schedule: `cscan breadth` had
    exactly one caller, its own CLI command.

    The column went **22 days stale** -- newest `breadth_ma_above`
    2026-09-01 against a 2026-09-23 market day, with 17 NULL sessions since
    January -- and nothing noticed, because ADR 176's ranking gate reaches
    no surface yet. A derived column with no reader does not announce that
    it stopped updating, which is the same shape as the label population
    (ADR 200) and the reversal type list.

    Six seconds for the full 5,333-session history, so the scheduling
    argument does not depend on the gate ever being displayed.
    """

    def test_nightly_recomputes_breadth(self) -> None:
        import inspect

        from capitalscan.jobs import cli

        assert "run_breadth" in inspect.getsource(cli.nightly)

    def test_it_runs_after_indicators(self) -> None:
        """Breadth is an aggregate *of* `indicators` -- `bb_mid >= sma_200`
        per session. Running it first would recompute yesterday's answer and
        report it as today's, which is the failure mode that looks like
        success.
        """
        import inspect

        from capitalscan.jobs import cli

        src = inspect.getsource(cli.nightly)
        assert src.index("run_indicators") < src.index("run_breadth")

    def test_it_is_handed_the_chain_engine(self) -> None:
        """Every other step takes `engine=engine`; a step opening its own
        connection inside a chain is how a job ends up on the wrong database
        when one is passed explicitly."""
        import inspect

        from capitalscan.jobs import cli

        assert "run_breadth(engine=engine)" in inspect.getsource(cli.nightly)
