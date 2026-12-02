#!/usr/bin/env bash
# One wrapper for the three scheduled research jobs on Linux.
#
#   scripts/run_job.sh nightly
#   scripts/run_job.sh weekly
#   scripts/run_job.sh monthly
#   scripts/run_job.sh premarket   # nightly's chain at 05:30 PT (ADR 203)
#
# The Windows equivalent is scripts/run_job.ps1 -- the two must stay in
# step. Nothing machine-specific is written in: the repo root is derived
# from this script's location, the interpreter and CLI come from the repo's
# .venv, and the config-hash guard reads serving_config, not a literal.
#
# The guard refuses unless the resolved config hash matches what
# serving_config says is live (ADR 115), so an ablation arm left in
# core/config.py or a stray scripts/config.toml from a killed sweep cannot
# make the job write the wrong generation. A stray config.toml is cleared
# when no sweep is running; a real core/config.py change stops the job.
#
# Two guards run before the job (ADR 160):
#   1. flock -- a second trigger while a run is in flight exits 0 rather
#      than starting a concurrent writer. systemd fires these on both a
#      calendar slot and OnBootSec, so overlap is routine, not exceptional.
#   2. cscan resume-check -- skips (exit 0) when this period's run already
#      finished. Persistent=true re-fires a missed run and OnBootSec= a
#      crashed one; neither knows the chain has since completed.
set -uo pipefail

JOB="${1:-}"
case "$JOB" in
  nightly | weekly | monthly | premarket) ;;
  *) echo "usage: $0 <nightly|weekly|monthly|premarket>" >&2; exit 2 ;;
esac

# **`premarket` is nightly's chain, not a job of its own** (ADR 203). It
# shares nightly's log directory and lock, so the two can never run at
# once, and records under its own `scheduled_runs` key via `--slot`.
LOCKJOB="$JOB"
CMD=("$JOB")
if [ "$JOB" = premarket ]; then
  LOCKJOB=nightly
  CMD=(nightly --slot premarket)
  # Never start into the session. The poller loads its bands at 06:45, and
  # a run starting later only competes with it for serving. The unit has no
  # Persistent= or OnBootSec= for the same reason; this covers a manual
  # start or a slow boot.
  if (( 10#$(date +%H%M) >= 630 )); then
    echo "[premarket] $(date '+%Y-%m-%d %H:%M:%S') past 06:30; not starting into the session" >&2
    exit 0
  fi
fi

REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO" || exit 1

PY="$REPO/.venv/bin/python"
CSCAN="$REPO/.venv/bin/cscan"
[ -x "$PY" ] || { echo "no venv at $PY -- run 'uv sync' in $REPO" >&2; exit 3; }

# Longer than the nightly unit's RuntimeMaxSec=4h, so the wait outlasts any
# nightly that systemd lets live.
WEEKLY_NIGHTLY_WAIT_SEC=16200

LOGDIR="reports/$LOCKJOB"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/${JOB}_$(date +%Y_%m_%d).log"

# --- single-instance lock (before touching the log) ------------------
# A losing invocation must not truncate the winner's log or start a second
# writer. The message goes to stderr because the tee to the day's log is not
# set up yet.
#
# **A short wait, not non-blocking (2026-12-02).** `capitalscan-ticker-requests`
# (ADR 212) takes nightly.lock every two minutes, on `*:0/2`, and holds it
# about two seconds to find an empty queue. 05:30 is an even minute, so the
# premarket lost that race on 2026-11-30 and 2026-12-01, exited 0, and did
# not run either day. LOCK_GRACE_SEC outlasts that check and a ticker
# request that builds a ticker (`add-ticker --ship`, about 5 min), and stays
# far short of a real nightly or weekly, which still win: the loser exits 0,
# as before. Premarket has an hour to 06:30, so 15 min fits inside it.
# resume-check below runs after the lock, so a trigger that waited behind a
# finished chain still skips.
LOCK_GRACE_SEC=900
exec 9>"$LOGDIR/${LOCKJOB}.lock"
if ! flock -w "$LOCK_GRACE_SEC" 9; then
  echo "[$JOB] $(date '+%Y-%m-%d %H:%M:%S') another run held the lock for ${LOCK_GRACE_SEC}s; exiting 0" >&2
  exit 0
fi
# The 06:30 check above ran before the wait. Run it again after.
if [ "$JOB" = premarket ] && (( 10#$(date +%H%M) >= 630 )); then
  echo "[premarket] $(date '+%Y-%m-%d %H:%M:%S') past 06:30 after the lock wait; not starting into the session" >&2
  exit 0
fi

# --- weekly also holds nightly's lock (2026-11-17) --------------------
# The two took separate locks, so a nightly or premarket run beside the
# weekly's 12-hour backtest wrote `events` under it. On 2026-11-14 that
# deadlocked four times (`peak_labels` three times, one compute chunk), and
# the overlapping nightly rewrote labels under the refit. The weekly now
# takes nightly.lock too, for its whole run: it waits for a nightly already
# running (bounded by that unit's RuntimeMaxSec=4h), and while it holds the
# lock a nightly or premarket trigger exits 0 at its own flock above. The
# 19:00 slot or the next day's run picks the nightly up. A wait that runs
# out exits 1, so the unit's Restart= tries again.
if [ "$JOB" = weekly ]; then
  mkdir -p reports/nightly
  exec 8>"reports/nightly/nightly.lock"
  if ! flock -n 8; then
    echo "[weekly] $(date '+%Y-%m-%d %H:%M:%S') a nightly holds reports/nightly/nightly.lock; waiting up to 4h30m" >&2
    if ! flock -w "$WEEKLY_NIGHTLY_WAIT_SEC" 8; then
      echo "[weekly] $(date '+%Y-%m-%d %H:%M:%S') nightly still running after the wait; exiting 1 for the unit to retry" >&2
      exit 1
    fi
  fi
fi

# **Append, never truncate** (ADR 202). This line was `: > "$LOG"`, so the
# 19:00 OnCalendar slot, which resume-check skips, emptied the day's real
# 13:15 log to a 182-byte skip notice every night. Every nightly log on
# `wivie` from 2026-09-22 to 2026-09-27 held only that notice. run_job.ps1
# has always appended (`Add-Content`).
# Everything from here to both the terminal and the day's log.
exec > >(tee -a "$LOG") 2>&1

echo "=== $JOB start $(date '+%Y-%m-%d %H:%M:%S') ==="

# --- resume check ---------------------------------------------------
# exit 3 -> this period's run is already status='ok', nothing to do.
# exit 0 -> run. Any other exit is an error resolving the decision and is
# treated as "run": a failure here must never block the job.
"$CSCAN" resume-check "$JOB"
rc=$?
if [ "$rc" -eq 3 ]; then
  echo "=== $JOB skip $(date +%H:%M:%S): resume-check reports this period already done ==="
  exit 0
fi

# --- config-hash guard ------------------------------------------------
resolved="$("$PY" -c 'from capitalscan.jobs.config import config_hash, resolve_config; print(config_hash(resolve_config()))' | tr -d '[:space:]')"

# serving_config is the authority; fall back to the resolved hash when
# serving is unreachable so a sleeping Pi is a no-op, not a false refusal.
expected="$("$PY" -c 'from capitalscan.jobs import sync as s; from sqlalchemy import text; c=s.serving_engine().connect(); print(c.execute(text("SELECT config_hash FROM serving_config")).scalar_one())' 2>/dev/null | tr -d '[:space:]' || true)"
if [ -z "$expected" ]; then
  echo "could not read serving_config; skipping the config-hash guard"
  expected="$resolved"
fi

if [ "$resolved" != "$expected" ]; then
  sweeping=$(pgrep -fc 'exit_sweep' || true)
  if [ "${sweeping:-0}" -gt 0 ]; then
    echo "config.toml present and a sweep is running ($sweeping); leaving it alone"
  elif [ -f "$REPO/config.toml" ]; then
    echo "found a stray config.toml (sweep arm left behind); removing it and re-resolving"
    rm -f "$REPO/config.toml"
    resolved="$("$PY" -c 'from capitalscan.jobs.config import config_hash, resolve_config; print(config_hash(resolve_config()))' | tr -d '[:space:]')"
  fi
fi

if [ "$resolved" != "$expected" ]; then
  echo "REFUSING: config resolves to $resolved, not the serving generation $expected, and no config.toml explains it. An ablation arm is probably set in core/config.py."
  exit 1
fi
echo "config ok: $resolved"

# --- run ------------------------------------------------------------
"$CSCAN" "${CMD[@]}"
code=$?
if [ "$code" -ne 0 ]; then
  echo "=== $JOB FAILED $(date +%H:%M:%S) exit=$code ==="
  echo "    per-step output is above in $LOG; the failing step is the last one"
  echo "    to print. systemd retries per the unit's Restart=/StartLimit policy."
else
  echo "=== $JOB end $(date +%H:%M:%S) exit=$code ==="
fi
exit $code
