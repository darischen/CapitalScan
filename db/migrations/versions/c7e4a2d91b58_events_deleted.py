r"""Research records the slot of every event it deletes, so serving can follow

Revision ID: c7e4a2d91b58
Revises: b5d2f8e41a97
Create Date: 2026-12-06 21:00:00.000000

ADR 215.

**The problem.** `sync.prune_serving` found the slots to prune by reading
research rows stamped since the last sync. A slot research emptied has no
row left to stamp, so the prune never saw it. Measured 2026-12-06: serving
held 36,621 live-generation events research did not, 36,300 of them in
slots research holds nothing in. Almost all came from one cause: the
2026-12-02 `add-ticker` rebuilds of APH, MNST, RUSHA, RUSHB, CTVA and SOXX
deleted each ticker's split-corrupted history (`drop_unreproduced_events`),
and serving kept it, about 6,700 rows per ticker.

**What this does.** `events_deleted` gets one row per slot key a `DELETE`
on `events` removes: `(config_hash, ticker, signal_date, side, entry_kind,
signal_type, deleted_at)`. A statement-level `AFTER DELETE` trigger with a
transition table writes it, so a bulk delete costs one `INSERT ... SELECT`
rather than one call per row, and every delete path is covered, present
and future, hand deletes included:

- `db_io.drop_unreproduced_events` (a ticker rebuild),
- `db_io.drop_superseded_slot_events` (a slot that changed type),
- the rejected-bar cascade in `db_io`, ADR 207 retirements, a `psql`.

**Two filters keep it small.** Only `next_open` and `touch` rows, the kinds
`cscan sync` ships. And only the generation the database's
`capitalscan.default_config_hash` names, so dropping a superseded generation
(millions of rows, `scripts/drop_superseded_generations.py`) logs nothing.
Where that setting is unset, every generation is logged: the filter fails
toward logging, never toward a missed delete.

**On serving** the trigger exists too, because `cscan db migrate` applies to
both stores. Serving deletes little (the prune, the poller's sweep), and
nothing reads its copy.

**Verify:**

    cscan db status
    psql -c '\d events_deleted'
    psql -c "SELECT tgname FROM pg_trigger WHERE tgname = 'events_log_deleted'"
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Union

from alembic import op

revision: str = "c7e4a2d91b58"
down_revision: Union[str, Sequence[str], None] = "b5d2f8e41a97"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

LOG_FUNCTION = """
CREATE OR REPLACE FUNCTION public.events_log_deleted() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    live text := NULLIF(current_setting('capitalscan.default_config_hash', true), '');
BEGIN
    INSERT INTO public.events_deleted
        (config_hash, ticker, signal_date, side, entry_kind, signal_type)
    SELECT DISTINCT o.config_hash, o.ticker, o.signal_date, o.side, o.entry_kind, o.signal_type
    FROM gone o
    WHERE o.entry_kind IN ('next_open', 'touch')
      AND (live IS NULL OR o.config_hash = live);
    RETURN NULL;
END
$$
"""


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE events_deleted (
            config_hash text        NOT NULL,
            ticker      text        NOT NULL,
            signal_date date        NOT NULL,
            side        text        NOT NULL,
            entry_kind  text        NOT NULL,
            signal_type text        NOT NULL,
            deleted_at  timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX ix_events_deleted_hash_at ON events_deleted (config_hash, deleted_at)")
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'capscan_ro') THEN "
        "GRANT SELECT ON events_deleted TO capscan_ro; END IF; END $$"
    )
    op.execute(LOG_FUNCTION)
    op.execute(
        "CREATE TRIGGER events_log_deleted AFTER DELETE ON events "
        "REFERENCING OLD TABLE AS gone "
        "FOR EACH STATEMENT EXECUTE FUNCTION public.events_log_deleted()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS events_log_deleted ON events")
    op.execute("DROP FUNCTION IF EXISTS public.events_log_deleted()")
    op.execute("DROP TABLE IF EXISTS events_deleted")
