"""Compare every stored daily close with Yahoo's current series (ADR 216).

The IO half of `core.vendor_audit`. **Reads only.** It writes its own
`runs` row and two files under `reports/vendor_audit/`, and sends one
notification when a span needs a look. It never writes `bars`: on
2026-12-08 two of the three tickers more than 1% off were the vendor's
error (EMBJ, LBRDA), so a repair toward the vendor would have broken a
correct history. A repair stays a reviewed hand step with a ledger row
(OPERATIONS.md, "A hand repair now needs a ledger row").

**No cache, either way.** Every fetch ends on `as_of`, today, inside
`yahoo.RECENT_WINDOW_DAYS`, so `_window_is_recent` bypasses `data/cache/`
for both the read and the write: an audit reads the vendor as it is now.

**One batch in memory at a time.** Each batch of `yahoo.DAILY_BATCH_SIZE`
tickers fetches from the earliest stored bar among them, reads the same
tickers' stored closes and splits, and keeps only counts and spans. The
2026-12-08 run held all 6.4M vendor rows at once.

**Monthly, under the nightly lock** (`scripts/systemd/capitalscan-vendor-
audit.timer`): the first Sunday at 03:00 PT, when no job runs and the Pi's
poller is not fetching from Yahoo on the same connection.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, fields
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from capitalscan.core.config import DEFAULT_VENDOR_AUDIT, VendorAuditParams
from capitalscan.core.vendor_audit import (
    VENDOR,
    Seam,
    Span,
    Split,
    TickerAudit,
    audit_ticker,
    finding_lines,
    reading,
    render_report,
    row_coverage,
    seam_reading,
    summarize,
)
from capitalscan.jobs import ingest, notify
from capitalscan.jobs.fetch import yahoo

JOB = "vendor_audit"
REPORT_DIR = Path("reports") / "vendor_audit"
# Named, so a month with nothing in a section still writes the header: the
# first full run (2026-12-09) found no seams and wrote a one-byte file
# `pd.read_csv` refuses.
SPAN_COLUMNS = [f.name for f in fields(Span)] + ["reading"]
SEAM_COLUMNS = [f.name for f in fields(Seam)] + ["reading"]

# Every ticker with a daily bar, active or retired: AVB was retired when
# its seam was found. Daily bars are stamped at the session's midnight UTC
# (`ingest`), so the UTC date is the session. The correlated `min` probes
# the `bars` primary key once per ticker instead of scanning the table.
TICKERS_SQL = """
SELECT t.ticker,
       (SELECT (min(b.ts) AT TIME ZONE 'UTC')::date
          FROM bars b
         WHERE b.ticker = t.ticker AND b.interval = '1d') AS first_bar
  FROM tickers t
 ORDER BY t.ticker
"""

STORED_SQL = """
SELECT ticker, (ts AT TIME ZONE 'UTC')::date AS day, close::float8 AS close,
       volume::float8 AS volume
  FROM bars
 WHERE interval = '1d' AND ticker = ANY(:tickers)
"""

SPLITS_SQL = """
SELECT ticker, ex_date, ratio::float8 AS ratio
  FROM corporate_actions
 WHERE action_type = 'split' AND ratio IS NOT NULL AND ratio > 0
   AND ticker = ANY(:tickers)
"""

#: How many findings a notification names before pointing at the report.
NOTIFY_LIMIT = 20

Fetch = Callable[[list[str], date, date], pd.DataFrame]


class VendorDegraded(RuntimeError):
    """The vendor answered too few stored closes for the audit to mean anything."""


@dataclass(frozen=True)
class AuditResult:
    audits: tuple[TickerAudit, ...]
    notes: str
    report_path: Path
    channels_sent: tuple[str, ...]


def _as_date(v: date | datetime) -> date:
    return v.date() if isinstance(v, datetime) else v


def _empty() -> pd.DataFrame:
    return pd.DataFrame({"day": pd.Series(dtype=object), "close": pd.Series(dtype=float)})


def fetch_universe(engine: Engine, only: Sequence[str] | None = None) -> list[tuple[str, date]]:
    """Every ticker with a daily bar and its first bar's session, by ticker."""
    with engine.connect() as conn:
        rows = conn.execute(text(TICKERS_SQL)).all()
    out = [(str(r[0]), _as_date(r[1])) for r in rows if r[1] is not None]
    if only:
        wanted = {t.upper() for t in only}
        out = [(t, d) for t, d in out if t in wanted]
    return out


def fetch_stored(engine: Engine, tickers: Sequence[str]) -> pd.DataFrame:
    """The stored daily bars of `tickers`: `ticker`, `day`, `close`, `volume`."""
    with engine.connect() as conn:
        rows = conn.execute(text(STORED_SQL), {"tickers": list(tickers)}).all()
    return pd.DataFrame([tuple(r) for r in rows], columns=["ticker", "day", "close", "volume"])


def fetch_splits(engine: Engine, tickers: Sequence[str]) -> dict[str, list[Split]]:
    """Recorded splits of `tickers`, by ticker."""
    with engine.connect() as conn:
        rows = conn.execute(text(SPLITS_SQL), {"tickers": list(tickers)}).all()
    out: dict[str, list[Split]] = {}
    for ticker, ex_date, ratio in rows:
        out.setdefault(str(ticker), []).append(Split(_as_date(ex_date), float(ratio)))
    return out


def vendor_days(frame: pd.DataFrame) -> pd.DataFrame:
    """A fetched bar frame as `ticker`, `day`, `close`.

    `yahoo._tidy_daily` stamps each row at the session's date, tz-naive.
    """
    if frame.empty:
        return pd.DataFrame(columns=["ticker", "day", "close"])
    return pd.DataFrame(
        {
            "ticker": frame["ticker"].astype(str),
            "day": pd.to_datetime(frame["ts"]).dt.date,
            "close": frame["close"].astype(float),
        }
    )


def _by_ticker(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    return {str(t): g for t, g in frame.groupby("ticker", sort=False)}


def write_report(
    audits: Sequence[TickerAudit], as_of: date, params: VendorAuditParams, report_dir: Path
) -> Path:
    """`<as_of>.md`, `<as_of>-spans.csv` with every span of every kind, and
    `<as_of>-seams.csv`."""
    report_dir.mkdir(parents=True, exist_ok=True)
    path = report_dir / f"{as_of.isoformat()}.md"
    path.write_text(render_report(audits, as_of, params), encoding="utf-8")
    spans = [{**asdict(s), "reading": reading(s)} for a in audits for s in a.spans]
    pd.DataFrame(spans, columns=SPAN_COLUMNS).to_csv(
        report_dir / f"{as_of.isoformat()}-spans.csv", index=False
    )
    seams = [{**asdict(m), "reading": seam_reading(m)} for a in audits for m in a.seams]
    pd.DataFrame(seams, columns=SEAM_COLUMNS).to_csv(
        report_dir / f"{as_of.isoformat()}-seams.csv", index=False
    )
    return path


def run_vendor_audit(
    engine: Engine,
    as_of: date,
    params: VendorAuditParams = DEFAULT_VENDOR_AUDIT,
    *,
    tickers: Sequence[str] | None = None,
    fetch: Fetch = yahoo.fetch_bars_daily,
    send: bool = True,
    notifiers: Sequence[notify.Notifier] | None = None,
    report_dir: Path = REPORT_DIR,
    echo: Callable[[str], object] = print,
) -> AuditResult:
    """Audit, record one `runs` row, write the report, notify on a finding.

    Raises `VendorDegraded`, recorded as a failed run with no report and no
    notification, when the vendor answered under `min_row_coverage` of the
    stored closes. Only a whole-universe run is held to it: one delisted
    name sinks a short list (AVB and MSGS took six tickers to 67%).
    """
    run_params = {
        "as_of": as_of.isoformat(),
        "tickers": sorted(tickers) if tickers else "all",
        "close_tolerance": params.close_tolerance,
    }
    with ingest.run_job(engine, JOB, run_params) as report:
        universe = fetch_universe(engine, tickers)
        first = dict(universe)
        names = [t for t, _ in universe]
        size = yahoo.DAILY_BATCH_SIZE
        n_batches = -(-len(names) // size)
        audits: list[TickerAudit] = []
        for i in range(0, len(names), size):
            batch = names[i : i + size]
            vendor = _by_ticker(vendor_days(fetch(batch, min(first[t] for t in batch), as_of)))
            stored = _by_ticker(fetch_stored(engine, batch))
            splits = fetch_splits(engine, batch)
            for t in batch:
                audits.append(
                    audit_ticker(
                        t,
                        stored.get(t, _empty()),
                        vendor.get(t, _empty()),
                        splits.get(t, []),
                        params,
                    )
                )
            echo(
                f"vendor_audit: batch {i // size + 1}/{n_batches}, "
                f"{len(vendor)} of {len(batch)} tickers served"
            )
        coverage = row_coverage(audits)
        if not tickers and coverage < params.min_row_coverage:
            raise VendorDegraded(
                f"{VENDOR} answered {coverage:.1%} of stored closes, under "
                f"{params.min_row_coverage:.0%}: a degraded vendor day, not an audit"
            )
        path = write_report(audits, as_of, params, report_dir)
        report.notes = summarize(audits, params)
        report.rows_written = 0

    look = finding_lines(audits, params)
    echo(f"vendor_audit: {report.notes}")
    for line in look:
        echo(f"vendor_audit:   {line}")
    echo(f"vendor_audit: report {path}")

    sent: tuple[str, ...] = ()
    if send and look:
        active = list(notifiers) if notifiers is not None else notify.active_notifiers()
        lines = look[:NOTIFY_LIMIT]
        if len(look) > NOTIFY_LIMIT:
            lines.append(f"+{len(look) - NOTIFY_LIMIT} more")
        lines.append(f"Report: {path}")
        subject = f"CapitalScan vendor audit: {len(look)} finding(s) need a look"
        sent = tuple(notify.notify_all(active, subject, "\n".join(lines)))
    return AuditResult(tuple(audits), report.notes or "", path, sent)
