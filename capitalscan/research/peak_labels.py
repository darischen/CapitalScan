"""Materialize ADR 093's peak-within-horizon family onto `events`.

    M_h = max over t in [1, h] of the entry-anchored return

for `h` in `StatsParams.fwd_ret_horizons`, written to
`events.peak_ret_{h}d` (migration `c7e1a4f9d302`).

**Why a writer lives here and not in the two adjacent modules.**
`research/path_labels.py` documents itself as writing nothing — Task 10.3
required the old label columns to stay untouched so rollback stayed free —
and that contract is worth keeping even now the gate has passed.
`research/path_backfill.py` is scoped to populating `path` itself. This is
a third thing: projecting a derived family from `path` onto `events`.

**Set-based, not per-event.** One `UPDATE ... FROM (SELECT ... FILTER ...)`
over the whole config, rather than iterating 622k events in Python. The
per-event Python version in `path_labels.derive_labels_from_path` is kept
as the readable reference and as a cross-check: `test_peak_labels.py`
asserts the two agree on a fixture, so a divergence fails a test rather
than silently producing two answers. That is the same shape as
`path_reconcile`'s Session-9-versus-path-derived comparison, and the reason
two implementations are tolerable here where invariant 2 would normally
forbid them — one is the product, the other is the oracle.

**Completeness, not partial peaks.** `peak_ret_{h}d` is written only when
every offset in `[entry_offset+1, entry_offset+h]` is present in `path`.
A peak taken over a still-accumulating window is a smaller number wearing
a complete label, which is exactly the staleness class ADR 094 exists to
prevent. Events whose window has not closed keep NULL and are picked up by
a later run, which is safe because the UPDATE is idempotent.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import Engine, text

__all__ = [
    "FAMILIES",
    "backfill_extremum_labels",
    "backfill_peak_labels",
    "extremum_label_sql",
    "peak_label_sql",
]

#: `family -> (aggregate, path column, events column template)`.
#:
#: **ADR 175 generalised this module rather than adding a sibling.** The
#: two families differ in one aggregate and share everything that is easy
#: to get wrong: the entry-offset rule, the closed-at-both-ends window,
#: and the completeness gate. A second copy of that SQL would be a second
#: place for the `next_open` offset bug to return -- the one that
#: mislabelled 80,273 of 155,344 events, mean overstatement 1.1pp.
#:
#: `path.adverse` is already side-adjusted in position convention (a long
#: uses `(low - entry) / entry`, a short `(entry - high) / entry`), so
#: `min` over it is the adverse excursion for the position on both sides
#: and needs no sign fix.
FAMILIES: dict[str, tuple[str, str, str]] = {
    "peak": ("max", "favorable", "peak_ret_{h}d"),
    "trough": ("min", "adverse", "trough_ret_{h}d"),
}

# `NEXT_OPEN` fills one trading day after the signal; every other kind
# fills on the signal bar. Mirrors `core.returns.entry_offset_for`, which
# is the authority — this is its SQL translation, not a second rule. If a
# fifth `EntryKind` ever lands with a different offset, that function and
# this expression change together.
_ENTRY_OFFSET_SQL = "CASE WHEN entry_kind = 'next_open' THEN 1 ELSE 0 END"


def extremum_label_sql(horizons: tuple[int, ...], family: str = "peak") -> str:
    """The UPDATE statement, built from `horizons` and `family`.

    `StatsParams.fwd_ret_horizons` is sweepable (invariant 9), so the
    column list follows it. A horizon with no matching `peak_ret_{h}d`
    column raises from Postgres rather than silently writing nothing —
    the same failure mode `_EVENT_COLUMNS` guards against in
    `research/backtest.py`, and loud is the right answer both times.
    """
    # Closed at BOTH ends, matching the count filter below and the Python
    # reference's `range(entry_offset + 1, entry_offset + h + 1)`. The lower
    # bound is not redundant: `path.day_offset` is numbered from 1 for every
    # event (`core.returns.path_for_event`), while a `next_open` event's
    # entry sits at offset 1, so offset 1 is a real row that lands *before*
    # entry. An unbounded `<= eo.entry_offset + {h}` swept it into every
    # peak, agreeing with the reference for `entry_offset = 0` and
    # overstating every `next_open` label — the default entry kind (ADR 059)
    # and the population `v_screen`/`v_chart` serve. Measured live before the
    # fix: 80,273 of 155,344 labelled `next_open` events wrong, mean
    # overstatement 1.1pp, max 44pp.
    if family not in FAMILIES:
        raise ValueError(f"unknown family {family!r}; expected one of {sorted(FAMILIES)}")
    agg_fn, path_col, column = FAMILIES[family]

    peaks = ",\n           ".join(
        f"{agg_fn}(p.{path_col}) FILTER (WHERE p.day_offset BETWEEN eo.entry_offset + 1 "
        f"AND eo.entry_offset + {h}) AS pk{h}"
        for h in horizons
    )
    counts = ",\n           ".join(
        f"count(*) FILTER (WHERE p.day_offset BETWEEN eo.entry_offset + 1 "
        f"AND eo.entry_offset + {h}) AS n{h}"
        for h in horizons
    )
    # `CASE WHEN n{h} = {h}` is the completeness gate: the window
    # [off+1, off+h] holds exactly h offsets, so a smaller count means the
    # forward window is still filling. NULL, never a partial extremum --
    # for the trough family a partial window gives a value too close to
    # zero, which reads as a safer trade rather than an incomplete one.
    values = {
        column.format(h=h): f"CASE WHEN agg.n{h} = {h} THEN agg.pk{h} ELSE NULL END"
        for h in horizons
    }
    sets = ",\n        ".join(f"{col} = {val}" for col, val in values.items())
    # **Write only a row whose labels moved** (2026-11-18). This UPDATE
    # runs in every nightly, twice a day, over every labelled event of the
    # live generation, and nearly all of them already hold their final
    # values: a label changes only while its forward window is filling.
    # Unguarded, each run rewrote them all, and a rewritten row is a dead
    # tuple whether or not it changed. `fwd_labels` guards the same way.
    changes = "\n        OR ".join(f"e.{col} IS DISTINCT FROM {val}" for col, val in values.items())
    return f"""
    WITH eo AS (
        SELECT id, {_ENTRY_OFFSET_SQL} AS entry_offset
        FROM events
        -- **Label exactly what `path_capture` priced** (2026-09-23). This
        -- read `AND in_trade` alone, one predicate narrower than
        -- `path_backfill`'s `(in_trade OR in_watch)`, and the gap stalled
        -- the forward log: `cscan outcomes` resolved **0 predictions on
        -- four consecutive nights** while its backlog grew ~400 a night,
        -- because `predict` scores both populations and only one of them
        -- could ever be labelled. Measured that day: 2,767 unresolved
        -- predictions sat on `in_watch` events that had a complete `path`
        -- and no labels -- every input present, excluded by this line.
        --
        -- **This is not the model change ADR 183 declined.** That entry
        -- reasoned that widening here "moves the training population";
        -- the population is pinned by `features.TRADE_ONLY` on the frame
        -- itself, not by which rows carry labels, and two tests assert it.
        -- Widening writes labels on rows the training query does not
        -- select. See ADR 200.
        --
        -- Cosmetic rows (ADR 178, in neither universe) stay out, which is
        -- the boundary that actually protects the frame: they have no
        -- `path` to aggregate and this predicate excludes them anyway.
        WHERE config_hash = :config_hash AND entry_price IS NOT NULL
          AND (in_trade OR in_watch)
          -- Held back for an unapplied split (`ingest.split_quarantine`,
          -- 2026-12-08). `path_capture` skips the same tickers, so the two
          -- still describe one population; `outcomes` waits on these labels.
          AND NOT (ticker = ANY(CAST(:held_tickers AS text[])))
    ),
    agg AS (
        SELECT p.event_id,
           {peaks},
           {counts}
        FROM path p JOIN eo ON eo.id = p.event_id
        GROUP BY p.event_id
    )
    UPDATE events e SET
        {sets}
    FROM agg
    WHERE e.id = agg.event_id
      AND ({changes})
    """


def backfill_extremum_labels(
    engine: Engine,
    config_hash: str,
    horizons: tuple[int, ...],
    family: str = "peak",
    held_tickers: Sequence[str] = (),
) -> int:
    """Write one family's labels for one `config_hash`. Returns rows updated.

    Scoped to a single config deliberately (user's decision, 2026-08-09):
    only the live hash is in use, and the superseded generations in
    `events` are kept as database history rather than as anything a query
    reads. Retrofitting them would multiply the write for no consumer.

    Idempotent. Re-running recomputes from `path`, so an event whose
    forward window closed since the last run picks up its value, and one
    whose window is still open stays NULL rather than being frozen at a
    partial maximum. `held_tickers` are skipped (`ingest.split_quarantine`):
    `outcomes` resolves a prediction once these labels exist, so a label
    read across an unapplied split would enter the forward log.
    """
    with engine.begin() as conn:
        result = conn.execute(
            text(extremum_label_sql(horizons, family)),
            {"config_hash": config_hash, "held_tickers": list(held_tickers)},
        )
    return int(result.rowcount)


def peak_label_sql(horizons: tuple[int, ...]) -> str:
    """`extremum_label_sql` for the peak family. Kept as the original name."""
    return extremum_label_sql(horizons, "peak")


def backfill_peak_labels(engine: Engine, config_hash: str, horizons: tuple[int, ...]) -> int:
    """`backfill_extremum_labels` for the peak family.

    The two callers in `cli.py` and four tests name this, and ADR 175 is
    about adding a family rather than renaming the existing one.
    """
    return backfill_extremum_labels(engine, config_hash, horizons, "peak")
