"""ADR 215: every `DELETE FROM events` leaves a slot record for the prune.

No database: the trigger body and the DDL are module constants and calls the
test reads back. What it pins is the shape that makes the record complete
and small: a statement trigger with a transition table, the shipped entry
kinds only, and the live generation only unless that setting is unset.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

_MIGRATION = (
    Path(__file__).resolve().parents[3]
    / "db"
    / "migrations"
    / "versions"
    / "c7e4a2d91b58_events_deleted.py"
)


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("events_deleted_migration", _MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load()


def _upgrade_sql(monkeypatch) -> list[str]:
    calls: list[str] = []
    monkeypatch.setattr(m.op, "execute", lambda sql: calls.append(str(sql)), raising=False)
    m.upgrade()
    return calls


def test_it_follows_the_head_it_was_written_against() -> None:
    assert m.down_revision == "b5d2f8e41a97"


def test_the_trigger_fires_once_per_statement_with_the_deleted_rows(monkeypatch) -> None:
    """Per row, a 40k-row rebuild delete would call the function 40k times."""
    trigger = next(s for s in _upgrade_sql(monkeypatch) if "CREATE TRIGGER" in s)
    assert "AFTER DELETE ON events" in trigger
    assert "REFERENCING OLD TABLE AS gone" in trigger
    assert "FOR EACH STATEMENT" in trigger


def test_the_record_carries_the_whole_slot_key_and_the_type() -> None:
    body = m.LOG_FUNCTION
    for column in ("config_hash", "ticker", "signal_date", "side", "entry_kind", "signal_type"):
        assert f"o.{column}" in body
    assert "FROM gone o" in body


def test_only_the_kinds_sync_ships_are_recorded() -> None:
    assert "o.entry_kind IN ('next_open', 'touch')" in m.LOG_FUNCTION


def test_a_superseded_generation_drop_records_nothing_but_an_unset_setting_records_all() -> None:
    """Filtering on the live hash keeps a generation drop out; an unset
    setting must fail toward recording, never toward a missed delete."""
    body = m.LOG_FUNCTION
    assert "current_setting('capitalscan.default_config_hash', true)" in body
    assert "(live IS NULL OR o.config_hash = live)" in body


def test_the_prune_reads_by_hash_and_time(monkeypatch) -> None:
    ddl = _upgrade_sql(monkeypatch)
    assert any("ON events_deleted (config_hash, deleted_at)" in s for s in ddl)


def test_downgrade_removes_trigger_function_and_table(monkeypatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(m.op, "execute", lambda sql: calls.append(str(sql)), raising=False)
    m.downgrade()
    assert calls == [
        "DROP TRIGGER IF EXISTS events_log_deleted ON events",
        "DROP FUNCTION IF EXISTS public.events_log_deleted()",
        "DROP TABLE IF EXISTS events_deleted",
    ]
