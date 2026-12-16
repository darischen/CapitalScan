"""What Yahoo says each active ticker is, against what the study assumes.

The three cases this exists for, as Yahoo's batch quote answered on
2026-12-15: CSRA and NFX came back `ETF` while outside `ETF_TICKERS`, SBNY
came back on `PNK` (OTC Pink), and MSGS came back with no quote at all.
"""

from __future__ import annotations

from capitalscan.core.config import ListingCheckParams
from capitalscan.core.listing_check import (
    Listing,
    ListingFinding,
    describe,
    find_listing_issues,
    summarize,
)

P = ListingCheckParams()
FUNDS = frozenset({"QQQ", "SPY", "^GSPC"})


def _q(ticker: str, quote_type: str, exchange: str = "NYQ", name: str = "") -> Listing:
    return Listing(ticker, quote_type, exchange, name or ticker)


def _kinds(found: list[ListingFinding]) -> dict[str, str]:
    return {f.ticker: f.kind for f in found}


class TestTypes:
    def test_a_company_and_a_listed_fund_pass(self) -> None:
        quotes = {
            "AAPL": _q("AAPL", "EQUITY", "NMS"),
            "QQQ": _q("QQQ", "ETF", "NGM"),
            "^GSPC": _q("^GSPC", "INDEX", "SNP"),
        }
        assert find_listing_issues(["AAPL", "QQQ", "^GSPC"], FUNDS, quotes, P) == []

    def test_an_etf_outside_the_fund_list_is_a_finding(self) -> None:
        quotes = {"CSRA": _q("CSRA", "ETF", "PCX", "Cohen & Steers Real Assets Active ETF")}
        (f,) = find_listing_issues(["CSRA"], FUNDS, quotes, P)
        assert (f.ticker, f.kind) == ("CSRA", "type")
        assert "ETF" in f.detail
        assert "Cohen & Steers" in f.detail

    def test_a_listed_fund_yahoo_calls_a_company_is_a_finding(self) -> None:
        quotes = {"SPY": _q("SPY", "EQUITY", "PCX")}
        assert _kinds(find_listing_issues(["SPY"], FUNDS, quotes, P)) == {"SPY": "type"}

    def test_any_other_type_is_a_finding(self) -> None:
        quotes = {"X": _q("X", "MUTUALFUND", "NAS")}
        assert _kinds(find_listing_issues(["X"], FUNDS, quotes, P)) == {"X": "type"}


class TestOtc:
    def test_an_otc_company_is_a_finding(self) -> None:
        quotes = {"SBNY": _q("SBNY", "EQUITY", "PNK", "Signature Bank")}
        (f,) = find_listing_issues(["SBNY"], FUNDS, quotes, P)
        assert (f.kind, f.exchange) == ("otc", "PNK")

    def test_a_wrong_type_on_otc_reports_the_type(self) -> None:
        # One line per ticker. The type is the stronger statement.
        quotes = {"Z": _q("Z", "ETF", "PNK")}
        assert _kinds(find_listing_issues(["Z"], FUNDS, quotes, P)) == {"Z": "type"}


class TestNoQuote:
    def test_a_ticker_yahoo_did_not_answer_is_a_finding(self) -> None:
        (f,) = find_listing_issues(["MSGS"], FUNDS, {}, P)
        assert (f.ticker, f.kind, f.quote_type) == ("MSGS", "no_quote", None)

    def test_a_missing_quote_type_counts_as_no_quote(self) -> None:
        quotes = {"Q": Listing("Q", None, None, None)}
        assert _kinds(find_listing_issues(["Q"], FUNDS, quotes, P)) == {"Q": "no_quote"}


class TestOrdering:
    def test_type_then_otc_then_no_quote_then_ticker(self) -> None:
        quotes = {
            "SBNY": _q("SBNY", "EQUITY", "PNK"),
            "NFX": _q("NFX", "ETF", "BTS"),
            "CSRA": _q("CSRA", "ETF", "PCX"),
        }
        got = find_listing_issues(["SBNY", "MSGS", "NFX", "CSRA"], FUNDS, quotes, P)
        assert [f.ticker for f in got] == ["CSRA", "NFX", "SBNY", "MSGS"]

    def test_symbols_compare_case_blind(self) -> None:
        quotes = {"BRK-B": _q("brk-b", "EQUITY", "NYQ")}
        assert find_listing_issues(["BRK-B"], FUNDS, quotes, P) == []


class TestText:
    def test_summary_counts_each_kind(self) -> None:
        found = find_listing_issues(
            ["CSRA", "SBNY", "MSGS"],
            FUNDS,
            {"CSRA": _q("CSRA", "ETF", "PCX"), "SBNY": _q("SBNY", "EQUITY", "PNK")},
            P,
        )
        line = summarize(found, 1435, P)
        assert line.startswith("3 finding(s) in 1435 active ticker(s)")
        assert "1 type" in line and "1 otc" in line and "1 no quote" in line
        assert "CSRA" in line and "MSGS" in line

    def test_summary_when_clean(self) -> None:
        assert summarize([], 1435, P) == "0 finding(s) in 1435 active ticker(s)"

    def test_summary_truncates_at_the_notes_limit(self) -> None:
        tickers = [f"T{i:02d}" for i in range(12)]
        found = find_listing_issues(tickers, FUNDS, {}, P)
        assert summarize(found, 12, P).endswith("+2 more")

    def test_describe_names_type_exchange_and_name(self) -> None:
        (f,) = find_listing_issues(
            ["NFX"], FUNDS, {"NFX": _q("NFX", "ETF", "BTS", "Corgi NFLX 2x Daily ETF")}, P
        )
        line = describe(f)
        assert line.startswith("NFX:")
        assert "ETF" in line and "BTS" in line and "Corgi" in line
