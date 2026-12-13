"""Refresh the workstation's research copy from `wivie`, unattended (ADR 217).

The IO half of `core.ws_refresh`, and both ends of the copy:

- **On `wivie`, `cscan ws-refresh source`** dumps the research database
  inside one exported snapshot and counts every table in that same
  snapshot, so the counts stay exact whatever `wivie` writes afterwards.
  The workstation starts it over ssh under `wivie`'s nightly lock, and
  `cscan ws-refresh weekly-status` reports the week's weekly.
- **On the workstation, `cscan ws-refresh run`** is what Task Scheduler
  starts at logon and every two hours. Each start reads the state file,
  asks `core.ws_refresh.plan` what to do, and runs the remaining steps.

**Every step is safe to kill** (owner, 2026-12-13: the workstation is
restarted and shut down). The state file is written after each step, and a
step that was cut off runs again: the dump is redone if it left no
manifest, the copy resumes each file at the byte it reached, the restore
starts over into a fresh staging database, and the swap reads which
databases exist before renaming anything.

**The old copy is kept only when it held something `wivie` lacks.** Then
it is renamed `capitalscan_pre_refresh_<date>`, an attention file is
written under `reports/ws_refresh/attention/`, and a headless Claude Code
run reviews it with read-only queries. `cscan ws-refresh resolve <date>`
drops it. A clean refresh drops the old copy itself.

**No `runs` row.** The database the row would be written to is the one the
run replaces, and a row written after the swap would make every refresh
find a workstation-only run in the next one. `reports/ws_refresh/
history.jsonl` is the record.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import traceback
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path
from typing import IO, Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine, make_url
from sqlalchemy.engine.url import URL
from sqlalchemy.exc import OperationalError

from capitalscan.core import ws_refresh as core
from capitalscan.core.config import DEFAULT_WS_REFRESH, WsRefreshParams
from capitalscan.jobs import db as db_cli
from capitalscan.jobs import db_io
from capitalscan.jobs.roles import DEFAULT_ROLE, grant_statements

LA = ZoneInfo("America/Los_Angeles")
REPORT_DIR = db_cli.REPO_ROOT / "reports" / "ws_refresh"
MANIFEST = "manifest.json"
# `flock -E`: the exit code a held lock returns, so "busy" reads apart from
# a failed dump. EX_TEMPFAIL.
BUSY = 75
HASH_RE = re.compile(r"^[0-9a-f]{16}$")

Echo = Callable[[str], None]


class Deferred(Exception):  # noqa: N818 - not an error: the next trigger retries
    """The step cannot run now and nothing is wrong: the next trigger
    retries it without counting a failure."""


class StepFailed(RuntimeError):
    """A step failed. `retry_from` names an earlier step to go back to."""

    def __init__(self, message: str, retry_from: str | None = None) -> None:
        super().__init__(message)
        self.retry_from = retry_from


class SimulatedCrash(BaseException):
    """`--stop-at` reached: the process stops as a kill would, without
    saving anything the step had not saved."""


# --- paths and state ------------------------------------------------------


@dataclass(frozen=True)
class Paths:
    root: Path

    @property
    def state(self) -> Path:
        return self.root / "state.json"

    @property
    def history(self) -> Path:
        return self.root / "history.jsonl"

    @property
    def triggers(self) -> Path:
        return self.root / "triggers.log"

    @property
    def lock(self) -> Path:
        return self.root / "run.lock"

    @property
    def attention(self) -> Path:
        return self.root / "attention"

    def log(self, run: core.RunState) -> Path:
        return self.root / f"{run.started:%Y%m%d}.log"


def load_state(paths: Paths) -> core.State:
    if not paths.state.exists():
        return core.State()
    return core.state_from_dict(json.loads(paths.state.read_text(encoding="utf-8")))


def save_state(paths: Paths, state: core.State) -> None:
    """Written to a temporary file and moved into place, so a kill mid-write
    leaves the previous state rather than half a file."""
    paths.root.mkdir(parents=True, exist_ok=True)
    tmp = paths.state.with_suffix(".tmp")
    tmp.write_text(json.dumps(core.state_to_dict(state), indent=1), encoding="utf-8")
    os.replace(tmp, paths.state)


def append_history(paths: Paths, entry: Mapping[str, Any]) -> None:
    paths.root.mkdir(parents=True, exist_ok=True)
    with paths.history.open("a", encoding="utf-8") as f:
        f.write(json.dumps(dict(entry), default=str) + "\n")


@contextmanager
def single_instance(path: Path) -> Iterator[bool]:
    """True while this process holds `path`'s lock, False when another one
    does. The operating system drops the lock when the process dies, so a
    killed run never leaves a stale lock behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    f = path.open("a+")
    try:
        f.seek(0)
        if sys.platform == "win32":
            import msvcrt

            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                yield False
                return
        else:
            import fcntl

            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                yield False
                return
        yield True
    finally:
        f.close()


def now_pacific() -> datetime:
    """A naive Pacific wall clock, the weekly's own (`core.ws_refresh`)."""
    return datetime.now(LA).replace(tzinfo=None, microsecond=0)


# --- connections ----------------------------------------------------------


def research_url() -> URL:
    db_cli._load_env()
    return make_url(os.environ["DATABASE_URL_RESEARCH"])


def engine_for(database: str, url: URL | None = None) -> Engine:
    base = url or research_url()
    return db_io.get_engine(
        base.set(database=database).render_as_string(hide_password=False), use_null_pool=True
    )


def with_connect_timeout(url: URL, seconds: int) -> URL:
    """`url` with libpq's `connect_timeout`, so a probe fails in seconds."""
    return url.update_query_dict({"connect_timeout": str(seconds)})


@contextmanager
def admin(url: URL | None = None, connect_timeout: int | None = None) -> Iterator[Connection]:
    """An autocommit connection to `postgres`, for database-level DDL."""
    base = url or research_url()
    if connect_timeout is not None:
        base = with_connect_timeout(base, connect_timeout)
    engine = engine_for("postgres", base)
    try:
        with engine.connect() as conn:
            yield conn.execution_options(isolation_level="AUTOCOMMIT")
    finally:
        engine.dispose()


def libpq_env(url: URL) -> dict[str, str]:
    env = dict(os.environ)
    if url.password:
        env["PGPASSWORD"] = str(url.password)
    return env


def libpq_args(url: URL, database: str) -> list[str]:
    return [
        "-h",
        url.host or "localhost",
        "-p",
        str(url.port or 5432),
        "-U",
        url.username or "postgres",
        "-d",
        database,
    ]


def pg_tool(name: str) -> str:
    """A Postgres client tool. On the workstation the newest one under
    Program Files, which is the 18 client the restores were measured with;
    elsewhere the one on PATH."""
    if sys.platform == "win32":
        root = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
        found = sorted(
            (p for p in root.glob(f"*/bin/{name}.exe") if p.parent.parent.name.isdigit()),
            key=lambda p: int(p.parent.parent.name),
        )
        if found:
            return str(found[-1])
    on_path = shutil.which(name)
    if on_path:
        return on_path
    raise StepFailed(f"no {name} client found")


TABLES_SQL = """
SELECT c.relname
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') AND NOT c.relispartition
ORDER BY 1
"""
OBJECTS_SQL = """
SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
"""
SEQUENCES_SQL = """
SELECT sequencename, coalesce(last_value, 0) FROM pg_sequences
WHERE schemaname = 'public' ORDER BY 1
"""
# Dropped columns keep a `pg_attribute` row (CLAUDE.md).
GENERATION_TABLES_SQL = """
SELECT c.relname
FROM pg_attribute a
JOIN pg_class c ON c.oid = a.attrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') AND NOT c.relispartition
  AND a.attname = 'config_hash' AND a.attnum > 0 AND NOT a.attisdropped
ORDER BY 1
"""


def table_counts(conn: Connection, skip: tuple[str, ...] = ()) -> dict[str, int | None]:
    """Exact `count(*)` of every table. A table in `skip` reads None: its
    rows are not copied, so counting them is wasted work."""
    out: dict[str, int | None] = {}
    for (table,) in conn.execute(text(TABLES_SQL)).all():
        out[table] = (
            None
            if table in skip
            else int(conn.execute(text(f'SELECT count(*) FROM public."{table}"')).scalar_one())
        )
    return out


def database_shape(conn: Connection) -> tuple[int, dict[str, int]]:
    objects = int(conn.execute(text(OBJECTS_SQL)).scalar_one())
    sequences = {str(s): int(v) for s, v in conn.execute(text(SEQUENCES_SQL)).all()}
    return objects, sequences


def generations(conn: Connection) -> set[str]:
    found: set[str] = set()
    for (table,) in conn.execute(text(GENERATION_TABLES_SQL)).all():
        rows = conn.execute(text(f'SELECT DISTINCT config_hash FROM public."{table}"')).all()
        found.update(str(h) for (h,) in rows if h is not None)
    return found


def run_ids(conn: Connection) -> set[str]:
    return {str(r) for (r,) in conn.execute(text("SELECT run_id FROM runs")).all()}


def database_names(conn: Connection) -> set[str]:
    return {str(d) for (d,) in conn.execute(text("SELECT datname FROM pg_database")).all()}


def terminate(conn: Connection, database: str) -> int:
    rows = conn.execute(
        text(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = :db AND pid <> pg_backend_pid()"
        ),
        {"db": database},
    ).all()
    return len(rows)


def drop_database(conn: Connection, database: str) -> None:
    terminate(conn, database)
    conn.execute(text(f'DROP DATABASE IF EXISTS "{database}"'))


def md5(path: Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# --- the wivie end --------------------------------------------------------


WEEKLY_SQL = """
SELECT (scheduled_for AT TIME ZONE 'UTC')::date AS slot, status
FROM scheduled_runs WHERE job = 'weekly'
ORDER BY scheduled_for DESC LIMIT 1
"""


def weekly_status() -> dict[str, str] | None:
    """`wivie`'s latest weekly row. `scheduled_for` stores a Pacific wall
    clock under a UTC label (`scheduled_runs.resume_decision`), so its UTC
    digits are the slot's Saturday."""
    engine = db_io.get_engine(use_null_pool=True)
    try:
        with engine.connect() as conn:
            row = conn.execute(text(WEEKLY_SQL)).first()
    finally:
        engine.dispose()
    if row is None:
        return None
    return {"slot": row.slot.isoformat(), "status": str(row.status)}


def run_source(out: str, params: WsRefreshParams = DEFAULT_WS_REFRESH, echo: Echo = print) -> Path:
    """Dump the research database into `out` with a manifest.

    The manifest is written last and the folder is moved into place after
    it, so a folder named `out` is always complete. A `.partial` folder
    from a killed dump is deleted and the dump starts over."""
    final = Path(out).expanduser()
    if (final / MANIFEST).exists():
        echo(f"{final} is already complete")
        return final
    partial = final.with_name(final.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    final.parent.mkdir(parents=True, exist_ok=True)
    url = research_url()
    engine = db_io.get_engine(use_null_pool=True)
    started = time.monotonic()
    try:
        with engine.connect() as conn:
            conn = conn.execution_options(isolation_level="REPEATABLE READ")
            with conn.begin():
                snapshot = str(conn.execute(text("SELECT pg_export_snapshot()")).scalar_one())
                cmd = [
                    pg_tool("pg_dump"),
                    *libpq_args(url, url.database or params.database),
                    "-Fd",
                    "-j",
                    str(params.dump_jobs),
                    "-Z",
                    params.dump_compress,
                    "-O",
                    "-x",
                    f"--snapshot={snapshot}",
                    *[f"--exclude-table-data={t}" for t in params.exclude_table_data],
                    "-f",
                    str(partial),
                ]
                subprocess.run(cmd, env=libpq_env(url), check=True)
                dump_seconds = round(time.monotonic() - started)
                echo(f"dumped in {dump_seconds}s under snapshot {snapshot}")
                counts = table_counts(conn, params.exclude_table_data)
                objects, sequences = database_shape(conn)
                config_hash = conn.execute(
                    text("SELECT current_setting('capitalscan.default_config_hash', true)")
                ).scalar()
                alembic = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
                bars_max = conn.execute(
                    text("SELECT max(ts) FROM bars WHERE interval = '1d'")
                ).scalar()
    finally:
        engine.dispose()
    sizes = {p.name: p.stat().st_size for p in sorted(partial.iterdir()) if p.is_file()}
    files = {name: {"size": size, "md5": md5(partial / name)} for name, size in sizes.items()}
    manifest = {
        "taken_at": datetime.now(LA).isoformat(timespec="seconds"),
        "dump_seconds": dump_seconds,
        "compress": params.dump_compress,
        "excluded": list(params.exclude_table_data),
        "counts": counts,
        "objects": objects,
        "sequences": sequences,
        "config_hash": config_hash,
        "alembic": alembic,
        "bars_1d_max": bars_max.isoformat() if bars_max is not None else None,
        "files": files,
        "bytes": sum(sizes.values()),
    }
    (partial / MANIFEST).write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    os.replace(partial, final)
    echo(f"{final}: {len(files)} files, {manifest['bytes']:,} bytes")
    return final


# --- the workstation end --------------------------------------------------


def ssh_exe() -> str:
    found = shutil.which("ssh")
    if found:
        return found
    raise StepFailed("no ssh client on PATH")


def remote(params: WsRefreshParams, command: str) -> list[str]:
    """An ssh argv for `command` on `wivie`. Keepalives end a dead link in
    about two minutes, so a cut copy fails and resumes instead of hanging."""
    return [
        ssh_exe(),
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=20",
        "-o",
        "ServerAliveInterval=30",
        "-o",
        "ServerAliveCountMax=4",
        params.source_ssh,
        command,
    ]


def remote_dump_dir(params: WsRefreshParams, run: core.RunState) -> str:
    if not run.dump.startswith(params.dump_prefix):
        raise StepFailed(f"refusing a dump folder not named {params.dump_prefix}*: {run.dump}")
    return f"{params.source_dump_root}/{run.dump}"


def local_dump_dir(params: WsRefreshParams, run: core.RunState) -> Path:
    return Path(params.local_dump_root).expanduser() / run.dump


def dump_command(params: WsRefreshParams, run: core.RunState) -> str:
    return (
        f"cd {params.source_repo} && flock -w {params.lock_wait_seconds} -E {BUSY} "
        f"reports/nightly/nightly.lock .venv/bin/cscan ws-refresh source "
        f"--out {remote_dump_dir(params, run)}"
    )


def fetch_weekly(params: WsRefreshParams) -> core.Weekly | None:
    """`wivie`'s weekly row over ssh. None when it has none or cannot be
    reached; `core.ws_refresh.plan` then waits out the grace."""
    cmd = f"cd {params.source_repo} && .venv/bin/cscan ws-refresh weekly-status"
    try:
        proc = subprocess.run(
            remote(params, cmd), capture_output=True, text=True, timeout=120, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines:
        return None
    raw = json.loads(lines[-1])
    if raw is None:
        return None
    return core.Weekly(slot=date.fromisoformat(raw["slot"]), status=str(raw["status"]))


@dataclass
class Context:
    """What every step reads: the run, its parameters, a log, and the hook
    `--stop-at` uses to stop a run where a kill would."""

    run: core.RunState
    params: WsRefreshParams
    paths: Paths
    log: Echo
    out: IO[str]
    stop_at: str | None = None
    notes: list[str] = field(default_factory=list)

    def checkpoint(self, name: str) -> None:
        if self.stop_at is not None and self.stop_at == name:
            self.log(f"--stop-at {name}: stopping here as a kill would")
            raise SimulatedCrash(name)


def read_manifest(ctx: Context) -> dict[str, Any]:
    path = local_dump_dir(ctx.params, ctx.run) / MANIFEST
    if not path.exists():
        raise StepFailed("no local manifest; dumping again", retry_from="dump")
    return dict(json.loads(path.read_text(encoding="utf-8")))


def step_dump(ctx: Context) -> None:
    params, run = ctx.params, ctx.run
    ctx.out.flush()
    proc = subprocess.run(
        remote(params, dump_command(params, run)),
        stdout=ctx.out,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if proc.returncode == BUSY:
        raise Deferred("wivie's nightly lock is held")
    if proc.returncode != 0:
        raise StepFailed(f"the dump on wivie exited {proc.returncode}")
    got = subprocess.run(
        remote(params, f"cat {remote_dump_dir(params, run)}/{MANIFEST}"),
        capture_output=True,
        text=True,
        check=False,
    )
    if got.returncode != 0:
        raise StepFailed(f"could not read wivie's manifest: exit {got.returncode}")
    manifest = json.loads(got.stdout)
    local = local_dump_dir(params, run)
    local.mkdir(parents=True, exist_ok=True)
    (local / MANIFEST).write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    ctx.notes.append(
        f"dump {manifest['dump_seconds']}s, {manifest['bytes']:,} bytes, "
        f"bars to {manifest.get('bars_1d_max')}"
    )


def step_copy(ctx: Context) -> None:
    params, run = ctx.params, ctx.run
    manifest = read_manifest(ctx)
    files: dict[str, dict[str, Any]] = manifest["files"]
    local = local_dump_dir(params, run)
    have = {p.name: p.stat().st_size for p in local.iterdir() if p.is_file() and p.name != MANIFEST}
    todo = core.copy_plan({n: int(f["size"]) for n, f in files.items()}, have)
    started = time.monotonic()
    for i, (name, offset) in enumerate(todo, 1):
        if offset:
            ctx.log(f"resuming {name} at byte {offset:,}")
        with (local / name).open("ab" if offset else "wb") as f:
            proc = subprocess.run(
                remote(params, f"tail -c +{offset + 1} {remote_dump_dir(params, run)}/{name}"),
                stdout=f,
                check=False,
            )
        if proc.returncode != 0:
            raise StepFailed(f"copying {name} exited {proc.returncode}")
        ctx.checkpoint(f"copy:{i}")
    bad = [n for n, f in files.items() if md5(local / n) != f["md5"]]
    if bad:
        for name in bad:
            (local / name).unlink(missing_ok=True)
        raise StepFailed(f"checksum mismatch, fetching again: {', '.join(sorted(bad))}")
    ctx.notes.append(
        f"copy {round(time.monotonic() - started)}s for {len(todo)} of {len(files)} files"
    )


def ensure_local_database(ctx: Context) -> None:
    """Start Docker Desktop and the container when the database is down.
    Neither restarts after a reboot on the workstation (CLAUDE.md)."""
    params = ctx.params

    def up() -> bool:
        try:
            with admin(connect_timeout=params.probe_timeout_seconds) as conn:
                conn.execute(text("SELECT 1"))
            return True
        except OperationalError:
            return False

    def docker_ok(docker: str) -> bool:
        try:
            probe = subprocess.run(
                [docker, "info"],
                capture_output=True,
                check=False,
                timeout=params.docker_probe_seconds,
            )
        except subprocess.TimeoutExpired:
            return False
        return probe.returncode == 0

    if up():
        return
    docker = db_cli._docker_executable()
    if docker is None:
        raise StepFailed("the research database is down and there is no docker executable")
    if not docker_ok(docker):
        start_docker_desktop(ctx)
        deadline = time.monotonic() + params.docker_start_seconds
        while not docker_ok(docker):
            if time.monotonic() > deadline:
                raise Deferred("Docker Desktop did not come up")
            time.sleep(5)
    container = os.environ.get("CAPSCAN_PG_CONTAINER", "capitalscan-postgres")
    ctx.log(f"starting container {container}")
    subprocess.run([docker, "start", container], capture_output=True, check=True)
    deadline = time.monotonic() + params.database_start_seconds
    while not up():
        if time.monotonic() > deadline:
            raise StepFailed("the database did not accept connections")
        time.sleep(3)


def start_docker_desktop(ctx: Context) -> None:
    """Detached, so Docker Desktop outlives this run."""
    if sys.platform == "win32":
        desktop = os.environ.get(
            "CAPSCAN_DOCKER_DESKTOP", r"C:\Program Files\Docker\Docker\Docker Desktop.exe"
        )
        ctx.log("starting Docker Desktop")
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        subprocess.Popen([desktop], creationflags=flags, close_fds=True)
    else:
        raise StepFailed("the research database is down and Docker is not running")


def step_restore(ctx: Context) -> None:
    params = ctx.params
    ensure_local_database(ctx)
    url = research_url()
    with admin(url) as conn:
        drop_database(conn, params.staging_database)
        conn.execute(text(f'CREATE DATABASE "{params.staging_database}"'))
    env = libpq_env(url)
    # The container's 64 MB /dev/shm cannot hold parallel index builds.
    env["PGOPTIONS"] = "-c max_parallel_maintenance_workers=0"
    started = time.monotonic()
    proc = subprocess.run(
        [
            pg_tool("pg_restore"),
            *libpq_args(url, params.staging_database),
            "-j",
            str(params.restore_jobs),
            "-O",
            "-x",
            str(local_dump_dir(params, ctx.run)),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    ctx.out.write(proc.stdout + proc.stderr)
    bad = core.unexpected_restore_errors(proc.stdout + proc.stderr, params.restore_allowed_errors)
    if proc.returncode not in (0, 1) or bad:
        raise StepFailed(f"pg_restore exited {proc.returncode}: {bad[:3]}")
    ctx.notes.append(f"restore {round(time.monotonic() - started)}s")


def step_verify(ctx: Context) -> None:
    manifest = read_manifest(ctx)
    engine = engine_for(ctx.params.staging_database)
    try:
        with engine.connect() as conn:
            restored = table_counts(conn)
            objects, sequences = database_shape(conn)
    finally:
        engine.dispose()
    got = {t: int(n or 0) for t, n in restored.items()}
    problems = core.count_problems(manifest["counts"], got, ctx.params.exclude_table_data)
    if objects != manifest["objects"]:
        problems.append(f"{objects} schema objects restored, {manifest['objects']} dumped")
    if problems:
        raise StepFailed("; ".join(problems[:5]), retry_from="restore")
    moved = [s for s, v in manifest["sequences"].items() if sequences.get(s) != v]
    if moved:
        # Sequences sit outside the snapshot; under the nightly lock nothing
        # writes research, so a difference is worth reading, not failing on.
        ctx.log(f"sequences differ from the manifest: {moved}")
    ctx.notes.append(f"verified {len(got)} tables and {objects} objects")


def step_compare(ctx: Context) -> None:
    params = ctx.params
    with admin() as conn:
        exists = params.database in database_names(conn)
    if not exists:
        ctx.run = replace(ctx.run, leftovers=core.Leftovers())
        return
    old_engine, new_engine = engine_for(params.database), engine_for(params.staging_database)
    try:
        with old_engine.connect() as old, new_engine.connect() as new:
            found = core.leftovers(
                {t: int(n or 0) for t, n in table_counts(old, params.exclude_table_data).items()},
                {t: int(n or 0) for t, n in table_counts(new, params.exclude_table_data).items()},
                generations(old),
                generations(new),
                run_ids(old),
                run_ids(new),
                params.exclude_table_data,
            )
    finally:
        old_engine.dispose()
        new_engine.dispose()
    ctx.run = replace(ctx.run, leftovers=found)
    ctx.notes.append("old copy: nothing wivie lacks" if found.empty else "old copy: leftovers")


def step_vacuum(ctx: Context) -> None:
    engine = engine_for(ctx.params.staging_database)
    started = time.monotonic()
    try:
        with engine.connect() as conn:
            conn.execution_options(isolation_level="AUTOCOMMIT").execute(
                text("VACUUM (PARALLEL 0, ANALYZE)")
            )
    finally:
        engine.dispose()
    ctx.notes.append(f"vacuum {round(time.monotonic() - started)}s")


def step_swap(ctx: Context) -> None:
    params, run = ctx.params, ctx.run
    manifest = read_manifest(ctx)
    config_hash = str(manifest.get("config_hash") or "")
    if not HASH_RE.match(config_hash):
        raise StepFailed(f"wivie's manifest carries no config hash: {config_hash!r}")
    with admin() as conn:
        rows = conn.execute(
            text(
                "SELECT pid, state, extract(epoch FROM now() - state_change) AS idle "
                "FROM pg_stat_activity WHERE datname = :db AND pid <> pg_backend_pid()"
            ),
            {"db": params.database},
        ).all()
        quiet = params.idle_connection_minutes * 60
        busy = [r for r in rows if r.state != "idle" or (r.idle or 0) < quiet]
        if busy:
            raise Deferred(f"{len(busy)} connection(s) using {params.database}")
        for r in rows:
            conn.execute(text("SELECT pg_terminate_backend(:pid)"), {"pid": r.pid})
        statements = core.swap_statements(
            database_names(conn), params.database, params.staging_database, run.backup
        )
        for i, stmt in enumerate(statements, 1):
            try:
                conn.execute(text(stmt))
            except OperationalError as exc:
                raise Deferred(f"rename refused: {exc.orig}") from exc
            ctx.log(stmt)
            ctx.checkpoint(f"swap:{i}")
        conn.execute(
            text(
                f'ALTER DATABASE "{params.database}" '
                f"SET capitalscan.default_config_hash = '{config_hash}'"
            )
        )
    ctx.notes.append(f"swapped; old copy {run.backup}; config hash {config_hash}")


def step_grants(ctx: Context) -> None:
    """`-O -x` restores no grants, so the read-only role comes back unable
    to read (OPERATIONS, step 8). Every statement but the first, which sets
    the role's password: the role is cluster-wide and keeps it."""
    mcp = os.environ.get("DATABASE_URL_MCP")
    role = (make_url(mcp).username if mcp else None) or DEFAULT_ROLE
    with admin() as conn:
        known = conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": role}).first()
    if known is None:
        ctx.notes.append(f"no role {role}; grants skipped")
        return
    engine = engine_for(ctx.params.database)
    try:
        with engine.begin() as conn:
            for stmt in grant_statements(role, "unused", ctx.params.database)[1:]:
                conn.execute(text(stmt))
    finally:
        engine.dispose()
    ctx.notes.append(f"grants for {role}")


def cscan_command() -> str:
    """This environment's `cscan`, relative to the repo, as the review's
    permission rule names it."""
    exe = Path(sys.executable).with_name("cscan.exe" if sys.platform == "win32" else "cscan")
    try:
        return exe.relative_to(db_cli.REPO_ROOT).as_posix()
    except ValueError:
        return exe.as_posix()


REVIEW_PROMPT = """\
You are reviewing an automated refresh of CapitalScan's workstation research
database (ADR 217). Read {attention} first.

The refresh replaced the workstation's database `{database}` with a copy of
wivie's, and kept the outgoing workstation copy as `{backup}` because it held
rows wivie's copy lacks. Find out what each finding is. Query read-only with:

    {query} --db <database> "<one SELECT>"

where <database> is `{database}` (wivie's copy, current) or `{backup}` (the
old workstation copy). Read CLAUDE.md and docs/OPERATIONS.md, section
"Refreshing the workstation from `wivie`", for context: on 2026-12-08 the
extra rows were ones wivie had deleted, and in October they were ablation-arm
generations only the workstation ran.

For each finding say which it is: (a) workstation-only research worth keeping,
with what to export and how; (b) rows wivie deleted since the last refresh,
and whether that deletion looks correct; or (c) disposable, such as test runs.
Replace the "(pending: ...)" line under "## Review" in {attention} with your
conclusions: what each finding is, the queries and numbers behind it, and one
recommendation, resolve (drop the backup) or keep and export first.

Do not run `cscan ws-refresh resolve`, do not change any database, and do not
edit any file but {attention}.
"""


def review(ctx: Context, attention: Path) -> None:
    """A headless Claude Code run that reads the attention file, queries
    both copies read-only, and writes its findings into the file (owner,
    2026-12-13: no notification channel is set up yet)."""
    claude = shutil.which("claude")
    if claude is None:
        fallback = Path.home() / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude")
        claude = str(fallback) if fallback.exists() else None
    if claude is None:
        ctx.log("no claude CLI; the attention file waits for a person")
        return
    rel = attention.relative_to(db_cli.REPO_ROOT).as_posix()
    query = f"{cscan_command()} ws-refresh query"
    prompt = REVIEW_PROMPT.format(
        attention=rel, database=ctx.params.database, backup=ctx.run.backup, query=query
    )
    args = [
        claude,
        "-p",
        prompt,
        "--permission-mode",
        "dontAsk",
        "--allowedTools",
        "Read",
        "Grep",
        "Glob",
        f"Edit(./{rel})",
        f"Bash({query}:*)",
    ]
    ctx.log(f"headless review of {rel}")
    ctx.out.flush()
    try:
        proc = subprocess.run(
            args,
            cwd=db_cli.REPO_ROOT,
            stdout=ctx.out,
            stderr=subprocess.STDOUT,
            timeout=ctx.params.review_timeout_seconds,
            check=False,
        )
        ctx.log(f"review exited {proc.returncode}")
    except subprocess.TimeoutExpired:
        ctx.log("review timed out")


def step_finish(ctx: Context) -> None:
    params, run = ctx.params, ctx.run
    left = run.leftovers or core.Leftovers()
    if left.empty:
        with admin() as conn:
            drop_database(conn, run.backup)
        ctx.notes.append(f"dropped {run.backup}")
    else:
        ctx.paths.attention.mkdir(parents=True, exist_ok=True)
        attention = ctx.paths.attention / f"{run.started:%Y%m%d}.md"
        if not attention.exists():
            attention.write_text(
                core.render_attention(
                    run,
                    now_pacific(),
                    ctx.paths.log(run).as_posix(),
                    f"cscan ws-refresh resolve {run.started:%Y%m%d}",
                ),
                encoding="utf-8",
            )
            review(ctx, attention)
        ctx.notes.append(f"kept {run.backup}; see {attention.name}")
    shutil.rmtree(local_dump_dir(params, run), ignore_errors=True)
    subprocess.run(
        remote(
            params, f"rm -rf {remote_dump_dir(params, run)} {remote_dump_dir(params, run)}.partial"
        ),
        capture_output=True,
        check=False,
    )


STEP_FUNCTIONS: dict[str, Callable[[Context], None]] = {
    "dump": step_dump,
    "copy": step_copy,
    "restore": step_restore,
    "verify": step_verify,
    "compare": step_compare,
    "vacuum": step_vacuum,
    "swap": step_swap,
    "grants": step_grants,
    "finish": step_finish,
}


# From `swap` on, an old run is finished rather than thrown away: a kill
# between the two renames leaves no database under the research name, and
# dropping the staging copy then would drop the only current one.
FINISH_WHEN_STALE = frozenset({"swap", "grants", "finish"})


def discard(params: WsRefreshParams, run: core.RunState, log: Echo) -> None:
    """Throw away a run from an earlier week that had not reached the swap:
    its staging database and both dump folders."""
    if run.step in FINISH_WHEN_STALE:
        raise StepFailed(f"refusing to discard a run at {run.step}; it must finish")
    try:
        with admin() as conn:
            names = database_names(conn)
            if params.staging_database in names:
                if params.database not in names:
                    raise StepFailed(
                        f"{params.database} is missing; keeping {params.staging_database}"
                    )
                drop_database(conn, params.staging_database)
    except OperationalError:
        log("database down; the next restore drops the staging copy")
    shutil.rmtree(local_dump_dir(params, run), ignore_errors=True)
    subprocess.run(
        remote(
            params, f"rm -rf {remote_dump_dir(params, run)} {remote_dump_dir(params, run)}.partial"
        ),
        capture_output=True,
        check=False,
    )
    log(f"discarded the {run.week} run at {run.step}")


# --- the scheduled entry point --------------------------------------------


def flag_stalled(params: WsRefreshParams, paths: Paths, now: float) -> bool:
    """Write one attention file when the run holding the lock has not saved
    progress for `stalled_hours`. True when it wrote one."""
    if not paths.state.exists():
        return False
    hours = (now - paths.state.stat().st_mtime) / 3600
    note = paths.attention / "stalled.md"
    if hours < params.stalled_hours or note.exists():
        return False
    paths.attention.mkdir(parents=True, exist_ok=True)
    note.write_text(core.render_stalled(hours, paths.state.as_posix()), encoding="utf-8")
    return True


def _trigger_line(paths: Paths, message: str) -> None:
    paths.root.mkdir(parents=True, exist_ok=True)
    with paths.triggers.open("a", encoding="utf-8") as f:
        f.write(f"{now_pacific():%Y-%m-%d %H:%M:%S} {message}\n")


def run(
    params: WsRefreshParams = DEFAULT_WS_REFRESH,
    *,
    force: bool = False,
    stop_at: str | None = None,
    echo: Echo = print,
    now: Callable[[], datetime] = now_pacific,
    paths: Paths | None = None,
    weekly: Callable[[WsRefreshParams], core.Weekly | None] = fetch_weekly,
    steps: Mapping[str, Callable[[Context], None]] = STEP_FUNCTIONS,
    discard_run: Callable[[WsRefreshParams, core.RunState, Echo], None] = discard,
) -> int:
    """One trigger. 0 when it finished, deferred, waited or had nothing to
    do; 1 when a step failed, which the next trigger retries."""
    paths = paths or Paths(REPORT_DIR)
    with single_instance(paths.lock) as mine:
        if not mine:
            echo("another refresh is running")
            flag_stalled(params, paths, time.time())
            return 0
        state = load_state(paths)
        decision = core.plan(now(), state, weekly(params), params, force=force)
        if decision.discard is not None:
            stale = decision.discard
            if stale.step in FINISH_WHEN_STALE:
                echo(f"finishing the {stale.week} run first: its copy is already swapped in")
                code = _run_steps(stale, state, params, paths, echo, stop_at, steps)
                if code != 0:
                    return code
                state = load_state(paths)
                decision = core.plan(now(), state, weekly(params), params, force=force)
            else:
                discard_run(params, stale, echo)
                state = replace(state, current=None)
                save_state(paths, state)
        _trigger_line(paths, f"{decision.action}: {decision.reason}")
        echo(decision.reason)
        if decision.action in (core.IDLE, core.WAIT):
            return 0
        current = state.current
        if decision.action == core.START or current is None:
            current = core.new_run(decision.week, now(), params)
            state = replace(state, current=current)
            save_state(paths, state)
        return _run_steps(current, state, params, paths, echo, stop_at, steps)


def _run_steps(
    current: core.RunState,
    state: core.State,
    params: WsRefreshParams,
    paths: Paths,
    echo: Echo,
    stop_at: str | None,
    steps: Mapping[str, Callable[[Context], None]],
) -> int:
    paths.root.mkdir(parents=True, exist_ok=True)
    with paths.log(current).open("a", encoding="utf-8") as out:

        def log(message: str) -> None:
            line = f"{now_pacific():%Y-%m-%d %H:%M:%S} {message}"
            out.write(line + "\n")
            out.flush()
            echo(line)

        def interrupted(signum: int, _frame: object) -> None:
            log(f"signal {signum} during {current.step}; the next trigger resumes it")
            raise SystemExit(1)

        previous = {}
        for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
            if hasattr(signal, name):
                sig = getattr(signal, name)
                previous[sig] = signal.signal(sig, interrupted)
        try:
            return _steps_loop(current, state, params, paths, log, out, stop_at, steps)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)


def _steps_loop(
    current: core.RunState,
    state: core.State,
    params: WsRefreshParams,
    paths: Paths,
    log: Echo,
    out: IO[str],
    stop_at: str | None,
    steps: Mapping[str, Callable[[Context], None]],
) -> int:
    while current.step != "done":
        step = current.step
        ctx = Context(run=current, params=params, paths=paths, log=log, out=out, stop_at=stop_at)
        ctx.checkpoint(step)
        log(f"{step}: start")
        started = time.monotonic()
        try:
            steps[step](ctx)
        except Deferred as exc:
            log(f"{step}: deferred, {exc}")
            return 0
        except Exception as exc:  # noqa: BLE001 - every failure is retried
            failed = replace(ctx.run, failures=ctx.run.failures + 1)
            retry = getattr(exc, "retry_from", None)
            if retry:
                failed = replace(failed, step=retry)
            log(f"{step}: failed ({failed.failures}), {exc}")
            out.write(traceback.format_exc())
            if failed.failures >= params.failures_before_attention and not failed.flagged:
                paths.attention.mkdir(parents=True, exist_ok=True)
                (paths.attention / f"{failed.started:%Y%m%d}-stuck.md").write_text(
                    core.render_failure(failed, str(exc), paths.log(failed).as_posix()),
                    encoding="utf-8",
                )
                failed = replace(failed, flagged=True)
            save_state(paths, replace(state, current=failed))
            return 1
        notes = tuple(ctx.notes)
        current = replace(ctx.run, notes=ctx.run.notes + notes).advance()
        log(f"{step}: done in {round(time.monotonic() - started)}s {'; '.join(notes)}")
        if current.step == "done":
            state = core.State(current=None, last_done=current.week)
            append_history(
                paths,
                {
                    "week": current.week,
                    "started": current.started,
                    "finished": now_pacific(),
                    "backup_kept": not (current.leftovers or core.Leftovers()).empty,
                    "notes": list(current.notes),
                },
            )
        else:
            state = replace(state, current=current)
        save_state(paths, state)
    return 0


# --- status, resolve, query -----------------------------------------------


def status(params: WsRefreshParams = DEFAULT_WS_REFRESH, paths: Paths | None = None) -> list[str]:
    paths = paths or Paths(REPORT_DIR)
    state = load_state(paths)
    lines = [f"last refresh week: {state.last_done or 'none'}"]
    cur = state.current
    if cur is not None:
        lines.append(
            f"in flight: the {cur.week} run at {cur.step}, started {cur.started:%Y-%m-%d %H:%M}, "
            f"{cur.failures} failure(s)"
        )
    pending = sorted(paths.attention.glob("*.md")) if paths.attention.exists() else []
    lines += [f"needs attention: {p.as_posix()}" for p in pending]
    try:
        with admin() as conn:
            kept = sorted(d for d in database_names(conn) if d.startswith(params.backup_prefix))
        lines += [f"kept backup: {d}" for d in kept]
    except OperationalError:
        lines.append("database unreachable")
    return lines


def resolve(
    day: str, params: WsRefreshParams = DEFAULT_WS_REFRESH, paths: Paths | None = None
) -> list[str]:
    """Drop the backup a refresh kept and file its attention notes away."""
    paths = paths or Paths(REPORT_DIR)
    if not re.fullmatch(r"\d{8}", day):
        raise ValueError(f"expected a date as YYYYMMDD, got {day!r}")
    backup = f"{params.backup_prefix}{day}"
    done = [f"dropped {backup}"]
    with admin() as conn:
        drop_database(conn, backup)
    filed = paths.attention / "resolved"
    for note in sorted(paths.attention.glob(f"{day}*.md")):
        filed.mkdir(parents=True, exist_ok=True)
        os.replace(note, filed / note.name)
        done.append(f"filed {note.name} under resolved/")
    append_history(paths, {"resolved": day, "at": now_pacific(), "dropped": backup})
    return done


def query(database: str, sql: str, params: WsRefreshParams = DEFAULT_WS_REFRESH) -> list[str]:
    """One read-only SELECT for the headless review, as the read-only role."""
    refusal = core.query_refusal(database, sql, params)
    if refusal:
        raise ValueError(refusal)
    db_cli._load_env()
    mcp = os.environ.get("DATABASE_URL_MCP")
    if not mcp:
        raise ValueError("DATABASE_URL_MCP is not set; the review needs the read-only role")
    engine = engine_for(database, make_url(mcp))
    try:
        with engine.connect() as conn:
            conn.execute(text("SET default_transaction_read_only = on"))
            conn.execute(text("SET statement_timeout = '120s'"))
            result = conn.exec_driver_sql(sql.strip().rstrip(";"))
            header = "\t".join(result.keys())
            rows = result.fetchmany(201)
    finally:
        engine.dispose()
    lines = [header, *("\t".join("" if v is None else str(v) for v in r) for r in rows[:200])]
    if len(rows) > 200:
        lines.append("(first 200 rows)")
    return lines
