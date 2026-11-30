"""ADR 211: `cofire_count` reaches serving through `event_cofire`.

The migration rewrites three live views by two exact edits and changes the
`modified_at` trigger by one line. These tests pin both without a database:
the rewrite helpers are pure string functions, and the trigger body is built
by a function the test can call.
"""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path
from types import ModuleType

import pytest

from capitalscan.jobs import sync

_MIGRATION = (
    Path(__file__).resolve().parents[3]
    / "db"
    / "migrations"
    / "versions"
    / "d5e81c3a7f02_event_cofire.py"
)


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("event_cofire_migration", _MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load()

# The shape `pg_get_viewdef(..., true)` returns, trimmed to the parts the
# rewrite touches. Taken from `v_watchlist` on research, 2026-11-29.
_VIEW = (
    " SELECT e.ticker,\n"
    "    e.signal_date,\n"
    "    e.cofire_count,\n"
    "    t.sector\n"
    "   FROM events e\n"
    "     JOIN tickers t ON t.ticker = e.ticker\n"
    "  WHERE e.in_watch;"
)


def test_the_rewrite_reads_the_count_from_event_cofire() -> None:
    out = m.to_event_cofire(_VIEW, "v_watchlist")
    assert "ec.cofire_count," in out
    assert "e.cofire_count," not in out.replace("ec.cofire_count,", "")
    assert "LEFT JOIN event_cofire ec ON ec.config_hash = e.config_hash" in out
    assert "ec.signal_date = e.signal_date AND ec.signal_type = e.signal_type" in out


def test_the_join_is_left_so_an_unfinalized_event_keeps_its_row() -> None:
    """A live event no weekly has counted yet has no `event_cofire` row. An
    inner join would drop it from the screener; a left join shows NULL,
    which is what `events.cofire_count` showed for it before."""
    out = m.to_event_cofire(_VIEW, "v_watchlist")
    assert " LEFT JOIN event_cofire " in out
    assert " JOIN event_cofire " not in out.replace(" LEFT JOIN event_cofire ", "")


def test_the_downgrade_restores_the_definition_exactly() -> None:
    assert m.to_events_column(m.to_event_cofire(_VIEW, "v"), "v") == _VIEW


@pytest.mark.parametrize(
    "body",
    [
        _VIEW.replace("    e.cofire_count,\n", ""),
        _VIEW.replace("    e.cofire_count,\n", "    e.cofire_count,\n    e.cofire_count,\n"),
        _VIEW.replace("   FROM events e\n", "   FROM public.events e\n"),
    ],
    ids=["column-missing", "column-twice", "from-clause-drifted"],
)
def test_a_drifted_view_fails_the_migration_instead_of_half_applying(body: str) -> None:
    with pytest.raises(RuntimeError, match="drifted"):
        m.to_event_cofire(body, "v_watchlist")


def test_the_trigger_ignores_cofire_count_after_the_upgrade() -> None:
    body = m._stamp_function(ignore_cofire=True)
    assert "probe.cofire_count := OLD.cofire_count;" in body
    # The two exemptions that were already there stay.
    assert "probe.modified_at := OLD.modified_at;" in body
    assert "probe.run_id := OLD.run_id;" in body


def test_the_downgrade_trigger_is_the_original() -> None:
    assert "cofire_count" not in m._stamp_function(ignore_cofire=False)


def test_the_three_views_are_the_ones_that_read_the_count() -> None:
    assert m.COFIRE_VIEWS == ("v_screen", "v_screen_live", "v_watchlist")


def test_sync_ships_event_cofire_after_events_and_before_the_pin() -> None:
    tables = sync._tables(date(2000, 1, 1), "abc123")
    names = [t.name for t in tables]
    assert "event_cofire" in names
    assert names.index("events") < names.index("event_cofire") < names.index("serving_config")
    table = tables[names.index("event_cofire")]
    assert table.key == ("config_hash", "signal_date", "signal_type")
    assert "WHERE config_hash = :config_hash" in table.sql
