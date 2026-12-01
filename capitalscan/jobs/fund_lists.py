"""Propose a requested fund for the two fund lists, as a pull request (ADR 212).

A fund or index joins the trade universe unconditionally (ADR 154) and never
trains (ADR 147). Both rules key off `core/training.py::ETF_TICKERS` and
`jobs/ingest.py::SEC_NON_FILER_TICKERS`, and those stay in code on purpose:
adding a fund is a decision the owner reviews. So a fund requested from the
site does not build. The worker opens a PR that adds it to both lists (and to
the test that pins the second), and the request waits on that PR:

- **open**: still waiting for the owner.
- **merged**: approved. It builds once `wivie` runs the merged code, which
  nothing pulls automatically.
- **closed unmerged**: declined, and the request is `rejected`.

The edit is text, not an AST rewrite. Each list is one quoted symbol per line
inside `frozenset({...})`, so adding one is a single inserted line that
`ruff format` leaves alone, and a test proves the edited files still parse
and hold the new member.

The git work happens in a throwaway worktree off `origin/main`, never in the
checkout the scheduled jobs run from: pulling or editing under a running job
gives it a split brain (`OPERATIONS.md`).
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

#: The site's own symbol rule (`web/lib/tickerSymbol.ts`, and serving's CHECK
#: on `ticker_requests.symbol`). Checked again here because the symbol is
#: written into Python source.
SYMBOL = re.compile(r"^[A-Z^][A-Z0-9.\-]{0,9}$")


@dataclass(frozen=True)
class ListSite:
    """One set literal to extend: the file, and the text that opens the set."""

    path: str
    opens: str
    #: Whether a dated comment goes under the closing `)`, the way every
    #: earlier addition to the two lists was recorded.
    comment: bool


SITES: tuple[ListSite, ...] = (
    ListSite(
        "capitalscan/core/training.py", "ETF_TICKERS: frozenset[str] = frozenset(\n    {\n", True
    ),
    ListSite("capitalscan/jobs/ingest.py", "SEC_NON_FILER_TICKERS = frozenset(\n    {\n", True),
    ListSite(
        "capitalscan/tests/unit/test_nasdaq_fetch.py",
        "assert ingest.SEC_NON_FILER_TICKERS == frozenset(\n            {\n",
        False,
    ),
)


class ListEditError(ValueError):
    """The source no longer has the shape this edit expects."""


def check_symbol(symbol: str) -> str:
    if not SYMBOL.fullmatch(symbol):
        raise ListEditError(f"{symbol!r} is not a symbol this can write into source")
    return symbol


def add_member(source: str, site: ListSite, symbol: str, note: str) -> str:
    """`source` with `symbol` appended to the set `site.opens` begins.

    Idempotent: a symbol already in the set returns `source` unchanged, so a
    retried proposal cannot list it twice.
    """
    check_symbol(symbol)
    if source.count(site.opens) != 1:
        raise ListEditError(f"{site.path}: expected the set to open exactly once")
    start = source.index(site.opens) + len(site.opens)
    close = source.index("}", start)
    body = source[start:close]
    members = re.findall(r'^\s*"([^"]+)",$', body, flags=re.MULTILINE)
    if not members or len(members) != len([ln for ln in body.splitlines() if ln.strip()]):
        raise ListEditError(f"{site.path}: the set is not one quoted symbol per line")
    if symbol in members:
        return source
    first = body.splitlines()[0]
    indent = first[: len(first) - len(first.lstrip())]
    # The closing brace's own indentation starts after the last newline.
    at = source.rindex("\n", start, close) + 1
    source = source[:at] + f'{indent}"{symbol}",\n' + source[at:]
    if site.comment:
        after = source.index("\n)\n", start) + len("\n)\n")
        source = source[:after] + f"# {note}\n" + source[after:]
    return source


def note_for(symbol: str, quote_type: str, today: date) -> str:
    return (
        f"`{symbol}` added {today.isoformat()} (requested from the site, ADR 212; "
        f"Yahoo quoteType {quote_type})."
    )


def branch_for(symbol: str) -> str:
    """A git ref name for the symbol. Git refuses `^` in a ref."""
    return "fund/" + check_symbol(symbol).replace("^", "idx-").lower()


@dataclass(frozen=True)
class PullRequest:
    number: int
    state: str  # OPEN, MERGED or CLOSED, as `gh` reports it
    url: str


#: argv, cwd -> stdout. Raises `subprocess.CalledProcessError` on failure.
Command = Callable[[list[str], Path], str]


def run_command(args: list[str], cwd: Path) -> str:
    done = subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True, timeout=120)
    return done.stdout


class GitHubProposer:
    """Opens and looks up the fund PRs with `git` and `gh` on this machine."""

    #: The commit's identity. `wivie` has no git identity of its own, and the
    #: commit is the worker's, not the owner's.
    AUTHOR = (
        "-c",
        "user.name=CapitalScan ticker requests",
        "-c",
        "user.email=ticker-requests@capitalscan.invalid",
    )

    def __init__(
        self, repo: Path, command: Command = run_command, today: Callable[[], date] = date.today
    ):
        self.repo = repo
        self.command = command
        self.today = today

    def find(self, symbol: str) -> PullRequest | None:
        """The newest PR from this symbol's branch, in any state."""
        import json

        out = self.command(
            [
                "gh",
                "pr",
                "list",
                "--head",
                branch_for(symbol),
                "--state",
                "all",
                "--json",
                "number,state,url",
                "--limit",
                "1",
            ],
            self.repo,
        )
        rows = json.loads(out or "[]")
        if not rows:
            return None
        row = rows[0]
        return PullRequest(int(row["number"]), str(row["state"]), str(row["url"]))

    def open(self, symbol: str, quote_type: str) -> str:
        """Push a branch adding `symbol` to both lists and open its PR. Returns the URL."""
        branch = branch_for(symbol)
        note = note_for(symbol, quote_type, self.today())
        work = Path(tempfile.mkdtemp(prefix="capitalscan-fund-"))
        tree = work / "tree"
        run = self.command
        run(["git", "fetch", "--quiet", "origin", "main"], self.repo)
        run(["git", "worktree", "add", "--quiet", "--detach", str(tree), "origin/main"], self.repo)
        try:
            for site in SITES:
                path = tree / site.path
                text = path.read_text(encoding="utf-8")
                path.write_text(
                    add_member(text, site, symbol, note), encoding="utf-8", newline="\n"
                )
            run(
                [
                    "git",
                    *self.AUTHOR,
                    "commit",
                    "--quiet",
                    "-am",
                    f"feat(funds): add {symbol} (ADR 212 request)",
                ],
                tree,
            )
            run(["git", "push", "--quiet", "--force", "origin", f"HEAD:refs/heads/{branch}"], tree)
            body = (
                f"Requested from the site's search. Yahoo labels `{symbol}` as `{quote_type}`.\n\n"
                f"Merging adds it to `ETF_TICKERS` and `SEC_NON_FILER_TICKERS`: it joins the "
                f"trade universe unconditionally (ADR 154) and never trains (ADR 147).\n\n"
                f"After merging, pull `wivie` (and the Pi) outside a running job. The next "
                f"`cscan ticker-requests` tick then runs `add-ticker {symbol} --etf --ship`. "
                f"Closing this unmerged marks the request rejected."
            )
            return (
                run(
                    [
                        "gh",
                        "pr",
                        "create",
                        "--base",
                        "main",
                        "--head",
                        branch,
                        "--title",
                        f"Add fund {symbol} (site request)",
                        "--body",
                        body,
                    ],
                    tree,
                )
                .strip()
                .splitlines()[-1]
            )
        finally:
            try:
                run(["git", "worktree", "remove", "--force", str(tree)], self.repo)
            finally:
                shutil.rmtree(work, ignore_errors=True)
