r"""Yahoo's 5-minute bars, captured nightly on the research machine

Revision ID: 223e1aa23b0f
Revises: c7e4a2d91b58
Create Date: 2026-12-13 06:00:00.000000

ADR 218.

**Why.** Yahoo serves 5-minute bars for the last 60 days and no longer, so a
session not captured inside that window is gone. The finest intraday series
research held was hourly. `cscan nightly` now fetches each session after its
close into this table (`jobs/bars_5m.py`), and the first run backfills the
59 days Yahoo serves.

**A table of its own, not rows in `bars`.** About 112,000 rows a session
against `bars`' ~1,500. Kept apart, nothing that reads `bars` changes, `cscan
sync` ships it by never naming it, and the workstation refresh can dump it
without its rows (`--exclude-table-data=bars_5m`, ADR 217).

**Columns.**

- `ts` is the bar's start, `timestamptz`. 09:30 to 15:55 ET.
- `open`/`high`/`low`/`close` are as Yahoo served them on `fetched_on`:
  split-adjusted through that day, not after it. `volume` is as traded,
  adjusted for nothing. `core.bars_5m.to_current_scale` brings both to
  today's scale with the splits recorded since.
- `run_id` names the `runs` row that wrote it, whose `git_sha` completes
  invariant 6, as for `bars`, `indicators` and `events`. No per-row
  `git_sha`: 40 bytes on ~28M rows a year buys nothing the join does not.
- The three CHECKs are `bars`' own. The foreign key to `tickers` is `bars`'
  too, `NO ACTION`, like every other one (nothing deletes a ticker).

**On serving** the table exists and stays empty, because `cscan db migrate`
applies to both stores and the two schemas must not differ
(`test_schema_drift.py`).

**Verify:**

    cscan db status
    psql -c '\d bars_5m'
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Union

from alembic import op

revision: str = "223e1aa23b0f"
down_revision: Union[str, Sequence[str], None] = "c7e4a2d91b58"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "CREATE TABLE bars_5m ("
        "  ticker text NOT NULL REFERENCES tickers(ticker),"
        "  ts timestamp with time zone NOT NULL,"
        "  open numeric(12,4) NOT NULL,"
        "  high numeric(12,4) NOT NULL,"
        "  low numeric(12,4) NOT NULL,"
        "  close numeric(12,4) NOT NULL,"
        "  volume bigint,"
        "  fetched_on date NOT NULL,"
        "  run_id text NOT NULL,"
        "  PRIMARY KEY (ticker, ts),"
        "  CHECK (high >= low),"
        "  CHECK (close >= low AND close <= high),"
        "  CHECK (open >= low AND open <= high)"
        ")"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS bars_5m")
