"""Integration tests for D1, D2 (10x regression), and D3 (10x regression) against PostgreSQL 16."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import run_d1, run_d2, run_d3  # noqa: E402
from src.db import connect, fetch_balances, lab_config, reset_accounts  # noqa: E402


@pytest.fixture(scope="module")
def cfg():
    c = lab_config()
    reset_accounts(c)
    return c


def test_d1_atomicity_outcomes(cfg):
    res = run_d1.run_all(cfg)
    assert res["autocommit_crash"]["balances"] == {"A": 900, "B": 1000, "C": 1000}
    assert res["autocommit_crash"]["total"] == 2900
    assert res["autocommit_crash"]["invariant_ok"] is False

    assert res["explicit_rollback"]["balances"] == {"A": 1000, "B": 1000, "C": 1000}
    assert res["explicit_rollback"]["total"] == 3000
    assert res["explicit_rollback"]["invariant_ok"] is True

    assert res["explicit_commit"]["balances"] == {"A": 900, "B": 1100, "C": 1000}
    assert res["explicit_commit"]["total"] == 3000
    assert res["explicit_commit"]["invariant_ok"] is True


@pytest.mark.parametrize("trial", range(1, 11))
def test_d2_lost_update_and_repairs_10x(cfg, trial):
    res = run_d2.run_all(cfg)

    naive = res["naive_lost_update"]
    assert naive["balances"] == {"A": 800, "B": 1100, "C": 1200}, f"trial {trial}: {naive}"
    assert naive["total"] == 3100
    assert naive["invariant_ok"] is False

    for key in ("relative_update", "select_for_update", "serializable_retry"):
        rep = res[key]
        assert rep["balances"] == {"A": 700, "B": 1100, "C": 1200}, f"trial {trial} ({key}): {rep}"
        assert rep["total"] == 3000
        assert rep["invariant_ok"] is True

    assert res["select_for_update"]["t2_observed_a"] == 900
    assert res["serializable_retry"]["t2_serialization_failures"] >= 1
    assert "40001" in res["serializable_retry"]["sqlstates"]


@pytest.mark.parametrize("trial", range(1, 11))
def test_d3_blocking_deadlock_and_prevention_10x(cfg, trial):
    res = run_d3.run_all(cfg)
    dl = res["deadlock"]

    blocked = [r for r in dl["blocking_snapshot"] if r["application_name"] == "week7_d3_t2" and r["blocking_pids"]]
    assert len(blocked) == 1, f"trial {trial}: expected T2 blocked in pg_stat_activity, got {dl['blocking_snapshot']}"
    assert blocked[0]["wait_event_type"] == "Lock"
    assert any(not r["granted"] for r in dl["lock_rows"])

    assert len(dl["victims"]) == 1, f"trial {trial}: expected 1 deadlock victim, got {dl['outcomes']}"
    victim_name = dl["victims"][0]
    survivor_name = "T1" if victim_name == "T2" else "T2"
    assert dl["outcomes"][victim_name]["sqlstate"] == "40P01"
    assert dl["outcomes"][survivor_name]["status"] == "committed"
    expected_after_victim = (
        {"A": 990, "B": 1010, "C": 1000}
        if victim_name == "T2"
        else {"A": 1010, "B": 990, "C": 1000}
    )
    assert dl["balances"] == expected_after_victim
    assert dl["total"] == 3000
    assert dl["invariant_ok"] is True

    ord_res = res["ordered_prevention"]
    assert ord_res["balances"] == {"A": 1010, "B": 990, "C": 1000}
    assert ord_res["total"] == 3000
    assert ord_res["invariant_ok"] is True


def test_reset_safety_guard_rejects_non_disposable_db(cfg):
    from src.db import DbConfig, verify_disposable_target
    bad_cfg = DbConfig(host="127.0.0.1", port=cfg.port, user=cfg.user, password=cfg.password, database="postgres")
    with connect(cfg, autocommit=True) as conn:
        with pytest.raises(RuntimeError, match="non-disposable"):
            verify_disposable_target(conn, bad_cfg)
        assert fetch_balances(conn) == {"A": 1010, "B": 990, "C": 1000}
