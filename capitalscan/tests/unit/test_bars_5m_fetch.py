"""`yahoo.fetch_bars_5m_many` (ADR 218). No network: the download is stubbed.

Shapes from the 2026-12-13 probe: bars from 09:30 to 15:55 ET, and a
multi-ticker frame padding a symbol with NaN rows where another symbol
traded (CBSH, 13 in 59 days).
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from capitalscan.jobs.fetch import yahoo

START = date(2026, 10, 15)
END = date(2026, 12, 13)


def _raw(tickers: list[str], times: list[str], pad: dict[str, list[int]] | None = None):
    """`yf.download(..., interval='5m', group_by='ticker')`: a UTC index and
    a (ticker, field) column MultiIndex. `pad` blanks rows for a ticker."""
    idx = pd.DatetimeIndex([pd.Timestamp(t, tz="America/New_York") for t in times]).tz_convert(
        "UTC"
    )
    data = {}
    for t in tickers:
        for field in ("Open", "High", "Low", "Close", "Adj Close", "Volume"):
            values = [100.0 + i for i in range(len(times))]
            for i in (pad or {}).get(t, []):
                values[i] = np.nan
            data[(t, field)] = values
    return pd.DataFrame(data, index=idx, columns=pd.MultiIndex.from_tuples(list(data)))


SESSION = ["2026-12-11 09:30", "2026-12-11 09:35", "2026-12-11 15:55", "2026-12-11 16:00"]


def test_the_session_is_cut_at_1555_and_kept_in_new_york_time() -> None:
    got = yahoo._shape_5m(_raw(["AAA"], SESSION)["AAA"], "AAA")
    stamps = [ts.strftime("%H:%M") for ts in got["ts"]]
    assert stamps == ["09:30", "09:35", "15:55"]
    assert str(got["ts"].dt.tz) == "America/New_York"


def test_padding_rows_are_dropped_not_logged() -> None:
    got = yahoo._shape_5m(_raw(["CBSH"], SESSION, pad={"CBSH": [1]})["CBSH"], "CBSH")
    assert [ts.strftime("%H:%M") for ts in got["ts"]] == ["09:30", "15:55"]


def test_hourly_keeps_its_1600_cut() -> None:
    times = ["2026-12-11 15:30", "2026-12-11 16:00"]
    got = yahoo._shape_hourly(_raw(["AAA"], times)["AAA"], "AAA")
    assert len(got) == 2


def test_one_request_covers_the_batch_and_a_missing_symbol_is_asked_alone(monkeypatch) -> None:
    calls: list[list[str]] = []

    def _dl(tickers, start, end):  # noqa: ANN001, ANN202
        calls.append(list(tickers))
        return _raw(["AAA"], SESSION) if len(tickers) > 1 else _raw(list(tickers), SESSION)

    monkeypatch.setattr(yahoo, "_download_5m_batch", _dl)
    got = yahoo._fetch_5m_window_batch.__wrapped__(["AAA", "BBB"], START, END)
    assert calls == [["AAA", "BBB"], ["BBB"]]
    assert set(got["ticker"]) == {"AAA", "BBB"}


def test_many_splits_into_batches_and_returns_a_frame_per_ticker(monkeypatch) -> None:
    calls: list[tuple[list[str], date, date]] = []

    def _batch(tickers, start, end):  # noqa: ANN001, ANN202
        calls.append((list(tickers), start, end))
        return yahoo._shape_5m(_raw(list(tickers), SESSION)[tickers[0]], tickers[0])

    monkeypatch.setattr(yahoo, "_fetch_5m_window_batch", _batch)
    got = yahoo.fetch_bars_5m_many(["AAA", "BBB", "CCC"], START, END, batch_size=2)
    assert calls == [(["AAA", "BBB"], START, END), (["CCC"], START, END)]
    assert sorted(got) == ["AAA", "CCC"]
    assert list(got["AAA"]["ts"]) == sorted(got["AAA"]["ts"])


def test_a_batch_with_nothing_returns_nothing(monkeypatch) -> None:
    monkeypatch.setattr(
        yahoo, "_fetch_5m_window_batch", lambda t, s, e: yahoo._empty_hourly_frame()
    )
    assert yahoo.fetch_bars_5m_many(["AAA"], START, END) == {}


def test_the_cache_source_is_its_own() -> None:
    import inspect

    src = inspect.getsource(yahoo)
    assert '@cached(source="yahoo_5m_v1"' in src
