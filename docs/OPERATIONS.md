# OPERATIONS

Incident postmortems and infrastructure traps. `CLAUDE.md` keeps the one-line
rule for each of these; the full story, the evidence, and the diagnostic
dead-ends live here.

Every entry is dated. A figure or a hash in an entry was true when written and
may not be now. Verify against the live system before acting on one.

Index:

- [A failed calendar query reads as a market holiday (Pi poller)](#a-failed-calendar-query-reads-as-a-market-holiday-pi-poller-2026-09-01)
- [A pipeline throws away every exit code but the last](#a-pipeline-throws-away-every-exit-code-but-the-last)
- [The Pi is a separate clone, and pushing is not deploying](#the-pi-is-a-separate-clone-and-pushing-is-not-deploying)
- [Postgres: container down vs server moved](#postgres-container-down-vs-server-moved)
- [Container exited 255 unprompted](#container-exited-255-unprompted)
- [Binding the container IPv4-only makes `localhost` cost 2 seconds](#binding-the-container-ipv4-only-makes-localhost-cost-2-seconds)
- [A firewall rule scoped to Private/Domain dies when the profile flips to Public](#a-firewall-rule-scoped-to-privatedomain-dies-when-the-profile-flips-to-public)
- [`max_wal_size` left at the 1 GB default under heavy writes](#max_wal_size-left-at-the-1-gb-default-under-heavy-writes)
- [A table can go stale forever without anything reporting it](#a-table-can-go-stale-forever-without-anything-reporting-it)
- [`max_parallel_workers_per_gather` does not cover maintenance commands](#max_parallel_workers_per_gather-does-not-cover-maintenance-commands)
- [`psql` exits 0 on the shared-memory error](#psql-exits-0-on-the-shared-memory-error)
- [A catalogue sweep over `pg_attribute` must exclude dropped columns](#a-catalogue-sweep-over-pg_attribute-must-exclude-dropped-columns)
- [Sequences do not advance on an INSERT that supplies an explicit id](#sequences-do-not-advance-on-an-insert-that-supplies-an-explicit-id)
- [The fetch cache lies when you change what a key means](#the-fetch-cache-lies-when-you-change-what-a-key-means)
- [`2>&1` on a native exe is terminating under `$ErrorActionPreference = "Stop"`](#21-on-a-native-exe-is-terminating-under-erroractionpreference--stop)
- [`npm run build` invalidates a running `next start`](#npm-run-build-invalidates-a-running-next-start)
- [`cscan sync` picks its generation from the research GUC](#cscan-sync-picks-its-generation-from-the-research-guc)
- [A `psql` session on the Pi reads the wrong config generation](#a-psql-session-on-the-pi-reads-the-wrong-config-generation)
- [Every timestamp in `runs` is UTC](#every-timestamp-in-runs-is-utc)
- [`status = 'running'` is not evidence a job is running](#status--running-is-not-evidence-a-job-is-running)
- [Editing a module while a job runs gives it a split brain](#editing-a-module-while-a-job-runs-gives-it-a-split-brain)
- [`python3 -m venv` is broken on `wivie`; use its `uv`](#python3--m-venv-is-broken-on-wivie-use-its-uv-2026-09-03)
- [The fast tier passes locally and fails in CI: CI is Python 3.11](#the-fast-tier-passes-locally-and-fails-in-ci-ci-is-python-311-2026-09-03)
- [The Pi went down twice on the same chained command](#2026-09-0809--the-pi-went-down-twice-on-the-same-chained-command)
- ["low memory" that was not memory](#2026-09-09--low-memory-that-was-not-memory)
- [Writing the config pin before its rows blanked the site twice](#writing-the-config-pin-before-its-rows-blanked-the-site-twice-2026-09-10)
- [...and then `cscan sync` did the same thing by itself](#and-then-cscan-sync-did-the-same-thing-by-itself-2026-09-10)
- [An unphased backtest loses everything when it is killed](#an-unphased-backtest-loses-everything-when-it-is-killed-2026-09-10)
- [Powering the Pi down, cleanly or by pulling the plug](#powering-the-pi-down-cleanly-or-by-pulling-the-plug-2026-09-10)

---

## Postgres: container down vs server moved

**Postgres runs in Docker** as container `capitalscan-postgres`, mapped to
5432. A *separate* native PostgreSQL 18 service listens on **15432** and
rejects the `capscan` password. So `connection refused` on 5432 means the
container is down, not that the server moved -- check it before diagnosing
anything else:

```
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" ps -a
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" start capitalscan-postgres
```

`docker` is not on PATH in agent shells. Reach Postgres directly:

```
PGPASSWORD=capscan "/c/Program Files/PostgreSQL/18/bin/psql" -h localhost -U capscan -d capitalscan
```

Prefix `SET max_parallel_workers_per_gather=0;` if a **query** hits a shared-memory error:

```
could not resize shared memory segment ... No space left on device
```

## Container exited 255 unprompted

It exited 255 unprompted on 2026-08-21 at ~01:00 PT, killing a 1h55m
backtest. No OOM, no disk error in its log, nobody touched it. Crash
recovery lost nothing. Long jobs should be assumed interruptible.

This crash is also the leading suspect for [the stale-statistics
incident](#a-table-can-go-stale-forever-without-anything-reporting-it):
Postgres statistics are not crash-safe.

## Binding the container IPv4-only makes `localhost` cost 2 seconds

Caused on 2026-08-28 by rebinding the Postgres container to `0.0.0.0:5432`
so a second machine could reach it. The original bound **two** addresses:

```
127.0.0.1:5432->5432/tcp, [::1]:5432->5432/tcp
```

`0.0.0.0` is IPv4 only, so `localhost` resolves to `::1` first, waits for
that to fail, and only then falls back. Measured immediately after:

    localhost      2167 ms per connect
    127.0.0.1       120 ms
    192.168.1.31    117 ms

`DATABASE_URL_RESEARCH` uses `localhost`, and every backtest worker opens
its own connection, so **compute chunks went from 73-120s to 488-525s**, a
4-5x regression with no error and nothing in any log. It was diagnosed only
because `runs` held the before-and-after durations side by side.

Bind both families when exposing the container:

```
-p 0.0.0.0:5432:5432 -p "[::]:5432:5432"
```

The general rule: **any change to how the database is reached must be
followed by a connect-latency check**, because the symptom is uniformly
slower jobs rather than a failure.

```
for h in localhost 127.0.0.1; do ... psql -h $h -c "SELECT 1" ... done
```

Every timing taken between 2026-08-24 and 2026-08-26 was measured with this
bug live and is inflated. Distrust any duration recorded in that window.

## A firewall rule scoped to Private/Domain dies when the profile flips to Public

The symptom is a remote machine that looks broken. Exposing the research
database to the LAN on 2026-08-28 used:

```powershell
New-NetFirewallRule -DisplayName 'CapitalScan Postgres (LAN)' -Direction Inbound `
  -Protocol TCP -LocalPort 5432 -RemoteAddress 192.168.1.0/24 -Profile Private,Domain
```

The workstation is on Wi-Fi, and its profile was **Public**. The rule never
applied, so 5432 was blocked from the LAN while `localhost` kept working
perfectly -- meaning **every local job was unaffected and only the second
machine failed**, which is exactly the shape that makes you blame the second
machine. It failed three different ways over four hours:
`server closed the connection`, then a runner alive with zero output for 45
minutes, then `ConnectionTimeout: connection timeout expired`.

Fix the network category rather than widening the rule:

```powershell
Set-NetConnectionProfile -InterfaceAlias 'Wi-Fi 3' -NetworkCategory Private
```

`-Profile Any` also works and is wrong: it opens 5432 on every network the
machine ever joins, including public Wi-Fi.

**Check this first when a remote writer fails and the local one is fine:**

```powershell
Get-NetConnectionProfile | Select InterfaceAlias, NetworkCategory
```

**Three explanations were reached for before the right one** -- the laptop's
Wi-Fi, then the database's WAL settings, then the firewall. Only the third was
the cause. The first two were guesses that fit the symptom; the third was
found by checking configuration rather than by reasoning about behaviour.

## `max_wal_size` left at the 1 GB default under heavy writes

**The research database ran on the default `max_wal_size` until 2026-08-29,
and the Pi was better tuned than the workstation.** Under the exit sweep's
write load its own log read:

```
LOG:  checkpoints are occurring too frequently (9 seconds apart)
HINT: Consider increasing the configuration parameter "max_wal_size".
```

Checkpoints every 9-28 seconds, each flushing 48k-89k buffers and taking 6-27
seconds -- near-continuous. The setting was **1 GB, the stock default**, on the
store that takes the heaviest writes in the system (2M events and 6.5M path
rows per backtest arm), while `capitalscan_serving` on the Pi had been given
4 GB deliberately.

Raised to 4 GB. **`max_wal_size` is `sighup`**, so it applies without a
restart and without dropping a connection, which matters when a multi-hour
job is running:

```
psql -c "ALTER SYSTEM SET max_wal_size = '4GB'"   # its own invocation:
psql -c "SELECT pg_reload_conf()"                 # ALTER SYSTEM cannot run
                                                  # inside a transaction, and
                                                  # psql wraps multiple -c in one
```

`synchronous_commit` was left `on`. The Pi can afford `off` because serving is
a derived copy; research is the source of truth and losing the last few
transactions to a crash is a different trade.

**The diagnostic lesson is the bigger one.** A second machine writing over the
network failed with `OperationalError: server closed the connection`, and the
first explanation reached for was its Wi-Fi. The server's own log said
otherwise. A client-side network symptom is not evidence of a client-side
cause: the local writer rides out a stalled checkpoint that a remote one
cannot. **Read `docker logs capitalscan-postgres` before blaming the link.**

## A table can go stale forever without anything reporting it

Found 2026-08-25: `indicators` held **4,011,351 rows while the planner believed
80,043** -- a 50x underestimate on every plan touching it. The symptom was a
job that had "worked forever" suddenly crawling: 20 tickers of full history
took **36 seconds on 2026-08-21** and 3 tickers took **8.8 minutes on
2026-08-25**, with no change to the code path. `git log` on `compute.py`
showed nothing touching `run_indicators`, which is what sent the
investigation to the database.

    relname      n_live_tup   actual      last_autoanalyze
    indicators       80,043   4,011,351   never
    bars          8,152,486   8,154,808   2026-08-26
    events       16,175,934   16,269,169  2026-08-25

**Autovacuum was on, with no table-level override.** One table was simply
never serviced. The likely cause, assembled from three facts rather than
observed: Postgres statistics are **not crash-safe**, the container exited
255 unprompted on 2026-08-21, and autoanalyze fires at
`50 + 0.1 * n_live_tup` -- about 8,054 at the stale estimate. The only
successful indicator writes since that crash were two nightly runs of 3,561
and 4,497 rows, **8,058 total**, sitting on the threshold.

**The trap is that the trigger scales with the number that is wrong.** A
table growing in large batches, whose counters were reset, can sit under its
own threshold indefinitely.

Fixed by making the trigger absolute on the two tables that grow in bulk:

```sql
ALTER TABLE indicators SET (
  autovacuum_analyze_scale_factor = 0.0,
  autovacuum_analyze_threshold    = 50000,
  autovacuum_vacuum_scale_factor  = 0.0,
  autovacuum_vacuum_threshold     = 50000
);
```

**Run `VACUUM (PARALLEL 0, ANALYZE)` after any bulk write**, and check
`n_live_tup` against a real `count(*)` when a job is inexplicably slow.
Six seconds of maintenance was the whole fix here, after roughly four hours
lost to diagnosing it as a hang, a deadlock, a wrong interpreter and a
`ProcessPoolExecutor` bug -- none of which it was.

## `max_parallel_workers_per_gather` does not cover maintenance commands

It governs query-time gather nodes only. `VACUUM` parallelises index cleanup
under `max_parallel_maintenance_workers` and ignores it entirely, so a large
vacuum fails with the same shared-memory message and setting
`max_parallel_workers_per_gather=0` does nothing. Use the command's own
option:

```
VACUUM (PARALLEL 0, ANALYZE) tablename;
```

`REINDEX` and `CREATE INDEX` take `max_parallel_maintenance_workers` too.

## `psql` exits 0 on the shared-memory error

It goes to stderr, so a piped or filtered invocation swallows it and the
command looks like it worked. On 2026-08-17 two `VACUUM` runs on `path`
failed this way and were only caught because `pg_stat_user_tables.last_vacuum`
was still NULL with 57.3M dead tuples. Verify maintenance with the catalog,
never with the exit code:

```sql
SELECT relname, n_dead_tup, last_vacuum, last_analyze
FROM pg_stat_user_tables WHERE relname = 'path';
```

## A catalogue sweep over `pg_attribute` must exclude dropped columns

`DROP COLUMN` does not delete the row -- it renames the column to a
`........pg.dropped.N........` placeholder and sets `attisdropped`, so the
physical tuple layout is preserved. Worse, `pg_get_serial_sequence` **raises**
on a name that is not a real column instead of returning NULL, so a
`WHERE ... IS NOT NULL` filter meant to skip it never runs and the whole
statement aborts:

```
ERROR: column "........pg.dropped.45........" of relation "cell_stats" does not exist
```

Always `JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT
a.attisdropped`. Hit 2026-08-28 in both the sync sequence reset and the
poller's preflight audit -- serving has no dropped columns and passed,
research's `cell_stats` has one and did not. **Eleven unit tests were green
at the time.** The bug was only reachable by executing the SQL against a
real database, which is the general lesson: a query pinned by tests that
never run it is untested.

## Sequences do not advance on an INSERT that supplies an explicit id

So a store that is only ever *copied into* has sequences frozen wherever they
started, and the defect is silent until something *inserts*. Serving held
1,829 `signal_reports` with its sequence at 21. Audit any store you are
about to write to:

```sql
SELECT last_value, (SELECT max(id) FROM signal_reports) FROM signal_reports_id_seq;
```

`cscan poll --serving` now refuses to start when any sequence is behind its
table's max id. See ADR 158's consequence section.

## The fetch cache lies when you change what a key means

`jobs/fetch/yahoo.py` caches every network result to
`data/cache/{source}/{key}.parquet`, keyed on the fetcher's arguments --
`_batch_key` is `tickers_start_end`, `_window_key` is `ticker_start_end`.

That key is a **promise**: for these inputs, this is the answer. It holds
only while the function means the same thing.

**Change what a fetcher returns for unchanged arguments and you must bump
the cache source.** Not the key function -- the `source=` string, which is
the directory name:

```python
@cached(source="yahoo_daily_v2", key_fn=_batch_key)
```

**What this cost, 2026-08-17.** `yf.download`'s `end` is exclusive, so
`cscan nightly` -- scheduled 16:30 local, after the close -- never ingested
the session it had just run after. The fix added a day inside
`_download_daily`. It merged, CI passed, and **the next nightly still
produced stale data**, because every cached entry answered the post-fix
request with the pre-fix result. The fix was correct and simply never ran.

Three properties make this worse than an ordinary stale cache:

- **It survives a merge.** The cache short-circuits the function containing
  the fix.
- **There is no error.** A hit is indistinguishable from a fetch in every
  observable way except duration. `run_market` returned 5 rows and a `runs`
  status of `ok`; the only tell was that it finished in **46 ms**, too fast
  to have touched the network.
- **It fails toward the old behaviour.** A miss would have been loud and
  self-correcting. A hit silently preserves exactly the bug being fixed.

It hid completely because the one path that bypassed the cache was the one
path that worked: a manual recovery script had used `end = today + 1`, a
different key, so daily bars looked correct throughout.

**Rule.** A cache key must capture everything that determines the output,
including the version of the code producing it. These key on arguments
alone, which assumes the semantics are frozen. They are not, so the version
lives in the `source` string and moving it is a manual step in any change
to what a fetcher returns.

**Checking a suspicious result.** Compare the job's duration against a
plausible network cost -- `RATE_LIMIT_PER_SEC = 0.5`, so ~600 tickers cannot
complete in under a minute. A sub-second ingest is a cache read.
`data/cache/yahoo_daily/` and `yahoo_hourly/` hold the pre-`_v2` entries and
are unread; delete them freely.

## `2>&1` on a native exe is terminating under `$ErrorActionPreference = "Stop"`

And it killed the first scheduled nightly. PowerShell 5.1 wraps every stderr
line from a native command in a `NativeCommandError` record. With the
preference at `Stop`, the **first** stderr line becomes a terminating
`RemoteException` -- the exit code is irrelevant, and ordinary progress
output is enough to do it.

On 2026-08-28 at 13:15 `run_nightly.ps1` ran

```powershell
$ErrorActionPreference = "Stop"
& .\.venv\Scripts\cscan.exe nightly 2>&1 | Tee-Object -FilePath $log -Append
```

and died before writing a single line of `cscan` output. The evidence was
misleading in three directions at once: the log held only the wrapper's own
two header lines, so it looked like `cscan` never started; a `bars_daily`
row sat at `status='running'` with no process behind it, so it looked like a
hang; and the row's age (18 minutes) invited the conclusion that the step
was merely slow. It had been dead the whole time.

Scope the preference to the call rather than the file, so genuine cmdlet
errors still stop the script:

```powershell
$prev = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
& .\.venv\Scripts\cscan.exe nightly 2>&1 | Write-Log
$code = $LASTEXITCODE     # capture immediately; any native call clobbers it
$ErrorActionPreference = $prev
```

**Two related traps in the same file.** `$ErrorActionPreference = "Stop"`
does **not** make a native exe's non-zero exit fail the script, so a wrapper
must `exit $LASTEXITCODE` explicitly or Task Scheduler records success for a
failed job. And `Tee-Object` has no `-Encoding` in 5.1 -- it writes UTF-16LE,
which `tail` and `grep` read as gibberish. Use `Add-Content -Encoding utf8`.

## `npm run build` invalidates a running `next start`

The server holds its chunk hashes in memory; a build rewrites `.next/` with
new ones, so every asset 404s and the page renders as unstyled text. It looks
exactly like broken CSS and is not. **Restart the server after any build**,
and never run `next dev` against the same `.next/` a production server is
serving from. Hit twice, 2026-08-19 and 2026-08-20, both times diagnosed
from the browser console:

```
ChunkLoadError: Loading chunk 974 failed
400 Bad Request  /_next/static/chunks/app/page-<hash>.js
```

Check it in one command -- if the server started before the build, that is
the cause:

```
ls -l --time-style=+%H:%M web/.next/BUILD_ID
Get-CimInstance Win32_Process -Filter "ProcessId=<pid of :3100>" | Select CreationDate
```

## `cscan sync` picks its generation from the research GUC

Not from `core/config.py` and not from `serving_config`. `run_sync` opens
with:

```python
config_hash = conn.execute(
    text("SELECT current_setting('capitalscan.default_config_hash', true)")
).scalar_one()
```

on the **source** connection. So after a deliberate config change the order
that works is:

```
1. edit core/config.py
2. ALTER DATABASE capitalscan SET capitalscan.default_config_hash = '<new>'
3. cscan db sync-config      # writes serving_config
4. cscan sync                # now copies the right generation
```

Skipping step 2 cost 42.5 minutes on 2026-08-29: the sync ran, reported
`synced 7,499,059 rows`, exited 0, and copied **zero rows of the new
generation** -- it faithfully re-copied the old one. Nothing in the output
says which hash it used, and `rows_written` looks identical either way.

**`capscan` IS superuser on research**, unlike on the Pi, so `ALTER DATABASE`
works here without `sudo -u postgres`. That asymmetry is easy to forget after
reading the Pi note below.

**Check all three before trusting a sync:**

```sql
-- research
SELECT current_setting('capitalscan.default_config_hash', true);
-- serving, on the Pi
SELECT config_hash FROM serving_config;
```
```
uv run python -c "from capitalscan.jobs.config import config_hash, resolve_config; print(config_hash(resolve_config()))"
```

## A `psql` session on the Pi reads the wrong config generation

`run_sync` ends by pinning `capitalscan.default_config_hash` on the serving
database and **cannot**: custom `capitalscan.*` parameters need superuser,
and `capscan` is not one. The failure is logged and explicitly called
harmless, because `web/lib/db.ts` sets the hash on every connection from
`serving_config` (ADR 115) -- so the *site* is always right.

What it is not harmless for is **you**, verifying by hand:

    psql on the Pi   current_setting(...)  ->  f66729c7eda212a4   (stale)
    serving_config                         ->  a38d3ca6b58295e8   (live *then*)

**Both hashes above are historical.** They are the 2026-08-26 incident's
values, kept because the *shape* is the lesson. The live generation moved
to `0523841076f47293` on 2026-08-29 (ADR 161). Read this section for the
mechanism, never for a hash to compare against -- get that from
`serving_config`.

Every serving view filters on that GUC, so a manual query silently reads a
generation the site does not serve. Hit 2026-08-26: `SELECT count(*) FROM
v_screen_live WHERE signal_date='2026-08-26'` returned **0** while the page
rendered 138 rows for that date. The instrument was wrong, not the system.

**Fixable, as of 2026-08-27.** `capscan` cannot set a custom parameter,
but `postgres` can, and SSH to the Pi gives you that:

```bash
ssh darischen@192.168.1.30 "sudo -u postgres psql -c \"ALTER DATABASE capitalscan_serving SET capitalscan.default_config_hash = '<hash>'\""
```

**Re-run it after every rebuild**, because `run_sync`'s own pin still fails
-- it connects as `capscan`. Verify the two agree before trusting any
manual query:

```sql
SELECT current_setting('capitalscan.default_config_hash', true),
       (SELECT config_hash FROM serving_config);
```

If they disagree, or you would rather not touch the database default, set
it per session instead:

```sql
SET capitalscan.default_config_hash = '<hash from serving_config>';
```

## Every timestamp in `runs` is UTC

And nothing in the output says so. The research database is
`TimeZone = Etc/UTC`, so `psql` prints `+00` and a row reads `13:00:11`. In
PDT that is **06:00**, seven hours earlier than it looks. Misread once on
2026-08-27: a sync scheduled for 1pm PT was found "already running at 13:00"
and reported as in flight. It had started at 6am and been dead for three
hours.

Convert before quoting a `runs` time, and get the offset from the database
rather than assuming seven -- PST is eight:

```sql
SELECT started_at AT TIME ZONE 'America/Los_Angeles' AS started_pt,
       now() - started_at AS age
FROM runs ORDER BY started_at DESC LIMIT 5;
```

## `status = 'running'` is not evidence a job is running

It means a row was opened and never closed, which is also what a power loss,
a kill and a crash leave behind. A job that dies mid-run cannot write
`finished_at`, so the corpse is indistinguishable from live work by that
column alone. Check for a process and a backend before believing it:

```
SELECT count(*) FROM pg_stat_activity
 WHERE datname='capitalscan' AND pid<>pg_backend_pid() AND state<>'idle';
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like '*cscan.exe*' }
```

Zero live backends and no `cscan` process means the row is stale. Mark it
`failed` rather than leaving it, because the next reader hits the same trap.

## Editing a module while a job runs gives it a split brain

Found 2026-08-26: `cscan nightly` imported `db_io` at startup, then imported
`sync` **lazily** when the sync step began -- picking up a `sync.py` edited
in between, which called a `db_io.copy_upsert` that the already-cached
`db_io` module did not have. It failed instantly with `module
'capitalscan.jobs.db_io' has no attribute 'copy_upsert'`.

Nothing was corrupted, and the failure was loud. But the rule is wider than
"no concurrent writers": **a long-running job holds whichever modules it has
already imported and picks up the rest from disk as it reaches them.** Edit
freely during a job whose remaining steps you are not touching; do not edit
a module the job has not reached yet.

## `Persistent=true` catches a missed run, not a crashed one

A systemd timer with `Persistent=true` re-fires a run that was **missed**
while the timer was inactive (machine off, laptop asleep). It does **not**
re-fire one that started and then died: the timer writes its elapse stamp
when it fires, so a power loss at 13:40 and a reboot at 13:50 leave the
stamp saying "already fired today" and the next elapse is tomorrow.

This is why `capitalscan-nightly.timer`, `capitalscan-weekly.timer` and
`capitalscan-poller.timer` also carry `OnBootSec=` (ADR 160). On every
boot the service re-fires, and `run_job.sh` calls `cscan resume-check`
(the poller wrapper does its own trading-day + close-time checks) to
decide whether the period's chain still needs to run. Without the boot
trigger a crash between a timer's fire and its work completing costs the
whole period silently.

Verify after a reboot: `systemctl list-timers 'capitalscan-*'` shows the
next elapse, and `journalctl -u capitalscan-nightly --since "$(uptime -s)"`
shows whether the boot fire ran or `skip`ped.

### Skipping one boot's catch-up (2026-12-02)

A planned reboot at 01:22 PT (kernel 6.12.107 to 6.12.118, all three
CapitalScan peers and Regicide cleared first) queued nightly for 01:25:56
and weekly for 02:33. `cscan resume-check` would have skipped weekly
(`completed 2026-11-28 01:53 this period`) but **run nightly** (`last ok
run (2026-12-01 13:15) was a previous period`): a full chain three hours
before the 05:30 premarket runs the same one, on top of another session's
rebuild. Check before a planned reboot with `cscan resume-check nightly`
and `cscan resume-check weekly`; exit 3 means it would skip.

Two systemd behaviours make this harder than stopping the timer:

- **A timer started after its `OnBootSec` point fires immediately.**
  `systemctl stop` then `start` later does not dodge the boot fire; it
  delivers it the moment the timer starts.
- **An empty `OnBootSec=` in a drop-in clears every trigger**, the
  `OnCalendar` lines included, and `start` then fails with "bad unit file
  setting". The drop-in must restate the calendar.

What worked: stop both timers inside the three-minute window, then a
**runtime** drop-in, which lives under `/run` and is gone at the next boot,
so ADR 160 still covers a real power loss:

```
# /run/systemd/system/capitalscan-nightly.timer.d/no-boot-catchup.conf
[Timer]
OnBootSec=
OnCalendar=Sun,Mon,Tue,Wed,Thu,Fri *-*-* 13:15:00
OnCalendar=Sun,Mon,Tue,Wed,Thu,Fri *-*-* 19:00:00

# /run/systemd/system/capitalscan-weekly.timer.d/no-boot-catchup.conf
[Timer]
OnBootSec=
OnCalendar=Sat *-*-* 00:00:00
```

then `systemctl daemon-reload` and `systemctl start` both timers. Copy the
`OnCalendar` lines from the unit files at the time, not from here. The
Pi's poller timer needs none of this: its wrapper exits cleanly outside a
session.

## resume-check compares wall-clock digits, and here is why the tzinfo lies

`scheduled_runs.record` writes `actual_start = datetime.now()` — a naive
Pacific timestamp on a Pacific-clocked machine — into a `timestamptz`
column. It reads back tz-aware, with the Pacific digits intact but a
tzinfo set by the **reading** session: `Etc/UTC` on the old Docker
Postgres, Pacific on wivie's native cluster. So the same row's
`actual_start` prints as `13:15+00` on one machine and `13:15-07` on
another, for a run that happened at 13:15 Pacific both times.

`resume_decision` (ADR 160) strips tzinfo from both `actual_start` and
`now` and compares Pacific wall clocks, which both values are by
construction. Trusting the tzinfo shifted a Sunday-02:00 weekly run to the
previous Saturday evening under a UTC session, reading as "previous
period" and re-running a completed weekly on every boot. If you ever make
`record` write a correct instant, revisit this — the strip becomes wrong
the moment the digits stop being Pacific.

---

## A failed calendar query reads as a market holiday (Pi poller, 2026-09-01)

**Found by a test, not by an outage**, which is the only reason it is
written up in the past tense. `scripts/pi/wait_and_poll.sh` decided whether
to poll with one pipeline:

```bash
if ! sudo -n -u postgres psql -d capitalscan_serving -X -tA \
     -c "SELECT 1 FROM trading_days WHERE d = '$TODAY'" | grep -q 1; then
  say SKIP "$TODAY is not a trading day. Nothing to poll; exiting cleanly."
  exit 0
fi
```

**A `psql` that fails prints nothing to stdout.** `grep -q 1` then finds
nothing, the `!` inverts it, and the script announces *"not a trading
day"* and exits **0**. A database that is down, still starting, or
refusing the role is indistinguishable from a closed market — and the exit
code tells systemd the unit succeeded.

Reproduced in a throwaway container by denying the role login:

```
psql: error: ... FATAL:  role "postgres" is not permitted to log in
[SKIP] 09:42:30 - 2026-09-02 is not a trading day. Nothing to poll; exiting cleanly.
EXIT=0
```

**Why this was going to bite.** `capitalscan-poller.timer` fires at
**00:00**, and Postgres on the Pi is on the same SD card and the same boot
as everything else. A session lost to a slow database start would leave
`journalctl -u capitalscan-poller` reading `[SKIP] ... exiting cleanly` and
`systemctl status` reading success. Nothing anywhere would say the market
had been open and unpolled. ADR 084's `coverage_pct` would not catch it
either, because no `poller_sessions` row is opened at all.

**The Windows script never had this.** `wait_and_poll.ps1` checks
`$LASTEXITCODE` and emits `[ERROR] ... Not polling` with exit 1, separately
from `[SKIP]`. The two wrappers are meant to be interchangeable and this
was a silent divergence between them — worth remembering when reading
"the `.sh` mirrors the `.ps1`" anywhere.

**The fix** splits the two answers. A non-zero `psql` exit is `[ERROR]` and
exit 1; only a successful query returning no row is `[SKIP]` and exit 0.

```bash
CAL=$(sudo -n -u postgres psql ... 2>&1)
if [ $? -ne 0 ]; then say ERROR "cannot reach the serving database ..."; exit 1; fi
if ! printf '%s' "$CAL" | grep -q '^1$'; then say SKIP "..."; exit 0; fi
```

**The general shape, which is the part worth carrying.** *A guard that
cannot distinguish "no" from "I could not tell" is not a guard.* Piping a
query straight into `grep` throws away the exit code, and the failure
direction is whichever answer the empty string happens to mean. The same
pattern is worth looking for anywhere a shell script tests a database for a
condition.

**Deployment is a separate step and was not done here.** The Pi runs its
own clone; the commit landing on `main` changes nothing until
`git pull` runs there. → see the note below.

---

## A pipeline throws away every exit code but the last

Recorded 2026-09-01, after hitting it twice in one afternoon in two
different languages.

**The Pi poller** decided whether to trade on
`psql ... | grep -q 1`. A `psql` that failed printed nothing, the grep
found nothing, and the script called a dead database a market holiday and
exited 0. Full writeup above.

**Then the wivie restore did the same thing to me while I was writing that
entry up.** The command was

```bash
set -e
sudo -u postgres dropdb --if-exists capitalscan
sudo -u postgres createdb -O capscan capitalscan
sudo -u postgres pg_restore -d capitalscan -j 4 ... ~/dump | tail -15
```

`pg_restore` failed -- it runs as the `postgres` system user and cannot
traverse `/home/daris` -- but `$?` is `tail`'s, so `set -e` saw success and
the script reported exit 0 to its caller. The database had already been
dropped by then. Nothing was lost, because the target held zero rows and
the dump was intact, but the *ordering* was wrong: the destructive step ran
before the step that could fail.

**Three rules, in order of how much they buy:**

1. **`set -o pipefail`** whenever a pipeline's exit code matters. `set -e`
   alone does not cover it and reads as though it does.
2. **`${PIPESTATUS[0]}`** to read the real status when you must pipe. It is
   what surfaced both of these; without the explicit echo the restore
   looked clean.
3. **Prove the fallible step can start before running the destructive
   one.** `sudo -u postgres test -r <dump>` would have caught this with the
   database still intact.

**The general shape.** A guard, a check, or a job that pipes its work into
a formatter has silently delegated its verdict to the formatter. Look for
this anywhere a script tests something and then pretty-prints it.

---

## The Pi is a separate clone, and pushing is not deploying

Recorded 2026-09-01 after fixing the poller bug above and being unable to
deploy it.

`scripts/pi/wait_and_poll.sh` runs from `~/CapitalScan` **on the Pi**. A
commit on `main` reaches it only when someone runs:

```
ssh darischen@192.168.1.30 'cd ~/CapitalScan && git pull --ff-only origin main'
```

**The account names differ per machine, and guessing wastes a deploy.**

    workstation   daris
    wivie         daris        192.168.1.12
    the Pi        darischen    192.168.1.30

`daris@192.168.1.30` returns `Permission denied (publickey,password)`,
which reads exactly like a missing key and is not one -- the key is fine
and the user does not exist. That cost a deploy on 2026-09-01: the fix
above was committed, tested and reported as undeployable, when the only
problem was the username. `~/.ssh/config` has no `Host` entries, so
nothing on the workstation records the difference except this table.

**The gap is real regardless of the cause.** On 2026-08-31 a `git pull` on
the Pi brought **51 commits**, and until it ran the Pi was resolving a
stale `config_hash`. On 2026-09-01 it was **21 commits** behind by evening
-- every fix of that day, including the calendar guard its 00:00 timer
depends on.

**So a poller fix is not finished at the push.** Check what the Pi actually
has:

```
ssh darischen@192.168.1.30 'cd ~/CapitalScan && git log --oneline -1'
```

The same applies to `wivie` and to any `scripts/pi/` or `scripts/systemd/`
change. Three machines, three clones, and only the workstation's is the one
you are editing.

## `python3 -m venv` is broken on `wivie`; use its `uv` (2026-09-03)

**Symptom.** `python3 -m venv /tmp/somevenv` on `wivie` exits **0** and
creates a directory containing `bin/python`, `bin/python3` and
`bin/python3.13` — and **no `pip`**. Every later install goes to a
`./venv/bin/pip: No such file or directory`, and the first thing that
actually runs dies on `ModuleNotFoundError: No module named 'numpy'`.

**Cause.** Debian ships `python3-venv` separately and it is not installed:

```
python3 -c "import ensurepip"
ModuleNotFoundError: No module named 'ensurepip'
```

`venv` still creates the tree; only the bootstrap step is missing. Nothing
in the exit code says so.

**Fix.** `uv` is already on the box but not on the default non-login PATH:

```
export PATH=$HOME/.local/bin:$PATH
uv venv --python 3.13 /tmp/somevenv
VIRTUAL_ENV=/tmp/somevenv uv pip install <packages>
```

`sudo apt install python3-venv` would also work and was not done — the box
already has the tool this project uses everywhere else, and adding a second
one invites the two to disagree about which interpreter a venv points at.

**The part worth remembering is how it was missed.** The install script
ended each step with `| tail -3`, which discards the failing command's exit
status: the pipeline reports `tail`'s success, `set -e` never fires, and the
script printed `INSTALL_DONE` and exited 0 having installed nothing. That is
the same trap as "a pipeline throws away every exit code but the last" above
and the same one that ran a destructive `pg_restore` drop before its
fallible restore. **A remote install script must end each step with `||
exit 1` or set `pipefail`, and must finish with an import check that
actually imports what the next script needs.**

## The fast tier passes locally and fails in CI: CI is Python 3.11 (2026-09-03)

**`.github/workflows/ci.yml` pins `python-version: "3.11"`.** The
workstation runs 3.14.3 and `wivie` runs 3.13.5, so **no machine anyone
develops on runs the interpreter CI runs.** `uv sync` then resolves a
different dependency set for 3.11, and the one that bites is numpy: its
type stubs differ enough that mypy's `no-any-return` fires on 3.11 and not
on 3.14.

The concrete case:

```python
def predict_pmf(self, frame: pd.DataFrame) -> np.ndarray:
    return np.mean([...], axis=0)  # Any on 3.11, ndarray on 3.14
```

Clean under `uv run mypy` on the workstation, `error: Returning Any from
function declared to return "ndarray[...]"` in CI. Clearing `.mypy_cache`
and running `--no-incremental` did **not** reproduce it, which is the
misleading part: the natural next step after "passes locally, fails in CI"
is to suspect the cache, and that suspicion is wrong here.

**Reproduce it directly rather than guessing.** A throwaway 3.11
environment costs about a minute and gives the exact error:

```
uv venv --python 3.11 /tmp/py311
VIRTUAL_ENV=/tmp/py311 uv pip install -e ".[dev]"
/tmp/py311/bin/python -m mypy
/tmp/py311/bin/python -m pytest capitalscan/tests/unit capitalscan/tests/property \
  -p no:randomly --hypothesis-profile=ci_fast
```

**This is the "verify with a different instrument" rule applied to the
interpreter.** The local mypy and CI's mypy are different instruments, and
a green local run is not evidence about the red one. Anything typed against
numpy or pandas return values is where the two disagree; annotate with an
explicit `np.asarray(..., dtype=float)` rather than relying on inference.

**One aside that cost a second CI round.** `ruff format` formats fenced
`python` blocks **inside Markdown**, so a doc file can fail the format gate
while every `.py` in the repo is clean. The `1 file would be reformatted`
line names it only if you pass `--diff`.

**Done, same day, as ADR 171.** CI moved to 3.13, `requires-python` moved
to `>=3.13` with it (a floor nothing tests is not a floor), and the
workstation's project venv was rebuilt on 3.13 so `uv run` matches CI
exactly. All four environments now run 3.13; the spawn-vs-fork difference
that ADR 164 valued is a *platform* difference and is untouched.

**Rebuilding the venv on Windows hits the lock this file already warns
about, from an unexpected holder.** VS Code's Python extension runs its
language server *from the project venv* and respawns it within seconds of
being killed, so `uv venv --clear` fails with `Access is denied (os error
5)` on `.venv\Scripts` even after you kill the process you can see. Killing
once and immediately deleting in the same command wins the race:

```
for i in 1 2 3; do
  powershell -NoProfile -Command "Get-Process | Where-Object { \$_.Path -like '*CapitalScan\.venv*' } | Stop-Process -Force -ErrorAction SilentlyContinue"
  rm -rf .venv && break
done
uv venv --python 3.13 && uv sync --extra dev
```

**Do not write `.python-version` before the venv can actually be
rebuilt.** `uv run` reads it immediately and then refuses to run at all
until the venv matches, which turns a cosmetic mismatch into a broken
toolchain.

## 2026-09-08/09 — the Pi went down twice on the same chained command

**Symptom.** `systemctl is-active capitalscan-web` reports `activating`
indefinitely, restart counter climbing. The journal:

```
[Error: Could not find a production build in the '.next' directory.
 Try building your app with 'next build' before starting the production
 server.]
capitalscan-web.service: Main process exited, code=exited, status=1/FAILURE
```

**Cause.** A single SSH command chaining build and restart:

```
cd ~/CapitalScan/web && npx next build && sudo systemctl restart capitalscan-web
```

The restart runs against a `.next/` the build has not finished writing.
`BUILD_ID` is among the last files produced, so the server finds a
directory that exists, is populated, and is unusable. systemd's
`Restart=` then loops on it.

**Why the message misleads.** It reads as "you forgot to build". The build
did run, and `ls .next/` shows `cache`, `server`, `types` — everything but
`BUILD_ID`. Checking that one file is what tells a half-written build from
an absent one.

**Recovery**, the same as any broken build (see the 2026-09-08 value-import
entry above): `rm -rf .next`, rebuild, restart. Deleting is not optional —
a partial `.next/` is not repaired by building over it.

**Fix.** Do not chain them. Build, wait for exit, confirm
`.next/BUILD_ID`, then restart. The build takes minutes on the Pi and a
backgrounded SSH makes it easy to think it finished when it has not.

## 2026-09-09 — "low memory" that was not memory

**Symptom.** Three backtest phases killed in a row by the Windows
low-memory reaper: the full run at 8 workers after 30 minutes, then the
harness at 4 workers, then the harness at **1** worker. Lowering the worker
count is the obvious response and it did nothing, which was the clue.

**What the numbers actually said**, taken mid-run:

```
physical total     31.9 GB
free physical       1.0 GB
commit limit      114.3 GB
commit free         0.7 GB      <- exhausted
sum of ALL working sets  2.9 GB  <- almost nothing resident

python PID 30444   commit 70.69 GB   resident 1.77 GB
python PID 20956   commit 23.30 GB   resident 0.13 GB
```

**Commit charge, not RAM.** Windows reports commit exhaustion as "running
low on memory", and the two readings point at opposite causes. Free
physical memory looked plausible the whole time. Killing the two processes
returned 39.7 GB of commit instantly.

**Read `FreeVirtualMemory` alongside `FreePhysicalMemory` before concluding
anything about memory on this box.** `Get-Process | Sort PrivateMemorySize64`
names the culprit in one line; `WorkingSet64` hides it completely, because
a 70 GB reservation with 1.8 GB touched sorts near the bottom.

**Cause.** `_load_events_for_config` reads `SELECT * FROM events` for the
config into one DataFrame. That is 10.8M rows now, roughly double what it
was when the harness was written. → `BACKLOG.md`

**Two things this cost before the reading was taken.** Two `wsl --shutdown`
cycles capping WSL2 memory, on a theory that fit the "low memory" message
and not the data: `vmmemWSL` really had grown 7.2 → 13.3 GB and really was
uncapped, so the evidence was consistent with a wrong cause. The
`.wslconfig` is worth keeping on its own merits; it was not the fix.

**Also learned, and not previously documented:** after `wsl --shutdown` the
Docker engine takes ~20 s to come back and `capitalscan-postgres` needs an
explicit `docker start`. `CLAUDE.md` documents this for reboots only. The
first `docker start` after the shutdown fails with `500 Internal Server
Error ... check if the server supports the requested API version`, which
reads like a version mismatch and is just the engine not being up yet.

---

## Writing the config pin before its rows blanked the site twice (2026-09-10)

**Two outages, one property, two different commands.** 04:15 for four
minutes and 15:57 for twenty-six. Every command in both sequences reported
success and the page returned HTTP 200 throughout.

The property, stated once: **serving's `serving_config.config_hash` is the
cutover.** ADR 115 has `web/lib/db.ts` set the hash per connection from
that row, and every serving view filters on it, so the moment the row
names a generation the whole site answers from that generation -- rows or
no rows. Anything that writes it before the data lands is an outage.

Two commands write it, and the second one was found only by causing the
outage a second time:

| write | when it fires |
|---|---|
| `cscan db sync-config` | explicitly, whenever it is run |
| `cscan sync` | implicitly -- `serving_config` was table 5 of 15 |

The first is below. The second is the section after it.

### What happened

Mid-way through a deliberate `config_hash` change (ADR 194, enabling
`bull_close_below_lower`), the plan was to pin the new hash on *research*
only, rebuild, and flip serving afterwards -- so the site would keep
serving the old generation until the new one existed.

`cscan db sync-config` was run as step 3 on the belief it touched research
alone. It writes **both**. Serving's `serving_config` moved to
`f183b0f5209a4677`, a generation with zero rows, and `v_screen_live`
filters on `current_setting('capitalscan.default_config_hash')`. The view
returned nothing, the page rendered nothing, and no error appeared anywhere.

### Why the wrong belief survived a check

The function opens with `db_io.get_engine()`, which is
`DATABASE_URL_RESEARCH`. Reading the first ~35 lines and stopping there
gives exactly the wrong answer, because the serving write is further down.

**The command said so and it was read past.** Its own last line was:

    serving: serving_config set to f183b0f5209a4677

That is the whole failure: the *design* was inspected, the *behaviour* was
printed, and the printed behaviour lost. A backlog entry warning about this
exact sequence had been written twenty minutes earlier.

### Recovery, which takes two steps and not one

```sql
UPDATE serving_config SET config_hash = '<previous hash>';
```

**is not enough on its own.** ADR 115 has `web/lib/db.ts` set the hash
*per connection* from `serving_config`, so pooled connections keep serving
the new value. The page stayed empty after the row was corrected.

    sudo systemctl restart capitalscan-web

drops the pool and the rows come back. Verify by counting rendered rows,
not by the HTTP status -- the blank page returns 200:

    curl -s http://localhost:3000/ | grep -o 'class="ticker"' | wc -l

### The rule

**`cscan db sync-config` is a serving-visible write. Run it AFTER the data
is synced, never before.**

---

## ...and then `cscan sync` did the same thing by itself (2026-09-10)

**Twenty-six minutes, 15:57 to 16:23, and the fix for the 04:15 outage was
already in place.** That is the part worth keeping.

### What happened

The runbook written four hours earlier said "sync, THEN `db sync-config`",
on the reasoning that `sync` ships data and `db sync-config` flips the
pin. `cscan sync` flips the pin too: `serving_config` was the **fifth**
entry in `_tables()`, ahead of `bars`, `indicators`, `runs` and `events`
at ninth.

So the sync wrote the new hash within its first minute and spent the next
several hours copying the rows that hash needed. Found at 16:23 by reading
serving directly:

    serving_config        f183b0f5209a4677     (new generation)
    events                5,413,295 rows, ALL 0523841076f47293

### Recovery

Identical to the 04:15 one, and it is two steps, not one:

```sql
UPDATE serving_config SET config_hash = '0523841076f47293';
```
```
sudo systemctl restart capitalscan-web
```

`http:200 tickers:32`. The row alone does nothing until the pool drops.

### Why the first fix did not cover it

**The mitigation was attached to the command, not to the property.** The
04:15 writeup says "run `db sync-config` after the data" -- true, and it
names one of the two writers. Nobody asked what *else* writes that row,
so the ordering constraint got recorded as a fact about one command
instead of as a fact about `serving_config`.

The generalisation is cheap to state and was not stated: *if a value is
the cutover, find every writer of it before trusting an ordering.*

### The structural fix

`serving_config` is now the **last** table in `_tables()`, so the pin is
the final write of a sync and the old generation serves until the new one
is completely present. `run_sync` never deletes another generation's
rows, which is what makes the old rows still there to serve. (Its prune
pass, since 2026-11-18, deletes only within the hash being synced, and
runs before the pin.)

Two tests pin it, in `test_sync.py`:

- `test_the_pin_is_written_last_of_all` -- asserts *last*, not "after
  events", so a table appended below cannot silently reopen the window;
- `test_the_pin_follows_every_table_the_site_reads_through_it` -- names
  `universe`, `bars`, `indicators`, `runs`, `events`, `cell_stats` in the
  failure message, so whoever reorders the tuple learns why.

A comment could not have caught this: no code *reads* `serving_config`
during a sync, so no reorder produces an error anywhere.

### The order, corrected

The correct order across a `config_hash` change:

```
 1. edit core/config.py
 2. ALTER DATABASE ... SET capitalscan.default_config_hash   research only
 3. cscan universe --quarter <q>   ALL 66 QUARTERS           research only
 4. cscan backtest --phase compute --workers 5 --chunk-size 25
 5. cscan backtest --phase finalize
 6. cscan backtest --phase harness
 7. cscan stats rho   --config-hash <new>                    research only
 8. cscan stats cells --config-hash <new> --split-key train
    cscan stats cells --config-hash <new> --split-key validate
 9. cscan stats benchmarks --config-hash <new> --split-key train
    cscan stats benchmarks --config-hash <new> --split-key validate
                                                            research only
10. cscan predict                                            research only
11. cscan sync                    ships the new generation AND, as its
                                  last table, flips the pin
12. cscan db sync-config          exit policy + belt and braces on the pin
13. restart capitalscan-web       drops the connection pool
14. git pull on the Pi            last, always
```

**Verify step 11 by counting rows on serving before trusting step 12**,
and verify step 13 by counting *rendered* rows rather than by the HTTP
status -- a blank page returns 200:

```
curl -s http://localhost:3000/ | grep -o 'class="ticker"' | wc -l
```

**`--workers 8` on this step is not free while a sync is running.**
Each replication worker rebuilds its own panels, so 8 of them add several
GB on top of whatever else is live. Measured 2026-09-10 mid-sync: 31.9 GB
total, **5.9 GB free**, with `cscan sync` alone holding 5,991 MB RSS.
Commit had headroom (39.5 of 67.7 GB, pagefile almost untouched), so the
reaper probably would not have fired -- but three syncs had already been
killed by it that night, and a sync costs hours where this step costs
minutes. Dropped to `--workers 2`: ~8 min instead of ~2.5.

**The job that should yield is the cheap one, not the one that is
closest to finishing.**

**Both splits, and this is not symmetry for its own sake.** Step 9 read
`cscan stats benchmarks --config-hash <new>` until 2026-09-10, with no
`--split-key`. It **defaults to `train`**, so the new generation got 409
train rows and zero validate ones -- while invariant 5b has every serving
view hardcode `split_key = 'validate'`. The `/research` page would have
rendered empty after the cutover with nothing erroring, which is the same
shape as the empty-table failures below.

Step 8 already ran both splits; step 9 was the one that did not, and the
asymmetry is invisible unless the two lines are read side by side.

Caught by `web/tests/research.test.ts`, which reads
`DATABASE_URL_RESEARCH` and therefore resolves the *new* hash:
`the signal arm has a row per breadth split` returned 0 rows instead of 2.
**The web suite is not in the four gates** -- those are Python only -- so
`npx vitest run` belongs in any cutover that touches a generation.

**Steps 3, 7, 8 and 9 all populate config-keyed tables that start EMPTY on
a new generation**, and every one of them fails quietly rather than
loudly. Checked on 2026-09-10 after the sweep cleanup:

| table | previous generation | new generation |
|---|---:|---:|
| `universe` | 78,204 | 0 |
| `rho_era` | 4 | 0 |
| `cell_stats` | 512 | 0 |
| `benchmarks` | 818 | 0 |

`universe` empty produced a green backtest with zero events. `rho_era`
empty is worse in kind: `cscan stats cells` computes `n_eff` from the
stored `rho_empirical`, so a missing row does not stop the run -- it makes
every cell uninterpretable, and the command's own help says so.

**The general rule: after a `config_hash` change, list every table with a
`config_hash` column and check which are empty under the new value.**

```sql
SELECT table_name FROM information_schema.columns
 WHERE column_name = 'config_hash' AND table_schema = 'public';
```

Nine tables carry it today. The generation is not built until each has
either rows or a documented reason to have none.

**Step 3 is the one that gets forgotten, and skipping it fails silently.**
`universe` is keyed on `config_hash`, so a new generation starts with zero
eligibility rows. `run_backtest` then finds no ticker eligible and writes
nothing:

    backtest: run_id=... rows_written=0
    tickers=0/1463
    harness skipped: no events written

**That run exits 0 and records `status = 'ok'`.** Measured 2026-09-10: nine
minutes, 1,463 tickers dispatched, zero events, a green run row, and the
harness politely declining to validate an empty generation. The only
signal is `tickers=0/1463` in output nobody reads when the exit code is 0.

It is easy to miss twice over, because the *previous* generation's universe
rows are still there -- the table is not empty, it just has nothing under
the new hash. `SELECT config_hash, count(*) FROM universe GROUP BY 1`
before starting a rebuild.

Budget ~20 minutes for the 66 quarters (2010Q1 to 2026Q2), and note there
is no "all quarters" flag: `cscan universe --quarter` takes one at a time,
so it is a loop.

Steps 1-4 touch research only and are safe during market hours -- the
poller writes serving, which is the whole point of it living there. Step 5
onward must wait for the 13:00 close.

---

## An unphased backtest loses everything when it is killed (2026-09-10)

`cscan backtest` without `--phase` ran 10 minutes, was killed by the
low-memory reaper, and left **zero** events behind. The same job the day
before had survived 45 minutes unphased, which is why the shortcut kept
looking safe.

CLAUDE.md already says to use `--phase` for anything long. The reason is
narrower than "it is resumable": the unphased path collects across the
whole universe and upserts at the end, so a kill at 90% costs 100%.
`--phase compute` writes a `backtest_compute` run row per `--chunk-size`
chunk, and `_chunk_already_done` keys on `(config_hash, chunk, of)`.

**Keep `--chunk-size` identical across restarts.** It is part of the
checkpoint key, so resuming with a different value re-runs every chunk and
looks like the checkpoints did not work.

**Two different reapers, and they need different diagnoses.** The three
`cscan sync` kills earlier the same night were Windows commit exhaustion --
70.7 GB committed against 2.9 GB resident, diagnosed by `FreeVirtualMemory`
rather than by free RAM. This one was not: both counters read healthy
immediately afterwards (14.6 GB physical free of 31.9, 39.0 GB commit free
of 67.7). It was the agent harness killing a background task at peak.

Reaching for the previous explanation is the trap. Read both counters
before concluding, because the remedies differ -- commit exhaustion wants
the pagefile or a streaming read, harness pressure wants fewer workers.
Dropping 8 workers to 5 is what the second one needs; it would not have
helped the first.

---

## Powering the Pi down, cleanly or by pulling the plug (2026-09-10)

Written before a deliberate power-loss test, so the numbers are the ones
measured rather than the ones assumed.

### The plug-pull test, run for real (2026-09-10)

**Power physically pulled at 20:32, restored immediately. Zero data
loss.** Everything below the predictions in this section held.

```
20:33:03.842  database system was not properly shut down; automatic recovery in progress
20:33:03.858  redo starts at 32/EEF28828
20:33:03.891  redo done at 32/EEF537A0          <- 33 milliseconds
20:33:03.977  database system is ready to accept connections
```

No PANIC, no corruption, no checksum complaint. Every count matched
exactly: `signal_reports` 3,442, `poller_sessions` 13, `predictions`
32,886, `serving_config` `f183b0f5209a4677`, alembic `a7c2e9f4b105`,
**54 rendered tickers before and after**.

All three units autostarted unaided -- `postgresql`, `capitalscan-web`,
`capitalscan-poller.timer`.

**`systemd-fsck` did report "Dirty bit is set ... some data may be
corrupt", and it is not what it looks like.** That was
`/dev/mmcblk0p1`, the **FAT32 boot partition**, which has no journal and
always reports dirty after an unclean stop. 432 files, repaired in
milliseconds. Root (`mmcblk0p2`, ext4) was skipped as clean. Do not read
that line as database corruption.

The `synchronous_commit=off` window cost nothing **because nothing was
writing**. Outside market hours that is the normal state; the same test
mid-poll could lose the last ~600ms of commits.

### A cheap power bank is not a UPS, and the Pi tells you in one LED

**The first restore attempt failed for an unrelated reason worth its own
entry.** After the pull, the Pi was reconnected through "a super cheap
and old portable power bank" and did not come back for twelve minutes --
no ICMP, ports 22/3000/5432 all unreachable, and absent from Tailscale
too, so two independent networks agreed it was gone.

It was not the SD card. **On a Pi 4B the red PWR LED is specifically the
undervoltage detector**, dark below ~4.63 V. The observed state was *red
off, green flickering*: the SoC alive and reading the card, browning out
before the network came up. Straight onto the official 5.1 V / 3 A supply
it booted normally and reported `throttled=0x0` with zero undervoltage
lines in `dmesg`.

A Pi 4B needs **5.1 V / 3 A sustained** and is unusually sensitive to
cable resistance; the boot current spike is the worst moment to be short,
which is why the failure looks like "won't boot" rather than "runs
slowly". Verify any supply with:

```
vcgencmd get_throttled     # 0x0 clean; bit 0 undervolt now, bit 16 since boot
dmesg | grep -i voltage
```

**The diagnostic order that worked**, because it separates the two
unknowns: restore on the *known-good* supply first. Going straight to a
second bank would have left "is the card corrupt?" and "is the bank
adequate?" entangled.

### Which supplies actually hold a Pi 4B, measured

Four supplies tried on 2026-09-10, all nominally adequate on their
labels. `vcgencmd get_throttled` is the arbiter: `0x0` is clean, bit 0 is
undervoltage now, bit 16 undervoltage since boot.

| supply | result |
|---|---|
| cheap old power bank | never booted; red PWR LED dark |
| Romoss Sense 8+ 30,000mAh, **battery only** | booted and ran |
| Romoss Sense 8+ 30,000mAh, **pass-through** | `throttled=0x50005`, `dmesg: Undervoltage detected!` |
| **wall power strip USB port** | **`0x0` idle, `0x0` under full load** |

**The pass-through row is the important one.** The bank powers the Pi
perfectly on battery and fails the moment its own input is connected --
isolated by the user testing input-out against input-in. That is
disqualifying for a UPS regardless of capacity, because pass-through
*is* the feature: mains -> bank -> Pi, charging and supplying at once,
carrying the load when mains drops. 30,000 mAh would run this board for
hours; the charge controller is what fails.

**A "5V 3A" label is not the specification.** The Pi 4B's official supply
is **5.1 V**, and that extra 0.1 V is headroom for cable drop. A bank at
a nominal 5.0 V starts with none, and a thin USB-C cable can drop
0.3-0.5 V at 3 A -- landing under the 4.63 V detector. Swapping the cable
on the Romoss took it from "won't boot" to "boots but undervolts", which
is the signature of a supply that is marginal rather than wrong.

**How the good supply was verified**, because an idle reading proves
little -- undervoltage appears under load:

```
vcgencmd get_throttled          # before
# then, concurrently:
#   a 10.8M-row count(*) against serving
#   40 concurrent HTTP requests across /, /research, /ticker/<sym>, the APIs
vcgencmd get_throttled          # after
```

Result: `0x0` throughout, 42.8 -> 50.6 C. It also survived the **boot
current spike**, which is the largest draw the board ever makes and where
both banks failed.

**A wall USB port is not a UPS.** It fixes power *quality*, not power
*loss*. Both banks failed the one property a UPS needs, so the options
that remain are a Pi UPS HAT with 18650 cells (Geekworm X1200, Waveshare)
or a conventional AC UPS running the official 5.1 V supply -- and in the
latter case the network switch needs to be on it too, since a Pi that
survives an outage on a dead LAN serves nobody.

### What a plug-pull actually risks

Checked on the Pi rather than inferred:

```
fsync              = on         structure survives
full_page_writes   = on         torn pages recover from WAL
synchronous_commit = off        the last ~600ms of commits can vanish
data_checksums     = off        silent page corruption is never flagged
wal_writer_delay   = 200ms
```

`fsync=on` with `full_page_writes=on` means Postgres replays WAL and comes
up clean. **`synchronous_commit=off` is the real exposure and it is
bounded**: up to roughly 3x `wal_writer_delay` of already-acknowledged
commits. Outside market hours, with no writer, that window holds nothing.

**The caveat that is not bounded:** root is `/dev/mmcblk0p2`, an SD card.
SD cards frequently ignore a flush, so `fsync=on` is a promise the
hardware may not keep, and `data_checksums=off` means a page it damages
would never announce itself.

### Why that is still acceptable

**Serving is derivable.** Everything on the Pi's database is a copy of
research except two tables, so a total loss costs a `cscan sync`, not
data. The exceptions are the poller's own durable rows, which are *born*
on serving and reach research only through `pull_live_records` inside
nightly (ADR 158):

- `signal_reports`
- `poller_sessions`

`events` from the poller are provisional and the nightly sweep removes
them; `bars_live` and `quotes_live` are per-tick scratch. Neither is worth
protecting.

### So the one pre-shutdown step is the pull

```
uv run python -c "from capitalscan.jobs import sync; print(sync.pull_live_records())"
```

**Check the gap first, because nightly may not have run.** Measured
2026-09-10 with the workstation's scheduled task disabled, research was a
full day behind:

| table | serving | research |
|---|---|---|
| `signal_reports` | 3,442 to 09-10 | 3,230 to 09-09 |
| `poller_sessions` | 13 rows to 09-10 | 26 rows to 09-09 |

The pull carries `lookback_days=7`, so a few missed nights self-heal and
only a gap wider than a week loses anything.

**Do not run it concurrently with a `cscan sync`.** The sync reads
`research.signal_reports` while the pull writes it, and since ADR 158 the
two stores mint that table's ids independently.

### Changing a database's timezone moves the wall clock of rows already written

**A follow-on from the UTC fix above, and it would have silently skipped
a day.** `scheduled_runs.record` writes `actual_start` as
`datetime.now()` -- a *naive* local timestamp -- into a `timestamptz`
column, and `resume_decision` deliberately compares **naive wall-clock
digits** on both sides, because the tzinfo is wrong and the digits are
right.

That holds only while the session zone never changes. Fixing wivie's
Postgres from `America/Los_Angeles` to `UTC` on 2026-09-10 broke the
assumption for rows already stored:

    written 19:03:53 local, session America/Los_Angeles
      -> stored 2026-09-11 02:03:53+00
      -> read back by resume_decision as wall clock "09-11 02:03"

A run that happened on the evening of the 10th now claims the 11th. Both
`resume_decision(today)` and `resume_decision(tomorrow)` returned
`already_complete`, so **the next scheduled nightly would have been
skipped** -- the exact "skip nightly and research silently stops
accumulating" failure `CLAUDE.md` warns about, reached without anyone
skipping anything.

Two faults compounded it. The offending row belonged to the **crashed**
attempt yet read `ok`, while the run that actually exited 0 still read
`started`: `complete()` updates the newest row by `actual_start`, and the
bad timestamp had reordered them.

**After changing a database timezone, re-read `scheduled_runs` and
correct any row written under the old zone**, then verify with the
function itself rather than by eye:

```python
from capitalscan.jobs import db_io, scheduled_runs
from datetime import datetime, timedelta

e = db_io.get_engine()
for when in (datetime.now(), datetime.now() + timedelta(days=1)):
    print(scheduled_runs.resume_decision(e, "nightly", when))
```

Expected after a good run today: `already_complete` for today, **`run`
for tomorrow**. Getting `already_complete` for tomorrow means a row is
dated into the next period.

### A dump taken mid-flight carries stale `running` rows

**`pg_dump` copies `runs` exactly as it stands**, so any job in flight at
dump time arrives on the new machine as `status='running'` with no
`finished_at` -- and it will stay that way forever, because the job
finishes on the *other* box.

Measured at the 2026-09-10 cutover. The dump was taken at 17:12 while a
full `cscan sync` (started 15:56) was still running and a killed
`benchmarks` job had never written a terminal status. Both landed on
`wivie` reading `running`, aged 10,216s and 6,837s:

    sync       | running | 15:56:26
    benchmarks | running | 16:52:45

Neither was running on `wivie` at all. This is the trap `CLAUDE.md`
already names -- *"`status = 'running'` is not evidence a job is
running"* -- reached by a new route: not a crash, but a **correct copy of
a true-at-the-time state into a machine where it was never true**.

The live-backend check that normally resolves it gives the wrong answer
here, because there IS a live backend on the new machine (its own first
nightly) and there was a real process behind those rows -- just elsewhere.

**After any cutover restore, close out every `running` row older than the
restore itself:**

```sql
UPDATE runs SET status = 'failed', finished_at = now(),
       notes = coalesce(notes || ' | ', '') ||
               'inherited mid-flight from the dump at the cutover'
 WHERE status = 'running' AND started_at < '<restore timestamp>';
```

Do it before the first scheduled run, or `resume_decision` reads a
`started` row it cannot distinguish from a crash. It happens to fail
toward "run", which is safe -- but it is the right answer by luck.

### A restored database has no planner statistics

**`pg_restore` does not `ANALYZE`, and a PG16 dump carries no statistics.**
So a freshly restored machine comes up with none at all -- 26 GB of tables
the planner knows nothing about. Nothing errors; the first job is simply
inexplicably slow, which is the same shape as the stale-statistics
incident where `indicators` held 4M rows while the planner believed 80k.

Raised 2026-09-10 by the user asking whether the delete-and-vacuum had
also been run on `wivie`. It had not, and it does not need to be --
`pg_restore --clean --if-exists` drops each table outright and recreates
it from the dump, so the space returns without a vacuum and the four
superseded sweep generations simply never arrive. But the same question
exposed the statistics gap, which is real.

Run after any restore, as its own step:

```
psql -c "ANALYZE VERBOSE;"          # ~10-20 min on wivie's two cores
```

`ANALYZE`, not `VACUUM ANALYZE`: a freshly restored table has no dead
tuples, so there is nothing to reclaim.

**Do not fix this by editing a cutover script that is already running.**
Bash reads a script incrementally by byte offset, so an edit mid-run
shifts what it executes next. Stage a second script instead.

### What restarts by itself afterwards

Verified live, not read off a unit file:

| unit | enabled | active |
|---|---|---|
| `postgresql` | enabled | active |
| `capitalscan-web` | enabled | active |
| `capitalscan-poller.timer` | enabled | active |
| `capitalscan-poller.service` | **disabled** | inactive |

`capitalscan-poller.service` being disabled is correct: the timer starts
it. Enabling it would start a second wait loop at boot.

### The resume is per job, not per step

Worth stating plainly because it is easy to remember the opposite.
`scheduled_runs.resume_decision` answers one question -- does this
period's run still need to happen -- and returns `already_complete` only
for a `status='ok'` row inside the current period. A power loss leaves
`status='started'` with no terminal write, which returns `run` with
`"never finished (crash or kill)"`. **The chain then re-runs from the
top.** That is safe because it is idempotent, not because it remembers
where it stopped.

The single genuine step-level checkpoint is `backtest --phase compute`,
where `_chunk_already_done` keys on `(config_hash, chunk, of)`.

For the Pi the resume lives in the timer, and it already handles this
exact case:

```
OnCalendar=*-*-* 00:00:00
OnBootSec=2min
Persistent=true
```

`Persistent=true` only catches up a trigger *missed* while the timer was
inactive. Once 00:00 has fired, its stamp is written and a same-day
crash-and-reboot gets no catch-up -- which would silently lose a whole
session for a power loss between 00:00 and the 06:45 open.
**`OnBootSec=2min` is what covers that**, re-running the wrapper, which
re-checks the trading-day guard and then resumes polling, waits for the
open, or exits cleanly by the time of day. Running twice in a day is safe:
`poller_sessions` keys on `session_date`, `bars_live` on
`(ticker, session_date)`, and `_already_fired` blocks duplicate signals.

---

## A "tiny" nightly backtest that was the whole universe (2026-09-15)

`nightly` gained a step to resolve `next_open` exits daily, because only
`cscan backtest` writes that grain -- `run_events` writes `touch` -- so a
`next_open` position showed "open" on the ticker page until the next
`weekly` firing, up to 7 days after its real exit. The step selected its
own ticker list: every ticker holding an entered-but-unexited `next_open`
position.

**That list was 675 tickers of ~860 active, not the handful the design
assumed.** 675 of them carried the same stale `signal_date = 2026-09-10`
position -- the cutover-day full-universe run, never resolved since -- so
"positions open right now" and "a full-universe backlog" are the same
query, and only the second one is expensive.

Cost: `RuntimeMaxSec=4h` killed the 13:15 run at 17:15, `Restart=on-failure`
with `RestartSec=15min` started another at 17:30, and that one died at
21:30. Two 4-hour runs, ~8h wall clock, and **neither reached `sync`** --
the step sits above `path_capture`, `peak_labels`, `predict` and `sync` in
the chain, so research held 2026-09-15 bars while serving held nothing for
the day. The site reads serving, so the symptom was "no OHLCV at all",
which reads like an ingest failure and was the opposite: ingest was the
only part that finished.

**A date bound does not fix this; a count cap does.** The backlog was 6-7
days old, so `entry_date >= CURRENT_DATE - (max_hold_days + 3)` still
matched all of it. The guard doing the real work is
`_NEXT_OPEN_BACKTEST_TICKER_CAP = 40` -- ~11 minutes at the ~16s/ticker
measured here (100 tickers in 26-27 min, twice, `journalctl -u
capitalscan-nightly`). Truncating degrades to "some positions stay stale
one more night"; not truncating degrades to no site.

**The nightly chain has no internal step budget.** Every step before this
one is bounded by the universe size; this one was bounded by a backlog,
which is unbounded by nature. A step that selects its own work needs a cap
in the step, because the only thing downstream of it is a 4h kill that
throws away the whole chain rather than that step.

**Root cause, found the same night: the step selected work its own backtest
could not do.** 680 of the 808 unresolved `next_open` rows are
out-of-universe (`in_trade = false AND in_watch = false`).
`candidates.apply_eligibility` drops those unless the caller passes
`include_out_of_universe=True`, and `nightly` and `weekly` deliberately do
not (ADR 178). So the backtest this step invokes writes **zero** rows for
them -- measured on the run: 10,382 in-trade, 5,070 in-watch, none
out-of-universe. The step spent four hours, twice, on tickers that were
guaranteed no-ops, and the set could never shrink because nothing in the
scheduled chain is permitted to shrink it.

The selection now requires `(in_trade OR in_watch)`. Against live data that
took it from 807 candidates to **one**. The cap and the window bound stay as
the outer guards; the universe filter is what makes the step small.

**Two smaller traps found while fixing it, both worth knowing:**

`trading_days` is a **calendar, not a log**. It held 74 dates beyond today,
out to 2026-12-31, so "the last five sessions" taken unbounded selects
sessions that have not opened and a window bound quietly stops bounding.
Cut the calendar off at the day being processed.

**Do not reach for the database's own current-date for that cutoff.**
Research runs `Etc/UTC`, so through a Pacific evening it is already
tomorrow -- exactly what `test_market_date_is_the_only_today.py` guards, with
`public.market_date()` as the answer where the day must be resolved in SQL.
Where the caller already knows the date it is processing, passing it is
narrower and matches `apply_eligibility`'s own `today` contract (ADR 060).

**What is left is a product question, not a defect** -- ~679 tickers display
a position that will never close, because only a deliberate
`cscan backtest --cosmetic` can close it and nothing schedules one.
-> `BACKLOG.md`

---

## 2026-09-17 to 2026-09-20 — `cscan sync` failed for four nights on one unique index

**Symptom.** Every nightly from 2026-09-17 ended
`warn sync failed, research store is unaffected: (psycopg.errors.UniqueViolation)
duplicate key value violates unique constraint "predictions_event_id"`,
naming one `event_id`. Exit code 0, chain reported complete, and the site
kept answering with the Pi's own live writes — so nothing looked wrong from
outside. Serving last received research data on 2026-09-16.

**Cause.** ADR 191 keys the `predictions` sync on `id`, which holds only
while serving receives ids rather than minting them. Since ADR 158 the Pi's
`cscan predict --serving` has minted from serving's own sequence, out of the
same range research uses. → ADR 196.

**What the repair run taught, which the design had wrong.**

1. `scripts/repair_prediction_ids.py --apply` moved 100 rows and then failed
   its own postcondition: *ids naming a different signal on each side, after
   repair: 3*. The rule moved only rows research had never seen, and the
   blocking rows are the ones research holds under a **different** id.
   `_clear_remap_collisions` protects any serving row whose id is in the
   incoming set, so the Pi's ECHO row at 174759 was shielded by research's
   MPC row at 174759, then collided when research's own ECHO row claimed its
   `event_id`. **A postcondition that prints and does not raise is worth
   writing: it caught a defect the whole review chain missed.**
2. The 18 cross-store pairs do **not** carry identical numbers, though
   `_clear_remap_collisions`'s docstring claimed they do. Every pair
   disagreed, up to 12.3 points of `p_touch_3`, because the weekly refit had
   rewritten research's copy. Owner's call: keep the newer fit.

**Two operator mistakes worth not repeating.**

- `ssh ... 'cscan sync'` under a shell `timeout` kills the **ssh client**,
  not the remote job. The sync kept running with its stdout orphaned. Check
  `pgrep -af "cscan sync"` on the box before concluding anything died.
- Starting a second sync because the first "looked dead" put two writers on
  serving for about a minute. Both are upserts, so nothing corrupted, but
  the check costs one command and the mistake does not.

**Order that worked:** back up serving's `predictions` and `outcomes`
(`pg_dump -t predictions -t outcomes -Fc`, 13 MB), dry-run the repair, read
it, apply, confirm the postcondition reads 0, then sync.

**Outcome, 2026-09-20.** The full sync ran 03:26 to 06:27 (3h00m) and
completed `ok` — the first successful sync since 2026-09-16. Serving went
from 35,407 predictions to 36,318, `outcomes` from 5,986 to 8,293, latest
event 2026-09-18, `serving_config` unchanged at `f183b0f5209a4677`, and the
home page renders 60 rows. The three repaired ids are gone from serving by
design: `_clear_remap_collisions` dropped the older Pi copies in favour of
research's newer rows, which is what the owner chose once the pairs were
measured to disagree.

**A watcher that greps for a process name will match its own command.**
`ssh host 'pgrep -f "cscan sync"'` matches the ssh command string itself, so
a poll loop reported RUNNING for six hours after the job had finished. Match
on something narrower, or check `runs.finished_at` instead.

---

## Remote access — Tailscale Funnel on `wivie` (live 2026-09-20)

**URL:** `https://capitalscan.tail397b3b.ts.net`, reachable from any browser
with no Tailscale client and no login.

**Shape:** browser → Tailscale's public ingress → `wivie` → LAN →
`192.168.1.30:3000` (`capitalscan-web` on the Pi). The Pi runs no Tailscale
and has no open port; `wivie` is already the subnet router advertising
`192.168.1.0/24`, so it reaches the Pi directly. Set with:

```
sudo tailscale funnel --bg --https=443 http://192.168.1.30:3000
tailscale funnel status          # must show exactly one proxy target
tailscale funnel --https=443 off # turns it off
```

The node was renamed `wivie` → `capitalscan` so the hostname reads as the
app; the tailnet segment `tail397b3b` is Tailscale's and cannot be a custom
domain (Funnel serves only `*.ts.net`). A custom domain would need a proxy
in front — a Vercel route on `darischen.com` is the cheap one.

**Unauthenticated, by the owner's choice.** The hostname is in public
Certificate Transparency logs, so treat it as discoverable, not secret.
Only the web app is exposed: `wivie`'s research Postgres and the Pi's
serving Postgres are not reachable through it, **as long as `funnel
status` maps the one target above** — re-check after any change.

**`wivie` is now load-bearing for remote access.** If it sleeps or reboots,
the site is unreachable from outside while still fine on the LAN.

**Measured latency (2026-09-20):** ~3.8 s for the home page rendered on the
Pi itself, ~4.1-4.7 s through the Funnel, so the tunnel adds about half a
second; the rest is the Pi's own render. The first request after enabling
took 35 s, which was the one-time certificate issuance, not a recurring cold
start.

---

## The `web` CI job fails on a transient Google Fonts fetch (2026-09-23)

**Seen on PR #83, a docs-only branch that changed no file under `web/`.**
The `web` job failed in 28 s; a re-run of the same commit passed in 47 s
with nothing changed.

```
app/layout.tsx
An error occurred in `next/font`.
TypeError: Cannot read properties of null (reading '1')
    at .../@next/font/dist/google/loader.js:122:78
> Build failed because of webpack errors
```

`next/font` fetches the font CSS from Google at **build** time and parses
it. When that fetch returns something unexpected, the regex match is
`null` and the loader dereferences it, so a network fault surfaces as a
`TypeError` inside webpack rather than as a fetch error. Nothing in the
message says "network".

**Why this needs writing down rather than shrugging at.** `CLAUDE.md` has
a whole section teaching that a failing `next build` in CI is a real
bundler fault -- the 2026-09-08 incident where a value import dragged the
`pg` tree into the browser bundle, which `tsc --noEmit` could not see.
That lesson is correct and it points the wrong way here. The two are told
apart by one question:

**Did the branch touch anything under `web/`?** If not, it is not your
bundle. Re-run the job before reading a single line of import graph:

```
gh run rerun <run-id> --failed
```

If a re-run fails the same way twice on a branch that touched no web
file, then it is not transient and the font dependency itself is worth
looking at.

**Fixed at the source 2026-09-27.** It recurred on 09-25 and 09-27,
the second time on `main` after a merge that touched no web file. The fonts
are now committed woff2 files loaded with `next/font/local`
(`web/app/fonts/`, PR #115), so no build fetches from Google and this
failure mode is gone. If the same `TypeError` returns, something re-added a
Google font.

**The Vercel preview check is separate and does not re-run with it.**
`gh run rerun` covers the GitHub Actions jobs only, so the Vercel row can
stay red against a deployment that failed for the same reason. On a
docs-only branch that is cosmetic; the Pi serves the site, not Vercel.

## Adding a ticker by hand: VGT (2026-10-01)

**Since 2026-11-03 this is one command:** `cscan add-ticker VGT --etf`, on
`wivie`. `--etf` marks funds and indexes, which must already be in both
lists (step 1 below); a company needs no flag and gets its CIK and earnings
history as well. It runs steps 2 to 4 for the named tickers only, refuses
while `runs` shows another job in progress (ADR 060), and leaves peak
labels, forward returns, predictions and the sync to the next nightly. Run
it outside the nightly windows (05:30 and 13:15 PT) and not during a
Saturday weekly. **The hand copies to serving below are no longer needed:**
since 2026-11-01 the incremental sync ships whole `bars` and `indicators`
for any ticker serving lacks (`sync._backfill_tickers`), after `tickers`.
`cscan path backfill --tickers` exists too. The rest of this section is
the record of the procedure the command replaced.

**Since 2026-11-24 it also probes and resolves sector.** It asks Yahoo for
the last 14 days of bars before writing anything and refuses any symbol with
none, so a typo leaves no `tickers` row; `--no-probe` repairs a retired
symbol. A company then gets `run_sector_backfill`, because `ensure_tickers`
writes no sector and a blank one is the `missing_sector` defect in the
training frame. Before this, a company added with the command arrived with
a NULL sector.

**Since 2026-11-29, `--ship` puts it on the site in minutes, market hours
included.** `cscan add-ticker CRSR --ship` scores the new events from the
published model, then `sync.run_ticker_sync` ships the tickers alone. That
sync differs from the nightly's in three ways, each because the Pi's poller
may be writing serving at the same moment:

- **No sequence reset.** `_reset_sequences` sets each sequence to
  `max(id)`, which moves it backwards past an id the poller has drawn and
  not yet committed, and the poller's next insert collides on its primary
  key. Neither shipped table with a sequence needs one: `events.id` is
  dropped and serving assigns its own (ADR 163), and research's
  `predictions.id` sits below `serving_id_floor`.
- **No `serving_config` write, no pin, no prune.**
- **`universe` last.** Search reads `v_universe`, so a ship that dies
  halfway leaves a ticker nobody finds. Rerun the command; every step
  upserts.

The poller re-reads `universe` at the top of every tick, so a shipped
ticker it should watch is polled from the next tick (five minutes). It
only ever adds tickers mid-session, applies the same t-1 freshness check as
at the open, and keeps its list when the re-read fails.

**Every fetch now ends at the last closed session** (`_nightly_end`), so a
run at 10:00 builds through yesterday and never stores a bar still forming.
`add-ticker` still refuses while another job runs, so during a nightly or
the Saturday weekly it waits like any other job.

The owner asked for VGT, the Vanguard Information Technology ETF. Nothing
in `nightly`, `weekly` or the poller needs editing to add a ticker: every
job reads `tickers` and `universe`, so a ticker with rows in both is picked
up by the next run of each. What a new ticker needs is its history, built
once, by hand.

### The procedure, as it should be run

On the research machine (`wivie`), outside the 13:15 nightly window:

1. **An ETF only:** add it to `core/training.py::ETF_TICKERS` and
   `jobs/ingest.py::SEC_NON_FILER_TICKERS` in one PR (ADR 147, ADR 154).
   An ETF in one list and not the other trains the model on a fund. Merge
   and pull every machine first; neither list moves `config_hash`.
2. Insert the `tickers` row: `INSERT INTO tickers (ticker, name, is_active)
   VALUES ('VGT', '...', true)`. An ETF has no CIK and no sector.
3. Per-ticker ingest and compute, each with `--tickers VGT`:
   `bars --daily --lookback 8500`, `bars --hourly --backfill`,
   `actions --lookback 8500`, `shares --no-since-last`,
   `indicators --lookback 8500`, then `universe --quarter Q --tickers VGT`
   for every quarter the live generation holds (66, 2010Q1 to 2026Q2),
   `events --lookback 8500`, `backtest --tickers VGT`.
4. Paths for this ticker only. **There is no `--tickers` on
   `path backfill`**; it was run through
   `research.path_backfill._run_path_job(engine, ["VGT"], ...)` inside an
   `ingest.run_job` (44,416 rows, 21 s). Then `path peak-labels`
   (whole generation, ~6 min, idempotent).
5. **Let the nightly ship it, plus one hand copy.** See below.

Measured: steps 2 to 3 took 19 minutes, most of it the 66 universe
quarters at ~12 s each. VGT came out with 5,692 daily bars from
2004-01-30, `in_trade` in all 66 quarters, 2,586 touch signals.

### Three things that went wrong

**`bars --hourly` with one ticker raised `KeyError: 'Open'`.** Every
single-ticker hourly call did, not just VGT's: `group_by="ticker"` returns
`(ticker, field)` columns even for a one-symbol list, and the batch path
skipped its column extractor when it held one ticker. The nightly never hit
it because its batches hold fifty. Worked around on the day with
`--tickers VGT,VOO`; fixed 2026-10-12 (`_fetch_hourly_window_batch`, test
`test_a_batch_of_one_is_separated_like_any_other`).

**Bare `cscan path backfill` recomputes the whole generation, serially.**
Started by mistake for one ticker, killed after 7 minutes, `runs` row
marked failed. It would have run into the nightly.

**Bare `cscan sync` is the full copy: 3 to 4.5 hours** (`runs`, 2026-09-20
to 09-26). Started by mistake at 12:18, killed at 12:33. It had copied
`tickers`, `universe` and `bars` and died inside `indicators`; the killed
client's backend on the Pi kept inserting for a few minutes and held row
locks a hand copy waited on. `serving_config` is written last, so serving
never moved generation and the poller logged nothing.

### Why the nightly is not enough on its own

`nightly` syncs with `incremental=True`. `events` ship by `modified_at`, so
a new ticker's whole signal history goes across. **`bars` and `indicators`
do not:** their bound is the target's newest row minus the overlap
(`sync._incremental_bounds`), so a new ticker's history older than about a
week is never shipped. For VGT the killed full sync happened to have copied
`bars`, and `indicators` were copied by hand:

```
psql <research> -c "\copy (SELECT * FROM indicators WHERE ticker='VGT' AND interval='1d') TO STDOUT" |
psql <serving> -c "CREATE TEMP TABLE t (LIKE indicators)" -c "\copy t FROM pstdin" \
  -c "INSERT INTO indicators SELECT * FROM t ON CONFLICT DO NOTHING"
```

Do the same for `bars` (`interval = '1d'`) when adding the next ticker.
Both tables key on `(ticker, ts, interval)`, so the copy is safe during a
live session for a ticker the poller does not yet poll. The nightly at
13:15 then shipped the events; verified 2026-10-03, 2,587 touch and 2,545
`next_open` rows on serving, and the ticker page rendering them.

## Adding the market indexes: ^GSPC, ^IXIC, ^DJI, ^NYA (2026-10-14)

The owner asked for the S&P 500, Nasdaq Composite, Dow and NYSE Composite
as tickers in their own right, treated as ETFs. PR #139 put all four in
`ETF_TICKERS` and `SEC_NON_FILER_TICKERS`, so they skip training and are
`in_trade` unconditionally (ADR 147, ADR 154), and taught
`web/lib/format.ts::normalizeSymbol` to keep a leading caret.

**The symbols are Yahoo's, caret included, and stored as-is.** Before #139
`normalizeSymbol` stripped the `^`, so `/ticker/^GSPC` resolved to `GSPC`
and rendered `NoTicker`. Nothing on the Python side validates symbols.

**Index returns are price returns.** Yahoo serves `adj_close == close` for
every index row, because an index pays no dividend to adjust for. Outcomes
on `^GSPC` therefore run below SPY's by roughly its yield. Cross-check on
the day: mean `peak_ret_5d` 0.0147 for `^GSPC` against 0.0149 for SPY.

The VGT procedure ran unchanged for all four at once (`--tickers` takes the
comma list, quoted),
on `wivie`, after the 13:15 nightly. **29 minutes** end to end,
13:58 to 14:27 PT: 23,428 daily bars from 2003-07-07, `in_trade` 66/66 for
each, ~10,000 events each, harness passed, 178,346 path rows. The 66
universe quarters were 8.5 of those minutes and `path peak-labels` 7.

**Not on the workstation.** Its database stopped at 2026-09-09 and its
`events.id` sequence diverged from `wivie`'s at the cutover, so events
built there collide on the primary key when copied across.

**Serving needs the `tickers` rows before `bars`.** The hand copy above
fails `bars_ticker_fkey` for a ticker the incremental sync has not yet
shipped. Copy `tickers` for the new symbols first, then `bars` and
`indicators` (`interval = '1d'`), then `cscan sync --incremental`.

**Serving holds half the events, by design.** Research writes four
`entry_kind` rows per signal (`touch`, `touch_5m`, `touch_30m`,
`next_open`); serving gets `touch` and `next_open`. Verified 2026-10-14:
`^GSPC` 10,595 events on research, 5,321 on serving (2,684 + 2,637), and
all four `/ticker/^...` pages rendering.

## Refreshing the workstation from `wivie` (2026-10-15)

**Why it was needed.** After the 2026-09-10 cutover the workstation's
database stopped receiving the nightly and kept only what was run on it by
hand. By 2026-10-14 its bars ended at 2026-09-09 and it held two
generations `wivie` never had (arms `47beeecbd6d41696` and
`a90d4561f883c4a5`, 1.9M events each, 2026-10-01; dropped 2026-11-03 once
the owner kept the current exit). **Each database has its
own `events_id_seq`**, and every upsert consumes an id even when it inserts
nothing, so `wivie` reached id 209M holding 21.8M events while the
workstation sat at 104M. Ids are local; 909 of the arm events' ids already
belonged to different events on `wivie`. Never copy events between the two
by id.

**The procedure, as run** (35 min of machine time, half of it the copy):

1. Export what exists only on the workstation. Find it by `config_hash`
   across every table with that column, then `\copy` it out. Here:
   `events` and `universe` for the two arms, plus `runs` since the cutover
   (events reference `runs`). Nothing else depended on those events.
2. On `wivie`, outside a job: `pg_dump -Fd -j 4 -Z 1 -O -x` (4 min,
   3.5 GB). Copy it over (`scp -r`, 27 min on this LAN).
3. `CREATE DATABASE capitalscan_refresh` in the container, then restore
   with **the native 18 client**, not anything inside the container:
   `PGOPTIONS="-c max_parallel_maintenance_workers=0" pg_restore -j 4 -O -x`
   (7m43s). Expect exactly the `transaction_timeout` errors and nothing
   else. The `PGOPTIONS` avoids the 64 MB `/dev/shm` limit on index builds.
4. Verify against `wivie` before going further: exact `count(*)` per
   table, schema object counts, sequence values.
5. Reload step 1's rows: `runs` with `ON CONFLICT DO NOTHING`, `universe`
   as-is, `events` with **`id = nextval('events_id_seq')`** on the staged
   rows. `cluster_id` is a grouping label, not an event id, so re-keying
   breaks nothing.
6. Check no table in the old database has more rows than the new one.
7. `VACUUM (PARALLEL 0, ANALYZE)`, then swap by rename, **not drop**:
   `capitalscan` -> `capitalscan_ws_old`, `capitalscan_refresh` ->
   `capitalscan`, and re-set `capitalscan.default_config_hash`, which a
   dump does not carry.
8. Re-run `cscan db grant-readonly --password <capscan_ro's password>`.
   `-x` restores no GRANTs and no default privileges, so `capscan_ro`
   comes back unable to read anything. Missed in the 2026-10-15 run and
   found 2026-11-02: the role could not SELECT `events` or
   `serving_config`, and 26 web tests failed with `permission denied for
   table serving_config`.

The backup files from step 1 are in `C:\Users\daris\capitalscan_ws_backup_20261014`.

**Second run, 2026-11-17** (bars 2026-10-27 to 2026-11-17), about 40 min
of machine time:

- Step 1 found nothing to export. The workstation held only the two
  generations `wivie` has, and all 671 of its `runs` since 2026-10-14
  were on `wivie` too.
- Dump 4m11s, 4.0 GB. Copied as `ssh wivie 'tar -C ~/dumps -cf -
  ws-refresh' | tar -xf -` in 27m55s, no faster than `scp -r`.
- Restore 8m09s, six `transaction_timeout` errors and nothing else.
  `VACUUM (PARALLEL 0, ANALYZE)` 42 s.
- Step 4: all 30 tables, the 7 sequences and the object counts matched
  `wivie` exactly, with no `wivie` job run between dump and check.
- Step 8 needs no password. `capscan_ro` is a cluster role, so it
  survives the swap with its password; only the grants are per database.
  Running `grant_statements` from `jobs/roles.py` minus its first
  statement (the `CREATE`/`ALTER ROLE` that sets the password) restores
  them. Checked with `has_table_privilege`: SELECT on `events` and
  `serving_config`, no INSERT.
- The old copy is `capitalscan_ws_old` (22 GB). Drop it once nothing
  needs it.

**Third run, 2026-12-07** (bars to 2026-12-04, alembic `c7e4a2d91b58`),
about 45 min of machine time:

- Step 1 found 8 `backtest_compute` runs from 2026-11-18 with `params`
  `{"verify_skip": ...}`, the PR #170 timing runs, and the 17,116 live
  events (AAPL, MSFT, TSM) the last of them rewrote. Exported to
  `C:\Users\daris\capitalscan_ws_backup_20261207` and **not reloaded**:
  every one of the 17,116 keys is in the new copy, 17,098 with the same
  entry, exit and return, and the other 18 were open on 2026-11-17 and
  have resolved on `wivie` since. The new copy is the newer one.
- Dump 4m12s, 4.1 GB. Copy 29m38s. Restore 7m56s, two
  `transaction_timeout` errors and nothing else. `VACUUM (PARALLEL 0,
  ANALYZE)` 37 s.
- Step 4: all 35 tables, the 8 sequences, triggers, functions and object
  counts matched `wivie` exactly. The old copy held no relation the new
  one lacks and no table with more rows.
- Step 8 as in the second run, `grant_statements` minus the first.
- `capitalscan_ws_old` dropped the same day, both copies of the dump
  deleted, and `docker_data.vhdx` compacted from 75.3 GB to 48.5 GB by
  the steps under "Dead tuples reclaimed" below. `diskpart` needs an
  elevated prompt; from an agent shell, `Start-Process -Verb RunAs`
  raises the UAC prompt.

**Fourth run, 2026-12-08** (bars to 2026-12-07), 00:02 to 01:05 PT: step 1
found nothing, dump 4m10s, copy 30m18s, restore 10m06s with six
`transaction_timeout` errors, `VACUUM` 21 s, step 4 identical. Step 6 failed
on `events`: the old copy held 1,880 more rows. Every one was a row `wivie`
had deleted since the third run, 2,493 of them SITM's, which is how the
split re-fetch failure below was found. Read a step 6 failure as a question
about `wivie` before treating it as workstation-only data.

**Fifth run, 2026-12-13** (bars 2026-12-07 to 2026-12-11), the last by hand:
step 1 found only three `vendor_audit` runs from the 2026-12-09 six-ticker
test, dropped with the old copy. Dump 4m11s (4.1 GB), copy 28m35s, restore
7m58s with six `transaction_timeout` errors, `VACUUM` 38 s, about 41 minutes
in all. Step 4: all 35 tables, 8 sequences and 111 schema objects identical
to `wivie`'s, no table in the old copy with more rows. **The copy crosses
the internet**: the workstation is in San Jose and reaches `wivie` in
Cerritos through `wivie`'s Tailscale subnet route, so 2.4 MB/s, about 20
Mbit/s, is Cerritos's upload, not either SSD and not the LAN.

## The automated workstation refresh (since 2026-12-13, ADR 217)

**What runs.** Task Scheduler's `CapitalScan ws-refresh` starts
`scripts\run_ws_refresh.ps1` at logon (after five minutes) and every two
hours. That runs `cscan ws-refresh run`, which reads
`reports\ws_refresh\state.json` and either exits in seconds or does the
week's refresh: once `wivie`'s weekly for the week (Saturday 00:00 PT) shows
`ok` or `failed` in `scheduled_runs`, or 36 hours into the week if it never
does. Install or reinstall with `scripts\install_ws_refresh.ps1`, never
`install_schedule.ps1`, which re-registers the disabled nightly.

**The steps,** each written to the state file when it finishes:

| step | where | on a kill or restart |
|---|---|---|
| dump | `wivie`, under `nightly.lock`, `cscan ws-refresh source` | redone unless `~/dumps/ws-refresh-<week>/manifest.json` exists |
| copy | ssh, one `tail -c +N` per file into `~\dumps\ws-refresh-<week>` | resumes each file at its byte; every file's md5 checked |
| restore | `pg_restore` 18 into `capitalscan_refresh` | starts over into a fresh database |
| verify | exact counts against the dump's own snapshot | a mismatch goes back to restore |
| compare | old copy against new: tables, generations, `runs` | redone |
| vacuum | `VACUUM (PARALLEL 0, ANALYZE)` | redone |
| swap | two renames, the config-hash GUC | reads which databases exist first |
| grants | `capscan_ro`'s grants | redone |
| finish | drop or keep the old copy, delete both dumps | redone |

**Reading it.** `cscan ws-refresh status` names the run in flight, the last
week done, attention files and kept backups. `reports\ws_refresh\` holds
`<date>.log` per run, `triggers.log` (one line per start, including the
idle ones), `history.jsonl` (one line per finished run or resolve) and
`scheduler.log` (the wrapper's console).

**A deferral is not a failure.** `wivie`'s lock held by a job, or a
connection on the research database at the swap, ends the start with exit 0
and the next start retries. Close a `psql` or MCP session left open on
`capitalscan` and the swap goes through within two hours.

**An attention file.** `reports\ws_refresh\attention\<date>.md` appears when
the old copy held data `wivie`'s lacks, or `<date>-stuck.md` when one step
failed three starts running. For the first, the old copy is kept as
`capitalscan_pre_refresh_<date>`, and a headless Claude Code run has already
written its reading under "## Review", from read-only queries through
`cscan ws-refresh query`. Export what is worth keeping from the backup, then
`cscan ws-refresh resolve <date>` drops it and files the note under
`resolved\`. Every Claude Code session in the project lists unresolved
files at start (`.claude/settings.json`).

**By hand.** `cscan ws-refresh run --force` runs a refresh now even if the
week has one. `--stop-at <step>`, `copy:<n>` or `swap:<n>` stops a run where
a kill would, for testing the resume.

**The first automated run, 2026-12-13, through every interruption.** The
week of 2026-12-12, started 05:49 PT and interrupted on purpose at each
step that holds state. The workstation was never shut down: a hard
`taskkill /F /T` of the process tree stands in for a power cut.

| interruption | what the next start did |
|---|---|
| a run from the week before, stuck at `copy`, with dump folders on both machines and a staging database | discarded all three, then started this week from scratch |
| `--stop-at copy:5`, five files in | resumed at the sixth |
| hard kill 305,725,440 bytes into a 2.36 GB file | resumed that file at byte 305,725,440 (Task Scheduler start, Windows' own `ssh`); every md5 matched |
| hard kill 90 s into the restore | dropped the half-restored staging copy and restored again |
| Docker Desktop and the container stopped, as after a reboot | started both, then restored |
| an active query, then a fresh idle connection, on the database at the swap | deferred, exit 0 (throwaway databases, the real `step_swap`) |
| `--stop-at swap:1`, between the two renames | ran only the second rename, set the config hash; a third call did nothing |
| one `runs` row planted on the workstation | kept `capitalscan_pre_refresh_20261213`, wrote the attention file; the headless review queried both copies, called it a disposable test marker and recommended resolve; `resolve` dropped it |

The finished copy matched `wivie`'s on all 36 tables except `bars_5m`
(excluded, empty) and one `runs` and one `bar_rejects` row that the 05:54
5-minute run wrote after the 05:49 snapshot. Later starts read `idle`.

**`Stop-ScheduledTask` is not a shutdown.** It ends the PowerShell wrapper
only: `cscan` and its `pg_restore` carried on as an orphan, and the task
read `Ready`. That is safe, since a start while the orphan runs exits at the
job's own lock, but a hung orphan would hold that lock until the next reboot.
A start that finds the lock held while the state file has not moved for
eight hours writes `attention\stalled.md`. To end an orphan, `taskkill /F /T`
its `cscan.exe`.

**With Docker Desktop stopped, port 5432 still answers.** WSL's `wslrelay`
keeps listening on `127.0.0.1` and `::1` and holds connections nothing
serves, so a connect hangs: 263 s before `connection timeout expired`. The
database check now gives up after five seconds an address, 13 s in all,
and starts Docker Desktop; it took four minutes the first time.

## The nightly ticker refresh blanked `tickers` metadata (2026-09-01 to 2026-10-15)

**Symptom.** Found comparing the old workstation copy against a refresh:
BE, P and TWLO had lost `exchange` (`NYSE`) and carried `first_bar =
2026-10-09` over bars back to 2015-2018. On `wivie`, **503 tickers** had a
`first_bar` after 2026-09-01 despite years of daily bars.

**Root cause.** `64d2a08` (2026-09-01) put `run_tickers_refresh` in the
nightly chain, which ADR 203 runs twice a day. It upserts every S&P
constituent through `db_io.upsert` with `update_columns=None`, and that
writes `EXCLUDED` into **every** non-key column. Columns its row dicts do
not carry arrive as NULL, so each run erased `exchange`, `first_bar`,
`last_bar` and `delisted_on` for ~500 rows. `_update_ticker_coverage` then
set `first_bar = LEAST(COALESCE(NULL, x), x)` from that night's short
lookback window. `ensure_tickers` had the same shape with two columns and
would have blanked CIK, name and sector on any backfill naming an existing
ticker. `run_exchange_expansion` already documented the hazard and used
`DO NOTHING`; the other two writers never got the guard.

**What it touched.** Reference metadata only. Nothing computes signals,
backtests, outcomes or the site from `first_bar`, `last_bar` or
`exchange`. `delisted_on` gates `_drop_delisted_before` and the survivorship
benchmark, but the refresh only touches current constituents and no stamp
was lost (checked against `capitalscan_hist`, 18 stamps, all intact).
Only 3 exchanges were lost: the rest of the constituents never had one,
because the NYSE seeding inserts with `DO NOTHING` and they already existed.

**Fix.** The refresh updates only `REFRESH_COLUMNS` (`cik`, `name`,
`sector`, `industry`, `is_active`); `ensure_tickers` inserts with
`db_io.insert_new`. Tests: `test_tickers_writers_preserve_columns.py`.
Data: `first_bar`/`last_bar` rebuilt from `bars` (`interval = '1d'`) for
every ticker, `exchange` restored for the three from `capitalscan_hist`.

**The rule.** A writer to a table other jobs also write passes
`update_columns` or inserts with `DO NOTHING`. `update_columns=None` is
only right when the row dicts carry every column.

## The post-weekly sync was killed and the retry skipped it (2026-10-18)

**What happened.** The Sunday nightly follows the Saturday weekly, so its
incremental sync re-ships every event the weekly relabelled. On 2026-10-18
that sync started at 13:42 PT and was still running at 17:15, when the
unit's `RuntimeMaxSec=4h` killed it. systemd restarted the unit at 17:30
(`Restart=on-failure`), and `resume-check` answered "completed 13:15 this
period, nothing to do". The next morning's premarket inherited the whole
backlog, was still writing to serving at 06:45 while the poller started,
and was killed by its own 105-minute limit at 07:15. The 13:15 nightly
caught up in 148 minutes, finishing 16:19 PT on 2026-10-19.

**Root cause.** `nightly` closed its `scheduled_runs` slot `ok` *before*
the sync. The order was meant to stop a sync exception from marking a good
ingest failed, but it also meant a kill during the sync looked like a
finished run.

**What it cost.** Serving was about 26 hours behind the weekly's relabels.
Nothing was lost: `_events_modified_since` counts only `ok` syncs, so the
next sync re-shipped everything since the last one that finished. Checked
2026-11-03: every live-generation `events` row on serving matches research
on exit date, exit reason, `net_ret`, `mfe`, `fwd_ret_5d` and `in_trade`,
compared as per-year hash sums over all 17 years. The poller ran its whole
2026-10-19 session (73 of 78 ticks against its usual 74).

**Fix.** The slot now closes after the sync and the serving sweep. A sync
that raises is still caught and the chain still closes `ok`; only a kill
leaves `'started'`, which `resume-check` reads as "run". Test:
`test_nightly_completion_order.py`. The two `runs` rows the kills left at
`running` were marked `failed` by hand.

**Still open.** The post-weekly sync is the longest step the schedule runs:
124, 42, 148 and 188 minutes after the weeklies of 2026-10-03, 10-10, 10-17
and 10-31. The 2026-11-01 run finished with 24 minutes left under the cap.

## The sync stayed stuck for nine days after the 2026-11-07 weekly (fixed 2026-11-17)

**What happened.** The last `ok` sync before the fix started 2026-11-06
14:13 PT. The 2026-11-07 weekly relabelled about 2.89M `next_open` and
`touch` events, and every sync after it set out to re-ship them. None
finished. From 2026-11-08 13:45 PT, 47 sync rows sat at `running`: each
attempt hit the nightly's `RuntimeMaxSec=4h` or the premarket's limit,
systemd restarted it, and the restart started over from the same
`_events_modified_since` bound, because only an `ok` sync moves it.

**Root cause.** `copy_upsert` ended in a plain `ON CONFLICT DO UPDATE`.
A row serving already held was rewritten anyway, at the full cost of a
write on the Pi's SD card, so a retry repeated every row the killed run had
already shipped. The 2026-10-31 weekly's 1.48M rows had taken 3h07m, so a
2.89M backlog could not finish inside four hours on any attempt. This is
the "Still open" item of the 2026-10-18 entry, reached.

**Fix (PR #161, `6e32b84`).** `copy_upsert` takes
`skip_unchanged_ignoring`, and `run_sync` passes `("modified_at",)`: the
update fires only `WHERE ROW(target) IS DISTINCT FROM ROW(EXCLUDED)` over
every column but `modified_at`, which each store stamps for itself. A
retry now reads the rows a killed run wrote and skips them.

**Recovery.** Stopped the nightly, marked the 48 stale sync rows `failed`,
terminated the orphaned `INSERT` still running on the Pi (a killed
client's statement keeps going on the server), deployed the fix to `wivie`
and ran `cscan sync --incremental` under `flock` on
`reports/nightly/nightly.lock` as a transient unit. It finished `ok` in
**1h40m** (02:57 to 04:38 PT, 2026-11-17), 3,106,904 rows. `next_open` events then matched research exactly on
count, newest date and `cofire_count` sum. `touch` differed only by the
352 rows serving alone holds (BACKLOG, "Serving holds rows research does
not").

## `cscan sync` prunes what research deleted (since 2026-11-18)

Every sync, full or `--incremental`, now ends with a prune pass before the
`serving_config` write: `sync.prune_serving` deletes from serving the daily
`bars` and `indicators` at a key research holds a `bar_rejects` reject for
and no row of its own, and the live generation's superseded slot `events`.
Poller events and events a prediction, signal report, order intent or quote
references stay. The output gains one line, `pruned from serving:
indicators N, bars N, events N` (nightly prints it with a `nightly:`
prefix), and the `runs` row's `notes` carries the same counts. Expect
zeros on most nights. `cscan sync --no-prune` skips the pass. Tickers are
never pruned: a `tickers` row on serving only, like ORKA's, is still a hand
delete. Built from the 2026-11-17 comparison (BACKLOG, "Serving holds rows
research does not").

## 2026Q3's universe was evaluated 33 days late (2026-11-03)

**What happened.** ADR 014 says trade membership is re-evaluated every
quarter, on its own. No timer runs it: `monthly` is a no-op, and every
quarter in `universe` was evaluated by hand, the last full passes on
2026-08-01/02. Nobody ran 2026Q3 after it ended on 2026-09-30. From
2026-10-01 to 2026-11-03, every new event and the Pi's poll list used
2026-06-30 membership, because both read the latest evaluation on or before
the date.

**What it changed.** `cscan universe --quarter 2026Q3` on `wivie`, 08:22
PST, 20 s, 1,431 tickers. The trade universe went from 254 names to 198:
94 left and 38 entered. Watch went from 133 to 141. 91 of the 94 that left
failed the 200-day rule, and the raw bars agree: all 91 closed below their
own 200-session mean on 2026-09-30, by 9% on average. The S&P stayed 6%
above its own line, but only 41.6% of evaluated names were above theirs,
against 61.6% at 2026-06-30.

Inside the window, 1,915 of 20,365 `touch` events carried a stale
`in_trade` (1,396 true that are now false, 519 the reverse), and 1,820 of
19,319 for each backtest-written kind (`next_open`, `touch_30m`,
`touch_5m`).

**Fix.** `cscan events --lookback 35 --workers 3` re-stamped the `touch`
window: 3m26s, 21,168 rows written, 3,502 changed. Predictions are
unaffected, because the nightly scores every event whatever its membership
(`ANY_UNIVERSE`). The 2026-11-07 weekly backtest re-stamps the other three
kinds and 10 `touch` rows the re-run did not reproduce (BACKLOG, "Some
debounce slots hold two `touch` events"). The 13:15 nightly sync ships the
new `universe` rows and the changed events, and the poller reads 2026Q3
from its next session.

**Fixed the same day.** `cscan monthly` now runs the evaluation on the 1st
and re-stamps the events since the quarter's last day (owner's choice,
DECISIONS.md Open items). If a quarter is ever missing, this finds it:

```sql
SELECT max(as_of) FROM universe WHERE config_hash = '<live hash>';
```

## Two weekly refits never reached the Pi (2026-10-10 and 2026-10-24, found 2026-11-04)

**What happened.** `artifact.fetch` on the Pi skipped the download when its
local file carried the published row's `git_sha`. Nothing merged between
the 2026-10-03 and 2026-10-10 weeklies, or between 2026-10-17 and
2026-10-24, so each second refit published new weights under the same sha.
Serving got the new bytes and the Pi kept the old ones. `model_version` was
`adr175-<config>-<commit>`, so both fits of each pair wrote one name and
nothing showed the split. Every step reported `ok`.

**What it changed.** Counted on research, `predictions` by writer:

| week of | Pi rows | Pi's model | nightly rows | nightly's model |
|---|---|---|---|---|
| 2026-10-12 | 716 | 2026-10-03 refit | 2,100 | 2026-10-10 refit |
| 2026-10-26 | 570 | 2026-10-17 refit | 1,900 | 2026-10-24 refit |

All 1,286 Pi rows carry the version of a model they did not use. Their
numbers are what the site showed, from a model one week older, and they
stay as written (ADR 029, ADR 195). To attribute a row to its fit, take the
newest publish before its `created_at`, and for Pi-born rows (a `run_id`
research's `runs` does not hold) in those two weeks, the refit a week
before that.

**A second fault on the same path.** A truncated local file raised
`zipfile.BadZipFile`, which the parse's `except` did not name, so `cscan
predict --serving` would have failed on every pass until someone deleted
the file. It never happened.

**Fix.** `fetch` compares the bytes, which cannot match a different fit
and treat a truncated file as a mismatch. `model_version` ends in the fit
time, to the minute in UTC (`adr175-f183b0f5-<commit>-20261107T2051Z`), so
each refit has its own name, as ADR 029 and ADR 193 require. Test:
`test_refit_identity.py`. To check the Pi holds the published model:

```
md5sum data/model/predictor.npz                                   # on the Pi
SELECT md5(payload) FROM model_artifact WHERE config_hash = '<live hash>';
```

All three copies matched on 2026-11-04 (`1aecd33f`), the 2026-10-31 refit.

## Three companies held three months of history: HUBB, FISV, Q (repaired 2026-11-04)

**What happened.** HUBB, FISV and Q are in the committed seed from
2026-08-01, and each held daily bars only from 2026-08-12: 58, 51 and 59.
Yahoo serves 8,013 for HUBB and FISV, from 1995, and 257 for Q, from
2025-10-27. Why the first backfill missed them is not known. The nightly's
5-day window kept them current from 2026-08-12 and never reached further
back, and with under 280 bars none had indicators or events.

**Repair.** `cscan add-ticker HUBB,FISV,Q` on `wivie`, 02:09:30 to 02:18:49
PST, every step `ok` and the harness passing all five checks:

| ticker | daily bars | from | in trade | touch signals |
|---|---|---|---|---|
| FISV | 5,856 | 2003-07-28 | 22 of 67 quarters | 2,391 |
| HUBB | 5,854 | 2003-07-28 | 6 of 67 quarters | 2,388 |
| Q | 257 | 2025-10-27 | none | 0 |

Q stays without indicators until it reaches 280 sessions, about
2026-12-07. The 2026-11-07 weekly's finalize corrects `cofire_count`,
which a three-ticker backtest cannot.

**A second gap on the way to serving.** The incremental sync shipped whole
histories only for tickers serving held no rows for, and serving held
these three months of each. So it would have shipped events back to 2003
and kept three months of chart. `_backfill_tickers` now also ships a
ticker whose first daily row on serving is later than on research, both
read from the cutoff (0.2 s on research, 0.7 s on the Pi). On 2026-11-04
that listed only these three.

**Shipped and checked the same morning.** The 05:30 premarket's sync
(06:08:09 to 06:12:55 PST) took the three and SKYD whole. On serving,
HUBB and FISV start on 2003-07-28, SKYD on 2005-12-05 and Q on
2025-10-27, and bars and indicators match research row for row. Events
match for the two grains sync ships, `next_open` and `touch`. A raw
count differs (FISV 5,733 on research, 3,505 on serving) because
`touch_30m` and `touch_5m` stay on research by design, so compare by
`entry_kind`.

**Audit, the same day.** Every active ticker (1,472) against Yahoo's
daily history from 2005-10-01: apart from these three, only SKYD starts
more than 30 days late, and that is the symbol change in BACKLOG. 40 more
hold over 30 bars fewer than Yahoo from the same start, and `bar_rejects`
accounts for them: 28,244 `flat_zero_volume_bar` rejects, mostly the OTC
years before a US listing (FLUT, FER, FERG, AMCR, SW). The count matches
the gap to the bar for FER (2,472), FERG (2,078), AMCR (1,370) and ALM
(1,164). That is the reject rule working, not a gap.

To spot the next one, compare first rows across the two stores:

```sql
SELECT t.ticker, (SELECT min(x.ts)::date FROM bars x WHERE x.ticker = t.ticker
       AND x.interval = '1d' AND x.ts >= '1996-11-04') FROM tickers t;
```

## The notes and two renamed symbols removed (2026-11-04)

Owner's decisions that night (DECISIONS.md Open items, ADR 207). Each store
got the same SQL, in one transaction, after every row it removes was saved
as gzipped CSV on the same machine. Nothing ran on either store at the time.

**21 exchange-traded notes** (SOJC, TBB, CCZ and 18 more; BACKLOG). Removed
from `events` (with `path` by cascade), `indicators`, `bars`, `bars_live`,
`quotes_live`, `corporate_actions`, `earnings`, `shares_outstanding`,
`universe`, `fetch_ledger`, `bar_rejects` and `tickers`. On research that
was 145,296 events and 195,999 path rows, in 17 s; on serving 72,674
events, in 20 s. **Two rows stay on purpose:** CCZ's signal report (research
and serving) and order intent (serving) from the 2026-09-09 session. They
are poller records, permanent like the forward log, and hold no key to
`tickers`. Saved rows: `~/backups/notes-deletion-2026-11-04/` on `wivie`
(17.6 MB) and the Pi (11 MB).

**EQR and PSKY retired** (ADR 207). `cscan add-ticker SKYD` first, then:
every EQR and PSKY event deleted except those a prediction, signal report
or order intent references (22 and 30 kept on each store), all their
`universe` rows deleted, and `is_active = false`, `delisted_on = last_bar`
(2026-08-17 and 2026-10-16). Bars and indicators stay. Saved rows:
`~/backups/renames-2026-11-04/` on `wivie` (4.0 MB) and the Pi (2.1 MB).

The workstation copy got the same deletes without a saved copy, since
`wivie`'s covers the same rows. To put any of it back, load the CSV with
`\copy <table> FROM PROGRAM 'gunzip -c <file>' WITH CSV HEADER`, parents
(`tickers`) first.

**BKH retired for HZN (2026-12-02)**, same procedure. Black Hills merged
with NorthWestern and renamed itself Bright Horizon Energy (CIK 1130464
unchanged); it trades as HZN from 2026-11-24 and Yahoo moved the whole
history there. The premarket's only symptom was a "possibly delisted" line
per fetch step for BKH, six sessions before `stale_tickers` would have
named it. `cscan add-ticker HZN --ship` first (5,855 bars, 2,303 events, 7
predictions), then on each store: events not referenced by a prediction,
signal report, order intent, live quote or slot link deleted (18,222 on
research, 9,094 on serving; 35 kept on each), all `universe` rows deleted
(133 and 199), `is_active = false`, `delisted_on = 2026-11-23`. BKH was in
trade in none of its quarters, and HZN is in none either. Saved rows:
`~/backups/renames-2026-12-02/` on `wivie` and the Pi.

## When the nightly reports a stale ticker (since 2026-11-18)

**`stale_tickers:` lines in the nightly log, or a `runs` row with `job =
'stale_tickers'` whose `notes` count is not 0, mean an active ticker has no
daily bar in more than 10 sessions: check the CIK first, and if another
active ticker on it has current bars, treat it as a symbol change (ADR 207:
`cscan add-ticker` the new symbol, then retire the old one as EQR and PSKY
were above); otherwise confirm on Yahoo that it stopped trading and retire
it by hand as the ten were on 2026-11-17 (BACKLOG).** Nothing retires
automatically, because a long halt looks the same.

**An acquisition's last session trades several times its average volume**,
and Yahoo often adds one placeholder bar after it: volume 0, OHLC all equal
to the last close. Set `delisted_on` to the last real session, not the
placeholder, and delete the placeholder with its indicator row and any
unreferenced `next_open` event that entered on it. Done for ROKU and KVUE on
2026-11-28 (BACKLOG).

## When the nightly reports a listing finding (since 2026-12-15)

**`listing_check:` lines in the nightly log, or a `runs` row with `job =
'listing_check'` whose count is not 0, mean Yahoo lists an active ticker
as something the study does not assume it is.** Nothing changes on its
own. By kind:

- **`type`, an ETF outside `ETF_TICKERS`.** Check whether the stored
  history is the company or the fund: the first daily bar after a long gap,
  or a `first_bar` long after the company's delisting, marks the switch.
  CSRA (company history to 2018, ETF from 2026-08-12) kept the company and
  lost the ETF's rows; NFX and INFO stored only the fund. If the fund
  belongs in the study instead, add it to both lists (ADR 147, ADR 154).
- **`type`, a listed fund Yahoo calls `EQUITY`.** The fund list is wrong or
  the symbol changed hands. Check before editing either list.
- **`otc`.** The company left its exchange: SBNY after its 2023 failure.
  Retire it (the 2026-12-15 retirement kept SBNY's rows, by owner choice).
- **`no_quote`.** Yahoo has no current quote for the symbol. MSGS on
  2026-12-15 still had daily bars and no intraday data since its 2026-10-27
  split. Check the daily bars before acting; a quote gap alone retires
  nothing.

Retire by hand as in "When the nightly reports a stale ticker" above, saving
every deleted row first. A run that fails with `VendorDegraded` means Yahoo
answered under 90% of the symbols that night; the next chain retries.

## Dead tuples reclaimed with `VACUUM FULL` (2026-11-18)

**Why.** Five writers rewrote unchanged `events` rows on every run (fixed in
PR #170, BACKLOG "Unchanged `events` rows rewritten on every run"). Plain
`VACUUM` makes that space reusable inside the table but never returns it,
so `wivie` held 21.8M events in 22 GB against 13 GB for the same rows freshly
restored. Run once after the fix, between 02:02 and 03:17 PT, before the
05:30 premarket.

**How.** One `VACUUM (FULL, ANALYZE) <table>` per table, from a detached
script (`setsid nohup`) so a dropped SSH session cannot kill it. It holds an
ACCESS EXCLUSIVE lock per table, so on the Pi the site waits on any table it
reads: one request took 395 s while `indicators` was locked, then returned a
full page. Run it outside the session. It needs free disk about the size of
the table being rewritten. Never put a `SET` and the `VACUUM` in one `psql
-c`: psql sends them as one transaction and `VACUUM` refuses to run in one.
Pass settings through `PGOPTIONS` instead.

| store | before | after | time |
|---|---|---|---|
| Pi (serving) | 15 GB | 11 GB | 71 min, `events` 10 GB -> 7.6 GB in 58 min |
| `wivie` (research) | 31 GB | 22 GB | 10.5 min, `events` 22 GB -> 13 GB in 8 min |
| workstation | 23 GB | 22 GB | 7.8 min, the dead rows of that night's measurements |

The Pi's free space went from 23 GB to 26 GB. Its SD card is the slow
part: the same `events` rewrite took 8 min on `wivie`'s SSD.

**Second run, 2026-12-07.** `wivie`'s `events` had grown back to 17.8 GB
against 13.2 GB for the same rows freshly restored on the workstation that
morning, 4.6 GB in 19 days after PR #170. The table's update counters are
cumulative since the September restore, so they do not say which writer
did it. `wivie`, 11:52 to 12:04 PT on a Monday with no job running: 27 GB
to 22 GB, `events` 8m03s, `bars` 33 s, `path` 68 s, `indicators` 41 s,
then a database-wide `VACUUM (ANALYZE)`.

The Pi ran right after that day's nightly, not overnight. The Pi cannot
read `wivie`'s `runs` and `wivie`'s key cannot log in to the Pi, so a
watcher on the workstation, which reaches both, polled `systemctl
is-active capitalscan-nightly.service` on `wivie` once a minute. When it
went from active to inactive (13:52:41 PT, sync `ok` in 4m32s) the watcher
started a transient `systemd-run` unit on the Pi. It started the service
before stopping that unit's 01:00 fallback timer, because a transient
service with no timer and no job can be unloaded. 13:52:44 to 15:15:21
PT, 82m37s: `events` 8238 MB to 7599 MB in 56 min, `indicators` 1922 MB to
1872 MB, `bars` 1223 MB to 1197 MB, about 0.7 GB in all, and the database
still reads 11 GB. The site answered 200 in 0.7 s afterwards. The Pi
grew 0.7 GB of dead space in the 19 days since the first run, against
4.6 GB on `wivie`.

**No scheduled `VACUUM` or `VACUUM FULL` (owner, 2026-12-08).** The
bloat on `wivie` comes from the weekly finalize, which rewrites
`cofire_count` on every event of a rebuilt ticker's groups in one
statement: 5,893,689 rows on 2026-11-28 and 6,080,143 on 12-05, against
409,116 on 11-22. Autovacuum already cleans up right after it. Its log
(`/var/log/postgresql`) has it starting seconds after finalize ended:
on 11-28 it scanned all of `events` in 12m17s and removed 742,430 dead
rows; on 12-05 it ran 10m56s and removed 2,216,378. A scheduled `VACUUM`
would repeat that work. A weekly `VACUUM FULL` would hand back about 4.6 GB
that the next rebuild week takes again, since Postgres reuses the free
space inside a table first. Each run would also lock `events` for 8 minutes
on `wivie`, and on the Pi for about 56 minutes, during which the site
waits. So run `VACUUM FULL` by hand after an unusual one-off rewrite, as on
11-18 and 12-07. Research `events` keeps the default 20% trigger, which
fires within seconds of each finalize. CLAUDE.md said it had an absolute
threshold until this date.

**Docker Desktop's disk file does not shrink on its own.** On the
workstation, `docker_data.vhdx` is not sparse, so the space freed inside
the container stays allocated on Windows, and `VACUUM FULL` grows the file
while it writes the new copies (78.6 GB to 94.2 GB). To reclaim it:

1. Trim inside Docker's VM: `docker run --rm --privileged --pid=host
   alpine:3.20 nsenter -t 1 -m -- fstrim -av`.
2. `docker desktop stop`, then `wsl --shutdown`.
3. From an elevated prompt, `diskpart` with `select vdisk
   file="%LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx"`, `attach vdisk
   readonly`, `compact vdisk`, `detach vdisk`. About a minute here.
4. `docker desktop start`. Both containers carry `unless-stopped` and come
   back on their own.

Done 2026-11-18 after dropping `capitalscan_ws_old`: 94.2 GB down to
48.5 GB, holding `capitalscan` (22 GB) and `capitalscan_hist` (16 GB).
Again 2026-12-08, after dropping the fourth refresh's `capitalscan_ws_old`
once SITM was settled: 79.7 GB down to 48.5 GB. The `Start-Process -Verb
RunAs` launch of `diskpart /s` raised one UAC prompt.

## Restoring from the Pi backup (ADR 206)

`cscan backup` leaves two files a day in `~/backups/capitalscan` on the Pi,
`capitalscan-daily-<date>.dump` and `capitalscan-daily-<date>-hourly.csv.gz`,
plus a `weekly` pair on Sundays. The job's key cannot read them back (the
gate allows no download), so fetch with the Pi's own login:

```
scp darischen@192.168.1.30:backups/capitalscan/capitalscan-daily-<date>.dump .
pg_restore --list capitalscan-daily-<date>.dump          # what is inside
```

Into a database rebuilt from code and public data, where these tables are
empty: `pg_restore --data-only --disable-triggers -d capitalscan <dump>`,
then the hourly bars:

```
\copy bars FROM PROGRAM 'gunzip -c capitalscan-daily-<date>-hourly.csv.gz' WITH (FORMAT csv, HEADER)
```

Into a database that still holds rows, restore into a scratch database
first and copy across what is missing: `pg_restore --data-only` into a
populated table fails that table at the first duplicate key. Advance each table's
sequence past its max id afterwards (CLAUDE.md, ADR 158).

**Drilled on the first copy, 2026-11-04.** Restored on the Pi into a scratch
database (`createdb`, `pg_restore --no-owner --no-privileges`, `dropdb`
afterwards): all seven tables matched research row for row (52,948
predictions, 14,496 outcomes, 14,193 signal reports, 65 poller sessions,
6,606 runs, 1,926 order intents), and the hourly file held all 2,696,165
bars. Repeat the drill after any change to `jobs/backup.py`.

Check the latest copy: `cscan system-status` shows the `backup` job's last
run, and `SELECT notes FROM runs WHERE job = 'backup' ORDER BY started_at DESC
LIMIT 1` names the sizes that arrived.

## The split repair divided EMBJ by 4 nine times (2026-11-21)

**Symptom.** The 2026-11-21 weekly failed twice at the same row:
`numeric field overflow ... COPY _copy_events, line 170965, column
fwd_ret_1d: "inf"`, and systemd kept retrying it every 15 minutes.

**Cause.** EMBJ split 4-for-1 on 2026-11-16 and Yahoo never adjusted it.
`reconcile_daily_splits` correctly read the series as unadjusted and divided
every pre-split row by 4. The next nightly re-fetched its 5-day window,
which put 2026-11-13 back at the unadjusted 78.73, so the check read
"unadjusted" again and divided twenty years by 4 again. `bar_rejects` holds
9 `vendor_split_unadjusted` rows for it, 2026-11-16 to 2026-11-19, and
4^9 = 262,144: 2025's ~$61 closes were stored as 0.0002 and 2020's as
0.0000. It stopped only when 11-13 left the re-fetch window. The docstring
called the repair idempotent.

**A second fault in the same week.** SNDK (8-for-1, recorded 2026-11-20):
Yahoo did adjust, but only the re-fetched window came back adjusted, so
`bars` held 885.01 on 2026-11-13 and 101.14 on 2026-11-16, a fake 89%
crash. The repair compares only the two bars beside the ex-date, and both
were fresh. This is AVB's 2026-08-17 failure again.

**Fix.** `back_adjust_fresh_rows` rewrites only pre-split rows the current
run wrote, so no stored row is divided twice. `refetch_history_for_new_splits`
re-fetches a ticker's whole daily history the first time a split appears
(ledger: `bar_rejects.rule = 'split_history_refetched'`), so every row is on
one vendor state before the repair looks. `validate_bars` rejects any
non-positive price (`non_positive_price`), and a repair that would round a
price to 0 is refused (`split_adjust_non_positive`).

**Data repair.** `cscan add-ticker EMBJ,SNDK` on `wivie` re-fetched both
histories and rebuilt indicators, events and paths. Then the weekly restarted.

## SITM's split re-fetch returned one row and was logged done (2026-12-07)

**Symptom.** Found 2026-12-08 while verifying a workstation refresh: the
13:15 nightly on 2026-12-07 had deleted 831 of SITM's historical
`next_open` events (2019-2025) and the sync pruned them from serving.
Behind that, SITM's daily bars read 424.31 on 12-04 and 130.09 on 12-07:
a 3-for-1 split, ex 2026-12-07, never applied to stored history.

**Cause, a chain of four.**

1. Yahoo was degraded that day: 86 tickers lacked the 12-07 bar on the
   nightly's first pass, and the 05:30 premarket had rejected SITM's 12-04
   bar as half-adjusted (`close_outside_range`, close 141.44 against a
   423-449 range).
2. `refetch_history_for_new_splits` asked for SITM's history from
   2019-11-20, got **1 row of 1,770**, and wrote the `split_history_refetched`
   ledger row anyway. Only an empty re-fetch was retried.
3. `reconcile_daily_splits` read 424.31 then 130.09 as `unresolved`: 8.7%
   off the ratio against `SPLIT_STATE_TOLERANCE` 0.08, because SITM really
   fell 8% that day. It only rewrites rows the current run fetched, so it
   could not have fixed it either way.
4. The ledger row put SITM in `history_rewritten`, and `_rebuild_history`
   rebuilt it on the unadjusted series.

**What the rebuild wrote, on research and serving.** Bands of
271/416/561 against a 130.09 close; a 12-07 `bb_lower_touch` (touch level
368.71), scored into the forward log at `p_touch_3` 0.885 (prediction
1882834); a market cap tripled in every quarter (post-split shares times
unadjusted prices), which put SITM in the trade universe from 2025-09-30;
`fwd_ret_1d` -0.6934 on the 12-04 event for a real -0.0802; and, because
its backtest ran `cosmetic=False` while the weekly runs `True`,
`drop_unreproduced_events` deleted all 2,493 weekly-priced rows for a
ticker in neither universe.

**A second victim, older.** The re-fetch backlog run of 2026-11-23 got 90
of 2,811 rows for MSGS (1.328, ex 2026-10-27), because Yahoo's MSGS series
starts 2026-07-17. The 90 rows came back adjusted and the older ones did
not: a fake 23% fall on 2026-07-17 (387.41 to 298.85), still in `bars`.
MSGS is in neither universe and its 8 predictions since are cosmetic, so
the damage is display only. No re-fetch can repair it; it needs the
pre-2026-07-17 rows divided by 1.328 by hand (BACKLOG).

**Fix (PR #209, 2026-12-08).**

- `refetch_is_complete`: a re-fetch must return 95% of the stored rows
  over its window. Short of that it writes nothing, logs
  `split_history_refetch_incomplete`, and retries next run. Of the 15
  re-fetches logged, the 13 good ones covered 99.8% or more; SITM and MSGS
  covered 0.1% and 3.2%.
- `split_quarantine`: a ticker with a recent split whose re-fetch has not
  completed, or whose closes across the ex-date still read closer to the
  ratio than to 1 (`split_looks_unapplied`), is held back by the nightly:
  no indicators, events, next-open backtest, path, labels or rebuild. With
  no t-1 indicator row the poller skips it as a stale band (ADR 202), and
  with no labels `outcomes` cannot resolve it. A `split_quarantine` row in
  `runs` names each held ticker and why. Run against the pre-repair copy,
  it held exactly SITM; on `wivie`'s 16 splits of the last 120 days it
  holds none.
- `add-ticker` refuses to rebuild a held ticker.
- `_rebuild_history` backtests `cosmetic=True`, the weekly's scope, which
  also rewrites every `fwd_ret_*d` the NULL-only nightly fill would keep.

**Data repair, 2026-12-08 01:22 PT.** `cscan add-ticker SITM --ship` on
`wivie` under the nightly lock (5 min): 1,770 adjusted bars, bands
121.72/142.98/164.23 on 12-07, 0 of 28 quarters in trade, shipped to
serving. Then `fwd_ret_1d` on event 367440418 set back to NULL by hand.
Left for the owner: prediction 1882834 and its event 389590933, which
stays because the prediction references it (ADR 210's EMBJ case), and the
cosmetic rows the weekly of 2026-12-12 re-prices. All settled the same
evening; see the next section.

## Every stored daily close checked against Yahoo (2026-12-08)

**Why.** SITM and MSGS each held a history on two price scales, and nothing
in the pipeline compares stored history with the vendor's whole series. The
owner asked for every case, not those two.

**How.** Read-only, on `wivie`, 19:31 to 19:38 PT: `yahoo.fetch_bars_daily`
for all 1,462 tickers with daily bars, in batches of 100, from each batch's
earliest stored bar to today. An end date of today bypasses the fetch cache
(ADR 202), so `data/cache` was neither read nor written. Yahoo returned
1,457 tickers and 6,360,510 rows. Each stored close was then divided by
Yahoo's close for the same session. Both are split-adjusted closes, so a
sound history reads 1.0000 on every session, and a run of sessions at one
ratio off 1.0 is a history on two scales. The scripts and the fetched
parquet are in `~/split_scan` on `wivie`.

| 6,116,573 stored daily rows | rows |
|---|---|
| within 0.3% of Yahoo | 6,028,621 |
| 0.3% to 1% off | 1 |
| more than 1% off | 8,532 |
| no Yahoo row for that session | 79,419 |

- **More than 1% off: three tickers.** EMBJ (5,850 rows at 0.2500, 2003 to
  2026-11-13) and LBRDA (2,681 rows at 0.9372, 2014 to 2025-07-03) are on
  the vendor's side: Yahoo now serves EMBJ's 4-for-1 of 2026-11-16 and
  LBRDA's 1.067 of 2025-07 unadjusted (EMBJ 78.73 on 11-13, then 18.90),
  and `bars` holds both adjusted (19.68 on 11-13, 18.77 on 11-16), which is
  correct. The third is AVB's one row, the only session Yahoo still serves
  for it.
- **No Yahoo row: 25 tickers**, not counting one session each on CBSH and
  EMBJ. Nineteen are delisted names Yahoo keeps as a stub or not at all,
  AVB among them. AES, TECH, VAL and BNT stopped trading between
  11-30 and 12-04 and are still active; CSRA holds two companies (BACKLOG,
  both). MSGS's vendor series starts 2026-07-17. For these, every one-day
  move of 12% or more since 2025 was compared with the ticker's recorded
  split ratios and with its volume change. Two matched a ratio, with volume
  moving by the same factor: MSGS and AVB, both on 2026-07-17. The rest
  moved on news, volume up to 31x.
- **Hourly, as a second check.** Across 424,809 ticker-sessions, the
  hourly session high sat over 15% from the daily high on 35. SBNY and
  `^VIX` hold 32 of them, vendor noise on a defunct bank and an index. The
  other three are SITM's 2026-11-27 and one bad bar each on FTNT 2025-08-07
  and SWKS 2025-02-06 (BACKLOG).

**Three split cases, all repaired.**

| ticker | rows | split | how | what it did |
|---|---|---|---|---|
| MSGS | 2,720 daily before 2026-07-17 | 1.328, ex 2026-10-27 | the 11-23 re-fetch got 90 of 2,811 rows | fake 23% fall on 07-17, and indicators from 07-17 to 11-23 still on the old scale, so the close sat below the bands on nearly every bar: 100 events in August, 28 after |
| AVB | 5,222 daily and 3,389 hourly before 2026-07-17 | 2.793, ex 2026-08-17 | an 08-27 fetch rewrote 07-17 onward and nothing older, though `refetch_history_for_new_splits` calls AVB "repaired by hand" | fake 65% fall on 07-17; market cap $87.4B at 2024-12-31 for a real $31.3B |
| SITM | 1 hourly bar, 2026-11-27 12:30 ET | 3, ex 2026-12-07 | the 12-08 re-fetch did not return the half day's last bar, and `hourly_split_repair` left the day (high read 3.0, low 1.0) | 415.99 against a daily high of 138.66, read by the backtest and paths |

**Repair, 19:51 to 20:11 PT, under the nightly lock.** One transaction,
`runs.job = 'split_seam_repair'`: prices before 2026-07-17 divided by the
ratio and daily volume multiplied, as `back_adjust_daily` does, with hourly
volume left as `hourly_split_repair` leaves it; SITM's bar divided by 3.
Each ticker got a `bar_rejects` row, rule `split_seam_hand_repaired`, with
the ratio, row counts and cause. Then `cscan add-ticker MSGS,SITM --ship`,
which also put back SITM's display history now that the rebuild runs at the
weekly's scope: 984 events per entry kind from 2019-12-23, against 154
`next_open` rows after the first repair. AVB is delisted, so it was rebuilt
without `add-ticker`, which would have re-fetched Yahoo's one AVB row: a
script ran `_rebuild_history` and `run_ticker_sync`. The harness passed and
24 events that only the seam produced were deleted.

**Verified afterwards.** No 2026 move in MSGS or AVB matches a split ratio.
Their closes sit a median 1% to 5% from the 20-day mean in every month, and
their hourly bars agree with the daily range on every session. AVB's market
cap reads $31.3B at 2024-12-31 and $26.8B at 2026-06-30; MSGS's 2026-09-30
reads $9.8B, down from an inflated $13.0B. Serving holds the repaired rows.

**Forward log (ADR 210).** Excluded with `split_corrupt_bars`: 1882834
(SITM, in population); MSGS 925431, 1778107, 1806990 and 1891800, scored
on or after the 10-27 ex-date; and AVB 32317, 70934, 32318, 70935, 32319
and 70936, scored 08-17 to 08-19. The ten MSGS and AVB rows are cosmetic
and unresolved, like SNDK's four in the precedent. MSGS's 37 earlier
predictions were scored on a single-scale history and stay.
`forward_log_exclusions` holds 61 rows; the next nightly's sync carries
them to serving.

**A hand repair now needs a ledger row.** `split_quarantine` holds a
ticker whose split of the last 120 days has no `split_history_refetched`
row, and a vendor that serves a short history never completes that
re-fetch: AVB's rebuild script printed exactly that hold. After
back-adjusting an active ticker by hand, write the ledger row with the hand
repair named in its payload, or the nightly holds the ticker back until the
split is 120 days old. MSGS already had one from 11-23.

## The monthly vendor audit (since 2026-12-09, ADR 216)

**What runs.** `capitalscan-vendor-audit.timer` on `wivie`, the first
Sunday of each month at 03:00 PT, runs `cscan vendor-audit` under
`nightly.lock`. It writes `reports/vendor_audit/<date>.md`, with
`<date>-spans.csv` and `<date>-seams.csv` beside it, and one `runs` row
(`job = 'vendor_audit'`) whose `notes` lead with what needs a look. It
sends one notification through the configured channels when anything does.
It writes nothing else.

**Reading the report, top down.**

- **Spans that need a look.** Either stored rows that lack a split, which
  the 2026-12-08 repair above fixes (divide prices before the seam by the
  ratio, multiply daily volume, write the ledger row), or an unexplained
  difference of two days or more. A symbol reused by another company, as
  CSRA's is, reads as unexplained.
- **Seams in rows Yahoo does not serve.** A one-day step the size of a
  split recorded on or after it. The volume should step by about the same
  factor (MSGS 1.33 against 1.328). A real crash on a ticker with a later
  split can read the same way, so check the news and the hourly bars
  before repairing.
- **Yahoo's side.** No action. EMBJ and LBRDA since 2026-12-08, left as
  they are by the owner. If either leaves this list, someone re-fetched it
  onto Yahoo's unadjusted scale: check its closes across the ex-date.
- **One-day differences** and **Not served by Yahoo** are information.
  Yahoo drops a delisted ticker's history over time, and those rows then
  fall to the seam check.

**Run it by hand** on `wivie`, under the lock:
`flock reports/nightly/nightly.lock .venv/bin/cscan vendor-audit --no-notify`.
`--tickers A,B` audits a few names and skips the 95% coverage floor, which
one delisted name breaks: AVB and MSGS took six tickers to 67%.

**Exit 1 means a degraded vendor day**, never a finding: Yahoo answered
under 95% of stored closes, so no report was written. The unit retries an
hour later, four starts a day.

**The baseline, from the first full run (2026-12-09, by hand, 7m31s).**
Compare each month against it.

- **0 findings.** The seam check read all 79,419 stored closes Yahoo does
  not serve and matched nothing, the day after MSGS and AVB were repaired.
  The full universe adds no noise to the six-ticker test.
- **8,532 closes off by more than 1%, all explained.** They are exactly
  the three Yahoo's-side spans: AVB 1 + EMBJ 5,850 + LBRDA 2,681. A month
  with more off rows than its spans hold has a new difference.
- **Six tickers not served:** AET, BMS, MOLX, PSKY, SCG, TLAB. PSKY is the
  symbol retired for SKYD on 2026-11-04 (ADR 207).
- **Coverage 98.7%** (6,038,599 of 6,118,018), 3.7 points above the
  floor. Each delisted history Yahoo drops spends some of that.

A clean section writes its CSV with the header and no rows. The first run
wrote a one-byte seams file, fixed the same day.

## The 5-minute capture (since 2026-12-13, ADR 218)

**What runs.** A `bars_5m` step in every nightly chain, after `bars_hourly`,
on a trading day. It fetches Yahoo's 5-minute bars for every active ticker
into `bars_5m` on `wivie`, the only copy, **for the session before the last
closed one** (since 2026-12-16): the 13:15 PT chain fetches the previous
session, whose volume Yahoo has settled. Yahoo keeps 60 days and no
longer, so a session missed for that long is gone. Each run writes one
`runs` row (`job = 'bars_5m'`). Its `notes` say either `skipped: all N
ticker(s) hold <session> through 15:55 ET`, which is what the 19:00 and
05:30 chains should say, or how many bars it wrote and from when, and then
the tickers Yahoo returned nothing for and any whose stored bars end before
Yahoo's window ("sessions past Yahoo's window": a permanent gap).

**A failure never stops the nightly.** It prints `warn 5-minute capture
skipped` and the chain goes on. The next run starts from each ticker's
latest stored bar, so nothing is lost while the gap stays under 59 days.

**Run it by hand** on `wivie`, under the lock:
`flock reports/nightly/nightly.lock .venv/bin/cscan bars --5m`. On an empty
table this is the backfill: every ticker's 59 days.

**Reading it on today's scale.** Prices are stored as Yahoo served them on
`fetched_on`, split-adjusted through that day, and volume as traded.
`core.bars_5m.to_current_scale` applies every split since. In SQL:

```sql
SELECT b.ticker, b.ts,
       b.close / coalesce((SELECT exp(sum(ln(c.ratio))) FROM corporate_actions c
                           WHERE c.ticker = b.ticker AND c.action_type = 'split'
                             AND c.ratio > 0 AND c.ex_date > b.fetched_on), 1) AS close_now,
       b.volume * coalesce((SELECT exp(sum(ln(c.ratio))) FROM corporate_actions c
                            WHERE c.ticker = b.ticker AND c.action_type = 'split'
                              AND c.ratio > 0
                              AND c.ex_date > (b.ts AT TIME ZONE 'America/New_York')::date), 1)
         AS volume_now
FROM bars_5m b
WHERE b.ticker = 'AAPL' AND b.ts >= '2026-12-01';
```

**Rejects** land in `bar_rejects` with `"interval": "5m"` in the payload.
`bars_5m_split_unmatched` is a backfilled day before a split whose high and
low matched no factor against the stored daily bar, and
`bars_5m_daily_range_escape` a day more than 50% outside it.

**Not copied anywhere.** `cscan sync` and `cscan backup` never name the
table, and the workstation refresh restores it empty. Query it on `wivie`.

**The backfill, 2026-12-13** (by hand, `cscan bars --5m`, 05:24 to 05:49
PST, before the migration's first nightly):

- 4,474,645 bars for 1,440 of 1,441 active tickers, 41 sessions from
  2026-10-15 to 2026-12-11. 672 MB: 537 MB of rows and 135 MB of primary
  key, 157 bytes a row.
- **SBNY returned nothing**, and nine tickers stop before Friday's last
  bar: AES, BNT, TECH and VAL (stopped trading, BACKLOG), CSRA (two
  companies, BACKLOG), MSGS (nothing after 2026-10-26), OGN (nothing on
  12-11), and GJS and NFX (thin, last bar 09:45). Each run asks for these
  ten again, from where each stops. The second run, minutes later, took 26
  s for them and called the other 1,431 complete. Retiring the stopped
  tickers ends it.
- 8 rejects, all `flat_zero_volume_bar` (AES, ASR, BBDO, GJS, PAYP). No
  split day went unmatched: every split in the window (MSGS, SCCO, SOXX,
  EMBJ, SNDK, CBSH, SITM) settled on a factor.
- `^VIX` carries 25 bars on Thanksgiving, 2026-11-26: Cboe computes it
  while the stock market is shut. The one date not in `trading_days`.

**Provisional volume in the first two nightly sessions (2026-12-14 and
12-15, repaired 2026-12-16).** Until the fix, the 13:15 chain fetched each
session 24 minutes after its close, before Yahoo's volume was final. 27,122
of 220,574 bars carried inflated volume, the two sessions' totals 25.6%
and 26.6% high, NVDA's 1.29B and 1.98B shares against 306M and 255M.
Prices matched to the stored precision. Found by comparing each session's
5-minute volume with its daily bar: on settled sessions 1.3% to 4.5% of
tickers sum past 1.2x, on these two 28.5% and 28.7%. Yahoo served the
corrected bars 12.5 hours after the close. ADR 218, amended.

The repair, 01:50 PST under the lock: the delete of the 220,582 rows,
`cscan bars --5m` (4m45s, 220,574 rows), then `VACUUM (PARALLEL 0,
ANALYZE) bars_5m`. A CSV of the deleted rows, taken first, was dropped the
same morning: the rows held bad volume (owner). GJS, retired 12-14 with
its data kept, needed `cscan bars --5m --tickers GJS`: 7 of its 8 rows came
back. Yahoo no longer serves the eighth (12-14 09:45, zero volume), which
existed only in the provisional data. After the repair, AAPL, MSFT,
NVDA, SPY and TSLA matched a fresh Yahoo read bar for bar, and 3.4% of
tickers summed past 1.2x on both sessions.

**The check, any time:**

```sql
WITH m AS (SELECT ticker, (ts AT TIME ZONE 'America/New_York')::date AS d, sum(volume) AS v5
           FROM bars_5m WHERE ts >= now() - interval '10 days' GROUP BY 1, 2)
SELECT m.d, count(*) AS tickers,
       round(avg((m.v5 > 1.2 * b.volume)::int)::numeric, 3) AS share_over_120pct
FROM m JOIN bars b ON b.ticker = m.ticker AND b.interval = '1d'
                  AND (b.ts AT TIME ZONE 'UTC')::date = m.d
WHERE b.volume > 0
GROUP BY 1 ORDER BY 1;
```

A settled session reads 0.01 to 0.05, and one near 0.3 holds provisional
volume. **Join the daily bar on its UTC date.** `bars.ts` for a daily bar
sits at midnight UTC, so its ET date is the day before, and an ET join
compares each session with the wrong day. The first look at this made that
mistake and read a broken comparison as noisy data.

## The premarket sync sat in the events prune for four hours (2026-11-23)

**What happened.** The 05:30 PT premarket ran every step `ok` through
`outcomes` by 05:55 and started `sync`. The upserts finished by about 06:38.
The prune's events DELETE then ran until `RuntimeMaxSec=105min` stopped the
unit at 07:15. The client died and the statement did not: at 10:45 it was
still running on the Pi, four hours in, CPU-bound and blocking nothing (the
poller wrote normally all session). `serving_config` was never written,
which left serving at the generation it already served.

**Root cause.** `PRUNE_EVENTS_SQL` (since 2026-11-18) tested each candidate
event with `NOT EXISTS (SELECT 1 FROM k ...)` against the whole bound key
list. Postgres estimates an `unnest` of bound arrays at a few rows, so it
planned that as a nested loop over the list. Measured on the Pi: 20k keys,
200,048,020 comparisons, 136 s. Normal nights carry a few hundred keys and
never showed it. The 2026-11-22 weekly, the first since the prune shipped,
rewrote 212k `next_open` and `touch` slots, about 4 h of comparisons.

**Fix.** The key list is grouped once per slot with its types in an array,
and the type test is `e.signal_type <> ALL (s.types)`: one index probe per
slot. 18 s for the same 20k keys on the Pi. On 3,000 slots built to have
candidates, the old and new statements selected the same 408 ids, none
different. `test_the_events_delete_never_anti_joins_the_key_list` pins it.

**Nothing was corrupted.** The prune runs in its own serving transaction,
so the cancel rolled it back whole. Every step before `sync` was `ok`, the
upserts had committed, and `cscan sync` skips unchanged rows (PR #161), so
the next run re-reads them cheaply from the same `_events_modified_since`
line. Recovery: `pg_cancel_backend` on the orphan, the stale `sync` row
marked `failed`.

**The rule.** A statement fed a bound array gets a planner estimate of a
few rows whatever the array holds. Never correlate a subquery against one;
aggregate it into the join instead. And a killed sync leaves its last
statement running on the Pi: check `pg_stat_activity` there after any
timeout, as on 2026-11-17.

## The post-weekly sync re-shipped 5.9M events for a count (2026-11-29)

The 13:15 PT nightly on 2026-11-29 spent four hours in `sync` and systemd
killed it at `RuntimeMaxSec=4h` (17:15). The 17:30 retry sat in the same
step, one `INSERT INTO events` on the Pi reading from disk for over an hour.
Nothing was blocked. A normal sync is 3.5 minutes.

Cause: the 2026-11-28 weekly's `finalize_cofire` moved `cofire_count` on
5,893,689 events, after the 2026-11-23 split repairs changed MNST, APH and
CTVA history. The `modified_at` trigger stamped every one, and the
incremental sync re-ships stamped rows. ADR 211 moves the count serving
reads into `event_cofire` (~44k rows) and has the trigger ignore the events
column.

Recovery, by hand: `sudo systemctl stop capitalscan-nightly`, end the Pi's
orphaned insert with `pg_terminate_backend`, mark the two `running` sync
rows `failed`, then run the sync with no cap and the nightly lock held so
the 05:30 premarket run exits at its flock instead of overlapping:

    sudo systemd-run --unit=capitalscan-manual-sync --uid=daris --gid=daris \
      --working-directory=/home/daris/CapitalScan -E HOME=/home/daris \
      /usr/bin/flock -n reports/nightly/nightly.lock \
      /home/daris/CapitalScan/.venv/bin/cscan sync --incremental

**Check `weekly: finalize — cofire_count written on N rows` in the weekly
journal before Saturday's nightly.** Before ADR 211 is deployed, anything
over about a million rows will not fit the nightly's cap.
**Outcome (2026-11-30 01:15 PT).** The first manual sync (20:54) ran
10m, 15m, then 39+ minutes per 500k-row `events` chunk, slowing as its
rewrites filled the Pi's cache. It was stopped at 22:40 after 3 chunks,
which stayed committed. PR #191 then made the unchanged-row check on
`events` ignore `cofire_count` (`sync._skip_compare`): serving's `events`
has ten indexes and the restamped `modified_at` is one of them, so every
rewrite was a non-HOT update into all ten. The ADR 211 chain ran on
`wivie` under the nightly lock: `db migrate` (both stores) 22:41,
`backtest --phase finalize` 1m30s (0 counts moved, 33,011 `event_cofire`
rows), `add-ticker CRSR --ship` 4m43s, and `sync --incremental` 2h28m,
22:47 to 01:15, 3,182,440 rows (`events` 2,964,572 in 6 chunks of 13 to
22 minutes, flat instead of growing). Serving's sequences were all at or
above max(id) afterwards and `serving_config` was unchanged.

**The sync's RSS peaked at 5.9 GB on `wivie`'s 7.8 GB**, with 1.8 GB in
swap, when it read a 500k-row chunk of `events`' 85 columns. It dropped to
2.7 GB within 30 seconds. Nothing was killed, but a wider table or a
bigger chunk would be. `_CHUNK_ROWS` is the lever.

**`_CHUNK_ROWS` is 100k since 2026-11-30** (was 500k), so each chunk
commits on its own at a fifth of that peak. A rerun still reads from the
top, but rows already shipped are compared and skipped, not rewritten.

## The site reads through `capscan_ro` (since 2026-11-30)

The Pi's web app read serving as `capscan`, the read-write owner, and the
header said so ("read-write role"). Nothing in `web/` writes except
`lib/tickerRequest.ts`, which has its own `capscan_requests` pool, so the
main pool moved to a read-only role at 07:36 PT.

- `capscan` has no CREATEROLE on serving, so `cscan db grant-readonly`
  cannot run there. The role was made as `postgres` from
  `jobs/roles.grant_statements`, plus
  `ALTER DEFAULT PRIVILEGES FOR ROLE capscan IN SCHEMA public GRANT SELECT
  ON TABLES TO capscan_ro`. Without the `FOR ROLE`, the default applies to
  tables `postgres` creates, and a later migration's table would be
  unreadable to the site.
- `DATABASE_URL_MCP` in the Pi's `.env.local` names it. `lib/db.ts` reads
  that first. The poller and `cscan` on the Pi still use
  `DATABASE_URL_RESEARCH` as `capscan`.
- Verified before the switch with a second `next start` on port 3001:
  every page matched the live one, and the role was refused on INSERT,
  UPDATE and CREATE TABLE.

**A new page that needs to write fails with `permission denied`.** Give it
its own role and pool, the way ADR 212 did, rather than moving the main
pool back.

## Ticker requests from the site (ADR 212, since 2026-11-30)

Search offers "Request this ticker" for a symbol it does not track. The
popup sends a password; the server checks it, queues the symbol in
serving's `ticker_requests`, and `wivie` builds it within a few minutes.

**Moving parts:**

| where | what |
|---|---|
| Pi, `.env.local` | `TICKER_REQUEST_PASSWORD_HASH` (scrypt, never the password) and `DATABASE_URL_REQUESTS` |
| Pi, Postgres | role `capscan_requests`: `CONNECT`, `USAGE` on `public`, `SELECT, INSERT` on `ticker_requests`, `USAGE` on its id sequence. Nothing else |
| `wivie`, systemd | `capitalscan-ticker-requests.timer`, every two minutes, `flock -n -E 0` on the nightly lock |

**Set up, once, on the Pi** (as `postgres`; the role password is generated
and goes only into `.env.local`):

    sudo -u postgres psql -d capitalscan_serving <<'SQL'
    CREATE ROLE capscan_requests LOGIN PASSWORD '<generated>';
    GRANT CONNECT ON DATABASE capitalscan_serving TO capscan_requests;
    GRANT USAGE ON SCHEMA public TO capscan_requests;
    GRANT SELECT, INSERT ON ticker_requests TO capscan_requests;
    GRANT USAGE ON SEQUENCE ticker_requests_id_seq TO capscan_requests;
    SQL

Then `node web/scripts/hash-request-password.mjs` with the password on
stdin prints the hash line. Restart `capitalscan-web` after either value
changes; the app reads them at start. On `wivie`, `sudo
scripts/systemd/install.sh` installs the timer with the others.

**Changing the password** is only a new hash and a web restart. Nothing
else stores it.

**Funds need `gh` logged in on `wivie`** (ADR 212 amendment). A requested
fund opens a PR from `wivie` with `git push` and `gh pr create`, so
`gh auth status` must pass there for `daris`, and `gh auth setup-git` lets
`git push` use the same token. With the token invalid, a fund request is
`failed` with "Could not open the approval request". Companies are
unaffected.

**After merging a fund PR**, pull `wivie` and the Pi with no job running
(the split-brain rule). The request is `pending` reading "Approved" until
then, and the next tick after the pull builds it with `--etf --ship`.

**Reading the queue:**

    SELECT symbol, status, requested_at, finished_at, left(detail, 80)
    FROM ticker_requests ORDER BY requested_at DESC LIMIT 10;

`journalctl -u capitalscan-ticker-requests` on `wivie` shows each tick. A
`pending` row during a nightly is expected: the tick skips while the lock
is held. A `running` row older than two hours is failed by the next tick
(the worker died); request it again.

## A history fetch checks itself against `bars` (since 2026-12-21)

**What changed.** Any `run_bars_daily` window longer than 120 days
(`add-ticker`, `bars --daily --lookback` past 120, the backfill) starts at
each ticker's first stored bar if that is older, compares Yahoo's closes
with the stored ones, and only then writes (`ingest.guard_history_write`).
The nightly's few days are unchanged.

**Two lines it can print, and what each means:**

- `kept EMBJ 2003-08-15 to 2026-11-13, 5,850 rows at 0.2500: Yahoo lacks
  the 4 split of 2026-11-16`. Yahoo serves those days without a split the
  stored rows apply, so the stored rows stand and the fetched ones before
  the ex-date are not written. Expected for EMBJ and LBRDA, the two
  tickers on the vendor audit's "Yahoo's side" list. A
  `vendor_unadjusted_rows_kept` flag in `bar_rejects` records each span.
- `held MSGS: the fetch changes ... but returned 90 of 2,811 stored rows;
  nothing written`. The fetch would put some stored closes on a new scale
  without reaching the rest, the MSGS splice of 2026-11-23. Nothing of the
  ticker is written, `add-ticker` exits 1 before any rebuild, and a
  `history_refetch_incomplete` flag records the counts. Rerun when Yahoo
  serves the whole history, or repair the stored rows by hand with a
  ledger row (above).

A short fetch that agrees with the store (a retired symbol Yahoo keeps one
row of, MSGS's 109 rows today) is written and rebuilt as before: it
changes no scale.

**The hourly repair settles a day on two scales** (same day). A day whose
high and low name different factors is matched bar by bar, and the result
must still land on the daily bar. Its first run after this change re-adjusts
13 bars a dry run found on the workstation copy: PANW 2024-12-05, SNDK
2026-02-02 and 07-10, CBSH 2026-11-27 (BACKLOG, closed). Its `runs.notes`
count of days "left as stored" drops with it, because days whose bars sat
inside the daily range at 1.0 are no longer counted there.

## CBSH's stock dividends Yahoo never applied (repaired 2026-12-21)

**Symptom.** Found while checking PR #228's history guard against live
data: CBSH's daily bars read 54.16 on 2026-11-27 and 51.1714 on 11-30, a
5.5% fall that peers did not share.

**Cause.** Commerce Bancshares pays a 5% stock dividend every December.
Yahoo listed the 2026 one (record date 12-01) when the 12-01 nightly ran,
so that run recorded the split and wrote 11-30 adjusted (53.73 / 1.05).
By the 12-02 premarket Yahoo had dropped it: no 2026 entry in its split
list, its history unadjusted, and its 11-30 row empty (prices NaN, volume
0), the fault IESC showed in August. The 12-02 full re-fetch wrote that
unadjusted history over everything before 11-30. `reconcile_daily_splits`
and the quarantine read 1.05 as too close to 1.0 to decide.

**It was not the only one.** Yahoo's list also lacks 2010, 2011, 2016,
2017, 2019, 2022 and 2023. Against the median overnight gap of eleven
regional banks (CFR, ZION, KEY, RF, FITB, HBAN, MTB, BOKF, FHN, WAL, CMA),
the stored history fell about 5 points more than peers at the open on
2010-12-02, 2011-11-28, 2016-11-30, 2017-11-29, 2019-12-02 and 2022-12-01
(-4.4 to -6.0), and by about 1 at every dividend Yahoo does record. 2023
read -1.1: Yahoo's prices carry that one though its list does not. The
company confirms each year: the 2026 release, a Form 8937 for each of
2015-2025, the FY2011 10-K's "18th consecutive" 5% stock dividend, and a
Form 4 with the 2011-11-28 ex-date.

**Repair, 2026-12-21 03:18 to 03:27 PST on `wivie`, under the nightly
lock** (`split_seam_repair_20261221T1118Z_cbsh`, owner-approved). Saved
first to `~/backups/cbsh-split-repair-2026-12-21/` (CBSH's `bars`,
`bars_5m` and `corporate_actions`); the owner had that copy deleted the
same morning, once the repair was verified, so the run's ledger rows and
this section are the record. One transaction, rolled back first as a
dry run on the workstation copy and on `wivie`:

- Daily bars before each of the seven steps divided by 1.05 and volume
  multiplied, each row once by the compounded factor: 5,316 rows. The
  2026 step sits at 11-30, the first stored row already adjusted.
- 5-minute bars before 11-30 divided by 1.05: 2,369 rows. Yahoo's own
  5-minute series holds the same seam (fetched 12-13, 11-27 on 1.0000 of
  the unadjusted daily bar and 11-30 on 1.0000 of the adjusted one), and
  `to_current_scale` applies only splits after `fetched_on`.
- Eight dividends recorded in `corporate_actions` (the six steps and
  2023), so market cap scales filed shares the same way as prices.
- One `split_seam_hand_repaired` row per step, with its evidence.
- 9 CBSH predictions since 11-30 excluded (`split_corrupt_bars`, ADR 210).

Then `cscan add-ticker CBSH --ship`. PR #228's guard kept every corrected
row: it read the stored closes at 0.7107 to 0.9524 of Yahoo's, exactly
1/1.05 to the number of dividends Yahoo lacks after each day, and wrote
only Yahoo's 14 rows from 12-01. Indicators, 67 quarters of universe and
2,267 events rebuilt, the harness passed, 63 events only the fake falls
produced were deleted, and serving received the corrected history. The
hourly repair then divided 498 CBSH bars. 2026-08-24's seven hourly bars,
which it could not confirm because none reaches the daily low, were
divided by hand under the same run.

**Verified.** No step of 2.5 points or more below peers remains at any
CBSH dividend; the four left (2008, 2009, 2020, 2021, -2.7 to -3.8) sit on
recorded dividends and are market moves. 282 of 286 hourly days since
2024-12 agree with the daily bar within 0.5%, and the other three miss
only the daily low. 5-minute bars sit on 1.0000 of the daily ones from
11-24 to 12-02. Serving and research read the same closes.

**What to expect from here.** The monthly vendor audit lists CBSH under
"Yahoo's side" from 2027-01-03, with spans at 0.7107 to 0.9524: correct,
like EMBJ and LBRDA. `add-ticker CBSH` keeps the stored rows. If Yahoo
re-lists the dividends and re-adjusts, the spans go to 1.0 and nothing
needs doing. BACKLOG has the general hazard: any ticker that pays small
stock dividends can carry the same unseen steps.

