"""Yahoo's 5-minute bars: what a night fetches, how a split is settled, and
the scale a reader gets (ADR 218).

Pure: no database, no network, no clock. `jobs.bars_5m` does the IO.

**What a stored row holds.** Yahoo serves 5-minute prices split-adjusted
through the day of the fetch and volume as traded (probed 2026-12-13,
BACKLOG). `bars_5m` keeps both as fetched, beside `fetched_on`:

- prices are on the scale of `fetched_on`, adjusted for every split up to
  that day and for none after it;
- volume is the bar's own, adjusted for nothing.

`to_current_scale` brings a row to today's scale with the splits recorded
since. That needs no comparison against daily bars, which is why `bars_5m`
has no repair step: `hourly_split_repair` exists because an hourly bar
carries no fetch date, so the repair has to infer each day's scale from its
ratio to the daily bar.

**A split between a bar and its fetch** happens on a backfill, and on the
nightly when a split's ex-date is the fetch day, since the nightly fetches
each session one session later (2026-12-16). Yahoo had adjusted every
such day the probe saw but one, so `split_divisors` checks each one against
the stored daily bar and settles it on one known factor or rejects it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from itertools import combinations
from math import prod
from typing import Any, cast

import numpy as np
import pandas as pd

from capitalscan.core.config import DEFAULT_FIVE_MINUTE_BARS, FiveMinuteBarsParams

ET = "America/New_York"
INTERVAL = "5m"
PRICE_COLUMNS = ("open", "high", "low", "close")


def last_bar_time(
    early_close: bool, params: FiveMinuteBarsParams = DEFAULT_FIVE_MINUTE_BARS
) -> time:
    """When a session's final bar starts, ET: 15:55, or 12:55 on a half day."""
    close = params.early_close_minute_et if early_close else params.regular_close_minute_et
    minute = close - params.bar_minutes
    return time(minute // 60, minute % 60)


def last_bar_start(
    session: date, early_close: bool, params: FiveMinuteBarsParams = DEFAULT_FIVE_MINUTE_BARS
) -> pd.Timestamp:
    """`last_bar_time` on `session`, as an ET timestamp."""
    return pd.Timestamp(datetime.combine(session, last_bar_time(early_close, params)), tz=ET)


def _as_et(value: Any) -> pd.Timestamp:
    stamp = pd.Timestamp(value)
    if stamp.tz is None:
        stamp = stamp.tz_localize("UTC")
    return stamp.tz_convert(ET)


def session_days(ts: pd.Series) -> pd.Series:
    """Each bar's session: its date in ET. A naive stamp reads as UTC, the
    way Postgres stores `timestamptz`."""
    stamps = pd.to_datetime(ts)
    if stamps.dt.tz is None:
        stamps = stamps.dt.tz_localize("UTC")
    return stamps.dt.tz_convert(ET).dt.date


@dataclass(frozen=True)
class FetchPlan:
    """`starts`: the first day to fetch, and the tickers that start there.
    `complete`: tickers already holding the target session's final bar.
    `lost`: tickers whose stored bars end before Yahoo's window opens, so
    the sessions between are gone for good."""

    starts: dict[date, list[str]]
    complete: list[str]
    lost: list[str]

    @property
    def tickers(self) -> list[str]:
        return sorted(t for group in self.starts.values() for t in group)


def plan_fetch(
    latest: Mapping[str, Any],
    last_bar: pd.Timestamp,
    today: date,
    params: FiveMinuteBarsParams = DEFAULT_FIVE_MINUTE_BARS,
) -> FetchPlan:
    """Per ticker, where the next fetch starts, from its latest stored bar.

    A ticker holding `last_bar` is complete, so of the three daily chains
    only the first to target a session fetches it. One with nothing stored gets
    the whole window: the backfill, and a new ticker's first night. A
    finished session starts the next fetch the day after it, and a partial
    one starts it at its own start, so a bar Yahoo published late is
    fetched again rather than skipped. Nothing starts before the window.
    """
    floor = today - timedelta(days=params.window_days)
    final = last_bar_time(False, params)
    starts: dict[date, list[str]] = {}
    complete: list[str] = []
    lost: list[str] = []
    for ticker, value in latest.items():
        if value is None or pd.isna(value):
            starts.setdefault(floor, []).append(ticker)
            continue
        stamp = _as_et(value)
        if stamp >= last_bar:
            complete.append(ticker)
            continue
        day = stamp.date()
        start = day + timedelta(days=1) if stamp.time() >= final else day
        if start < floor:
            lost.append(ticker)
            start = floor
        starts.setdefault(start, []).append(ticker)
    return FetchPlan(
        starts={d: sorted(starts[d]) for d in sorted(starts)},
        complete=sorted(complete),
        lost=sorted(lost),
    )


def candidate_factors(pending: Sequence[float]) -> list[float]:
    """Every divisor a day before `pending` splits could need: 1.0 for a
    day the vendor adjusted, the product of any subset for one it adjusted
    for the rest, and one ratio's reciprocal for a day adjusted twice. The
    same set `ingest._repair_factors` builds for hourly bars."""
    candidates = [1.0, *(1.0 / r for r in pending)]
    for k in range(1, len(pending) + 1):
        candidates.extend(prod(subset) for subset in combinations(pending, k))
    return sorted({round(f, 6): f for f in candidates}.values())


def split_divisors(
    bars: pd.DataFrame, splits: pd.DataFrame, daily: pd.DataFrame, tolerance: float
) -> tuple[pd.Series, set[date]]:
    """Per row, what to divide by to put the bar on its fetch day's scale,
    and the days to reject.

    `splits` holds the ticker's splits known at the fetch (`ex_date`,
    `ratio`), none after it. `daily` holds its stored daily bars (`d`,
    `high`, `low`), on today's scale, which for a recorded split is the
    fetch day's.

    A day with no split between it and the fetch keeps divisor 1.0 and is
    not tested. A day with one is matched on its high and its low: both
    ratios to the daily bar must name the same single factor within
    `tolerance`. A day naming none or two, or with no daily bar to compare,
    is rejected rather than guessed (invariant 4).
    """
    divisor = pd.Series(1.0, index=bars.index, dtype="float64")
    rejected: set[date] = set()
    if bars.empty or splits.empty:
        return divisor, rejected
    ratios = pd.to_numeric(splits["ratio"], errors="coerce")
    valid = ratios.notna() & (ratios > 0)
    if not valid.any():
        return divisor, rejected
    ex_dates = [pd.Timestamp(d).date() for d in splits.loc[valid, "ex_date"]]
    values = [float(r) for r in ratios[valid]]
    reference: dict[date, tuple[float, float]] = (
        {
            pd.Timestamp(d).date(): (float(h), float(lo))
            for d, h, lo in zip(daily["d"], daily["high"], daily["low"], strict=True)
        }
        if not daily.empty
        else {}
    )

    days = session_days(bars["ts"])
    for key, index in bars.groupby(days).groups.items():
        day = cast(date, key)
        pending = [r for ex, r in zip(ex_dates, values, strict=True) if ex > day]
        if not pending:
            continue
        daily_high, daily_low = reference.get(day, (0.0, 0.0))
        if daily_high <= 0 or daily_low <= 0:
            rejected.add(day)
            continue
        high = float(bars.loc[index, "high"].max()) / daily_high
        low = float(bars.loc[index, "low"].min()) / daily_low
        factors = candidate_factors(pending)
        by_high = [f for f in factors if abs(high / f - 1.0) <= tolerance]
        by_low = [f for f in factors if abs(low / f - 1.0) <= tolerance]
        if len(by_high) == 1 and by_high == by_low:
            divisor.loc[index] = by_high[0]
        else:
            rejected.add(day)
    return divisor, rejected


def _reject(row: pd.Series, rule: str) -> dict:
    return {
        "ticker": row["ticker"],
        "ts": row["ts"],
        "rule": rule,
        "severity": "reject",
        "payload": {
            "interval": INTERVAL,
            **{c: row[c] for c in (*PRICE_COLUMNS, "volume")},
        },
    }


def validate_5m(bars: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """The rows `bars_5m` can store, and a reject for each one it cannot.

    The `bars` CHECKs (high >= low, open and close inside the range) and a
    positive, present price. A bar with no volume and a price copied from
    the one before (open = high = low = close = prior close) is filler,
    no observation, and rejected as `validate_bars` rejects it for daily
    bars. A zero-volume bar that moved is kept: the probe found 17 for AAPL
    in 41 sessions and none flat. No flags: at this grain a quiet interval
    is ordinary, and `bar_rejects` would fill with them.
    """
    if bars.empty:
        return bars, []
    df = bars.sort_values(["ticker", "ts"]).reset_index(drop=True)
    prices = df[list(PRICE_COLUMNS)]
    o, h, lo, c = (df[col] for col in PRICE_COLUMNS)

    null = prices.isna().any(axis=1)
    non_positive = ~null & (prices <= 0).any(axis=1)
    inverted = ~null & ~non_positive & (h < lo)
    close_out = ~null & ~non_positive & ~inverted & ((c < lo) | (c > h))
    open_out = ~null & ~non_positive & ~inverted & ~close_out & ((o < lo) | (o > h))
    bad = null | non_positive | inverted | close_out | open_out

    no_volume = df["volume"].isna() | (df["volume"] == 0)
    prior = df.groupby("ticker")["close"].shift(1)
    filler = ~bad & no_volume & (o == c) & (h == lo) & (c == h) & (c == prior)

    rules = (
        (null, "null_price"),
        (non_positive, "non_positive_price"),
        (inverted, "high_lt_low"),
        (close_out, "close_outside_range"),
        (open_out, "open_outside_range"),
        (filler, "flat_zero_volume_bar"),
    )
    rejects = [_reject(df.loc[i], rule) for mask, rule in rules for i in df.index[mask]]
    clean = df.loc[~(bad | filler)].reset_index(drop=True)
    return clean, rejects


def to_current_scale(bars: pd.DataFrame, splits: pd.DataFrame) -> pd.DataFrame:
    """Stored `bars_5m` rows on today's scale (ADR 218).

    Prices divide by every split recorded after `fetched_on`. Volume
    multiplies by every split after the bar's own session, since Yahoo
    serves it as traded. `splits` carries `ticker`, `ex_date` and `ratio`.
    """
    out = bars.copy()
    if out.empty or splits.empty:
        return out
    ratios = pd.to_numeric(splits["ratio"], errors="coerce")
    valid = ratios.notna() & (ratios > 0)
    sessions = session_days(out["ts"])
    fetched = pd.to_datetime(out["fetched_on"]).dt.date
    tickers = out["ticker"].to_numpy()
    price_div = np.ones(len(out))
    volume_mul = np.ones(len(out))
    for ticker, ex, ratio in zip(
        splits.loc[valid, "ticker"], splits.loc[valid, "ex_date"], ratios[valid], strict=True
    ):
        ex_day = pd.Timestamp(ex).date()
        mine = tickers == ticker
        price_div *= np.where(mine & (fetched < ex_day).to_numpy(), float(ratio), 1.0)
        volume_mul *= np.where(mine & (sessions < ex_day).to_numpy(), float(ratio), 1.0)
    for col in PRICE_COLUMNS:
        out[col] = (out[col].astype("float64") / price_div).round(4)
    out["volume"] = (out["volume"].astype("Float64") * volume_mul).round().astype("Int64")
    return out
