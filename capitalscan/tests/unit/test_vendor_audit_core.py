"""Stored daily closes against the vendor's, as spans the splits explain (ADR 216).

Every number is a real one, read on `wivie` on 2026-12-08 and 12-09:

    EMBJ  stored 19.6825 on 11-13, 18.77 on 11-16; Yahoo 78.73 then 18.90.
          4-for-1 ex 2026-11-16. Yahoo never applied its own split.
    LBRDA stored 93.5895 on 2025-07-03; Yahoo 99.860001. 1.067 ex 2025-07-15.
          Yahoo adjusts only 07-07 to 07-14, so its seam sits at 07-07.
    MSGS  stored/Yahoo 1.328 before 2026-07-17. 1.328 ex 2026-10-27: a
          short re-fetch spliced two scales three months before the split.
    AVB   stored/Yahoo 2.793 before 2026-07-17. 2.793 ex 2026-08-17.

The owner left EMBJ and LBRDA as they are (2026-12-09): the stored series
is the correct one. MSGS and AVB were repaired by hand on 2026-12-08.
"""

from __future__ import annotations

from datetime import date, timedelta
from math import isnan

import pandas as pd
import pytest

from capitalscan.core.config import VendorAuditParams
from capitalscan.core.vendor_audit import (
    STORED_UNADJUSTED,
    UNEXPLAINED,
    VENDOR_UNADJUSTED,
    Seam,
    Span,
    Split,
    TickerAudit,
    audit_ticker,
    classify_span,
    compare_closes,
    describe,
    describe_seam,
    mismatch_spans,
    needs_look,
    plan_history_write,
    render_report,
    summarize,
    uncovered_seams,
)

P = VendorAuditParams()


def _days(start: date, n: int) -> list[date]:
    return [start + timedelta(days=i) for i in range(n)]


def _frame(days: list[date], closes: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"day": days, "close": closes})


def _span(ratio: float, last: date, rows: int = 10, ticker: str = "T") -> Span:
    return Span(ticker=ticker, first=last - timedelta(days=rows), last=last, rows=rows, ratio=ratio)


class TestCompare:
    def test_each_stored_day_meets_the_vendor_close_for_that_day(self) -> None:
        d = _days(date(2026, 11, 10), 3)
        got = compare_closes(_frame(d, [20.0, 20.0, 19.0]), _frame(d[:2], [80.0, 20.0]))
        assert list(got["day"]) == d
        assert list(got["ratio"][:2]) == [0.25, 1.0]
        assert isnan(got["vendor"].iloc[2])

    def test_a_vendor_day_the_store_lacks_is_ignored(self) -> None:
        d = _days(date(2026, 11, 10), 3)
        got = compare_closes(_frame(d[:1], [20.0]), _frame(d, [20.0, 21.0, 22.0]))
        assert list(got["day"]) == d[:1]

    def test_a_duplicate_vendor_day_keeps_one_row(self) -> None:
        d = date(2026, 11, 10)
        got = compare_closes(_frame([d], [20.0]), _frame([d, d], [19.0, 20.0]))
        assert len(got) == 1
        assert got["ratio"].iloc[0] == 1.0


class TestSpans:
    def test_a_steady_ratio_is_one_span(self) -> None:
        d = _days(date(2026, 11, 2), 12)
        stored = [19.6825] * 10 + [18.77, 18.90]
        vendor = [78.73] * 10 + [18.77, 18.90]
        (s,) = mismatch_spans("EMBJ", compare_closes(_frame(d, stored), _frame(d, vendor)), P)
        assert (s.first, s.last, s.rows) == (d[0], d[9], 10)
        assert s.ratio == pytest.approx(0.25, abs=1e-6)
        assert s.kind == UNEXPLAINED

    def test_matching_days_produce_nothing(self) -> None:
        d = _days(date(2026, 11, 2), 5)
        closes = [10.0, 10.5, 10.2, 10.1, 10.0]
        jittered = [c * 1.004 for c in closes]  # inside close_tolerance
        assert mismatch_spans("X", compare_closes(_frame(d, closes), _frame(d, jittered)), P) == []

    def test_a_level_change_starts_a_new_span(self) -> None:
        d = _days(date(2026, 7, 1), 6)
        stored = [2.793 * 50] * 3 + [1.328 * 50] * 3
        vendor = [50.0] * 6
        spans = mismatch_spans("X", compare_closes(_frame(d, stored), _frame(d, vendor)), P)
        assert [(round(s.ratio, 3), s.rows) for s in spans] == [(2.793, 3), (1.328, 3)]

    def test_a_matching_day_ends_a_span(self) -> None:
        d = _days(date(2026, 7, 1), 5)
        stored = [2.0, 2.0, 1.0, 2.0, 2.0]
        vendor = [1.0] * 5
        spans = mismatch_spans("X", compare_closes(_frame(d, stored), _frame(d, vendor)), P)
        assert [(s.first, s.last) for s in spans] == [(d[0], d[1]), (d[3], d[4])]

    def test_a_day_the_vendor_lacks_does_not_split_a_span(self) -> None:
        # EMBJ: Yahoo serves no 2026-11-16 row at all.
        d = _days(date(2026, 11, 12), 3)
        compared = compare_closes(_frame(d, [5.0, 5.0, 5.0]), _frame([d[0], d[2]], [20.0, 20.0]))
        (s,) = mismatch_spans("X", compared, P)
        assert s.rows == 2
        assert (s.first, s.last) == (d[0], d[2])

    def test_rounding_noise_on_a_low_price_stays_one_span(self) -> None:
        # 4-decimal stored closes on a $0.05 stock wobble around 0.25.
        d = _days(date(2005, 1, 3), 4)
        stored = [0.0123, 0.0124, 0.0122, 0.0123]
        vendor = [0.0491, 0.0494, 0.0490, 0.0492]
        (s,) = mismatch_spans("X", compare_closes(_frame(d, stored), _frame(d, vendor)), P)
        assert s.rows == 4

    def test_a_zero_stored_close_is_its_own_span(self) -> None:
        # 2026-11-21: the split repair stored EMBJ's 2020 closes as 0.0000.
        d = _days(date(2020, 3, 2), 4)
        stored = [0.0, 0.0, 0.0002, 0.0002]
        vendor = [30.0, 31.0, 30.0, 30.0]
        spans = mismatch_spans("EMBJ", compare_closes(_frame(d, stored), _frame(d, vendor)), P)
        assert [(s.rows, s.ratio) for s in spans][0] == (2, 0.0)
        assert len(spans) == 2

    def test_a_non_positive_vendor_close_counts_as_not_served(self) -> None:
        d = _days(date(2026, 1, 5), 2)
        compared = compare_closes(_frame(d, [10.0, 10.0]), _frame(d, [0.0, 10.0]))
        assert mismatch_spans("X", compared, P) == []


class TestClassify:
    def test_embj_reads_as_the_vendor_lacking_its_split(self) -> None:
        s = classify_span(_span(0.25, date(2026, 11, 13)), [Split(date(2026, 11, 16), 4.0)], P)
        assert s.kind == VENDOR_UNADJUSTED
        assert s.split_ex_date == date(2026, 11, 16)
        assert s.split_factor == 4.0

    def test_lbrda_reads_as_the_vendor_lacking_its_split(self) -> None:
        s = classify_span(
            _span(93.5895 / 99.860001, date(2025, 7, 3)), [Split(date(2025, 7, 15), 1.067)], P
        )
        assert s.kind == VENDOR_UNADJUSTED

    def test_msgs_reads_as_the_store_lacking_a_split_three_months_on(self) -> None:
        s = classify_span(_span(1.328, date(2026, 7, 16)), [Split(date(2026, 10, 27), 1.328)], P)
        assert s.kind == STORED_UNADJUSTED
        assert s.split_ex_date == date(2026, 10, 27)

    def test_avb_reads_as_the_store_lacking_its_split(self) -> None:
        s = classify_span(_span(2.793, date(2026, 7, 16)), [Split(date(2026, 8, 17), 2.793)], P)
        assert s.kind == STORED_UNADJUSTED

    def test_a_split_before_the_span_explains_nothing(self) -> None:
        s = classify_span(_span(2.0, date(2026, 7, 16)), [Split(date(2026, 1, 5), 2.0)], P)
        assert s.kind == UNEXPLAINED

    def test_two_missing_splits_match_their_product(self) -> None:
        splits = [Split(date(2020, 6, 1), 2.0), Split(date(2024, 6, 3), 3.0)]
        s = classify_span(_span(6.0, date(2020, 5, 29)), splits, P)
        assert s.kind == STORED_UNADJUSTED
        assert s.split_ex_date == date(2024, 6, 3)
        assert s.split_factor == 6.0

    def test_a_reverse_split_the_store_lacks(self) -> None:
        s = classify_span(_span(0.25, date(2007, 6, 29)), [Split(date(2007, 7, 2), 0.25)], P)
        assert s.kind == STORED_UNADJUSTED

    def test_a_product_near_one_decides_nothing(self) -> None:
        # A split and its reverse cancel; a 1.5% span is not "the store lacks both".
        splits = [Split(date(2021, 1, 4), 2.0), Split(date(2022, 1, 3), 0.5)]
        s = classify_span(_span(1.0, date(2020, 12, 31)), splits, P)
        assert s.kind == UNEXPLAINED

    def test_a_ratio_off_every_product_is_unexplained(self) -> None:
        s = classify_span(_span(1.9, date(2026, 7, 16)), [Split(date(2026, 8, 17), 2.793)], P)
        assert s.kind == UNEXPLAINED

    def test_a_zero_ratio_is_unexplained(self) -> None:
        s = classify_span(_span(0.0, date(2020, 3, 3)), [Split(date(2026, 11, 16), 4.0)], P)
        assert s.kind == UNEXPLAINED


class TestNeedsLook:
    def test_the_store_lacking_a_split_always_needs_a_look(self) -> None:
        s = Span("AVB", date(2026, 7, 16), date(2026, 7, 16), 1, 2.793, STORED_UNADJUSTED)
        assert needs_look(s, P)

    def test_the_vendor_lacking_a_split_never_does(self) -> None:
        s = Span("EMBJ", date(2003, 1, 2), date(2026, 11, 13), 5850, 0.25, VENDOR_UNADJUSTED)
        assert not needs_look(s, P)

    def test_one_unexplained_day_is_reported_not_flagged(self) -> None:
        one = Span("AVB", date(2026, 8, 14), date(2026, 8, 14), 1, 0.4, UNEXPLAINED)
        two = Span("X", date(2026, 8, 13), date(2026, 8, 14), 2, 0.4, UNEXPLAINED)
        assert not needs_look(one, P)
        assert needs_look(two, P)


class TestAuditTicker:
    def test_counts_and_classified_spans(self) -> None:
        # EMBJ's real closes. Yahoo serves no 11-16 row.
        d = [date(2026, 11, n) for n in (10, 11, 12, 13, 16, 17)]
        stored = _frame(d, [20.625, 20.6075, 19.87, 19.6825, 18.77, 18.90])
        vendor = _frame(d[:4] + d[5:], [82.5, 82.43, 79.48, 78.73, 18.90])
        a = audit_ticker("EMBJ", stored, vendor, [Split(date(2026, 11, 16), 4.0)], P)
        assert (a.stored_rows, a.matched, a.off, a.uncovered) == (6, 1, 4, 1)
        (s,) = a.spans
        assert s.kind == VENDOR_UNADJUSTED
        assert (s.first, s.last) == (d[0], d[3])
        assert a.vendor_served

    def test_a_ticker_the_vendor_does_not_serve(self) -> None:
        d = _days(date(2026, 11, 10), 2)
        a = audit_ticker("CSRA", _frame(d, [25.0, 25.0]), _frame([], []), [], P)
        assert (a.matched, a.off, a.uncovered) == (0, 0, 2)
        assert not a.vendor_served
        assert a.spans == ()


def _audit(
    ticker: str, spans: tuple[Span, ...], served: bool = True, seams: tuple[Seam, ...] = ()
) -> TickerAudit:
    rows = sum(s.rows for s in spans) + (10 if served else 0)
    return TickerAudit(
        ticker=ticker,
        stored_rows=rows if served else 4,
        matched=10 if served else 0,
        off=sum(s.rows for s in spans),
        uncovered=0 if served else 4,
        spans=spans,
        seams=seams,
    )


# MSGS's seam as it stood on the workstation's copy from before the
# 2026-12-08 repair. Yahoo keeps no MSGS history before 2026-07-17.
MSGS_SEAM = Seam(
    "MSGS",
    date(2026, 7, 16),
    date(2026, 7, 17),
    387.41,
    298.8479,
    date(2026, 10, 27),
    1.328,
    1,
    1.3339,
)


class TestSummary:
    def test_notes_lead_with_what_needs_a_look(self) -> None:
        avb = Span(
            "AVB",
            date(2005, 10, 11),
            date(2026, 7, 16),
            5222,
            2.793,
            STORED_UNADJUSTED,
            date(2026, 8, 17),
            2.793,
        )
        embj = Span(
            "EMBJ",
            date(2003, 1, 2),
            date(2026, 11, 13),
            5850,
            0.25,
            VENDOR_UNADJUSTED,
            date(2026, 11, 16),
            4.0,
        )
        audits = [_audit("AVB", (avb,)), _audit("EMBJ", (embj,)), _audit("TLAB", (), served=False)]
        notes = summarize(audits, P)
        assert notes.startswith("1 finding(s) need a look: AVB")
        assert "vendor side 1 (EMBJ)" in notes
        assert "not served 1" in notes

    def test_a_clean_audit_says_so(self) -> None:
        notes = summarize([_audit("AAPL", ())], P)
        assert notes.startswith("0 findings need a look")

    def test_notes_name_at_most_the_limit(self) -> None:
        spans = [
            Span(f"T{i:02d}", date(2020, 1, 1), date(2020, 1, 2), 2, 1.5, UNEXPLAINED)
            for i in range(12)
        ]
        notes = summarize([_audit(s.ticker, (s,)) for s in spans], VendorAuditParams(notes_limit=3))
        assert "+9 more" in notes


class TestDescribe:
    def test_the_store_lacking_a_split(self) -> None:
        s = Span(
            "AVB",
            date(2005, 10, 11),
            date(2026, 7, 16),
            5222,
            2.793,
            STORED_UNADJUSTED,
            date(2026, 8, 17),
            2.793,
        )
        line = describe(s)
        assert line.startswith("AVB 2005-10-11 to 2026-07-16, 5,222 rows at 2.7930")
        assert "stored rows lack the 2.793 split of 2026-08-17" in line

    def test_the_vendor_lacking_a_split(self) -> None:
        s = Span(
            "EMBJ",
            date(2003, 1, 2),
            date(2026, 11, 13),
            5850,
            0.25,
            VENDOR_UNADJUSTED,
            date(2026, 11, 16),
            4.0,
        )
        assert "Yahoo lacks the 4 split of 2026-11-16" in describe(s)

    def test_several_splits(self) -> None:
        s = Span(
            "X",
            date(2019, 1, 2),
            date(2020, 5, 29),
            300,
            6.0,
            STORED_UNADJUSTED,
            date(2024, 6, 3),
            6.0,
            2,
        )
        assert "stored rows lack 2 splits through 2024-06-03 (factor 6)" in describe(s)

    def test_unexplained(self) -> None:
        s = Span("AVB", date(2026, 8, 14), date(2026, 8, 14), 1, 0.4049, UNEXPLAINED)
        assert describe(s) == "AVB 2026-08-14, 1 row at 0.4049: unexplained"


class TestReport:
    def _audits(self) -> list[TickerAudit]:
        avb = Span(
            "AVB",
            date(2005, 10, 11),
            date(2026, 7, 16),
            5222,
            2.793,
            STORED_UNADJUSTED,
            date(2026, 8, 17),
            2.793,
            1,
        )
        glitch = Span("AVB", date(2026, 8, 14), date(2026, 8, 14), 1, 0.4049, UNEXPLAINED)
        embj = Span(
            "EMBJ",
            date(2003, 1, 2),
            date(2026, 11, 13),
            5850,
            0.25,
            VENDOR_UNADJUSTED,
            date(2026, 11, 16),
            4.0,
            1,
        )
        return [
            _audit("AVB", (avb, glitch)),
            _audit("EMBJ", (embj,)),
            _audit("TLAB", (), served=False),
            _audit("MSGS", (), seams=(MSGS_SEAM,)),
        ]

    def test_sections_in_order_of_urgency(self) -> None:
        text = render_report(self._audits(), date(2026, 12, 13), P)
        assert text.startswith("# Vendor audit 2026-12-13\n")
        order = [
            text.index("## Spans that need a look (1)"),
            text.index("## Seams in rows Yahoo does not serve (1)"),
            text.index("## Yahoo's side (1)"),
            text.index("## One-day differences (1)"),
            text.index("## Not served by Yahoo (1)"),
        ]
        assert order == sorted(order)
        look = text[order[0] : order[1]]
        assert "| AVB | 2005-10-11 | 2026-07-16 | 5,222 | 2.7930 |" in look
        assert "EMBJ" not in look
        assert "TLAB" in text[order[4] :]
        seam_rows = text[order[1] : order[2]]
        assert (
            "| MSGS | 2026-07-16 | 2026-07-17 | 387.4100 | 298.8479 | 1.2963 | x1.33 "
            "| rows through 2026-07-16 lack the 1.328 split of 2026-10-27 |"
        ) in seam_rows

    def test_the_totals_add_up(self) -> None:
        text = render_report(self._audits(), date(2026, 12, 13), P)
        # AVB 10 + 5,223 off, EMBJ 10 + 5,850 off, TLAB 4 not served, MSGS 10.
        assert "| stored closes | 11,107 |" in text
        assert "| within 1% of Yahoo | 30 |" in text
        assert "| more than 1% off | 11,073 |" in text
        assert "| Yahoo has no row | 4 |" in text

    def test_an_empty_section_says_none(self) -> None:
        text = render_report([_audit("AAPL", ())], date(2026, 12, 13), P)
        section = text[text.index("## Spans that need a look (0)") : text.index("## Seams in rows")]
        assert "None." in section


def _bars(rows: list[tuple[date, float, float]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["day", "close", "volume"])


# Real stored rows, 2026-07-08 to 07-24, from the workstation's copy taken
# before the 2026-12-08 repair: (day, close, volume).
MSGS_ROWS: list[tuple[date, float, float]] = [
    (date(2026, 7, 8), 393.47, 186300),
    (date(2026, 7, 9), 387.08, 167500),
    (date(2026, 7, 10), 381.90, 125300),
    (date(2026, 7, 13), 386.11, 143500),
    (date(2026, 7, 14), 384.23, 220000),
    (date(2026, 7, 15), 390.02, 290100),
    (date(2026, 7, 16), 387.41, 180900),
    (date(2026, 7, 17), 298.8479, 241298),
    (date(2026, 7, 20), 299.6687, 252586),
    (date(2026, 7, 21), 298.1627, 245547),
    (date(2026, 7, 22), 299.1340, 203051),
    (date(2026, 7, 23), 296.9127, 226291),
    (date(2026, 7, 24), 298.4940, 175694),
]
AVB_ROWS: list[tuple[date, float, float]] = [
    (date(2026, 7, 8), 189.12, 815700),
    (date(2026, 7, 9), 189.46, 705700),
    (date(2026, 7, 10), 191.84, 924300),
    (date(2026, 7, 13), 194.53, 1074800),
    (date(2026, 7, 14), 191.75, 685200),
    (date(2026, 7, 15), 190.29, 1138500),
    (date(2026, 7, 16), 195.50, 745200),
    (date(2026, 7, 17), 68.9330, 2832442),
    (date(2026, 7, 20), 68.6860, 2169381),
    (date(2026, 7, 21), 68.2599, 1713201),
    (date(2026, 7, 22), 68.1239, 1735282),
    (date(2026, 7, 23), 68.3136, 2655461),
    (date(2026, 7, 24), 67.8876, 1988043),
]


class TestSeams:
    def test_msgs_where_yahoo_starts_at_the_seam(self) -> None:
        stored = _bars(MSGS_ROWS)
        vendor = _frame([r[0] for r in MSGS_ROWS[7:]], [r[1] for r in MSGS_ROWS[7:]])
        a = audit_ticker("MSGS", stored, vendor, [Split(date(2026, 10, 27), 1.328)], P)
        assert a.spans == ()
        (m,) = a.seams
        assert (m.before, m.after) == (date(2026, 7, 16), date(2026, 7, 17))
        assert m.step == pytest.approx(1.2963, abs=1e-4)
        assert (m.split_ex_date, m.split_factor) == (date(2026, 10, 27), 1.328)
        assert m.volume_step == pytest.approx(241298 / 180900)

    def test_avb_where_yahoo_serves_nothing(self) -> None:
        a = audit_ticker(
            "AVB", _bars(AVB_ROWS), _frame([], []), [Split(date(2026, 8, 17), 2.793)], P
        )
        (m,) = a.seams
        assert m.after == date(2026, 7, 17)
        assert m.step == pytest.approx(2.8361, abs=1e-4)
        assert m.volume_step == pytest.approx(2169381 / 924300)

    def test_a_step_yahoo_vouches_for_is_not_checked(self) -> None:
        # Citigroup fell 23% on 2008-11-19; Yahoo has the row, so the
        # comparison decides it, and a matching split ratio means nothing.
        d = [date(2008, 11, 18), date(2008, 11, 19)]
        compared = compare_closes(_frame(d, [6.40, 4.90]), _frame(d, [6.40, 4.90]))
        assert uncovered_seams("C", compared, [Split(date(2011, 5, 9), 1.3)], P) == []

    def test_a_split_before_the_step_explains_nothing(self) -> None:
        compared = compare_closes(_bars(AVB_ROWS), _frame([], []))
        assert uncovered_seams("AVB", compared, [Split(date(2026, 7, 1), 2.793)], P) == []

    def test_a_step_off_every_product_is_not_a_seam(self) -> None:
        compared = compare_closes(_bars(AVB_ROWS), _frame([], []))
        assert uncovered_seams("AVB", compared, [Split(date(2026, 8, 17), 2.0)], P) == []

    def test_a_small_split_is_never_matched(self) -> None:
        # LBRDA's 1.067: a real day's move covers it.
        d = [date(2025, 7, 3), date(2025, 7, 7)]
        compared = compare_closes(_frame(d, [99.86, 93.59]), _frame([], []))
        assert uncovered_seams("LBRDA", compared, [Split(date(2025, 7, 15), 1.067)], P) == []

    def test_a_reverse_split_the_rows_lack(self) -> None:
        d = [date(2007, 6, 29), date(2007, 7, 2)]
        compared = compare_closes(_frame(d, [17.5, 70.0]), _frame([], []))
        (m,) = uncovered_seams("TYC", compared, [Split(date(2007, 7, 2), 0.25)], P)
        assert m.step == 0.25
        assert m.volume_step is None

    def test_two_later_splits_match_their_product(self) -> None:
        d = [date(2019, 5, 31), date(2019, 6, 3)]
        compared = compare_closes(_frame(d, [60.0, 10.0]), _frame([], []))
        splits = [Split(date(2020, 6, 1), 2.0), Split(date(2024, 6, 3), 3.0)]
        (m,) = uncovered_seams("X", compared, splits, P)
        assert (m.split_factor, m.splits_matched) == (6.0, 2)

    def test_the_embj_day_yahoo_skipped_is_not_a_seam(self) -> None:
        d = [date(2026, 11, n) for n in (13, 16, 17)]
        compared = compare_closes(
            _frame(d, [19.6825, 18.77, 18.90]), _frame([d[0], d[2]], [78.73, 18.90])
        )
        assert uncovered_seams("EMBJ", compared, [Split(date(2026, 11, 16), 4.0)], P) == []

    def test_one_row_has_no_step(self) -> None:
        compared = compare_closes(_frame([date(2026, 1, 2)], [5.0]), _frame([], []))
        assert uncovered_seams("X", compared, [Split(date(2026, 2, 2), 2.0)], P) == []

    def test_describe(self) -> None:
        line = describe_seam(MSGS_SEAM)
        assert line.startswith("MSGS seam 2026-07-16 to 2026-07-17, 387.4100 then 298.8479")
        assert "volume x1.33" in line
        assert line.endswith("rows through 2026-07-16 lack the 1.328 split of 2026-10-27")

    def test_seams_lead_the_notes_beside_spans(self) -> None:
        notes = summarize([_audit("MSGS", (), seams=(MSGS_SEAM,))], P)
        assert notes.startswith("1 finding(s) need a look: MSGS seam 2026-07-17 x1.2963")


class TestHistoryWrite:
    """What a full-history fetch may write over a ticker's stored closes.

    `cscan add-ticker` re-fetches a whole history and, until 2026-12-21,
    upserted whatever came back (BACKLOG, "add-ticker's own history fetch
    has no coverage check"). On EMBJ or LBRDA that writes Yahoo's
    unadjusted scale over a correct history, and nothing re-adjusts it once
    the split is 120 days old.
    """

    EMBJ_EX = date(2026, 11, 16)

    def _embj(self) -> tuple[pd.DataFrame, pd.DataFrame, list[Split]]:
        pre = _days(date(2026, 10, 1), 30)
        post = _days(self.EMBJ_EX, 3)
        stored = _frame(pre + post, [19.6825] * 30 + [18.77] * 3)
        vendor = _frame(pre + post, [78.73] * 30 + [18.77] * 3)
        return stored, vendor, [Split(self.EMBJ_EX, 4.0)]

    def test_rows_the_vendor_serves_without_a_stored_split_are_kept(self) -> None:
        stored, vendor, splits = self._embj()
        plan = plan_history_write("EMBJ", stored, vendor, splits, P)
        assert plan.keep_before == self.EMBJ_EX
        assert [s.kind for s in plan.kept] == [VENDOR_UNADJUSTED]
        assert plan.rewrites == ()

    def test_a_split_near_one_is_kept_too(self) -> None:
        """LBRDA's 1.067: a pair of closes across the ex-date cannot tell it
        from a day's move, and a run of rows at 0.9372 can."""
        ex = date(2025, 7, 15)
        pre = _days(date(2025, 6, 2), 30)
        post = _days(ex, 3)
        stored = _frame(pre + post, [93.5895] * 30 + [95.0] * 3)
        vendor = _frame(pre + post, [99.860001] * 30 + [95.0] * 3)
        plan = plan_history_write("LBRDA", stored, vendor, [Split(ex, 1.067)], P)
        assert plan.keep_before == ex
        assert plan.rewrites == ()

    def test_stored_rows_lacking_a_split_are_a_rewrite(self) -> None:
        """SITM before its repair: the fetch is the fix, if it is whole."""
        ex = date(2026, 12, 7)
        pre = _days(date(2026, 11, 1), 30)
        stored = _frame(pre, [424.31] * 30)
        vendor = _frame(pre, [141.4367] * 30)
        plan = plan_history_write("SITM", stored, vendor, [Split(ex, 3.0)], P)
        assert plan.keep_before is None
        assert [s.kind for s in plan.rewrites] == [STORED_UNADJUSTED]

    def test_a_fetch_that_agrees_changes_nothing(self) -> None:
        d = _days(date(2026, 11, 1), 10)
        plan = plan_history_write("X", _frame(d, [50.0] * 10), _frame(d, [50.0] * 10), [], P)
        assert (plan.keep_before, plan.kept, plan.rewrites) == (None, (), ())

    def test_one_corrected_day_is_not_a_rewrite(self) -> None:
        """A vendor print or a correction (ADR 203), not a scale."""
        d = _days(date(2026, 11, 1), 10)
        vendor = _frame(d, [50.0] * 4 + [52.0] + [50.0] * 5)
        plan = plan_history_write("X", _frame(d, [50.0] * 10), vendor, [], P)
        assert plan.rewrites == ()

    def test_two_unexplained_days_are_a_rewrite(self) -> None:
        d = _days(date(2026, 11, 1), 10)
        vendor = _frame(d, [50.0] * 4 + [52.0, 52.0] + [50.0] * 4)
        plan = plan_history_write("X", _frame(d, [50.0] * 10), vendor, [], P)
        assert [s.rows for s in plan.rewrites] == [2]

    def test_a_difference_inside_the_kept_rows_is_not_a_rewrite(self) -> None:
        """Those rows are not written, so they cannot change the store."""
        stored, vendor, splits = self._embj()
        vendor.loc[10:11, "close"] = 70.0
        plan = plan_history_write("EMBJ", stored, vendor, splits, P)
        assert plan.keep_before == self.EMBJ_EX
        assert plan.rewrites == ()
