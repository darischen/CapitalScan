"""The automated workstation refresh's decisions (ADR 217).

Dates are the real ones: the weekly of Saturday 2026-12-12 started 00:58 PT
and finished; the manual refresh ran Sunday 2026-12-13.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

from capitalscan.core.config import DEFAULT_WS_REFRESH as P
from capitalscan.core.ws_refresh import (
    IDLE,
    RESUME,
    START,
    STEPS,
    WAIT,
    Leftovers,
    RunState,
    State,
    SwapError,
    Weekly,
    copy_plan,
    count_problems,
    leftovers,
    new_run,
    plan,
    query_refusal,
    refresh_week,
    render_attention,
    render_failure,
    render_stalled,
    state_from_dict,
    state_to_dict,
    swap_statements,
    unexpected_restore_errors,
)

SAT = date(2026, 12, 12)
SUN_0500 = datetime(2026, 12, 13, 5, 0)


class TestRefreshWeek:
    @pytest.mark.parametrize(
        ("now", "week"),
        [
            (datetime(2026, 12, 12, 0, 0), SAT),  # the weekly's own slot
            (datetime(2026, 12, 11, 23, 59), date(2026, 12, 5)),  # Friday: last week
            (SUN_0500, SAT),
            (datetime(2026, 12, 18, 23, 0), SAT),  # the next Friday
            (datetime(2026, 12, 19, 0, 0), date(2026, 12, 19)),
        ],
    )
    def test_a_week_opens_at_saturday_midnight(self, now, week) -> None:
        assert refresh_week(now) == week


class TestPlan:
    def test_starts_once_the_weeks_weekly_finished(self) -> None:
        p = plan(SUN_0500, State(), Weekly(SAT, "ok"), P)
        assert (p.action, p.week) == (START, SAT)
        assert "weekly finished (ok)" in p.reason

    def test_a_failed_weekly_also_finished(self) -> None:
        assert plan(SUN_0500, State(), Weekly(SAT, "failed"), P).action == START

    def test_waits_while_the_weekly_runs(self) -> None:
        p = plan(datetime(2026, 12, 12, 9, 0), State(), Weekly(SAT, "started"), P)
        assert p.action == WAIT

    def test_last_weeks_weekly_does_not_count(self) -> None:
        p = plan(datetime(2026, 12, 12, 0, 30), State(), Weekly(date(2026, 12, 5), "ok"), P)
        assert p.action == WAIT

    def test_a_weekly_that_never_finishes_stops_blocking_after_the_grace(self) -> None:
        stuck = Weekly(SAT, "started")
        assert plan(datetime(2026, 12, 13, 11, 59), State(), stuck, P).action == WAIT
        assert plan(datetime(2026, 12, 13, 12, 0), State(), stuck, P).action == START
        assert plan(datetime(2026, 12, 13, 12, 0), State(), None, P).action == START

    def test_once_a_week(self) -> None:
        p = plan(SUN_0500, State(last_done=SAT), Weekly(SAT, "ok"), P)
        assert p.action == IDLE

    def test_force_runs_a_second_time_in_a_week(self) -> None:
        p = plan(SUN_0500, State(last_done=SAT), Weekly(SAT, "ok"), P, force=True)
        assert p.action == START

    def test_a_run_from_this_week_resumes_where_it_stopped(self) -> None:
        run = RunState(SAT, "restore", SUN_0500, "ws-refresh-20261212", "b")
        p = plan(datetime(2026, 12, 14, 8, 0), State(current=run), None, P)
        assert (p.action, p.discard) == (RESUME, None)
        assert "at restore" in p.reason

    def test_a_run_from_last_week_is_discarded_and_this_week_judged_afresh(self) -> None:
        # Owner, 2026-12-13: a resume past the next refresh date starts over.
        stale = RunState(date(2026, 12, 5), "copy", datetime(2026, 12, 6, 4, 0), "d", "b")
        waiting = plan(datetime(2026, 12, 12, 1, 0), State(current=stale), None, P)
        assert (waiting.action, waiting.discard) == (WAIT, stale)
        started = plan(SUN_0500, State(current=stale), Weekly(SAT, "ok"), P)
        assert (started.action, started.discard) == (START, stale)

    def test_names_come_from_the_week_and_the_start(self) -> None:
        run = new_run(SAT, SUN_0500, P)
        assert (run.step, run.dump, run.backup) == (
            "dump",
            "ws-refresh-20261212",
            "capitalscan_pre_refresh_20261213",
        )


class TestAdvance:
    def test_steps_run_in_order_and_end_in_done(self) -> None:
        run = new_run(SAT, SUN_0500, P)
        seen = []
        while run.step != "done":
            seen.append(run.step)
            run = run.advance()
        assert tuple(seen) == STEPS

    def test_advancing_clears_the_failure_count(self) -> None:
        run = RunState(SAT, "copy", SUN_0500, "d", "b", failures=2, flagged=True)
        assert (run.advance().failures, run.advance().flagged) == (0, False)


class TestCopyPlan:
    def test_resumes_a_cut_file_and_skips_finished_ones(self) -> None:
        remote = {"toc.dat": 400, "3785.dat.zst": 1_000, "3790.dat.zst": 2_000}
        local = {"toc.dat": 400, "3785.dat.zst": 640}
        assert copy_plan(remote, local) == [("3785.dat.zst", 640), ("3790.dat.zst", 0)]

    def test_a_larger_local_file_is_refetched(self) -> None:
        assert copy_plan({"a": 10}, {"a": 12}) == [("a", 0)]

    def test_nothing_left(self) -> None:
        assert copy_plan({"a": 10}, {"a": 10, "stray": 3}) == []


class TestCountProblems:
    COUNTS = {"bars": 9_103_822, "events": 21_783_382, "bars_5m": None}

    def test_identical(self) -> None:
        restored = {"bars": 9_103_822, "events": 21_783_382, "bars_5m": 0}
        assert count_problems(self.COUNTS, restored, ("bars_5m",)) == []

    def test_a_short_table(self) -> None:
        restored = {"bars": 9_103_821, "events": 21_783_382, "bars_5m": 0}
        assert count_problems(self.COUNTS, restored, ("bars_5m",)) == [
            "bars: 9,103,821 rows restored, 9,103,822 dumped"
        ]

    def test_an_excluded_table_must_arrive_empty(self) -> None:
        restored = {"bars": 9_103_822, "events": 21_783_382, "bars_5m": 5}
        assert count_problems(self.COUNTS, restored, ("bars_5m",)) == [
            "bars_5m: 5 rows, expected none (data excluded)"
        ]

    def test_missing_and_extra_tables(self) -> None:
        got = count_problems({"a": 1}, {"b": 1}, ())
        assert got == [
            "a: missing from the restored copy",
            "b: in the restored copy, not in the dump",
        ]


class TestLeftovers:
    def test_the_2026_12_13_refresh_held_three_test_runs(self) -> None:
        old = {"runs": 9_253, "events": 21_769_442, "bars_5m": 0}
        new = {"runs": 9_722, "events": 21_783_382, "bars_5m": 0}
        got = leftovers(
            old,
            new,
            ["f183b0f5209a4677", "0523841076f47293"],
            ["f183b0f5209a4677", "0523841076f47293"],
            ["r1", "vendor_audit_a", "vendor_audit_b"],
            ["r1", "r2"],
            excluded=("bars_5m",),
        )
        assert got == Leftovers(runs=("vendor_audit_a", "vendor_audit_b"))
        assert not got.empty

    def test_the_2026_12_08_refresh_held_events_wivie_had_deleted(self) -> None:
        got = leftovers({"events": 100}, {"events": 98}, [], [], [], [])
        assert got.more_rows == (("events", 100, 98),)

    def test_an_arm_generation_and_a_dropped_table(self) -> None:
        got = leftovers({"a": 1, "gone": 2}, {"a": 1}, ["live", "arm"], ["live"], [], [])
        assert (got.generations, got.tables) == (("arm",), ("gone",))

    def test_clean(self) -> None:
        assert leftovers({"a": 1}, {"a": 2}, ["h"], ["h"], ["r"], ["r", "s"]).empty


class TestSwap:
    DB, STAGE, BACKUP = "capitalscan", "capitalscan_refresh", "capitalscan_pre_refresh_20261213"

    def test_both_renames(self) -> None:
        got = swap_statements(
            {self.DB, self.STAGE, "capitalscan_hist"}, self.DB, self.STAGE, self.BACKUP
        )
        assert got == [
            'ALTER DATABASE "capitalscan" RENAME TO "capitalscan_pre_refresh_20261213"',
            'ALTER DATABASE "capitalscan_refresh" RENAME TO "capitalscan"',
        ]

    def test_killed_between_the_renames(self) -> None:
        got = swap_statements({self.STAGE, self.BACKUP}, self.DB, self.STAGE, self.BACKUP)
        assert got == ['ALTER DATABASE "capitalscan_refresh" RENAME TO "capitalscan"']

    def test_already_swapped(self) -> None:
        assert swap_statements({self.DB, self.BACKUP}, self.DB, self.STAGE, self.BACKUP) == []

    @pytest.mark.parametrize(
        "names",
        [
            {"capitalscan"},  # no staging copy at all
            {"capitalscan", "capitalscan_refresh", "capitalscan_pre_refresh_20261213"},
            {"capitalscan_refresh"},  # neither the database nor its backup
        ],
    )
    def test_any_other_state_refuses(self, names) -> None:
        with pytest.raises(SwapError, match="cannot swap"):
            swap_statements(names, self.DB, self.STAGE, self.BACKUP)


class TestRestoreErrors:
    LOG = (
        "pg_restore: error: could not execute query: ERROR:  unrecognized configuration "
        'parameter "transaction_timeout"\n'
        "Command was: SET transaction_timeout = 0;\n"
        "pg_restore: warning: errors ignored on restore: 2\n"
    )

    def test_the_known_version_gap_is_allowed(self) -> None:
        assert unexpected_restore_errors(self.LOG, P.restore_allowed_errors) == []

    def test_anything_else_is_reported(self) -> None:
        log = self.LOG + "pg_restore: error: could not create index: out of shared memory\n"
        assert unexpected_restore_errors(log, P.restore_allowed_errors) == [
            "pg_restore: error: could not create index: out of shared memory"
        ]


class TestStateFile:
    def test_round_trip(self) -> None:
        run = RunState(
            SAT,
            "finish",
            SUN_0500,
            "ws-refresh-20261212",
            "capitalscan_pre_refresh_20261213",
            failures=1,
            flagged=True,
            leftovers=Leftovers(more_rows=(("events", 3, 2),), runs=("r",)),
            notes=("vacuum 38s",),
        )
        state = State(current=run, last_done=date(2026, 12, 5))
        assert state_from_dict(state_to_dict(state)) == state

    def test_empty(self) -> None:
        assert state_from_dict(state_to_dict(State())) == State()


class TestAttention:
    def test_names_the_backup_the_findings_and_the_resolve_command(self) -> None:
        run = RunState(
            SAT,
            "finish",
            SUN_0500,
            "d",
            "capitalscan_pre_refresh_20261213",
            leftovers=Leftovers(
                more_rows=(("events", 21_771_322, 21_769_442),),
                generations=("47beeecbd6d41696",),
                runs=tuple(f"r{i:03d}" for i in range(60)),
            ),
        )
        text = render_attention(
            run,
            datetime(2026, 12, 13, 6, 0),
            "reports/ws_refresh/x.log",
            "cscan ws-refresh resolve 20261213",
        )
        assert "kept as `capitalscan_pre_refresh_20261213`" in text
        assert "- `47beeecbd6d41696`" in text
        assert "| events | 21,771,322 | 21,769,442 |" in text
        assert "## `runs` rows only on the workstation (60)" in text
        assert "- and 10 more" in text
        assert "`cscan ws-refresh resolve 20261213`" in text
        assert text.rstrip().endswith("(pending: the headless review writes here)")

    def test_a_stuck_step(self) -> None:
        run = RunState(SAT, "copy", SUN_0500, "d", "b", failures=3)
        text = render_failure(run, "ssh exited 255", "reports/ws_refresh/x.log")
        assert "stuck at `copy`" in text
        assert "failed 3 times in a row" in text


class TestQueryRefusal:
    def test_a_select_on_the_database_or_a_backup(self) -> None:
        assert query_refusal("capitalscan", "SELECT count(*) FROM runs;", P) is None
        sql = "WITH x AS (SELECT 1) SELECT * FROM x"
        assert query_refusal("capitalscan_pre_refresh_20261213", sql, P) is None

    @pytest.mark.parametrize(
        ("database", "sql", "why"),
        [
            ("capitalscan_hist", "SELECT 1", "neither"),
            ("capitalscan", "DROP DATABASE capitalscan_hist", "SELECT or WITH only"),
            ("capitalscan", "SELECT 1; DELETE FROM runs", "one statement only"),
            ("capitalscan", "SELECT 1 \\\\! rm -rf /", "backslashes"),
            ("capitalscan", "  ;  ", "empty"),
        ],
    )
    def test_anything_else(self, database, sql, why) -> None:
        refusal = query_refusal(database, sql, P)
        assert refusal is not None
        assert why in refusal

    def test_a_stalled_lock(self) -> None:
        text = render_stalled(9.25, "reports/ws_refresh/state.json")
        assert "has not changed for 9.2 hours" in text
        assert "taskkill /F /T" in text
