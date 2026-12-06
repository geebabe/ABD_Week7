#!/usr/bin/env python3
"""D1 — Atomicity: autocommit failure vs. explicit rollback vs. explicit commit."""
from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.db import DbConfig, connect, fetch_balances, lab_config, reset_accounts  # noqa: E402
from src.invariants import check_invariants, format_balances  # noqa: E402


def run_d1_autocommit_crash(cfg: DbConfig) -> dict[str, Any]:
    reset_accounts(cfg)
    crashed = False
    with connect(cfg, autocommit=True, app_name="week7_d1_auto") as conn:
        try:
            conn.execute("UPDATE accounts SET balance = balance - 100 WHERE account_id = 'A'")
            raise RuntimeError("Simulated application crash before crediting B")
        except RuntimeError:
            crashed = True
        balances = fetch_balances(conn)
    rep = check_invariants(balances)
    return {"mode": "autocommit_crash", "crashed": crashed, "balances": balances, "invariant_ok": rep.ok, "total": rep.total}


def run_d1_explicit_rollback(cfg: DbConfig) -> dict[str, Any]:
    reset_accounts(cfg)
    rolled_back = False
    with connect(cfg, autocommit=False, app_name="week7_d1_rollback") as conn:
        try:
            conn.execute("UPDATE accounts SET balance = balance - 100 WHERE account_id = 'A'")
            raise RuntimeError("Simulated application crash before crediting B")
        except RuntimeError:
            conn.rollback()
            rolled_back = True
        balances = fetch_balances(conn)
        conn.commit()
    rep = check_invariants(balances)
    return {"mode": "explicit_rollback", "rolled_back": rolled_back, "balances": balances, "invariant_ok": rep.ok, "total": rep.total}


def run_d1_explicit_commit(cfg: DbConfig) -> dict[str, Any]:
    reset_accounts(cfg)
    with connect(cfg, autocommit=False, app_name="week7_d1_commit") as conn:
        conn.execute("UPDATE accounts SET balance = balance - 100 WHERE account_id = 'A'")
        conn.execute("UPDATE accounts SET balance = balance + 100 WHERE account_id = 'B'")
        conn.commit()
        balances = fetch_balances(conn)
        conn.commit()
    rep = check_invariants(balances)
    return {"mode": "explicit_commit", "balances": balances, "invariant_ok": rep.ok, "total": rep.total}


def run_all(cfg: DbConfig) -> dict[str, dict[str, Any]]:
    return {
        "autocommit_crash": run_d1_autocommit_crash(cfg),
        "explicit_rollback": run_d1_explicit_rollback(cfg),
        "explicit_commit": run_d1_explicit_commit(cfg),
    }


def main() -> int:
    cfg = lab_config()
    try:
        results = run_all(cfg)
    except Exception as exc:
        print(f"ERROR in D1: {exc}", file=sys.stderr)
        return 1

    print("=== D1: Atomicity (All or Nothing) ===")
    for label, key in [
        ("Run 1a (Autocommit + crash)", "autocommit_crash"),
        ("Run 1b (Explicit Tx + ROLLBACK)", "explicit_rollback"),
        ("Run 1c (Explicit Tx + COMMIT)", "explicit_commit"),
    ]:
        res = results[key]
        print(f"  {label:<34} -> {format_balances(res['balances'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
