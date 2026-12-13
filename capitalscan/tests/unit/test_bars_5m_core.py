"""`core.bars_5m`: what a night fetches, how a split is settled, and the
reader's scale (ADR 218).

Numbers come from the 2026-12-13 probe of Yahoo's 5-minute series against
the stored daily bars (BACKLOG): prices adjusted through the fetch day
(SOXX 3:1 at 1.0000), volume as traded, CBSH's 1.05 of 12-01 leaving one
day 1.05 high.
"""

from __future__ import annotations

from datetime import date, time

import pandas as pd
import pytest

from capitalscan.core import bars_5m as core
from capitalscan.core.config import DEFAULT_FIVE_MINUTE_BARS

ET = "America/New_York"
TODAY = date(2026, 12, 13)
FRIDAY = date(2026, 12, 11)
THURSDAY = date(2026, 12, 10)


def _et(day: date, hhmm: str) -> pd.Timestamp:
    return pd.Timestamp(f"{day} {hhmm}", tz=ET)


def _bars(
    ticker: str, rows: list[tuple[pd.Timestamp, float, float, float, float, float]]
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"ticker": ticker, "ts": ts, "open": o, "high": h, "low": lo, "close": c, "volume": v}
            for ts, o, h, lo, c, v in rows
        ]
    )


class TestSessionGeometry:
    def test_a_regular_session_ends_on_the_1555_bar(self) -> None:
        assert core.last_bar_start(FRIDAY, early_close=False) == _et(FRIDAY, "15:55")

    def test_a_half_day_ends_on_the_1255_bar(self) -> None:
        half = date(2026, 11, 27)
        assert core.last_bar_start(half, early_close=True) == _et(half, "12:55")

    def test_session_days_read_the_date_in_new_york(self) -> None:
        # 15:55 ET on Friday is 20:55 UTC: the same session either way.
        utc = pd.Series([pd.Timestamp("2026-12-11 20:55", tz="UTC")])
        assert list(core.session_days(utc)) == [FRIDAY]
        # A naive stamp is read as UTC, the way Postgres stores timestamptz.
        naive = pd.Series([pd.Timestamp("2026-12-12 02:00")])
        assert list(core.session_days(naive)) == [FRIDAY]


class TestPlanFetch:
    LAST = _et(FRIDAY, "15:55")

    def _plan(self, latest: dict) -> core.FetchPlan:
        return core.plan_fetch(latest, self.LAST, TODAY)

    def test_a_ticker_with_nothing_stored_gets_the_whole_window(self) -> None:
        plan = self._plan({"AAPL": None})
        assert plan.starts == {date(2026, 10, 15): ["AAPL"]}
        assert plan.lost == []

    def test_a_ticker_holding_the_last_bar_is_complete(self) -> None:
        plan = self._plan({"AAPL": self.LAST})
        assert plan.starts == {}
        assert plan.complete == ["AAPL"]

    def test_a_ticker_read_back_in_utc_is_still_complete(self) -> None:
        plan = self._plan({"AAPL": pd.Timestamp("2026-12-11 20:55", tz="UTC")})
        assert plan.complete == ["AAPL"]

    def test_a_finished_session_starts_the_next_fetch_the_day_after(self) -> None:
        plan = self._plan({"AAPL": _et(THURSDAY, "15:55")})
        assert plan.starts == {FRIDAY: ["AAPL"]}

    def test_a_partial_session_is_fetched_again_from_its_start(self) -> None:
        plan = self._plan({"AAPL": _et(THURSDAY, "11:05")})
        assert plan.starts == {THURSDAY: ["AAPL"]}

    def test_a_gap_older_than_the_window_is_reported_lost(self) -> None:
        plan = self._plan({"AAPL": _et(date(2026, 9, 30), "15:55")})
        assert plan.starts == {date(2026, 10, 15): ["AAPL"]}
        assert plan.lost == ["AAPL"]

    def test_tickers_sharing_a_start_share_a_fetch(self) -> None:
        plan = self._plan(
            {
                "MSFT": _et(THURSDAY, "15:55"),
                "AAPL": _et(THURSDAY, "15:55"),
                "NEW": None,
                "DONE": self.LAST,
            }
        )
        assert plan.starts == {date(2026, 10, 15): ["NEW"], FRIDAY: ["AAPL", "MSFT"]}
        assert plan.tickers == ["AAPL", "MSFT", "NEW"]
        assert plan.complete == ["DONE"]

    def test_the_window_is_59_days(self) -> None:
        # A 60-day start failed on 2026-12-13; 59 returned 41 sessions.
        assert DEFAULT_FIVE_MINUTE_BARS.window_days == 59


class TestCandidateFactors:
    def test_one_split(self) -> None:
        assert core.candidate_factors([3.0]) == pytest.approx([1 / 3, 1.0, 3.0])

    def test_two_splits_include_each_and_their_product(self) -> None:
        got = core.candidate_factors([1.061, 0.9535])
        for f in (1.0, 1.061, 0.9535, 1.061 * 0.9535, 1 / 1.061, 1 / 0.9535):
            assert any(abs(g - f) < 1e-9 for g in got)


class TestSplitDivisors:
    SPLITS = pd.DataFrame({"ex_date": [date(2026, 11, 5)], "ratio": [3.0]})

    def _day(self, d: date, high: float, low: float) -> pd.DataFrame:
        return _bars(
            "SOXX",
            [
                (_et(d, "09:30"), low + 1, high, low, low + 2, 1000.0),
                (_et(d, "09:35"), low + 2, high - 1, low + 1, low + 1.5, 900.0),
            ],
        )

    def test_no_split_leaves_every_bar_as_fetched(self) -> None:
        bars = self._day(date(2026, 11, 3), 110.0, 100.0)
        divisor, rejected = core.split_divisors(bars, self.SPLITS.iloc[0:0], pd.DataFrame(), 0.005)
        assert list(divisor) == [1.0, 1.0]
        assert rejected == set()

    def test_a_day_yahoo_already_adjusted_keeps_divisor_one(self) -> None:
        # SOXX before its 3:1: 5-minute high and low equal the stored daily.
        bars = self._day(date(2026, 11, 3), 110.0, 100.0)
        daily = pd.DataFrame({"d": [date(2026, 11, 3)], "high": [110.0], "low": [100.0]})
        divisor, rejected = core.split_divisors(bars, self.SPLITS, daily, 0.005)
        assert list(divisor) == [1.0, 1.0]
        assert rejected == set()

    def test_a_day_yahoo_left_unadjusted_is_divided(self) -> None:
        # CBSH's one day at 1.05 before its 1.05 split of 12-01.
        splits = pd.DataFrame({"ex_date": [date(2026, 12, 1)], "ratio": [1.05]})
        bars = self._day(date(2026, 11, 28), 105.0, 94.5)
        daily = pd.DataFrame({"d": [date(2026, 11, 28)], "high": [100.0], "low": [90.0]})
        divisor, rejected = core.split_divisors(bars, splits, daily, 0.005)
        assert list(divisor) == pytest.approx([1.05, 1.05])
        assert rejected == set()

    def test_the_widest_probed_miss_still_matches(self) -> None:
        # SITM's 0.9962 of its daily high, the probe's widest.
        bars = self._day(date(2026, 11, 3), 99.62, 90.0)
        daily = pd.DataFrame({"d": [date(2026, 11, 3)], "high": [100.0], "low": [90.0]})
        divisor, rejected = core.split_divisors(bars, self.SPLITS, daily, 0.005)
        assert list(divisor) == [1.0, 1.0]
        assert rejected == set()

    def test_high_and_low_naming_different_factors_rejects_the_day(self) -> None:
        bars = self._day(date(2026, 11, 3), 330.0, 100.0)
        daily = pd.DataFrame({"d": [date(2026, 11, 3)], "high": [110.0], "low": [100.0]})
        _, rejected = core.split_divisors(bars, self.SPLITS, daily, 0.005)
        assert rejected == {date(2026, 11, 3)}

    def test_a_pending_day_without_a_daily_bar_is_rejected_not_guessed(self) -> None:
        bars = self._day(date(2026, 11, 3), 110.0, 100.0)
        _, rejected = core.split_divisors(bars, self.SPLITS, pd.DataFrame(), 0.005)
        assert rejected == {date(2026, 11, 3)}

    def test_a_day_after_the_ex_date_is_not_tested(self) -> None:
        # Nothing pending: the bar is on the fetch day's scale whatever the
        # daily bar says, and the range guard handles gross misses.
        bars = self._day(date(2026, 11, 6), 200.0, 100.0)
        daily = pd.DataFrame({"d": [date(2026, 11, 6)], "high": [110.0], "low": [100.0]})
        divisor, rejected = core.split_divisors(bars, self.SPLITS, daily, 0.005)
        assert list(divisor) == [1.0, 1.0]
        assert rejected == set()

    def test_a_bad_ratio_is_ignored(self) -> None:
        splits = pd.DataFrame({"ex_date": [date(2026, 11, 5)], "ratio": [0.0]})
        bars = self._day(date(2026, 11, 3), 110.0, 100.0)
        divisor, rejected = core.split_divisors(bars, splits, pd.DataFrame(), 0.005)
        assert list(divisor) == [1.0, 1.0]
        assert rejected == set()


class TestValidate:
    def test_good_bars_pass_and_zero_volume_stays(self) -> None:
        # Zero-volume bars are real moves at this grain: 17 for AAPL in the
        # probe, none flat.
        bars = _bars(
            "AAPL",
            [
                (_et(FRIDAY, "09:30"), 100.0, 101.0, 99.0, 100.5, 5000.0),
                (_et(FRIDAY, "09:35"), 100.5, 100.9, 100.2, 100.4, 0.0),
            ],
        )
        clean, rejects = core.validate_5m(bars)
        assert len(clean) == 2
        assert rejects == []

    @pytest.mark.parametrize(
        ("row", "rule"),
        [
            ((float("nan"), 101.0, 99.0, 100.0, 10.0), "null_price"),
            ((100.0, 101.0, 0.0, 100.0, 10.0), "non_positive_price"),
            ((100.0, 99.0, 101.0, 100.0, 10.0), "high_lt_low"),
            ((100.0, 101.0, 99.0, 102.0, 10.0), "close_outside_range"),
            ((98.0, 101.0, 99.0, 100.0, 10.0), "open_outside_range"),
        ],
    )
    def test_each_unstorable_bar_is_rejected_with_its_rule(self, row: tuple, rule: str) -> None:
        bars = _bars("AAPL", [(_et(FRIDAY, "09:30"), *row)])
        clean, rejects = core.validate_5m(bars)
        assert clean.empty
        assert [r["rule"] for r in rejects] == [rule]
        assert rejects[0]["severity"] == "reject"
        assert rejects[0]["payload"]["interval"] == "5m"

    def test_flat_zero_volume_filler_is_rejected(self) -> None:
        bars = _bars(
            "AAPL",
            [
                (_et(FRIDAY, "09:30"), 100.0, 101.0, 99.0, 100.0, 5000.0),
                (_et(FRIDAY, "09:35"), 100.0, 100.0, 100.0, 100.0, 0.0),
            ],
        )
        clean, rejects = core.validate_5m(bars)
        assert list(clean["ts"]) == [_et(FRIDAY, "09:30")]
        assert [r["rule"] for r in rejects] == ["flat_zero_volume_bar"]

    def test_a_flat_first_bar_has_nothing_to_copy_and_stays(self) -> None:
        bars = _bars("AAPL", [(_et(FRIDAY, "09:30"), 100.0, 100.0, 100.0, 100.0, 0.0)])
        clean, rejects = core.validate_5m(bars)
        assert len(clean) == 1
        assert rejects == []

    def test_empty_in_empty_out(self) -> None:
        clean, rejects = core.validate_5m(pd.DataFrame())
        assert clean.empty
        assert rejects == []


class TestCurrentScale:
    SPLITS = pd.DataFrame(
        {
            "ticker": ["SOXX", "MSFT"],
            "ex_date": [date(2026, 11, 5), date(2026, 11, 5)],
            "ratio": [3.0, 2.0],
        }
    )

    def _stored(self, session: date, fetched_on: date) -> pd.DataFrame:
        frame = _bars("SOXX", [(_et(session, "10:00"), 300.0, 303.0, 297.0, 301.5, 1200.0)])
        return frame.assign(fetched_on=fetched_on)

    def test_a_bar_fetched_before_a_split_is_divided_and_its_volume_multiplied(self) -> None:
        got = core.to_current_scale(self._stored(date(2026, 11, 3), date(2026, 11, 3)), self.SPLITS)
        assert list(got[["open", "high", "low", "close"]].iloc[0]) == [100.0, 101.0, 99.0, 100.5]
        assert got["volume"].iloc[0] == 3600

    def test_a_backfilled_bar_keeps_its_prices_and_scales_its_volume(self) -> None:
        # Fetched after the ex-date: Yahoo already served the price adjusted,
        # and the volume as traded.
        got = core.to_current_scale(
            self._stored(date(2026, 11, 3), date(2026, 12, 13)), self.SPLITS
        )
        assert got["close"].iloc[0] == 301.5
        assert got["volume"].iloc[0] == 3600

    def test_a_bar_after_the_split_is_unchanged(self) -> None:
        got = core.to_current_scale(self._stored(date(2026, 11, 6), date(2026, 11, 6)), self.SPLITS)
        assert got["close"].iloc[0] == 301.5
        assert got["volume"].iloc[0] == 1200

    def test_another_tickers_split_does_not_apply(self) -> None:
        frame = self._stored(date(2026, 11, 3), date(2026, 11, 3)).assign(ticker="AAPL")
        got = core.to_current_scale(frame, self.SPLITS)
        assert got["close"].iloc[0] == 301.5
        assert got["volume"].iloc[0] == 1200

    def test_no_splits_returns_a_copy(self) -> None:
        frame = self._stored(date(2026, 11, 3), date(2026, 11, 3))
        got = core.to_current_scale(frame, self.SPLITS.iloc[0:0])
        assert got.equals(frame)
        assert got is not frame


def test_the_last_regular_bar_is_1555() -> None:
    assert core.last_bar_time(early_close=False) == time(15, 55)
