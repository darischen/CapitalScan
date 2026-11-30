r"""a queue for tickers requested from the site

Revision ID: e9c47a1b3d26
Revises: d5e81c3a7f02
Create Date: 2026-11-30 02:00:00.000000

ADR 212.

The site's search can now ask for a ticker it does not have. The web app
writes one row here on **serving**, behind a password checked on the server;
a timer on `wivie` reads the queue, runs `cscan add-ticker SYM --ship`, and
writes the outcome back. Nothing else in the web app writes anywhere.

**Serving only in practice, both stores by `cscan db migrate`.** Research
gets the same empty table so the two schemas stay one schema (ADR 053);
nothing writes it there.

**One open request per symbol.** The partial unique index makes a second
request for a name already `pending` or `running` fail on insert, which the
API reports as "already queued" instead of queueing it twice.

**Statuses:** `pending` (written by the web app), `running` (the worker took
it), `done`, `failed` (add-ticker exited non-zero; `detail` holds its last
lines), `rejected` (the worker refused before running anything: a fund
outside `ETF_TICKERS`, or a symbol Yahoo does not know).

**The web role gets no grant here.** It is created by hand on the Pi, with a
password that lives only in the Pi's `.env.local`, and given `SELECT, INSERT`
on this table alone (OPERATIONS, "Ticker requests from the site").

**Verify:**

    cscan db status
    psql -c '\d ticker_requests'
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Union

from alembic import op

revision: str = "e9c47a1b3d26"
down_revision: Union[str, Sequence[str], None] = "d5e81c3a7f02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE ticker_requests (
            id           bigserial   PRIMARY KEY,
            symbol       text        NOT NULL CHECK (symbol ~ '^[A-Z\\^][A-Z0-9.\\-]{0,9}$'),
            status       text        NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'running', 'done', 'failed', 'rejected')),
            detail       text,
            requested_at timestamptz NOT NULL DEFAULT now(),
            started_at   timestamptz,
            finished_at  timestamptz
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX ticker_requests_one_open ON ticker_requests (symbol) "
        "WHERE status IN ('pending', 'running')"
    )
    op.execute("CREATE INDEX ticker_requests_symbol ON ticker_requests (symbol, requested_at DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS ticker_requests")
