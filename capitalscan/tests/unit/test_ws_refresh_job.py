"""The workstation refresh's runner and scheduling (ADR 217).

Steps are faked: what these pin is the order, the state file between
triggers, and what a deferral, a failure, a kill or a new week does to it.
The steps themselves run against real databases in the measured 2026-12-13
run (OPERATIONS)."""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path

import pytest

from capitalscan.core import ws_refresh as core
from capitalscan.core.config import DEFAULT_WS_REFRESH as P
from capitalscan.jobs import ws_refresh as job

REPO = Path(__file__).resolve().parents[3]
SAT = date(2026, 12, 12)
NOW = datetime(2026, 12, 13, 5, 0)


class _Steps:
    """Every step recorded; any named one raises the exception given."""

    def __init__(self, raises: dict[str, BaseException] | None = None, left=None) -> None:
        self.calls: list[str] = []
        self.raises = dict(raises or {})
        self.left = left if left is not None else core.Leftovers()

    def mapping(self):
        def make(name):
            def step(ctx: job.Context) -> None:
                self.calls.append(name)
                exc = self.raises.pop(name, None)
                if exc is not None:
                    raise exc
                if name == "compare":
                    from dataclasses import replace

                    ctx.run = replace(ctx.run, leftovers=self.left)
                ctx.notes.append(f"{name} ok")

            return step

        return {name: make(name) for name in core.STEPS}


def _run(tmp_path, steps: _Steps, *, weekly=core.Weekly(SAT, "ok"), now=NOW, **kw):
    discarded: list[core.RunState] = []
    code = job.run(
        P,
        echo=lambda _m: None,
        now=lambda: now,
        paths=job.Paths(tmp_path),
        weekly=lambda _p: weekly,
        steps=steps.mapping(),
        discard_run=lambda _p, run, _log: discarded.append(run),
        **kw,
    )
    return code, discarded


def _state(tmp_path) -> core.State:
    return job.load_state(job.Paths(tmp_path))


def _current(tmp_path) -> core.RunState:
    cur = _state(tmp_path).current
    assert cur is not None
    return cur


class TestRunner:
    def test_a_due_week_runs_every_step_once_in_order(self, tmp_path) -> None:
        steps = _Steps()
        code, _ = _run(tmp_path, steps)
        assert code == 0
        assert tuple(steps.calls) == core.STEPS
        assert _state(tmp_path) == core.State(current=None, last_done=SAT)
        (entry,) = [json.loads(x) for x in (tmp_path / "history.jsonl").read_text().splitlines()]
        assert entry["week"] == "2026-12-12"
        assert entry["backup_kept"] is False

    def test_the_second_trigger_in_the_week_does_nothing(self, tmp_path) -> None:
        _run(tmp_path, _Steps())
        again = _Steps()
        assert _run(tmp_path, again)[0] == 0
        assert again.calls == []
        assert "idle: the 2026-12-12 refresh is done" in (tmp_path / "triggers.log").read_text()

    def test_waits_for_the_weekly_without_starting(self, tmp_path) -> None:
        steps = _Steps()
        code, _ = _run(
            tmp_path, steps, weekly=core.Weekly(SAT, "started"), now=datetime(2026, 12, 12, 9, 0)
        )
        assert (code, steps.calls, _state(tmp_path).current) == (0, [], None)

    def test_a_deferred_step_resumes_there_on_the_next_trigger(self, tmp_path) -> None:
        first = _Steps({"swap": job.Deferred("1 connection(s) using capitalscan")})
        assert _run(tmp_path, first)[0] == 0
        assert first.calls[-1] == "swap"
        assert _current(tmp_path).step == "swap"
        assert _current(tmp_path).failures == 0
        second = _Steps()
        _run(tmp_path, second, now=datetime(2026, 12, 13, 7, 0))
        assert second.calls == ["swap", "grants", "finish"]
        assert _state(tmp_path).last_done == SAT

    def test_a_kill_mid_run_resumes_at_the_step_it_cut(self, tmp_path) -> None:
        with pytest.raises(job.SimulatedCrash):
            _run(tmp_path, _Steps(), stop_at="restore")
        assert _current(tmp_path).step == "restore"
        resumed = _Steps()
        _run(tmp_path, resumed)
        assert resumed.calls == list(core.STEPS[core.STEPS.index("restore") :])

    def test_a_failure_is_counted_and_retried(self, tmp_path) -> None:
        assert _run(tmp_path, _Steps({"copy": RuntimeError("ssh exited 255")}))[0] == 1
        cur = _current(tmp_path)
        assert (cur.step, cur.failures) == ("copy", 1)
        assert not (tmp_path / "attention").exists()

    def test_three_failures_write_one_attention_file(self, tmp_path) -> None:
        for _ in range(3):
            _run(tmp_path, _Steps({"copy": RuntimeError("ssh exited 255")}))
        (note,) = (tmp_path / "attention").glob("*.md")
        assert note.name == "20261213-stuck.md"
        assert "stuck at `copy`" in note.read_text()
        note.write_text("read by the owner")
        _run(tmp_path, _Steps({"copy": RuntimeError("ssh exited 255")}))
        cur = _current(tmp_path)
        assert (cur.failures, cur.flagged) == (4, True)
        assert note.read_text() == "read by the owner"

    def test_a_failed_check_goes_back_to_the_step_named(self, tmp_path) -> None:
        bad = job.StepFailed("bars: 1 rows restored, 2 dumped", retry_from="restore")
        _run(tmp_path, _Steps({"verify": bad}))
        assert _current(tmp_path).step == "restore"

    def test_a_run_from_last_week_is_discarded_and_this_week_starts_over(self, tmp_path) -> None:
        stale = core.RunState(
            date(2026, 12, 5), "copy", datetime(2026, 12, 6, 4, 0), "ws-refresh-20261205", "b"
        )
        job.save_state(job.Paths(tmp_path), core.State(current=stale))
        steps = _Steps()
        _, discarded = _run(tmp_path, steps)
        assert discarded == [stale]
        assert tuple(steps.calls) == core.STEPS
        assert _state(tmp_path).last_done == SAT

    def test_a_run_from_last_week_past_the_swap_is_finished_not_discarded(self, tmp_path) -> None:
        stale = core.RunState(
            date(2026, 12, 5), "swap", datetime(2026, 12, 6, 4, 0), "ws-refresh-20261205", "b"
        )
        job.save_state(job.Paths(tmp_path), core.State(current=stale))
        steps = _Steps()
        _, discarded = _run(tmp_path, steps)
        assert discarded == []
        assert steps.calls == ["swap", "grants", "finish", *core.STEPS]

    def test_discard_refuses_a_run_at_or_past_the_swap(self) -> None:
        stale = core.RunState(date(2026, 12, 5), "swap", NOW, "ws-refresh-20261205", "b")
        with pytest.raises(job.StepFailed, match="must finish"):
            job.discard(P, stale, lambda _m: None)

    def test_one_run_at_a_time(self, tmp_path) -> None:
        lock = job.Paths(tmp_path).lock
        with job.single_instance(lock) as first:
            assert first
            with job.single_instance(lock) as second:
                assert not second
        with job.single_instance(lock) as again:
            assert again


class TestRemote:
    def test_the_dump_runs_under_wivies_nightly_lock(self) -> None:
        run = core.new_run(SAT, NOW, P)
        cmd = job.dump_command(P, run)
        assert cmd == (
            "cd ~/CapitalScan && flock -w 60 -E 75 reports/nightly/nightly.lock "
            ".venv/bin/cscan ws-refresh source --out ~/dumps/ws-refresh-20261212"
        )

    def test_only_a_refresh_dump_folder_is_ever_removed(self) -> None:
        run = core.RunState(SAT, "finish", NOW, "CapitalScan", "b")
        with pytest.raises(job.StepFailed, match="refusing"):
            job.remote_dump_dir(P, run)

    def test_ssh_never_prompts_and_gives_up_on_a_dead_link(self, monkeypatch) -> None:
        monkeypatch.setattr(job.shutil, "which", lambda _n: "ssh")
        argv = job.remote(P, "true")
        assert argv[:2] == ["ssh", "-o"]
        assert {"BatchMode=yes", "ConnectTimeout=20", "ServerAliveInterval=30"} <= set(argv)
        assert argv[-2:] == ["daris@192.168.1.12", "true"]


class TestSchedule:
    XML = (REPO / "scripts" / "tasks" / "ws_refresh.xml").read_text()

    def test_it_starts_at_logon_and_every_two_hours(self) -> None:
        assert "<LogonTrigger>" in self.XML
        assert re.search(r"<Interval>PT2H</Interval>\s*<Duration>P1D</Duration>", self.XML)

    def test_one_instance_and_catch_up(self) -> None:
        assert "<MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>" in self.XML
        assert "<StartWhenAvailable>true</StartWhenAvailable>" in self.XML
        assert "run_ws_refresh.ps1" in self.XML

    def test_the_installer_never_touches_the_disabled_nightly(self) -> None:
        ps1 = (REPO / "scripts" / "install_ws_refresh.ps1").read_text()
        assert '$name = "CapitalScan ws-refresh"' in ps1
        code = "\n".join(ln for ln in ps1.splitlines() if not ln.lstrip().startswith("#"))
        assert "CapitalScan nightly" not in code
        assert "install_schedule" not in code

    def test_the_wrapper_propagates_the_exit_code(self) -> None:
        ps1 = (REPO / "scripts" / "run_ws_refresh.ps1").read_text()
        assert "$code = $LASTEXITCODE" in ps1
        assert ps1.rstrip().endswith("exit $code")
        assert "$ErrorActionPreference = 'Continue'" in ps1

    def test_no_string_literal_in_run_job_spans_a_line(self) -> None:
        # 2026-12-13: the weekly's lock path read 'reports<newline>ightly',
        # a `\n` turned into a line break by an edit.
        ps1 = (REPO / "scripts" / "run_job.ps1").read_text()
        assert "'reports\nightly'" not in ps1
        assert "Join-Path (Join-Path $RepoRoot 'reports') 'nightly'" in ps1


class TestStalledLock:
    """`Stop-ScheduledTask` ends only the wrapper (2026-12-13), so an orphan
    keeps the lock; a hung one must not hold it in silence."""

    def _stale_state(self, tmp_path, hours: float) -> job.Paths:
        import os
        import time

        paths = job.Paths(tmp_path)
        run = core.new_run(SAT, NOW, P)
        job.save_state(paths, core.State(current=run))
        old = time.time() - hours * 3600
        os.utime(paths.state, (old, old))
        return paths

    def test_a_lock_held_without_progress_for_eight_hours_is_flagged_once(self, tmp_path) -> None:
        paths = self._stale_state(tmp_path, 9)
        with job.single_instance(paths.lock):
            assert _run(tmp_path, _Steps())[0] == 0
            note = paths.attention / "stalled.md"
            assert "has not changed for 9.0 hours" in note.read_text()
            note.write_text("seen")
            _run(tmp_path, _Steps())
        assert note.read_text() == "seen"

    def test_a_run_that_is_moving_is_left_alone(self, tmp_path) -> None:
        paths = self._stale_state(tmp_path, 1)
        with job.single_instance(paths.lock):
            assert _run(tmp_path, _Steps())[0] == 0
        assert not paths.attention.exists()

    def test_no_state_file_no_flag(self, tmp_path) -> None:
        assert not job.flag_stalled(P, job.Paths(tmp_path), 1e10)


class TestProbes:
    def test_the_database_probe_gives_up_in_seconds(self) -> None:
        # 2026-12-13: with Docker Desktop stopped, wslrelay still holds 5432
        # and an unbounded connect took 263 s to fail.
        from sqlalchemy.engine import make_url

        url = job.with_connect_timeout(make_url("postgresql+psycopg://u:p@localhost:5432/x"), 5)
        assert url.query["connect_timeout"] == "5"
        assert P.probe_timeout_seconds <= 10
