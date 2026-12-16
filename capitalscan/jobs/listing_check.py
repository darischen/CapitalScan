"""Report active tickers whose Yahoo listing disagrees with the study.

The IO half of `core.listing_check`. **Reads only.** It writes nothing but
its own `runs` row and never touches `is_active`, `delisted_on`,
`ETF_TICKERS` or any other state: what to do about a finding stays a
manual decision (OPERATIONS.md, "When the nightly reports a listing
finding").

One query for the active tickers, then about 15 batch quote requests to
Yahoo. A vendor answer covering under `params.min_answered` of them fails
the run instead of reporting the unanswered as findings, and the nightly
carries on either way.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from sqlalchemy import text
from sqlalchemy.engine import Engine

from capitalscan.core.config import DEFAULT_LISTING_CHECK, ListingCheckParams
from capitalscan.core.listing_check import (
    Listing,
    ListingFinding,
    describe,
    find_listing_issues,
    summarize,
)
from capitalscan.core.training import ETF_TICKERS
from capitalscan.jobs import ingest

JOB = "listing_check"

ACTIVE_SQL = "SELECT ticker FROM tickers WHERE is_active ORDER BY ticker"

Fetcher = Callable[[list[str]], Mapping[str, Listing]]


class VendorDegraded(RuntimeError):
    """Yahoo answered too few symbols for the absences to mean anything."""


def fetch_active(engine: Engine) -> list[str]:
    with engine.connect() as conn:
        return [str(r[0]) for r in conn.execute(text(ACTIVE_SQL)).all()]


def yahoo_listings(tickers: list[str]) -> dict[str, Listing]:
    """`yahoo.fetch_listings`, keyed on the symbol as Yahoo echoed it."""
    from capitalscan.jobs.fetch import yahoo

    frame = yahoo.fetch_listings(tickers)
    return {
        str(r["ticker"]): Listing(
            str(r["ticker"]),
            _opt_str(r["quote_type"]),
            _opt_str(r["exchange"]),
            _opt_str(r["name"]),
        )
        for r in frame.to_dict("records")
    }


def _opt_str(v: object) -> str | None:
    """Yahoo leaves a field out rather than sending null; pandas reads either as None or NaN."""
    return v if isinstance(v, str) and v else None


def run_listing_check(
    engine: Engine,
    params: ListingCheckParams = DEFAULT_LISTING_CHECK,
    echo: Callable[[str], object] = print,
    fetch: Fetcher = yahoo_listings,
) -> list[ListingFinding]:
    """Ask Yahoo what each active ticker is, then log and record the findings.

    `runs.notes` carries the counts and the first `params.notes_limit`
    tickers; `echo` gets one line per finding. `rows_written` stays 0.
    Raises `VendorDegraded` (and the `runs` row reads failed) when Yahoo
    answers under `params.min_answered` of the active tickers.
    """
    run_params = {"trigger": "nightly", "min_answered": params.min_answered}
    with ingest.run_job(engine, JOB, run_params) as report:
        active = fetch_active(engine)
        quotes = fetch(active)
        answered = {k.upper() for k in quotes}
        share = sum(1 for t in active if t.upper() in answered) / len(active) if active else 1.0
        if share < params.min_answered:
            raise VendorDegraded(
                f"Yahoo answered {share:.1%} of {len(active)} active tickers, "
                f"under {params.min_answered:.0%}; no findings reported"
            )
        found = find_listing_issues(active, ETF_TICKERS, quotes, params)
        report.notes = summarize(found, len(active), params)
        report.rows_written = 0
    echo(f"listing_check: {report.notes}")
    for f in found:
        echo(f"listing_check:   {describe(f)}")
    return found
