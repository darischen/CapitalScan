"""What Yahoo says each active ticker is, against what the study assumes.

A symbol outlives its company. On 2026-12-13 three active tickers had
quietly become something else: CSRA (CSRA Inc., delisted 2018) was an NYSE
Arca ETF from 2026-08-12, NFX (Newfield, acquired 2019) a 2x Netflix ETF
from 2026-07-07, and SBNY traded on OTC Pink. The nightly fetched all three
every night and fed CSRA's ETF bars into events for four months, because
nothing asked Yahoo what the symbol now is. The stale-ticker report could
not see it: the bars never stopped.

Yahoo's batch quote names it in two fields. `quoteType` is `EQUITY` for a
company, `ETF` for a fund and `INDEX` for a caret symbol; `exchange` is a
venue code, `PNK` for OTC Pink. A finding is one of:

- **`type`**: a ticker outside `ETF_TICKERS` whose type is not a company
  type, or a ticker inside it whose type is not a fund type.
- **`otc`**: a right type on an over-the-counter venue.
- **`no_quote`**: Yahoo answered nothing for the symbol. MSGS on 2026-12-15:
  daily bars current, intraday empty since 2026-10-26, no quote.

One finding per ticker, in that order of strength. **A report, never an
action**, as with stale tickers: retiring a ticker stops its fetches for
good, and a vendor glitch would make that silent and permanent.

**Invariant 1.** No IO. The caller supplies the active tickers, the fund
list and the quotes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from capitalscan.core.config import ListingCheckParams

KINDS: tuple[str, ...] = ("type", "otc", "no_quote")
_LABELS = {"type": "type", "otc": "otc", "no_quote": "no quote"}


@dataclass(frozen=True)
class Listing:
    """Yahoo's answer for one symbol, as the fetcher read it."""

    ticker: str
    quote_type: str | None
    exchange: str | None
    name: str | None


@dataclass(frozen=True)
class ListingFinding:
    ticker: str
    kind: str  # one of KINDS
    quote_type: str | None
    exchange: str | None
    name: str | None
    detail: str


def _finding(
    ticker: str, is_fund: bool, q: Listing | None, params: ListingCheckParams
) -> ListingFinding | None:
    if q is None or not q.quote_type:
        return ListingFinding(ticker, "no_quote", None, None, None, "Yahoo returned no quote")
    qt = q.quote_type.upper()
    allowed = params.fund_quote_types if is_fund else params.company_quote_types
    where = f"{q.exchange or '?'}, {q.name or 'no name'}"
    if qt not in allowed:
        expected = "a fund" if is_fund else "a company"
        listed = "in ETF_TICKERS" if is_fund else "not in ETF_TICKERS"
        detail = f"Yahoo says {qt} ({where}); {listed}, so the study treats it as {expected}"
        return ListingFinding(ticker, "type", qt, q.exchange, q.name, detail)
    if (q.exchange or "").upper() in params.otc_exchanges:
        detail = f"{qt} on an over-the-counter venue ({where})"
        return ListingFinding(ticker, "otc", qt, q.exchange, q.name, detail)
    return None


def find_listing_issues(
    active: Sequence[str],
    funds: frozenset[str],
    quotes: Mapping[str, Listing],
    params: ListingCheckParams,
) -> list[ListingFinding]:
    """Every active ticker whose Yahoo listing disagrees with the study.

    `quotes` may key on any case; Yahoo echoes symbols as it stores them.
    Sorted by kind (`KINDS` order), then ticker.
    """
    by_symbol = {k.upper(): v for k, v in quotes.items()}
    out = [
        f
        for t in active
        if (f := _finding(t, t in funds, by_symbol.get(t.upper()), params)) is not None
    ]
    return sorted(out, key=lambda f: (KINDS.index(f.kind), f.ticker))


def describe(f: ListingFinding) -> str:
    """One log line for one finding."""
    return f"{f.ticker}: {_LABELS[f.kind]}: {f.detail}"


def summarize(found: Sequence[ListingFinding], n_active: int, params: ListingCheckParams) -> str:
    """The `runs.notes` line: counts by kind, then the first `notes_limit` tickers."""
    head = f"{len(found)} finding(s) in {n_active} active ticker(s)"
    if not found:
        return head
    counts = ", ".join(
        f"{n} {_LABELS[k]}" for k in KINDS if (n := sum(1 for f in found if f.kind == k))
    )
    shown = ", ".join(
        f"{f.ticker} {f.quote_type or '-'}/{f.exchange or '-'}" for f in found[: params.notes_limit]
    )
    more = len(found) - params.notes_limit
    suffix = f", +{more} more" if more > 0 else ""
    return f"{head} ({counts}): {shown}{suffix}"
