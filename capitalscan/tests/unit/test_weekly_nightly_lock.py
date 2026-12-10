"""The weekly holds nightly's lock for its whole run (2026-11-17).

The two took separate locks, so on 2026-11-14 a nightly beside the weekly's
backtest deadlocked on `events` four times. These pin the wrapper text, the
way `test_premarket_slot.py` pins premarket's lock: the behaviour lives in
shell, and the regression to guard against is someone dropping the block.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def _sh() -> str:
    return (REPO / "scripts" / "run_job.sh").read_text()


def _ps1() -> str:
    return (REPO / "scripts" / "run_job.ps1").read_text()


def _nightly_runtime_cap_sec() -> int:
    unit = (REPO / "scripts" / "systemd" / "capitalscan-nightly.service").read_text()
    m = re.search(r"^RuntimeMaxSec=(\d+)h\s*$", unit, re.M)
    assert m, "capitalscan-nightly.service lost its RuntimeMaxSec"
    return int(m.group(1)) * 3600


class TestShellWrapper:
    def test_weekly_takes_nightlys_lock(self):
        sh = _sh()
        assert 'if [ "$JOB" = weekly ]; then' in sh
        assert 'exec 8>"reports/nightly/nightly.lock"' in sh

    def test_it_waits_rather_than_skipping(self):
        # A skipped weekly would lose the week's refit; a waited one only
        # starts late.
        assert 'flock -w "$WEEKLY_NIGHTLY_WAIT_SEC" 8' in _sh()

    def test_a_wait_that_runs_out_fails_so_the_unit_retries(self):
        block = _sh().split('flock -w "$WEEKLY_NIGHTLY_WAIT_SEC" 8', 1)[1]
        assert "exit 1" in block.split("fi", 1)[0]

    def test_the_wait_outlasts_any_nightly_systemd_allows(self):
        m = re.search(r"^WEEKLY_NIGHTLY_WAIT_SEC=(\d+)$", _sh(), re.M)
        assert m
        assert int(m.group(1)) > _nightly_runtime_cap_sec()

    def test_it_comes_after_the_weeklys_own_lock(self):
        # Taking nightly's lock first would let two weekly triggers queue
        # on it; the weekly's own non-blocking lock must win or lose first.
        sh = _sh()
        assert sh.index('exec 9>"$LOGDIR/${LOCKJOB}.lock"') < sh.index(
            'exec 8>"reports/nightly/nightly.lock"'
        )

    def test_nightly_and_premarket_still_skip_on_a_held_lock(self):
        # The other half of the arrangement: a lock held past the grace
        # wait still means "skip", with exit 0.
        sh = _sh()
        assert 'if ! flock -w "$LOCK_GRACE_SEC" 9; then' in sh
        assert "exit 0" in sh.split('flock -w "$LOCK_GRACE_SEC" 9', 1)[1].split("fi", 1)[0]
        assert "LOCKJOB=nightly" in sh

    def test_the_grace_outlasts_a_ticker_request_check_and_nothing_longer(self):
        # 2026-11-30 and 12-01: the ticker-requests tick on `*:0/2` held
        # nightly.lock at 05:30:00 and the premarket exited 0 unrun. The
        # wait covers that tick and a ticker build (about 5 min), and stays
        # inside the premarket's hour before 06:30.
        m = re.search(r"^LOCK_GRACE_SEC=(\d+)$", _sh(), re.M)
        assert m
        grace = int(m.group(1))
        timer = (REPO / "scripts" / "systemd" / "capitalscan-ticker-requests.timer").read_text()
        assert "OnCalendar=*:0/2" in timer
        assert 6 * 60 <= grace <= 20 * 60

    def test_premarket_checks_the_session_again_after_the_wait(self):
        after = _sh().split('flock -w "$LOCK_GRACE_SEC" 9', 1)[1]
        assert '"$JOB" = premarket' in after.split("resume-check", 1)[0]
        assert ">= 630" in after.split("resume-check", 1)[0]


class TestPowerShellMirror:
    def test_weekly_takes_nightlys_lock(self):
        ps1 = _ps1()
        assert "if ($Job -eq 'weekly')" in ps1
        assert "'nightly.lock'" in ps1

    def test_same_wait_and_failure(self):
        ps1 = _ps1()
        m = re.search(r"AddSeconds\((\d+)\)", ps1)
        assert m
        assert int(m.group(1)) > _nightly_runtime_cap_sec()
        assert "exit 1" in ps1.split("$nightlyLockPath after", 1)[1].split("}", 1)[0]


class TestOneshotUnitsAreCapped:
    def test_a_oneshot_unit_caps_its_run_with_timeoutstartsec(self):
        # systemd 257 on `wivie` ignores RuntimeMaxSec= for Type=oneshot
        # (`systemd-analyze verify`, 2026-12-09). ticker-requests carried
        # RuntimeMaxSec=2h and ran uncapped while holding nightly.lock, and a
        # held lock makes the nightly and premarket skip.
        oneshots = [
            p
            for p in sorted((REPO / "scripts" / "systemd").glob("*.service"))
            if "Type=oneshot" in p.read_text()
        ]
        assert any(p.name == "capitalscan-ticker-requests.service" for p in oneshots)
        for p in oneshots:
            unit = p.read_text()
            assert not re.search(r"^RuntimeMaxSec=", unit, re.M), p.name
            assert re.search(r"^TimeoutStartSec=\S+$", unit, re.M), p.name
