"""Stored daily closes against the vendor's current series: a report, never a repair.

ADR 216. On 2026-12-08 every stored daily close was compared with Yahoo's
full history (OPERATIONS.md). Both are split-adjusted closes (`bars.close`;
Yahoo's `Close` under `auto_adjust=False`), so a healthy ticker matches the
vendor on every day both have. Two instruments, one for each kind of row.

**Where Yahoo has a row, compare.** A run of days at a steady ratio off
1.0 is a basis error, and the recorded splits after the run say which side
holds it:

- stored / vendor = R, the product of the splits after the run: the stored
  rows lack those splits. SITM read 3.0000 over 1,769 rows against its
  3-for-1 of 2026-12-07, on the workstation's copy from before the repair.
- stored / vendor = 1 / R: the vendor lacks splits the stored rows apply.
  EMBJ (0.25: Yahoo never applied its own 4-for-1 of 2026-11-16) and LBRDA
  (0.9372: the 1.067 of 2025-07-15). The stored series is the correct one,
  and the owner left both as they are (2026-12-09).
- Anything else is unexplained. One day of it is a vendor print and is
  reported; two or more need a look.

**Where Yahoo has no row, look for seams.** Yahoo keeps no history before
2026-07-17 for MSGS and one row for AVB, and those two held the seams the
2026-12-08 audit repaired: a one-day step in stored closes the size of a
split recorded on or after it (MSGS 1.2963 against 1.328 three months
later, AVB 2.8361 against 2.793). Only a step whose earlier day Yahoo
cannot vouch for is checked. Over every stored step of 25% or more, any
recorded split matched 143, mostly 2008 and 2020 crash days; requiring
the split on or after the step and Yahoo's absence left these two.

**What neither sees.** A split neither side applied, where Yahoo serves
the rows: the two series agree. `jobs.ingest.split_quarantine` covers that
for 120 days after an ex-date. A seam check over covered rows was measured
and rejected: 15 of 721 decidable ex-dates read as unadjusted, every one a
spin-off or odd ratio Yahoo shares.

**Invariant 1.** No IO, no clock. The caller supplies both series, the
splits and the date.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from math import log

import numpy as np
import pandas as pd

from capitalscan.core.config import VendorAuditParams

STORED_UNADJUSTED = "stored_unadjusted"
VENDOR_UNADJUSTED = "vendor_unadjusted"
UNEXPLAINED = "unexplained"

VENDOR = "Yahoo"


@dataclass(frozen=True)
class Split:
    """One recorded split: `ratio` new shares per old (4.0 for 4-for-1)."""

    ex_date: date
    ratio: float


@dataclass(frozen=True)
class Span:
    """Consecutive compared days whose stored/vendor ratio holds off 1.0.

    `ratio` is the median over the span. `split_ex_date` and `split_factor`
    name the latest split the ratio accounts for and the product matched;
    `splits_matched` counts the splits in that product.
    """

    ticker: str
    first: date
    last: date
    rows: int
    ratio: float
    kind: str = UNEXPLAINED
    split_ex_date: date | None = None
    split_factor: float | None = None
    splits_matched: int = 0


@dataclass(frozen=True)
class Seam:
    """A one-day step in stored closes that splits on or after it explain.

    The rows through `before` read as lacking those splits. `volume_step`
    is the median volume over the sessions from `after` against those
    before it, or None without volumes.
    """

    ticker: str
    before: date
    after: date
    close_before: float
    close_after: float
    split_ex_date: date
    split_factor: float
    splits_matched: int = 1
    volume_step: float | None = None

    @property
    def step(self) -> float:
        return self.close_before / self.close_after


@dataclass(frozen=True)
class TickerAudit:
    ticker: str
    stored_rows: int
    matched: int
    off: int
    uncovered: int  # stored days the vendor has no usable close for
    spans: tuple[Span, ...]
    seams: tuple[Seam, ...] = ()

    @property
    def vendor_served(self) -> bool:
        return self.matched + self.off > 0


def compare_closes(stored: pd.DataFrame, vendor: pd.DataFrame) -> pd.DataFrame:
    """Each stored day beside the vendor's close for that day.

    Both frames carry `day` and `close`; a stored `volume` is kept. Returns
    `day`, `stored`, `vendor` (NaN where the vendor has no row) and `ratio`,
    sorted by day. A vendor day the store lacks is dropped, and a
    duplicated vendor day keeps its last row.
    """
    cols = ["day", "close"] + (["volume"] if "volume" in stored.columns else [])
    s = stored[cols].rename(columns={"close": "stored"})
    v = (
        vendor[["day", "close"]]
        .drop_duplicates(subset="day", keep="last")
        .rename(columns={"close": "vendor"})
    )
    out = s.merge(v, on="day", how="left").sort_values("day").reset_index(drop=True)
    out["stored"] = out["stored"].astype(float)
    out["vendor"] = out["vendor"].astype(float)
    out["ratio"] = out["stored"] / out["vendor"]
    return out


def _usable(compared: pd.DataFrame) -> pd.Series:
    """Rows the vendor answers with a usable (positive) close."""
    return compared["vendor"].notna() & (compared["vendor"] > 0)


def _covered(compared: pd.DataFrame) -> pd.DataFrame:
    return compared.loc[_usable(compared)].reset_index(drop=True)


def mismatch_spans(ticker: str, compared: pd.DataFrame, params: VendorAuditParams) -> list[Span]:
    """Runs of covered days off by more than `close_tolerance`, at a steady level.

    A day the vendor lacks neither joins nor breaks a run, because Yahoo
    skips days (EMBJ has no 2026-11-16 row). A matching day ends a run, and
    so does a step of more than `span_step` in log ratio. A non-positive
    stored close has ratio 0 and groups with its neighbours at 0.
    """
    c = _covered(compared)
    if c.empty:
        return []
    ratio = c["ratio"].to_numpy(dtype=float)
    off = np.abs(ratio - 1.0) > params.close_tolerance
    with np.errstate(divide="ignore", invalid="ignore"):
        level = np.log(np.where(ratio > 0, ratio, 0.0))
        step = np.abs(np.diff(level, prepend=np.nan))
        moved = step > params.span_step  # NaN (first row, or 0 beside 0) is False
    prev_off = np.concatenate(([False], off[:-1]))
    starts = off & (~prev_off | moved)
    span_id = np.cumsum(starts)
    spans: list[Span] = []
    for sid in np.unique(span_id[off]):
        rows = c.loc[off & (span_id == sid)]
        spans.append(
            Span(
                ticker=ticker,
                first=rows["day"].iloc[0],
                last=rows["day"].iloc[-1],
                rows=len(rows),
                ratio=max(0.0, float(rows["ratio"].median())),
            )
        )
    return spans


def _ex_date(s: Split) -> date:
    return s.ex_date


def _products(splits: Sequence[Split], after: date) -> list[tuple[Split, float, int]]:
    """Running products of the splits after `after`, in date order."""
    later = sorted((s for s in splits if s.ex_date > after and s.ratio > 0), key=_ex_date)
    out: list[tuple[Split, float, int]] = []
    factor = 1.0
    for n, s in enumerate(later, start=1):
        factor *= s.ratio
        out.append((s, factor, n))
    return out


def classify_span(span: Span, splits: Sequence[Split], params: VendorAuditParams) -> Span:
    """Name the side that lacks a split, if the splits after the span explain it.

    Walks the splits after `span.last` in date order, multiplying ratios,
    and stops at the first product within `split_match_tolerance` of the
    span's ratio (the stored rows lack them) or of its inverse (the vendor
    lacks them). A product near 1 decides nothing: a split and its reverse
    cancel, and noise cannot say which side moved.
    """
    if span.ratio <= 0:
        return span
    observed = log(span.ratio)
    tol = params.split_match_tolerance
    for s, factor, n in _products(splits, span.last):
        expected = log(factor)
        if abs(expected) <= tol:
            continue
        if abs(observed - expected) <= tol:
            kind = STORED_UNADJUSTED
        elif abs(observed + expected) <= tol:
            kind = VENDOR_UNADJUSTED
        else:
            continue
        return replace(
            span, kind=kind, split_ex_date=s.ex_date, split_factor=factor, splits_matched=n
        )
    return span


def _volume_step(c: pd.DataFrame, i: int, sessions: int) -> float | None:
    if "volume" not in c.columns:
        return None
    vol = c["volume"].astype(float)
    before = vol.iloc[max(0, i - sessions) : i]
    after = vol.iloc[i : i + sessions]
    b, a = before[before > 0].median(), after[after > 0].median()
    if not (b > 0 and a > 0):  # NaN from an empty side fails too
        return None
    return float(a / b)


def uncovered_seams(
    ticker: str, compared: pd.DataFrame, splits: Sequence[Split], params: VendorAuditParams
) -> list[Seam]:
    """One-day steps the vendor cannot vouch for, sized like a later split.

    A step between consecutive stored days is checked when the vendor has
    no usable row for the earlier one. It is a seam when its log size sits
    within `seam_match_tolerance` of a running product of the splits after
    the earlier day, ignoring products under `seam_min_log_ratio`.
    """
    c = compared.reset_index(drop=True)
    if len(c) < 2:
        return []
    usable = _usable(c).to_numpy()
    closes = c["stored"].to_numpy(dtype=float)
    before, after = closes[:-1], closes[1:]
    with np.errstate(divide="ignore", invalid="ignore"):
        observed = np.log(before / after)
    floor = params.seam_min_log_ratio - params.seam_match_tolerance
    candidate = (~usable[:-1]) & (before > 0) & (after > 0) & (np.abs(observed) >= floor)
    days = list(c["day"])
    seams: list[Seam] = []
    for k in map(int, np.flatnonzero(candidate)):
        for s, factor, n in _products(splits, days[k]):
            expected = log(factor)
            if abs(expected) < params.seam_min_log_ratio:
                continue
            if abs(observed[k] - expected) <= params.seam_match_tolerance:
                seams.append(
                    Seam(
                        ticker=ticker,
                        before=days[k],
                        after=days[k + 1],
                        close_before=float(before[k]),
                        close_after=float(after[k]),
                        split_ex_date=s.ex_date,
                        split_factor=factor,
                        splits_matched=n,
                        volume_step=_volume_step(c, k + 1, params.seam_volume_sessions),
                    )
                )
                break
    return seams


def needs_look(span: Span, params: VendorAuditParams) -> bool:
    """A stored row lacking a split always; the vendor's own gap never."""
    if span.kind == STORED_UNADJUSTED:
        return True
    if span.kind == VENDOR_UNADJUSTED:
        return False
    return span.rows >= params.min_unexplained_rows


@dataclass(frozen=True)
class HistoryWrite:
    """What a full-history fetch may write over one ticker's stored closes.

    `keep_before`: fetched rows dated before it stay unwritten and the
    stored rows stand, because the vendor lacks a split the stored rows
    apply (`kept`). None when it lacks none. `rewrites`: spans after that
    where writing the fetch changes the stored scale, the spans
    `needs_look` names. A write that changes the scale must cover the stored
    history it replaces, or it splices two scales (MSGS, 2026-11-23).
    """

    keep_before: date | None
    kept: tuple[Span, ...]
    rewrites: tuple[Span, ...]


def plan_history_write(
    ticker: str,
    stored: pd.DataFrame,
    fetched: pd.DataFrame,
    splits: Sequence[Split],
    params: VendorAuditParams,
) -> HistoryWrite:
    """Split a fetch's disagreements with the store into kept and rewritten.

    **The audit's own instrument, at write time** (2026-12-21). ADR 216
    never repairs toward the vendor, because two of the three tickers off
    on 2026-12-08 were the vendor's error. `cscan add-ticker` did exactly
    that: it upserted a whole fetched history, so EMBJ would take Yahoo's
    unadjusted 78.73 back over twenty years of correct closes.

    A span the vendor's missing split explains is kept up to that split's
    ex-date: every vendor row before it lacks the split, including rows the
    store has no counterpart for. LBRDA's 1.067 is decided here as well,
    from a run of rows at 0.9372, where one pair of closes across the
    ex-date could not separate it from a day's move.
    """
    compared = compare_closes(stored, fetched)
    spans = [classify_span(s, splits, params) for s in mismatch_spans(ticker, compared, params)]
    kept = tuple(s for s in spans if s.kind == VENDOR_UNADJUSTED)
    keep_before = max((s.split_ex_date for s in kept if s.split_ex_date), default=None)
    rewrites = tuple(
        s
        for s in spans
        if s.kind != VENDOR_UNADJUSTED
        and needs_look(s, params)
        and (keep_before is None or s.last >= keep_before)
    )
    return HistoryWrite(keep_before=keep_before, kept=kept, rewrites=rewrites)


def audit_ticker(
    ticker: str,
    stored: pd.DataFrame,
    vendor: pd.DataFrame,
    splits: Sequence[Split],
    params: VendorAuditParams,
) -> TickerAudit:
    """One ticker's counts, classified spans and seams."""
    compared = compare_closes(stored, vendor)
    covered = _covered(compared)
    off = int((np.abs(covered["ratio"].to_numpy(dtype=float) - 1.0) > params.close_tolerance).sum())
    spans = tuple(
        classify_span(s, splits, params) for s in mismatch_spans(ticker, compared, params)
    )
    return TickerAudit(
        ticker=ticker,
        stored_rows=len(compared),
        matched=len(covered) - off,
        off=off,
        uncovered=len(compared) - len(covered),
        spans=spans,
        seams=tuple(uncovered_seams(ticker, compared, splits, params)),
    )


# ---------------------------------------------------------------- reporting


def _all_spans(audits: Sequence[TickerAudit]) -> list[Span]:
    return [s for a in audits for s in a.spans]


def flagged(audits: Sequence[TickerAudit], params: VendorAuditParams) -> list[Span]:
    """Spans that need a look, largest first."""
    out = [s for s in _all_spans(audits) if needs_look(s, params)]
    return sorted(out, key=lambda s: (-s.rows, s.ticker, s.first))


def seams(audits: Sequence[TickerAudit]) -> list[Seam]:
    """Every seam; each needs a look."""
    return sorted((m for a in audits for m in a.seams), key=lambda m: (m.ticker, m.after))


def _vendor_side(audits: Sequence[TickerAudit]) -> list[Span]:
    return [s for s in _all_spans(audits) if s.kind == VENDOR_UNADJUSTED]


def _one_day(audits: Sequence[TickerAudit], params: VendorAuditParams) -> list[Span]:
    return [s for s in _all_spans(audits) if s.kind == UNEXPLAINED and not needs_look(s, params)]


def _not_served(audits: Sequence[TickerAudit]) -> list[str]:
    return sorted(a.ticker for a in audits if not a.vendor_served)


def _dates(s: Span) -> str:
    if s.first == s.last:
        return s.first.isoformat()
    return f"{s.first.isoformat()} to {s.last.isoformat()}"


def _splits_phrase(ex_date: date, factor: float, n: int) -> str:
    if n > 1:
        return f"{n} splits through {ex_date.isoformat()} (factor {factor:g})"
    return f"the {factor:g} split of {ex_date.isoformat()}"


def reading(s: Span) -> str:
    """What the span means, in words."""
    if s.kind == UNEXPLAINED or s.split_ex_date is None or s.split_factor is None:
        return "unexplained"
    who = "stored rows lack" if s.kind == STORED_UNADJUSTED else f"{VENDOR} lacks"
    return f"{who} {_splits_phrase(s.split_ex_date, s.split_factor, s.splits_matched)}"


def seam_reading(m: Seam) -> str:
    phrase = _splits_phrase(m.split_ex_date, m.split_factor, m.splits_matched)
    return f"rows through {m.before.isoformat()} lack {phrase}"


def describe(s: Span) -> str:
    """One log line for one span."""
    noun = "row" if s.rows == 1 else "rows"
    return f"{s.ticker} {_dates(s)}, {s.rows:,} {noun} at {s.ratio:.4f}: {reading(s)}"


def _volume(m: Seam) -> str:
    return "n/a" if m.volume_step is None else f"x{m.volume_step:.2f}"


def describe_seam(m: Seam) -> str:
    """One log line for one seam."""
    return (
        f"{m.ticker} seam {m.before.isoformat()} to {m.after.isoformat()}, "
        f"{m.close_before:.4f} then {m.close_after:.4f} (step {m.step:.4f}, "
        f"volume {_volume(m)}): {seam_reading(m)}"
    )


def _short(s: Span) -> str:
    return f"{s.ticker} {s.first.isoformat()}..{s.last.isoformat()} x{s.ratio:.4f}"


def _short_seam(m: Seam) -> str:
    return f"{m.ticker} seam {m.after.isoformat()} x{m.step:.4f}"


def finding_lines(audits: Sequence[TickerAudit], params: VendorAuditParams) -> list[str]:
    """One line per finding that needs a look: spans, then seams."""
    return [describe(s) for s in flagged(audits, params)] + [
        describe_seam(m) for m in seams(audits)
    ]


def summarize(audits: Sequence[TickerAudit], params: VendorAuditParams) -> str:
    """The `runs.notes` line: what needs a look first, then the counts."""
    names = [_short(s) for s in flagged(audits, params)] + [_short_seam(m) for m in seams(audits)]
    if names:
        more = len(names) - params.notes_limit
        head = f"{len(names)} finding(s) need a look: " + ", ".join(names[: params.notes_limit])
        head += f" +{more} more" if more > 0 else ""
    else:
        head = "0 findings need a look"
    vendor = _vendor_side(audits)
    vendor_names = ", ".join(sorted({s.ticker for s in vendor}))
    stored = sum(a.stored_rows for a in audits)
    matched = sum(a.matched for a in audits)
    off = sum(a.off for a in audits)
    uncovered = sum(a.uncovered for a in audits)
    parts = [
        head,
        f"vendor side {len(vendor)}" + (f" ({vendor_names})" if vendor else ""),
        f"one-day {len(_one_day(audits, params))}",
        f"not served {len(_not_served(audits))} ticker(s)",
        f"{len(audits)} tickers, {stored:,} closes: {matched:,} match, {off:,} off, "
        f"{uncovered:,} without a vendor row",
    ]
    return "; ".join(parts)


def row_coverage(audits: Sequence[TickerAudit]) -> float:
    """Share of stored closes the vendor answered."""
    stored = sum(a.stored_rows for a in audits)
    if stored == 0:
        return 0.0
    return sum(a.matched + a.off for a in audits) / stored


def _table(spans: Sequence[Span]) -> list[str]:
    if not spans:
        return ["None."]
    lines = [
        f"| ticker | first | last | rows | stored/{VENDOR} | reading |",
        "|---|---|---|---|---|---|",
    ]
    for s in spans:
        lines.append(
            f"| {s.ticker} | {s.first.isoformat()} | {s.last.isoformat()} | {s.rows:,} "
            f"| {s.ratio:.4f} | {reading(s)} |"
        )
    return lines


def _seam_table(found: Sequence[Seam]) -> list[str]:
    if not found:
        return ["None."]
    lines = [
        "| ticker | before | after | close before | close after | step | volume | reading |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for m in found:
        lines.append(
            f"| {m.ticker} | {m.before.isoformat()} | {m.after.isoformat()} "
            f"| {m.close_before:.4f} | {m.close_after:.4f} | {m.step:.4f} | {_volume(m)} "
            f"| {seam_reading(m)} |"
        )
    return lines


def render_report(audits: Sequence[TickerAudit], as_of: date, params: VendorAuditParams) -> str:
    """The markdown report, sections in order of urgency."""
    look = flagged(audits, params)
    found = seams(audits)
    vendor = sorted(_vendor_side(audits), key=lambda s: (s.ticker, s.first))
    one_day = sorted(_one_day(audits, params), key=lambda s: (s.ticker, s.first))
    missing = _not_served(audits)
    stored = sum(a.stored_rows for a in audits)
    lines = [
        f"# Vendor audit {as_of.isoformat()}",
        "",
        f"Every stored daily close for {len(audits):,} tickers against {VENDOR}'s current "
        f"series, fetched {as_of.isoformat()} (ADR 216). Report only: nothing here changed "
        "a row. A repair is a reviewed hand step with a ledger row (OPERATIONS.md).",
        "",
        "| | rows |",
        "|---|---|",
        f"| stored closes | {stored:,} |",
        f"| within {params.close_tolerance:.0%} of {VENDOR} | {sum(a.matched for a in audits):,} |",
        f"| more than {params.close_tolerance:.0%} off | {sum(a.off for a in audits):,} |",
        f"| {VENDOR} has no row | {sum(a.uncovered for a in audits):,} |",
        "",
        f"## Spans that need a look ({len(look)})",
        "",
        "Stored rows that lack a split, and unexplained differences of "
        f"{params.min_unexplained_rows} days or more.",
        "",
        *_table(look),
        "",
        f"## Seams in rows {VENDOR} does not serve ({len(found)})",
        "",
        f"A one-day step the size of a split recorded on or after it, where {VENDOR} "
        "has no row to compare.",
        "",
        *_seam_table(found),
        "",
        f"## {VENDOR}'s side ({len(vendor)})",
        "",
        f"{VENDOR} lacks a split the stored rows apply. The stored series is the correct one.",
        "",
        *_table(vendor),
        "",
        f"## One-day differences ({len(one_day)})",
        "",
        *_table(one_day),
        "",
        f"## Not served by {VENDOR} ({len(missing)})",
        "",
        ", ".join(missing) if missing else "None.",
        "",
    ]
    return "\n".join(lines)
