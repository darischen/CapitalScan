"""Capture Yahoo's 5-minute bars into `bars_5m` (ADR 218).

The IO half of `core.bars_5m`. Yahoo serves 5-minute bars for 60 days and
no longer, so a session not captured inside that window is gone. The
nightly fetches each session one session later, and a ticker with nothing
stored gets the whole window, which makes the first run the backfill and a
new ticker's first night its own.

**One session later, because Yahoo's volume settles overnight**
(2026-12-16, ADR 218 amended). Fetched 24 minutes after the close, 12-14
and 12-15 held inflated volume in 10 to 33 bars a ticker: NVDA's sessions
summed to 1.29B and 1.98B shares against 306M and 255M settled, and 28.5%
of tickers summed past 1.2x their daily volume against about 3% on settled
sessions. Prices matched. The same sessions read again 12.5 and 36.5 hours
after their closes matched Yahoo exactly. ADR 203 is the daily bars' half
of the same lesson.

**Research only, on `wivie`, the one copy.** `cscan sync` never ships this
table, `cscan backup` never copies it, and the workstation refresh dumps it
without its rows. A lost `wivie` disk loses every session older than
Yahoo's window (BACKLOG, accepted by the owner 2026-12-13).

**A failure never fails the nightly.** Nothing downstream reads `bars_5m`,
so the chain reports and goes on. The next run starts from each ticker's
latest stored bar, and a missed night costs nothing while it stays inside
Yahoo's 59 days.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any, cast

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from capitalscan.core.bars_5m import (
    INTERVAL,
    PRICE_COLUMNS,
    last_bar_start,
    plan_fetch,
    session_days,
    split_divisors,
    validate_5m,
)
from capitalscan.core.config import DEFAULT_FIVE_MINUTE_BARS, FiveMinuteBarsParams
from capitalscan.jobs import db_io, ingest
from capitalscan.jobs.fetch import yahoo

JOB = "bars_5m"
TABLE = "bars_5m"
COLUMNS = ["ticker", "ts", "open", "high", "low", "close", "volume", "fetched_on", "run_id"]
NOTES_LIMIT = 10

# Each ticker's newest bar through the primary key: one backward index probe
# a ticker, as `vendor_audit.TICKERS_SQL` reads `bars`. A GROUP BY would read
# the whole index every night, and it grows by ~112k rows a session.
LATEST_SQL = """
SELECT t.ticker,
       (SELECT max(b.ts) FROM bars_5m b WHERE b.ticker = t.ticker) AS latest
FROM unnest(CAST(:tickers AS text[])) AS t(ticker)
"""

EARLY_CLOSE_SQL = "SELECT is_early_close FROM trading_days WHERE d = :d"

# The session before `end`, read as `cli._nightly_end` reads its own.
SESSION_BEFORE_SQL = "SELECT max(d) FROM trading_days WHERE d < :d"

Fetch = Callable[[list[str], date, date, int], dict[str, pd.DataFrame]]


def latest_stored(engine: Engine, tickers: list[str]) -> dict[str, Any]:
    """Ticker -> its newest stored bar, or None."""
    with engine.connect() as conn:
        rows = conn.execute(text(LATEST_SQL), {"tickers": list(tickers)}).fetchall()
    return {str(r[0]): r[1] for r in rows}


def is_early_close(engine: Engine, session: date) -> bool:
    """A half day closes at 13:00 ET. A session the calendar lacks reads as
    a full day, which only delays a half day's skip by one run."""
    with engine.connect() as conn:
        flag = conn.execute(text(EARLY_CLOSE_SQL), {"d": session}).scalar_one_or_none()
    return bool(flag)


def settled_session(engine: Engine, end: date) -> date | None:
    """The session before `end`, the last closed one: the newest session
    whose 5-minute volume Yahoo has settled. None when `trading_days` holds
    no earlier day, which skips the run rather than guess: a missed night
    costs nothing inside Yahoo's 59 days."""
    with engine.connect() as conn:
        found = conn.execute(text(SESSION_BEFORE_SQL), {"d": end}).scalar_one_or_none()
    return cast(date | None, found)


def _known_splits(actions: pd.DataFrame, today: date) -> pd.DataFrame:
    """Splits recorded on or before the fetch day: the only ones Yahoo's
    prices can already carry."""
    if actions.empty:
        return pd.DataFrame(columns=["ticker", "ex_date", "ratio"])
    splits = actions.loc[actions["action_type"] == "split", ["ticker", "ex_date", "ratio"]]
    ex = pd.to_datetime(splits["ex_date"]).dt.date
    return splits.loc[ex <= today].reset_index(drop=True)


def _daily(engine: Engine, tickers: list[str], start: date, end: date) -> pd.DataFrame:
    """Stored daily high and low, as floats: `numeric` can read back as
    Decimal, and Decimal against float raises."""
    daily = ingest._read_daily_range(engine, tickers, start, end)
    return daily.assign(high=daily["high"].astype("float64"), low=daily["low"].astype("float64"))


def _tag(reject: dict, rule: str | None = None) -> dict:
    payload = {**(reject.get("payload") or {}), "interval": INTERVAL}
    return {**reject, "rule": rule or reject["rule"], "payload": payload}


def prepare(
    bars: pd.DataFrame,
    splits: pd.DataFrame,
    daily: pd.DataFrame,
    fetched_on: date,
    run_id: str,
    params: FiveMinuteBarsParams = DEFAULT_FIVE_MINUTE_BARS,
) -> tuple[pd.DataFrame, list[dict]]:
    """One ticker's fetched bars -> its `bars_5m` rows, and its rejects.

    In order: settle any split between a bar and the fetch
    (`split_divisors`), drop what cannot be stored (`validate_5m`), then the
    hourly path's range guard against the stored daily bar
    (`ingest._flag_range_escape`, 50%), which catches a split nobody
    recorded. Prices round to 4 decimals, the stored precision.
    """
    divisor, bad_days = split_divisors(bars, splits, daily, params.split_match_tolerance)
    adjusted = bars.copy()
    for col in PRICE_COLUMNS:
        adjusted[col] = (adjusted[col].astype("float64") / divisor).round(4)

    days = session_days(adjusted["ts"])
    unmatched = adjusted.loc[days.isin(bad_days)]
    rejects = [
        {
            "ticker": row["ticker"],
            "ts": row["ts"],
            "rule": "bars_5m_split_unmatched",
            "severity": "reject",
            "payload": {"interval": INTERVAL, "high": row["high"], "low": row["low"]},
        }
        for _, row in unmatched.iterrows()
    ]
    clean, invalid = validate_5m(adjusted.loc[~days.isin(bad_days)])
    rejects += invalid

    escapes = ingest._flag_range_escape(clean, daily) if not daily.empty else []
    if escapes:
        rejects += [_tag(r, "bars_5m_daily_range_escape") for r in escapes]
        bad = {(r["ticker"], r["ts"]) for r in escapes}
        keys = pd.MultiIndex.from_arrays([clean["ticker"], clean["ts"]])
        clean = clean.loc[~keys.isin(bad)].reset_index(drop=True)

    if clean.empty:
        return pd.DataFrame(columns=COLUMNS), rejects
    rows = clean.assign(
        volume=pd.to_numeric(clean["volume"], errors="coerce").round().astype("Int64"),
        fetched_on=fetched_on,
        run_id=run_id,
    )
    return rows[COLUMNS].reset_index(drop=True), rejects


def _listed(names: list[str]) -> str:
    shown = ", ".join(names[:NOTES_LIMIT])
    return shown + (f" and {len(names) - NOTES_LIMIT} more" if len(names) > NOTES_LIMIT else "")


def run_bars_5m(
    engine: Engine,
    tickers: list[str],
    end: date,
    today: date,
    *,
    params: FiveMinuteBarsParams = DEFAULT_FIVE_MINUTE_BARS,
    fetch: Fetch = yahoo.fetch_bars_5m_many,
    echo: Callable[[str], None] = print,
) -> ingest.IngestReport:
    """Fetch what `bars_5m` lacks through the session before `end`.

    `end` is the last closed session, as `cli._nightly_end` gives it. Its
    own bars wait a session: their volume is still provisional (module
    docstring), so the 13:15 PT chain after the next session's close is
    the one that fetches, and no request reaches past the target session.
    `today` is the fetch day in ET, stored as `fetched_on`. One `runs` row
    (`job = 'bars_5m'`) whether it fetched or skipped; `notes` says which.
    Rows commit per `params.write_chunk` tickers, so an interrupt costs one
    chunk and the next run resumes from each ticker's latest bar.
    """
    session = settled_session(engine, end)
    with ingest.run_job(
        engine,
        JOB,
        {
            "tickers": len(tickers),
            "end": str(end),
            "session": None if session is None else str(session),
            "today": str(today),
        },
    ) as report:
        if session is None:
            report.notes = f"skipped: trading_days holds no session before {end}"
            echo(f"bars_5m: {report.notes}")
            return report
        last_bar = last_bar_start(session, is_early_close(engine, session), params)
        plan = plan_fetch(latest_stored(engine, tickers), last_bar, today, params)
        if not plan.starts:
            report.notes = (
                f"skipped: all {len(plan.complete)} ticker(s) hold {session} "
                f"through {last_bar:%H:%M} ET"
            )
            echo(f"bars_5m: {report.notes}")
            return report

        splits = _known_splits(ingest._read_corporate_actions(engine, plan.tickers), today)
        splits_by = {str(t): g for t, g in splits.groupby("ticker", sort=False)}
        no_splits = splits.iloc[0:0]

        fetched: list[str] = []
        empty: list[str] = []
        pending: list[pd.DataFrame] = []

        def flush() -> None:
            if pending:
                report.rows_written += db_io.upsert(
                    engine, TABLE, pd.concat(pending, ignore_index=True), ["ticker", "ts"]
                )
                pending.clear()

        # **Fetched and written a batch at a time.** The backfill is 59 days
        # for ~1,440 tickers. Fetching them all before the first write held
        # ~4.6M rows and made an interrupt lose the whole fetch; a batch is
        # 100 tickers, and the next run resumes after the last one written.
        for start, group in plan.starts.items():
            echo(f"bars_5m: {len(group)} ticker(s) from {start} to {session}")
            for i in range(0, len(group), params.batch_size):
                batch = group[i : i + params.batch_size]
                got = fetch(batch, start, session, params.batch_size)
                daily = _daily(engine, batch, start, session)
                daily_by = {str(t): g for t, g in daily.groupby("ticker", sort=False)}
                no_daily = daily.iloc[0:0]
                for ticker in batch:
                    bars = got.get(ticker)
                    if bars is None or bars.empty:
                        empty.append(ticker)
                        continue
                    rows, rejects = prepare(
                        bars,
                        splits_by.get(ticker, no_splits),
                        daily_by.get(ticker, no_daily),
                        today,
                        report.run_id,
                        params,
                    )
                    if rejects:
                        for r in rejects:
                            r["run_id"] = report.run_id
                        db_io.append(engine, "bar_rejects", rejects)
                        report.rows_rejected += len(rejects)
                    if not rows.empty:
                        pending.append(rows)
                        fetched.append(ticker)
                    if len(pending) >= params.write_chunk:
                        flush()
        flush()

        report.tickers = sorted(fetched)
        first = min(plan.starts)
        parts = [
            f"{report.rows_written} bar(s) for {len(fetched)} ticker(s), {first} to {session}",
            f"{len(plan.complete)} already complete",
        ]
        if empty:
            parts.append(f"{len(empty)} with no bars: {_listed(sorted(empty))}")
        if plan.lost:
            parts.append(
                f"{len(plan.lost)} with sessions past Yahoo's window: {_listed(plan.lost)}"
            )
        if report.rows_rejected:
            parts.append(f"{report.rows_rejected} rejected")
        report.notes = "; ".join(parts)
        echo(f"bars_5m: {report.notes}")
    return report
