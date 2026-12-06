#!/usr/bin/env python3
"""D3 — Locking and Deadlock: unidirectional wait inspection, 40P01 cycle, and ordered prevention."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Any

import psycopg

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.db import DbConfig, connect, fetch_balances, fetch_blocking_snapshot, fetch_lock_rows, lab_config, reset_accounts  # noqa: E402
from src.graphs import format_blocking_table, format_directed_graph  # noqa: E402
from src.invariants import check_invariants, format_balances  # noqa: E402


def _capture_compose_deadlock_log(lines: int = 25) -> list[str]:
    try:
        proc = subprocess.run(
            ["docker", "logs", "--tail", str(lines), "week7_db_lab"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return []
        raw_lines = proc.stdout.splitlines()
        out: list[str] = []
        for idx, line in enumerate(raw_lines):
            if "deadlock detected" in line.lower():
                out = raw_lines[idx : idx + 7]
        return out
    except Exception:
        return []


def run_d3_blocking_and_deadlock(cfg: DbConfig) -> dict[str, Any]:
    """Observe unidirectional blocking first, then complete circular wait to trigger SQLSTATE 40P01."""
    reset_accounts(cfg)
    both_initial_locks = threading.Barrier(2)
    t2_about_to_block = threading.Event()
    blocking_observed = threading.Event()

    snapshot_rows: list[dict[str, Any]] = []
    lock_rows: list[dict[str, Any]] = []
    outcomes: dict[str, dict[str, Any]] = {}
    outcomes_lock = threading.Lock()
    unexpected_errors: list[BaseException] = []

    def record_outcome(name: str, status: str, sqlstate: str | None = None, message: str | None = None) -> None:
        with outcomes_lock:
            outcomes[name] = {"status": status, "sqlstate": sqlstate, "message": message}

    def worker_t1() -> None:
        try:
            with connect(cfg, autocommit=False, statement_timeout_ms=8000, app_name="week7_d3_t1") as conn:
                conn.execute("UPDATE accounts SET balance = balance - 10 WHERE account_id = 'A'")
                both_initial_locks.wait(timeout=5.0)
                if not blocking_observed.wait(timeout=5.0):
                    raise TimeoutError("Observer did not confirm Stage 1 blocking before Stage 2")
                try:
                    conn.execute("UPDATE accounts SET balance = balance + 10 WHERE account_id = 'B'")
                    conn.commit()
                    record_outcome("T1", "committed")
                except psycopg.errors.DeadlockDetected as exc:
                    conn.rollback()
                    record_outcome("T1", "deadlock_victim", exc.sqlstate, str(exc).splitlines()[0])
        except BaseException as exc:
            unexpected_errors.append(exc)

    def worker_t2() -> None:
        try:
            with connect(cfg, autocommit=False, statement_timeout_ms=8000, app_name="week7_d3_t2") as conn:
                conn.execute("UPDATE accounts SET balance = balance - 10 WHERE account_id = 'B'")
                both_initial_locks.wait(timeout=5.0)
                t2_about_to_block.set()
                try:
                    conn.execute("UPDATE accounts SET balance = balance + 10 WHERE account_id = 'A'")
                    conn.commit()
                    record_outcome("T2", "committed")
                except psycopg.errors.DeadlockDetected as exc:
                    conn.rollback()
                    record_outcome("T2", "deadlock_victim", exc.sqlstate, str(exc).splitlines()[0])
        except BaseException as exc:
            unexpected_errors.append(exc)

    th1 = threading.Thread(target=worker_t1, daemon=True)
    th2 = threading.Thread(target=worker_t2, daemon=True)
    th1.start()
    th2.start()

    if not t2_about_to_block.wait(timeout=5.0):
        raise TimeoutError("T2 did not reach conflicting lock request")

    deadline = time.monotonic() + 3.0
    with connect(cfg, autocommit=True, app_name="week7_d3_obs") as obs:
        while time.monotonic() < deadline:
            rows = fetch_blocking_snapshot(obs)
            t2_rows = [r for r in rows if r["application_name"] == "week7_d3_t2" and r["blocking_pids"]]
            if t2_rows:
                snapshot_rows.extend(rows)
                lock_rows.extend(fetch_lock_rows(obs))
                break
            time.sleep(0.02)
        else:
            raise TimeoutError("Timed out observing Stage 1 blocking in pg_stat_activity")

    blocking_observed.set()
    th1.join(timeout=10.0)
    th2.join(timeout=10.0)
    if th1.is_alive() or th2.is_alive():
        raise TimeoutError("D3 worker threads did not terminate within timeout")
    if unexpected_errors:
        raise unexpected_errors[0]

    victims = [name for name, info in outcomes.items() if info["status"] == "deadlock_victim"]
    with connect(cfg, autocommit=True, app_name="week7_d3_check") as conn:
        balances = fetch_balances(conn)
    rep = check_invariants(balances)
    return {
        "mode": "blocking_and_deadlock",
        "blocking_snapshot": snapshot_rows,
        "lock_rows": lock_rows,
        "outcomes": outcomes,
        "victims": victims,
        "balances": balances,
        "total": rep.total,
        "invariant_ok": rep.ok,
        "server_log_excerpt": _capture_compose_deadlock_log(),
    }


def run_d3_ordered_prevention(cfg: DbConfig) -> dict[str, Any]:
    """Consistent ascending lock ordering (A then B) eliminates circular waits."""
    reset_accounts(cfg)
    ready_barrier = threading.Barrier(2)
    errors: list[BaseException] = []

    def ordered_transfer(app_name: str, src: str, dst: str, amount: int) -> None:
        try:
            first, second = sorted((src, dst))
            with connect(cfg, autocommit=False, statement_timeout_ms=8000, app_name=app_name) as conn:
                ready_barrier.wait(timeout=5.0)
                conn.execute(
                    "SELECT balance FROM accounts WHERE account_id IN (%s, %s) ORDER BY account_id FOR UPDATE",
                    (first, second),
                )
                conn.execute("UPDATE accounts SET balance = balance - %s WHERE account_id = %s", (amount, src))
                conn.execute("UPDATE accounts SET balance = balance + %s WHERE account_id = %s", (amount, dst))
                conn.commit()
        except BaseException as exc:
            errors.append(exc)

    th1 = threading.Thread(target=ordered_transfer, args=("week7_d3_ord_t1", "A", "B", 10), daemon=True)
    th2 = threading.Thread(target=ordered_transfer, args=("week7_d3_ord_t2", "B", "A", 20), daemon=True)
    th1.start()
    th2.start()
    th1.join(timeout=10.0)
    th2.join(timeout=10.0)
    if th1.is_alive() or th2.is_alive():
        raise TimeoutError("D3 ordered prevention thread did not finish")
    if errors:
        raise errors[0]

    with connect(cfg, autocommit=True, app_name="week7_d3_check") as conn:
        balances = fetch_balances(conn)
    rep = check_invariants(balances)
    return {"mode": "ordered_prevention", "balances": balances, "total": rep.total, "invariant_ok": rep.ok}


def run_all(cfg: DbConfig) -> dict[str, dict[str, Any]]:
    return {
        "deadlock": run_d3_blocking_and_deadlock(cfg),
        "ordered_prevention": run_d3_ordered_prevention(cfg),
    }


def main() -> int:
    cfg = lab_config()
    try:
        results = run_all(cfg)
    except Exception as exc:
        print(f"ERROR in D3: {exc}", file=sys.stderr)
        return 1

    dl = results["deadlock"]
    ord_res = results["ordered_prevention"]
    print("=== D3: Locking, Deadlock, and Prevention ===")
    print("Stage 1 — Live Unidirectional Blocking (pg_stat_activity + pg_blocking_pids):")
    print(format_blocking_table(dl["blocking_snapshot"]))
    print("\nStage 2 — Circular Wait & Deadlock Detection:")
    print(format_directed_graph("Waits-For Graph (at cycle):", [("T2", "T1"), ("T1", "T2")]))
    print(f"  Outcomes: {dl['outcomes']}")
    print(f"  Post-deadlock balances: {format_balances(dl['balances'])}")
    if dl["server_log_excerpt"]:
        print("  Server log excerpt:")
        for line in dl["server_log_excerpt"]:
            print(f"    {line}")
    print("\nStage 3 — Consistent Lock Ordering (A before B):")
    print(f"  Balances after both transfers: {format_balances(ord_res['balances'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
