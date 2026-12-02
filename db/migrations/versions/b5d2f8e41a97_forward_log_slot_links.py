"""forward_log_slot_links: a live prediction scored through its slot (ADR 213)

**Why.** The Pi scores a signal live, and the nightly adopts that row into
research. When research had no event for the slot yet (Yahoo revised a bar
after the 13:15 fetch), the row was adopted with `event_id` NULL. A later
run wrote the event and research's own `predict` scored it, so by the time
anything could link the live row, the event already had a prediction. One
event takes one prediction (`predictions_event_id`), and ADR 195 forbids
rewriting either row. 489 live rows sat unscored on 2026-11-29.

**A table beside the log, the shape ADR 210 chose.** One row per live
prediction: the research event its slot resolves to, and the later
prediction already on that event. `outcomes` resolves the live row through
the link; the readers that measure the model skip the later row, because
ADR 195 makes the first score a signal receives its record.

`event_id` is nullable because it means nothing on serving: event ids are
minted per store (ADR 163), so sync ships it NULL and serving reads only
the two prediction ids, which sync keeps (`predictions` syncs on `id`).

`ON DELETE CASCADE` from `predictions` on the live row, as ADR 210 does:
`cscan predict --clear` deletes a generation, and a link from a deleted row
has nothing left to say. `superseded_prediction_id` carries no foreign key:
deleting the later row leaves a link that still resolves the live one.

Applies to both databases (ADR 053).
"""

from __future__ import annotations

from alembic import op

revision = "b5d2f8e41a97"
down_revision = "e9c47a1b3d26"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE forward_log_slot_links (
            prediction_id            bigint PRIMARY KEY
                REFERENCES predictions(id) ON DELETE CASCADE,
            event_id                 bigint,
            superseded_prediction_id bigint      NOT NULL,
            linked_at                timestamptz NOT NULL DEFAULT now(),
            run_id                   text        NOT NULL,
            git_sha                  text        NOT NULL
        )
        """
    )
    # Readers skip a superseded row with `NOT EXISTS (... WHERE
    # superseded_prediction_id = p.id)`; without an index that is a scan
    # per prediction.
    op.execute(
        "CREATE INDEX forward_log_slot_links_superseded "
        "ON forward_log_slot_links (superseded_prediction_id)"
    )
    # The serving web role reads it by grant, like `forward_log_exclusions`.
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'capscan_ro') THEN "
        "GRANT SELECT ON forward_log_slot_links TO capscan_ro; END IF; END $$"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS forward_log_slot_links")
