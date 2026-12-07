"""The `cell_stats` writer (Session 12.3 and 12.4, DESIGN §6.7-§6.11).

Session 11 built the statistical machinery and proved it on synthetic data.
This module points it at real events.

`core/cells.py` owns the grid and the identifier, `core/stats.py` owns the
formulas, `core/baselines.py` owns the baseline arithmetic. What lives here
is the part that has to be right about *which rows*: the five consumer
rules the session brief lists are all silent-wrong-number failures, none of
which raises anything.

**The event population.** ADR 102's published table was measured on
`is_cluster_head AND entry_kind = 'next_open'`, with a closed forward
window. Neither filter is stated in the ADR, both were recovered by
measurement on 2026-08-11, and both are load-bearing: dropping the
cluster-head filter multiplies every `n` by roughly four, and dropping the
entry-kind filter multiplies it by four again. `GRID_ENTRY_KIND` and
`GRID_CLUSTER_HEADS_ONLY` below are those filters, named so a future
reader does not have to re-derive them.

**ADR 209 drops the head filter here.** Every fire enters the cell, and the
interval comes from a two-way cluster-robust variance (calendar month x
`cluster_id`) on the hit flags, widened by a placebo-measured inflation
factor per scope. `n_eff` is derived from that variance, `p (1 - p) / V`.
`benchmarks` keeps the head filter through `GRID_CLUSTER_HEADS_ONLY`, by
decision (ADR 209, amended 2026-12-03): its arms trade, and every fire
would pyramid.

**`p_hit` and the baseline are the same quantity.** Both are
`P(signed return over the horizon >= target)`, measured on the event's own
side. The `p_touch_*` columns are a different question — did the price
*ever* reach the target intraday — and they are reported alongside rather
than substituted, because `edge = p_hit - baseline` is only meaningful
when the two terms measure the same event.
"""

from __future__ import annotations

import dataclasses
import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import norm
from sqlalchemy import Engine, text

from capitalscan.core.baselines import event_weighted_baseline
from capitalscan.core.cells import (
    CellSpec,
    cell_id_for,
    dd_bucket_labels,
    headline_grid,
    holdout_era,
    reported_eras,
    suppression_reason,
)
from capitalscan.core.config import (
    BaselineParams,
    Config,
    ReportingParams,
    SplitParams,
    StatsParams,
    VarianceParams,
)
from capitalscan.core.stats import (
    benjamini_hochberg,
    effective_sample_size,
    rho_bar_for_correction,
)
from capitalscan.core.variance import (
    cluster_robust_variance,
    inflate,
    month_block,
    one_sided_p_from_edge,
    robust_n_eff,
    wald_interval,
)
from capitalscan.research.baselines import attach_event_baselines

logger = logging.getLogger(__name__)

# ADR 102's measured population. See the module docstring.
GRID_ENTRY_KIND = "next_open"
# `benchmarks` measures cluster heads only, by decision (ADR 209, amended
# 2026-12-03): an arm trades its entries, and every fire would pyramid into
# a ticker the arm already holds.
GRID_CLUSTER_HEADS_ONLY = True
# The split `run_cell_stats` refuses unless spent deliberately (ADR 214).
HOLDOUT = "holdout"
# ADR 209: `cell_stats` counts every fire. The month x cluster variance
# carries the dependence the head filter used to approximate, so the filter
# would only discard observations.
CELL_STATS_CLUSTER_HEADS_ONLY = False

# Stored on every row, so a reader can tell which estimator built the
# interval (ADR 209). Null on rows written before it.
VARIANCE_METHOD = "cgm_month_cluster"

# `next_open` enters one bar after the signal, so a closed forward window
# needs `entry_offset + max_hold_days` bars. Derived rather than written
# down, since `max_hold_days` is sweepable.
NEXT_OPEN_ENTRY_OFFSET = 1

CELL_STATS_COLUMNS = [
    "cell_id",
    "run_id",
    "config_hash",
    "signal_type",
    "dd_bucket",
    "signal_strength",
    "side",
    "entry_kind",
    "split_key",
    "era",
    "horizon_days",
    "target_pct",
    "n_events",
    "n_eff",
    "n_tickers",
    "mean_cofire",
    "p_hit",
    "baseline_empirical",
    "baseline_parametric",
    "edge",
    "ci_low",
    "ci_high",
    "p_value_randomization",
    "p_value_parametric",
    "q_value",
    "mean_ret",
    "median_ret",
    "ret_p25",
    "ret_p75",
    "mean_mfe",
    "mean_mae",
    "median_time_to_mfe",
    "capture_ratio",
    "p_touch_2pct",
    "p_touch_3pct",
    "p_touch_5pct",
    "p_touch_10pct",
    "median_day_touch_5pct",
    "exit_mix",
    "earnings_frac",
    "suppressed",
    "suppress_reason",
    "variance_method",
    "n_time_blocks",
    "n_clusters",
    "se_inflation",
    "computed_at",
    "git_sha",
]

# Nulled on a suppressed cell. Counts are deliberately absent: `n_events`
# and `n_eff` are how a reader sees *why* it suppressed.
RENDERED_COLUMNS = ("p_hit", "edge", "ci_low", "ci_high", "p_value_parametric", "q_value")


@dataclass(frozen=True)
class SelectionReport:
    """What `select_grid_events` dropped, so the exclusions are stated
    rather than silent (12.2 acceptance)."""

    n_in: int
    n_out: int
    excluded_null_dd: int
    excluded_deep_dd: int
    excluded_open_window: int

    def summary(self) -> str:
        return (
            f"grid selection: {self.n_in} -> {self.n_out} events; "
            f"excluded {self.excluded_null_dd} null dd_bucket, "
            f"{self.excluded_deep_dd} deep dd_bucket (ADR 101), "
            f"{self.excluded_open_window} open forward window"
        )


def min_fwd_window_for(cfg: Config) -> int:
    """The forward-window floor an event must clear to carry final labels."""
    return NEXT_OPEN_ENTRY_OFFSET + cfg.exits.max_hold_days


def select_grid_events(
    events: pd.DataFrame,
    sp: StatsParams,
    min_fwd_window: int | None = None,
) -> tuple[pd.DataFrame, SelectionReport]:
    """The event population the headline grid is computed over.

    Three exclusions, all counted:

    - **Null `dd_bucket`.** `cell_key()` coalesces null to `'all'`, so an
      unfiltered null does not drop out — it merges into an aggregate cell
      and moves that cell's `n` without appearing anywhere.
    - **`20-35` and `35+`.** Permanently suppressed per ADR 101. Still
      detected, stored, and visible to the model layer.
    - **Open forward windows.** An event whose forward window has not
      closed carries frozen labels. Today's live events are exactly this.
    """
    n_in = int(len(events))
    headline = set(dd_bucket_labels(sp)[:2])

    null_dd = events["dd_bucket"].isna()
    deep_dd = ~null_dd & ~events["dd_bucket"].isin(headline)
    kept = events.loc[~null_dd & ~deep_dd]

    open_window = 0
    if min_fwd_window is not None:
        window = pd.to_numeric(kept["fwd_window_days"], errors="coerce")
        closed = window >= min_fwd_window
        open_window = int((~closed).sum())
        kept = kept.loc[closed]

    report = SelectionReport(
        n_in=n_in,
        n_out=int(len(kept)),
        excluded_null_dd=int(null_dd.sum()),
        excluded_deep_dd=int(deep_dd.sum()),
        excluded_open_window=open_window,
    )
    return kept.reset_index(drop=True), report


def pooled_rho(events: pd.DataFrame, rho_era: pd.DataFrame) -> float:
    """The cell's `rho_bar`, weighted by each era's **event count**.

    ADR 102's table pools across the three train eras this way. A plain
    mean over the `rho_era` rows weights a 300-event era the same as a
    140,000-event one and lands in the wrong place by enough to move
    `n_eff`.

    A missing `rho_era` row raises. Defaulting it to zero would set the
    correction to nothing and hand back `n_eff == n`, which is precisely
    the overstatement ADR 098 exists to prevent.
    """
    lookup = dict(zip(rho_era["era"], pd.to_numeric(rho_era["rho_empirical"])))
    counts = events["era"].value_counts(dropna=False)
    missing = [era for era in counts.index if era not in lookup]
    if missing:
        raise ValueError(f"no rho_era row for era(s) {sorted(map(str, missing))}")
    weighted = sum(lookup[era] * count for era, count in counts.items())
    return float(weighted / counts.sum())


def cell_n_eff(events: pd.DataFrame, rho_era: pd.DataFrame) -> tuple[float, float, float]:
    """`(k_bar, rho_bar, n_eff)` for one cell.

    `rho_bar` is clamped at zero at the point of use, never in storage
    (`rho_bar_for_correction`), so the raw measurement stays visible in
    `rho_era` while the correction stays in the safe direction.
    """
    n = int(len(events))
    k_bar = float(pd.to_numeric(events["cofire_count"], errors="coerce").mean())
    rho_bar = rho_bar_for_correction(pooled_rho(events, rho_era))
    return k_bar, rho_bar, effective_sample_size(n, k_bar, rho_bar)


def hit_flags(events: pd.DataFrame, target: float, horizon_days: int = 5) -> pd.Series:
    """Per-event hit at `target`, on the event's own side.

    A long hits when the price rises to the target; a short hits when it
    falls to it. `path_labels` builds `touched_*` from `reach["favorable"]`
    for the same reason. Comparing a short cell against an unsigned return
    would report its edge with the sign reversed, and every number in the
    row would still look plausible.

    Null forward returns stay null rather than counting as misses
    (invariant 4): a miss is a measurement, a null is the absence of one.
    """
    sides = set(events["side"].dropna().unique())
    if len(sides) > 1:
        raise ValueError(f"hit_flags needs a single-sided cell, got side values {sorted(sides)}")
    direction = -1.0 if sides == {"short"} else 1.0

    returns = pd.to_numeric(events[f"fwd_ret_{horizon_days}d"], errors="coerce") * direction
    flags = returns >= target
    return flags.where(returns.notna())


def cell_exit_mix(events: pd.DataFrame) -> dict[str, float]:
    """Fraction of the cell's exits by reason, summing to 1.

    Describes the signal **under a specific exit policy** (ADR 100): it
    reads `events.exit_reason`, which the backtest writes from
    `ExitParams`, so moving the stop changes this while the signal is
    unchanged. Comparable across cells only within one `config_hash`.

    Absent reasons are omitted rather than zeroed, so the keys say which
    exits actually occurred.

    Ordered by descending share, then by name. `value_counts` does not
    order ties stably, and two runs over identical data produced `timeout`
    and `stop` in different orders where both landed on 0.3125. Nothing
    stored was affected — `jsonb` normalizes key order — but a frame that
    differs run to run makes the determinism check report a difference that
    is not one.
    """
    counts = events["exit_reason"].dropna().value_counts()
    if counts.empty:
        return {}
    total = counts.sum()
    ordered = sorted(counts.items(), key=lambda item: (-item[1], str(item[0])))
    return {str(reason): float(count / total) for reason, count in ordered}


def _fraction_true(series: pd.Series) -> float | None:
    values = series.dropna()
    if values.empty:
        return None
    return float(values.astype(bool).mean())


def _median_touch_day(events: pd.DataFrame, suffix: str) -> float | None:
    """Median first-touch day among events that actually touched.

    `touched_*` and `day_touched_*` are read as a pair, always. The first
    is two-valued and the second three-valued, and they disagree about
    what null means: a null `day_touched_*` on a `touched_* = False` event
    means "never reached", not "reached on an unknown day".
    """
    touched = events[f"touched_{suffix}"].fillna(False).astype(bool)
    days = pd.to_numeric(events.loc[touched, f"day_touched_{suffix}"], errors="coerce").dropna()
    if days.empty:
        return None
    return float(days.median())


def _numeric_or_none(series: pd.Series, func: str, *args) -> float | None:
    values = pd.to_numeric(series, errors="coerce").dropna()
    if values.empty:
        return None
    return float(getattr(values, func)(*args))


def _baseline_for(
    events: pd.DataFrame,
    baselines: pd.DataFrame | None,
    target: float,
    column: str,
) -> tuple[float | None, int]:
    """The cell's event-weighted baseline and its null count."""
    if baselines is None or baselines.empty:
        return None, int(len(events))
    joined = attach_event_baselines(events, baselines, target)
    value, _, n_null = event_weighted_baseline(joined[column])
    return value, n_null


def compute_grid(
    events: pd.DataFrame,
    rho_era: pd.DataFrame | None,
    cfg: Config,
    *,
    specs: tuple[CellSpec, ...] | None = None,
    baselines: dict[int, pd.DataFrame] | None = None,
    bp: BaselineParams | None = None,
    era: str | None = None,
    inflation: float = 1.0,
    vp: VarianceParams | None = None,
    run_id: str = "",
    config_hash: str = "",
    git_sha: str = "",
) -> pd.DataFrame:
    """One row per (cell, ladder target), in `cell_stats` column order.

    `era` is null for the headline rows, which are pooled across eras (ADR
    103). 12.4's descriptive era rows call this once per era with `era`
    supplied; those rows carry no `q_value` and enter no test family.

    `baselines` maps direction (`1` long, `-1` short) to a ticker-year
    baseline frame. Omitted, the baseline columns come back null and the
    cell still reports its counts and distribution — a partial row is
    visible, a fabricated baseline is not.

    `inflation` is the scope's placebo factor (ADR 209): it multiplies the
    standard error, so the variance by its square. `rho_era` no longer
    enters any row since ADR 209 retired ADR 098's correction here; the
    parameter stays so older research scripts still call this unchanged.

    `vp.ci_level` sets the interval's coverage; the z critical value is
    derived here rather than written down (invariant 9).
    """
    del rho_era
    bp = bp or BaselineParams()
    z = ci_z(vp or VarianceParams())
    sp = cfg.stats
    # ADR 103. Era 2024+ *is* the holdout split, so a headline cell for it
    # reports on holdout. Refused here rather than left to the caller's
    # `eras` argument: an exclusion that lives only in a call site is one
    # nothing can test and nothing catches when it moves.
    if era is not None and era == holdout_era(sp, cfg.splits):
        raise ValueError(
            f"era {era!r} is the holdout split and may not be reported as a cell (ADR 103)"
        )
    specs = specs if specs is not None else headline_grid(sp)
    horizon = bp.horizon_days
    computed_at = datetime.now(UTC)

    entry_kind = _single_value(events, "entry_kind", GRID_ENTRY_KIND)
    split_key = _single_value(events, "split_key", "train")
    events = _drop_null_clusters(events)

    rows: list[dict[str, Any]] = []
    for spec in specs:
        cell_events = events.loc[
            (events["side"] == spec.side)
            & (events["signal_type"] == spec.signal_type)
            & (events["dd_bucket"] == spec.dd_bucket)
        ]
        if era is not None:
            cell_events = cell_events.loc[cell_events["era"] == era]

        for target in sp.reach_targets:
            rows.append(
                _cell_row(
                    cell_events,
                    spec,
                    target=float(target),
                    horizon=horizon,
                    inflation=float(inflation),
                    z=z,
                    sp=sp,
                    baselines=baselines,
                    era=era,
                    entry_kind=entry_kind,
                    split_key=split_key,
                    run_id=run_id,
                    config_hash=config_hash,
                    git_sha=git_sha,
                    computed_at=computed_at,
                )
            )

    frame = pd.DataFrame(rows, columns=CELL_STATS_COLUMNS)
    return apply_benjamini_hochberg(frame, sp)


def ci_z(vp: VarianceParams) -> float:
    """Two-sided z critical value for `vp.ci_level`: 1.96 at 0.95."""
    return float(norm.ppf(1.0 - (1.0 - vp.ci_level) / 2.0))


def _drop_null_clusters(events: pd.DataFrame) -> pd.DataFrame:
    """Fires with a null `cluster_id`, dropped and counted (invariant 4).

    `astype(str)` would turn every null into one cluster named `"nan"` and
    pool unrelated fires into it, which narrows nothing visibly and
    misstates the variance.
    """
    if "cluster_id" not in events.columns:
        raise ValueError("cell events need cluster_id for the ADR 209 variance")
    null = events["cluster_id"].isna()
    if null.any():
        logger.warning("cell_stats: dropped %d fires with a null cluster_id", int(null.sum()))
        return events.loc[~null]
    return events


def _single_value(events: pd.DataFrame, column: str, fallback: str) -> str:
    if column not in events.columns or events.empty:
        return fallback
    values = events[column].dropna().unique()
    if len(values) > 1:
        raise ValueError(f"expected one {column} across the grid, got {sorted(map(str, values))}")
    return str(values[0]) if len(values) else fallback


def _cell_row(
    cell_events: pd.DataFrame,
    spec: CellSpec,
    *,
    target: float,
    horizon: int,
    inflation: float,
    z: float,
    sp: StatsParams,
    baselines: dict[int, pd.DataFrame] | None,
    era: str | None,
    entry_kind: str,
    split_key: str,
    run_id: str,
    config_hash: str,
    git_sha: str,
    computed_at: datetime,
) -> dict[str, Any]:
    n = int(len(cell_events))
    row: dict[str, Any] = {
        "cell_id": cell_id_for(
            spec,
            entry_kind=entry_kind,
            split_key=split_key,
            horizon_days=horizon,
            target_pct=target,
            era=era,
        ),
        "run_id": run_id,
        "config_hash": config_hash,
        "signal_type": spec.signal_type,
        "dd_bucket": spec.dd_bucket,
        "signal_strength": None,  # ADR 102 removed it as a dimension
        "side": spec.side,
        "entry_kind": entry_kind,
        "split_key": split_key,
        "era": era,
        "horizon_days": horizon,
        "target_pct": target,
        "n_events": n,
        "p_value_randomization": None,  # Session 13's 200 replications
        "variance_method": VARIANCE_METHOD,
        "se_inflation": inflation,
        "computed_at": computed_at,
        "git_sha": git_sha,
    }

    if n == 0:
        row.update(
            {col: None for col in CELL_STATS_COLUMNS if col not in row},
            n_eff=0.0,
            n_tickers=0,
            n_time_blocks=0,
            n_clusters=0,
            suppressed=True,
            suppress_reason="no events in cell",
        )
        return row

    # ADR 209. The variance runs over the fires with a measured outcome;
    # a null flag is the absence of a measurement, not a miss (invariant 4).
    flags = hit_flags(cell_events, target, horizon)
    resolved = cell_events.loc[flags.notna()]
    y = flags.dropna().astype("float64").to_numpy()
    p_hit: float | None = float(y.mean()) if len(y) else None

    reason: str | None
    n_eff = 0.0
    v = 0.0
    n_blocks = 0
    n_clusters = 0
    if p_hit is None:
        reason = "no resolved outcomes in cell"
    else:
        block = month_block(resolved["signal_date"])
        cluster = pd.factorize(resolved["cluster_id"].astype(str))[0].astype(np.int64)
        n_blocks = int(np.unique(block).size)
        n_clusters = int(np.unique(cluster).size)
        v = inflate(cluster_robust_variance(y, block, cluster)[0], inflation)
        robust = robust_n_eff(p_hit, v)
        if robust is None:
            if p_hit >= 1.0:
                reason = "no variance: every fire hit"
            elif p_hit <= 0.0:
                reason = "no variance: every fire missed"
            else:
                reason = "no variance: one month and one cluster"
        else:
            n_eff = float(robust)
            reason = suppression_reason(n_eff, sp)

    direction = -1 if spec.side == "short" else 1
    baseline_frame = (baselines or {}).get(direction)
    baseline_empirical, _ = _baseline_for(cell_events, baseline_frame, target, "baseline_empirical")
    baseline_parametric, _ = _baseline_for(
        cell_events, baseline_frame, target, "baseline_parametric"
    )

    row.update(
        {
            "n_eff": n_eff,
            "n_tickers": int(cell_events["ticker"].nunique()),
            # A diagnostic since ADR 209: no interval reads it.
            "mean_cofire": float(
                pd.to_numeric(cell_events["cofire_count"], errors="coerce").mean()
            ),
            "n_time_blocks": n_blocks,
            "n_clusters": n_clusters,
            "baseline_empirical": baseline_empirical,
            "baseline_parametric": baseline_parametric,
            "mean_ret": _numeric_or_none(cell_events["net_ret"], "mean"),
            "median_ret": _numeric_or_none(cell_events["net_ret"], "median"),
            "ret_p25": _numeric_or_none(cell_events["net_ret"], "quantile", 0.25),
            "ret_p75": _numeric_or_none(cell_events["net_ret"], "quantile", 0.75),
            "mean_mfe": _numeric_or_none(cell_events["mfe"], "mean"),
            "mean_mae": _numeric_or_none(cell_events["mae"], "mean"),
            "median_time_to_mfe": _numeric_or_none(cell_events["time_to_mfe"], "median"),
            "capture_ratio": _numeric_or_none(cell_events["capture_ratio"], "mean"),
            "p_touch_2pct": _fraction_true(cell_events["touched_2pct"]),
            "p_touch_3pct": _fraction_true(cell_events["touched_3pct"]),
            "p_touch_5pct": _fraction_true(cell_events["touched_5pct"]),
            "p_touch_10pct": _fraction_true(cell_events["touched_10pct"]),
            "median_day_touch_5pct": _median_touch_day(cell_events, "5pct"),
            "exit_mix": cell_exit_mix(cell_events),
            "earnings_frac": _fraction_true(cell_events["earnings_in_window"]),
            "suppressed": reason is not None,
            "suppress_reason": reason,
        }
    )

    if reason is not None or p_hit is None:
        # No number renders on a suppressed cell. The counts above stay,
        # because they are the explanation.
        row.update({col: None for col in RENDERED_COLUMNS})
        return row

    edge = None if baseline_empirical is None else p_hit - baseline_empirical
    # The interval is on the hit rate; the test is on the edge (below).
    ci_low, ci_high = wald_interval(p_hit, v, z)

    row.update(
        {
            "p_hit": p_hit,
            "edge": edge,
            "ci_low": ci_low,
            "ci_high": ci_high,
            "p_value_parametric": _edge_p_value(
                resolved, baseline_frame, target, horizon, inflation
            ),
            "q_value": None,  # filled by the family-wide correction
        }
    )
    return row


def _edge_p_value(
    resolved: pd.DataFrame,
    baseline_frame: pd.DataFrame | None,
    target: float,
    horizon: int,
    inflation: float,
) -> float | None:
    """One-sided p-value on the per-event edge `d_i = hit_i - baseline_i`.

    This is the test the placebo calibrated (ADR 209,
    `placebo_estimators.py`): the variance is the month x cluster variance
    of `mean(d)` itself, inflated by the scope's factor. Testing `p_hit`
    against the baseline's binomial SE on `n_eff` would read
    `V b (1 - b) / p (1 - p)` instead of `V` and run liberal when `p > b`.

    Each event uses its own ticker-year `baseline_empirical`. Events whose
    baseline is null drop out of this test only (invariant 4). So the two
    numbers cover different populations when any baseline is null: the
    stored `edge` is `p_hit` over every resolved fire minus the cell's
    event-weighted baseline, while this test reads only the fires with a
    non-null baseline. The p-value does not test the stored `edge` exactly.
    """
    if baseline_frame is None or baseline_frame.empty or resolved.empty:
        return None
    joined = attach_event_baselines(resolved, baseline_frame, target)
    base = pd.to_numeric(joined["baseline_empirical"], errors="coerce")
    joined = joined.loc[base.notna()]
    if joined.empty:
        return None
    y = hit_flags(joined, target, horizon).astype("float64").to_numpy()
    d = y - base.loc[joined.index].to_numpy(dtype="float64")
    block = month_block(joined["signal_date"])
    cluster = pd.factorize(joined["cluster_id"].astype(str))[0].astype(np.int64)
    v_d = inflate(cluster_robust_variance(d, block, cluster)[0], inflation)
    return one_sided_p_from_edge(float(d.mean()), v_d)


def apply_benjamini_hochberg(rows: pd.DataFrame, sp: StatsParams) -> pd.DataFrame:
    """FDR correction over DESIGN §6.8's family, and nothing else.

    The family is every **pooled, unsuppressed** headline cell-target with a
    p-value, across every ladder target for one config. Its size follows
    the grid and the suppressions, so no count is fixed here.

    Two exclusions matter and both are correctness, not taste. Suppressed
    cells stay out because including them inflates `m` and weakens every
    q-value in the family. Era and breadth rows stay out because they are
    descriptive splits on cells already tested (ADR 103, ADR 099); folding
    them in would quadruple `m` to buy nothing.
    """
    out = rows.copy()
    if "q_value" not in out.columns:
        out["q_value"] = None
    if out.empty:
        return out

    in_family = (
        out["p_value_parametric"].notna()
        & ~out["suppressed"].fillna(False).astype(bool)
        & out["era"].isna()
    )
    if not in_family.any():
        out.loc[:, "q_value"] = np.nan
        return out

    p_values = out.loc[in_family, "p_value_parametric"].to_numpy(dtype="float64")
    _, q_values = benjamini_hochberg(p_values, alpha=sp.fdr_alpha)

    out["q_value"] = np.nan
    out.loc[in_family, "q_value"] = q_values
    return out


# ============ 12.4 descriptive reporting ============


def quarter_universe_size(events: pd.DataFrame) -> pd.Series:
    """Distinct tickers with any event, per calendar quarter.

    ADR 104's breadth denominator. ADR 099 originally specified the *trade*
    universe (~62 names per quarter) while `events.cofire_count` counts
    co-firing names across the **train** universe of up to 750. Numerator
    and denominator came from different populations, so the ratio could
    exceed 1, and events in quarters with too few `in_trade` names dropped
    out entirely — 1,531 of them.
    """
    quarters = pd.PeriodIndex(pd.to_datetime(events["signal_date"]), freq="Q")
    return events.groupby(quarters)["ticker"].nunique()


def breadth_ratio(events: pd.DataFrame) -> pd.Series:
    """Per-event breadth: `cofire_count` over that quarter's universe size.

    A genuine fraction in [0, 1]. Null `cofire_count` propagates rather
    than becoming zero, which would read as "fired alone".
    """
    quarters = pd.PeriodIndex(pd.to_datetime(events["signal_date"]), freq="Q")
    sizes = quarter_universe_size(events)
    denominator = pd.Series(quarters.map(dict(sizes)), index=events.index, dtype="float64")
    numerator = pd.to_numeric(events["cofire_count"], errors="coerce")
    return numerator / denominator


def assign_breadth_tercile(events: pd.DataFrame, rp: ReportingParams) -> pd.DataFrame:
    """Label each event `low`, `mid`, or `high` breadth, cut **within era**.

    A pooled cut would load one era into one bucket and end up measuring
    the era rather than the breadth: 2010-2014 fires at `k_bar` near 64
    against 12 to 38 elsewhere.
    """
    out = events.copy()
    out["breadth"] = breadth_ratio(out)
    out["breadth_tercile"] = pd.Series(pd.NA, index=out.index, dtype="object")
    for _, group in out.groupby("era", dropna=False):
        values = group["breadth"]
        if values.notna().sum() < rp.breadth_quantiles:
            continue
        # `duplicates="drop"` rather than a rank-based cut: ties are real
        # here (a quarter's events share a denominator), and splitting
        # identical breadth values across buckets to force equal sizes
        # would put two indistinguishable events in different terciles.
        # An era degenerate enough to collapse bins gets fewer buckets,
        # named for what they are, rather than a silent relabelling.
        binned = pd.qcut(values, rp.breadth_quantiles, duplicates="drop")
        out.loc[group.index, "breadth_tercile"] = binned.cat.rename_categories(
            _tercile_labels(len(binned.cat.categories))
        ).astype(object)
    return out


def _tercile_labels(n_bins: int) -> list[str]:
    if n_bins == 3:
        return ["low", "mid", "high"]
    return [f"q{i + 1}" for i in range(n_bins)]


def ticker_concentration(events: pd.DataFrame) -> tuple[str | None, float | None]:
    """The cell's largest single-ticker contributor and its share.

    A cell where one ticker supplies 40% of events is a statement about
    that ticker (DESIGN §6.7). Above `ReportingParams.max_ticker_share`
    the cell is reported with and without it.
    """
    counts = events["ticker"].dropna().value_counts()
    if counts.empty:
        return None, None
    return str(counts.index[0]), float(counts.iloc[0] / counts.sum())


# ============ database IO ============


def load_grid_events(
    engine: Engine,
    config_hash: str,
    split_key: str = "train",
    *,
    entry_kind: str = GRID_ENTRY_KIND,
    cluster_heads_only: bool = GRID_CLUSTER_HEADS_ONLY,
) -> pd.DataFrame:
    """Events for one config and split, in ADR 102's measured population.

    Reads labels from `events`, never from `path` — `path.terminal` is a
    different quantity by design (the label source contract in `BUILD.md`).
    """
    sql = [
        "SELECT ticker, signal_date, signal_type, side, dd_bucket, era, split_key,",
        "       entry_kind, is_cluster_head, cluster_id, fwd_window_days, cofire_count,",
        "       fwd_ret_1d, fwd_ret_2d, fwd_ret_3d, fwd_ret_5d, fwd_ret_10d,",
        "       net_ret, gross_ret, mfe, mae, time_to_mfe, capture_ratio, exit_reason,",
        "       earnings_in_window, touched_2pct, day_touched_2pct, touched_3pct,",
        "       day_touched_3pct, touched_5pct, day_touched_5pct, touched_10pct,",
        "       day_touched_10pct",
        "FROM events WHERE config_hash = :config_hash AND split_key = :split_key "
        # ADR 122. Detection stopped filtering on trade-universe
        # membership and started recording it, so the cell population is
        # only unchanged while this predicate is here. Without it every
        # measured cell silently widens by roughly 4.4x on the next
        # `cscan stats cells`, and nothing about the output would look
        # wrong.
        "AND in_trade",
        "AND entry_kind = :entry_kind",
    ]
    if cluster_heads_only:
        sql.append("AND is_cluster_head")
    with engine.connect() as conn:
        frame = pd.read_sql(
            text(" ".join(sql)),
            conn,
            params={
                "config_hash": config_hash,
                "split_key": split_key,
                "entry_kind": entry_kind,
            },
        )
    return frame


def load_rho_era(engine: Engine, config_hash: str) -> pd.DataFrame:
    with engine.connect() as conn:
        return pd.read_sql(
            text("SELECT era, rho_empirical FROM rho_era WHERE config_hash = :config_hash"),
            conn,
            params={"config_hash": config_hash},
        )


def write_cell_stats(engine: Engine, rows: pd.DataFrame) -> int:
    """Upsert on `(cell_id, config_hash)` — ADR 096's composite key.

    A second `config_hash` adds rows rather than replacing the first's,
    which is what the composite key was for and what makes eighteen swept
    configs comparable without re-running Phase 4 per config.

    `arm` is not written here. The column arrives in 12.5 with
    `DEFAULT 'signal'`, which is the correct value for every row this
    module produces (ADR 105); writing it before the migration would fail,
    and writing it conditionally would hide a missing migration.
    """
    if rows.empty:
        return 0

    payload = rows.copy()
    payload["exit_mix"] = payload["exit_mix"].map(
        lambda value: json.dumps(value) if isinstance(value, dict) else None
    )
    payload = payload.replace({np.nan: None})

    columns = [c for c in CELL_STATS_COLUMNS if c in payload.columns]
    placeholders = ", ".join(f":{c}" for c in columns)
    updates = ", ".join(
        f"{c} = EXCLUDED.{c}" for c in columns if c not in ("cell_id", "config_hash")
    )
    statement = text(
        f"INSERT INTO cell_stats ({', '.join(columns)}) VALUES ({placeholders}) "
        f"ON CONFLICT (cell_id, config_hash) DO UPDATE SET {updates}"
    )

    records = payload[columns].to_dict(orient="records")
    with engine.begin() as conn:
        conn.execute(
            statement,
            [{str(k): _as_param(v) for k, v in record.items()} for record in records],
        )
    return len(records)


@dataclass(frozen=True)
class CellStatsRunReport:
    """What one `run_cell_stats` call measured and wrote."""

    config_hash: str
    split_key: str
    run_id: str
    selection: SelectionReport
    n_rows_pooled: int
    n_rows_era: int
    n_written: int
    suppressed_cells: tuple[str, ...]
    # `(scope, factor)` per placebo scope, pooled first (ADR 209).
    inflation: tuple[tuple[str, float], ...] = ()

    def summary(self) -> str:
        factors = ", ".join(f"{scope} {f:.4f}" for scope, f in self.inflation)
        return (
            f"{self.selection.summary()}\n"
            f"pooled rows: {self.n_rows_pooled}, era rows: {self.n_rows_era}, "
            f"written: {self.n_written}\n"
            f"se inflation: {factors or 'none'}\n"
            f"suppressed: {', '.join(self.suppressed_cells) or 'none'}"
        )


def panel_bounds(
    events: pd.DataFrame,
    cfg: Config,
    vp: VarianceParams,
    horizon: int,
    *,
    split_key: str = "train",
) -> tuple[str, str]:
    """`(start, end)` of the adj-close panel `run_cell_stats` loads once.

    The baselines want two years before the first event year and one after
    the last (see `build_baselines`). The placebo wants every bar of
    `vp.placebo_window` plus the forward window of its last day. The panel
    covers both and stops at the end of the month after `validate_end`.
    Those January 2024 bars are loaded only so the forward windows of
    December 2023 fires and placebo days can close; no holdout event is
    loaded, and nothing measures a holdout outcome from them.

    The holdout run (ADR 214) is the exception: its end is open, so the
    panel runs to whatever bars exist, and its placebo window lies inside
    the baselines' span, so `vp.placebo_window` plays no part.
    """
    years = pd.to_datetime(events["signal_date"]).dt.year
    first = pd.Timestamp(f"{int(years.min()) - 2}-01-01")
    last = pd.Timestamp(f"{int(years.max()) + 1}-12-31")
    if split_key == HOLDOUT:
        return first.strftime("%Y-%m-%d"), last.strftime("%Y-%m-%d")
    start = min(first, pd.Timestamp(vp.placebo_window[0]))
    placebo_end = (
        pd.Timestamp(vp.placebo_window[1]) + pd.offsets.BDay(horizon) + pd.offsets.MonthEnd(0)
    )
    end = max(last, placebo_end)
    cap = pd.Timestamp(cfg.splits.validate_end) + pd.offsets.MonthEnd(1)
    end = min(end, cap)
    return start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")


def holdout_variance(
    vp: VarianceParams, splits: SplitParams, ts: pd.Series, horizon: int
) -> VarianceParams:
    """ADR 214: `vp` with the placebo moved inside the holdout.

    The window runs from the first bar after `validate_end` to the last bar
    whose `horizon`-day forward window closes on bars the panel holds, and
    the factor's floor becomes validate's pinned factor, so the holdout
    interval is never narrower than validate's calibration would make it.
    """
    dates = pd.DatetimeIndex(pd.to_datetime(ts).unique()).sort_values()
    after = dates[dates > pd.Timestamp(splits.validate_end)]
    if len(after) <= horizon + vp.placebo_min_shift_days:
        raise ValueError(
            f"holdout placebo needs more than {horizon + vp.placebo_min_shift_days} bars "
            f"after {splits.validate_end}; the panel holds {len(after)}"
        )
    window = (after[0].strftime("%Y-%m-%d"), after[-(horizon + 1)].strftime("%Y-%m-%d"))
    return dataclasses.replace(
        vp, placebo_window=window, inflation_floor=vp.holdout_inflation_floor
    )


def holdout_already_spent(engine: Engine, config_hash: str) -> bool:
    """Whether `cell_stats` already holds a holdout row for this generation."""
    with engine.connect() as conn:
        return bool(
            conn.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM cell_stats "
                    "WHERE config_hash = :h AND split_key = :s)"
                ),
                {"h": config_hash, "s": HOLDOUT},
            ).scalar()
        )


def build_baselines(
    engine: Engine | None,
    events: pd.DataFrame,
    sp: StatsParams,
    bp: BaselineParams,
    *,
    panel: pd.DataFrame | None = None,
) -> dict[int, pd.DataFrame]:
    """Ticker-year baselines for both directions over the event universe.

    Both are needed: six of the twelve headline cells are short, and a
    short's baseline is `P(price falls target)` rather than
    `P(price rises target)` (ADR 106, Session 12.3).

    The bar window is widened past the event years on both sides because
    the parametric baseline needs a complete strictly-prior trailing window
    and the empirical one needs a complete forward window. A window cut to
    the event years exactly would null the first and last year of every
    ticker.

    `panel` is a preloaded adj-close panel. `run_cell_stats` passes one so
    the placebo and the baselines read the same bars from one load; omitted,
    the panel loads here over the window described above.
    """
    from capitalscan.research.baselines import load_adj_close_panel, ticker_year_baselines

    if panel is None:
        if engine is None:
            raise ValueError("build_baselines needs an engine or a preloaded panel")
        tickers = sorted(events["ticker"].dropna().unique().tolist())
        years = pd.to_datetime(events["signal_date"]).dt.year
        start = f"{int(years.min()) - 2}-01-01"
        end = f"{int(years.max()) + 1}-12-31"
        panel = load_adj_close_panel(engine, tickers=tickers, start=start, end=end)
    return {
        1: ticker_year_baselines(panel, sp.reach_targets, bp, direction=1),
        -1: ticker_year_baselines(panel, sp.reach_targets, bp, direction=-1),
    }


def run_cell_stats(
    engine: Engine,
    config_hash: str,
    split_key: str = "train",
    *,
    cfg: Config | None = None,
    bp: BaselineParams | None = None,
    vp: VarianceParams | None = None,
    run_id: str = "",
    git_sha: str = "",
    eras: tuple[str, ...] | None = None,
    write: bool = True,
    spend_holdout: bool = False,
) -> tuple[pd.DataFrame, CellStatsRunReport]:
    """Measure the headline grid for one config and write it.

    Returns `(rows, report)`. The pooled rows carry q-values over the
    pooled, unsuppressed family; the era rows (12.4) are descriptive and carry none.

    ADR 209: every fire enters, and each scope (the split pooled, each
    reported era) gets its own placebo inflation factor, measured once per
    run from the same adj-close panel the baselines read.

    Holdout (ADR 033, ADR 214) runs once per generation and only with
    `spend_holdout=True`. It writes, because its result is published
    whatever it says; it refuses when `cell_stats` already holds holdout
    rows for `config_hash`; it reports pooled rows only, since its one era
    is the split itself (ADR 103); and its placebo runs inside the holdout,
    floored at validate's factor (`holdout_variance`).
    """
    from capitalscan.research.baselines import load_adj_close_panel
    from capitalscan.research.placebo import POOLED, measure_inflation

    is_holdout = split_key == HOLDOUT
    if is_holdout:
        if not spend_holdout:
            raise ValueError(
                "run_cell_stats refuses split_key 'holdout' without spend_holdout=True: "
                "holdout is evaluated exactly once, at the end (ADR 033, ADR 214)"
            )
        if not write:
            raise ValueError(
                "the holdout evaluation must be written: it is published whatever it "
                "says, and a measure-only run would spend it with no record (ADR 033)"
            )
        if holdout_already_spent(engine, config_hash):
            raise ValueError(
                f"cell_stats already holds holdout rows for {config_hash}: the holdout "
                "was spent once and is not re-run (ADR 033)"
            )
    cfg = cfg or Config()
    bp = bp or BaselineParams()
    vp = vp or VarianceParams()

    events = load_grid_events(
        engine, config_hash, split_key, cluster_heads_only=CELL_STATS_CLUSTER_HEADS_ONLY
    )
    selected, selection = select_grid_events(
        events, cfg.stats, min_fwd_window=min_fwd_window_for(cfg)
    )
    # Dropped once, here, so the placebo and the cells measure the same
    # population and the warning logs once rather than once per grid.
    selected = _drop_null_clusters(selected).reset_index(drop=True)

    # Default to every era except the holdout one (ADR 103), derived rather
    # than listed at the call site. `compute_grid` refuses the holdout era
    # regardless, so an explicit caller cannot route around this.
    # Holdout's only era is the split itself, which `compute_grid` refuses.
    if eras is None:
        eras = () if is_holdout else reported_eras(cfg.stats, cfg.splits)

    tickers = sorted(selected["ticker"].dropna().unique().tolist())
    start, end = panel_bounds(selected, cfg, vp, bp.horizon_days, split_key=split_key)
    panel = load_adj_close_panel(engine, tickers=tickers, start=start, end=end)
    baselines = build_baselines(None, selected, cfg.stats, bp, panel=panel)
    if is_holdout:
        vp = holdout_variance(vp, cfg.splits, panel["ts"], bp.horizon_days)
        logger.info(
            "holdout placebo window %s to %s, floor %.4f",
            *vp.placebo_window,
            vp.inflation_floor,
        )

    # An era with no selected events gets no placebo scope: it would only
    # floor with a warning. Its rows still come from `compute_grid` below,
    # as "no events in cell", under the floor factor.
    scopes = {POOLED: pd.Series(True, index=selected.index)}
    scopes.update({era: selected["era"] == era for era in eras if (selected["era"] == era).any()})
    factors = measure_inflation(panel, selected, cfg.stats, vp, bp.horizon_days, scopes)
    del panel

    pooled = compute_grid(
        selected,
        None,
        cfg,
        baselines=baselines,
        bp=bp,
        inflation=factors[POOLED],
        vp=vp,
        run_id=run_id,
        config_hash=config_hash,
        git_sha=git_sha,
    )

    era_frames = []
    for era in eras:
        era_frames.append(
            compute_grid(
                selected,
                None,
                cfg,
                baselines=baselines,
                bp=bp,
                era=era,
                inflation=factors.get(era, vp.inflation_floor),
                vp=vp,
                run_id=run_id,
                config_hash=config_hash,
                git_sha=git_sha,
            )
        )

    rows = pd.concat([pooled, *era_frames], ignore_index=True) if era_frames else pooled
    n_written = write_cell_stats(engine, rows) if write else 0

    suppressed = tuple(
        sorted(rows.loc[rows["suppressed"].fillna(False).astype(bool), "cell_id"].unique())
    )
    report = CellStatsRunReport(
        config_hash=config_hash,
        split_key=split_key,
        run_id=run_id,
        selection=selection,
        n_rows_pooled=int(len(pooled)),
        n_rows_era=int(sum(len(f) for f in era_frames)),
        n_written=n_written,
        suppressed_cells=suppressed,
        inflation=tuple((scope, float(f)) for scope, f in factors.items()),
    )
    return rows, report


def _as_param(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if value is pd.NaT:
        return None
    return value
