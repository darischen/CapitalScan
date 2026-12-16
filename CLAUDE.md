# CapitalScan

Bollinger Band + Stochastic Oscillator event-study engine for US large-cap equities and ETFs.

**Advisory only. No execution path exists or may be added.**

**The universe is *seeded* from S&P 500 membership, not restricted to it.**
`run_tickers_refresh` scrapes the Wikipedia constituent table and ADR 035
keeps the historical union for survivorship reasons, so that is where the
712 rows come from. Nothing downstream requires index membership: the four
criteria in `UniverseParams.required_criteria` read price, SMA200, slope and
relative return, and market cap resolves from SEC XBRL by CIK **with a Yahoo
fallback for names that have none** (68 tickers today, `shares_outstanding.source`).

**The seed refreshes in every `nightly`, twice a day, since 2026-09-01** (`64d2a08`; this line said "by hand" until 2026-10-15). Until then the Wikipedia and SEC fetchers keyed their cache on a constant string, so the constituent list was frozen at 2026-07-31. Keys now carry the date. **Until 2026-10-15 every refresh also blanked `exchange`, `first_bar`, `last_bar` and `delisted_on` for ~500 constituents**: an unscoped `db_io.upsert` writes NULL into every column its rows do not carry. Any writer to a shared table passes `update_columns` or inserts with `DO NOTHING`. → `OPERATIONS.md`

**`is_active = false` with `delisted_on = NULL` is not a bug** — it means "not a current constituent". Verified 2026-09-01 against a live scrape: **zero** such rows are in the index. Investigated twice; do not re-raise. → `BACKLOG.md`

QQQ is the proof and it was added by hand: no CIK, no sector, 5,280 daily
bars, 66 universe evaluations, `in_trade` true at $289B, and 29,343 events.
A ticker outside the S&P 500 participates fully once its rows exist. Planned
expansion to other markets and more ETFs is in `BACKLOG.md`.

**Add a ticker with `cscan add-ticker SYM` on `wivie`** (since 2026-11-03).
A fund or index takes `--etf` and must first be in both `ETF_TICKERS` and
`SEC_NON_FILER_TICKERS` (ADR 147, ADR 154). The next nightly finishes the
job and ships it to serving, or **`--ship` sends it now, safe in market
hours** (since 2026-11-29): a scoped sync that resets no sequence and
writes `universe` last, and a poller that re-reads its list each tick.
The site's search can queue one too, behind a server-checked password
(ADR 212); `wivie` builds it within minutes. A requested fund opens a PR
adding it to both lists instead, and builds after you merge and pull. →
`OPERATIONS.md`

---

## Before writing any code

Read `docs/DECISIONS.md`. It holds 219 ADRs. They are decisions, not suggestions.

**An entry in `BACKLOG.md` can be older than the ADR it describes.** On
2026-09-10 a backlog item read "ADR 179 is decided but not built" two days
after that ADR was amended twice and the clause withdrawn; work started
against it before anyone read the ADR. Check the ADR, not the backlog
summary of it.

If a task appears to require contradicting one, **stop and ask.** Do not work around it.

| Question | Document |
|---|---|
| Why is it this way? | `docs/DECISIONS.md` |
| What is known and not done? | `docs/BACKLOG.md` |
| What is it? | `docs/DESIGN.md` |
| What do I build next? | `docs/BUILD.md` |
| How do I know it works? | `docs/TESTS.md` |
| What happened when we ran it? | `docs/RESULTS.md` |
| What broke before, and the fix? | `docs/OPERATIONS.md` |
| How long does a job take? | `docs/TIMINGS.md` |

`docs/OPERATIONS.md` and `docs/TIMINGS.md` hold the full incident writeups and
measured durations. This file keeps the one-line rule for each and points there.

---

## The three machines

**Read this before any rule below that names a path, a service or a
scheduler.** Much of this file was written when there was one machine, and
a rule that was true everywhere in August is now true on one box.

| | workstation (`DESKTOP-3MBOCAU`) | laptop (`wivie`) | the Pi |
|---|---|---|---|
| address | 192.168.1.14 | 192.168.1.12 | 192.168.1.30 |
| OS | Windows 11 | Debian 13 | Raspberry Pi OS |
| role | heavy research | scheduled research | serving |
| Postgres | **16.14 in Docker**, `capitalscan-postgres` | **17.11 native**, systemd | 17.11 native, systemd |
| scheduler | Task Scheduler | systemd timers | systemd timers |
| runs | backtests, sweeps, rebuilds, ablation arms | **`nightly`/`weekly`/`monthly` — live since 2026-09-10** | poller, serving DB, web app |

All three addresses are DHCP-reserved. **The app is also public** at `https://capitalscan.tail397b3b.ts.net`, a Tailscale Funnel on `wivie` (node name `capitalscan`) proxying to the Pi's port 3000, unauthenticated by choice. → `OPERATIONS.md` **The desktop is not being retired** — it left the *scheduled* role at the cutover and stays the heavy-research box, so this is a permanent two-machine arrangement rather than a handoff.

**The cutover completed 2026-09-10 18:09 PT.** `wivie` holds a full copy of the research database (restored in 13m26s, verified row for row) and runs the three timers; the workstation's `CapitalScan nightly` task is `Disabled`. Wherever this file says "after cutover" or "today", read it as done. → `TIMINGS.md` for the measured steps.

**Versions differ deliberately and must not be "fixed"** (ADR 164). A dump taken on `wivie` **does** restore onto the container when `pg_restore` 18 does the restore: the only errors are the harmless `SET transaction_timeout` lines 16 does not know. Measured 2026-10-15, all 30 tables row for row. This line said the reverse until then. The workstation's database is a fork, not a replica, and its `events.id` diverges from `wivie`'s; refresh it rather than copy rows between them. → `OPERATIONS.md`, "Refreshing the workstation from `wivie`"

**Refresh the workstation copy before any heavy research run** (backtest, sweep, ablation arm, rebuild). Nothing feeds it after the cutover, so it falls behind by a day per nightly: on 2026-10-14 it was five weeks stale at bars of 2026-09-09, and every arm run there measured a market that had moved on. Check `SELECT max(ts) FROM bars WHERE interval='1d'` against `wivie` first; if they differ, run the refresh (~35 min, mostly the copy) before starting. Export workstation-only generations first, per the procedure.

**The refresh runs itself once a week since 2026-12-13** (ADR 217): Task Scheduler's `CapitalScan ws-refresh` starts `cscan ws-refresh run` at logon and every two hours, and the first start after `wivie`'s weekly finishes copies the database over; a restart or shutdown mid-run resumes where it stopped. So the copy is at most a week behind. For anything fresher, `cscan ws-refresh run --force` does the same unattended run by hand. `cscan ws-refresh status` says where it is. **A file under `reports/ws_refresh/attention/` means the old copy held data `wivie` lacks** (an arm's generation, say): it is kept as `capitalscan_pre_refresh_<date>` until someone reads the file and runs `cscan ws-refresh resolve <date>`. Never resolve one unread. → `OPERATIONS.md`

**The two places they cannot be identical**, and the only labels that carry weight below: **Docker vs native Postgres** — the container does not restart after a reboot and failed the 2026-08-30 nightly — and **Task Scheduler vs systemd**, which needs an interactive logon and records success for a failed job unless the wrapper propagates `$LASTEXITCODE`.

Cutover is `docs/SETUP.md` Part C1. Where a rule applies to one machine it says so; where it says nothing, it applies everywhere.

---

## Before running anything

**Never run bare `pytest` or `uv run pytest`.** `pyproject.toml` sets `testpaths = ["capitalscan/tests"]`, so a bare invocation collects `capitalscan/tests/integration/`, which runs `TRUNCATE TABLE ... CASCADE` against live production data (4.5M+ rows in `bars`). `test_ingest.py` and `test_compute.py` truncate `bars` directly; `test_poll.py` truncates `tickers`, which CASCADEs to `bars`.

The only safe invocation: `uv run pytest capitalscan/tests/unit capitalscan/tests/property`. Never invoke anything under `capitalscan/tests/integration/` against the real database.

**Run the fast tier exactly as CI runs it, or you will not reproduce it.** All four steps, whole-repo scope, no shortcuts:

```
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest capitalscan/tests/unit capitalscan/tests/property -p no:randomly \
  --hypothesis-profile=ci_fast --cov=capitalscan/core --cov-report=term-missing --cov-fail-under=90
```

Three traps, all hit for real on 2026-08-09:

- **`ruff check capitalscan/` is not `ruff check .`.** It skips `db/migrations/`, where a long `op.execute(...)` line failed E501 on a branch for three days and reached `main` unnoticed.
- **`ruff format --check` is a separate gate from `ruff check`.** A file can pass lint and still fail formatting, and nothing warns you.
- **`uv run mypy` bare is wider than any explicit path list.** It reads `pyproject.toml` and covers 137 files including tests; `mypy capitalscan/core capitalscan/jobs` covers 43 and proves much less.

**No `cscan db migrate` or `uv sync`/`uv add` while a job is running.** Migrate takes an ACCESS EXCLUSIVE lock against a live writer — true everywhere. The `uv` half is Windows-specific: `uv sync`/`uv add` locks `.venv` files a running process holds open. On Linux the same command silently swaps a file the running job still has mapped, which fails later and further away, so the rule stands on both for different reasons.

**Editing a module mid-job gives it a split brain.** A long-running job holds whichever modules it has already imported and picks up the rest from disk as it reaches them. Edit freely during a job whose remaining steps you are not touching; do not edit a module the job has not reached yet. → `OPERATIONS.md`

---

## Reaching the database

**Everything in this section is about the workstation.** On `wivie` and the
Pi, `psql` is on PATH, there is no container, and `sudo systemctl status
postgresql` answers the "is it up" question. The commands below are written
out in full because of a Windows-specific shell limitation, not because
long paths are the house style.

**Bash on the workstation does not see user or system environment
variables.** Anything not on the default PATH needs its full path --
`psql`, `docker.exe`, `node`.

**Postgres runs in Docker on the workstation** as container
`capitalscan-postgres`, mapped to 5432. A *separate* native PostgreSQL 18
service listens on **15432** and rejects the `capscan` password. So
`connection refused` on 5432 means the container is down, not that the
server moved. `docker` is not on PATH in agent shells:

```
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" ps -a
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" start capitalscan-postgres
```

Reach Postgres directly:

```
PGPASSWORD=capscan "/c/Program Files/PostgreSQL/18/bin/psql" -h localhost -U capscan -d capitalscan
```

Prefix `SET max_parallel_workers_per_gather=0;` if a **query** hits
`could not resize shared memory segment ... No space left on device`. That
setting does **not** cover `VACUUM`/`REINDEX`/`CREATE INDEX`; use the
command's own option, `VACUUM (PARALLEL 0, ANALYZE) tablename`.

Rules from past incidents (full writeups in `OPERATIONS.md`):

- **Any change to how the database is reached needs a connect-latency check.** *(Workstation; the mechanism is general, the fix is container-specific.)* Binding the container IPv4-only (`0.0.0.0:5432`) made `localhost` resolve to `::1` first and cost 2 s per connect, a 4-5x backtest regression with no error in any log. Bind both families: `-p 0.0.0.0:5432:5432 -p "[::]:5432:5432"`. Every timing measured 2026-08-24 to 2026-08-26 is inflated by this.
- **A firewall rule scoped `-Profile Private,Domain` stops applying when the network profile flips to Public**, and only the remote writer fails. *(Workstation only — Windows Firewall has no equivalent on the Debian boxes.)* Check `Get-NetConnectionProfile` first; fix with `Set-NetConnectionProfile -NetworkCategory Private`, not `-Profile Any`.
- **A client-side network symptom is not evidence of a client-side cause.** `server closed the connection` from a remote writer was a stalled checkpoint (research ran the 1 GB default `max_wal_size` until 2026-08-29, now 4 GB, `synchronous_commit=on`). Read `docker logs capitalscan-postgres` before blaming the link (`journalctl -u postgresql` on the Debian boxes). WAL and autovacuum tuning live on the server, not in a migration — which is why they must be re-applied by hand on `wivie` rather than arriving with a `pg_restore`.
- **Run `VACUUM (PARALLEL 0, ANALYZE)` after any bulk write**, and check `n_live_tup` against a real `count(*)` when a job is inexplicably slow. `indicators` once held 4M rows while the planner believed 80k (never autoanalyzed after the 2026-08-21 crash). Absolute thresholds, read from `pg_class.reloptions` 2026-12-08: on research, `indicators` vacuums and analyzes every 50,000 changed rows and `bars` analyzes at 50,000; the Pi's `events` vacuums at 100,000. **Research `events` has none**, and that is a decision, not a gap (owner, 2026-12-08): the default 20% trigger already fires within seconds of each weekly finalize. This line claimed both tables had them until then. -> `OPERATIONS.md`
- **`psql` exits 0 on the shared-memory error** (it goes to stderr). Verify maintenance via `pg_stat_user_tables.last_vacuum` / `last_analyze`, never the exit code.
- **A `pg_attribute` sweep must exclude dropped columns** (`AND a.attnum > 0 AND NOT a.attisdropped`); `pg_get_serial_sequence` raises on a `........pg.dropped.N........` placeholder and aborts the statement.
- **Sequences do not advance on an explicit-id INSERT**, so a copy-only store has frozen sequences. `cscan poll --serving` refuses to start when any sequence is behind its table's max id (ADR 158).

---

## Caches and stale reads

**The fetch cache is keyed on arguments, which assumes the function's meaning is frozen.** `jobs/fetch/yahoo.py` caches to `data/cache/{source}/{key}.parquet`. **Change what a fetcher returns for unchanged arguments and you must bump the `source=` string** in `@cached(source="yahoo_daily_v2", key_fn=...)` -- not the key function. A cache hit is indistinguishable from a fetch except by duration, and it fails toward the old behaviour, so a correct fix can merge, pass CI, and never run. → `OPERATIONS.md`

**Spotting a cache hit:** `RATE_LIMIT_PER_SEC = 0.5`, so ~600 tickers cannot ingest in under a minute. A sub-second ingest is a cache read. `data/cache/yahoo_daily/` and `yahoo_hourly/` hold pre-`_v2` entries, unread; delete freely.

---

## Windows and PowerShell — *workstation only*

**`2>&1` on a native exe is terminating under `$ErrorActionPreference = "Stop"`.** PowerShell 5.1 wraps the first stderr line in a `RemoteException`; ordinary progress output is enough, and the exit code is irrelevant. It killed the first scheduled nightly before a line of output. Scope the preference to the call:

```powershell
$prev = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
& .\.venv\Scripts\cscan.exe nightly 2>&1 | Write-Log
$code = $LASTEXITCODE     # capture immediately; any native call clobbers it
$ErrorActionPreference = $prev
```

`$ErrorActionPreference = "Stop"` does **not** make a native exe's non-zero exit fail the script -- a wrapper must `exit $LASTEXITCODE` or Task Scheduler records success for a failed job. `Tee-Object` has no `-Encoding` in 5.1 and writes UTF-16LE; use `Add-Content -Encoding utf8`. → `OPERATIONS.md`

**`next build` is required before any Pi deploy, and `tsc --noEmit` is not
a substitute.** On 2026-09-08 a client component imported a *value* from
`@/lib/screen`, which imports `./db` on line 1, so the whole `pg` tree
followed it into the browser bundle. The type check passed; the Pi build
died on `Module not found: fs / dns` and the site was down ~12 minutes.
Run `cd web && npx next build` locally first — it is the only gate that
sees the bundler.

**A value import through a db-importing module is not automatically fatal**,
which is why the rule is narrower than it looks. `EventRows`, `LivePrice`,
`TickerChart` and `TickerSearch` all import a *constant* from `lib/ticker.ts`
and tree-shake fine. Importing a **function** is what keeps the graph alive.
`boundary.test.ts` now checks exactly that.

**Recovering a failed Pi build needs `.next/` deleted.** `git checkout <sha>
-- web/` restores the source and leaves the broken build directory, so the
service starts from neither version and sits in `activating`. It also
leaves the tree dirty, which blocks the next `git pull` carrying the fix.
The recovery is `git reset --hard`, `rm -rf .next`, rebuild.

**Run `ruff check .` before every push, not just `ruff check --fix`.**
Three commits reached `main` red on 2026-09-08 because `ruff format` and
`ruff check` disagreed: a lambda long enough to trip E501 gets re-joined
onto one line by the formatter, so wrapping it by hand does not stick. A
named function satisfies both.

**Never chain `next build` and `systemctl restart` in one command.**
Hit twice on 2026-09-08/09, both times taking the site down. `cd web &&
npx next build && sudo systemctl restart capitalscan-web` over SSH lets the
restart begin against a `.next/` the build has not finished writing, so the
service starts, finds no `BUILD_ID`, exits 1, and systemd retries into
`activating` forever. The journal says `Could not find a production build
in the '.next' directory`, which reads like a missing build rather than a
half-written one.

Run the build, **wait for it to exit**, confirm `.next/BUILD_ID` exists,
and only then restart. Recovery is the same as any broken build:
`rm -rf .next`, rebuild, restart.

**Fonts are committed files, not a build-time fetch (2026-09-27).** `next/font/google` fetched from Google during every `next build`, and a bad fetch surfaced as `TypeError: Cannot read properties of null` inside webpack, reading exactly like the 2026-09-08 bundler fault above. It failed CI's `web` job on branches that touched no `web/` file on 2026-09-23, 09-25 and 09-27. `app/layout.tsx` now uses `next/font/local` over `app/fonts/*.woff2`, so no build reaches the network. If a `web` job fails with that error again, something re-added a Google font. -> `OPERATIONS.md`

**`npm run build` invalidates a running `next start`.** The server holds its chunk hashes in memory; a build rewrites `.next/` and every asset 404s, rendering as unstyled text that looks like broken CSS. Restart the server after any build; never point `next dev` at a `.next/` a production server is serving. → `OPERATIONS.md`

---

## Long jobs

Budgets, so nobody starts one blind. Per-step tables, regimes, and the history of every figure that was wrong are in `docs/TIMINGS.md` -- **a step has regimes, and one measurement is one regime; check `runs` for the distribution.**

**Every figure below was measured on the workstation unless it names `wivie`.** `wivie` runs about **3.48x** workstation time on average (owner's figure, 2026-09-26); the 1.58x in `BACKLOG.md` is a different laptop. **First measured `wivie` refit, 2026-09-26 weekly: 30m54s** (`predict`, 13:14:35 to 13:45:29 PT; the outer row 32m04s) against the workstation's 10m46s, so **2.87x**, about par. Multiply a workstation budget by ~3.5 before quoting it for `wivie`.

| job | budget |
|---|---|
| `cscan backtest --workers 8`, full universe (~1,470 tickers) | **~2 h** (compute 82 min, finalize 4 min, harness 36 min) |
| `cscan nightly`, cold | **~30 min** measured 2026-09-04 (29m54s) and 2026-09-07 (31m42s) from `runs`; the older 35-40 min figure was never measured. **Add ~11 min** now that `predict` is in the chain, and **~15 min more** for the `next_open` resolution step, measured end to end on 2026-09-15 (12m17s backtest at 40 tickers, then 2m30s of harness — the harness is easy to forget and it is a sixth of the step). Whole chain that night: **42m27s**, 21:47:15 to 22:29:42 PT. **That was one night and one shape.** Measured across the eight nights to 2026-09-23, a 16-step run is **49.9-51.0 min** and the 42-minute nights carry 13 steps -- compare within a step count or the figure is meaningless. Expect **~55 min** from 2026-09-23, when ADR 200 took `peak_labels` from 3.0 to ~8 min; `actions` (13.7) and `shares` (10.1) were 47% of the run until `fetch_ledger` (2026-09-27, migration `c3e7a9d15f40`) stopped both repeating per-ticker fetches nightly: **measured 2026-09-28, `actions` ~3.6 min and `shares` ~18 s**, about 20 minutes off every run of the chain, which ADR 203 now runs twice a day. A bad night is longer: 2026-09-08 took 1h53m when `path_capture` hit the cosmetic scope. **On 2026-09-15 that step was uncapped, selected 675 tickers, and was killed by `RuntimeMaxSec=4h` twice without reaching `sync`** — a step that picks its own work needs its own cap. → `OPERATIONS.md` |
| `cscan weekly` | **12h22m on `wivie`, 2026-09-26** (01:23:59 to 13:45:33 PT): backtest compute 59 chunks 01:24 to 12:50, finalize 10,870,938 rows, refit 30m54s, publish. The old ~36 min figure predates chunked compute and the refit, and was not a `wivie` number |
| `cscan bars --daily --lookback 8000` | ~11 min / 521 tickers |
| `cscan bars --hourly --backfill`, all tickers | ~4.5-5.5 h, no incremental path |
| `cscan universe --quarter` x 66 | ~20 min |
| `cscan predict` (ADR 174/175), bare (refit) | **~11 min** on the workstation at six heads; **30m54s on `wivie`** (2026-09-26 weekly, 2.87x); **27m on `wivie`** for the ADR 204 refit and publish (2026-09-28, 21:34 to 22:01 PT) — refit only, needs the `neural` extra, stays on whichever box runs `weekly` |
| `cscan predict --from-artifact` / `--serving` | milliseconds — numpy forward pass, no `neural` extra, runs on the Pi via `wait_and_poll.sh` |
| `cscan backup` | **1m20s on `wivie`**, the first run (2026-11-04): a 27 MB dump and 54 MB of hourly bars to the Pi. Daily at 16:30 PT, read-only on research |
| `cscan bars --5m` (ADR 218) | **24m47s on `wivie`** for the 59-day backfill (2026-12-13): 4,474,645 rows, 672 MB. The nightly step after it fetches one session: **5m02s and 4m55s** for about 110,300 rows (2026-12-14 and 12-15, 13:15 PT chains); the premarket top-up takes ~26 s |
| `cscan monthly` | **~20 s of evaluation plus ~2 min of `events`** on the 1st of Jan/Apr/Jul/Oct (the evaluation timed by hand on `wivie` 2026-11-03, the events step from the nightly's 128 s average). Seconds in the other months, which find the quarter already there. A no-op stub until 2026-11-03 |

- **Use `--phase` for anything long.** `compute` is resumable, checkpointed per `--chunk-size` (default 25); `_chunk_already_done` keys on `(config_hash, chunk, of)`, so **keep `--chunk-size` identical across restarts** or every chunk re-runs. Each phase writes its own `runs` row (`backtest_compute` per chunk, `backtest_finalize`, `backtest_harness`); `notes` carries `harness passed` or the failing check.
- **`compute`'s `cofire_count` is only correct within a chunk** and is excluded from that write. `finalize` is the whole-universe pass that corrects it, and only if `compute` finished for the config.
- **`cscan indicators` writes per chunk, and this line said the opposite until 2026-09-24.** It collected across every ticker and upserted once until 2026-08-26, when it moved to `INDICATOR_CHUNK_SIZE` tickers per write -- because that shape decayed from ~900 rows/s to **~46** as memory filled, and because **two working runs were killed on 2026-08-25** by someone reading a mid-run count of zero as a hang. This file then kept telling the next reader to expect exactly that. Rows appear per chunk, so a mid-run count is real progress. Pass `--workers 8`; it defaults to 1.
- **`cscan events` takes `--workers` as of 2026-09-22, and the default of 1 is deliberate.** Parallelism does nothing at five tickers (13.3 s against 15.9 s) and 16.6x at twenty, because spawn startup and each worker's own reads dominate the small case -- which is exactly the nightly's shape. Use it for a rebuild, not for the schedule. The same run measured 337.9 s before this work, 39.4 s serial and 20.3 s at `--workers 8`, with byte-identical output. -> `TIMINGS.md`
- **Never run `cscan universe --quarter` while a backtest runs.** Not locking -- determinism: workers resolving eligibility against a `universe` that changes mid-run violate ADR 060.
- **The refit is `weekly`; `nightly` and the live path only score**
  (ADR 184). `cscan predict` does both, and running the whole command
  nightly was wrong: a refit **replaces the model**, so two days' numbers
  come from two different models with nothing saying whether the signal
  moved or the model did. `weekly` refits after the backtest that wrote the
  labels — that order is load-bearing. `nightly` passes
  `from_artifact=True` and takes milliseconds. A `StaleArtifact` is
  reported and skipped in both, never fatal: **a week-old model is a known
  quantity; no model is not.**
- **`cscan predict` needs the optional `neural` extra only for the refit path.** `uv sync --extra neural --extra dev` — the plain
  `--extra neural` **prunes the dev group**, which silently removes pytest's
  `testcontainers` and breaks the integration tier. Bare `cscan predict` refits rather than
  loading a pickle, so a fit can never outlive the feature code that built
  it; the cost is **10m46s at six heads, measured 2026-09-05** (9m41s at four;
  one run per regime — check `runs` before quoting either) and a 2GB
  wheel — that cost is real and lands on whichever box runs `weekly`
  (`wivie`, post-cutover).
  **`--from-artifact` (and `--serving`, which implies it) load `.npz`+JSON via numpy
  only** (`jobs/artifact.py`) — no torch, no `neural` extra, milliseconds. This is the
  live-scoring path and it is already wired up, not run by hand: `weekly` refits and
  publishes the artifact straight into the serving DB (ADR 185); `nightly` scores
  with `from_artifact=True`; the Pi's `scripts/pi/wait_and_poll.sh` calls
  `cscan predict --serving --universe all --since "$(date +%F)"` every 20s during
  the live session plus a final pass at close. If a day's serving events show up
  unscored, check whether that pass actually ran (`journalctl -u capitalscan-poller`)
  before assuming predict needs to be run by hand.
- **`runs` timed the write phase only before 2026-08-18.** Check `started_at` before quoting an old duration.

---

## Config generation and sync

**`cscan sync` picks its generation from the RESEARCH database's GUC**, not from `core/config.py` and not from `serving_config`. After a deliberate config change:

```
1. edit core/config.py
2. ALTER DATABASE capitalscan SET capitalscan.default_config_hash = '<new>'
   ... rebuild the generation on research: universe, backtest, stats, predict
3. cscan sync                # copies the generation, THEN pins it (last table)
4. cscan db sync-config      # exit policy, and belt-and-braces on the pin
5. restart capitalscan-web   # ADR 115 pins per connection; the pool must drop
```

**Steps 3 and 4 are in this order for a reason and were the other way
round until 2026-09-10**, when both orderings blanked the live site on the
same day. Serving's `serving_config.config_hash` is the cutover, not a
label: the site answers from whatever generation it names, empty or not.
`serving_config` is now the **last** table `cscan sync` writes, so the old
generation serves until the new one is fully present. -> `OPERATIONS.md`

Skipping step 2 re-copies the old generation, reports `synced N rows`, and exits 0 -- nothing in the output names the hash. `capscan` IS superuser on research, so `ALTER DATABASE` needs no `sudo -u postgres` here (it does on the Pi).

**Check all three agree before trusting a sync or a manual query:**

```sql
SELECT current_setting('capitalscan.default_config_hash', true);   -- research
SELECT config_hash FROM serving_config;                            -- serving, on the Pi
```
```
uv run python -c "from capitalscan.jobs.config import config_hash, resolve_config; print(config_hash(resolve_config()))"
```

**A feature-list change stales the published model, by design (ADR 204).**
`jobs/artifact.py` refuses a model whose ordered feature list does not match
the running code, so the moment new `features.FEATURE_COLS` reach a machine,
that machine scores nothing until a refit publishes a matching artifact.
`config_hash` does not move, so none of the steps above fire. The order is:
pull the research machine, `cscan predict --publish` (~27 min on `wivie`),
then pull the Pi, all outside a live session and before the 05:30 PT
premarket nightly (ADR 203). Done that way on 2026-09-28: the Pi's
`predictor.npz` came out byte-identical to `wivie`'s.

**The Pi re-downloads the artifact whenever its bytes differ from serving's**
(since 2026-11-04). It compared `git_sha` before, so a weekly refit at an
unchanged commit never reached it: the weeks of 2026-10-12 and 2026-10-26
scored live on the model before, under the new one's name. Each refit now
gets its own `model_version`, ending in its fit time. Check with `md5sum
data/model/predictor.npz` on the Pi against `SELECT md5(payload) FROM
model_artifact` on serving. → `OPERATIONS.md`

**A `psql` session on the Pi reads the wrong generation.** `run_sync`'s pin on the serving DB fails silently (needs superuser); the site is fine because `web/lib/db.ts` sets the hash per connection from `serving_config` (ADR 115), but a hand query reads a generation the site does not serve. Re-pin after every rebuild via SSH as `postgres`, or `SET capitalscan.default_config_hash = '<hash>'` per session. → `OPERATIONS.md`

---

## Reading `runs`

**Every timestamp is UTC and nothing says so.** The research DB is `TimeZone = Etc/UTC`; a row reading `13:00` is 06:00 PDT. Convert, and get the offset from the DB (PST is eight, not seven):

```sql
SELECT started_at AT TIME ZONE 'America/Los_Angeles' AS started_pt,
       now() - started_at AS age
FROM runs ORDER BY started_at DESC LIMIT 5;
```

**`status = 'running'` is not evidence a job is running.** A crash, kill, or power loss leaves the same row -- `finished_at` never gets written. Check for a live backend and a process:

```
SELECT count(*) FROM pg_stat_activity
 WHERE datname='capitalscan' AND pid<>pg_backend_pid() AND state<>'idle';
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like '*cscan.exe*' }
```

Zero backends and no `cscan` process means the row is stale. Mark it `failed`, because the next reader hits the same trap.

---

**Weight model diagnostics by whether a head reaches a surface.** The
coverage gate reports 30 heads as one number, and that number is misleading.
Split by task family (2026-09-08, `RESULTS.md`): `peak` **10/10**, `trough`
**10/10**, `terminal` **6/10**. Every probability a reader sees comes from
`peak` (`p_touch_*`) or `trough` (`p_adverse_*`), and both are perfect. The
`terminal` head backs only `q05..q95`, negative out of sample under ADR 172
and displayed nowhere.

All four failing heads are `terminal` heads. Five hypotheses, four
refutations, ADR 179 and two 22-minute runs went into a miscalibration in
the one family nobody sees. **Split by family before drawing any conclusion
from an aggregate**, and fix a displayed head before an undisplayed one.
**Those numbers are the fixed 2010-21 split, before ADR 193.** Re-run per
family on the expanding window at T = 2025-09-26 (2026-09-27): `terminal`
covers 10/10 in window and out of sample, and a `terminal`-only model does
worse, so it was never interference. → `BACKLOG.md`, `RESULTS.md`

**The shipped probabilities carry a level bias whose sign follows the
market, and it is not a bug.** Since ADR 193 (2026-09-10) the weekly refit
calibrates on a **rolling** window: `core/folds.training_window` trains to
today-6mo-10d, fits the isotonic tables on today-6mo to today-5d, and holds
the last 5 days out as the forward log. So the level tracks the last six
months, not a fixed period. **Measured 2026-09-27** on 2,314 resolved
in-population predictions, all from post-ADR-193 models: mean `p_touch_3`
0.615 against 0.548 realised, **~6.7 points high**, with ranking monotone
across quintiles (0.393 to 0.827 realised). The 2026-09-08 measurement,
on the previous generation's fixed 2022-23 anchor (43.2%), ran ~5 points
**low**. The market's own 3% touch rate swings 36.5-65.0% month to month,
more than the model's whole Brier skill of 0.079, so **ranking is the
durable output and the level is not**. Recalibrating on the forward log is
still forbidden -- it would destroy the only clean evidence the project
has. → `BACKLOG.md`

---

**Verify before you assert.** Query the database rather than trusting a prior report, including this one — several confident claims in earlier session reports did not hold up under direct measurement.

---

## Non-negotiable invariants

1. **`core/` performs no IO.** No database, no HTTP, no file reads, no clock access. `jobs/` and `research/` own all IO.
2. **One signal implementation.** `jobs/` and `research/` both import `core/signals.py`. Never write a second band comparison anywhere.
3. **Indicators are read at t−1, never t.** Enforced in `core/signals.py` and again in the `events` job. This is the highest-risk silent failure in the system.
4. **Never fill, forward-fill, or interpolate a null.** Drop the row and log it to `bar_rejects` with a reason.
5. **`split_key` is assigned at event creation, never at query time.**
5b. **No view or query may join statistics on an event's own `split_key`.** Live events carry `split_key = 'holdout'`; inheriting it would surface holdout numbers continuously. Serving views hardcode `split_key = 'validate'`. `cell_id` is derived from component columns, never stored on `events`.
6. **Every generated row carries `run_id` and `git_sha`.**
7. **No broker client, no order placement, no brokerage credentials.** The absence is the safety property, not a disabled flag. **This collides with a planned feature and the collision is deliberate, not an oversight:** ADR 048 sizes `positions.source` for `broker_synced`, and the owner intends a Schwab read-only sync (2026-09-25). Read-only still means OAuth tokens, which this invariant forbids as written. **Amending it needs its own ADR** -- not a quiet addition while building the client. -> `BACKLOG.md`
8. **Every response carrying a probability carries `n_eff` and a confidence interval.** The modal shows the interval as a margin of error and moves `n_eff` to hover text — a display choice; the payload still carries both.
9. **No magic numbers outside `core/config.py`.** This includes thresholds that happen to match a default elsewhere. A literal `80.0` in the exit path while `stoch_overbought` is sweepable lets entry and exit disagree inside one backtest, and the output looks fine.
10. **`core/config.py` holds dataclasses only.** Sole import is `dataclasses`. Resolution lives in `jobs/config.py`. Invariant 1 applies to the config module too.

---

## Platform

**Two platforms, not one.** The workstation is native Windows; `wivie` and
the Pi are Debian. Code must run on both — that is what `scripts/run_job.ps1`
and `scripts/run_job.sh` exist for, and why no script under `scripts/` may
contain an absolute path to the repo, the venv or `psql`.

**`ProcessPoolExecutor` uses spawn on the workstation and fork on `wivie`** — a *platform* difference, Windows against Linux, not a version one. **Every environment now runs Python 3.13** (workstation venv, `wivie`, the Pi, and CI), pinned by `.python-version` and `requires-python = ">=3.13"` (ADR 171); the system interpreter behind the workstation venv is still 3.14.3. Write for spawn: it is the stricter of the two, and code
that quietly depends on fork breaks only on Windows. Every job module must
be importable with no side effects, every entry point needs
`if __name__ == "__main__":`, and workers open their own database
connections because connections are not picklable. Getting this wrong causes
recursive process creation, which looks like a hang.

### Scheduling

**The cutover happened on 2026-09-10 at 18:09 PT.** `wivie` runs the
schedule now; the workstation is stood down and stays the heavy-research
box. This table said the opposite until that evening.

| machine | mechanism | state |
|---|---|---|
| workstation | Task Scheduler, catch-up enabled | `CapitalScan nightly` **`Disabled`** at the cutover, deliberately, so two boxes never both run nightly. `weekly`/`monthly` were never registered here. `CapitalScan ws-refresh` (ADR 217) is live since 2026-12-13: it copies `wivie`'s database here weekly and runs nothing else. Install it with `scripts\install_ws_refresh.ps1`, never `install_schedule.ps1`, which re-registers the nightly. |
| `wivie` | systemd timers, `Persistent=true` | **All three `enabled` and live** since 2026-09-10 18:09. |
| Pi | systemd timer | `capitalscan-poller.timer`, live, fires 00:00 PT. |

**`systemctl enable --now` fired the nightly immediately**, and that is
`Persistent=true` working, not a mistake: 13:15 had already passed
unserved that day, so enabling the timer made it catch up. Expect a run to
start the moment you enable, and do not enable during market hours unless
you want one.

The workstation task runs `scripts/run_nightly.ps1`, now a one-line shim to
`run_job.ps1`. **First real Task Scheduler firing of the new wrapper was
2026-09-01 13:15**, and `resume-check` correctly decided to run.

**Two Windows-only scheduler traps**, neither of which exists under systemd:

- Task Scheduler **records success for a failed job** unless the wrapper
  ends with `exit $LASTEXITCODE`. `$ErrorActionPreference = "Stop"` does not
  make a native exe's non-zero exit fail the script.
- It needs an **interactive logon** to run as the user, which is why a
  headless box wants systemd rather than a ported XML.

On 2026-08-21 nothing was registered and this section still claimed a live
schedule; the false claim was quoted back as fact in a session before anyone
ran `Get-ScheduledTask`. Run it, or `systemctl list-timers`, rather than
trusting this table.

**`monthly` evaluates each new quarter's universe** (since 2026-11-03, the
owner's choice). ADR 014 makes membership quarterly and automatic, and no
timer ran it before, so 2026Q3 went 33 days late. On the 1st, `cscan
monthly` evaluates the latest completed quarter if the live generation
lacks it, then re-runs `events` from the quarter's last day. It refuses
while another job runs (ADR 060), and its unit retries hourly. → `OPERATIONS.md`

**`backup` copies what no rerun rebuilds to the Pi daily at 16:30 PT** (since
2026-11-04, ADR 206): the forward log, the poller's records, `runs`,
`positions`, `order_intents` and every hourly bar, to `~/backups/capitalscan`.
`wivie`'s key for it reaches that folder only, through
`scripts/pi/capitalscan-backup-gate`; Regicide's key and gate are separate. A
week of dailies and four weeks of Sundays. Restore by hand. → `OPERATIONS.md`

**`vendor-audit` checks every stored daily close against Yahoo on the first
Sunday of each month** (since 2026-12-09, ADR 216), 03:00 PT on `wivie`,
under the nightly lock. Report only: `reports/vendor_audit/<date>.md`, a
`runs` row, and a notification when a finding needs a look. It never writes
`bars`. EMBJ and LBRDA sit under "Yahoo's side" by design: the stored rows
are right and Yahoo's are not (owner, 2026-12-09). → `OPERATIONS.md`

**`bars_5m` holds Yahoo's 5-minute bars, on `wivie` only** (since
2026-12-13, ADR 218). Yahoo keeps 60 days of them, so the nightly's
`bars_5m` step fetches every active ticker, about 112,000 rows a session.
**It fetches the session before the last closed one** (since 2026-12-16):
Yahoo's same-day 5-minute volume is provisional, and the first two
same-day fetches stored totals 26% high. So the 13:15 chain fetches the
previous session, and the 19:00 and 05:30 chains find it done and skip. Never synced, never backed up, restored empty on the workstation:
query it on `wivie`. Prices sit on the `fetched_on` scale and volume as
traded, so read it through `core.bars_5m.to_current_scale`. → `OPERATIONS.md`

**A company keeps one symbol** (ADR 207). When a ticker changes symbol, the new
one carries the history and the old one retires: inactive, delisted at its
last bar, its events and universe rows deleted except the ones the forward log
references. EQR (now VMRK) and PSKY (now SKYD) were retired on 2026-11-04.

**The poller moved to the Pi on 2026-08-28 (ADR 158), and this changes what
you may run during market hours.** It is the one genuinely scheduled thing
in the system now: `capitalscan-poller.timer` fires at 00:00 PT and
`scripts/pi/wait_and_poll.sh` waits until 06:45 before polling to the
13:00 close. `journalctl -fu capitalscan-poller` on the Pi is the live
view; `--since today` reads a finished session.

`cscan poll --serving` writes the **serving** store, not research. That is
the whole point: **research has no live writer during market hours**, so
the research machine is free to rebuild, run nightly, be updated, or be
shut down between 06:30 and 13:00. The old rule -- no second writer on
`events` while the poller runs -- no longer binds, because the poller is
not writing that database.

**"The research machine" means whichever box holds the research database**,
the workstation today and `wivie` after the cutover. Nothing in this
section depends on which one it is.

Three consequences worth knowing before relying on it:

- **Pushing is not deploying: the Pi and `wivie` are separate clones.** Check what a machine actually has before believing a fix is live — the Pi was 21 commits behind by the evening of 2026-09-01. **The Pi's user is `darischen`, not `daris`**; the wrong one returns `Permission denied (publickey,password)`, which reads like a missing key and is not. → `OPERATIONS.md`
- **A guard that cannot tell "no" from "I could not tell" is not a guard.** The Pi poller's calendar check called a dead database a market holiday and exited 0. Fixed 2026-09-01. → `OPERATIONS.md`
- **Never run `scripts/wait_and_poll.ps1` and the Pi timer at the same
  time.** As of 2026-08-31 the `.ps1` also runs `cscan poll --serving` and
  writes serving directly -- a true drop-in for the Pi when it skips a day,
  same guards, same target, same one-run-id-per-day. That is exactly why
  the two must not overlap: both write serving and would double-write. The
  Pi's unit is a `oneshot` done by ~13:00, so a later manual `.ps1` run is
  safe; a concurrent one is not. Before 2026-08-31 the `.ps1` wrote
  research and pushed per tick, a different path with no staleness or
  sequence guard -- that is the version that broke on 2026-08-31.
- **The Pi's `core/config.py` must stay at baseline.** `cscan poll`
  resolves config, so an ablation-arm config left on the Pi would have the
  poller writing events under that arm's hash and the site would show
  nothing. Verified before enabling: the Pi resolves the live hash, which
  is what `serving_config` pins. **Run arms on the workstation** — that is
  the one job that stays there permanently, because it is the fastest box
  and arms are the longest thing the project runs.

  **The live hash is `f183b0f5209a4677` as of 2026-09-10**, the generation
  that enabled `bull_close_below_lower` (ADR 194). It moved from
  `0523841076f47293` (arm `t5_atr20`: `target_pct` 0.05, `stop_atr_k` 2.0;
  commit `42ae20a`, RESULTS 2026-08-29), which stays resident as the prior
  serving generation and **owns the `outcomes` forward log** -- which is
  why the cleanup keeps it rather than dropping everything but current.
  Older anecdotes in `OPERATIONS.md` and `TIMINGS.md` still name
  `a38d3ca6b58295e8`, two generations back.

  Confirm against all three before trusting a manual query:
  `serving_config`, the research GUC, and `config_hash(resolve_config())`.
  Verified in agreement on all four stores at the 2026-09-10 cutover.
- **Nightly must still run on the research machine**, because
  `sync.pull_live_records` brings the poller's durable rows back --
  `runs` (scoped `job='poll'`), `signal_reports` and `poller_sessions`.
  Those three are permanent and research is where analysis reads them
  (ADR 084's `coverage_pct`). Skip nightly and research silently stops
  accumulating them.

**No SSH tunnel is involved.** `--serving` resolves `DATABASE_URL_SERVING`,
which is localhost on the Pi, and `pull_live_records` runs inside nightly on
the workstation. The reverse tunnel used for the arm-3 experiments is not
part of this path.

## Conventions

- pandas, `float64` in compute, `numeric(12,4)` / `numeric(12,6)` in Postgres
- One ticker per `core/` function call
- DataFrame column names == SQL column names, no translation layer
- Never mutate in place, always return a new object
- Round prices to 4 decimals before any comparison
- `rich.progress` for anything over 30 seconds; checkpoint anything over 10 minutes

---

## Price series

Two series, different purposes. Getting this wrong corrupts every signal.

| Purpose | Series |
|---|---|
| Indicator computation (bands, stochastic, ATR, SMA, drawdown) | Split-adjusted `close` |
| Return measurement | Total-return `adj_close` |
| Live band comparison | Split-adjusted |

**Exception:** `realized_vol` takes total-return adjusted close, because it measures return dispersion rather than price level. This is the only place the two mix inside one module. It requires a comment in the code.

---

## Testing

Write the test before the implementation for anything in `core/`.

Coverage gate: **90% on `core/` only.** No repo-wide target.

Five tests carry the correctness load. Do not weaken any of them:

1. Look-ahead: the shift ladder plus the **signature probe**. The probe is the real guarantee — `detect` may read only `low`, `high`, `ts`, `ticker` from the bar, and receives one indicator row, never a frame. Never widen that signature.
2. Signal path parity (`detect` vs `breach_live` on a simulated intraday path)
3. Determinism (identical config → identical output)
4. Exit invariants (property-based). `mfe >= realized_return` is the sharp one. MFE is **not** clamped at zero — negative MFE is real and DESIGN §5.6 depends on it.
5. Split leakage (structural date bounds + purged fold check)

See `docs/TESTS.md` §3.

---

## Alembic

**The user has not used Alembic before. Treat every migration task as a teaching moment.**

For every migration:

- Explain what the command does *before* running it
- Show the generated file and walk through each line
- Explain what `upgrade()` and `downgrade()` do in that specific case
- Show how to verify (`cscan db status`, `\d tablename`)
- **Never** run `--autogenerate` without reading the output aloud first — it misses index and constraint changes and sometimes produces destructive operations

**Never invoke bare `alembic`.** `alembic.ini:89` still holds the template placeholder `sqlalchemy.url = driver://user:pass@localhost/dbname`, and `db/migrations/env.py` only overrides it from `CAPSCAN_ALEMBIC_URL` / `DATABASE_URL_RESEARCH` **in the environment**. `cscan db *` loads `.env.local` first (`jobs/db.py::_load_env`) and sets that variable; a bare shell has not, so `alembic current` dies with `NoSuchModuleError: Can't load plugin: sqlalchemy.dialects:driver`. This line previously said "verify with `alembic current`" and cost a real session that exact traceback.

| Want | Run |
|---|---|
| Current revision | `cscan db status` |
| Apply | `cscan db migrate` |
| Undo one | `cscan db rollback --yes` |
| Push `ExitParams` to the serving views | `cscan db sync-config` |
| Provision the MCP read-only role | `cscan db grant-readonly --password <pw>` |

**Serving's `serving_config.config_hash` is the cutover, and TWO commands
write it.** ADR 115 has `web/lib/db.ts` set the hash per connection from
that row and every serving view filters on it, so the instant it names a
generation the site answers from that generation -- rows or no rows. It
blanked the home page twice on 2026-09-10, four minutes and twenty-six,
every command reporting success and the page returning 200 both times.

- **`cscan db sync-config` writes BOTH stores.** It opens with
  `db_io.get_engine()` (research) and the serving write is further down,
  so reading the first half gives exactly the wrong answer.
- **`cscan sync` writes it too.** It was table 5 of 15, ahead of `bars`,
  `indicators`, `runs` and `events` -- so a full sync flipped serving in
  its first minute and spent hours fetching the rows. It is now **last**,
  pinned by two tests in `test_sync.py`.

**Run `db sync-config` after `cscan sync`, never before**, and restart
`capitalscan-web` afterwards -- correcting the row alone leaves the pool
serving the old value. Verify by counting *rendered rows*, not the HTTP
status. -> `OPERATIONS.md`

**`cscan db sync-config` is not optional after a threshold change.**
`v_positions` reads its exit policy from the one-row `serving_config` table
rather than from SQL literals (ADR 115), so sweeping `exit_stoch_threshold`
moves the backtest and leaves the position page reporting the old number
until this runs. `test_v_positions_config.py::test_the_stored_row_matches_
the_live_config` fails when the two disagree and names this command.

`cscan db migrate` applies to **both** databases by default. Single-target requires an explicit flag. Forgetting the second database is the main way this goes wrong. A target whose env var is unset is skipped with a visible `skip <target>: <VAR> not set`, so read the output rather than assuming both ran.

---

## Frontend

**Read the frontend-design skill before writing any component.** It is Anthropic's general design-guidance skill: how to avoid templated-looking output, pair a display and body face deliberately, pick one signature element, spend boldness in one place.

**It carries no CapitalScan tokens.** This line and `DESIGN.md` §11.7 both claimed it held "this environment's design tokens" until 2026-08-18, when someone read it. There is no palette, no type scale, and no spacing system in it. The design constraints are already here and in `DESIGN.md` §11.6-11.9: dense instrument panel, monospace numerals, dark by default, colour as meaning, five states per data component.

The skill's own rule settles how the two combine: *"where the brief pins down a visual direction, follow it exactly."* The brief is pinned. The skill governs process, not palette.

It is a plugin skill, so it lives under `~/.claude/plugins/`, not `~/.claude/skills/`. Invoke it as `frontend-design:frontend-design`.

Design direction: dense instrument panel, not a marketing page. Monospace for all numbers. Dark by default. Color carries meaning only. Every data component handles five states: loading, empty, suppressed, stale, error.

`lightweight-charts` for price and stochastic panels. `recharts` for statistical charts.

---

## MCP server

`cscan mcp serve` (127.0.0.1:8787), `cscan mcp tools` to print the generated
schemas. Full setup, token rotation, and client configuration in
`docs/MCP_SETUP.md`.

Three things that bite:

- **It refuses to start without `MCP_BEARER_TOKEN`.** By design (ADR 027).
- **`DATABASE_URL_MCP` unset is a development-only state.** The server falls
  back to the read-write research role and says so. `cscan db grant-readonly`
  provisions `capscan_ro`.
- **Behind a domain, pass `allowed_hosts`.** The SDK's DNS-rebinding guard
  answers `421 Misdirected Request` on a Host mismatch, which reads like a
  routing fault rather than a policy one.

`mcp/` may not import `sqlalchemy` or `db_io`, and no tool may make two
handler calls or branch after one. Both are tests, not conventions — ADR 027
requires the server to add no query logic.

## Chat and tools

The response validator requires **sourcing**, not advice avoidance. This is an advisory system; notifications and reports both state what fired and what historically followed.

Passes:
> TSM fired confluence-low today in the 10-20% drawdown bucket. That cell resolved up 3% within 5 sessions in 51% of 340 effective cases against a 39% baseline, CI 46-56.

Fails:
> TSM looks like a good buy here.

Absolute carve-out, no exceptions: **no claims about the user's financial situation, tax position, or suitability.** Nothing in the database sources those.

---

## What "done" means

A task is done when its acceptance criterion in `docs/BUILD.md` passes, not when the code looks finished.

Phase gates are in `docs/TESTS.md` §10. Do not advance past a gate that has not passed.

**Holdout data is evaluated exactly once, at the end, and published whatever it says.**
