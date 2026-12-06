"""Integration tests for D4 (3 independent SIGKILL crash-recovery trials) + isolation check."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import d4_recovery  # noqa: E402
from src.db import connect, fetch_balances, lab_config, reset_accounts  # noqa: E402


@pytest.mark.parametrize("trial", range(1, 4))
def test_d4_crash_recovery_3x_preserves_lab_db(trial):
    # Put a recognizable custom state in db-lab to prove D4 cleanup never touches db-lab.
    lcfg = lab_config()
    reset_accounts(lcfg)
    with connect(lcfg, autocommit=False, app_name="week7_sentinel") as conn:
        conn.execute("UPDATE accounts SET balance = 1234 WHERE account_id = 'A'")
        conn.execute("UPDATE accounts SET balance = 766 WHERE account_id = 'B'")
        conn.commit()

    res = d4_recovery.run_d4_crash_recovery(pause_for_prediction=False)

    assert res["settings"]["fsync"] == "on"
    assert res["settings"]["synchronous_commit"] == "on"
    assert res["settings"]["full_page_writes"] == "on"
    assert res["after_t1_commit"] == {"A": 900, "B": 1100, "C": 1000}
    assert res["t2_uncommitted_view"] == {"A": 1150, "B": 1100, "C": 750}
    assert res["recovered_balances"] == {"A": 900, "B": 1100, "C": 1000}, f"trial {trial}: {res}"
    assert res["total"] == 3000
    assert res["invariant_ok"] is True

    log_blob = "\n".join(res["recovery_log_lines"]).lower()
    assert "not properly shut down" in log_blob or "automatic recovery in progress" in log_blob
    assert "redo starts at" in log_blob

    # Verify db-lab sentinel state is completely untouched by week7_recovery down -v.
    with connect(lcfg, autocommit=True, app_name="week7_sentinel_check") as conn:
        assert fetch_balances(conn) == {"A": 1234, "B": 766, "C": 1000}

    reset_accounts(lcfg)
