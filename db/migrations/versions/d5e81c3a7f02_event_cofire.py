r"""`cofire_count` gets its own table, and a count change stops re-shipping events

Revision ID: d5e81c3a7f02
Revises: a3c9e1f7b204
Create Date: 2026-11-29 21:30:00.000000

ADR 211.

**The problem.** `cofire_count` is a cross-ticker aggregate (how many tickers
fired this signal type on this date) stored on every event row. When the
weekly backtest changes one ticker's history, `finalize_cofire` rewrites the
count on every row of every date that ticker fired, the `modified_at` trigger
stamps each one, and the next incremental `cscan sync` re-ships them all.
Measured: 409,116 rows after the 2026-11-22 weekly and 5,893,689 after the
2026-11-28 one. The second took the Pi past the nightly unit's
`RuntimeMaxSec=4h` twice on 2026-11-29, with serving a day behind.

**What this does.**

1. `event_cofire` holds one row per `(config_hash, signal_date, signal_type)`,
   about 44k per generation. `finalize_cofire` fills it and `cscan sync`
   ships it whole.
2. The `modified_at` trigger ignores `cofire_count`, as it already ignores
   `run_id`. A count that moved no longer marks the event for re-shipping.
   Every research reader keeps reading `e.cofire_count`, which `finalize`
   still writes.
3. `v_screen`, `v_screen_live` and `v_watchlist` read the count from
   `event_cofire`. Serving's `events.cofire_count` goes stale and nothing on
   serving reads it.

**The views are rewritten from their live definition**, not from a constant.
Their current text is spread across a dozen migrations' snapshots; reading
`pg_get_viewdef` and making exactly two edits (the column reference and one
`LEFT JOIN`) changes only what this revision means to change. Each edit must
match exactly once or the migration raises, so a view that has drifted fails
loudly instead of half-applying. `CREATE OR REPLACE VIEW` keeps the column
list, types and grants.

**No backfill here.** On serving, the table fills from the next sync. On
research, run `cscan backtest --phase finalize` for the live hash once after
migrating (seconds of UPDATE, since no count moves, plus ~44k inserts). Until
then the three views show a NULL count, which is the state they already show
for any event a weekly has not finalized.

**Verify:**

    cscan db status
    psql -c '\d event_cofire'
    psql -c "SELECT count(*) FROM event_cofire WHERE config_hash = 'f183b0f5209a4677'"
    psql -c "SELECT pg_get_viewdef('v_screen') ILIKE '%ec.cofire_count%'"
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Union

from alembic import op
from sqlalchemy import text

revision: str = "d5e81c3a7f02"
down_revision: Union[str, Sequence[str], None] = "a3c9e1f7b204"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

#: The three views that read the count, verified against `pg_get_viewdef` on
#: research 2026-11-29. No other view or materialized view mentions it.
COFIRE_VIEWS: tuple[str, ...] = ("v_screen", "v_screen_live", "v_watchlist")

OLD_COLUMN = "e.cofire_count,"
NEW_COLUMN = "ec.cofire_count,"
FROM_EVENTS = "FROM events e\n"
COFIRE_JOIN = (
    "     LEFT JOIN event_cofire ec ON ec.config_hash = e.config_hash "
    "AND ec.signal_date = e.signal_date AND ec.signal_type = e.signal_type\n"
)


def _stamp_function(*, ignore_cofire: bool) -> str:
    """The trigger body from migration e6b3d9a1f472, with or without the
    `cofire_count` exemption. The only difference is the one `probe` line."""
    cofire_line = "            probe.cofire_count := OLD.cofire_count;\n" if ignore_cofire else ""
    return (
        "CREATE OR REPLACE FUNCTION public.events_stamp_modified_at() RETURNS trigger\n"
        "LANGUAGE plpgsql AS $$\n"
        "DECLARE\n"
        "    probe public.events;\n"
        "BEGIN\n"
        "    IF TG_OP = 'INSERT' THEN\n"
        "        NEW.modified_at := now();\n"
        "        RETURN NEW;\n"
        "    END IF;\n"
        "    probe := NEW;\n"
        "    probe.modified_at := OLD.modified_at;\n"
        "    probe.run_id := OLD.run_id;\n"
        f"{cofire_line}"
        "    IF probe IS DISTINCT FROM OLD THEN\n"
        "        NEW.modified_at := now();\n"
        "    ELSE\n"
        "        NEW.modified_at := OLD.modified_at;\n"
        "    END IF;\n"
        "    RETURN NEW;\n"
        "END\n"
        "$$"
    )


def _replace_once(body: str, old: str, new: str, view: str) -> str:
    """Swap `old` for `new`, refusing unless `old` occurs exactly once."""
    hits = body.count(old)
    if hits != 1:
        raise RuntimeError(
            f"{view}: expected exactly one {old!r} in its definition, found {hits}; "
            "the view has drifted from what ADR 211 was written against"
        )
    return body.replace(old, new)


def to_event_cofire(body: str, view: str) -> str:
    """A view definition reading `events.cofire_count` -> one reading `event_cofire`."""
    body = _replace_once(body, OLD_COLUMN, NEW_COLUMN, view)
    return _replace_once(body, FROM_EVENTS, FROM_EVENTS + COFIRE_JOIN, view)


def to_events_column(body: str, view: str) -> str:
    """The inverse of `to_event_cofire`, for the downgrade."""
    body = _replace_once(body, COFIRE_JOIN, "", view)
    return _replace_once(body, NEW_COLUMN, OLD_COLUMN, view)


def _rewrite_views(transform: object) -> None:
    conn = op.get_bind()
    for view in COFIRE_VIEWS:
        body = conn.execute(
            text("SELECT pg_get_viewdef(CAST(:v AS regclass), true)"), {"v": f"public.{view}"}
        ).scalar_one()
        new_body = transform(body, view)  # type: ignore[operator]
        op.execute(f"CREATE OR REPLACE VIEW public.{view} AS\n{new_body.rstrip().rstrip(';')}")


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE event_cofire (
            config_hash  text    NOT NULL,
            signal_date  date    NOT NULL,
            signal_type  text    NOT NULL,
            cofire_count integer NOT NULL,
            PRIMARY KEY (config_hash, signal_date, signal_type)
        )
        """
    )
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'capscan_ro') THEN "
        "GRANT SELECT ON event_cofire TO capscan_ro; END IF; END $$"
    )
    op.execute(_stamp_function(ignore_cofire=True))
    _rewrite_views(to_event_cofire)


def downgrade() -> None:
    _rewrite_views(to_events_column)
    op.execute(_stamp_function(ignore_cofire=False))
    op.execute("DROP TABLE IF EXISTS event_cofire")
