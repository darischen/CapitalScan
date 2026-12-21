"""CapitalScan command-line interface."""

import dataclasses
import time
from datetime import date, datetime, timedelta
from datetime import time as dtime
from pathlib import Path
from typing import Annotated, Any, Optional

import typer
from rich.console import Console

from capitalscan.core.config import DEFAULT_VARIANCE

console = Console()

app = typer.Typer(help="CapitalScan event-study engine")

# `jobs.config.resolve_config`'s own default (`config_file="config.toml"`)
# reads the process CWD, which would make a command's resolved config depend
# on the directory the user happened to be standing in when they typed
# `cscan ...` (see `test_jobs_config.py`'s module docstring — the whole
# reason every test there pins an explicit path). The CLI pins the repo
# root instead: `cli.py` lives at `<repo_root>/capitalscan/jobs/cli.py`, so
# two `.parent` calls land on `<repo_root>`, matching the `REPO_ROOT`
# pattern already used in `jobs/db.py`, `jobs/ingest.py`, and `jobs/verify.py`.
_CONFIG_FILE = str(Path(__file__).resolve().parent.parent.parent / "config.toml")


def _resolve_config_or_exit(cli_overrides: Optional[dict] = None):
    """The one call site for `jobs.config.resolve_config` (ADR 091, BUILD
    §0.5). Every command that consumes a config dataclass routes through
    here instead of constructing `Config()` / `IndicatorParams()` / etc.
    directly, so a `config.toml` or `CAPSCAN_*` env var the user set is
    actually honored.

    A `ConfigError` is deliberate, not a bug (see `jobs/config.py`'s module
    docstring): malformed input must raise rather than default, because
    `config_hash` is stamped on every generated row, and a silently
    defaulted config produces a hash asserting parameters that never ran.
    Caught here and turned into the same clean-error idiom every other
    command uses, so it reaches the terminal as a message and a non-zero
    exit, never a traceback.
    """
    from capitalscan.jobs.config import ConfigError, resolve_config

    try:
        return resolve_config(cli_overrides=cli_overrides, config_file=_CONFIG_FILE)
    except ConfigError as exc:
        console.print(f"[red]error[/red]: config resolution failed — {exc}")
        raise typer.Exit(code=1) from None


def _resolve_tickers(tickers: Optional[str]) -> list[str]:
    """`--tickers TSM,NVDA` if given, else every active ticker already on file.

    Falling back to the `tickers` table (not `data/universe_union.csv`)
    keeps this in sync with whatever `cscan tickers --refresh` or an
    earlier `ensure_tickers()` call actually wrote — the CSV is a frozen,
    manually-reviewed artifact (ADR 055), not a live query source.
    """
    from capitalscan.jobs import db_io

    if tickers:
        return [t.strip().upper() for t in tickers.split(",") if t.strip()]

    from sqlalchemy import text

    engine = db_io.get_engine()
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT ticker FROM tickers WHERE is_active")).fetchall()
    if not rows:
        console.print(
            "[red]error[/red]: no --tickers given and no active tickers on file. "
            "Run `cscan tickers --refresh` first, or pass --tickers explicitly."
        )
        raise typer.Exit(code=1)
    return [r[0] for r in rows]


@app.command()
def calendar(
    through: int = typer.Option(2027, help="Last year to include"),
) -> None:
    """Populate NYSE trading calendar."""
    from capitalscan.jobs import ingest

    report = ingest.run_calendar(through)
    console.print(f"calendar: wrote {report.rows_written} trading_days rows through {through}")


@app.command()
def tickers(
    refresh: bool = typer.Option(False, help="Refresh ticker list from data source"),
) -> None:
    """Sync ticker reference data."""
    from capitalscan.jobs import ingest

    if not refresh:
        console.print("[yellow]nothing to do[/yellow]: pass --refresh")
        raise typer.Exit(code=1)
    report = ingest.run_tickers_refresh()
    console.print(f"tickers: upserted {report.rows_written} rows ({len(report.tickers)} tickers)")


@app.command()
def bars(
    daily: bool = typer.Option(False, help="Fetch daily bars"),
    hourly: bool = typer.Option(False, help="Fetch hourly bars"),
    backfill: bool = typer.Option(False, help="Full hourly backfill (ignores --lookback)"),
    lookback: int = typer.Option(5, help="Days to look back"),
    tickers: Optional[str] = typer.Option(None, help="Comma-separated ticker list"),
    five_min: bool = typer.Option(
        False,
        "--5m",
        help=(
            "Capture Yahoo's 5-minute bars into bars_5m (ADR 218): each ticker from its "
            "latest stored bar, the full 59 days Yahoo serves for one with none"
        ),
    ),
) -> None:
    """Fetch OHLCV data."""
    from capitalscan.jobs import ingest

    if not daily and not hourly and not five_min:
        console.print("[red]error[/red]: pass --daily, --hourly and/or --5m")
        raise typer.Exit(code=1)

    resolved = _resolve_tickers(tickers)
    end = date.today()
    if daily:
        start = end - timedelta(days=lookback)
        report = ingest.run_bars_daily(resolved, start, end)
        console.print(
            f"bars --daily: {report.rows_written} written, "
            f"{report.rows_rejected} rejected, {report.rows_flagged} flagged"
        )
    if hourly:
        # ADR/DESIGN §4.4: Yahoo caps hourly history at 730 days regardless
        # of --backfill; `run_bars_hourly` windows internally either way.
        start = end - timedelta(days=730 if backfill else lookback)
        console.print(f"[dim]hourly: fetching from {start} to {end}[/dim]")
        report = ingest.run_bars_hourly(resolved, start, end)
        console.print(
            f"bars --hourly: {report.rows_written} written, "
            f"{report.rows_rejected} rejected, {report.rows_flagged} flagged"
        )
    if five_min:
        # `--lookback` and `--backfill` do not apply: each ticker starts
        # from its own latest stored bar, so the first run is the backfill.
        # It stops at the session before the last closed one, as the
        # nightly does: that session's volume has settled.
        from capitalscan.jobs import bars_5m as bars_5m_mod
        from capitalscan.jobs import db_io
        from capitalscan.jobs.poll import _now_et

        engine = db_io.get_engine()
        now = _now_et()
        report = bars_5m_mod.run_bars_5m(
            engine, resolved, _nightly_end(engine, now), now.date(), echo=console.print
        )
        console.print(f"bars --5m: {report.rows_written} written, {report.rows_rejected} rejected")


@app.command()
def actions(
    lookback: int = typer.Option(30, help="Days to look back"),
    tickers: Optional[str] = typer.Option(None, help="Comma-separated ticker list"),
) -> None:
    """Fetch corporate actions (splits, dividends).

    `--lookback` bounds the **incremental** window only. A ticker with no
    rows on file still gets its whole history, because that is the only
    thing `yf.Ticker(t).actions` returns and a partial history is worse
    than a slow first fetch.
    """
    from capitalscan.jobs import ingest

    resolved = _resolve_tickers(tickers)
    # **Passed through.** This option was declared and then dropped on the
    # floor -- `run_actions` took its own default and `--lookback 90` did
    # nothing, silently. Same shape as `fetch_listed` taking `exchange`,
    # using it for the cache key and calling `_fetch_rows()` with none.
    end = date.today()
    report = ingest.run_actions(resolved, start=end - timedelta(days=lookback), end=end)
    console.print(f"actions: upserted {report.rows_written} rows for {len(report.tickers)} tickers")


@app.command()
def market(
    lookback: int = typer.Option(5, help="Days to look back"),
) -> None:
    """Fetch market indices (SPX, VIX)."""
    from capitalscan.jobs import ingest

    report = ingest.run_market(lookback_days=lookback)
    console.print(f"market: upserted {report.rows_written} market_days rows")


@app.command()
def shares(
    since_last: bool = typer.Option(False, help="Only fetch new filings"),
    tickers: Optional[str] = typer.Option(None, help="Comma-separated ticker list"),
) -> None:
    """Fetch shares outstanding from SEC XBRL."""
    from capitalscan.jobs import ingest

    resolved = _resolve_tickers(tickers)
    report = ingest.run_shares(resolved)
    console.print(f"shares: upserted {report.rows_written} rows for {len(report.tickers)} tickers")


@app.command()
def earnings(
    historical: bool = typer.Option(False, help="Backfill historical earnings from SEC"),
    forward: int = typer.Option(0, help="Days forward to fetch from Finnhub"),
    tickers: Optional[str] = typer.Option(None, help="Comma-separated ticker list"),
) -> None:
    """Fetch earnings dates."""
    from capitalscan.jobs import ingest

    if not historical and forward <= 0:
        console.print("[red]error[/red]: pass --historical and/or --forward N")
        raise typer.Exit(code=1)
    resolved = _resolve_tickers(tickers)
    report = ingest.run_earnings(resolved, historical=historical, forward_days=forward)
    console.print(
        f"earnings: upserted {report.rows_written} rows for {len(report.tickers)} tickers"
    )


def compute_chunk_default() -> int:
    """`compute.INDICATOR_CHUNK_SIZE`, read lazily.

    `jobs.compute` imports pandas and the indicator registry, and this
    module is imported to render `--help`. Reading the constant at call
    time keeps `cscan --help` from paying for that.
    """
    from capitalscan.jobs import compute

    return compute.INDICATOR_CHUNK_SIZE


@app.command()
def indicators(
    lookback: int = typer.Option(5, help="Days to look back"),
    only: Optional[str] = typer.Option(
        None, help="Not yet supported: compute_all runs the full registry"
    ),
    tickers: Optional[str] = typer.Option(None, help="Comma-separated ticker list"),
    workers: int = typer.Option(1, help="ProcessPoolExecutor workers; 1 runs serially"),
    chunk_size: int = typer.Option(
        compute_chunk_default(),
        "--chunk-size",
        help="Tickers computed and written as one unit; bounds peak memory",
    ),
) -> None:
    """Compute technical indicators."""
    from capitalscan.jobs import compute

    if only:
        console.print("[yellow]note[/yellow]: --only is not implemented; computing every indicator")
    config = _resolve_config_or_exit()
    resolved = _resolve_tickers(tickers)
    end = date.today()
    start = end - timedelta(days=lookback)
    report = compute.run_indicators(
        resolved,
        start,
        end,
        params=config.indicators,
        max_workers=workers,
        chunk_size=chunk_size,
    )
    console.print(
        f"indicators: {report.rows_written} written, {report.rows_flagged} tickers skipped "
        f"(insufficient history)"
    )


@app.command()
def predict(
    since: Optional[str] = typer.Option(None, help="Earliest signal_date to score (YYYY-MM-DD)"),
    lookback: int = typer.Option(45, help="Days back from the newest event, when --since is unset"),
    clear: bool = typer.Option(False, help="Delete this config's predictions and exit"),
    from_artifact: bool = typer.Option(
        False,
        "--from-artifact",
        help="Score from the last saved fit instead of refitting (~11 min -> seconds)",
    ),
    serving: bool = typer.Option(
        False,
        "--serving",
        help=(
            "Score the SERVING store instead of research. For the Pi, which "
            "holds the poller's fires and can run the numpy forward pass "
            "without torch (ADR 181). Implies --from-artifact: fitting needs "
            "labels the serving store does not carry."
        ),
    ),
    universe: str = typer.Option(
        "trade",
        "--universe",
        help=(
            "Which events to score: trade (fitted), watch (adds in_watch), "
            "all (every event). watch and all are COSMETIC -- the model is "
            "not fitted on them (ADR 183)"
        ),
    ),
    publish: bool = typer.Option(
        False,
        "--publish",
        help=(
            "After a refit, copy the artifact to serving's model_artifact so "
            "the Pi can score with it (ADR 185). Off by default; weekly "
            "publishes on its own. Refused with --from-artifact or --serving."
        ),
    ),
) -> None:
    """Write calibrated p_touch predictions for recent events (ADR 174).

    Fits the four-task model on train, calibrates on validate, and upserts
    one row per recent event. The fit is 24 model fits and takes about
    eleven minutes.

    `--from-artifact` skips it and scores from what the last fit wrote
    (ADR 181), which is milliseconds. Use it when a signal has just fired
    and should carry a probability now; use the default when the labels
    have moved, which is what `nightly` does.

    It refuses rather than silently refitting when the artifact does not
    match this config and commit -- a fast path that quietly becomes an
    eleven-minute one is worse than an error, and it would hide the change
    that invalidated the model.
    """
    from datetime import date as _date

    from capitalscan.jobs import artifact as artifact_mod
    from capitalscan.jobs import db_io
    from capitalscan.jobs import predict as jp
    from capitalscan.research import features as feat

    # Built here rather than at module scope: `research.features` pulls
    # pandas and sqlalchemy, and paying that on every `cscan --help` to
    # populate three strings is not a trade worth making.
    filters = {
        "trade": feat.TRADE_ONLY,
        "watch": feat.TRADE_OR_WATCH,
        "all": feat.ANY_UNIVERSE,
    }
    if universe not in filters:
        console.print(
            f"[red]unknown --universe {universe!r}[/red]. Valid: {', '.join(sorted(filters))}."
        )
        raise typer.Exit(code=2)

    # **`--publish` ships a refit, so it needs one.** Found 2026-09-10: a
    # manual refit across a `config_hash` change never reached serving, and
    # the Pi refused to score. With no fit in this run there is nothing new
    # to ship, and re-publishing a loaded file would hide which run made it.
    if publish and (from_artifact or serving):
        console.print(
            "[red]--publish needs a refit[/red]: it cannot be combined with "
            "--from-artifact or --serving."
        )
        raise typer.Exit(code=2)

    config = _resolve_config_or_exit()
    from capitalscan.jobs.config import config_hash as _hash

    chash = _hash(config)

    # **`--serving` implies `--from-artifact`, and refusing is wrong here.**
    # Fitting reads `peak_ret_*` and the other labels, which the serving
    # store does not carry -- it holds the subset a reader needs, not the
    # training population. So the combination is not merely slow, it cannot
    # work, and silently fitting against a label-less frame would produce a
    # model trained on nothing rather than an error.
    engine = None
    if serving:
        from capitalscan.jobs import sync as sync_job

        if not from_artifact:
            from_artifact = True
            console.print(
                "[dim]--serving implies --from-artifact: the serving store "
                "carries no labels to fit on[/dim]"
            )
        engine = sync_job.serving_engine()

        # **Pull the published artifact down first (ADR 185).** On the Pi
        # there is no local fit to fall back on -- nothing there ever runs
        # `weekly` -- so without this the first `--serving` run on a fresh
        # box fails with "no artifact" and stays failed.
        #
        # A no-op when the local copy already matches, which matters
        # because the poller asks on a 20-second cadence and the payload is
        # 3.6 MB.
        from capitalscan.jobs import artifact as _art

        if _art.fetch(engine, chash) is None:
            console.print(
                "[yellow]no published artifact[/yellow] for this generation. "
                "The weekly refit publishes one."
            )

    if clear:
        # **Both stores (2026-09-25).** Clearing research alone left serving
        # holding the old rows, and the rescore's new ids then failed
        # serving's unique `predictions_event_id` on the next sync. No
        # serving URL is a development box, where research is all there is.
        import os

        from capitalscan.jobs import sync as sync_job

        db_io._load_env()
        serving_store = (
            sync_job.serving_engine() if os.environ.get("DATABASE_URL_SERVING") else None
        )
        try:
            cleared = jp.clear_predictions(db_io.get_engine(), chash, serving=serving_store)
        except ValueError as exc:
            # Refusing is the correct outcome, not an error to swallow: the
            # first version failed with a raw ForeignKeyViolation and the
            # run carried on, leaving two models' predictions in one table.
            console.print(f"[red]refused[/red]: {exc}")
            raise typer.Exit(code=1) from exc
        served = "not configured" if cleared.serving is None else str(cleared.serving)
        console.print(
            f"predict: deleted {cleared.research} predictions on research, "
            f"{served} on serving, for config {chash}"
        )
        return

    parsed = _date.fromisoformat(since) if since else None
    try:
        report = jp.run_predict(
            engine=engine,
            config_hash=chash,
            since=parsed,
            lookback_days=lookback,
            from_artifact=from_artifact,
            universe=filters[universe],
        )
    except artifact_mod.StaleArtifact as exc:
        console.print(f"[red]refused[/red]: {exc}")
        console.print("Run `cscan predict` without --from-artifact to refit.")
        raise typer.Exit(code=1) from exc
    console.print(f"predict: {report.summary()}")
    # Zero new rows with rows kept is a quiet night, not a fault: predictions
    # are written once (DECISIONS.md, 2026-09-17), so the lookback's earlier
    # rows are expected to be there already.
    if report.rows_written == 0 and report.rows_kept == 0:
        console.print("[yellow]warning[/yellow]: no predictions written")

    if publish:
        # `run_predict` survives a failed save by design, and the default
        # path would then still hold an older fit. Publishing that is the
        # exact mix-up this flag exists to remove.
        if report.artifact_path.startswith("not written"):
            console.print(f"[red]not published[/red]: artifact {report.artifact_path}")
            raise typer.Exit(code=1)
        # Fatal here, unlike `weekly`: the flag was asked for, and exit 0
        # would leave the Pi refusing with nothing saying why.
        from capitalscan.jobs import sync as sync_job

        try:
            size = artifact_mod.publish(sync_job.serving_engine(), expected_config_hash=chash)
        except Exception as exc:  # noqa: BLE001 - reported and fatal
            console.print(f"[red]artifact publish failed[/red]: {exc}")
            raise typer.Exit(code=1) from exc
        console.print(f"artifact published to serving: {size:,} bytes")


@app.command()
def outcomes(
    show: bool = typer.Option(False, help="Print the forward log's score and exit"),
) -> None:
    """Score written predictions against what actually happened (DESIGN 7.8).

    The forward log. Every other number about this model comes from a split
    that has been reused; a prediction recorded before its outcome existed
    is the one kind of evidence that cannot be contaminated. Idempotent and
    cheap -- safe to run nightly.
    """
    from capitalscan.jobs import outcomes as oc

    if show:
        s = oc.score()
        if not s["n"]:
            console.print("outcomes: nothing resolved yet")
            return

        # Every aggregate is nullable and for different reasons: `pinball`
        # is NULL for rows written before the quantile fan was stored, and
        # `brier` is NULL if a prediction carried no `p_touch_3`. Printing
        # "n/a" says which is missing; a crash says nothing.
        def num(key: str, places: int) -> str:
            value = s[key]
            return "n/a" if value is None else f"{value:.{places}f}"

        console.print(
            f"outcomes: n={s['n']}  Brier={num('brier', 5)}  "
            f"base={num('base_rate', 4)}  pinball={num('pinball', 6)}  "
            f"({s['first_pred']} to {s['last_pred']})"
        )
        return

    report = oc.run_outcomes()
    console.print(f"outcomes: {report.summary()}")


@app.command(name="outcomes-exclude")
def outcomes_exclude(
    ids: str = typer.Argument(..., help="Comma-separated prediction ids"),
    reason: str = typer.Option(..., help="Short machine-readable reason, e.g. split_corrupt_bars"),
    detail: str | None = typer.Option(None, help="One line a later reader needs"),
) -> None:
    """Set forward-log rows aside because their inputs were corrupt (ADR 210).

    The rows stay; every reader that measures the model skips them. Writes
    research; `cscan sync` carries the table to serving.
    """
    from capitalscan.jobs import exclusions as ex

    parsed = [int(s) for s in ids.replace(" ", "").split(",") if s]
    report = ex.exclude(parsed, reason, detail)
    console.print(f"outcomes-exclude: {report.summary()}")


@app.command()
def breadth() -> None:
    """Recompute universe breadth and report the ranking gate (ADR 176).

    Breadth is the fraction of the universe whose 20-day average sits above
    its 200-day. Below `StatsParams.breadth_rank_floor` the model's ranking
    has held (AUC 0.626); at or above it discrimination falls to a coin
    flip and only the calibrated probability is usable.
    """
    from capitalscan.jobs import breadth as br

    report = br.run_breadth()
    console.print(f"breadth: {report.summary()}")


@app.command()
def universe(
    quarter: Optional[str] = typer.Option(None, help="Quarter to evaluate (e.g. 2026Q3)"),
    tickers: Optional[str] = typer.Option(None, help="Comma-separated ticker list"),
) -> None:
    """Evaluate universe membership criteria."""
    from capitalscan.jobs import compute

    if not quarter:
        console.print("[red]error[/red]: --quarter is required (e.g. 2026Q3)")
        raise typer.Exit(code=1)
    config = _resolve_config_or_exit()
    resolved = [t.strip().upper() for t in tickers.split(",")] if tickers else None
    # `config`, not `up`: the row's `config_hash` is over the whole Config
    # (d4a17c93f60b). Passing only `up` would tag rows 'unknown'.
    report = compute.run_universe(quarter, tickers=resolved, config=config)
    console.print(f"universe: evaluated {len(report.tickers)} tickers as of {quarter}")


@app.command()
def events(
    lookback: int = typer.Option(5, help="Days to look back"),
    tickers: Optional[str] = typer.Option(None, help="Comma-separated ticker list"),
    workers: int = typer.Option(
        1,
        "--workers",
        help=(
            "Tickers detected in parallel, spawn-mode processes. Defaults to 1, "
            "which is the nightly's shape: a five-day window over a few hundred "
            "tickers is not worth the process startup. Use it for a rebuild."
        ),
    ),
) -> None:
    """Detect signal events."""
    from capitalscan.jobs import compute

    config = _resolve_config_or_exit()
    resolved = _resolve_tickers(tickers)
    end = date.today()
    start = end - timedelta(days=lookback)
    # `--lookback` has a hard floor here that no other command has, and
    # overshooting it costs a full scan before anything raises.
    # `jobs.config.split_key_for` refuses any `signal_date` before
    # `event_start` — deliberately, since labelling a pre-2010 row `train`
    # is a leakage bug — but it fires per row inside `run_events`'s build
    # loop, minutes in. `--lookback 6100` on 2026-08-14 asked for
    # 2009-12-01 and died there with 0 rows written.
    #
    # Clamping the requested *window* is a different thing from
    # mislabelling a *row*, so the guard downstream stays exactly as
    # strict. Printed rather than silent: a run that quietly covers less
    # history than asked for is the kind of thing that gets discovered
    # much later, in a population that is short at one end.
    event_start = date.fromisoformat(config.splits.event_start)
    if start < event_start:
        console.print(
            f"[yellow]note[/yellow]: --lookback {lookback} reaches {start.isoformat()}, "
            f"before SplitParams.event_start {event_start.isoformat()}; "
            f"clamping start to {event_start.isoformat()}"
        )
        start = event_start
    report = compute.run_events(resolved, start, end, config=config, max_workers=workers)
    console.print(
        f"events: {report.rows_written} written, "
        f"{report.rows_flagged} bars skipped (null indicator)"
    )


# Columns `_load_bars_by_ticker` selects off `indicators` for the harness's
# `bars_by_ticker` shape (research/harness.py module docstring: "bars *and*
# indicators merged, one frame per ticker"). Named here, not inlined into
# the SQL string, so the list is legible and `interval`/`computed_at`/
# `run_id` (present on the table but not indicator *values*) are never
# accidentally swept into the no-look-ahead check's shift ladder — that
# check treats every column outside `harness._BAR_COLUMNS` as an indicator
# column to shift, so an unfiltered `SELECT *` would corrupt it.
_BACKTEST_INDICATOR_COLUMNS = [
    "bb_mid",
    "bb_upper",
    "bb_lower",
    "bb_pctb",
    "bb_width",
    "bb_width_pct",
    "k_fast",
    "d_fast",
    "k_full",
    "d_full",
    "k_cross_up",
    "k_cross_down",
    "sma_200",
    "sma200_slope_60",
    "atr_14",
    "rv_20d",
    "rv_pct_252d",
    "vol_z_20d",
    "dd_52w",
    "days_to_earnings",
]


def _prior_clean_default_run_exists(engine, config_hash: str) -> bool:
    """ADR 059's `--sweep` ordering gate: "the first backtest run uses a
    single default config... before any sweep executes."

    "Clean" here means all three of:
      - `status = 'ok'` — the run completed without `BacktestRunFailed`
        (a config-level fault would leave `status = 'failed'`).
      - `notes IS NULL` — `backtest()` below writes a non-null note the
        moment even one ticker fails (`BacktestReport.failed_tickers`), so
        a run that "succeeded" but silently dropped 50 of 600 tickers does
        not count as clean either. ADR 059 exists precisely to catch a
        buggy engine before a sweep; a run with unexplained per-ticker
        failures is exactly the "buggy engine" case it is guarding against.
      - `params->>'full_universe' = 'true'` — a `--tickers` debug run is a
        deliberate subset (see `run_backtest`'s own `full_universe`
        docstring) and never asserts coverage of the whole trade universe,
        so it cannot stand in for the full-universe validation ADR 059
        requires before an 18-config sweep.

    `config_hash` matching is the fourth leg: this checks for a clean run
    of *the current default config specifically*, not any prior backtest
    run — a clean run of some other config says nothing about whether this
    one behaves.
    """
    from sqlalchemy import text

    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT 1 FROM runs WHERE job = 'backtest' AND status = 'ok' "
                "AND notes IS NULL AND params->>'config_hash' = :chash "
                "AND params->>'full_universe' = 'true' LIMIT 1"
            ),
            {"chash": config_hash},
        ).fetchone()
    return row is not None


def _chunk_already_done(
    engine, config_hash: str, chunk: int, of: int, *, since: datetime | None = None
) -> bool:
    """Has this compute-phase chunk already landed cleanly?

    The same shape as `_sweep_config_already_done` below, at a finer grain:
    that one checkpoints a sweep at one config per unit, this checkpoints a
    single config's compute phase at one *chunk of tickers* per unit.

    Matched on `(config_hash, chunk, of)` together, not on `chunk` alone.
    `of` is in the key because a chunk index means nothing without the split
    it came from -- rerunning with a different `--chunk-size` produces a
    different partition of the same tickers, and "chunk 3 of 13" is not the
    work "chunk 3 of 26" would do. Without `of`, changing the chunk size on
    a resume would skip work that was never done.

    `events` writes are idempotent on the natural key, so a chunk re-run is
    wasted time and never wrong. That asymmetry is why this check is allowed
    to be conservative: a false negative costs minutes, a false positive
    loses a slice of the universe silently.

    **`since` (added 2026-09-13, `weekly` only).** `(config_hash, chunk,
    of)` alone is unbounded in time: the config hash barely ever changes
    week to week, so without a floor this matched `backtest_compute` rows
    from the unrelated 2026-09-10 manual cutover backtest (same config,
    same default `--chunk-size`, same 59-chunk partition) and `weekly`
    reported every chunk "already done" without recomputing a single
    label. Ad hoc `cscan backtest --phase compute` leaves `since` unset —
    its own docstring promises a resume "across a day", which a floor
    would break.
    """
    from sqlalchemy import text

    sql = (
        "SELECT 1 FROM runs WHERE job = 'backtest_compute' AND status = 'ok' "
        "AND params->>'config_hash' = :chash "
        "AND params->>'chunk' = :chunk AND params->>'of' = :of"
    )
    params: dict[str, object] = {"chash": config_hash, "chunk": str(chunk), "of": str(of)}
    if since is not None:
        sql += " AND started_at >= :since"
        params["since"] = since
    with engine.connect() as conn:
        row = conn.execute(text(sql + " LIMIT 1"), params).fetchone()
    return row is not None


def _run_backtest_compute_chunked(
    engine,
    resolved: list[str],
    config,
    chash: str,
    *,
    workers: int,
    cosmetic: bool,
    chunk_size: int,
    quiet: bool,
    since: datetime | None = None,
) -> tuple[int, int, int, dict[str, str]]:
    """The checkpointed compute pass shared by `cscan backtest --phase
    compute` and `weekly` (2026-09-13, after `cscan weekly` OOM-killed on
    `wivie` at 7.47GB RSS on a 7.6GB box: a monolithic `run_backtest` call
    over the whole universe holds every ticker's frame in memory until one
    final write, so peak memory grows with the universe, not with
    `--chunk-size`).

    Splits `resolved` into fixed-size chunks, writes each as its own
    `backtest_compute` `runs` row via `run_backtest(..., full_universe=False)`,
    and skips a chunk `_chunk_already_done` reports clean -- the exact same
    checkpoint shape `--phase compute` already used, now with a second
    caller. `cofire_count` is not written here (see `finalize_cofire`); the
    caller runs that afterward.

    `since` is forwarded to `_chunk_already_done` unchanged -- `None` for
    ad hoc `--phase compute` (unbounded resume, matching its own docstring),
    `weekly_period_start_utc()` for `weekly` (this week's compute only; see
    `_chunk_already_done`'s docstring for why an unbounded check silently
    reused a three-day-old backtest's chunks).

    Returns `(n_run, n_done, rows_written, failed_tickers)`, the union of
    every chunk's `BacktestReport.failed_tickers` -- the caller decides how
    to treat a partial failure, same as the single-call path used to.
    """
    from capitalscan.jobs import ingest
    from capitalscan.research.backtest import run_backtest

    chunks = [resolved[i : i + chunk_size] for i in range(0, len(resolved), chunk_size)]
    n_done = n_run = 0
    rows_written = 0
    failed_tickers: dict[str, str] = {}
    for i, chunk in enumerate(chunks, start=1):
        if _chunk_already_done(engine, chash, i, len(chunks), since=since):
            n_done += 1
            continue
        params = {
            "config_hash": chash,
            "phase": "compute",
            "chunk": i,
            "of": len(chunks),
            "n_tickers": len(chunk),
            "workers": workers,
        }
        with ingest.run_job(engine, "backtest_compute", params) as report:
            bt = run_backtest(
                chunk,
                config,
                report.run_id,
                engine=engine,
                max_workers=workers,
                full_universe=False,
                include_out_of_universe=cosmetic,
                quiet=quiet,
                # Safe here: this path's harness reads by `config_hash`
                # (`_load_events_for_config`), never by `run_id`.
                skip_unchanged=True,
            )
            report.rows_written = bt.rows_written
            if bt.failed_tickers:
                report.notes = f"{len(bt.failed_tickers)} ticker(s) failed: " + ", ".join(
                    sorted(bt.failed_tickers)[:10]
                )
        n_run += 1
        rows_written += bt.rows_written
        failed_tickers.update(bt.failed_tickers)
        console.print(f"  chunk {i}/{len(chunks)}: {bt.rows_written} rows ({len(chunk)} tickers)")
    return n_run, n_done, rows_written, failed_tickers


def _sweep_config_already_done(engine, config_hash: str) -> bool:
    """Task 12's per-config checkpoint/resume check for `--sweep`.

    Mirrors `_prior_clean_default_run_exists` exactly, but scoped to
    `job = 'backtest_sweep'` rather than `job = 'backtest'` — a sweep
    member and the Task 11 default-config run are different jobs in the
    `runs` table on purpose, so a clean default run is never mistaken for a
    completed sweep member (which would wrongly skip every one of the 18
    configs) and a completed sweep member is never mistaken for the
    default-config run the ADR 059 gate above looks for.

    A full-universe sweep run of ~20 minutes' write phase per config makes
    18 configs ~6 hours (BUILD §9.10, CONSTRAINTS.md), well past CLAUDE.md's
    10-minute checkpoint threshold. `run_backtest`'s single `db_io.upsert`
    at the end of each config's dispatch is that config's checkpoint unit:
    it either lands whole or not at all. This function is what lets a
    rerun after an interrupt recognize "config 7 already has a clean,
    full-universe `runs` row" and skip straight to resuming at 8, instead
    of either re-running (correct but ~20 minutes wasted per already-done
    config, since `events` writes are idempotent on `(config_hash, ticker,
    signal_date, signal_type, entry_kind)`) or — worse — silently skipping
    a config that never actually finished.
    """
    from sqlalchemy import text

    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT 1 FROM runs WHERE job = 'backtest_sweep' AND status = 'ok' "
                "AND notes IS NULL AND params->>'config_hash' = :chash "
                "AND params->>'full_universe' = 'true' LIMIT 1"
            ),
            {"chash": config_hash},
        ).fetchone()
    return row is not None


def _load_bars_by_ticker(engine, tickers: list[str], config) -> dict:
    """One bars+indicators frame per ticker, left-joined on `ts`, in the
    shape `research.harness.run_harness` requires (see module docstring on
    `_BACKTEST_INDICATOR_COLUMNS` above). `research.backtest._read_bars` /
    `_read_indicators` read the same two tables but keep them as two
    separate frames per ticker — this is a distinct read for the harness
    specifically, not a second copy of the backtest engine's own IO
    (invariant 2 covers detection/exit/config logic, not "which columns a
    caller selects off an already-written table").

    Starts from `config.splits.ingest_start`, same lower bound
    `_backtest_one_ticker` uses for `bars`, so the no-look-ahead check's
    shift ladder has the same history available that the run itself did.
    A ticker with no bars in that window is omitted from the result rather
    than included with an empty frame — `research.harness._indexed_bars`
    already drops empty frames, so this just avoids the pointless read.
    """
    import pandas as pd
    from sqlalchemy import text

    start = date.fromisoformat(config.splits.ingest_start)
    indicator_cols_sql = ", ".join(_BACKTEST_INDICATOR_COLUMNS)
    out: dict = {}
    with engine.connect() as conn:
        for ticker in tickers:
            read_params: dict[str, Any] = {"ticker": ticker, "start": start}
            bars = pd.read_sql(
                text(
                    "SELECT ticker, ts, open, high, low, close, adj_close, volume "
                    "FROM bars WHERE ticker = :ticker AND interval = '1d' AND ts >= :start "
                    "ORDER BY ts"
                ),
                conn,
                params=read_params,
            )
            if bars.empty:
                continue
            bars["ts"] = pd.to_datetime(bars["ts"]).dt.tz_localize(None)

            indicators = pd.read_sql(
                text(
                    f"SELECT ts, {indicator_cols_sql} FROM indicators "
                    "WHERE ticker = :ticker AND interval = '1d' AND ts >= :start ORDER BY ts"
                ),
                conn,
                params=read_params,
            )
            if indicators.empty:
                out[ticker] = bars
                continue
            indicators["ts"] = pd.to_datetime(indicators["ts"]).dt.tz_localize(None)
            out[ticker] = bars.merge(indicators, on="ts", how="left")
    return out


def _load_hourly_by_ticker(engine, tickers: list[str], config) -> dict:
    """One raw hourly-bar frame per ticker, for `research.harness.run_harness`'s
    `hourly_by_ticker` argument.

    Kept as its own read rather than folded into `_load_bars_by_ticker`
    (see `run_harness`'s docstring on why the two are separate parameters):
    that function's frame is one row per `(ticker, date)`, the grain the
    no-look-ahead/exit/non-overlap checks all rely on, while hourly bars
    are several rows per date — merging them in would break that grain for
    every check except `entry_sanity`, the only one that reads hourly data
    at all (DESIGN §5.4: `TOUCH_5M`/`TOUCH_30M` price from an hourly bar,
    `core.returns.entry_price_for` -> `_first_hourly_touch`).

    Same `config.splits.ingest_start` lower bound as `_load_bars_by_ticker`
    and `research.backtest._backtest_one_ticker`'s own hourly read
    (`_read_bars(engine, ticker, ingest_start, "1h")`), so the harness sees
    the same hourly history the backtest run itself had available. A
    ticker with no hourly rows in that window is omitted, same convention
    `_load_bars_by_ticker` uses — `entry_sanity` already treats a missing
    ticker in `hourly_by_ticker` as "cannot validate this row," not a
    silent pass.
    """
    import pandas as pd
    from sqlalchemy import text

    start = date.fromisoformat(config.splits.ingest_start)
    out: dict = {}
    with engine.connect() as conn:
        for ticker in tickers:
            read_params: dict[str, Any] = {"ticker": ticker, "start": start}
            hourly = pd.read_sql(
                text(
                    "SELECT ticker, ts, open, high, low, close, adj_close, volume "
                    "FROM bars WHERE ticker = :ticker AND interval = '1h' AND ts >= :start "
                    "ORDER BY ts"
                ),
                conn,
                params=read_params,
            )
            if hourly.empty:
                continue
            hourly["ts"] = pd.to_datetime(hourly["ts"]).dt.tz_localize(None)
            out[ticker] = hourly
    return out


def _load_events_for_run(engine, run_id: str):
    """The `events` rows this run itself wrote — the harness's `events`
    argument. Scoped to `run_id`, not `config_hash`, so a rerun against the
    same default config does not pull in a previous run's rows alongside
    this one's (upsert means both share the same `(config_hash, ticker,
    signal_date, signal_type, entry_kind)` keys, but only the most recent
    write carries this run's `run_id`).
    """
    import pandas as pd
    from sqlalchemy import text

    with engine.connect() as conn:
        return pd.read_sql(
            text("SELECT * FROM events WHERE run_id = :run_id"), conn, params={"run_id": run_id}
        )


def _is_trading_day(engine, d) -> bool:
    """Is `d` a session on the exchange calendar?

    Read from `trading_days` rather than computed from the weekday, because
    a holiday is a non-trading day that falls on a weekday and a weekday
    test would run the full pass on Thanksgiving. The same table backs
    `wait_and_poll.sh`'s poller guard, so the two agree by construction.

    **Fails open.** An empty or unreachable calendar returns `True` and the
    full pass runs. The guard exists to avoid waste, so its own failure
    must cost waste rather than a skipped night -- a nightly that silently
    stops running is the failure this whole area is about.
    """
    from sqlalchemy import text

    try:
        with engine.connect() as conn:
            hit = conn.execute(
                text("SELECT 1 FROM trading_days WHERE d = :d"), {"d": d}
            ).scalar_one_or_none()
            if hit is not None:
                return True
            # An empty calendar is not evidence of a closed market.
            known = int(conn.execute(text("SELECT count(*) FROM trading_days")).scalar_one())
            return known == 0
    except Exception:  # noqa: BLE001 - a guard must not be able to fail a job
        return True


def _sweep_provisional_poll_rows(engine, chash: str, session_date) -> int:
    """Delete this session's unreconciled poller rows (ADR 150).

    Scoped to one date and to `split_part(run_id, '_', 1) = 'poll'` -- an
    exact first-segment match rather than a `LIKE` pattern, because `_` is
    itself a wildcard in `LIKE` and escaping it through a Python string is
    one backslash away from also matching `pollute_...`. **Same-day only**: an
    older poller row is a different question, and a job that says it
    processes today should not silently reach into last month.

    `signal_reports.event_id` is cleared first. There is **no foreign key**
    on that column -- only `prediction_id` has one -- so a delete neither
    cascades nor raises; it would just leave the id pointing at nothing, and
    106 rows are already in that state from the ADR 145/146 sweeps. The
    report itself is self-contained (`ticker`, `fired_at` and `state_json`
    are all NOT NULL), so nulling the link preserves the observation and
    says plainly that no event survived it.
    """
    from sqlalchemy import text

    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE signal_reports SET event_id = NULL WHERE event_id IN ("
                "  SELECT id FROM events WHERE config_hash = :chash"
                "   AND signal_date = :d AND split_part(run_id, '_', 1) = 'poll')"
            ),
            {"chash": chash, "d": session_date},
        )
        result = conn.execute(
            text(
                "DELETE FROM events WHERE config_hash = :chash "
                "AND signal_date = :d AND split_part(run_id, '_', 1) = 'poll'"
            ),
            {"chash": chash, "d": session_date},
        )
    return int(result.rowcount or 0)


#: Safety valve for `_tickers_with_open_next_open`, not a signal/exit
#: threshold — invariant 9 governs `core/config.py`; this bounds how much
#: `nightly` orchestration work one step may trigger, the same kind of
#: concern `--chunk-size` already is for `backtest` itself.
#:
#: **40, not 100.** Measured 2026-09-15 (`journalctl -u capitalscan-nightly`):
#: ~16s/ticker for a per-ticker backtest compute pass (100 tickers in
#: 26-27 minutes, twice). The recency bound above does not reliably keep
#: this list small -- the incident batch was only 6-7 days old and still
#: matched an 8-day cutoff -- so this cap is the guard actually doing the
#: work. 40 tickers is ~11 minutes, a bounded addition to nightly's normal
#: budget; 100 was the figure that ran nightly into a 4+ hour timeout twice
#: in a row.
_NEXT_OPEN_BACKTEST_TICKER_CAP = 40


def _tickers_with_open_next_open(engine, chash: str, max_hold_days: int, today) -> list[str]:
    """Tickers holding a recent, still-unresolved, **in-universe** `next_open`
    position -- the work a non-cosmetic backtest can actually do.

    Only `cscan backtest` writes or resolves `next_open` rows (`web/lib/
    screen.ts`'s comment on the same fact) -- `nightly`'s own `run_events`
    call only ever writes `touch`. Left unresolved, a `next_open` position
    stays showing "open" on the ticker page until the next full `weekly`
    backtest, up to 7 days after its real exit already happened.

    **`(in_trade OR in_watch)` is the load-bearing clause.** Out-of-universe
    rows exist -- 679 of the ~807 tickers holding an unresolved `next_open`
    position on 2026-09-15 were in neither universe -- and
    `candidates.apply_eligibility` drops them unless a caller passes
    `include_out_of_universe=True`. `nightly` and `weekly` deliberately do
    not (ADR 178; the reasoning is in that function's docstring), so the
    backtest invoked here writes **zero** rows for them: measured on the
    2026-09-15 run, 10,382 in-trade and 5,070 in-watch `next_open` rows
    written, none out-of-universe. Selecting them spends the whole budget on
    guaranteed no-ops, and the set never shrinks, because nothing in the
    scheduled chain is allowed to shrink it. Those rows need a deliberate
    `--cosmetic` run; they are not nightly's work. -> `BACKLOG.md`

    Without this clause the query returned 675+ tickers and turned the step
    into a 4h backtest that was killed by `RuntimeMaxSec` on two consecutive
    nightly attempts, neither reaching `sync`. -> `OPERATIONS.md`

    **The window bound reads `trading_days`, not `CURRENT_DATE - n`.**
    `max_hold_days` counts sessions; five sessions span seven calendar days
    over a weekend and more over a holiday, so a calendar bound means a
    different thing depending on the day it runs. This is the same calendar
    `_is_trading_day` and the Pi's poller guard read, so the three agree by
    construction. It **fails closed**: an empty `trading_days` makes the
    comparison NULL and selects nothing, which costs one night of staleness.
    `_is_trading_day` fails *open* for the opposite reason -- there, failing
    closed would skip a whole nightly.

    **`today` is a parameter and the calendar is cut off at it**, because
    `trading_days` is a calendar rather than a log of what has happened: it
    held 74 dates beyond today on 2026-09-15, out to 2026-12-31. Taking the
    last N rows unbounded would count sessions that have not opened, and the
    window bound would quietly stop bounding anything.

    Letting the *database* supply the day would not fix it either: research
    runs `TimeZone = Etc/UTC`, so for the last hours of a Pacific evening its
    own day-of-the-clock is already tomorrow -- the hazard
    `test_market_date_is_the_only_today.py` guards, and `public.market_date()`
    is the answer for a query that must resolve the day in SQL. This one does
    not have to: the caller already knows the date it is processing and
    passes it, which is both narrower and the contract
    `candidates.apply_eligibility` holds for the same determinism reason
    (ADR 060).

    **Oldest entry first, not alphabetical.** With more candidates than the
    cap, `ORDER BY ticker` resolves the same alphabetical prefix every night
    and a ticker late in the alphabet never gets resolved at all -- it waits
    for `weekly`, which is the staleness this step exists to remove. `ticker`
    breaks ties so the capped selection stays deterministic (ADR 060).

    Truncated at `_NEXT_OPEN_BACKTEST_TICKER_CAP` as the outer guard: a bound
    derived from data can still surprise once, and a truncated list degrades
    to "some positions stay stale one more night," not another 4h run.
    """
    from sqlalchemy import text

    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT ticker FROM events WHERE config_hash = :chash "
                "AND entry_kind = 'next_open' AND entry_date IS NOT NULL "
                "AND exit_date IS NULL AND (in_trade OR in_watch) "
                "AND entry_date <= ("
                "  SELECT min(d) FROM ("
                "    SELECT d FROM trading_days WHERE d <= :today "
                "    ORDER BY d DESC LIMIT :sessions"
                "  ) recent) "
                "GROUP BY ticker ORDER BY min(entry_date) ASC, ticker LIMIT :cap"
            ),
            {
                "chash": chash,
                "today": today,
                "sessions": max_hold_days + 1,
                "cap": _NEXT_OPEN_BACKTEST_TICKER_CAP,
            },
        )
        return [r[0] for r in rows]


#: The `events` columns the harness reads, and the only ones it loads.
#:
#: **`SELECT *` was pulling 85 columns to satisfy 12.** Measured 2026-09-09
#: on a 200k sample and extrapolated to the 10.8M-row table: 12.3 GB for
#: the wide read against 2.2 GB narrow, and 1.5 GB once the text columns
#: are categories. The wide read committed ~70 GB of address space building
#: the frame and was killed three times by the Windows reaper -- at 8
#: workers, at 4, and at 1, which is where worker count stopped being the
#: variable. → `OPERATIONS.md`, `BACKLOG.md`
#:
#: **Derived by reading `research/harness.py`, not by guessing.** Every
#: bracketed `events["..."]` access and every `row.get("...")` in that
#: module, minus the bar columns, which arrive through `bars_by_ticker`
#: instead. `test_harness_columns.py` re-derives the set from the source
#: and fails if the two drift -- a missing column here would surface as a
#: `KeyError` mid-check, which is loud, but only for whoever runs it next.
#:
#: This is a **narrowing, not a weakening**: every check reads exactly the
#: same values it did before.
_HARNESS_EVENT_COLUMNS: tuple[str, ...] = (
    "ticker",
    "signal_date",
    "signal_type",
    "side",
    "entry_date",
    "entry_price",
    "entry_kind",
    "touch_level",
    "exit_date",
    "exit_price",
    "exit_reason",
    "gross_ret",
    "is_cluster_head",
)

#: Text columns worth holding as categories. Each is low-cardinality over
#: millions of rows, and an `object` column pays ~50-80 bytes per value for
#: a separate Python string.
_HARNESS_CATEGORICAL: tuple[str, ...] = (
    "ticker",
    "signal_type",
    "side",
    "entry_kind",
    "exit_reason",
)


def _categorise(frame):
    """Text columns to `category`, in place of `object`.

    Worth 0.7 GB on the full table. Category is safe for every consumer
    here: the checks compare and group these values, never mutate them into
    something outside the observed set.
    """
    for col in _HARNESS_CATEGORICAL:
        if col in frame.columns:
            frame[col] = frame[col].astype("category")
    return frame


def _load_events_for_config(engine, chash: str):
    """Every `events` row for a config -- the harness phase's `events`
    argument.

    Scoped on `config_hash`, deliberately unlike `_load_events_for_run`
    above. The compute phase writes one `run_id` **per chunk**, so no single
    `run_id` holds the universe and a run-scoped load would validate one
    twenty-five-ticker slice while reporting on the config.

    **Scoped to `in_trade OR in_watch` (ADR 187).** The out-of-universe
    rows are priced by ADR 178's cosmetic backfill, not by the backtest
    engine whose invariants these checks assert, so validating them is a
    category error rather than a standard being missed.

    Measured 2026-09-09, which is the whole reason this line exists:

    | slice | events | verdict |
    |---|---:|---|
    | `in_trade` | 1,129,486 | all five PASS |
    | `in_watch` | 769,089 | all five PASS |
    | everything | 10,824,053 | entry 2, exit 7, non-overlap 328 |

    So every violation comes from the 8.9M rows that exist only so a
    ticker page is not blank. `in_watch` is included deliberately and not
    as a convenience: those rows are shown to a reader as guidance, and
    they earn their place by passing.

    Widening the scope is safe here for the reason the upsert key gives:
    `events` conflicts on `(config_hash, ticker, signal_date, signal_type,
    entry_kind)`, so exactly one row survives per key no matter how many
    runs wrote it. The hash selects the current state, not an accumulation
    of every run that ever produced it.
    """
    import pandas as pd
    from sqlalchemy import text

    with engine.connect() as conn:
        return pd.read_sql(
            text(
                f"SELECT {', '.join(_HARNESS_EVENT_COLUMNS)} FROM events "
                "WHERE config_hash = :chash AND (in_trade OR in_watch)"
            ),
            conn,
            params={"chash": chash},
        ).pipe(_categorise)


def _print_harness_report(report) -> None:
    checks = [
        report.no_lookahead,
        report.entry_sanity,
        report.exit_sanity,
        report.return_identity,
        report.non_overlap,
    ]
    console.print("[bold]harness (DESIGN §5.10, ADR 059)[/bold]")
    for check in checks:
        color = "green" if check.passed else "red"
        status = "PASS" if check.passed else f"FAIL ({len(check.violations)} violation(s))"
        console.print(f"  [{color}]{status}[/{color}]  {check.name}")
    if not report.all_passed:
        console.print(
            "[red]harness gate FAILED[/red] — do not sweep and do not hand-inspect "
            "events yet; the failing check(s) above point at the engine, not the data."
        )


class _BacktestOutcomeFailed(Exception):
    """A backtest that wrote rows and then failed its own checks.

    Distinct from `BacktestRunFailed`, which means every worker raised and
    nothing was written. This one means the run completed and its output
    did not pass - failed tickers, a failing harness, or both - and it
    exists so the failure is recorded on the `runs` row before the process
    exits.
    """


@app.command()
def backtest(
    tickers: Optional[str] = typer.Option(None, help="Comma-separated ticker list"),
    workers: int = typer.Option(1, help="ProcessPoolExecutor workers; 1 runs serially"),
    sweep: bool = typer.Option(
        False, help="Run the full config sweep (ADR 059: requires a prior clean default-config run)"
    ),
    config_name: Optional[str] = typer.Option(
        None, "--config-name", help="Not implemented — see `cscan backtest --help` output on error"
    ),
    phase: str = typer.Option(
        "all",
        "--phase",
        help="all (default) | compute (resumable, per-chunk) | finalize (cross-ticker cofire) "
        "| harness (validate an already-written config, writes nothing)",
    ),
    chunk_size: int = typer.Option(
        25, "--chunk-size", help="Tickers per checkpoint unit in --phase compute"
    ),
    cosmetic: bool = typer.Option(
        False,
        "--cosmetic",
        help="Also price signals in neither universe, for display only "
        "(they stay out of every statistic and the training frame)",
    ),
    quiet: bool = typer.Option(False, "--quiet", help="JSON-lines progress instead of a live bar"),
) -> None:
    """Run the backtest engine (DESIGN §5): default config in, `events` rows
    out, then the Phase 3 validation harness (DESIGN §5.10) against what
    this run wrote.

    `--config-name` names a config to run, but there is no named-config
    registry to select from: `jobs.config.resolve_config` layers CLI/env/
    `config.toml`/dataclass-default into exactly one config per invocation,
    with no name attached to any of them. Accepting the flag and silently
    ignoring its value would be worse than refusing outright (Task 11
    brief), so any value here is a hard error.

    The harness runs automatically after every non-sweep run (not behind a
    separate flag): ADR 059 requires it before any sweep or hand-inspection
    happens, and it is cheap relative to the backtest itself — it re-reads
    only the `events` rows and bars/indicators this run touched, never the
    whole `events` table. A run with zero events written skips it (nothing
    to check); a run with events but a failing harness check still exits
    non-zero.

    `--sweep` runs ADR 059's ordering gate first (Task 11), then, once it
    passes, the full 18-config exit sweep itself (DESIGN §5.9, Task 12):
    `research.backtest.sweep_configs` generates the 18 variants and each is
    dispatched through the same `run_backtest` a single default run uses,
    one `runs` row per config (see `_sweep_config_already_done`'s
    docstring for the checkpoint/resume story). The Phase 3 harness is
    **not** rerun per sweep config — DESIGN §5.9's ordering rule is that
    the *default* config passes the full harness before any sweep runs,
    which the ADR 059 gate above already establishes; rerunning it 18 more
    times (~2.5h each, per BUILD §9.10) would turn a ~6 hour sweep into
    a multi-day one for no additional signal, since every config shares
    the same detection/entry engine the harness already validated — only
    the exit parameters vary.
    """
    from dataclasses import asdict

    from rich.progress import Progress

    from capitalscan.jobs import db_io, ingest
    from capitalscan.jobs.config import config_hash as compute_config_hash
    from capitalscan.research.backtest import BacktestRunFailed, run_backtest, sweep_configs
    from capitalscan.research.harness import run_harness

    if config_name is not None:
        console.print(
            "[red]error[/red]: --config-name is not implemented. There is no "
            "named-config registry — `jobs.config.resolve_config` resolves exactly "
            "one config per invocation from CLI/env/config.toml/dataclass defaults. "
            "Drop --config-name; the default config is used unconditionally."
        )
        raise typer.Exit(code=1)

    config = _resolve_config_or_exit()
    chash = compute_config_hash(config)
    engine = db_io.get_engine()

    if sweep:
        if not _prior_clean_default_run_exists(engine, chash):
            console.print(
                "[red]error[/red]: --sweep refused (ADR 059). Sweeping over a buggy "
                "engine produces 18 confidently wrong answers with no signal that "
                f"anything is wrong. No prior clean, full-universe, default-config "
                f"backtest run (config_hash={chash}, status='ok', no failed tickers) "
                "was found in `runs`. Run `cscan backtest` (no --tickers, no --sweep) "
                "first, confirm the harness passes, hand-inspect ~20 events, then "
                "retry --sweep."
            )
            raise typer.Exit(code=1)

        resolved = _resolve_tickers(tickers)
        full_universe = tickers is None
        configs = sweep_configs(config)  # deterministic order (ADR 060) — pure function of `config`

        console.print(
            f"[bold]sweep[/bold]: {len(configs)} configs x {len(resolved)} tickers "
            "(DESIGN §5.9, Task 12)"
        )

        n_run = 0
        n_skipped = 0
        with Progress() as progress:
            task = progress.add_task("[cyan]sweep...", total=len(configs))
            for i, sweep_config in enumerate(configs, start=1):
                sweep_hash = compute_config_hash(sweep_config)
                progress.update(
                    task, description=f"[cyan]config {i}/{len(configs)} {sweep_hash}[/cyan]"
                )

                # Resume: a config already checkpointed by a prior --sweep
                # invocation is never re-dispatched. Idempotent either way
                # (upsert keys on config_hash, not run_id) but re-running a
                # finished config wastes ~20 minutes of write phase for
                # nothing (docstring on `_sweep_config_already_done`).
                if _sweep_config_already_done(engine, sweep_hash):
                    n_skipped += 1
                    progress.update(task, advance=1)
                    continue

                sweep_params = {
                    "config_hash": sweep_hash,
                    "config": asdict(sweep_config),
                    "full_universe": full_universe,
                    "workers": workers,
                    "n_tickers": len(resolved),
                    "sweep_index": i,
                }
                try:
                    with ingest.run_job(engine, "backtest_sweep", sweep_params) as report:
                        bt_report = run_backtest(
                            resolved,
                            sweep_config,
                            report.run_id,
                            engine=engine,
                            max_workers=workers,
                            full_universe=full_universe,
                            # Always quiet: the outer sweep Progress bar above
                            # already owns the live display for this loop.
                            quiet=True,
                        )
                        report.rows_written = bt_report.rows_written
                        if bt_report.failed_tickers:
                            failed = sorted(bt_report.failed_tickers)
                            sample = ", ".join(failed[:10])
                            more = "" if len(failed) <= 10 else f", +{len(failed) - 10} more"
                            report.notes = (
                                f"{len(failed)}/{len(resolved)} ticker(s) failed: {sample}{more}"
                            )
                except BacktestRunFailed as exc:
                    console.print(
                        f"[red]error[/red]: sweep config {i}/{len(configs)} "
                        f"(config_hash={sweep_hash}) failed — every dispatched "
                        f"ticker's worker raised, which points at this config, not "
                        f"the data. {exc}"
                    )
                    console.print(
                        f"[yellow]{n_run} config(s) already completed and written "
                        f"before this failure; rerun `cscan backtest --sweep` to "
                        f"resume at config {i}.[/yellow]"
                    )
                    raise typer.Exit(code=1) from None

                n_run += 1
                progress.update(task, advance=1)

        console.print(
            f"[bold]sweep complete[/bold]: {n_run} config(s) run, "
            f"{n_skipped} already done (resumed)"
        )
        return

    resolved = _resolve_tickers(tickers)

    if phase not in {"all", "compute", "finalize", "harness"}:
        console.print(
            f"[red]error[/red]: --phase must be all, compute, finalize or harness (got {phase!r})"
        )
        raise typer.Exit(code=1)

    # ---- phase: harness --------------------------------------------------
    #
    # Validation, detached from the write it validates.
    #
    # `run_harness` used to be reachable only from `--phase all`, which made
    # the sole path that checks a config also the sole path with no
    # checkpoint. Five unresumable hours is a run nobody repeats after a
    # crash, so the validation stops happening -- and it had: the expanded
    # universe shipped 2026-08-21 on compute + finalize with the harness
    # never run against it.
    #
    # Detaching costs nothing, because the harness reads `events` and `bars`
    # and writes no row. It holds no lock the compute phase needs and can be
    # re-run any number of times against a config already on disk.
    if phase == "harness":
        from capitalscan.research.harness import run_harness

        events_for_harness = _load_events_for_config(engine, chash)
        if events_for_harness.empty:
            # Not an exception: an empty result means the compute phase has
            # not run for this hash, which is a sequencing mistake with an
            # obvious next command -- not a failed validation. Exiting 1 on
            # "nothing to check" would read as "the checks failed".
            console.print(
                f"[yellow]no events for {chash}[/yellow] — run "
                "`cscan backtest --phase compute` first"
            )
            raise typer.Exit(code=1)

        harness_tickers = sorted(events_for_harness["ticker"].unique().tolist())
        console.print(
            f"[bold]harness[/bold]: {len(events_for_harness)} event(s), "
            f"{len(harness_tickers)} ticker(s), config_hash={chash}"
        )
        # **The loads sit outside `run_job` and always have**, so the six
        # minutes they take are invisible in `finished_at - started_at`.
        # Timed explicitly rather than moved: moving them would change what
        # every historical `backtest_harness` row means.
        _t0 = time.monotonic()
        bars_by_ticker = _load_bars_by_ticker(engine, harness_tickers, config)
        _load_bars_s = time.monotonic() - _t0
        _t0 = time.monotonic()
        hourly_by_ticker = _load_hourly_by_ticker(engine, harness_tickers, config)
        _load_hourly_s = time.monotonic() - _t0

        # **Recorded so the duration can be explained instead of guessed
        # at.** This step went 35m42s -> 55m32s -> ~75m over four days
        # while `notes` carried no dimension to correlate against, so every
        # theory about the cause -- concurrency, CPU starvation, a hot-loop
        # rescan -- had to be reconstructed from memory and two were wrong.
        # `n_events`/`n_tickers` are what the console line already prints;
        # `n_hourly_rows` is here because the hourly feed starts 2024-08-06
        # and grows ~40k rows a night, which is the one input that changes
        # shape between runs.
        _n_hourly = int(sum(len(f) for f in (hourly_by_ticker or {}).values()))
        _n_bars = int(sum(len(f) for f in bars_by_ticker.values()))
        _t0 = time.monotonic()
        with ingest.run_job(
            engine,
            "backtest_harness",
            {
                "config_hash": chash,
                "phase": "harness",
                "workers": workers,
                "n_events": int(len(events_for_harness)),
                "n_tickers": int(len(harness_tickers)),
                "n_bar_rows": _n_bars,
                "n_hourly_rows": _n_hourly,
                "load_bars_s": round(_load_bars_s, 1),
                "load_hourly_s": round(_load_hourly_s, 1),
            },
        ) as report:
            harness_report = run_harness(
                events_for_harness,
                bars_by_ticker,
                config,
                hourly_by_ticker=hourly_by_ticker,
                max_workers=workers,
            )
            # `rows_written` stays 0 and that is the honest number. This
            # phase reads.
            _checks_s = time.monotonic() - _t0
            report.notes = (
                f"{'harness passed' if harness_report.all_passed else 'harness FAILED'} "
                f"| load_bars={_load_bars_s:.0f}s load_hourly={_load_hourly_s:.0f}s "
                f"checks={_checks_s:.0f}s events={len(events_for_harness)} "
                f"hourly_rows={_n_hourly}"
            )
        _print_harness_report(harness_report)
        if not harness_report.all_passed:
            raise typer.Exit(code=1)
        return

    # ---- phase: finalize -------------------------------------------------
    #
    # The cross-ticker pass, run alone. `add_cofire_count` groups across
    # tickers by `(signal_date, signal_type)`, so it is the one step that
    # needs the whole universe present at once -- which is exactly why it
    # cannot live inside a resumable per-chunk loop.
    if phase == "finalize":
        from capitalscan.research.backtest import finalize_cofire

        with ingest.run_job(
            engine, "backtest_finalize", {"config_hash": chash, "phase": "finalize"}
        ) as report:
            report.rows_written = finalize_cofire(engine, chash)
        console.print(
            f"[bold]finalize[/bold]: cofire_count written on "
            f"[bold]{report.rows_written}[/bold] rows for {chash}"
        )
        console.print(
            "[dim]correct only if the compute phase finished for this config; "
            "an early run counts honestly over fewer rows[/dim]"
        )
        return

    # ---- phase: compute --------------------------------------------------
    #
    # Resumable. Tickers are split into fixed chunks, each its own `runs`
    # row, and a chunk with a clean row is skipped on a rerun -- the same
    # checkpoint shape `--sweep` already uses at one-config granularity.
    #
    # Every chunk writes with `full_universe=False`, which drops
    # `cofire_count` from the write rather than letting a chunk-sized
    # undercount overwrite a universe-wide value. `--phase finalize` puts it
    # back. Running compute without ever running finalize leaves
    # `cofire_count` at whatever it was, which for a new `config_hash` is
    # NULL -- visible, and not a silently wrong number.
    if phase == "compute":
        n_run, n_done, _rows_written, _failed = _run_backtest_compute_chunked(
            engine,
            resolved,
            config,
            chash,
            workers=workers,
            cosmetic=cosmetic,
            chunk_size=chunk_size,
            quiet=quiet,
        )
        console.print(f"[bold]compute complete[/bold]: {n_run} chunk(s) run, {n_done} already done")
        console.print(
            "[yellow]cofire_count is not written by this phase[/yellow] — "
            "run `cscan backtest --phase finalize` when every chunk is done"
        )
        return

    # A `--tickers` subset is a partial run by definition: `run_backtest`'s
    # `full_universe` guard exists so this cannot silently overwrite a
    # previously-correct universe-wide `cofire_count` (see its docstring).
    full_universe = tickers is None

    run_params = {
        "config_hash": chash,
        "config": asdict(config),
        "full_universe": full_universe,
        "workers": workers,
        "n_tickers": len(resolved),
    }

    # **The harness runs inside the `run_job` block** (session 15
    # prerequisite, 2026-08-18). It used to run after the `with` had
    # closed, so `runs.finished_at - runs.started_at` timed the write phase
    # alone: the 2026-08-13 full-universe run measured 4h55m by wall clock
    # and 32m55s in `runs`. A duration column that silently means "part of
    # the job" is worse than no column, because it gets quoted.
    #
    # Two consequences, both wanted. A failing harness now marks the run
    # `failed` rather than `ok`, which is what it is - and ADR 059's sweep
    # gate reads `status = 'ok'`, so a sweep can no longer start on top of
    # a run whose harness failed. And the harness outcome lands in
    # `runs.notes`, where it is queryable next to the run it describes.
    exit_code = 0
    try:
        with ingest.run_job(engine, "backtest", run_params) as report:
            bt_report = run_backtest(
                resolved,
                config,
                report.run_id,
                engine=engine,
                max_workers=workers,
                full_universe=full_universe,
                include_out_of_universe=cosmetic,
                quiet=quiet,
            )
            report.rows_written = bt_report.rows_written
            notes: list[str] = []
            if bt_report.failed_tickers:
                exit_code = 1
                failed = sorted(bt_report.failed_tickers)
                sample = ", ".join(failed[:10])
                more = "" if len(failed) <= 10 else f", +{len(failed) - 10} more"
                notes.append(f"{len(failed)}/{len(resolved)} ticker(s) failed: {sample}{more}")

            console.print(f"[bold]config_hash[/bold]: {chash}")
            console.print(
                f"backtest: run_id={bt_report.run_id} rows_written={bt_report.rows_written} "
                f"tickers={len(bt_report.tickers)}/{len(resolved)}"
            )
            if bt_report.failed_tickers:
                # Names, not just a count. Whoever reads this needs to know
                # *which* tickers to re-run, and the count alone sends them
                # back to the database to find out.
                console.print(
                    f"[red]{len(bt_report.failed_tickers)} ticker(s) failed[/red]: {notes[0]}"
                )

            if bt_report.tickers:
                bars_by_ticker = _load_bars_by_ticker(engine, bt_report.tickers, config)
                hourly_by_ticker = _load_hourly_by_ticker(engine, bt_report.tickers, config)
                events_for_harness = _load_events_for_run(engine, bt_report.run_id)
                harness_report = run_harness(
                    events_for_harness,
                    bars_by_ticker,
                    config,
                    hourly_by_ticker=hourly_by_ticker,
                    max_workers=workers,
                )
                _print_harness_report(harness_report)
                notes.append("harness passed" if harness_report.all_passed else "harness FAILED")
                if not harness_report.all_passed:
                    exit_code = 1
            else:
                console.print("[yellow]harness skipped[/yellow]: no events written")
                notes.append("harness skipped: no events written")

            report.notes = "; ".join(notes)
            if exit_code:
                # Raised inside the block on purpose, so `run_job`'s
                # exception path records `failed`. `_HarnessOrTickerFailure`
                # rather than `typer.Exit`, because `run_job` would store
                # the repr of a control-flow exception as the run's error
                # and "Exit(1)" explains nothing to whoever reads `runs`
                # six weeks later.
                raise _BacktestOutcomeFailed("; ".join(notes))
    except BacktestRunFailed as exc:
        console.print(
            "[red]error[/red]: backtest run failed — every dispatched ticker's "
            f"worker raised the same fault, which points at the config, not the "
            f"data. {exc}"
        )
        raise typer.Exit(code=1) from None
    except _BacktestOutcomeFailed:
        raise typer.Exit(code=1) from None


SIGNAL_TYPE_LABELS = {
    "bb_lower_touch": "Bollinger Band Lower Bound",
    "bb_upper_touch": "Bollinger Band Upper Bound",
    "stoch_oversold": "Stochastic Oversold",
    "stoch_overbought": "Stochastic Overbought",
    "confluence_low": "Confluence Low",
    "confluence_high": "Confluence High",
    "bear_close_above_upper": "Bear Reversal Above Upper Band",
    # ADR 144's mirror, worded to match its sibling word for word so the two
    # read as one pair in a scan report rather than as two conventions.
    "bull_close_below_lower": "Bull Reversal Below Lower Band",
}

SIDE_LABELS = {
    "long": "Long",
    "short": "Short",
}

COLUMN_LABELS = {
    "ticker": "Ticker",
    "signal_date": "Date",
    "signal_type": "Signal Type",
    "signal_types_all": "All Signals",
    "signal_strength": "Signal Strength",
    "side": "Direction",
    "bb_upper": "Upper Bound (Prior Day)",
    "bb_upper_sameday": "Upper Bound (Same Day)",
    "bb_mid": "20-day MA (Split-Adjusted)",
    "bb_lower": "Lower Bound",
    "k_full": "Full Stochastic Value",
    "k_fast": "Fast Stochastic Value",
    "k_cross_up": "K Crossed Up",
    "k_cross_down": "K Crossed Down",
    "dd_bucket": "52-Week Drawdown Range",
    "trend_state": "Price vs 200-day MA",
}


def _map_signal_types_for_csv(signal_types_val):
    """Convert signal types array to human-readable labels."""
    if signal_types_val is None or (isinstance(signal_types_val, str) and signal_types_val == "[]"):
        return ""

    import ast

    types_list = signal_types_val
    if isinstance(signal_types_val, str):
        try:
            types_list = ast.literal_eval(signal_types_val)
        except (ValueError, SyntaxError):
            return str(signal_types_val)

    if not isinstance(types_list, (list, tuple)):
        return str(signal_types_val)

    labels = [SIGNAL_TYPE_LABELS.get(str(t), str(t)) for t in types_list]
    return "; ".join(labels)


@app.command()
def scan(
    ticker: Optional[str] = typer.Option(None, help="Single ticker"),
    universe: str = typer.Option("trade", help="Universe: train or trade"),
    start: Optional[str] = typer.Option(None, help="Start date (YYYY-MM-DD)"),
    end: Optional[str] = typer.Option(None, help="End date (YYYY-MM-DD)"),
    date_: Optional[str] = typer.Option(None, "--date", help="Specific date (YYYY-MM-DD)"),
    confluence_only: bool = typer.Option(
        False, help="Show only confluence signals (both Bollinger and stochastic agree)"
    ),
    bear_close_only: bool = typer.Option(
        False,
        "--bear-close-only",
        help="Show only ADR 109 close-confirmed reversals: the day opened above where it "
        "closed, and the close still held at or above that same day's upper band",
    ),
    actionable: bool = typer.Option(
        False,
        "--actionable",
        help="Longs on confluence alone, shorts only when a close-confirmed reversal "
        "agrees. Asymmetric by design (ADR 016) — see the command docstring",
    ),
) -> None:
    """Query detected events (ADR 049).

    `--confluence-only` and `--bear-close-only` compose as an **AND**:
    passing both shows the intersection, which is the population the
    poller's live tag highlights.

    `--actionable` is the **OR** the other two cannot express (user's
    request, 2026-08-17):

        confluence_low  OR  (confluence_high AND bear_close_above_upper)

    A long needs confluence on its own; a short needs confluence *plus*
    close confirmation. That asymmetry is deliberate and is ADR 016's
    position that the short side is not a mirror of the long — a bounce off
    the lower band is one event, while a push through the upper band is
    only interesting once the day gives it back.

    On 2026-08-03..2026-08-14 this selected 37 rows: 30 longs and 7 shorts,
    excluding 73 `confluence_high` rows with no reversal to confirm them.

    `--actionable` is mutually exclusive with the other two rather than
    composing with them. Intersecting an OR-of-two-conditions with an
    AND-of-two-others produces a set nobody can state in one sentence, and
    a filter whose meaning cannot be stated is a filter that gets
    misread.
    """
    from datetime import date as date_cls

    from capitalscan.jobs import compute

    day = date_cls.fromisoformat(date_) if date_ else None
    start_date = date_cls.fromisoformat(start) if start else day
    end_date = date_cls.fromisoformat(end) if end else day
    tickers = [ticker.upper()] if ticker else None

    result = compute.scan(tickers=tickers, start=start_date, end=end_date, universe=universe)
    if result.empty:
        console.print("[yellow]no events found[/yellow]")
        raise typer.Exit(code=0)

    # Both filters read `signal_types_all`, never `signal_type`.
    #
    # `signal_type` holds only the *most specific* type that fired (ADR 057),
    # and ADR 108 ranks `bear_close_above_upper` above `confluence_high`. A
    # bar firing both therefore reports `signal_type = bear_close_above_upper`,
    # so the original `signal_type.isin([...])` form silently stopped
    # matching confluences the moment the new type shipped — it would have
    # dropped exactly the rows this session set out to surface. Filtering on
    # the full concurrent set is both the fix and the correct question:
    # "did this fire" rather than "did this outrank everything else".
    def _fired(row, wanted: set[str]) -> bool:
        return bool(wanted & set(row or []))

    if actionable and (confluence_only or bear_close_only):
        console.print(
            "[red]error[/red]: --actionable already states its own rule and does not "
            "compose with --confluence-only or --bear-close-only. Pass it alone."
        )
        raise typer.Exit(code=2)

    if actionable:
        # The long side asks only for confluence. The short side asks for
        # confluence AND the close-confirmed reversal, so an upper-band
        # push with no giveback is not surfaced.
        #
        # `bear_close_above_upper` alone is deliberately *not* enough: it
        # fires without any stochastic extreme (see
        # `test_the_flag_alone_fires_without_any_stochastic_extreme`), and
        # this filter is the "act on it" view rather than the "it fired"
        # view. `--bear-close-only` remains the way to see those.
        keep = result["signal_types_all"].map(
            lambda t: (
                _fired(t, {"confluence_low"})
                or (_fired(t, {"confluence_high"}) and _fired(t, {"bear_close_above_upper"}))
            )
        )
        result = result[keep]
        if result.empty:
            console.print("[yellow]no actionable events found[/yellow]")
            raise typer.Exit(code=0)

    if confluence_only:
        keep = result["signal_types_all"].map(
            lambda t: _fired(t, {"confluence_low", "confluence_high"})
        )
        result = result[keep]
        if result.empty:
            console.print("[yellow]no confluence events found[/yellow]")
            raise typer.Exit(code=0)

    if bear_close_only:
        keep = result["signal_types_all"].map(lambda t: _fired(t, {"bear_close_above_upper"}))
        result = result[keep]
        if result.empty:
            console.print("[yellow]no close-confirmed reversal events found[/yellow]")
            raise typer.Exit(code=0)

    console.print(result.to_string(index=False))

    # `reports/scan/`, split from `reports/poller/` on 2026-08-18 (user's
    # request). Both wrote timestamped CSVs into one flat directory, so the
    # only thing separating a scan from a poller session was the filename
    # prefix -- and `reports/` also holds `phase4/` artifacts. Two
    # producers, two directories.
    reports_dir = Path("reports") / "scan"
    reports_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y_%m_%d_%H_%M_%S")
    csv_path = reports_dir / f"{timestamp}.csv"

    csv_export = result.copy()
    csv_export["signal_type"] = csv_export["signal_type"].map(
        lambda x: SIGNAL_TYPE_LABELS.get(x, x)
    )
    csv_export["signal_types_all"] = csv_export["signal_types_all"].apply(_map_signal_types_for_csv)
    csv_export["side"] = csv_export["side"].map(lambda x: SIDE_LABELS.get(x, x))

    # Mark which %K column actually decided oversold/overbought.
    #
    # `SignalParams.stoch_source` selects it, and ADR 110 moved it to
    # `k_fast`. `core/signals.py` still records `k_full` on every
    # `SignalHit` unconditionally, so the CSV exports both columns and
    # neither says which one fired the row. A reader checking a signal
    # against a chart has no way to tell — the same shape of defect as the
    # `t-1` band column ADR 109 exposed.
    #
    # Read from the resolved config rather than hardcoded, so a `k_full`
    # run labels itself correctly too.
    labels = dict(COLUMN_LABELS)
    trigger = _resolve_config_or_exit().signals.stoch_source
    if trigger in labels:
        labels[trigger] = f"{labels[trigger]} [TRIGGER]"

    csv_export = csv_export.rename(columns=labels)
    csv_export.to_csv(csv_path, index=False)
    console.print(f"\n[green]saved to[/green] {csv_path}")


@app.command()
def sync(
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Print what would be copied, copy nothing"
    ),
    incremental: bool = typer.Option(
        False,
        "--incremental",
        help="Ship only what is newer than the target's own watermark. "
        "What `cscan nightly` uses; the bare command still copies everything.",
    ),
    prune: bool = typer.Option(
        True,
        "--prune/--no-prune",
        help="Delete from serving the rejected bars and superseded slot events "
        "research deleted, keyed on research's own records (`sync.prune_serving`).",
    ),
) -> None:
    """Push the serving subset to the cloud store (ADR 053, ADR 137).

    One direction only: local research is the source of truth and the cloud
    copy is derived, so a serving database can be dropped and rebuilt from
    this at any time.

    Carries `ServingParams.history_years` of history — three, which
    measured 393MB against Neon's 512MB free tier. The cut is in *dates*,
    never in answers: `cell_stats` and `benchmarks` ship whole, because
    they are computed locally against full history.

    Refuses to run without `DATABASE_URL_SERVING` rather than falling back
    to the research database, which would write its rows onto themselves.

    **The `--to-serving` flag is gone.** This command had a stub signature
    carrying it, which implied a second destination that never existed:
    ADR 053 defines exactly one serving store and `db_io.get_engine` is
    already the research one. A flag whose only valid value is `true` is a
    flag that will eventually be passed `false` by mistake.
    """
    from capitalscan.jobs import sync as sync_job

    plan = sync_job.describe()
    console.print(f"cutoff [bold]{plan['cutoff']}[/bold], {len(plan['tables'])} tables")
    if dry_run:
        console.print(", ".join(plan["tables"]))
        return

    report = sync_job.run_sync(incremental=incremental, prune=prune)
    for name, n in report.rows.items():
        console.print(f"  {name:<16} {n:>9,}")
    console.print(f"[green]synced[/green] {report.total:,} rows")
    if report.pruned:
        console.print(
            "pruned from serving: "
            + ", ".join(f"{name} {n:,}" for name, n in report.pruned.items())
        )


@app.command()
def poll(
    interval: int = typer.Option(300, help="Poll interval in seconds"),
    tickers: Optional[str] = typer.Option(None, help="Comma-separated ticker list"),
    serving: bool = typer.Option(
        False,
        "--serving",
        help="Write the serving store directly instead of research (ADR 158)",
    ),
) -> None:
    """Run live band-touch poller until market close (DESIGN §4.8).

    Resolves config via `_resolve_config_or_exit`, which reads and validates
    all seven config sections at once (`jobs.config.resolve_config`'s
    all-or-nothing contract) even though `poll` only consumes
    `signals`/`exits`/`stats`. A malformed `CAPSCAN_COSTS` or
    `CAPSCAN_UNIVERSE` — sections this command never touches — will still
    block startup with a `ConfigError`. This is deliberate (ADR 091: raise
    rather than default), not a `poll`-specific bug, but it means a poller
    refusing to start at market open can be caused by an env var this
    command doesn't otherwise care about.
    """
    from capitalscan.jobs import poll as poll_job

    config = _resolve_config_or_exit()
    resolved = [t.strip().upper() for t in tickers.split(",")] if tickers else None

    # **`--serving` writes the serving store directly (ADR 158).** Every
    # poller row is provisional -- nightly sweeps them and recomputes the
    # authoritative version from bars -- so research never needed them. The
    # payoff is scheduling: without a live writer on research, the
    # workstation can be shut down, updated, or given a rebuild during
    # market hours.
    #
    # Two things change together and neither is optional. The push to
    # serving is skipped, because copying serving to serving is a no-op
    # that would corrupt the watermark. And the target is checked for
    # staleness first: the poller resolves membership from `universe` and
    # reads t-1 from `indicators`, and a store that missed a sync answers
    # both queries with last week's data rather than failing.
    engine = None
    if serving:
        from sqlalchemy import text

        from capitalscan.jobs import sync as sync_job

        engine = sync_job.serving_engine()
        with engine.connect() as conn:
            watermark = conn.execute(
                text("SELECT max(ts)::date FROM bars WHERE interval = '1d'")
            ).scalar_one_or_none()
            # **`_now_et().date()`, never `CURRENT_DATE`** (ADR 119). The
            # database runs `Etc/UTC`, so between 00:00 UTC and midnight ET
            # -- 5pm to midnight Pacific -- `CURRENT_DATE` is a day ahead of
            # the session that just closed, and this guard would compare the
            # watermark against a trading day that has not happened.
            last_day = conn.execute(
                text("SELECT max(d) FROM trading_days WHERE d <= :today"),
                {"today": poll_job._now_et().date()},
            ).scalar_one_or_none()
            # The sessions between the watermark and today, read from the
            # target's own calendar so a weekend or an exchange holiday
            # cannot inflate the lag. `d > NULL` yields no rows, so a
            # missing watermark hands the guard an empty list and its own
            # None check fires first.
            sessions = list(
                conn.execute(
                    text(
                        "SELECT d FROM trading_days "
                        "WHERE d > :watermark AND d <= :last_day ORDER BY d"
                    ),
                    {"watermark": watermark, "last_day": last_day},
                ).scalars()
            )
            # Inside the same connection as the staleness read: both are
            # preflight questions about the same store, and a second connect
            # would only add a failure mode. See
            # `assert_sequences_are_ahead` for the 06:56 session this exists
            # to prevent.
            behind = poll_job.sequences_behind(conn)
        if last_day is None:
            console.print("[red]serving has no trading calendar[/red]; run `cscan sync`")
            raise typer.Exit(code=1)
        try:
            poll_job.assert_target_is_current(watermark, last_day, sessions)
            poll_job.assert_sequences_are_ahead(behind)
        except RuntimeError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1) from exc
        console.print(
            f"[bold]poll[/bold]: writing serving directly "
            f"(newest bar {watermark}, last trading day {last_day})"
        )
    else:
        # **The research path needs the same sequence guard, and did not
        # have it until 2026-09-01.** `assert_sequences_are_ahead` lived
        # inside the `if serving:` block above, so `wait_and_poll.ps1` --
        # the workstation fallback for a day the Pi skips -- ran without
        # it and failed mid-session on 2026-08-31 with
        # `duplicate key value violates unique constraint
        # "signal_reports_pkey"`, id 1832 already taken.
        #
        # The cause is the same one ADR 158 names for serving, arriving
        # from the opposite direction. `sync.pull_live_records` copies
        # `signal_reports` serving -> research with **explicit ids**, and
        # an explicit-id INSERT does not advance the sequence. So research's
        # `max(id)` climbed to 1863 through nightly pulls while
        # `signal_reports_id_seq` stayed at 1832, and the first poller
        # insert collided. `run_sync` resets sequences, but only on serving.
        #
        # Checked here rather than inside `run_poll` because it is a
        # preflight question -- refuse before writing anything, not
        # halfway through a session. The staleness guard above is
        # deliberately **not** mirrored: research is the source of truth
        # for `universe` and `indicators`, so it cannot be stale against
        # itself the way a synced copy can.
        from capitalscan.jobs import db_io as _db_io

        with _db_io.get_engine().connect() as conn:
            behind = poll_job.sequences_behind(conn)
        try:
            poll_job.assert_sequences_are_ahead(behind)
        except RuntimeError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1) from exc

    report = poll_job.run_poll(
        interval=interval,
        tickers=resolved,
        engine=engine,
        push_live=not serving,
        sp=config.signals,
        ep=config.exits,
        stats=config.stats,
        # The whole config, so `run_poll` hashes what was actually resolved
        # rather than rebuilding a partial one and minting an identity no
        # other job writes under.
        config=config,
    )
    console.print(f"poll: session ended, {report.rows_written} events fired")
    if report.notes:
        console.print(f"[yellow]notes[/yellow]: {report.notes}")


@app.command()
def validate(
    report: bool = typer.Option(False, help="Print validation report"),
) -> None:
    """Validate ingested data: reject counts, coverage, missing-bar and reject checks.

    The Stooq cross-check (DESIGN §2.1, §2.3, §4.11) was removed 2026-08-01:
    the vendor began serving a JavaScript proof-of-work challenge to
    automated requests on every endpoint tried, so the pipeline is now
    single-source on Yahoo.
    """
    from capitalscan.jobs import ingest

    result = ingest.run_validate()
    if report:
        ingest.print_validation_report(result)
    else:
        status = "clean" if result.clean else "NOT clean"
        console.print(f"validation: {status}")

    if not result.clean:
        raise typer.Exit(code=1)


@app.command()
def backfill(
    all: bool = typer.Option(False, help="Backfill every active ticker on file"),
    tickers: Optional[str] = typer.Option(None, help="Comma-separated ticker list"),
    start: Optional[str] = typer.Option(None, help="Start date (YYYY-MM-DD)"),
    through_validate: bool = typer.Option(False, help="Stop at validation gate"),
    resume: bool = typer.Option(False, help="No-op: all writes are upserts, so a rerun is safe"),
) -> None:
    """Run the ingest backfill pipeline (DESIGN §4.11): calendar, tickers, bars,
    actions, market, then the validation gate.
    """
    from capitalscan.jobs import ingest

    if not all and not tickers:
        console.print("[red]error[/red]: pass --all or --tickers")
        raise typer.Exit(code=1)
    if not start:
        console.print("[red]error[/red]: --start is required (YYYY-MM-DD)")
        raise typer.Exit(code=1)

    resolved = _resolve_tickers(tickers) if tickers else _resolve_tickers(None)
    start_date = date.fromisoformat(start)
    result = ingest.run_backfill(resolved, start_date, through_validate=through_validate)

    for step in result.steps:
        console.print(f"  {step.job}: {step.rows_written} written, {step.rows_rejected} rejected")
    ingest.print_validation_report(result.validation)
    if through_validate:
        console.print(
            "[bold]stopped at the validation gate[/bold] — read the report, "
            "then rerun with the same flags (upserts make this safe) to continue"
        )


def _quarter_label(as_of: date) -> str:
    """`universe.as_of` (a quarter's last day) as the `2026Q2` form
    `compute.run_universe` takes."""
    return f"{as_of.year}Q{(as_of.month - 1) // 3 + 1}"


def _today() -> date:
    """The wall-clock date, read in one place so a test can pin it."""
    return date.today()


def _latest_completed_quarter(today: date) -> date:
    """The last day of the newest quarter that ended before `today`.

    The day before the current quarter's first day. On a quarter's own last
    day this is still the quarter before: the evaluation reads that day's
    close (`compute._latest_indicator_row` takes `ts <= as_of`), and the
    session has not made it yet.
    """
    first_of_quarter = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
    return first_of_quarter - timedelta(days=1)


def _live_quarters(engine, chash: str) -> list[str]:
    """Every quarter the generation holds `universe` rows for, oldest first."""
    from sqlalchemy import text

    with engine.connect() as conn:
        dates = (
            conn.execute(
                text(
                    "SELECT DISTINCT as_of FROM universe WHERE config_hash = :chash ORDER BY as_of"
                ),
                {"chash": chash},
            )
            .scalars()
            .all()
        )
    return [_quarter_label(d) for d in dates]


def _jobs_running(engine) -> list[tuple[str, str, datetime]]:
    """`runs` rows still `running` that started within the last day.

    The Pi's poller is left out: it writes serving, not this database. The
    one-day bound is there because a crash leaves a `running` row behind
    as well (CLAUDE.md, "Reading `runs`"); an older one is a stale marker,
    not a job.
    """
    from sqlalchemy import text

    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT run_id, job, started_at FROM runs WHERE status = 'running' "
                "AND job <> 'poll' AND started_at > now() - interval '1 day' "
                "ORDER BY started_at"
            )
        ).fetchall()
    return [(r[0], r[1], r[2]) for r in rows]


def _fill_missing_cik(engine, tickers: list[str]) -> int:
    """Set `tickers.cik`, and `name`, from SEC's ticker map where NULL.

    The nightly seed refresh fills CIKs for S&P constituents only, so a
    company added by hand would otherwise reach `shares` and `earnings`
    with none: market cap falls back to Yahoo and earnings dates, which
    `days_to_earnings` reads, never arrive.

    **The name comes from the same map** (2026-11-23). The seed's names come
    from the Wikipedia constituent table, so a company outside it had none,
    and search, which matches names, could not find ANT by "Anthropic".
    Only a NULL is filled: a constituent's Wikipedia name is never replaced.
    Returns the rows whose CIK or name changed.
    """
    from sqlalchemy import text

    from capitalscan.jobs.fetch import sec

    lookup = sec.fetch_cik_lookup().drop_duplicates("ticker").set_index("ticker")
    filled = 0
    with engine.begin() as conn:
        for t in tickers:
            if t in lookup.index:
                filled += conn.execute(
                    text(
                        "UPDATE tickers SET cik = coalesce(cik, :cik), "
                        "       name = coalesce(name, :name) "
                        " WHERE ticker = :t AND (cik IS NULL OR name IS NULL)"
                    ),
                    {"cik": str(lookup.at[t, "cik"]), "name": lookup.at[t, "name"], "t": t},
                ).rowcount
    return filled


def _print_add_ticker_summary(engine, tickers: list[str], chash: str) -> None:
    from sqlalchemy import text

    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT t.ticker, "
                "  (SELECT count(*) FROM bars b WHERE b.ticker = t.ticker AND b.interval = '1d'), "
                "  (SELECT min(b.ts)::date FROM bars b "
                "    WHERE b.ticker = t.ticker AND b.interval = '1d'), "
                "  (SELECT count(*) FILTER (WHERE u.in_trade) || '/' || count(*) FROM universe u "
                "    WHERE u.ticker = t.ticker AND u.config_hash = :chash), "
                "  (SELECT count(*) FROM events e "
                "    WHERE e.ticker = t.ticker AND e.config_hash = :chash "
                "    AND e.entry_kind = 'touch') "
                "FROM tickers t WHERE t.ticker = ANY(:tickers) ORDER BY t.ticker"
            ),
            {"chash": chash, "tickers": tickers},
        ).fetchall()
    for ticker, n_bars, first_bar, in_trade, n_touch in rows:
        console.print(
            f"  {ticker}: {n_bars:,} daily bars from {first_bar}, in trade {in_trade} "
            f"quarters, {n_touch:,} touch signals"
        )


# How far back `add-ticker` asks Yahoo for bars before it writes anything.
# Fourteen calendar days always holds a session, through any holiday run.
# It must stay inside `yahoo.RECENT_WINDOW_DAYS` of today so the fetch cache
# is bypassed: an empty answer cached from a typo would refuse a real symbol.
ADD_TICKER_PROBE_DAYS = 14

#: Days of daily history `add-ticker` fetches, and the floor a nightly
#: history rebuild reads from. A ticker with older bars is rebuilt from its
#: first one (`_rebuild_history`).
ADD_TICKER_LOOKBACK_DAYS = 8500


def _score_from_artifact(engine, chash: str) -> str:
    """Score recent events from the published model, as nightly does.

    For `add-ticker --ship`, so a shipped ticker carries probabilities
    rather than waiting for the nightly. Milliseconds and numpy only
    (ADR 185). Writes only predictions that do not exist yet, first write
    wins, so the other tickers' rows are untouched. A stale or missing
    artifact is reported and skipped, never fatal, exactly as in nightly:
    the ticker still ships, unscored, and the next nightly scores it.
    """
    from capitalscan.jobs import ingest

    try:
        from capitalscan.jobs import artifact as artifact_mod
        from capitalscan.jobs.predict import run_predict
        from capitalscan.research import features as feat
    except ModuleNotFoundError as exc:
        return f"skipped ({exc})"
    try:
        with ingest.run_job(engine, "predict", {"trigger": "add_ticker"}) as pj:
            report = run_predict(engine, chash, from_artifact=True, universe=feat.ANY_UNIVERSE)
            pj.rows_written = report.rows_written
    except artifact_mod.StaleArtifact as exc:
        return f"skipped, stale artifact ({exc}); the next nightly scores it"
    return f"{report.rows_written:,} written"


def _first_daily_bar(engine, tickers: list[str]) -> date | None:
    """The earliest stored daily bar across `tickers`, or None."""
    from sqlalchemy import text

    with engine.connect() as conn:
        first: date | None = conn.execute(
            text("SELECT min(ts)::date FROM bars WHERE interval = '1d' AND ticker = ANY(:t)"),
            {"t": list(tickers)},
        ).scalar_one_or_none()
    return first


def _rebuild_history(engine, tickers: list[str], config, chash: str, start: date, end: date) -> int:
    """Rebuild everything computed from these tickers' daily bars.

    Indicators from `start` or the first stored bar, whichever is earlier,
    the universe for every live quarter, events from `event_start`, the
    backtest with its harness, paths, and then the slots this rebuild did
    not reproduce. Each step is idempotent and scoped to `tickers`.

    **Two callers.** `add-ticker`, after it fetches a new ticker's history,
    and `nightly`, for a ticker whose daily history the fetch just rewrote
    for a split. Until 2026-12-02 nothing did the second: SOXX, APH, MNST,
    RUSHA, RUSHB and CTVA had their bars re-fetched or back-adjusted while
    their indicators stayed on the pre-split scale, so close sat outside the
    bands on nearly every bar (SOXX: bb_mid/close 2.975, 23,574 events) and
    the nightly harness failed `no_lookahead` on SOXX.

    Returns the count of unreproduced events deleted.
    """
    from capitalscan.jobs import compute, db_io, ingest
    from capitalscan.jobs.progress import track
    from capitalscan.research.path_backfill import run_path_backfill

    first = _first_daily_bar(engine, tickers)
    indicators_from = min(start, first) if first is not None else start
    report = compute.run_indicators(
        tickers,
        indicators_from,
        end,
        engine=engine,
        params=config.indicators,
        max_workers=1,
        chunk_size=compute.INDICATOR_CHUNK_SIZE,
    )
    console.print(f"indicators: {report.rows_written:,} written")

    quarters = _live_quarters(engine, chash)
    for quarter in track(quarters, description="universe", label="quarter"):
        compute.run_universe(quarter, tickers=tickers, config=config)
    console.print(f"universe: {len(quarters)} quarter(s)")

    event_start = date.fromisoformat(config.splits.event_start)
    events_from = max(start, event_start)
    report = compute.run_events(tickers, events_from, end, config=config, max_workers=1)
    console.print(f"events: {report.rows_written:,} written")
    # The cleanup's cutoff: every slot this run wrote carries its `run_id`.
    events_run_id = report.run_id

    # **`cosmetic=True`, the weekly's scope** (2026-12-08). This passed False,
    # so the backtest wrote nothing for a ticker in neither universe and the
    # `drop_unreproduced_events` below deleted every row the weekly had priced
    # for it: 2,493 of SITM's on 2026-12-07, back to 2019. It also rewrites
    # every event's `fwd_ret_*d`, which the nightly fills only where NULL, so
    # a label read across a bad split heals in the same rebuild.
    backtest(
        tickers=",".join(tickers),
        workers=1,
        sweep=False,
        config_name=None,
        phase="all",
        chunk_size=25,
        cosmetic=True,
        quiet=False,
    )

    with ingest.run_job(
        engine, "path_backfill", {"workers": 1, "config_hash": chash, "tickers": tickers}
    ) as job_report:
        path_report = run_path_backfill(
            engine, config, job_report.run_id, max_workers=1, config_hash=chash, tickers=tickers
        )
        job_report.rows_written = path_report.rows_written
    console.print(f"path backfill: {path_report.rows_written:,} rows")

    # A slot only the old history produced keeps its old row, because
    # `events` upserts (BACKLOG, 2026-11-24: 30 EMBJ and SNDK rows).
    dropped = db_io.drop_unreproduced_events(engine, chash, tickers, events_from, events_run_id)
    console.print(f"events not reproduced by this rebuild: {dropped:,} deleted")
    return dropped


@app.command(name="add-ticker")
def add_ticker(
    symbols: str = typer.Argument(
        ..., help="Comma-separated symbols as Yahoo spells them, e.g. VGT or ^GSPC"
    ),
    etf: bool = typer.Option(
        False,
        "--etf",
        help="The symbols are funds or indexes. Each must already be in ETF_TICKERS "
        "and SEC_NON_FILER_TICKERS (ADR 147, ADR 154)",
    ),
    lookback: int = typer.Option(ADD_TICKER_LOOKBACK_DAYS, help="Days of daily history to fetch"),
    force: bool = typer.Option(
        False, "--force", help="Run even though `runs` shows another job in progress"
    ),
    probe: bool = typer.Option(
        True,
        "--probe/--no-probe",
        help="Refuse a symbol Yahoo has no recent bars for, before writing anything. "
        "--no-probe for repairing a retired symbol",
    ),
    ship: bool = typer.Option(
        False,
        "--ship",
        help="Score from the published model and ship these tickers to serving now, "
        "instead of at the next nightly. Safe during a live session",
    ),
) -> None:
    """Build a new ticker's whole history on the research machine.

    Every scheduled job reads `tickers` and `universe`, so a ticker with
    rows in both is picked up by the next run of each. What a new one
    needs is its history, built once. This is the procedure first run by
    hand for VGT on 2026-10-01 (OPERATIONS.md, "Adding a ticker"), where
    two steps were started by mistake for the whole generation and killed.

    **Probes Yahoo first** and refuses any symbol with no bars in the last
    `ADD_TICKER_PROBE_DAYS`, so a typo leaves no `tickers` row behind.

    In order: the `tickers` row (and, for a company, its CIK and sector), daily and
    hourly bars, actions, shares, earnings for a company, indicators, the
    universe for every quarter the generation holds, events, the backtest
    with its harness, and paths. All for these tickers only, and each step
    idempotent, so a rerun after a failure is safe.

    **Every fetch ends at the last closed session** (`_nightly_end`). Run
    mid-session, `date.today()` fetched a bar still forming and built
    indicators and events from it.

    **`--ship` sends the tickers to serving at the end** (2026-11-29):
    scores them from the published model, then `sync.run_ticker_sync`,
    which is safe while the poller writes. The poller re-reads its list each
    tick, so a name it should watch is polled within one interval.

    **The next nightly does the rest.** It fills peak labels, forward
    returns and predictions, and its sync ships the ticker to serving, full
    history included: since 2026-11-01 the incremental sync ships whole
    `bars` and `indicators` for any ticker the target lacks, and since
    2026-11-04 for any whose history starts later there. So a rerun that
    repairs a short history (HUBB and FISV, 2026-11-04) ships as well.

    **Refuses while another job runs**, because `universe` must not change
    under a running backtest (ADR 060). Run it outside the nightly windows
    (05:30 and 13:15 PT) and not during a Saturday weekly.
    """

    from capitalscan.core import training
    from capitalscan.jobs import db_io, ingest
    from capitalscan.jobs import sync as sync_mod
    from capitalscan.jobs.config import config_hash as compute_config_hash
    from capitalscan.jobs.fetch import yahoo
    from capitalscan.jobs.poll import _now_et

    tickers = [t.strip().upper() for t in symbols.split(",") if t.strip()]
    if not tickers:
        console.print("[red]error[/red]: no symbols given")
        raise typer.Exit(code=1)

    # ADR 147 and 154: a fund must be in both lists, or the model trains on it.
    half_listed = [
        t for t in tickers if (t in training.ETF_TICKERS) != (t in ingest.SEC_NON_FILER_TICKERS)
    ]
    if half_listed:
        console.print(
            f"[red]error[/red]: {', '.join(half_listed)} in only one of "
            "`core/training.py::ETF_TICKERS` and `jobs/ingest.py::SEC_NON_FILER_TICKERS`. "
            "A fund belongs in both (ADR 147, ADR 154)."
        )
        raise typer.Exit(code=1)
    funds = [t for t in tickers if t in training.ETF_TICKERS]
    companies = [t for t in tickers if t not in training.ETF_TICKERS]
    if etf and companies:
        console.print(
            f"[red]error[/red]: --etf, but {', '.join(companies)} not in `ETF_TICKERS`. "
            "Add each to `ETF_TICKERS` and `SEC_NON_FILER_TICKERS` in one PR, merge, and "
            "pull this machine first; neither list moves `config_hash`."
        )
        raise typer.Exit(code=1)

    config = _resolve_config_or_exit()
    chash = compute_config_hash(config)
    engine = db_io.get_engine()

    running = _jobs_running(engine)
    if running and not force:
        console.print("[red]error[/red]: another job is running on this database:")
        for run_id, job, started in running:
            console.print(f"  {job} {run_id} since {started}")
        console.print("Wait for it, or pass --force if `pg_stat_activity` shows it is a stale row.")
        raise typer.Exit(code=1)

    console.print(
        f"add-ticker: funds [{', '.join(funds) or '-'}], "
        f"companies [{', '.join(companies) or '-'}], config_hash={chash}"
    )
    end = _nightly_end(engine, _now_et())
    start = end - timedelta(days=lookback)

    if probe:
        recent = yahoo.fetch_bars_daily(tickers, end - timedelta(days=ADD_TICKER_PROBE_DAYS), end)
        known = set(recent["ticker"]) if not recent.empty else set()
        unknown = [t for t in tickers if t not in known]
        if unknown:
            console.print(
                f"[red]error[/red]: Yahoo has no bars in the last {ADD_TICKER_PROBE_DAYS} days "
                f"for {', '.join(unknown)}. Check the spelling (an index takes a caret, "
                "e.g. ^GSPC). Nothing was written. --no-probe repairs a retired symbol."
            )
            raise typer.Exit(code=1)

    ingest.ensure_tickers(tickers, engine)
    if companies:
        console.print(f"cik and name: filled {_fill_missing_cik(engine, companies)} row(s)")
        # `ensure_tickers` writes no sector, and a company without one is the
        # `missing_sector` defect in the training frame (core/training.py).
        # A fund has none to resolve (ADR 147).
        report = ingest.run_sector_backfill(companies, engine)
        console.print(f"sector: {report.notes}")
    # A history fetch: it starts at each ticker's first stored bar if that is
    # older, keeps stored rows Yahoo serves without a split they apply, and
    # writes nothing for a ticker whose short fetch would change the scale
    # (`ingest.guard_history_write`, 2026-12-21).
    daily = ingest.run_bars_daily(tickers, start, end)
    console.print(f"bars --daily: {daily.rows_written:,} written")
    # Yahoo serves 730 days of hourly bars at most, the window `bars --hourly
    # --backfill` asks for (DESIGN §4.4).
    report = ingest.run_bars_hourly(tickers, end - timedelta(days=730), end)
    console.print(f"bars --hourly: {report.rows_written:,} written")
    report = ingest.run_actions(tickers, start=start, end=end)
    console.print(f"actions: {report.rows_written:,} written")
    report = ingest.run_shares(tickers)
    console.print(f"shares: {report.rows_written:,} written")
    if companies:
        report = ingest.run_earnings(companies, historical=True, forward_days=0)
        console.print(f"earnings: {report.rows_written:,} written")
    # **No rebuild on a history that is not on one scale** (2026-12-08), the
    # same test the nightly holds a ticker back on. Rebuilding SITM on its
    # unadjusted history is what put a fake signal on the site. A ticker the
    # daily fetch held is the same case: its repair never reached `bars`.
    held = {**ingest.split_quarantine(engine, tickers, end), **daily.held}
    if held:
        for ticker, why in sorted(held.items()):
            console.print(f"[red]error[/red]: {ticker} held back: {why}")
        console.print(
            "Nothing rebuilt. Rerun once the vendor serves the full adjusted history, "
            "or back-adjust the stored rows by hand (OPERATIONS.md)."
        )
        raise typer.Exit(code=1)
    _rebuild_history(engine, tickers, config, chash, start, end)

    if ship:
        console.print(f"predict --from-artifact: {_score_from_artifact(engine, chash)}")
        shipped = sync_mod.run_ticker_sync(tickers, source=engine, config_hash=chash)
        console.print(
            "shipped to serving: " + ", ".join(f"{k} {v:,}" for k, v in shipped.rows.items())
        )

    console.print("add-ticker: done")
    _print_add_ticker_summary(engine, tickers, chash)
    if ship:
        console.print("On the site now. The next nightly fills peak labels and forward returns.")
    else:
        console.print(
            "The next nightly fills peak labels, forward returns and predictions, and its "
            "sync ships these tickers to serving with their full history."
        )


db_app = typer.Typer(help="Database operations")
app.add_typer(db_app, name="db")


@db_app.command()
def migrate(
    target: Optional[str] = typer.Option(
        None, "--target", help="Single target: research or serving. Default: both."
    ),
) -> None:
    """Apply migrations. Targets both research and serving databases by default."""
    from capitalscan.jobs import db as db_ops

    db_ops.migrate(only=target)


@db_app.command()
def status(
    target: Optional[str] = typer.Option(
        None, "--target", help="Single target: research or serving. Default: both."
    ),
) -> None:
    """Show current migration revision per database."""
    from capitalscan.jobs import db as db_ops

    db_ops.status(only=target)


@db_app.command()
def rollback(
    target: Optional[str] = typer.Option(
        None, "--target", help="Single target: research or serving. Default: both."
    ),
    yes: bool = typer.Option(False, "--yes", help="Skip confirmation prompt"),
) -> None:
    """Downgrade one migration level."""
    from capitalscan.jobs import db as db_ops

    if not yes:
        confirmed = typer.confirm("Downgrade one migration on the selected database(s)?")
        if not confirmed:
            raise typer.Abort()
    db_ops.rollback(only=target)


@db_app.command()
def schema() -> None:
    """Export research database schema to db/schema.sql via pg_dump."""
    from capitalscan.jobs import db as db_ops

    db_ops.schema()


@db_app.command("sync-config")
def db_sync_config() -> None:
    """Rewrite `serving_config` from the resolved config (ADR 115).

    `v_positions` reads its exit thresholds from that one row rather than
    from SQL literals, so this is the command that makes a threshold sweep
    visible on the position page. Run it after any change to `ExitParams`,
    and after `cscan db migrate` on a database whose row predates a new
    field.

    Idempotent. It writes one row and reports what changed, so running it
    when nothing moved prints "unchanged" rather than doing nothing
    silently.
    """
    from sqlalchemy import text

    from capitalscan.jobs import db_io
    from capitalscan.jobs.config import config_hash as compute_config_hash
    from capitalscan.jobs.views import (
        SERVING_CONFIG_COLUMNS,
        SERVING_CONFIG_UPSERT,
        serving_config_values,
    )

    config = _resolve_config_or_exit()
    values = serving_config_values(config, compute_config_hash(config))
    engine = db_io.get_engine()

    with engine.begin() as conn:
        before = (
            conn.execute(text(f"SELECT {', '.join(SERVING_CONFIG_COLUMNS)} FROM serving_config"))
            .mappings()
            .first()
        )
        conn.execute(text(SERVING_CONFIG_UPSERT), values)

    def _same(stored: object, wanted: object) -> bool:
        # Numeric-aware. `numeric(12,4)` reads back as Decimal("80.0000")
        # and the config field is `80.0`, so a string comparison marks every
        # threshold as changed on every run and the `*` markers stop meaning
        # anything.
        try:
            return float(stored) == float(wanted)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return stored == wanted

    changed = [
        name
        for name in SERVING_CONFIG_COLUMNS
        if before is None or not _same(before[name], values[name])
    ]
    console.print(f"serving_config: config_hash={values['config_hash']}")
    for name in SERVING_CONFIG_COLUMNS:
        mark = "[yellow]*[/yellow]" if name in changed else " "
        console.print(f"  {mark} {name} = {values[name]}")
    if before is None:
        console.print("[green]wrote[/green] the first serving_config row")
    elif changed:
        console.print(f"[green]updated[/green] {len(changed)} field(s)")
    else:
        console.print("unchanged")

    # The serving store, written second and on purpose. Research is the
    # source of truth and is already committed above, so a network problem
    # reaching the cloud copy cannot discard the local row -- the same
    # reasoning `cscan nightly` applies to its own sync step.
    #
    # Without this the deployed site keeps reading the previous config
    # generation, and reads it *silently*: `web/lib/db.ts` pins every
    # connection from this table (ADR 115), so `ALTER DATABASE ... SET` does
    # not reach it, and `current_setting(..., true)` returns NULL rather
    # than raising. Cost on 2026-08-21: five hours of a stale screener.
    from capitalscan.jobs import sync as sync_job

    try:
        serving = sync_job.serving_engine()
    except RuntimeError as exc:
        # Visible, matching `cscan db migrate`'s `skip <target>: <VAR> not
        # set`. A chain that quietly stops one step short is how a deployed
        # site goes stale without anyone noticing.
        console.print(f"[yellow]skip[/yellow] serving: {exc}")
        return

    try:
        with serving.begin() as conn:
            conn.execute(text(SERVING_CONFIG_UPSERT), values)
    except Exception as exc:  # noqa: BLE001 - research is already written
        console.print(f"[yellow]warn[/yellow] serving write failed, research is unaffected: {exc}")
        raise typer.Exit(code=1) from None
    console.print(f"[green]serving[/green]: serving_config set to {values['config_hash']}")


@db_app.command("grant-readonly")
def db_grant_readonly(
    role: str = typer.Option("capscan_ro", "--role", help="Role name"),
    password: str = typer.Option(..., "--password", help="Role password", prompt=False),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print the statements, run nothing"),
) -> None:
    """Provision the MCP server's read-only role (ADR 027).

    Idempotent: safe to re-run, and a re-run *narrows* rather than only
    adding, so a role that was over-granted by hand comes back to the
    intended set.

    Not a migration. Roles are cluster-level objects, so one created by
    Alembic would be created once per database the chain touches, collide on
    the second, and survive a downgrade of the database that made it.

    After this, point the server at it:

        DATABASE_URL_MCP=postgresql://capscan_ro:<password>@localhost:5432/capitalscan

    `--password` is required rather than generated, so the value is one the
    operator already has somewhere. It is never echoed; `--dry-run` prints
    the statements with it redacted.
    """
    from sqlalchemy import text

    from capitalscan.jobs import db_io
    from capitalscan.jobs.roles import InvalidRoleName, grant_statements, redacted

    engine = db_io.get_engine()
    database = engine.url.database or ""
    try:
        statements = grant_statements(role, password, database)
    except InvalidRoleName as exc:
        console.print(f"[red]error[/red]: {exc}")
        raise typer.Exit(code=2) from None

    if dry_run:
        for statement in redacted(statements, password):
            console.print(statement.strip())
        console.print(f"[yellow]dry run[/yellow]: {len(statements)} statement(s), nothing executed")
        return

    with engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))

    console.print(f"[green]granted[/green]: {role} may SELECT on {database}, and nothing else")
    console.print(
        f"set DATABASE_URL_MCP=postgresql://{role}:<password>@"
        f"{engine.url.host}:{engine.url.port}/{database}"
    )


mcp_app = typer.Typer(help="MCP server (ADR 027, Session 16)")
app.add_typer(mcp_app, name="mcp")


@mcp_app.command("serve")
def mcp_serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind address"),
    port: int = typer.Option(8787, "--port", help="Bind port"),
) -> None:
    """Serve the seven tools over streamable HTTP, authenticated.

    Refuses to start without `MCP_BEARER_TOKEN`. An unauthenticated MCP
    endpoint is an open database proxy (ADR 027), and a warning printed
    beside a live open endpoint is not a mitigation.

    `127.0.0.1` by default. Binding `0.0.0.0` on a server whose only
    authentication is one shared bearer token is a deliberate act, so it has
    to be typed.
    """
    from capitalscan.jobs.db import _load_env
    from capitalscan.mcp.auth import MissingToken
    from capitalscan.mcp.server import resolve_database_url, run

    # `.env.local` is a developer convenience that `cscan` provides and the
    # process environment does not. Every other command reaches it through
    # `db_io.get_engine()`; this one never opens an engine itself, so it has
    # to load it explicitly.
    #
    # Without this, `cscan mcp serve` read a bare `os.environ`, found
    # neither `DATABASE_URL_MCP` nor `MCP_BEARER_TOKEN`, and exited 1 with
    # "neither ... is set" while both sat in `.env.local`. The end-to-end
    # check missed it because it set `os.environ` directly and never went
    # through the CLI.
    #
    # `build_app` and `run` deliberately do *not* do this: a deployment gets
    # its environment from the platform, and a server that reads a dotfile
    # off disk in production is a server that behaves differently there.
    _load_env()

    url, readonly = resolve_database_url()
    if not url:
        console.print(
            "[red]error[/red]: neither DATABASE_URL_MCP nor DATABASE_URL_RESEARCH is set."
        )
        raise typer.Exit(code=1)
    if readonly:
        console.print("[green]read-only[/green]: serving through DATABASE_URL_MCP")
    else:
        # Loud, because the whole point of the second layer is that a future
        # handler bug should not be able to write. Running without it is a
        # supported development choice and an unsupported deployment.
        console.print(
            "[yellow]warning[/yellow]: DATABASE_URL_MCP is unset, so the server "
            "reads through the read-write research role. Defense in depth is off. "
            "Run `cscan db grant-readonly` and set DATABASE_URL_MCP."
        )
    if host != "127.0.0.1":
        console.print(f"[yellow]binding {host}[/yellow]: reachable beyond this machine")

    try:
        run(host=host, port=port)
    except MissingToken as exc:
        console.print(f"[red]error[/red]: {exc}")
        raise typer.Exit(code=1) from None


@mcp_app.command("tools")
def mcp_tools() -> None:
    """Print the seven tool names and their generated input schemas.

    The schemas are generated from `handlers.enums`, so this is also how you
    check that a new signal type reached the wire without editing anything
    under `mcp/`.
    """
    import asyncio
    import json

    from capitalscan.mcp.server import build_mcp_server

    listed = asyncio.run(build_mcp_server().list_tools())
    for tool in listed:
        console.print(f"[bold]{tool.name}[/bold]")
        console.print(json.dumps(tool.input_schema, indent=2))


path_app = typer.Typer(help="Forward path store (Session 10)")


@path_app.command("peak-labels")
def path_peak_labels_cmd(
    config_hash: Optional[str] = typer.Option(
        None, "--config-hash", help="Default: the resolved config's own hash"
    ),
) -> None:
    """Materialize `events.peak_ret_*d` from `path` (ADR 093 amendment).

    Idempotent and set-based: one UPDATE recomputes every event of one
    config from `path`, so an event whose forward window closed since the
    last run picks up its value and one still accumulating stays NULL
    rather than freezing at a partial maximum.

    Scoped to a single `config_hash`, defaulting to the resolved config's
    (user's decision, 2026-08-09): only the live hash is in use, and the
    superseded generations in `events` are kept as database history rather
    than as anything a query reads.
    """
    from capitalscan.jobs import db_io, ingest
    from capitalscan.jobs.config import config_hash as compute_config_hash
    from capitalscan.research.peak_labels import FAMILIES, backfill_extremum_labels

    config = _resolve_config_or_exit()
    chash = config_hash or compute_config_hash(config)
    engine = db_io.get_engine()

    with ingest.run_job(engine, "peak_labels", {"config_hash": chash}) as job:
        # **Every family, not just `peak`.** ADR 175 added the trough family
        # and `features.LABEL_COLS` now requires it, so a writer that
        # refreshed only the peak columns would leave every new event with a
        # NULL trough and `build_training_frame` would silently drop it -- a
        # training set that shrinks with no error. That is the
        # `events.giveback` failure exactly: a column added by migration
        # with no writer ever run.
        updated = sum(
            backfill_extremum_labels(engine, chash, config.stats.fwd_ret_horizons, family)
            for family in FAMILIES
        )
        job.rows_written = updated

    console.print(f"extremum labels: config_hash={chash} rows_updated={updated:,}")


@path_app.command("backfill")
def path_backfill_cmd(
    quiet: bool = typer.Option(False, "--quiet", help="JSON-lines progress instead of a live bar"),
    workers: int = typer.Option(1, help="ProcessPoolExecutor workers; 1 runs serially"),
    config_hash: Optional[str] = typer.Option(
        None, "--config-hash", help="Default: the resolved config's own hash"
    ),
    tickers: Optional[str] = typer.Option(
        None,
        "--tickers",
        help="Comma-separated tickers; default every ticker in the generation",
    ),
) -> None:
    """Populate `path` and `events.fwd_window_days` for every filled entry
    of one `config_hash`, or of the `--tickers` named.

    Scoped to a single generation since 2026-08-17, matching
    `cscan path peak-labels`. Unscoped, this walked every event of every
    config ever backtested: 23 generations, 5,568,263 events, 2h56m, and
    67.5M `path` rows of which only four generations' worth had any
    consumer.

    That is not merely wasteful — it is self-undoing. Superseded events are
    kept deliberately (ADR 096) so published numbers stay auditable and two
    populations can be compared at the event level, so an unscoped backfill
    regenerates every path row a manual prune removes.
    """
    from capitalscan.jobs import db_io, ingest
    from capitalscan.jobs.config import config_hash as compute_config_hash
    from capitalscan.research.path_backfill import run_path_backfill

    config = _resolve_config_or_exit()
    chash = config_hash or compute_config_hash(config)
    only = [t.strip().upper() for t in tickers.split(",") if t.strip()] if tickers else None
    engine = db_io.get_engine()
    with ingest.run_job(
        engine, "path_backfill", {"workers": workers, "config_hash": chash, "tickers": only}
    ) as job_report:
        report = run_path_backfill(
            engine,
            config,
            job_report.run_id,
            quiet=quiet,
            max_workers=workers,
            config_hash=chash,
            tickers=only,
        )
        job_report.rows_written = report.rows_written
    console.print(
        f"path backfill: events_processed={report.events_processed} "
        f"skipped_unfilled={report.events_skipped_unfilled} "
        f"skipped_no_signal_bar={report.events_skipped_no_signal_bar} "
        f"rows_written={report.rows_written}"
    )
    if report.events_skipped_no_signal_bar:
        console.print(
            f"[yellow]{report.events_skipped_no_signal_bar} event(s) skipped: no `1d` bar "
            "yet for their signal_date (likely today's live events, before the EOD bars "
            "job has run). Rerun this command after bars catch up.[/yellow]"
        )


@path_app.command("capture")
def path_capture_cmd(
    quiet: bool = typer.Option(False, "--quiet", help="JSON-lines progress instead of a live bar"),
    workers: int = typer.Option(1, help="ProcessPoolExecutor workers; 1 runs serially"),
) -> None:
    """Task 10.6: append path rows for events with an incomplete forward
    window. Intended to run nightly, after `events` — cheap because it
    only touches tickers with at least one incomplete-window event, unlike
    `path backfill`'s full recompute.

    Scoped to the resolved config's `config_hash` since 2026-08-17, same
    as `path backfill` and `path peak-labels`. The incomplete-window filter
    already hid most of the cross-config cost here, since a 2010 event's
    window closed years ago — but a superseded generation's events could
    still be selected by a `window_days` change, so the scope is explicit
    rather than incidental.
    """
    from capitalscan.jobs import db_io, ingest
    from capitalscan.jobs.config import config_hash as compute_config_hash
    from capitalscan.research.path_backfill import run_path_capture

    config = _resolve_config_or_exit()
    chash = compute_config_hash(config)
    engine = db_io.get_engine()
    with ingest.run_job(
        engine, "path_capture", {"workers": workers, "config_hash": chash}
    ) as job_report:
        report = run_path_capture(
            engine,
            config,
            job_report.run_id,
            quiet=quiet,
            max_workers=workers,
            config_hash=chash,
        )
        job_report.rows_written = report.rows_written
    console.print(
        f"path capture: events_processed={report.events_processed} "
        f"skipped_unfilled={report.events_skipped_unfilled} "
        f"skipped_no_signal_bar={report.events_skipped_no_signal_bar} "
        f"rows_written={report.rows_written}"
    )
    if report.events_skipped_no_signal_bar:
        console.print(
            f"[yellow]{report.events_skipped_no_signal_bar} event(s) skipped: no `1d` bar "
            "yet for their signal_date (likely today's live events, before the EOD bars "
            "job has run). Rerun this command after bars catch up.[/yellow]"
        )


@path_app.command("reconcile")
def path_reconcile_cmd(
    config_hash: str = typer.Option(
        ...,
        "--config-hash",
        help="events.config_hash to reconcile against (not run_id: see reconcile()'s docstring)",
    ),
) -> None:
    """Task 10.4: diff path-derived labels against Session 9's stored labels."""
    from capitalscan.jobs import db_io
    from capitalscan.research.path_reconcile import reconcile

    config = _resolve_config_or_exit()
    engine = db_io.get_engine()
    report = reconcile(engine, config, config_hash)
    console.print(f"reconcile: config_hash={config_hash} total_events={report.total_events}")
    for col, frame in report.mismatches.items():
        tag = "[yellow]explained[/yellow]" if col in report.explained else "[red]UNEXPLAINED[/red]"
        sample_ids = list(frame["event_id"].head(5))
        excluded_note = ""
        if col in report.recent_events_excluded:
            excluded_note = (
                f" ({report.recent_events_excluded[col]} more excluded: "
                "recent, bars still settling)"
            )
        if col in report.incomplete_window_excluded:
            excluded_note += (
                f" ({report.incomplete_window_excluded[col]} more excluded: "
                "forward window still accumulating)"
            )
        console.print(
            f"  {col}: {len(frame)} mismatches {tag} "
            f"(sample event_ids: {sample_ids}){excluded_note}"
        )
    # A column whose mismatches were *entirely* excluded is absent from
    # `report.mismatches` (the filters never leave an empty-but-present
    # key), so the loop above prints nothing for it. Printing the orphaned
    # counts here keeps the exclusions visible instead of letting a fully
    # excluded column read as a column with no mismatches at all.
    orphaned: dict[str, list[str]] = {}
    for label, counts in (
        ("recent, bars still settling", report.recent_events_excluded),
        ("forward window still accumulating", report.incomplete_window_excluded),
    ):
        for col, n in counts.items():
            if col not in report.mismatches:
                orphaned.setdefault(col, []).append(f"{n} excluded: {label}")
    for col, notes in orphaned.items():
        console.print(f"  {col}: 0 mismatches ({'; '.join(notes)})")
    console.print("[green]PASS[/green]" if report.passes else "[red]FAIL[/red]")
    if not report.passes:
        raise typer.Exit(code=1)


app.add_typer(path_app, name="path")


stats_app = typer.Typer(help="Statistics layer (Phase 4, Session 11)")


@stats_app.command("self-validate")
def stats_self_validate_cmd(
    seed: int = typer.Option(20260811, help="Base seed; replication r uses seed + 1000*r"),
    replications: int = typer.Option(10, help="Independent synthetic worlds"),
    check_broken: bool = typer.Option(
        True,
        help="Also run the deliberately-broken variant and confirm the null test catches it",
    ),
) -> None:
    """Session 11.4's gate: the null test and the recovery test (ADR 087).

    Reads nothing and writes nothing. Every number comes from seeded
    synthetic data with a known answer, so this is re-runnable at will and
    cannot touch production data.
    """
    from capitalscan.research.selfvalidation import (
        confirm_broken_variant_fails,
        run_null_test,
        run_recovery_test,
    )

    if check_broken:
        null, broken = confirm_broken_variant_fails(seed=seed, replications=replications)
    else:
        null, broken = run_null_test(seed=seed, replications=replications), None

    console.print(
        f"null test: {null.n_significant}/{null.n_tests} cells at q < {null.alpha} = "
        f"[bold]{null.rate:.2%}[/bold] (threshold {null.threshold:.0%}) "
        f"over {null.replications} replications"
    )
    console.print(
        f"  rho_bar={null.rho_bar:.4f} k_bar={null.mean_k_bar:.2f} "
        f"n={null.mean_n:.1f} n_eff={null.mean_n_eff:.1f} z_sd_iqr={null.z_sd:.3f} "
        f"upper_tail={null.upper_tail_rate:.2%} "
        f"min_p={null.min_p_value:.3g}"
    )
    console.print(
        "  per-replication rates: " + ", ".join(f"{r:.1%}" for r in null.rate_by_replication)
    )

    recovery = run_recovery_test(seed=seed + 1)
    console.print(
        f"recovery test: analytical={recovery.analytical:.4f} "
        f"measured={recovery.measured:.4f} gap=[bold]{recovery.gap_pct_points:.3f}[/bold] pp "
        f"(tolerance {recovery.tolerance_pct_points:.1f} pp, "
        f"{recovery.n_ticker_years} ticker-years)"
    )

    if broken is not None:
        caught = broken.rate > broken.threshold
        console.print(
            f"broken variant (SE on raw n): {broken.rate:.2%} at q < {broken.alpha} "
            f"z_sd_iqr={broken.z_sd:.3f} -> "
            + ("[green]caught[/green]" if caught else "[red]NOT CAUGHT[/red]")
        )

    # Report the state of the world before the verdict, never instead of it.
    ok = null.passed and recovery.passed and (broken is None or broken.rate > broken.threshold)
    console.print("[green]PASS[/green]" if ok else "[red]FAIL[/red]")
    if not ok:
        raise typer.Exit(code=1)


@stats_app.command("rho")
def stats_rho_cmd(
    config_hash: str = typer.Option(
        ...,
        "--config-hash",
        help="events.config_hash to measure. One rho_era row per era of that config",
    ),
) -> None:
    """Session 11.3: measure `rho_bar` per era and write `rho_era` (ADR 098).

    Session 12 cannot interpret a single `cell_stats` row without the
    `rho_era` row sharing its `config_hash` — `n_eff` is computed from the
    stored `rho_empirical`, so this is a prerequisite, not a report.

    Additive and re-runnable: the write upserts on `(era, config_hash)`, so
    a second config adds rows rather than replacing the first's, and a rerun
    against the same config refreshes its own rows and nothing else.
    """
    from capitalscan.jobs import db_io, ingest
    from capitalscan.jobs.provenance import git_sha
    from capitalscan.research.rho import run_rho_eras

    engine = db_io.get_engine()
    with ingest.run_job(engine, "rho", {"config_hash": config_hash}) as job:
        report = run_rho_eras(engine, config_hash, job.run_id, git_sha())
        job.rows_written = report.rows_written

    if report.n_events == 0:
        console.print(f"[red]no events for config_hash={config_hash}[/red]")
        raise typer.Exit(code=1)

    console.print(
        f"rho: config_hash={config_hash} run_id={report.run_id} "
        f"events={report.n_events} tickers={report.n_tickers} "
        f"rows_written={report.rows_written}"
    )
    for e in report.estimates:
        if e.rho_empirical is None:
            console.print(f"  {e.era}: [yellow]no measurable co-firing, no row written[/yellow]")
            continue
        factor = "null" if e.rho_factor_implied is None else f"{e.rho_factor_implied:.4f}"
        gap = "null" if e.rho_gap is None else f"{e.rho_gap:+.4f}"
        beta = "null" if e.mean_beta is None else f"{e.mean_beta:.3f}"
        console.print(
            f"  {e.era}: rho_empirical={e.rho_empirical:.4f} rho_factor_implied={factor} "
            f"rho_gap={gap} n_pairs={e.n_pairs} n_cofire_days={e.n_cofire_days} "
            f"mean_beta={beta}"
        )
    # An era measured but not written leaves every cell_stats row for that
    # era uninterpretable, so it is called out rather than left to the
    # reader to notice a missing line.
    if report.skipped_eras:
        console.print(f"[yellow]eras written with no rho_empirical: {report.skipped_eras}[/yellow]")


@stats_app.command("cells")
def stats_cells_cmd(
    config_hash: str = typer.Option(
        ..., "--config-hash", help="events.config_hash to measure the headline grid against"
    ),
    split_key: str = typer.Option(
        "train", help="train | validate | holdout (holdout needs --spend-holdout)"
    ),
    write: bool = typer.Option(True, help="Write to cell_stats. --no-write measures only"),
    spend_holdout: bool = typer.Option(
        False,
        "--spend-holdout",
        help="Run the one holdout evaluation (ADR 033, ADR 214). Writes, and refuses a rerun",
    ),
    placebo_workers: int = typer.Option(
        DEFAULT_VARIANCE.placebo_workers,
        "--placebo-workers",
        help="Processes for ADR 209's placebo inflation factor. 1 runs serially",
    ),
) -> None:
    """Session 12's headline grid (DESIGN §6.7-§6.11, ADR 102).

    **Added 2026-08-13.** `research.cell_stats.run_cell_stats` shipped in
    Session 12 with no entry point and no caller outside its tests, so the
    published twelve-cell table was produced ad hoc and could not be
    reproduced by anyone reading the CLI. Found while re-measuring under a
    new `config_hash`.

    Since ADR 209 every fire enters a cell, and `n_eff`, the interval and
    the p-value come from a month x `cluster_id` cluster-robust variance,
    widened by a placebo inflation factor measured per scope on each run.
    `rho_era` no longer enters any row.

    **Holdout runs once per generation** (ADR 033, ADR 214), only with
    `--spend-holdout`, always writes, and refuses when `cell_stats` already
    holds holdout rows for the hash. Its placebo runs inside the holdout and
    its factor never falls below validate's (`holdout_inflation_floor`).

    Additive and re-runnable for train and validate. The write upserts on `(cell_id, config_hash)`
    — ADR 096's composite key — so a second config adds rows rather than
    replacing the first's, and a rerun refreshes its own rows and nothing
    else.
    """
    from capitalscan.jobs import db_io, ingest
    from capitalscan.jobs.provenance import git_sha
    from capitalscan.research.cell_stats import run_cell_stats

    vp = dataclasses.replace(DEFAULT_VARIANCE, placebo_workers=placebo_workers)
    config = _resolve_config_or_exit()
    engine = db_io.get_engine()

    with ingest.run_job(
        engine, "cell_stats", {"config_hash": config_hash, "split_key": split_key}
    ) as job:
        rows, report = run_cell_stats(
            engine,
            config_hash,
            split_key,
            cfg=config,
            vp=vp,
            run_id=job.run_id,
            git_sha=git_sha(),
            write=write,
            spend_holdout=spend_holdout,
        )
        job.rows_written = report.n_written

    console.print(report.summary())
    if rows.empty:
        console.print("[red]no cells measured — check that events exist for this config[/red]")
        raise typer.Exit(code=1)


@stats_app.command("artifacts")
def stats_artifacts_cmd(
    config_hash: Optional[str] = typer.Option(
        None, "--config-hash", help="Default: the resolved config's own hash"
    ),
    splits: str = typer.Option("train,validate", help="Comma-separated splits to render"),
    output_dir: Path = typer.Option(Path("reports/phase4"), help="Where artifacts are written"),
) -> None:
    """Regenerate Phase 4's rendered artifacts for one `config_hash`.

    **Why this exists.** `research/curves.py` and `research/chart_arms.py`
    shipped in Session 14 with no entry point of any kind — `curves.py`'s
    own docstring refers to "14.6's CLI hook", which was never built. The
    eight artifacts under `reports/phase4/` could therefore be produced
    once, by hand, and never reproduced from the CLI.

    That is the same defect `cscan stats cells` was added to close: a
    published result nobody can regenerate is a published result nobody can
    check. `research/drawdown_slice.py` had a `__main__` and so was the
    only third of the set that was reachable.

    Renders three families per split:

      equity_curves_<hash>_<split>.csv    buy-hold, signal, and the
                                          2.5/50/97.5 null band, one row
                                          per trading day
      three_arms_<hash>_<split>.svg       those curves plus a summary table
                                          and the verdict in words
      drawdown_slice_<hash>_<split>.svg   ADR 015's slice, plus its CSV

    The curve CSV is written first because `export_three_arm_chart` reads
    it — the chart is a pure render of what the CSV holds, so the two can
    never disagree about what was measured.

    **Holdout is not offered.** Passing `--splits holdout` would spend the
    one evaluation CLAUDE.md reserves for the end of the project on a
    routine refresh.
    """
    from capitalscan.jobs import db_io, ingest
    from capitalscan.jobs.config import config_hash as compute_config_hash
    from capitalscan.research.benchmarks import run_benchmarks
    from capitalscan.research.chart_arms import export_three_arm_chart
    from capitalscan.research.curves import export_curves
    from capitalscan.research.drawdown_slice import export_drawdown_slice

    config = _resolve_config_or_exit()
    chash = config_hash or compute_config_hash(config)
    requested = [s.strip() for s in splits.split(",") if s.strip()]
    if "holdout" in requested:
        console.print(
            "[red]error[/red]: holdout is evaluated exactly once, at the end of the "
            "project. Rendering it here would spend that evaluation on a refresh."
        )
        raise typer.Exit(code=2)

    engine = db_io.get_engine()
    written: list[Path] = []
    with ingest.run_job(
        engine, "phase4_artifacts", {"config_hash": chash, "splits": requested}
    ) as job:
        for split in requested:
            # `collect_curves=True` is what populates `report.curves`; the
            # default path leaves it None so an ordinary `stats benchmarks`
            # run pays nothing for series it will not use.
            # `run_benchmarks` returns `(frame, report)`. The frame is the
            # `benchmarks` rows, which already exist for this hash, so
            # `write=False` keeps this command a pure render.
            _frame, report = run_benchmarks(
                engine,
                chash,
                split,
                cfg=config,
                run_id=job.run_id,
                collect_curves=True,
                write=False,
            )
            if report.curves is None:
                console.print(f"[yellow]skip {split}[/yellow]: no curves returned")
                continue

            _, curve_path = export_curves(report.curves, chash, split, output_dir)
            chart_path = export_three_arm_chart(engine, chash, split, output_dir=output_dir)
            dd_svg, dd_csv = export_drawdown_slice(engine, chash, split, output_dir=output_dir)
            written += [curve_path, chart_path, dd_svg, dd_csv]
            console.print(f"{split}: {curve_path.name}, {chart_path.name}, {dd_svg.name}")

        job.rows_written = len(written)

    console.print(f"artifacts: {len(written)} files under {output_dir}")


@stats_app.command("benchmarks")
def stats_benchmarks_cmd(
    config_hash: str = typer.Option(
        ..., "--config-hash", help="events.config_hash to measure the arms against"
    ),
    split_key: str = typer.Option("train", help="train | validate | holdout"),
    replications: Optional[int] = typer.Option(
        None,
        help="Random-entry replications. Defaults to StatsParams.n_replications_default (200). "
        "Use 50 during sweeps where ranking rather than significance is the goal (ADR 061)",
    ),
    write: bool = typer.Option(True, help="Write to benchmarks. --no-write measures only"),
    workers: int = typer.Option(
        1,
        help="Processes for the random-entry replications. Each rebuilds its own panels "
        "(~35s) and then runs its share at ~4.5s each, so 8 takes 200 replications from "
        "~15.6 min to ~2.5. Ignored when curves are collected",
    ),
) -> None:
    """Session 13: the eight benchmark arms (DESIGN §6.4-§6.6, ADR 012).

    Buy-and-hold, signal entry, a 200-replication random-entry null,
    trim-and-redeploy, four DCA variants, and ADR 099's high-breadth subset
    re-run of the three-arm comparison. All on one universe and one date
    range, which is the entire basis of the comparison (ADR 012).

    Additive and reversible: every row carries this invocation's `run_id`,
    and `DELETE FROM benchmarks WHERE run_id = '...'` reverses the run
    completely. Nothing else is written and no existing table is touched.

    The signal arm's position against the 97.5th percentile of the null is
    reported whichever way it falls. A gate that requires a favorable result
    is not a gate.
    """
    from rich.progress import BarColumn, Progress, TextColumn, TimeRemainingColumn

    from capitalscan.jobs import db_io, ingest
    from capitalscan.jobs.provenance import git_sha
    from capitalscan.research.benchmarks import run_benchmarks

    config = _resolve_config_or_exit()
    engine = db_io.get_engine()
    n_reps = config.stats.n_replications_default if replications is None else replications

    # Two passes over the replications (pooled, then the high-breadth
    # subset), so the bar's total is doubled rather than resetting halfway.
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TimeRemainingColumn(),
        console=console,
    ) as bar:
        task = bar.add_task("null replications", total=max(2 * n_reps, 1))

        def _tick(done: int, total: int) -> None:
            bar.update(task, advance=1)

        with ingest.run_job(
            engine,
            "benchmarks",
            {"config_hash": config_hash, "split_key": split_key, "replications": n_reps},
        ) as job:
            _rows, report = run_benchmarks(
                engine,
                config_hash,
                split_key,
                cfg=config,
                replications=n_reps,
                run_id=job.run_id,
                git_sha=git_sha(),
                write=write,
                progress=_tick,
                max_workers=workers,
            )
            job.rows_written = report.rows_written

    console.print(report.summary())
    for note in report.notes:
        console.print(f"  {note}")
    if report.signal_exceeds_null is None:
        console.print("[yellow]no stored null to test against[/yellow]")
    elif report.signal_exceeds_null:
        console.print("[green]signal arm is above the null's 97.5th percentile[/green]")
    else:
        console.print("[yellow]signal arm is at or below the null's 97.5th percentile[/yellow]")


@stats_app.command("returns")
def stats_returns(
    config_hash: str = typer.Option(..., "--config-hash", help="Config generation to measure"),
    split_key: str | None = typer.Option(None, "--split-key", help="train | validate | holdout"),
    entry_kind: str = typer.Option("next_open", "--entry-kind"),
    by: str | None = typer.Option(None, "--by", help="Group by: split_key, era, side, ..."),
    cluster_heads_only: bool = typer.Option(
        False, "--cluster-heads-only", help="Reproduce a pre-2026-09-01 figure"
    ),
    compare_to: list[str] = typer.Option(
        [], "--compare-to", help="label=hash, repeatable, for a sweep table"
    ),
) -> None:
    """Strategy return distribution, counting every fire (ADR 165).

    **The reason this is a command and not a query.** Every strategy-return
    figure in `RESULTS.md` before 2026-09-01 was hand-rolled SQL, and the
    `max_hold_days` table was written that way twice and wrong both times --
    once filtering `is_cluster_head` (which for that sweep returns a
    different population per arm), once omitting `in_trade` and averaging
    two entry kinds together. The arithmetic was never the problem; which
    rows were being averaged was.

    Counts every fire by default. `cell_stats` and `benchmarks` keep the
    cluster-head filter and are untouched -- see ADR 165 for why the two
    questions want opposite populations.
    """
    from capitalscan.jobs import db_io
    from capitalscan.research import returns as returns_mod

    engine = db_io.get_engine()
    try:
        if compare_to:
            # **`rsplit`, not `split`.** The label is arbitrary text and
            # routinely contains `=` -- `hold=10=d750336f30551cab` is the
            # natural way to write it. Splitting on the first separator
            # made the label "hold" and the hash "10=d750336f30551cab",
            # which reached Postgres as a config hash and failed there.
            arms = dict(pair.rsplit("=", 1) for pair in compare_to)
            frame = returns_mod.compare(
                engine,
                arms,
                split_key=split_key or "train",
                entry_kind=entry_kind,
                cluster_heads_only=cluster_heads_only,
            )
        else:
            frame = returns_mod.strategy_returns(
                engine,
                config_hash,
                split_key=split_key,
                entry_kind=entry_kind,
                by=by,
                cluster_heads_only=cluster_heads_only,
            )
    except returns_mod.UngroupableColumn as exc:
        console.print(f"[red]error[/red]: {exc}")
        raise typer.Exit(code=2) from None

    if frame.empty:
        console.print("[yellow]no rows[/yellow] for that config and split")
        raise typer.Exit(code=1)

    # Plain text rather than a `rich.Table`: nine numeric columns plus a
    # label do not fit a default terminal, and rich truncates *headers*
    # ("mean_…", "p01_…"), which is the worst failure mode for a table
    # whose whole content is which number is which.
    console.print(frame.to_string(index=False))
    if not cluster_heads_only:
        console.print(
            "[dim]counting every fire; `cell_stats` and `benchmarks` keep the "
            "cluster-head filter (ADR 165)[/dim]"
        )


model_app = typer.Typer(help="Model layer (Phase 6, ADR 113)")


@model_app.command("gate")
def model_gate(
    config_hash: str = typer.Option(..., "--config-hash", help="Config generation to evaluate"),
    out: str | None = typer.Option(None, "--out", help="Write the per-head table to this CSV"),
) -> None:
    """ADR 113 check 5 and DESIGN 7.6 coverage, on the **validate** split.

    Fits each of the twenty heads once on all of train and scores it on a
    split it has never seen. `cscan model fit` (research/train.py) answers
    a different question -- walk-forward CV *inside* train -- and returns
    no booster on purpose.

    **Check 5's baseline is the global unconditional quantile** (ADR 167).
    ADR 113 said "per-ticker-year", inherited from the cell grid; across
    ADR 019's temporal split the ticker-year overlap is zero and a faithful
    reconstruction would be an oracle fitted on the labels being scored.
    Per-sector and per-ticker are reported and gate nothing.

    **The kill criterion hangs on check 5**, so this command prints it
    plainly rather than burying it: a model no better than a constant
    retires the two-indicator hypothesis at the model layer.
    """
    from capitalscan.jobs import db_io
    from capitalscan.research import features as feat_mod
    from capitalscan.research import promotion

    engine = db_io.get_engine()

    console.print("building frames...")
    train_frame, train_report = feat_mod.build_training_frame(engine, config_hash, split="train")
    val_frame, val_report = feat_mod.build_training_frame(engine, config_hash, split="validate")
    for label, frm, rep in (
        ("train", train_frame, train_report),
        ("validate", val_frame, val_report),
    ):
        console.print(
            f"  {label:<9}{len(frm):>8,} rows   "
            f"(dropped: {rep.dropped_etf} etf, "
            f"{rep.dropped_missing_sector} no-sector, {rep.dropped_no_label} no-label)"
        )

    if val_frame.empty:
        console.print("[red]validate split is empty[/red]; nothing to check")
        raise typer.Exit(code=1)

    # The fold builder needs the exchange calendar to place a horizon's
    # forward window. Read from `trading_days` rather than counting calendar
    # days: a five-day horizon spans a weekend.
    from sqlalchemy import text as _text

    with engine.connect() as conn:
        calendar = list(conn.execute(_text("SELECT d FROM trading_days ORDER BY d")).scalars())
    console.print(f"fitting {len(promotion.train.all_heads())} heads on train...")
    report = promotion.run_gate(train_frame, val_frame, calendar)

    frame = report.summary()
    console.print(frame.to_string(index=False))

    if out:
        frame.to_csv(out, index=False)
        console.print(f"wrote {out}")

    beat = sum(1 for e in report.evaluations if e.beats_global)
    beat_sector = sum(1 for e in report.evaluations if e.beats_sector)
    cov = sum(1 for e in report.evaluations if e.coverage_ok)
    total = len(report.evaluations)

    console.print("")
    console.print(
        f"[bold]check 5[/bold] (ADR 113/167): {beat}/{total} heads beat the global baseline"
    )
    console.print(f"  of those, {beat_sector}/{total} also beat the per-sector baseline")
    console.print(
        f"[bold]coverage[/bold] (DESIGN 7.6): {cov}/{total} heads within "
        f"{promotion.COVERAGE_TOLERANCE:.0%} of nominal"
    )
    console.print("")

    if report.check5_passes:
        console.print(
            "[green]check 5 PASSES[/green]: at least one head beats the baseline out of sample"
        )
    else:
        console.print(
            "[red]check 5 FAILS[/red]: no head beats the unconditional baseline on validate.\n"
            "ADR 113's kill criterion applies -- the two-indicator hypothesis is retired at "
            "the model layer, and Phase 6 closes with that recorded."
        )
    if report.coverage_passes:
        console.print("[green]coverage PASSES[/green]: every tau within tolerance")
    else:
        console.print(
            "[yellow]coverage FAILS[/yellow]: at least one tau is outside tolerance (gate check 3)"
        )

    raise typer.Exit(code=0 if report.check5_passes else 1)


app.add_typer(model_app, name="model")


app.add_typer(stats_app, name="stats")


positions_app = typer.Typer(help="Personal trade log (ADR 073)")
app.add_typer(positions_app, name="positions")


@positions_app.command("open")
def positions_open(
    ticker: str = typer.Option(...),
    side: str = typer.Option(..., help="long or short"),
    entry_date: str = typer.Option(..., help="YYYY-MM-DD"),
    entry_price: float = typer.Option(...),
    quantity: Optional[float] = typer.Option(None),
) -> None:
    """Declare a new open position."""
    from capitalscan.jobs import db_io
    from capitalscan.jobs import positions as positions_job

    row = positions_job.open_position(
        db_io.get_engine(),
        ticker.upper(),
        side,
        date.fromisoformat(entry_date),
        entry_price,
        quantity,
    )
    console.print(f"opened position {row['id']}: {ticker.upper()} {side} @ {entry_price}")


@positions_app.command("close")
def positions_close(
    id: int = typer.Option(...),
    exit_date: str = typer.Option(..., help="YYYY-MM-DD"),
    exit_price: float = typer.Option(...),
    reason: str = typer.Option(...),
) -> None:
    """Close an open position and record the realized return."""
    from capitalscan.jobs import db_io
    from capitalscan.jobs import positions as positions_job

    row = positions_job.close_position(
        db_io.get_engine(), id, date.fromisoformat(exit_date), exit_price, reason
    )
    console.print(f"closed position {id}: realized_ret={row['realized_ret']}")


@positions_app.command("list")
def positions_list(
    status: Optional[str] = typer.Option(None, help="Filter: open or closed"),
) -> None:
    """List positions."""
    from capitalscan.jobs import db_io
    from capitalscan.jobs import positions as positions_job

    result = positions_job.list_positions(db_io.get_engine(), status=status)
    if result.empty:
        console.print("[yellow]no positions[/yellow]")
        raise typer.Exit(code=0)
    console.print(result.to_string(index=False))


# The closing bell in New York. Before it, the current day's session is not
# a finished session and nightly must not treat it as one (ADR 203).
_SESSION_CLOSE_ET = dtime(16, 0)


def _nightly_end(engine, now_et: datetime) -> date:
    """The last *closed* session: today after 16:00 ET, else the trading day before.

    **`date.today()` was right only because nightly ran after the close.**
    The 05:30 PT `premarket` slot (ADR 203) runs before the open, and with
    `end = today` it would ask Yahoo for a session that has not traded,
    report every ticker as missing today's bar, and sweep *today's*
    provisional poller rows from serving -- which, on a run that overran
    06:45, deletes the morning's live signals.

    Before the close the answer is the previous trading day from the
    calendar, so Monday 05:30 means Friday. An unreadable or empty calendar
    falls back to yesterday: a weekend `end` makes nightly skip the price
    fetchers, which costs one retry and breaks nothing.
    """
    today = now_et.date()
    if now_et.time() >= _SESSION_CLOSE_ET:
        return today
    try:
        from sqlalchemy import text

        with engine.connect() as conn:
            prev = conn.execute(
                text("SELECT max(d) FROM trading_days WHERE d < :d"), {"d": today}
            ).scalar_one_or_none()
    except Exception:  # noqa: BLE001 - fails toward a harmless weekend end
        prev = None
    return prev if prev is not None else today - timedelta(days=1)


@app.command()
def nightly(
    slot: Annotated[
        str,
        typer.Option(
            "--slot",
            help="scheduled_runs job this run records under: nightly or premarket (ADR 203)",
        ),
    ] = "nightly",
) -> None:
    """Orchestrates the nightly chain (DESIGN §4.12): bars, actions, market,
    shares, earnings-forward, indicators, breadth, events, path capture.

    `--slot premarket` is the same chain at 05:30 PT (ADR 203). It records
    under its own `scheduled_runs` job so the 13:15 slot keeps its own row
    and resume period, and `_nightly_end` points it at the last closed
    session. Any other slot fails at `scheduled_runs.record`, before any
    work, because `SCHEDULE` has no entry for it.
    """
    from capitalscan.jobs import breadth as br
    from capitalscan.jobs import compute, db_io, ingest, scheduled_runs
    from capitalscan.research.path_backfill import run_path_capture

    engine = db_io.get_engine()
    # Recorded before config resolution, not after: `scheduled_runs.record`
    # takes no config and does one cheap upsert (ADR 080), and it is what
    # `cscan status` reads to tell "Task Scheduler never fired" apart from
    # "nightly fired and died." If config resolution ran first and raised,
    # this run would never appear in `scheduled_runs` at all, and a config
    # failure would look identical to the scheduler never firing — two
    # different problems needing different fixes, made indistinguishable.
    # Config is still resolved before every `ingest.run_*`/`compute.run_*`
    # call below, so a bad config still aborts before any partial pipeline
    # runs — the property the original fix was for is unchanged.
    scheduled_runs.record(engine, slot)
    config = _resolve_config_or_exit()

    # **Refresh the ticker seed first, so tonight's fetchers see tonight's
    # index** (2026-09-01). Until then `run_tickers_refresh` was reachable
    # only through `cscan tickers --refresh`, run by hand, and `runs` showed
    # it last executing 2026-08-25 and before that 2026-08-01. A new
    # constituent entered the system when someone remembered a command.
    #
    # **Before `_resolve_tickers`, deliberately.** A ticker added after that
    # call would wait a full day for its first bar, and the point of putting
    # this in the chain is that a name is ingested the night it appears.
    #
    # **This does not change the trade universe on its own**, which is what
    # makes it safe to schedule against ADR 060. `tickers` is a reference
    # table; membership is decided by `run_universe`, which this does not
    # call. A new row gets bars and indicators and becomes *eligible* to be
    # evaluated at the next universe pass, rather than silently entering the
    # traded set overnight.
    #
    # **Failures are reported, not fatal.** Wikipedia is a scrape and the
    # rest of the chain does not depend on it: a night that cannot reach it
    # ingests the universe it already knows, which is exactly what every
    # night before 2026-09-01 did.
    try:
        tick_report = ingest.run_tickers_refresh(engine=engine)
        console.print(f"nightly: ticker seed refreshed, {tick_report.rows_written} row(s)")
    except Exception as exc:  # noqa: BLE001 - reported; the chain does not depend on it
        console.print(f"[yellow]warn[/yellow] ticker refresh skipped: {exc}")

    tickers = _resolve_tickers(None)
    from capitalscan.jobs.poll import _now_et

    end = _nightly_end(engine, _now_et())
    start = end - timedelta(days=5)

    # **A reduced pass on a non-trading day, never a blanket skip.**
    #
    # The poller's guard (`wait_and_poll.sh`) exits entirely on a closed
    # market, and that reasoning does **not** transfer. The poller's is a
    # correctness guard: polling a closed market writes signals off the
    # previous session's stale quotes into the store the site serves, and
    # adds a `poller_sessions` row that pollutes ADR 084's `coverage_pct`.
    # Nightly has no equivalent failure -- every step is idempotent, and a
    # weekend run recomputes an unchanged window and fetches bars that do
    # not exist.
    #
    # So the cost here is waste, not wrongness, and the fix must not buy it
    # by breaking something that works. **Nightly is the catch-up path.**
    # Its 7-day lookback is what repairs a Friday failure on Saturday, and
    # a blanket skip would leave that broken until Monday -- trading a
    # certain 10 minutes for an occasional lost day.
    #
    # Only the three price fetchers are skipped, because only they provably
    # have nothing to fetch: no session means no bar and no index close.
    # Everything after them still runs -- `actions` and `earnings` because
    # corporate actions and calendar revisions land on non-trading days,
    # the recompute and the sync because they are the repair path.
    trading_day = _is_trading_day(engine, end)
    if not trading_day:
        console.print(
            f"nightly: {end.isoformat()} is not a trading day; skipping the price "
            "fetchers (bars, market). Calendar fetchers, recompute and sync still run "
            "-- this is the catch-up path."
        )

    # Tickers whose stored daily history a fetch below rewrites for a split.
    # Rebuilt after this window's own `events` (see `_rebuild_history`).
    history_rewritten: set[str] = set()
    if trading_day:
        history_rewritten.update(
            ingest.run_bars_daily(tickers, start, end, engine=engine).history_rewritten
        )
        # BUILD.md §9.0: `run_bars_hourly`'s only other caller is the `bars`
        # CLI command, so without this the hourly table goes stale and
        # `core.returns.entry_price_for` returns NaN instead of raising,
        # silently dropping two of four entry kinds in the backtest. Same
        # 5-day `start` as the daily pull above, which is well inside Yahoo's
        # per-request window and yields one 60-day fetch window per ticker
        # rather than the 13 a full 730-day backfill walks (~21 min for ~630
        # tickers at RATE_LIMIT_PER_SEC = 0.5, vs. hours for a full backfill).
        ingest.run_bars_hourly(tickers, start, end, engine=engine)
        # **Then Yahoo's 5-minute bars (ADR 218).** Yahoo keeps 60 days of
        # them, so a session not captured inside that window is gone. The
        # step captures the session *before* `end`: Yahoo's 5-minute volume
        # stays provisional for hours after the close (2026-12-16), so the
        # 13:15 chain fetches the previous session and the other two chains
        # find it held and skip. Nothing downstream reads the table: a
        # failure is reported and the chain goes on, and the next run
        # resumes from each ticker's latest bar.
        try:
            from capitalscan.jobs import bars_5m as bars_5m_mod

            bars_5m_mod.run_bars_5m(engine, tickers, end, _now_et().date(), echo=console.print)
        except Exception as exc:  # noqa: BLE001 - reported; nothing downstream reads bars_5m
            console.print(f"[yellow]warn[/yellow] 5-minute capture skipped: {exc}")
        ingest.run_market(lookback_days=5, engine=engine)
    ingest.run_actions(tickers, engine=engine)
    # **Then re-adjust stored hourly bars for any split `actions` has
    # recorded since they were fetched** (2026-11-28). The fetch adjusts
    # against the splits it knows, so SOXX's hourly history stayed 3.000x
    # its daily bars after its 3-for-1, and 14 more tickers the same way.
    # After `actions`, before `backtest`, which prices two entry kinds off
    # hourly bars. A no-op on bars already adjusted. A failure is reported
    # and the chain goes on: the bars it would fix are already wrong.
    try:
        ingest.run_hourly_split_repair(engine)
    except Exception as exc:  # noqa: BLE001 - reported; the chain continues
        console.print(f"[yellow]warn[/yellow] hourly split repair skipped: {exc}")
    ingest.run_shares(tickers, engine=engine)
    ingest.run_earnings(tickers, historical=False, forward_days=90, engine=engine)
    # **A second pass for the session bars Yahoo had not published yet**
    # (ADR 202). The 13:15 PT fetch lands minutes after the close, and 5 to
    # 16 tickers a session came back without that day's bar. Nothing
    # refetched them until the next nightly, after the next session's
    # poller had already compared live prices against t-2 bands. ~14
    # minutes of `actions`/`shares`/`earnings` sit between the two passes,
    # which is the delay this buys. Last before `indicators`, because an
    # indicator row is only written for a bar that exists.
    if trading_day:
        missing = ingest.tickers_missing_session(engine, tickers, end)
        if missing:
            console.print(
                f"nightly: {len(missing)} ticker(s) lack the {end.isoformat()} bar; "
                f"refetching: {' '.join(missing)}"
            )
            history_rewritten.update(
                ingest.run_bars_daily(missing, start, end, engine=engine).history_rewritten
            )
            still = ingest.tickers_missing_session(engine, missing, end)
            if still:
                console.print(
                    f"[yellow]warn[/yellow] {len(still)} ticker(s) still lack the "
                    f"{end.isoformat()} bar; the next nightly or premarket run retries them: "
                    f"{' '.join(still)}"
                )
    # **Hold back a ticker whose split is not on one scale yet** (2026-12-08).
    # SITM's ex-date re-fetch came back with 1 row of 1,770 and was logged
    # done, so this chain rebuilt SITM on unadjusted history: a fake 69%
    # fall, bands at 271/416/561 against a 130 close, a 12-07
    # `bb_lower_touch` scored into the forward log, and a tripled market cap
    # that put it in the trade universe. A held ticker gets no indicator row,
    # so the poller skips it as a stale band (ADR 202), and no events,
    # backtest, path, labels or rebuild, so nothing resolves against it
    # either. The next run retries the re-fetch. A failed check is reported
    # and holds nothing back, which is the behaviour before this existed.
    quarantined: dict[str, str] = {}
    try:
        quarantined = ingest.run_split_quarantine_report(engine, tickers, end)
    except Exception as exc:  # noqa: BLE001 - reported; the chain runs as it did before
        console.print(f"[yellow]warn[/yellow] split quarantine check skipped: {exc}")
    history_rewritten -= set(quarantined)
    held = sorted(quarantined)
    derived = [t for t in tickers if t not in quarantined]
    # **Report active tickers whose daily bars stopped** (2026-11-18). Ten
    # acquired or delisted names stayed `is_active` for up to three months
    # in 2026 and every nightly kept fetching them (BACKLOG "Ten tickers
    # stopped trading and stayed active"). After both bar passes, so a late
    # vendor bar ADR 202 just refetched does not count against a ticker.
    #
    # **A report, never an action.** It writes its own `runs` row and
    # nothing else; retirement stays manual, because a long halt looks the
    # same. A failure is reported and the chain goes on.
    try:
        from capitalscan.jobs.stale_tickers import run_stale_ticker_report

        run_stale_ticker_report(engine, end, echo=console.print)
    except Exception as exc:  # noqa: BLE001 - informational; the chain does not depend on it
        console.print(f"[yellow]warn[/yellow] stale-ticker report skipped: {exc}")
    # **Report active tickers Yahoo lists as something else** (2026-12-15).
    # CSRA and NFX had been reused by ETFs for months and SBNY traded OTC;
    # their bars never stopped, so the stale report above could not see it
    # (BACKLOG "A reused symbol stays active"). About 15 batch quote
    # requests. Same contract: a report, never an action, never fatal.
    try:
        from capitalscan.jobs.listing_check import run_listing_check

        run_listing_check(engine, echo=console.print)
    except Exception as exc:  # noqa: BLE001 - informational; the chain does not depend on it
        console.print(f"[yellow]warn[/yellow] listing check skipped: {exc}")
    compute.run_indicators(
        derived, start, end, params=config.indicators, max_workers=1, engine=engine
    )
    # **Breadth, after `indicators` because it reads them** (2026-09-24).
    # ADR 176 stores the fraction of the universe whose 20-day average sits
    # at or above its 200-day, and until today nothing ran it on a schedule:
    # `cscan breadth` had exactly one caller, its own CLI command. The
    # column went **22 days stale** (newest 2026-09-01 against a 2026-09-23
    # market day, 17 NULL sessions since January) and nothing noticed,
    # because ADR 176's gate reaches no surface yet.
    #
    # Six seconds for the whole 5,333-session history, measured on `wivie`,
    # against a ~55 minute nightly. There is no incremental path and no
    # watermark to get wrong: it is one pass and re-running is idempotent.
    # Cheap enough that scheduling it is the right answer even while the
    # gate is backend-only -- a derived column that silently stops updating
    # is a diagnosis nobody should have to repeat.
    br.run_breadth(engine=engine)
    compute.run_events(derived, start, end, config=config, engine=engine)
    # **A rewritten history gets its whole derived history rebuilt**
    # (2026-12-02). The window above covers five days, and a split re-fetch
    # or back-adjustment changes every bar back to the first. Reported, not
    # fatal: tonight's window is already written, and the next nightly does
    # not see the rewrite again, so a failure here names the tickers for a
    # hand `cscan add-ticker`.
    if history_rewritten:
        rebuild = sorted(history_rewritten)
        console.print(f"nightly: rebuilding history rewritten by a split: {', '.join(rebuild)}")
        try:
            from capitalscan.jobs.config import config_hash as _rebuild_hash

            _rebuild_history(
                engine,
                rebuild,
                config,
                _rebuild_hash(config),
                end - timedelta(days=ADD_TICKER_LOOKBACK_DAYS),
                end,
            )
        except (Exception, typer.Exit) as exc:  # noqa: BLE001 - reported; named for a hand rerun
            console.print(
                f"[yellow]warn[/yellow] history rebuild failed for {', '.join(rebuild)}: {exc}. "
                f"Rerun `cscan add-ticker {','.join(rebuild)}` by hand"
            )
    # ADR 150. The authoritative pass has now run, so any row still carrying
    # a `poll_` run_id for this session is one the nightly did not reproduce
    # under the same key -- and ADR 140 already says that row was never the
    # authority.
    #
    # It yields only when the keys match. `events` conflicts on
    # `(config_hash, ticker, signal_date, signal_type, entry_kind)`, and the
    # two writers routinely pick a different *primary* type from the same
    # fired set: AEE fires `bb_lower_touch` and `stoch_oversold`, the
    # backtest writes one row carrying both in `signal_types_all`, and the
    # poller writes a second under `stoch_oversold`. Nothing overwrites, and
    # the survivor keeps an observed `entry_price` with no exit and no
    # cluster tagging -- which the harness then judges as engine output.
    #
    # Nothing is lost: the observation lives in `signal_reports.state_json`
    # and the session CSV, neither of which this touches.
    from capitalscan.jobs.config import config_hash as _config_hash

    nightly_chash = _config_hash(config)
    swept = _sweep_provisional_poll_rows(engine, nightly_chash, end)
    if swept:
        console.print(f"nightly: swept {swept} unreconciled poller row(s) (ADR 150)")

    # **Resolve `next_open` exits daily, on a small scope — not the weekly
    # full backtest.** Only `cscan backtest` writes or resolves `next_open`
    # rows; `run_events` above only ever writes `touch`. Without this, a
    # `next_open` position stays showing "open" on the ticker page until the
    # next `weekly` firing, up to 7 days after its real exit already
    # happened (user report, 2026-09-15: VOD's `next_open` row frozen since
    # the 2026-09-13 weekly run).
    #
    # Scoped to tickers with an unresolved `next_open` position right now —
    # normally a handful, never the ~1,470-ticker universe. `tickers` is not
    # None here, so `run_backtest`'s own `full_universe` guard is False
    # (`backtest`'s docstring): this can never overwrite the universe-wide
    # `cofire_count`, and per ADR 059 a partial run never counts as the
    # full-universe validation `--sweep` requires. The harness still runs,
    # scoped to only the rows this run wrote, so cost stays proportional to
    # the ticker count, not the universe (`backtest`'s own docstring on the
    # harness being "cheap relative to the backtest itself").
    #
    # Reported, not fatal, same as `predict` and `sync` above: everything
    # else tonight is already committed, and a next-open resolution failure
    # should not mark a good ingest bad. The next nightly, or `weekly`,
    # retries it.
    open_next_open = [
        t
        for t in _tickers_with_open_next_open(
            engine, nightly_chash, config.exits.max_hold_days, end
        )
        if t not in quarantined
    ]
    if open_next_open:
        try:
            backtest(
                tickers=",".join(open_next_open),
                workers=1,
                sweep=False,
                config_name=None,
                phase="all",
                chunk_size=25,
                cosmetic=False,
                quiet=True,
            )
            console.print(f"nightly: resolved next_open exits for {len(open_next_open)} ticker(s)")
        except typer.Exit as exc:
            console.print(f"[yellow]warn[/yellow] next_open backtest exited: {exc}")
        except Exception as exc:  # noqa: BLE001 - reported; research is unaffected
            console.print(f"[yellow]warn[/yellow] next_open backtest failed: {exc}")
    else:
        console.print("nightly: no open next_open positions to resolve")

    # Task 10.6: must run after run_events — a signal fired tonight needs
    # its events row to exist before it can be selected as an
    # incomplete-window event to capture path rows for.
    #
    # Wrapped in `run_job` as of 2026-08-06: `path` now carries `run_id`
    # (ADR 034, migration a1f4c7d2e903) and `run_job` is what mints one.
    # The nightly capture previously wrote path rows outside any `runs`
    # row at all, so nightly-written rows were the one class of path row
    # with no recoverable origin even in principle.
    with ingest.run_job(engine, "path_capture", {"trigger": "nightly"}) as path_job:
        path_report = run_path_capture(
            engine, config, path_job.run_id, quiet=True, held_tickers=held
        )
        path_job.rows_written = path_report.rows_written
    # ADR 093's peak family, refreshed after path capture because it reads
    # what that step just wrote. Must run on a schedule, not only as a
    # one-off backfill: `peak_ret_*d` is NULL until an event's forward
    # window closes, so a column populated once and never again would be
    # permanently NULL for every event signalled after that run. That is
    # exactly how `events.giveback` ended up NULL on all 5.57M rows —
    # migration 699cb410d219 added the column and no writer ever ran.
    from capitalscan.jobs.config import config_hash as _compute_config_hash
    from capitalscan.research.peak_labels import FAMILIES, backfill_extremum_labels

    chash = _compute_config_hash(config)
    with ingest.run_job(engine, "peak_labels", {"trigger": "nightly", "config_hash": chash}) as pk:
        # Both families. See the note in the `path peak-labels` command: a
        # peak-only refresh freezes ADR 175's trough columns and quietly
        # removes every new event from the training frame.
        pk.rows_written = sum(
            backfill_extremum_labels(
                engine, chash, config.stats.fwd_ret_horizons, family, held_tickers=held
            )
            for family in FAMILIES
        )
        # **`fwd_ret_*d` too, or `outcomes` waits for Saturday** (2026-09-30).
        # Only the backtest wrote it, and this chain's backtest covers a
        # handful of tickers, so the forward log resolved once a week.
        # NULL-only: a value the backtest stored is never touched.
        from capitalscan.research.fwd_labels import backfill_fwd_returns

        filled = backfill_fwd_returns(
            engine, chash, config.stats.fwd_ret_horizons, held_tickers=held
        )
        pk.rows_written += filled
        console.print(f"nightly: filled fwd_ret on {filled} event(s)")
    from capitalscan.jobs import sync as sync_job

    # **Pull the poller's durable rows back first (ADR 158), and ahead of
    # `predict` specifically (forward-log-adoption design, Components §3).**
    # With the poller writing serving directly, `runs`, `signal_reports`,
    # `poller_sessions` and now `predictions` are born there. Research is
    # where analysis happens -- ADR 084 has Phase 6 reading
    # `poller_sessions.coverage_pct` -- so without this pull it quietly
    # stops accumulating them, and the gap is invisible until someone
    # queries data that was never written.
    #
    # **Ahead of `predict` is load-bearing, not incidental.** `predict` has
    # been insert-only since ADR 195: it never rewrites a prediction that
    # already exists for an event. If the Pi already scored a signal today
    # and `predict` ran first, research would write its own row for that
    # event before the pull ever adopted the Pi's, and the insert-only
    # guard would then keep research's row instead of the one the reader
    # actually saw intraday -- the forward log stops matching what was
    # shown. Pulling first means an adopted row is already present when
    # `predict` reaches that event, so it is skipped and the number a
    # reader saw is the number research keeps.
    #
    # **The pull DOES depend on an earlier nightly step: `run_events`.**
    # `_pull_predictions` resolves the adopted rows' `event_id` against
    # research's `events` table on the debounce slot, `(config_hash,
    # ticker, signal_date, side, entry_kind)` (`_apply_slot_remap`). The
    # label is deliberately NOT in that key: the Pi's live label and the
    # end-of-day label disagree for the same slot (0 of 338 matched on
    # 2026-09-20). It resolves against rows `run_events` above writes
    # earlier this same night. The pull is
    # positioned after it for that reason, not by accident: hoisting this
    # block above `run_events` would have every adopted row resolve
    # against last night's events and silently null `event_id` on all of
    # them. Ahead of `predict` is the constraint that moved it here; behind
    # `run_events` is the constraint that keeps it here.
    #
    # It still runs before the sweep and the outbound sync below, so a
    # night's records reach research whatever those two do afterwards. A
    # failure is reported and does not fail the chain: research already
    # holds everything the rest of nightly computed.
    try:
        pulled = sync_job.pull_live_records()
        if any(pulled.values()):
            console.print(
                "nightly: pulled back " + ", ".join(f"{n} {c:,}" for n, c in pulled.items() if c)
            )
    except Exception as exc:  # noqa: BLE001 - reported; research is unaffected
        console.print(f"[yellow]warn[/yellow] live-record pull skipped: {exc}")

    # **Then one more try at every recent adopted row still unlinked**, for
    # the same "ahead of `predict`" reason: a slot whose event a later run
    # wrote (a bar revised after the 13:15 fetch) goes to the Pi's row, not
    # to a fresh research score. 489 rows were lost that way before this.
    try:
        from capitalscan.core.config import ServingParams

        lookback = ServingParams().relink_lookback_days
        relinked = sync_job.relink_adopted_predictions(
            engine, since=date.today() - timedelta(days=lookback)
        )
        if relinked["relinked"] or relinked["examined"]:
            console.print(
                "nightly: relinked adopted predictions "
                + ", ".join(f"{k} {v:,}" for k, v in relinked.items())
            )
    except Exception as exc:  # noqa: BLE001 - reported; research is unaffected
        console.print(f"[yellow]warn[/yellow] adopted-prediction relink skipped: {exc}")

    # **Inference, after the labels it trains on and before the sync that
    # ships it.** That ordering is the whole point: `peak_labels` above
    # just closed another day of forward windows, so a fit here sees them,
    # and `sync` below carries the predictions to serving the same night.
    # Run it after the sync and the site shows yesterday's model for a day.
    #
    # **Skipped visibly, never fatally, when the `neural` extra is absent.**
    # It is a 2GB torch wheel and the Debian boxes do not carry it. A
    # missing optional dependency must read like the `skip <target>` line
    # `cscan db migrate` prints, not like a failed ingest — everything
    # above is already committed to the research store and a chain that
    # dies here would mark a good night bad.
    #
    # **This reverses a documented decision.** CLAUDE.md said `predict` is
    # deliberately not in `nightly`, on the grounds that it refits three
    # seeds every run and costs ~11 minutes. The user's call, 2026-09-08:
    # stale predictions on the home page are worse than a longer nightly.
    # The cost is real and lands on whichever box holds research — ~11 min
    # on the workstation, ~37 min projected on `wivie` at its measured
    # 3.41x, which is the number to check before the cutover.
    # **Scores from the saved model. It does not refit** -- that is
    # `weekly`'s job (ADR 184).
    #
    # `cscan predict` does two things, and running both nightly was wrong:
    # a refit is 24 model fits and ~11 minutes, and it *replaces the model*.
    # Retraining every night means the numbers a reader compares across two
    # days came from two different models, and it spends eleven minutes to
    # learn one more day of labels on ~91,000 training rows.
    #
    # Scoring is milliseconds and is what nightly actually needs: today's
    # events, priced by the current model.
    #
    # A `StaleArtifact` here is reported and skipped rather than fatal.
    # Everything above is already committed to research, and the weekly
    # refit is what fixes a stale artifact -- failing the night would not.
    try:
        from capitalscan.jobs import artifact as artifact_mod
        from capitalscan.jobs.predict import run_predict
        from capitalscan.research import features as feat

        with ingest.run_job(engine, "predict", {"trigger": "nightly"}) as pj:
            # **Every event, not just the trade universe** (ADR 183).
            # 1,040 of ~1,419 tickers only ever fire outside it, so
            # scoring `trade` alone leaves three quarters of the ticker
            # pages blank. The out-of-universe rows are written with
            # `cosmetic = true` and carry their own caveat.
            pred_report = run_predict(engine, chash, from_artifact=True, universe=feat.ANY_UNIVERSE)
            pj.rows_written = pred_report.rows_written
        console.print(
            f"predict: rows_written={pred_report.rows_written:,} "
            f"rows_kept={pred_report.rows_kept:,}"
        )
    except artifact_mod.StaleArtifact as exc:
        console.print(f"[yellow]skip predict[/yellow]: {exc}")
        console.print("The weekly refit writes a fresh artifact.")
    except ModuleNotFoundError as exc:
        console.print(f"skip predict: {exc}. Install the `neural` extra to enable it.")

    # **Resolve the forward log (DESIGN 7.8), added 2026-09-19.** It ran by
    # hand only, so `wivie`'s log sat at 5,986 rows from 2026-09-08 while
    # predictions and labels kept arriving. After `predict`, and before
    # `sync`, which ships `outcomes` for ADR 182's reliability table.
    #
    # Worth recording only since ADR 195: a prediction is no longer
    # rewritten after its outcome exists. Idempotent and set-based, so a
    # failure is reported and tomorrow's run picks up what tonight missed.
    try:
        from capitalscan.jobs import outcomes as outcomes_job

        oc_report = outcomes_job.run_outcomes(engine)
        console.print(f"outcomes: {oc_report.summary()}")
    except Exception as exc:  # noqa: BLE001 - reported; the resolver is idempotent
        console.print(f"[yellow]warn[/yellow] outcomes skipped: {exc}")

    # ADR 053's last link: "a nightly export builds the subset locally and
    # upserts to cloud". Skipped visibly rather than silently when the
    # serving store is not configured, matching `cscan db migrate`'s
    # `skip <target>: <VAR> not set` — a chain that quietly stops one step
    # short is how a deployed site goes stale without anyone noticing.
    #
    # Failures here do not fail the chain. Everything above has already
    # been written to the research store, which is the source of truth; a
    # network problem reaching the cloud copy should not mark a good
    # ingest as failed. It is reported and the next run retries.
    sync_ok = False
    try:
        # **Incremental here, full in `cscan sync`.** Nightly adds one
        # session; a full pass shipped 7,469,519 rows in 114.2 minutes on
        # 2026-08-26 to deliver ~3,875 of them, which was two thirds of the
        # whole job. The bound comes from the serving store's own watermark,
        # so a Pi that missed a night is caught up rather than left with a
        # hole, and an empty target still falls back to a full pass.
        #
        # Run `cscan sync` by hand after a rebuild, a reflash or a config
        # change -- that is what the unbounded form is for.
        sync_report = sync_job.run_sync(incremental=True)
        sync_ok = True
        console.print(f"nightly: synced {sync_report.total:,} rows to serving")
        if sync_report.pruned:
            console.print(
                "nightly: pruned from serving "
                + ", ".join(f"{name} {n:,}" for name, n in sync_report.pruned.items())
            )
    except RuntimeError as exc:
        console.print(f"[yellow]skip[/yellow] sync: {exc}")
    except Exception as exc:  # noqa: BLE001 - reported, chain still succeeded
        console.print(f"[yellow]warn[/yellow] sync failed, research store is unaffected: {exc}")

    # **The sweep has a second target (ADR 153).** `_sweep_provisional_poll_rows`
    # above deleted this session's poller rows from research. The live sync
    # has already pushed those same rows to serving, and `run_sync` never
    # deletes -- so without this the serving store keeps every row the sweep
    # rejected, accumulating a few a day, forever, and diverging from the
    # source of truth in exactly the rows research judged unreliable.
    #
    # **The sync must have moved every prediction off the rows deleted
    # here.** An adopted prediction keeps the Pi's live label, so the sync
    # resolves it through the research event it links to, not through its
    # own label (`sync._PREDICTIONS_OUTBOUND_REMAP`). Resolved on its own
    # label it landed on the poller event this sweep deletes, and the
    # end-of-day event rendered with no probability (whole-branch review,
    # 2026-09-20). `test_adoption_composition.py` crosses pull, predict,
    # sync and this sweep to pin it.
    #
    # **After the sync, and only if it succeeded (2026-08-26).** This ran
    # *before* `run_sync` until then, on the reasoning that "the
    # authoritative rows land after the provisional ones are gone, never the
    # reverse". That is correct about the steady state and wrong about the
    # failure: on 2026-08-26 the sweep removed the Pi's poller rows for the
    # session, the sync died 53.8 minutes in, and serving held **zero**
    # events for that day against research's 670. Not stale -- empty. The
    # site showed nothing.
    #
    # Reversed, the worst case is superseded provisional rows surviving one
    # night. They are stale rather than absent, ADR 140 is explicit that
    # they were never authoritative, and the next successful sync clears
    # them. Absent rows have no such recovery: nothing re-creates them
    # until someone runs a full sync by hand.
    #
    # The `sync_ok` guard matters as much as the order. Sweeping after a
    # *failed* sync is the original bug with extra steps.
    #
    # The trigger was physical rather than logical -- the Pi is on WiFi with
    # `brcmf_cfg80211_set_power_mgmt: power save enabled` and was being
    # handled at the time -- so this recurs by nature and cannot be argued
    # away. `test_nightly_sweep_ordering.py` pins the order and the guard.
    if sync_ok:
        try:
            swept_serving = _sweep_provisional_poll_rows(
                sync_job.serving_engine(), _config_hash(config), end
            )
            console.print(f"nightly: swept {swept_serving} provisional row(s) from serving")
        except Exception as exc:  # noqa: BLE001 - serving is derived; research is unaffected
            console.print(f"[yellow]warn[/yellow] serving sweep skipped: {exc}")
    else:
        console.print(
            "[yellow]skip[/yellow] serving sweep: the sync did not succeed, so the "
            "provisional rows are left in place rather than deleted with nothing "
            "to replace them"
        )

    # Closes the slot `record` opened above. Without it the row stays
    # `'started'` forever and `cscan system-status` cannot tell a chain that
    # finished from one that died halfway (ADR 080 lists `status` and
    # `run_id` as part of this table's contract; both went unwritten until
    # 2026-08-09). `run_id` is the path-capture job's, so a reader landing
    # here can follow it into `runs`.
    #
    # **Last, after the sync and the sweep (2026-11-03).** It sat above the
    # sync until then. On 2026-10-18 the post-weekly sync ran into the
    # unit's `RuntimeMaxSec=4h` and was killed; the slot already read `ok`,
    # so the restart 15 minutes later asked `resume-check`, was told the
    # period was done, and skipped. Serving stayed a day behind until the
    # next afternoon's run. A sync that *raises* is still caught above and
    # the chain still closes `ok`; only a kill now leaves `'started'`, which
    # is what lets the restart pick the work back up.
    scheduled_runs.complete(engine, slot, "ok", run_id=path_job.run_id)

    console.print("nightly: chain complete")


@app.command()
def weekly(
    workers: int = typer.Option(8, help="ProcessPoolExecutor workers for the backtest refresh"),
    chunk_size: int = typer.Option(
        25,
        "--chunk-size",
        help="Tickers per checkpoint unit — same shape as `cscan backtest --phase compute`",
    ),
    cosmetic: bool = typer.Option(
        True,
        "--cosmetic/--no-cosmetic",
        help="Price signals in neither universe so the ticker page can show a "
        "number (display only; they stay out of every statistic)",
    ),
) -> None:
    """Orchestrates the weekly chain (DESIGN §4.12): the backtest label
    refresh. `cell_stats` is Phase 4 scope and `sync` is Phase 5 scope; both
    stay unimplemented.

    Why the backtest belongs on a schedule rather than being run by hand.
    Event labels (`mfe`, `mae`, `touched_*pct`, `capture_ratio`,
    `fwd_ret_*d`) are written only by `run_backtest` through
    `research/enrich.py`. (`nightly` also fills `fwd_ret_*d`,
    NULL-only, since ADR 205.) `nightly` runs `run_events` and `run_path_capture`,
    so new events get rows and `path` keeps growing, but an event whose
    forward window was still open when the backtest last ran keeps the labels
    frozen at that moment — permanently, with nothing in the system to
    correct it. Measured 2026-08-06: event 2775021 (CAT, signal_date
    2026-07-29) carried `touched_5pct = false` and `mfe = 0.042601` against a
    `path` whose `favorable` had since reached 0.153993.

    Reconciliation's exclusion filters (`research/path_reconcile.py`) hide
    this rather than fix it, and they hide it for exactly 45 days:
    `_drop_recent_events` measures its window from `date.today()`, so a stale
    event ages out of the exclusion while staying stale and
    `cscan path reconcile` starts failing on its own with no code change
    behind it. ADR 094 and DESIGN §9.4's schedule table (Sun 02:00, weekly
    backtest) both call for this refresh; only the wiring was missing.

    The Phase 3 validation harness is deliberately not run here. It is
    single-threaded and takes ~2h28m regardless of worker count (CLAUDE.md),
    it re-validates a detection/entry engine this refresh does not change,
    and a weekly job that runs for two and a half hours will be turned off.
    Run `cscan backtest` by hand when the engine itself changes; that path
    still runs the harness.

    **Chunked compute + finalize, not one monolithic call** (2026-09-13).
    This used to dispatch the whole universe through a single `run_backtest`
    call, which OOM-killed on `wivie` (7.47GB RSS on a 7.6GB box, after
    9h11m): `run_backtest` holds every ticker's frame in memory until one
    final write, so peak memory scales with the universe, not with any
    setting. `_run_backtest_compute_chunked` is the same checkpointed path
    `cscan backtest --phase compute` already used — peak memory is bounded
    by `--chunk-size` tickers at a time, each chunk lands as its own
    `backtest_compute` `runs` row, and a crash mid-run only redoes chunks
    that never reached `status='ok'` rather than the whole universe.

    One consequence: unlike the old single-call path, a weekly run no
    longer satisfies ADR 059's `--sweep` gate on its own
    (`_prior_clean_default_run_exists` reads `job='backtest'`, and this path
    writes `backtest_compute`/`backtest_finalize` instead) — exactly like
    running `--phase compute` then `--phase finalize` by hand already
    didn't. `--sweep` still needs a deliberate, harness-validated
    `cscan backtest` first; nothing about that requirement changed.
    """
    from capitalscan.jobs import db_io, ingest, scheduled_runs
    from capitalscan.jobs.config import config_hash as compute_config_hash
    from capitalscan.research.backtest import finalize_cofire

    engine = db_io.get_engine()
    # Same ordering rationale as `nightly`: record the slot before config
    # resolution so a config failure is distinguishable from the scheduler
    # never firing.
    scheduled_runs.record(engine, "weekly")
    config = _resolve_config_or_exit()
    chash = compute_config_hash(config)
    resolved = _resolve_tickers(None)

    # ADR 178, on by default here and nowhere else. Weekly already runs the
    # whole-universe backtest, so pricing the out-of-universe signals costs
    # one pass rather than a separate job -- and the ticker page stops
    # saying "outside universe" for a name that merely missed one criterion.
    #
    # Safe only because `path_backfill` is scoped to `(in_trade OR
    # in_watch)` as of 30915c5. Without that, every weekly hands nightly
    # 3.6M extra events to path and `path_capture` goes from 97s to hours.
    n_run, n_done, rows_written, failed_tickers = _run_backtest_compute_chunked(
        engine,
        resolved,
        config,
        chash,
        workers=workers,
        cosmetic=cosmetic,
        chunk_size=chunk_size,
        # Scheduled, no TTY: JSON-lines progress (ADR 052), same as
        # nightly's hardcoded `quiet=True` on `run_path_capture`.
        quiet=True,
        # This week's compute only -- see `_chunk_already_done`'s docstring
        # for why an unbounded check silently reused the 2026-09-10 manual
        # backtest's chunks and would have finalized/refit on stale labels.
        since=scheduled_runs.weekly_period_start_utc(),
    )
    console.print(
        f"weekly: compute phase config_hash={chash} {n_run} chunk(s) run, "
        f"{n_done} already done, rows_written={rows_written}"
    )

    with ingest.run_job(
        engine, "backtest_finalize", {"config_hash": chash, "phase": "finalize"}
    ) as finalize_report:
        finalize_report.rows_written = finalize_cofire(engine, chash)
    console.print(f"weekly: finalize — cofire_count written on {finalize_report.rows_written} rows")

    if failed_tickers:
        # Partial failure is still a failed slot: the chunks that succeeded
        # wrote what they had, but a reader asking "did the weekly refresh
        # do its job" should not be told yes.
        scheduled_runs.complete(engine, "weekly", "failed", run_id=finalize_report.run_id)
        failed = sorted(failed_tickers)
        sample = ", ".join(failed[:10])
        more = "" if len(failed) <= 10 else f", +{len(failed) - 10} more"
        console.print(
            f"[red]{len(failed_tickers)}/{len(resolved)} ticker(s) failed[/red]: {sample}{more}"
        )
        raise typer.Exit(code=1)

    console.print(
        f"weekly: label refresh complete config_hash={chash} "
        f"tickers={len(resolved)}/{len(resolved)} "
        "(cell_stats is Phase 4 scope, sync is Phase 5 scope)"
    )
    # **The refit lives here, and only here** (ADR 184). It runs after the
    # backtest above because that is what closed this week's forward
    # windows and wrote the labels the fit trains on -- refitting first
    # would train on last week's population.
    #
    # This is the step that *changes the model*. Everything else scores
    # with whatever this last produced, so the model a reader sees is
    # stable for a week rather than moving under them nightly.
    #
    # Failure is reported, not fatal: the label refresh above is the
    # weekly's contract, and last week's artifact keeps serving until this
    # succeeds. A week-old model is a known quantity; no model is not.
    try:
        from capitalscan.jobs.predict import run_predict as _refit
        from capitalscan.research import features as _feat

        with ingest.run_job(engine, "predict", {"trigger": "weekly", "refit": True}) as rj:
            # Same coverage as nightly (ADR 183). The refit scores as
            # well as fits, and a weekly that scored only the trade
            # universe would blank every cosmetic ticker until the next
            # nightly put it back -- a page that empties and refills on a
            # weekly cycle reads as a bug.
            refit_report = _refit(engine, chash, universe=_feat.ANY_UNIVERSE)
            rj.rows_written = refit_report.rows_written
        console.print(
            f"refit: {refit_report.rows_written:,} predictions, "
            f"model {refit_report.model_version}, artifact {refit_report.artifact_path}"
        )

        # **Publish it to serving so the Pi can score with it (ADR 185).**
        # The Pi reads through the connection it already holds rather than
        # over ssh from whichever machine ran `weekly` -- which matters
        # because that machine changes at the `wivie` cutover.
        #
        # Skipped visibly when serving is not configured, matching
        # `db migrate`'s `skip <target>` line. Failure is reported and never
        # fatal: the refit above already succeeded and the previous
        # artifact keeps serving.
        try:
            from capitalscan.jobs import artifact as _artifact
            from capitalscan.jobs import sync as _sync

            _serving = _sync.serving_engine()
            # `expected_config_hash` since 2026-09-19, the same guard as
            # `predict --publish`: a local file left by an ablation-arm fit
            # would otherwise ship for a generation it was not fitted on.
            _size = _artifact.publish(_serving, expected_config_hash=chash)
            console.print(f"artifact published to serving: {_size:,} bytes")
        except RuntimeError as exc:
            console.print(f"skip artifact publish: {exc}")
        except Exception as exc:  # noqa: BLE001 - reported, never fatal
            console.print(f"[yellow]artifact publish failed[/yellow]: {exc}")
    except ModuleNotFoundError as exc:
        console.print(f"skip refit: {exc}. Install the `neural` extra to enable it.")
    except Exception as exc:  # noqa: BLE001 - reported, never fatal to the label refresh
        console.print(f"[red]refit failed[/red]: {exc}")
        console.print("Last week's artifact keeps serving until the next weekly.")

    scheduled_runs.complete(engine, "weekly", "ok", run_id=finalize_report.run_id)


@app.command()
def backup() -> None:
    """Copy what no rerun rebuilds to the Pi (ADR 206).

    The forward log, the poller's records, `runs`, `positions`,
    `order_intents` and every hourly bar, to `~/backups/capitalscan` on the
    Pi through a key whose forced command reaches that folder only. Checks
    the sizes that arrived before it prunes. `capitalscan-backup.timer`
    runs it daily at 16:30 PT, after the 13:15 nightly. Read-only on
    research, so it needs no config-hash guard and no lock.
    """
    from capitalscan.jobs import backup as backup_job

    report = backup_job.run_backup()
    console.print(f"backup: {report.notes}")


@app.command()
def monthly() -> None:
    """The quarterly universe evaluation (ADR 014), checked on the 1st.

    **The owner's choice, 2026-11-03** (DECISIONS.md Open items). Until
    then this was a no-op: ADR 080 planned it for retrain and calibrate,
    which moved to `weekly`, and no timer ran the quarterly evaluation ADR
    014 makes automatic. 2026Q3 was evaluated by hand 33 days late
    (OPERATIONS.md).

    Every month it asks whether the live generation holds the latest
    completed quarter. On the 1st of January, April, July and October the
    answer is no, and it evaluates that quarter. The other eight months it
    finds the rows and stops, which is also how a quarter missed one month
    is caught the next. Any row counts: a partial hand run
    (`cscan universe --quarter Q --tickers X`) on a quarter's last day would
    hide the quarter, so run the whole quarter by hand after one.

    **Then `run_events` from the quarter's last day to today.** An event
    takes the latest evaluation on or before its date
    (`core.universe.TickerMembership`), so every event since then was
    stamped with the previous quarter. On the 1st that is one session, and a
    late run re-stamps the whole gap. Only the `touch` rows `run_events`
    writes: the weekly backtest re-stamps the kinds it owns.

    **Refuses while another job runs** (ADR 060): a backtest resolving
    eligibility against a `universe` that changes mid-run is not
    deterministic. The 1st falls on a Saturday, inside the weekly, about one
    month in seven. Exit 1 leaves the slot `failed`, and the unit's
    `Restart=on-failure` tries again an hour later.
    """
    from capitalscan.jobs import compute, db_io, scheduled_runs
    from capitalscan.jobs.config import config_hash

    engine = db_io.get_engine()
    scheduled_runs.record(engine, "monthly")
    config = _resolve_config_or_exit()
    chash = config_hash(config)
    today = _today()
    as_of = _latest_completed_quarter(today)
    quarter = _quarter_label(as_of)
    if quarter in _live_quarters(engine, chash):
        scheduled_runs.complete(engine, "monthly", "ok")
        console.print(f"monthly: {quarter} already evaluated for {chash}, nothing to do")
        return

    busy = _jobs_running(engine)
    if busy:
        scheduled_runs.complete(engine, "monthly", "failed")
        for run_id, job, started in busy:
            console.print(f"  running: {job} {run_id}, started {started:%Y-%m-%d %H:%M} UTC")
        console.print(
            f"[red]monthly[/red]: not evaluating {quarter} while another job runs "
            "(ADR 060). The unit retries in an hour."
        )
        raise typer.Exit(code=1)

    report = compute.run_universe(quarter, tickers=None, config=config, engine=engine)
    console.print(f"monthly: evaluated {len(report.tickers)} tickers as of {quarter}")
    compute.run_events(_resolve_tickers(None), as_of, today, config=config, engine=engine)
    scheduled_runs.complete(engine, "monthly", "ok")
    console.print(f"monthly: re-stamped events from {as_of} to {today}")


@app.command(name="vendor-audit")
def vendor_audit(
    tickers: Optional[str] = typer.Option(
        None, help="Comma-separated tickers. Default: every ticker with daily bars."
    ),
    notify: bool = typer.Option(
        True, "--notify/--no-notify", help="Notify when a span needs a look."
    ),
) -> None:
    """Compare every stored daily close with Yahoo's current series (ADR 216).

    Report only: one `runs` row and `reports/vendor_audit/<date>.md`, never
    a `bars` write. About 8 minutes on `wivie`. The monthly timer runs it
    under the nightly lock, and a hand run should too:

        flock reports/nightly/nightly.lock .venv/bin/cscan vendor-audit --no-notify

    A finding is not a failure. Exit 1 means the vendor answered too few
    closes (a degraded day), and the unit retries an hour later.
    """
    from capitalscan.jobs import db_io
    from capitalscan.jobs import vendor_audit as audit_job

    only = [t.strip().upper() for t in tickers.split(",") if t.strip()] if tickers else None
    try:
        audit_job.run_vendor_audit(
            db_io.get_engine(), _today(), tickers=only, send=notify, echo=console.print
        )
    except audit_job.VendorDegraded as exc:
        console.print(f"[red]vendor-audit[/red]: {exc}")
        raise typer.Exit(code=1) from exc


ws_refresh_app = typer.Typer(help="Automated workstation refresh from wivie (ADR 217)")
app.add_typer(ws_refresh_app, name="ws-refresh")


@ws_refresh_app.command(name="run")
def ws_refresh_run(
    force: bool = typer.Option(False, "--force", help="start even if not due this week"),
    stop_at: Optional[str] = typer.Option(
        None, "--stop-at", hidden=True, help="stop where a kill would: a step, copy:N, swap:N"
    ),
) -> None:
    """One trigger: start, resume or skip the week's refresh (Task Scheduler)."""
    from capitalscan.jobs import ws_refresh

    try:
        code = ws_refresh.run(force=force, stop_at=stop_at, echo=console.print)
    except ws_refresh.SimulatedCrash as exc:
        console.print(f"stopped at {exc}; run again to resume")
        raise typer.Exit(code=9) from None
    raise typer.Exit(code=code)


@ws_refresh_app.command(name="status")
def ws_refresh_status() -> None:
    """The run in flight, the last week done, attention files, kept backups."""
    from capitalscan.jobs import ws_refresh

    for line in ws_refresh.status():
        console.print(line)


@ws_refresh_app.command(name="resolve")
def ws_refresh_resolve(
    day: str = typer.Argument(..., help="the attention file's date, YYYYMMDD"),
    yes: bool = typer.Option(False, "--yes", help="drop without asking"),
) -> None:
    """Drop the backup a refresh kept and file its attention notes away."""
    from capitalscan.jobs import ws_refresh

    if not yes:
        typer.confirm(f"Drop capitalscan_pre_refresh_{day} for good?", abort=True)
    for line in ws_refresh.resolve(day):
        console.print(line)


@ws_refresh_app.command(name="source")
def ws_refresh_source(
    out: str = typer.Option(..., "--out", help="dump folder to create on this machine"),
) -> None:
    """On wivie: dump research with a manifest of exact counts (run over ssh)."""
    from capitalscan.jobs import ws_refresh

    ws_refresh.run_source(out, echo=typer.echo)


@ws_refresh_app.command(name="weekly-status")
def ws_refresh_weekly_status() -> None:
    """On wivie: the latest weekly row as one line of JSON."""
    import json

    from capitalscan.jobs import ws_refresh

    typer.echo(json.dumps(ws_refresh.weekly_status()))


@ws_refresh_app.command(name="query")
def ws_refresh_query(
    sql: str = typer.Argument(..., help="one SELECT"),
    db: str = typer.Option("capitalscan", "--db", help="capitalscan or a kept backup"),
) -> None:
    """One read-only SELECT as the read-only role, for the headless review."""
    from capitalscan.jobs import ws_refresh

    try:
        lines = ws_refresh.query(db, sql)
    except ValueError as exc:
        typer.echo(f"refused: {exc}")
        raise typer.Exit(code=2) from None
    for line in lines:
        typer.echo(line)


@app.command(name="resume-check")
def resume_check(
    job: str = typer.Argument(..., help="nightly, premarket, weekly, or monthly"),
) -> None:
    """Decide whether a scheduled job still needs to run (used by run_job.{sh,ps1}).

    A systemd timer's `Persistent=true` re-fires a run missed while the
    machine was off, and `OnBootSec=` re-fires one that crashed mid-run.
    Neither knows the chain has since completed. This does: exit 0 to run
    now, exit 3 if this period's run already finished successfully. Any
    other exit is an error resolving the decision, and the wrappers treat
    that as "run" — redoing an idempotent chain is cheaper than skipping a
    needed one.
    """
    from zoneinfo import ZoneInfo

    from capitalscan.jobs import db_io, scheduled_runs

    if job not in scheduled_runs.SCHEDULE:
        console.print(
            f"[red]error[/red]: unknown job {job!r} (expected nightly, weekly or monthly)"
        )
        raise typer.Exit(code=2)

    # America/Los_Angeles, not the machine clock or UTC: the period boundary
    # is Pacific local midnight, the same zone `runs`/`scheduled_runs` are
    # read in everywhere else (OPERATIONS.md, wait_and_poll.sh).
    now = datetime.now(ZoneInfo("America/Los_Angeles"))
    decision, detail = scheduled_runs.resume_decision(db_io.get_engine(), job, now)
    console.print(detail)
    raise typer.Exit(code=0 if decision == "run" else 3)


@app.command()
def verify_indicators(
    ticker: list[str] = typer.Option([], help="Ticker"),
    dates: Optional[str] = typer.Option(None, help="Comma-separated dates (YYYY-MM-DD)"),
) -> None:
    """Print computed indicators and write tests/golden/external_reference.csv (ADR 086)."""
    from datetime import datetime

    from capitalscan.jobs import verify

    if not ticker or not dates:
        console.print("[red]error[/red]: --ticker and --dates are required")
        raise typer.Exit(code=1)

    parsed_dates = [datetime.strptime(d.strip(), "%Y-%m-%d").date() for d in dates.split(",")]
    verify.run(tickers=ticker, dates=parsed_dates)


@app.command()
def system_status() -> None:
    """Show last run and staleness per job, schedule catch-up, and any
    interrupted runs (DESIGN §9.6, ADR 080, ADR 083).

    Read-only. Nothing here rewrites a `runs` row: an interrupted process
    is neither `ok` nor `failed`, and `runs_status_check` offers no third
    terminal value, so those rows are reported by age rather than
    relabelled (see `jobs/status.py`'s module docstring).

    Exits non-zero when any job is stale or any run failed, so a scheduled
    wrapper can act on it. Catch-up delay alone does not fail the command:
    ADR 080 treats a missed slot as the normal consequence of a workstation
    being off, which is the reason Task Scheduler's catch-up is enabled.
    """
    import pandas as pd
    from rich.table import Table

    from capitalscan.core.config import DEFAULT_MONITORING
    from capitalscan.jobs import db_io
    from capitalscan.jobs import status as job_status

    engine = db_io.get_engine()
    jobs = job_status.job_summary(engine, DEFAULT_MONITORING)
    schedule = job_status.schedule_summary(engine, DEFAULT_MONITORING)
    interrupted = job_status.stale_running(engine, DEFAULT_MONITORING)

    if jobs.empty:
        console.print("[yellow]no runs recorded[/yellow]")
        return

    table = Table(title="Jobs — last run", header_style="bold")
    for col in ("job", "status", "last seen", "age (days)", "rows"):
        table.add_column(col)
    for _, r in jobs.iterrows():
        age = f"{r['staleness_days']:.1f}"
        colour = "red" if r["is_stale"] else ("yellow" if r["status"] == "running" else "green")
        rows_written = "-" if pd.isna(r["rows_written"]) else f"{int(r['rows_written']):,}"
        table.add_row(
            r["job"],
            f"[{colour}]{r['status']}[/{colour}]",
            str(pd.to_datetime(r["last_seen"]).strftime("%Y-%m-%d %H:%M")),
            f"[{colour}]{age}[/{colour}]",
            rows_written,
        )
    console.print(table)

    if not schedule.empty:
        sched_table = Table(title="Schedule — latest slot per job", header_style="bold")
        for col in ("job", "scheduled for", "delay", "status", "run_id"):
            sched_table.add_column(col)
        for _, r in schedule.iterrows():
            delay = int(r["delay_seconds"] or 0)
            # ADR 080: past the threshold the machine was off, which is a
            # normal workstation condition, not a fault. Yellow, not red.
            marker = "[yellow]" if r["was_caught_up"] else "["
            suffix = " (caught up)" if r["was_caught_up"] else ""
            sched_table.add_row(
                r["job"],
                str(pd.to_datetime(r["scheduled_for"]).strftime("%Y-%m-%d %H:%M")),
                f"{marker}{delay // 60}m{suffix}[/]" if r["was_caught_up"] else f"{delay // 60}m",
                str(r["status"]),
                # `pd.isna`, not `or`: a float NaN is truthy, so `x or "-"`
                # renders the literal "nan" for the NULL `run_id` that
                # `record` leaves on nightly/weekly/monthly slots.
                "-" if pd.isna(r["run_id"]) else str(r["run_id"]),
            )
        console.print(sched_table)

    if not interrupted.empty:
        console.print(
            f"\n[yellow]{len(interrupted)} run(s) still marked 'running' past "
            f"{DEFAULT_MONITORING.stale_running_hours}h[/yellow] — a process that died before "
            "recording a terminal status (machine slept, Ctrl-C). Not rewritten: "
            "'failed' would assert something untrue."
        )
        for _, r in interrupted.iterrows():
            console.print(f"  {r['job']:<14} {r['run_id']}  open {r['open_hours']:.0f}h")

    stale_jobs = jobs.loc[jobs["is_stale"], "job"].tolist()
    failed_jobs = jobs.loc[jobs["status"] == "failed", "job"].tolist()
    if stale_jobs:
        console.print(
            f"\n[red]stale[/red] (>{DEFAULT_MONITORING.stale_after_days}d): {', '.join(stale_jobs)}"
        )
    if failed_jobs:
        console.print(f"[red]last run failed[/red]: {', '.join(failed_jobs)}")
    if stale_jobs or failed_jobs:
        raise typer.Exit(code=1)


@app.command()
def preflight() -> None:
    """Check this machine is set up to run the research jobs (docs/SETUP.md).

    Read-only. Verifies `.env.local`, `psql`, both database connections, the
    research schema against the repo's migration head, that config resolves
    to the hash `serving_config` pins, and that the schedule is installed.
    Exits 1 on any `fail`; a `warn` (schedule not yet installed, serving
    unreachable on an ingest-only box) does not.
    """
    from rich.table import Table

    from capitalscan.jobs import preflight as pf

    checks = pf.run()
    table = Table(title="preflight", header_style="bold")
    for col in ("check", "", "detail", "fix"):
        table.add_column(col)
    colour = {"ok": "green", "warn": "yellow", "fail": "red"}
    mark = {"ok": "OK", "warn": "warn", "fail": "FAIL"}
    for c in checks:
        table.add_row(
            c.name,
            f"[{colour[c.level]}]{mark[c.level]}[/{colour[c.level]}]",
            c.detail,
            c.fix,
        )
    console.print(table)

    level = pf.worst(checks)
    if level == "fail":
        console.print("[red]preflight failed[/red] — fix the FAIL rows above")
        raise typer.Exit(code=1)
    if level == "warn":
        console.print("[yellow]preflight passed with warnings[/yellow]")
    else:
        console.print("[green]preflight ok[/green]")


@app.command("ticker-requests")
def ticker_requests_cmd(
    limit: int = typer.Option(2, help="Requests to take this run"),
) -> None:
    """Build the tickers requested from the site (ADR 212).

    Reads serving's `ticker_requests`, runs `add-ticker SYM --ship` for each
    pending one, and writes the outcome back. A timer on `wivie` runs this
    every two minutes under the nightly lock; a request made while another
    job runs stays pending until that job ends.
    """
    from capitalscan.core import training
    from capitalscan.jobs import db_io, fund_lists
    from capitalscan.jobs import sync as sync_mod
    from capitalscan.jobs import ticker_requests as tr
    from capitalscan.jobs.fetch import yahoo

    def quote_type(symbol: str) -> str | None:
        # An unknown symbol is the probe's call, not this one's: a failed
        # lookup means "not known to be a fund", and add-ticker then refuses.
        try:
            return str(yahoo._download_info(symbol).get("quoteType") or "") or None
        except Exception:  # noqa: BLE001 - see above
            return None

    research = db_io.get_engine()
    outcomes = tr.process(
        sync_mod.serving_engine(),
        research,
        jobs_running=lambda: list(_jobs_running(research)),
        quote_type=quote_type,
        etf_tickers=frozenset(training.ETF_TICKERS),
        proposer=fund_lists.GitHubProposer(Path(__file__).resolve().parents[2]),
        limit=limit,
    )
    for o in outcomes:
        last = (o.detail.splitlines() or [""])[-1]
        console.print(f"ticker-requests: {o.symbol} {o.status}: {last}")
    if not outcomes:
        console.print("ticker-requests: nothing to do")


if __name__ == "__main__":
    app()
