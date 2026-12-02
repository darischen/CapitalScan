"""ADR 213: a live prediction whose event another prediction owns is scored
through its slot, and the later of the two is not measured.

489 live rows sat unscored on 2026-11-29: Yahoo revised a bar after the
13:15 fetch, research wrote the event on a later run, its own `predict`
scored it, and the live row could no longer link (one event, one
prediction; ADR 195 forbids rewriting either).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from capitalscan.jobs import backup, exclusions, outcomes, sync

REPO = Path(__file__).resolve().parents[3]
T0 = pd.Timestamp("2026-11-20 18:00", tz="UTC")


def _collided(rows: list[tuple[int, int, pd.Timestamp]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["id", "slot_event_id", "created_at"])


def _owners(rows: list[tuple[int, int, pd.Timestamp]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["slot_event_id", "owner_id", "owner_created_at"])


class TestPlan:
    def test_a_live_row_written_first_links_to_its_slot(self) -> None:
        links, owner_first = sync.plan_slot_links(
            _collided([(1_000_000_007, 55, T0)]),
            _owners([(55, 901, T0 + pd.Timedelta(hours=3))]),
        )
        assert links.to_dict("records") == [
            {"id": 1_000_000_007, "slot_event_id": 55, "owner_id": 901}
        ]
        assert owner_first == 0

    def test_an_owner_written_first_stays_the_record(self) -> None:
        """ADR 195: the first score a signal receives is its record."""
        links, owner_first = sync.plan_slot_links(
            _collided([(1_000_000_007, 55, T0)]),
            _owners([(55, 901, T0 - pd.Timedelta(hours=1))]),
        )
        assert links.empty
        assert owner_first == 1

    def test_two_live_rows_on_one_event_link_neither(self) -> None:
        """A pick between them would be a guess (ADR 191)."""
        links, _ = sync.plan_slot_links(
            _collided([(1_000_000_007, 55, T0), (1_000_000_008, 55, T0)]),
            _owners([(55, 901, T0 + pd.Timedelta(hours=3))]),
        )
        assert links.empty

    def test_nothing_collided_plans_nothing(self) -> None:
        links, owner_first = sync.plan_slot_links(_collided([]), _owners([]))
        assert links.empty and owner_first == 0


class TestWrite:
    def test_insert_only_and_never_after_an_outcome(self) -> None:
        sql = sync.SLOT_LINK_WRITE_SQL
        assert "INSERT INTO forward_log_slot_links" in sql
        assert "ON CONFLICT (prediction_id) DO NOTHING" in sql
        assert "NOT EXISTS (SELECT 1 FROM outcomes o WHERE o.prediction_id = m.id)" in sql

    def test_a_linked_row_is_not_read_for_relinking_again(self) -> None:
        assert "forward_log_slot_links s WHERE s.prediction_id = p.id" in sync.RELINK_READ_SQL


class TestReaders:
    def test_the_score_skips_a_superseded_row(self) -> None:
        assert exclusions.NOT_SUPERSEDED in outcomes.SCORE_SQL

    @pytest.mark.parametrize("path", ["web/lib/reliability.ts", "web/lib/ticker.ts"])
    def test_each_web_reader_filters_on_the_shared_clause(self, path: str) -> None:
        text = (REPO / path).read_text(encoding="utf-8")
        assert "${NOT_SUPERSEDED}" in text
        reliability = (REPO / "web/lib/reliability.ts").read_text(encoding="utf-8")
        assert f'"{exclusions.NOT_SUPERSEDED}"' in reliability

    def test_both_reliability_queries_filter(self) -> None:
        text = (REPO / "web/lib/reliability.ts").read_text(encoding="utf-8")
        assert text.count("AND ${NOT_SUPERSEDED}") == 2


class TestServingAndBackup:
    def test_it_ships_after_predictions_with_no_event_id(self) -> None:
        """Event ids are minted per store (ADR 163)."""
        tables = sync._tables(date(1996, 8, 27), "86e91448a65aa40b")
        names = [t.name for t in tables]
        assert names.index("predictions") < names.index("forward_log_slot_links")
        (table,) = [t for t in tables if t.name == "forward_log_slot_links"]
        assert "NULL::bigint AS event_id" in table.sql
        assert table.key == ("prediction_id",)

    def test_it_is_in_the_daily_backup(self) -> None:
        assert "forward_log_slot_links" in backup.TABLES
