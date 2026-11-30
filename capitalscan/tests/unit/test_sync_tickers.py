"""`run_ticker_sync`: ship named tickers to serving while the poller runs.

`add-ticker --ship` calls it so a new name reaches the site minutes after
it is built, not at the next nightly. Unlike `run_sync` it may run during a
live session, and three properties of the full sync are wrong for that:

- **It resets no sequence.** `_reset_sequences` calls `setval(seq,
  max(id))`, which moves a sequence backwards past an id the poller has
  drawn and not yet committed. The poller's next insert then collides.
  Neither scoped table needs it: `events.id` is dropped so serving assigns
  its own (ADR 163), and research's `predictions.id` sits below
  `serving_id_floor`, where serving never mints.
- **It never writes `serving_config`** or pins the hash. That row is the
  cutover (ADR 115), and it blanked the site twice on 2026-09-10.
- **`universe` is written last.** Search reads `v_universe`, so a ship that
  dies halfway leaves a ticker nobody can find instead of one that looks
  complete with half its rows.

No database here: both engines are stubbed.
"""

from __future__ import annotations

import contextlib
from datetime import date

import pandas as pd
import pytest

from capitalscan.jobs import sync as sync_mod
from capitalscan.tests.conftest import DEFAULT_CONFIG_HASH

TODAY = date(2026, 11, 29)
CUTOFF = sync_mod.cutoff_date(today=TODAY)
SHIPPED_ORDER = ["tickers", "bars", "indicators", "runs", "events", "predictions", "universe"]


def _tables() -> dict[str, sync_mod.SyncTable]:
    return {t.name: t for t in sync_mod._ticker_tables(CUTOFF, DEFAULT_CONFIG_HASH)}


def test_universe_is_the_last_write():
    assert [t.name for t in sync_mod._ticker_tables(CUTOFF, DEFAULT_CONFIG_HASH)] == SHIPPED_ORDER


def test_no_shared_table_is_shipped():
    # `serving_config` is the cutover; the rest are per generation or per
    # session, not per ticker, and the nightly owns them.
    names = set(_tables())
    for shared in ("serving_config", "cell_stats", "benchmarks", "signal_reports", "outcomes"):
        assert shared not in names


@pytest.mark.parametrize("name", SHIPPED_ORDER)
def test_every_table_is_scoped_to_the_named_tickers(name):
    assert ":only_tickers" in _tables()[name].sql


@pytest.mark.parametrize("name", ["bars", "indicators", "events", "universe", "predictions"])
def test_keys_remaps_and_exact_columns_match_the_full_sync(name):
    # Derived from `_tables`, so a change there cannot leave the two
    # disagreeing about how a row is keyed or which ints need text.
    full = {t.name: t for t in sync_mod._tables(CUTOFF, DEFAULT_CONFIG_HASH)}[name]
    scoped = _tables()[name]
    assert scoped.key == full.key
    assert scoped.remaps == full.remaps
    assert scoped.helper_columns == full.helper_columns
    assert scoped.exact_int_columns == full.exact_int_columns


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------


class _Conn:
    def __init__(self, log: list):
        self._log = log

    def execution_options(self, **kwargs):
        if "isolation_level" in kwargs:
            self._log.append(("isolation", kwargs["isolation_level"]))
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, statement, params=None):
        self._log.append(("execute", str(statement)))


class _Engine:
    def __init__(self, log: list):
        self._log = log

    def connect(self):
        return _Conn(self._log)

    def begin(self):
        raise AssertionError("a ticker ship must not open a write transaction of its own")


def _forbid(name):
    def _boom(*a, **k):
        raise AssertionError(f"{name} must not run during a ticker ship")

    return _boom


@pytest.fixture
def shipped(monkeypatch) -> dict:
    out: dict = {"read": [], "written": [], "log": []}

    def _read_sql(statement, con, params=None, chunksize=None):
        out["read"].append(dict(params or {}))
        frame = pd.DataFrame({"ticker": ["CRSR"]})
        return iter([frame]) if chunksize else frame

    def _copy_upsert(engine, table_name, frame, conflict_cols, **kwargs):
        out["written"].append(table_name)
        return len(frame)

    @contextlib.contextmanager
    def _run_job(engine, job, params):
        out["job"] = (job, params)

        class _Report:
            run_id = "t"
            rows_written = 0
            notes = None

        yield _Report()

    monkeypatch.setattr(sync_mod.pd, "read_sql", _read_sql)
    monkeypatch.setattr(sync_mod.db_io, "copy_upsert", _copy_upsert)
    monkeypatch.setattr(sync_mod, "_prepare_chunk", lambda chunk, target, table: chunk)
    monkeypatch.setattr(sync_mod, "_refuse_self_sync", lambda s, t: out.setdefault("refused", 1))
    monkeypatch.setattr(sync_mod, "run_job", _run_job)
    for name in ("_reset_sequences", "_pin_config_hash", "prune_serving"):
        monkeypatch.setattr(sync_mod, name, _forbid(name))
    return out


def _ship(shipped, tickers=("crsr",)):
    log = shipped["log"]
    return sync_mod.run_ticker_sync(
        list(tickers),
        source=_Engine(log),
        target=_Engine(log),
        config_hash=DEFAULT_CONFIG_HASH,
        today=TODAY,
    )


def test_writes_in_foreign_key_order_with_universe_last(shipped):
    _ship(shipped)
    assert shipped["written"] == SHIPPED_ORDER


def test_the_tickers_reach_every_query_upper_cased(shipped):
    _ship(shipped)
    assert shipped["read"] and all(p["only_tickers"] == ["CRSR"] for p in shipped["read"])


def test_the_bounds_are_unset_so_each_table_ships_whole_from_the_cutoff(shipped):
    _ship(shipped)
    for params in shipped["read"]:
        for bound in (*sync_mod.BOUND_KEYS, "events_modified_since"):
            assert params[bound] is None
        assert params["bars_backfill"] == [] and params["indicators_backfill"] == []


def test_reads_one_read_only_snapshot(shipped):
    _ship(shipped)
    assert ("isolation", "REPEATABLE READ") in shipped["log"]
    assert any(e == ("execute", "SET TRANSACTION READ ONLY") for e in shipped["log"])


def test_refuses_a_self_sync_and_records_its_own_job(shipped):
    _ship(shipped)
    assert shipped["refused"] == 1
    assert shipped["job"] == ("sync_tickers", {"tickers": ["CRSR"], "cutoff": str(CUTOFF)})


def test_reports_rows_per_table(shipped):
    report = _ship(shipped)
    assert report.rows == dict.fromkeys(SHIPPED_ORDER, 1)
    assert report.total == len(SHIPPED_ORDER)


def test_no_tickers_is_an_error(shipped):
    with pytest.raises(ValueError):
        _ship(shipped, tickers=())
    assert shipped["written"] == []
