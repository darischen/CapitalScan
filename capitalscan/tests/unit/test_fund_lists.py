"""ADR 212: the PR that lists a requested fund edits real source correctly.

Each test edits the repository's own files in memory, so a reshaped list
fails here before the worker opens a broken PR.
"""

from __future__ import annotations

import ast
import subprocess
from datetime import date
from pathlib import Path

import pytest

from capitalscan.jobs import fund_lists as fl

ROOT = Path(__file__).resolve().parents[3]
NOTE = fl.note_for("SCHD", "ETF", date(2026, 11, 30))


def _members(source: str, site: fl.ListSite) -> list[str]:
    """The string elements of the set `site.opens` begins, read by `ast`."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Set) and source.count(site.opens) == 1:
            start = source.index(site.opens) + len(site.opens)
            line = source[:start].count("\n")
            if node.lineno == line:
                return [
                    e.value
                    for e in node.elts
                    if isinstance(e, ast.Constant) and isinstance(e.value, str)
                ]
    raise AssertionError(f"no set found for {site.path}")


@pytest.mark.parametrize("site", fl.SITES, ids=lambda s: s.path)
def test_adding_a_fund_keeps_the_file_valid_python_with_one_more_member(site: fl.ListSite) -> None:
    source = (ROOT / site.path).read_text(encoding="utf-8")
    before = _members(source, site)
    after_source = fl.add_member(source, site, "SCHD", NOTE)
    assert _members(after_source, site) == [*before, "SCHD"]


@pytest.mark.parametrize("site", fl.SITES, ids=lambda s: s.path)
def test_adding_twice_is_adding_once(site: fl.ListSite) -> None:
    source = (ROOT / site.path).read_text(encoding="utf-8")
    once = fl.add_member(source, site, "SCHD", NOTE)
    assert fl.add_member(once, site, "SCHD", NOTE) == once


def test_the_dated_note_goes_directly_under_the_list() -> None:
    """Every earlier addition is recorded newest first under the `)`."""
    site = fl.SITES[0]
    source = (ROOT / site.path).read_text(encoding="utf-8")
    edited = fl.add_member(source, site, "SCHD", NOTE)
    assert f'        "SCHD",\n    }}\n)\n# {NOTE}\n' in edited


def test_the_test_pinning_the_list_gets_no_note() -> None:
    site = fl.SITES[2]
    source = (ROOT / site.path).read_text(encoding="utf-8")
    assert NOTE not in fl.add_member(source, site, "SCHD", NOTE)


def test_the_two_lists_stay_equal_after_an_edit() -> None:
    """`test_etf_universe_exemption` requires it; a PR that broke it would
    fail CI and wait on the owner for nothing."""
    edited = [
        _members(fl.add_member((ROOT / s.path).read_text(encoding="utf-8"), s, "^RUT", NOTE), s)
        for s in fl.SITES
    ]
    assert set(edited[0]) == set(edited[1]) == set(edited[2])


@pytest.mark.parametrize("bad", ['A"B', "abc", "", "SCHD\n", "TOOLONGSYMBOL"])
def test_a_symbol_outside_the_site_rule_never_reaches_source(bad: str) -> None:
    site = fl.SITES[0]
    source = (ROOT / site.path).read_text(encoding="utf-8")
    with pytest.raises(fl.ListEditError):
        fl.add_member(source, site, bad, NOTE)


def test_a_reshaped_list_is_refused_rather_than_guessed_at() -> None:
    site = fl.SITES[0]
    source = 'ETF_TICKERS: frozenset[str] = frozenset(\n    {\n        "QQQ", "SPY",\n    }\n)\n'
    with pytest.raises(fl.ListEditError):
        fl.add_member(source, site, "SCHD", NOTE)


def test_an_index_gets_a_branch_name_git_accepts() -> None:
    assert fl.branch_for("^RUT") == "fund/idx-rut"
    assert fl.branch_for("BRK.B") == "fund/brk.b"


class _Shell:
    """Records commands. `worktree add` copies the three real files into
    the worktree path, so the edit runs against real source."""

    def __init__(self, fail_on: str | None = None):
        self.calls: list[list[str]] = []
        self.fail_on = fail_on

    def __call__(self, args: list[str], cwd: Path) -> str:
        self.calls.append(args)
        if self.fail_on and self.fail_on in args:
            raise subprocess.CalledProcessError(1, args, stderr="denied")
        if args[:3] == ["git", "worktree", "add"]:
            tree = Path(args[-2])
            for site in fl.SITES:
                (tree / site.path).parent.mkdir(parents=True, exist_ok=True)
                (tree / site.path).write_text(
                    (ROOT / site.path).read_text(encoding="utf-8"), encoding="utf-8"
                )
        if args[:3] == ["gh", "pr", "create"]:
            tree = Path(cwd)
            for site in fl.SITES:
                assert '"SCHD",' in (tree / site.path).read_text(encoding="utf-8")
            return "https://github.com/o/r/pull/301\n"
        return ""


def test_open_pushes_a_branch_and_returns_the_pr_url() -> None:
    shell = _Shell()
    proposer = fl.GitHubProposer(ROOT, command=shell, today=lambda: date(2026, 11, 30))
    assert proposer.open("SCHD", "ETF") == "https://github.com/o/r/pull/301"
    verbs = [
        c[1] if c[0] == "git" and c[1] != "-c" else c[0] + ":" + c[2] if c[0] == "gh" else "commit"
        for c in shell.calls
    ]
    assert verbs == ["fetch", "worktree", "commit", "push", "gh:create", "worktree"]
    push = next(c for c in shell.calls if "push" in c)
    assert push[-1] == "HEAD:refs/heads/fund/schd"


def test_open_removes_the_worktree_even_when_the_push_fails() -> None:
    shell = _Shell(fail_on="push")
    proposer = fl.GitHubProposer(ROOT, command=shell)
    with pytest.raises(subprocess.CalledProcessError):
        proposer.open("SCHD", "ETF")
    assert shell.calls[-1][:3] == ["git", "worktree", "remove"]


def test_open_never_touches_the_checkout_the_jobs_run_from() -> None:
    """Split brain (OPERATIONS.md): every write happens in the worktree."""
    shell = _Shell()
    fl.GitHubProposer(ROOT, command=shell).open("SCHD", "ETF")
    for args in shell.calls:
        assert not ({"checkout", "pull", "reset", "merge"} & set(args))
