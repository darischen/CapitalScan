"""Can a different calibration layer fix the level, and does `terminal` still cover?

BACKLOG, "The shipped probabilities are level-biased, and the sign follows
the market": two ideas never tested, a recency-weighted calibration sample
and a reliability table conditioned on the ADR 176 breadth reading. And
"The coverage gate watches a family the product does not display": the
2026-09-27 answer rested on one anchor, and it named "the weekly refit's
own gate numbers" as the ongoing check, which the refit does not record.

**Pre-registered 2026-12-21, before any number was read.**

Models. Production's refit, `research.predict.fit_and_calibrate` on ADR
193's window, anchored quarterly at A = 2024-01-06 .. 2026-10-03 (twelve
fits). One model's raw probabilities serve every weekly anchor T in
[A, A+91d): the leakage structure is production's (the model trains to
A-6mo-10d, never later than T-6mo-10d), only staler, by up to a quarter.

Weekly simulation, for each T, seven days apart:

    calibrate  signal_date in [T-5d-180d, T-5d]    `core.folds.training_window`
    evaluate   signal_date in [T, T+6d]            what that week's refit scores

Arms, the calibration layer alone. Raw probabilities are identical across
arms, so a difference is the layer and cannot be a different model (the
design ADR 199 used):

    POOLED      production: one isotonic table per field, cluster weights
    RECENCY_30  cluster weights x 2 ** (-age / 30 days), age from T-5d
    RECENCY_60  the same at 60 days
    BREADTH     two tables split at breadth_ma_above 0.68, the previous
                session's reading (ADR 176's line, `breadth_rank_floor`)
    SIDE        two tables, long and short (the bias was "almost entirely a
                long-side problem", BACKLOG 2026-09-29)

A split side with fewer than 300 calibration rows, or one outcome, uses the
POOLED table.

Metrics, each evaluation week cluster-weighted on its own:

    gap         mean(p) - mean(y), per field, all and per side
    |gap|       mean over weeks of the absolute weekly gap
    Brier, ECE  (ten equal-mass bins)

**Decision rule, fixed now.** An arm beats POOLED only if, for `p_touch_3`,
both Brier and mean |weekly gap| are lower in BOTH halves (weekly anchors
before 2025-07-01, and from it), and the six fields' mean Brier is not
higher in either half. ADR 199's bar: a gain net of the `n_eff` it costs,
in both directions.

Terminal. Each model's ten `terminal` heads (horizons 5 and 10, tau 0.05 to
0.95), coverage on its own quarter [A, A+91d), cluster-weighted, within
0.05: the measure the 2026-09-27 test used.

Two phases. `fit` refits and scores each anchor and writes one parquet per
anchor (skipped when present, so a restart resumes). `simulate` reads them
and needs no torch. Read-only against the research database.
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault(
    "DATABASE_URL_RESEARCH", "postgresql://capscan:capscan@localhost:5432/capitalscan"
)
os.environ.pop("DATABASE_URL_SERVING", None)

CHASH = "f183b0f5209a4677"
HERE = Path(__file__).resolve().parent
ANCHORS = [date(2024, 1, 6) + timedelta(days=91 * i) for i in range(12)]
QUARTER = 91
CAL_DAYS = 180
FORWARD_LOG_DAYS = 5
EVAL_DAYS = 7
SPLIT_MIN_ROWS = 300
BREADTH_LINE = 0.68
HALF = date(2025, 7, 1)
TOL = 0.05
FIELDS = ("p_touch_2", "p_touch_3", "p_touch_5", "p_touch_10", "p_adverse_3", "p_adverse_5")
ARMS = ("POOLED", "RECENCY_30", "RECENCY_60", "BREADTH", "SIDE", "UNWEIGHTED")


def _path(anchor: date) -> Path:
    return HERE / f"scored_{anchor.isoformat()}.parquet"


# ------------------------------------------------------------------ phase 1


def fit(reverse: bool = False) -> None:
    """Refit and score each anchor. `reverse` walks back from the last
    anchor in a second process and stops at the first anchor the forward
    process has started (its `fit.log`), so the two meet without repeating."""
    from sqlalchemy import text

    from capitalscan.core import distributions as dist
    from capitalscan.core import folds as cf
    from capitalscan.jobs import db_io
    from capitalscan.research import features as feat
    from capitalscan.research import neural, train
    from capitalscan.research import predict as rp

    engine = db_io.get_engine()
    with engine.connect() as conn:
        last = conn.execute(
            text("SELECT max(signal_date) FROM events WHERE config_hash = :h"), {"h": CHASH}
        ).scalar_one()
    print(f"db {engine.url.host}/{engine.url.database}, last signal_date {last}", flush=True)
    terminal_rows: list[dict] = []
    for anchor in reversed(ANCHORS) if reverse else ANCHORS:
        out = _path(anchor)
        if out.exists():
            print(f"{anchor}: present, skipped", flush=True)
            continue
        if reverse and f"=== anchor {anchor} ===" in (HERE / "fit.log").read_text():
            print(f"{anchor}: started by the forward process, stopping", flush=True)
            break
        print(f"\n=== anchor {anchor} ===", flush=True)
        predictor = rp.fit_and_calibrate(engine, CHASH, "levelexp", today=anchor)
        print(
            f"  n_train {predictor.n_train:,}  n_calibrate {predictor.n_calibrate:,}  "
            f"steps {[m.steps for m in predictor.ensemble.members]}",
            flush=True,
        )
        lo = anchor - timedelta(days=FORWARD_LOG_DAYS + CAL_DAYS)
        hi = min(anchor + timedelta(days=QUARTER + EVAL_DAYS - 1), last)
        frame, report = feat.build_training_frame(engine, CHASH, window=(lo, hi))
        print(f"  scored frame {lo}..{hi}: {len(frame):,} rows ({report})", flush=True)
        pmf = predictor.ensemble.predict_pmf(frame)
        cols: dict[str, object] = {
            "event_id": frame["id"].to_numpy(),
            "signal_date": pd.to_datetime(frame["signal_date"]).dt.date.to_numpy(),
            "side": frame["side"].astype(str).to_numpy(),
            "cluster_id": frame["cluster_id"].to_numpy(),
            "breadth": pd.to_numeric(frame["breadth_ma_above"], errors="coerce").to_numpy(float),
        }
        for target in rp.TARGETS:
            k = neural.TASKS.index((target.family, target.horizon))
            cols[f"raw_{target.field}"] = target.probability(
                pmf[:, k, :], predictor.ensemble.grids[k]
            )
            labels = pd.to_numeric(frame[target.label_column], errors="coerce").to_numpy(float)
            y = np.full(len(frame), np.nan)
            ok = ~np.isnan(labels)
            y[ok] = target.realised(labels[ok])
            cols[f"y_{target.field}"] = y
        # Self-check: production's own calibrated values for the week of A,
        # to be reproduced by `simulate`'s POOLED arm at T = A.
        applied = predictor.apply(frame)
        for f in FIELDS:
            cols[f"prod_{f}"] = applied[f].to_numpy(float)
        scored = pd.DataFrame(cols)
        scored["anchor"] = anchor
        scored.to_parquet(out, index=False)

        quarter = (frame["signal_date"] >= pd.Timestamp(anchor).date()) & (
            frame["signal_date"] < pd.Timestamp(anchor + timedelta(days=QUARTER)).date()
        )
        q = frame.loc[quarter.to_numpy()]
        qpmf = pmf[quarter.to_numpy()]
        w = np.asarray(cf.cluster_weights(list(q["cluster_id"])))
        for horizon in (5, 10):
            k = neural.TASKS.index(("terminal", horizon))
            fan = dist.quantiles_from_pmf(qpmf[:, k, :], predictor.ensemble.grids[k], train.TAUS)
            y = pd.to_numeric(q[train.label_for("terminal", horizon)], errors="coerce").to_numpy(
                float
            )
            ok = ~np.isnan(y)
            for tau in train.TAUS:
                cov = float(((y[ok] <= fan[tau][ok]) * w[ok]).sum() / w[ok].sum())
                terminal_rows.append(
                    {
                        "anchor": anchor,
                        "head": train.head_name("terminal", horizon, tau),
                        "tau": tau,
                        "n": int(ok.sum()),
                        "cov": cov,
                        "err": cov - tau,
                        "ok": abs(cov - tau) <= TOL,
                    }
                )
        tpath = HERE / ("terminal_coverage_rev.csv" if reverse else "terminal_coverage.csv")
        old = pd.read_csv(tpath) if tpath.exists() else pd.DataFrame()
        new = pd.DataFrame([r for r in terminal_rows if r["anchor"] == anchor])
        pd.concat([old, new], ignore_index=True).to_csv(tpath, index=False)
        print(
            f"  terminal {int(new['ok'].sum())}/10 within {TOL}, mean |err| "
            f"{new['err'].abs().mean():.4f}",
            flush=True,
        )
    print("=== FIT DONE ===", flush=True)


# ------------------------------------------------------------------ phase 2


def _cluster_weights(cluster_ids: np.ndarray) -> np.ndarray:
    from capitalscan.core import folds as cf

    return np.asarray(cf.cluster_weights(list(cluster_ids)), dtype=float)


def _table(field: str, p: np.ndarray, y: np.ndarray, w: np.ndarray):
    from capitalscan.core import calibration as calib

    return calib.build_reliability(field, p, y, weights=w)


def _apply(table, p: np.ndarray) -> np.ndarray:
    return np.array([table.band(float(v))[0] for v in p])


def _usable(y: np.ndarray) -> bool:
    return len(y) >= SPLIT_MIN_ROWS and len(np.unique(y)) == 2


def _calibrated(
    arm: str, field: str, cal: pd.DataFrame, w_cal: np.ndarray, ev: pd.DataFrame, cut: date
) -> np.ndarray:
    """One arm's calibrated probabilities for `ev`, fitted on `cal`.

    Weights are production's: cluster weights over the whole calibration
    window, then the rows carrying this field's label (`fit_and_calibrate`).
    """
    keep = cal[f"y_{field}"].notna().to_numpy()
    c = cal.loc[keep]
    p, y, w = c[f"raw_{field}"].to_numpy(float), c[f"y_{field}"].to_numpy(float), w_cal[keep]
    raw = ev[f"raw_{field}"].to_numpy(float)
    pooled = _table(field, p, y, w)
    if arm == "POOLED":
        return _apply(pooled, raw)
    if arm == "UNWEIGHTED":
        return _apply(_table(field, p, y, np.ones_like(w)), raw)
    if arm.startswith("RECENCY_"):
        half_life = float(arm.split("_")[1])
        age = np.array([(cut - d).days for d in c["signal_date"]], dtype=float)
        return _apply(_table(field, p, y, w * 2.0 ** (-age / half_life)), raw)
    if arm == "BREADTH":
        cal_key = (c["breadth"].to_numpy(float) >= BREADTH_LINE).astype(int)
        ev_key = (ev["breadth"].to_numpy(float) >= BREADTH_LINE).astype(int)
    elif arm == "SIDE":
        cal_key = (c["side"].to_numpy() == "long").astype(int)
        ev_key = (ev["side"].to_numpy() == "long").astype(int)
    else:
        raise ValueError(arm)
    out = _apply(pooled, raw)
    for key in (0, 1):
        m = cal_key == key
        if not _usable(y[m]):
            continue
        e = ev_key == key
        out[e] = _apply(_table(field, p[m], y[m], w[m]), raw[e])
    return out


def simulate() -> None:
    scored = pd.concat([pd.read_parquet(p) for p in sorted(HERE.glob("scored_*.parquet"))])
    scored["signal_date"] = pd.to_datetime(scored["signal_date"]).dt.date
    scored["anchor"] = pd.to_datetime(scored["anchor"]).dt.date
    parts: list[pd.DataFrame] = []
    check: list[float] = []
    for anchor, by_model in scored.groupby("anchor"):
        for i in range(QUARTER // 7):
            t = anchor + timedelta(days=7 * i)
            cut = t - timedelta(days=FORWARD_LOG_DAYS)
            cal = by_model.loc[
                (by_model["signal_date"] >= cut - timedelta(days=CAL_DAYS))
                & (by_model["signal_date"] <= cut)
            ].reset_index(drop=True)
            ev = by_model.loc[
                (by_model["signal_date"] >= t)
                & (by_model["signal_date"] <= t + timedelta(days=EVAL_DAYS - 1))
            ].reset_index(drop=True)
            if ev.empty or cal.empty:
                continue
            w_cal = _cluster_weights(cal["cluster_id"].to_numpy())
            w_ev = _cluster_weights(ev["cluster_id"].to_numpy())
            for field in FIELDS:
                y = ev[f"y_{field}"].to_numpy(float)
                ok = ~np.isnan(y)
                if ok.sum() == 0:
                    continue
                for arm in ARMS:
                    p = _calibrated(arm, field, cal, w_cal, ev, cut)
                    if arm == "POOLED" and t == anchor:
                        check.append(float(np.max(np.abs(p - ev[f"prod_{field}"].to_numpy()))))
                    parts.append(
                        pd.DataFrame(
                            {
                                "event_id": ev["event_id"].to_numpy()[ok],
                                "anchor": anchor,
                                "week": t,
                                "half": "H1" if t < HALF else "H2",
                                "side": ev["side"].to_numpy()[ok],
                                "field": field,
                                "arm": arm,
                                "w": w_ev[ok],
                                "p": p[ok],
                                "y": y[ok],
                            }
                        )
                    )
        print(f"simulated {anchor}", flush=True)
    d = pd.concat(parts, ignore_index=True)
    d.to_parquet(HERE / "events_by_arm.parquet", index=False)
    print(f"\nPOOLED at T=A against production's own tables: max |diff| {max(check):.2e}")
    report(d)


def _ece(p: np.ndarray, y: np.ndarray, w: np.ndarray, bins: int = 10) -> float:
    edges = np.unique(np.quantile(p, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, len(edges) - 2)
    return float(
        sum(abs((w[idx == k] * (p[idx == k] - y[idx == k])).sum()) for k in range(len(edges) - 1))
        / w.sum()
    )


def _summary(g: pd.DataFrame) -> pd.Series:
    weekly = g.groupby("week").apply(
        lambda x: (x["w"] * (x["p"] - x["y"])).sum() / x["w"].sum(), include_groups=False
    )
    weekly_signal = g.groupby("week").apply(
        lambda x: (x["p"] - x["y"]).mean(), include_groups=False
    )
    w, p, y = g["w"].to_numpy(), g["p"].to_numpy(), g["y"].to_numpy()
    return pd.Series(
        {
            "n": len(g),
            "weeks": len(weekly),
            "gap": float((w * (p - y)).sum() / w.sum()),
            "mean_abs_weekly_gap": float(weekly.abs().mean()),
            "brier": float((w * (p - y) ** 2).sum() / w.sum()),
            "ece": _ece(p, y, w),
            "gap_per_signal": float((p - y).mean()),
            "weekly_gap_per_signal": float(weekly_signal.abs().mean()),
            "brier_per_signal": float(((p - y) ** 2).mean()),
        }
    )


def report(d: pd.DataFrame | None = None) -> None:
    if d is None:
        d = pd.read_parquet(HERE / "events_by_arm.parquet")
    both = pd.concat([d, d.assign(side="all")], ignore_index=True)
    s = both.groupby(["field", "side", "half", "arm"]).apply(_summary, include_groups=False)
    s = s.reset_index()
    s.to_csv(HERE / "summary.csv", index=False)
    pd.set_option("display.width", 220)
    for field in FIELDS:
        sub = s[(s["field"] == field) & (s["side"] == "all")]
        print(f"\n{field}, all sides")
        print(
            sub.pivot_table(
                index="arm", columns="half", values=["gap", "mean_abs_weekly_gap", "brier", "ece"]
            )
            .round(4)
            .to_string()
        )
    print("\np_touch_3 by side")
    sub = s[(s["field"] == "p_touch_3") & (s["side"] != "all")]
    print(
        sub.pivot_table(index=["side", "arm"], columns="half", values=["gap", "brier"])
        .round(4)
        .to_string()
    )

    print("\nDECISION RULE (pre-registered)")
    pt3 = s[(s["field"] == "p_touch_3") & (s["side"] == "all")].set_index(["arm", "half"])
    six = s[s["side"] == "all"].groupby(["arm", "half"])["brier"].mean()
    for arm in ARMS[1:5]:
        verdict = []
        for half in ("H1", "H2"):
            b = pt3.loc[(arm, half), "brier"] < pt3.loc[("POOLED", half), "brier"]
            g = (
                pt3.loc[(arm, half), "mean_abs_weekly_gap"]
                < pt3.loc[("POOLED", half), "mean_abs_weekly_gap"]
            )
            m = six.loc[(arm, half)] <= six.loc[("POOLED", half)]
            verdict.append(bool(b and g and m))
            print(
                f"  {arm:<11} {half}: p_touch_3 Brier lower {bool(b)}, |weekly gap| lower "
                f"{bool(g)}, six-field Brier not higher {bool(m)}"
            )
        print(f"  {arm:<11} -> {'BEATS POOLED' if all(verdict) else 'does not beat POOLED'}")

    print("\nUNWEIGHTED, pre-registered 2026-12-21 after the weighting gap was seen and before")
    print("its numbers were: lower per-signal Brier and weekly gap for p_touch_3 in both halves,")
    print("and cluster-weighted Brier no more than 0.001 above POOLED in either half.")
    verdict = []
    for half in ("H1", "H2"):
        u, b = pt3.loc[("UNWEIGHTED", half)], pt3.loc[("POOLED", half)]
        ok = (
            u["brier_per_signal"] < b["brier_per_signal"]
            and u["weekly_gap_per_signal"] < b["weekly_gap_per_signal"]
            and u["brier"] <= b["brier"] + 0.001
        )
        verdict.append(bool(ok))
        ub, bb = u["brier_per_signal"], b["brier_per_signal"]
        ug, bg = u["weekly_gap_per_signal"], b["weekly_gap_per_signal"]
        print(
            f"  {half}: per-signal Brier {ub:.4f} vs {bb:.4f}, per-signal weekly gap "
            f"{ug:.4f} vs {bg:.4f}, cluster Brier {u['brier']:.4f} vs {b['brier']:.4f} -> {ok}"
        )
    print(f"  UNWEIGHTED -> {'BEATS POOLED' if all(verdict) else 'does not beat POOLED'}")
    print("\np_touch_3 per signal, by side")
    sub = s[(s["field"] == "p_touch_3") & (s["side"] != "all")]
    print(
        sub.pivot_table(
            index=["side", "arm"], columns="half", values=["gap_per_signal", "brier_per_signal"]
        )
        .round(4)
        .to_string()
    )

    paths = [HERE / "terminal_coverage.csv", HERE / "terminal_coverage_rev.csv"]
    found = [pd.read_csv(q) for q in paths if q.exists()]
    if found:
        t = pd.concat(found, ignore_index=True).drop_duplicates(subset=["anchor", "head"])
        print("\nTERMINAL coverage by anchor: heads within 0.05 (of 10), mean |err|")
        print(
            t.groupby("anchor")
            .agg(ok=("ok", "sum"), mean_abs_err=("err", lambda e: e.abs().mean()), n=("n", "max"))
            .round(4)
            .to_string()
        )
        print("\nby head over the twelve anchors: mean err, anchors within tolerance")
        print(
            t.groupby("head")
            .agg(mean_err=("err", "mean"), ok=("ok", "sum"), anchors=("ok", "size"))
            .round(4)
            .to_string()
        )


if __name__ == "__main__":
    {
        "fit": fit,
        "fit-reverse": lambda: fit(reverse=True),
        "simulate": simulate,
        "report": report,
    }[sys.argv[1]]()
