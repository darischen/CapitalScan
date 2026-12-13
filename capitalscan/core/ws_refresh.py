"""Plan and check the automated workstation refresh (ADR 217).

The pure half of `jobs.ws_refresh`: no database, no ssh, no clock. The job
reads the facts (the time, its own state file, `wivie`'s weekly row, row
counts) and this module decides what they mean.

**One refresh a week, after the weekly.** A refresh week opens at Saturday
00:00 PT, the weekly's slot. A run starts once that week's weekly has
finished, or `weekly_grace_hours` later if it never does, and at most once
a week.

**Every step resumes.** The workstation reboots and shuts down, so each
step is safe to kill: the next trigger resumes the step the state file
names. A run left over from an earlier week is discarded and the current
week starts from scratch (owner, 2026-12-13).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, time, timedelta
from typing import Any

from capitalscan.core.config import WsRefreshParams

# In order. `dump` and `copy` touch only `wivie` and the dump folder, so the
# workstation's database serves research until `swap`.
STEPS: tuple[str, ...] = (
    "dump",
    "copy",
    "restore",
    "verify",
    "compare",
    "vacuum",
    "swap",
    "grants",
    "finish",
)

IDLE = "idle"
WAIT = "wait"
START = "start"
RESUME = "resume"

FINISHED = frozenset({"ok", "failed"})


def refresh_week(now: datetime) -> date:
    """The Saturday that opens `now`'s refresh week. `now` is a Pacific wall
    clock, the weekly's own (`scheduled_runs.SCHEDULE`)."""
    return now.date() - timedelta(days=(now.weekday() - 5) % 7)


@dataclass(frozen=True)
class Weekly:
    """`wivie`'s latest `scheduled_runs` row for the weekly: its slot's date
    and status (`started`, `ok` or `failed`)."""

    slot: date
    status: str


@dataclass(frozen=True)
class Leftovers:
    """What the outgoing workstation copy held that the new one does not.

    `more_rows` is (table, old count, new count). A table with more rows on
    the workstation is a question about `wivie` first: on 2026-12-08 every
    extra `events` row was one `wivie` had deleted (OPERATIONS)."""

    more_rows: tuple[tuple[str, int, int], ...] = ()
    tables: tuple[str, ...] = ()
    generations: tuple[str, ...] = ()
    runs: tuple[str, ...] = ()

    @property
    def empty(self) -> bool:
        return not (self.more_rows or self.tables or self.generations or self.runs)


@dataclass(frozen=True)
class RunState:
    """One refresh in flight. `step` is the next step to run."""

    week: date
    step: str
    started: datetime
    dump: str
    backup: str
    failures: int = 0
    flagged: bool = False
    leftovers: Leftovers | None = None
    notes: tuple[str, ...] = ()

    def advance(self) -> RunState:
        i = STEPS.index(self.step)
        nxt = STEPS[i + 1] if i + 1 < len(STEPS) else "done"
        return replace(self, step=nxt, failures=0, flagged=False)


@dataclass(frozen=True)
class State:
    """The state file: the run in flight, and the last week completed."""

    current: RunState | None = None
    last_done: date | None = None


@dataclass(frozen=True)
class Plan:
    action: str
    reason: str
    week: date
    discard: RunState | None = None


def new_run(week: date, now: datetime, params: WsRefreshParams) -> RunState:
    return RunState(
        week=week,
        step=STEPS[0],
        started=now,
        dump=f"{params.dump_prefix}{week:%Y%m%d}",
        backup=f"{params.backup_prefix}{now:%Y%m%d}",
    )


def plan(
    now: datetime,
    state: State,
    weekly: Weekly | None,
    params: WsRefreshParams,
    *,
    force: bool = False,
) -> Plan:
    """What one trigger does.

    A run for the current week resumes whatever else is true. A run from an
    earlier week is discarded, then the current week is judged afresh.
    `force` starts a run that is not yet due, or a second one in a week."""
    week = refresh_week(now)
    current = state.current
    discard = None
    if current is not None:
        if current.week == week:
            return Plan(RESUME, f"resuming the {week} refresh at {current.step}", week)
        discard = current
    if force:
        return Plan(START, "forced", week, discard)
    if state.last_done == week:
        return Plan(IDLE, f"the {week} refresh is done", week, discard)
    if weekly is not None and weekly.slot == week and weekly.status in FINISHED:
        return Plan(START, f"the {week} weekly finished ({weekly.status})", week, discard)
    opened = datetime.combine(week, time(0, 0))
    if now >= opened + timedelta(hours=params.weekly_grace_hours):
        why = f"no finished {week} weekly after {params.weekly_grace_hours} h"
        return Plan(START, why, week, discard)
    return Plan(WAIT, f"waiting for the {week} weekly", week, discard)


def copy_plan(remote: Mapping[str, int], local: Mapping[str, int]) -> list[tuple[str, int]]:
    """(file, offset) for each dump file still to fetch, in name order.

    `offset` is the bytes already on disk, so a copy cut off mid-file
    resumes where it stopped. A local file larger than the remote one is
    not part of this dump and is fetched again from the start."""
    todo = []
    for name in sorted(remote):
        have = local.get(name, 0)
        if have == remote[name]:
            continue
        todo.append((name, have if have < remote[name] else 0))
    return todo


def count_problems(
    dumped: Mapping[str, int | None],
    restored: Mapping[str, int],
    excluded: Iterable[str],
) -> list[str]:
    """Every table whose restored row count is not the dumped one.

    The dumped counts were taken inside the dump's own snapshot, so they
    are exact whatever `wivie` has written since. A table in `excluded`
    carries its schema and no rows."""
    skip = set(excluded)
    problems = []
    for table in sorted(set(dumped) | set(restored)):
        if table not in restored:
            problems.append(f"{table}: missing from the restored copy")
        elif table not in dumped:
            problems.append(f"{table}: in the restored copy, not in the dump")
        elif table in skip:
            if restored[table]:
                problems.append(f"{table}: {restored[table]:,} rows, expected none (data excluded)")
        elif restored[table] != dumped[table]:
            problems.append(f"{table}: {restored[table]:,} rows restored, {dumped[table]:,} dumped")
    return problems


def leftovers(
    old_counts: Mapping[str, int],
    new_counts: Mapping[str, int],
    old_generations: Iterable[str],
    new_generations: Iterable[str],
    old_runs: Iterable[str],
    new_runs: Iterable[str],
    excluded: Iterable[str] = (),
) -> Leftovers:
    """What the outgoing copy holds that the incoming one lacks."""
    skip = set(excluded)
    more = tuple(
        (t, old_counts[t], new_counts[t])
        for t in sorted(old_counts)
        if t in new_counts and t not in skip and old_counts[t] > new_counts[t]
    )
    return Leftovers(
        more_rows=more,
        tables=tuple(sorted(set(old_counts) - set(new_counts))),
        generations=tuple(sorted(set(old_generations) - set(new_generations))),
        runs=tuple(sorted(set(old_runs) - set(new_runs))),
    )


class SwapError(RuntimeError):
    """The three database names are in a state no swap step leaves."""


def _rename(old: str, new: str) -> str:
    return f'ALTER DATABASE "{old}" RENAME TO "{new}"'


def swap_statements(existing: Iterable[str], database: str, staging: str, backup: str) -> list[str]:
    """The renames still to run, judged from the databases that exist.

    Two renames, and a kill can land between them, so the plan reads where
    the last attempt stopped rather than trusting the state file."""
    names = set(existing)
    have_db, have_staging, have_backup = database in names, staging in names, backup in names
    if have_staging and have_db and not have_backup:
        return [_rename(database, backup), _rename(staging, database)]
    if have_staging and not have_db and have_backup:
        return [_rename(staging, database)]
    if not have_staging and have_db and have_backup:
        return []
    found = sorted(names & {database, staging, backup})
    raise SwapError(f"cannot swap from {found}: expected {staging} beside {database}")


def unexpected_restore_errors(log: str, allowed: Iterable[str]) -> list[str]:
    """`pg_restore` error lines that none of `allowed` explains.

    The explanation is on the error line or the `Command was:` line under
    it."""
    ok = tuple(allowed)
    lines = log.splitlines()
    bad = []
    for i, line in enumerate(lines):
        if "error:" not in line:
            continue
        context = line + (lines[i + 1] if i + 1 < len(lines) else "")
        if not any(a in context for a in ok):
            bad.append(line.strip())
    return bad


QUERY_FIRST_WORDS = frozenset({"select", "with"})


def query_refusal(database: str, sql: str, params: WsRefreshParams) -> str | None:
    """Why the review's read-only query helper refuses `sql`, or None.

    One SELECT, against the research database or a kept backup. A backslash
    would let `psql`-style meta-commands through a later change, and a
    second statement could follow a harmless first one, so both are
    refused outright; the role is read-only as well."""
    if database != params.database and not database.startswith(params.backup_prefix):
        return f"{database} is neither {params.database} nor a {params.backup_prefix}* backup"
    body = sql.strip().rstrip(";").strip()
    if not body:
        return "empty query"
    if "\\" in body:
        return "backslashes are refused"
    if ";" in body:
        return "one statement only"
    if body.split(None, 1)[0].lower() not in QUERY_FIRST_WORDS:
        return "SELECT or WITH only"
    return None


def render_attention(run: RunState, finished: datetime, log_path: str, resolve_cmd: str) -> str:
    """The attention file for a refresh whose outgoing copy held rows the
    new one lacks. The headless review writes under `## Review`."""
    left = run.leftovers or Leftovers()
    lines = [
        f"# Workstation refresh {run.week}: the old copy held data wivie lacks",
        "",
        f"The refresh finished {finished:%Y-%m-%d %H:%M} PT and swapped in wivie's copy. "
        f"The outgoing workstation database is kept as `{run.backup}` until you resolve "
        "this file. Nothing in it was copied forward.",
        "",
        f"Log: `{log_path}`",
        "",
    ]
    if left.generations:
        lines += ["## Generations only on the workstation", ""]
        lines += [f"- `{g}`" for g in left.generations] + [""]
    if left.tables:
        lines += ["## Tables only on the workstation", ""]
        lines += [f"- `{t}`" for t in left.tables] + [""]
    if left.more_rows:
        lines += ["## Tables with more rows on the workstation", ""]
        lines += ["| table | old copy | wivie's copy |", "|---|---|---|"]
        lines += [f"| {t} | {o:,} | {n:,} |" for t, o, n in left.more_rows] + [""]
    if left.runs:
        shown = left.runs[:50]
        lines += [f"## `runs` rows only on the workstation ({len(left.runs)})", ""]
        lines += [f"- `{r}`" for r in shown]
        if len(left.runs) > len(shown):
            lines.append(f"- and {len(left.runs) - len(shown)} more")
        lines.append("")
    lines += [
        "## To resolve",
        "",
        f"Export anything worth keeping from `{run.backup}`, then run `{resolve_cmd}`. "
        "That drops the old database and moves this file to `resolved/`.",
        "",
        "## Review",
        "",
        "(pending: the headless review writes here)",
        "",
    ]
    return "\n".join(lines)


def render_failure(run: RunState, error: str, log_path: str) -> str:
    """The attention file for a step that keeps failing."""
    return "\n".join(
        [
            f"# Workstation refresh {run.week}: stuck at `{run.step}`",
            "",
            f"`{run.step}` failed {run.failures} times in a row. Each trigger, every two hours "
            "and at logon, tries it again; the database still serves the copy from before "
            "this run.",
            "",
            f"Last error: `{error}`",
            "",
            f"Log: `{log_path}`",
            "",
            "Delete this file once the step runs again.",
            "",
        ]
    )


def render_stalled(hours: float, state_path: str) -> str:
    """The attention file for a run that holds the lock without moving."""
    return "\n".join(
        [
            "# Workstation refresh: a run holds the lock and has stopped moving",
            "",
            f"Another `cscan ws-refresh run` holds the refresh lock, and `{state_path}` "
            f"has not changed for {hours:.1f} hours. Every scheduled start exits without "
            "doing anything until that process ends.",
            "",
            "Find it with `Get-CimInstance Win32_Process -Filter \"Name='cscan.exe'\"` and end "
            "its tree with `taskkill /F /T /PID <pid>`; the next start resumes the step it "
            "was on. Delete this file afterwards.",
            "",
        ]
    )


def _iso(value: date | datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def state_to_dict(state: State) -> dict[str, Any]:
    cur = state.current
    current = None
    if cur is not None:
        current = {
            "week": _iso(cur.week),
            "step": cur.step,
            "started": _iso(cur.started),
            "dump": cur.dump,
            "backup": cur.backup,
            "failures": cur.failures,
            "flagged": cur.flagged,
            "leftovers": asdict(cur.leftovers) if cur.leftovers is not None else None,
            "notes": list(cur.notes),
        }
    return {"current": current, "last_done": _iso(state.last_done)}


def _leftovers(raw: Mapping[str, Any] | None) -> Leftovers | None:
    if raw is None:
        return None
    return Leftovers(
        more_rows=tuple((str(t), int(o), int(n)) for t, o, n in raw.get("more_rows", ())),
        tables=tuple(raw.get("tables", ())),
        generations=tuple(raw.get("generations", ())),
        runs=tuple(raw.get("runs", ())),
    )


def state_from_dict(raw: Mapping[str, Any]) -> State:
    cur = raw.get("current")
    current = None
    if cur is not None:
        current = RunState(
            week=date.fromisoformat(cur["week"]),
            step=cur["step"],
            started=datetime.fromisoformat(cur["started"]),
            dump=cur["dump"],
            backup=cur["backup"],
            failures=int(cur.get("failures", 0)),
            flagged=bool(cur.get("flagged", False)),
            leftovers=_leftovers(cur.get("leftovers")),
            notes=tuple(cur.get("notes", ())),
        )
    last = raw.get("last_done")
    return State(current=current, last_done=date.fromisoformat(last) if last else None)
