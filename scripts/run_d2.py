#!/usr/bin/env python3
"""D2 — Isolation and Lost Update: naive read-modify-write vs. three repairs."""
from __future__ import annotations

from pathlib import Path
import sys
import threading
import time
from typing import Any

import psycopg

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.db import DbConfig, connect, fetch_balances, fetch_blocking_snapshot, lab_config, reset_accounts  # noqa: E402
from src.graphs import format_directed_graph, format_timeline  # noqa: E402
from src.invariants import check_invariants, format_balances  # noqa: E402


def _wait_until_blocked(cfg: DbConfig, waiter_app: str, timeout_s: float = 3.0) -> list[dict[str, Any]]:
    deadline = time.monotonic() + timeout_s
    with connect(cfg, autocommit=True, app_name="week7_d2_obs") as obs:
        while time.monotonic() < deadline:
            rows = fetch_blocking_snapshot(obs)
            for row in rows:
                if row["application_name"] == waiter_app and row["blocking_pids"]:
                    return rows
            time.sleep(0.02)
    raise TimeoutError(f"Timed out waiting for {waiter_app} to block on PostgreSQL lock")


def run_d2_naive_lost_update(cfg: DbConfig) -> dict[str, Any]:
    """Both T1 and T2 read A=1000 before the barrier is released, causing a lost update."""
    reset_accounts(cfg)
    read_barrier = threading.Barrier(2)
    t1_committed = threading.Event()
    timeline: list[tuple[str, str]] = []
    timeline_lock = threading.Lock()
    errors: list[BaseException] = []

    def record(actor: str, msg: str) -> None:
        with timeline_lock:
            timeline.append((actor, msg))

    def worker_t1() -> None:
        try:
            with connect(cfg, autocommit=False, isolation_level="READ COMMITTED", app_name="week7_d2_t1") as conn:
                a_bal = conn.execute("SELECT balance FROM accounts WHERE account_id = 'A'").fetchone()[0]
                record("T1", f"SELECT A -> {a_bal}")
                read_barrier.wait(timeout=5.0)
                new_a = a_bal - 100
                conn.execute("UPDATE accounts SET balance = %s WHERE account_id = 'A'", (new_a,))
                conn.execute("UPDATE accounts SET balance = balance + 100 WHERE account_id = 'B'")
                conn.commit()
                record("T1", f"UPDATE A={new_a}, B+=100, COMMIT")
                t1_committed.set()
        except BaseException as exc:
            errors.append(exc)
            t1_committed.set()

    def worker_t2() -> None:
        try:
            with connect(cfg, autocommit=False, isolation_level="READ COMMITTED", app_name="week7_d2_t2") as conn:
                a_bal = conn.execute("SELECT balance FROM accounts WHERE account_id = 'A'").fetchone()[0]
                record("T2", f"SELECT A -> {a_bal}")
                read_barrier.wait(timeout=5.0)
                if not t1_committed.wait(timeout=5.0):
                    raise TimeoutError("Timed out waiting for T1 commit")
                new_a = a_bal - 200
                conn.execute("UPDATE accounts SET balance = %s WHERE account_id = 'A'", (new_a,))
                conn.execute("UPDATE accounts SET balance = balance + 200 WHERE account_id = 'C'")
                conn.commit()
                record("T2", f"UPDATE A={new_a}, C+=200, COMMIT")
        except BaseException as exc:
            errors.append(exc)

    th1 = threading.Thread(target=worker_t1, daemon=True)
    th2 = threading.Thread(target=worker_t2, daemon=True)
    th1.start()
    th2.start()
    th1.join(timeout=10.0)
    th2.join(timeout=10.0)
    if th1.is_alive() or th2.is_alive():
        raise TimeoutError("D2 naive lost-update worker thread did not finish in time")
    if errors:
        raise errors[0]

    with connect(cfg, autocommit=True, app_name="week7_d2_check") as conn:
        balances = fetch_balances(conn)
    rep = check_invariants(balances)
    return {
        "mode": "naive_lost_update",
        "balances": balances,
        "total": rep.total,
        "invariant_ok": rep.ok,
        "timeline": timeline,
        "conflict_edges": [("T1", "T2"), ("T2", "T1")],
    }


def run_d2_relative_update(cfg: DbConfig) -> dict[str, Any]:
    """Repair 1: relative SQL updates under READ COMMITTED (exercises EPQ lock-wait re-evaluation)."""
    reset_accounts(cfg)
    t1_locked = threading.Event()
    t2_about_to_update = threading.Event()
    t2_blocked_seen = threading.Event()
    errors: list[BaseException] = []

    def worker_t1() -> None:
        try:
            with connect(cfg, autocommit=False, isolation_level="READ COMMITTED", app_name="week7_d2_rel_t1") as conn:
                conn.execute("UPDATE accounts SET balance = balance - 100 WHERE account_id = 'A'")
                t1_locked.set()
                if not t2_blocked_seen.wait(timeout=5.0):
                    raise TimeoutError("Observer did not observe T2 waiting on T1")
                conn.execute("UPDATE accounts SET balance = balance + 100 WHERE account_id = 'B'")
                conn.commit()
        except BaseException as exc:
            errors.append(exc)

    def worker_t2() -> None:
        try:
            with connect(cfg, autocommit=False, isolation_level="READ COMMITTED", app_name="week7_d2_rel_t2") as conn:
                if not t1_locked.wait(timeout=5.0):
                    raise TimeoutError("T1 did not acquire row lock")
                t2_about_to_update.set()
                conn.execute("UPDATE accounts SET balance = balance - 200 WHERE account_id = 'A'")
                conn.execute("UPDATE accounts SET balance = balance + 200 WHERE account_id = 'C'")
                conn.commit()
        except BaseException as exc:
            errors.append(exc)

    th1 = threading.Thread(target=worker_t1, daemon=True)
    th2 = threading.Thread(target=worker_t2, daemon=True)
    th1.start()
    th2.start()
    if not t2_about_to_update.wait(timeout=5.0):
        raise TimeoutError("T2 did not reach relative UPDATE")
    _wait_until_blocked(cfg, "week7_d2_rel_t2")
    t2_blocked_seen.set()

    th1.join(timeout=10.0)
    th2.join(timeout=10.0)
    if th1.is_alive() or th2.is_alive():
        raise TimeoutError("D2 relative-update thread did not finish")
    if errors:
        raise errors[0]

    with connect(cfg, autocommit=True, app_name="week7_d2_check") as conn:
        balances = fetch_balances(conn)
    rep = check_invariants(balances)
    return {"mode": "relative_update", "balances": balances, "total": rep.total, "invariant_ok": rep.ok}


def run_d2_select_for_update(cfg: DbConfig) -> dict[str, Any]:
    """Repair 2: pessimistic row locking with SELECT ... FOR UPDATE."""
    reset_accounts(cfg)
    t1_locked = threading.Event()
    t2_about_to_lock = threading.Event()
    t2_blocked_seen = threading.Event()
    t2_read_a: list[int] = []
    errors: list[BaseException] = []

    def worker_t1() -> None:
        try:
            with connect(cfg, autocommit=False, isolation_level="READ COMMITTED", app_name="week7_d2_fu_t1") as conn:
                a_bal = conn.execute("SELECT balance FROM accounts WHERE account_id = 'A' FOR UPDATE").fetchone()[0]
                t1_locked.set()
                if not t2_blocked_seen.wait(timeout=5.0):
                    raise TimeoutError("Observer did not observe T2 waiting on SELECT FOR UPDATE")
                conn.execute("UPDATE accounts SET balance = %s WHERE account_id = 'A'", (a_bal - 100,))
                conn.execute("UPDATE accounts SET balance = balance + 100 WHERE account_id = 'B'")
                conn.commit()
        except BaseException as exc:
            errors.append(exc)

    def worker_t2() -> None:
        try:
            with connect(cfg, autocommit=False, isolation_level="READ COMMITTED", app_name="week7_d2_fu_t2") as conn:
                if not t1_locked.wait(timeout=5.0):
                    raise TimeoutError("T1 did not lock A FOR UPDATE")
                t2_about_to_lock.set()
                a_bal = conn.execute("SELECT balance FROM accounts WHERE account_id = 'A' FOR UPDATE").fetchone()[0]
                t2_read_a.append(a_bal)
                conn.execute("UPDATE accounts SET balance = %s WHERE account_id = 'A'", (a_bal - 200,))
                conn.execute("UPDATE accounts SET balance = balance + 200 WHERE account_id = 'C'")
                conn.commit()
        except BaseException as exc:
            errors.append(exc)

    th1 = threading.Thread(target=worker_t1, daemon=True)
    th2 = threading.Thread(target=worker_t2, daemon=True)
    th1.start()
    th2.start()
    if not t2_about_to_lock.wait(timeout=5.0):
        raise TimeoutError("T2 did not reach SELECT FOR UPDATE")
    _wait_until_blocked(cfg, "week7_d2_fu_t2")
    t2_blocked_seen.set()

    th1.join(timeout=10.0)
    th2.join(timeout=10.0)
    if th1.is_alive() or th2.is_alive():
        raise TimeoutError("D2 SELECT FOR UPDATE thread did not finish")
    if errors:
        raise errors[0]

    with connect(cfg, autocommit=True, app_name="week7_d2_check") as conn:
        balances = fetch_balances(conn)
    rep = check_invariants(balances)
    return {
        "mode": "select_for_update",
        "balances": balances,
        "total": rep.total,
        "invariant_ok": rep.ok,
        "t2_observed_a": t2_read_a[0],
    }


def run_d2_serializable_retry(cfg: DbConfig, max_retries: int = 5) -> dict[str, Any]:
    """Repair 3: SERIALIZABLE (SSI) with bounded retry on SQLSTATE 40001."""
    reset_accounts(cfg)
    read_barrier = threading.Barrier(2)
    t1_committed = threading.Event()
    t2_failures: list[str] = []
    errors: list[BaseException] = []

    def worker_t1() -> None:
        try:
            with connect(cfg, autocommit=False, isolation_level="SERIALIZABLE", app_name="week7_d2_ssi_t1") as conn:
                a_bal = conn.execute("SELECT balance FROM accounts WHERE account_id = 'A'").fetchone()[0]
                read_barrier.wait(timeout=5.0)
                conn.execute("UPDATE accounts SET balance = %s WHERE account_id = 'A'", (a_bal - 100,))
                conn.execute("UPDATE accounts SET balance = balance + 100 WHERE account_id = 'B'")
                conn.commit()
                t1_committed.set()
        except BaseException as exc:
            errors.append(exc)
            t1_committed.set()

    def worker_t2() -> None:
        try:
            with connect(cfg, autocommit=False, isolation_level="SERIALIZABLE", app_name="week7_d2_ssi_t2") as conn:
                for attempt in range(1, max_retries + 1):
                    try:
                        a_bal = conn.execute("SELECT balance FROM accounts WHERE account_id = 'A'").fetchone()[0]
                        if attempt == 1:
                            read_barrier.wait(timeout=5.0)
                            if not t1_committed.wait(timeout=5.0):
                                raise TimeoutError("Timed out waiting for T1 SSI commit")
                        conn.execute("UPDATE accounts SET balance = %s WHERE account_id = 'A'", (a_bal - 200,))
                        conn.execute("UPDATE accounts SET balance = balance + 200 WHERE account_id = 'C'")
                        conn.commit()
                        return
                    except psycopg.errors.SerializationFailure as exc:
                        t2_failures.append(exc.sqlstate or "40001")
                        conn.rollback()
                raise RuntimeError(f"Exceeded max_retries={max_retries} in SERIALIZABLE retry loop")
        except BaseException as exc:
            errors.append(exc)

    th1 = threading.Thread(target=worker_t1, daemon=True)
    th2 = threading.Thread(target=worker_t2, daemon=True)
    th1.start()
    th2.start()
    th1.join(timeout=10.0)
    th2.join(timeout=10.0)
    if th1.is_alive() or th2.is_alive():
        raise TimeoutError("D2 SERIALIZABLE thread did not finish")
    if errors:
        raise errors[0]

    with connect(cfg, autocommit=True, app_name="week7_d2_check") as conn:
        balances = fetch_balances(conn)
    rep = check_invariants(balances)
    return {
        "mode": "serializable_retry",
        "balances": balances,
        "total": rep.total,
        "invariant_ok": rep.ok,
        "t2_serialization_failures": len(t2_failures),
        "sqlstates": t2_failures,
    }


def run_all(cfg: DbConfig) -> dict[str, dict[str, Any]]:
    return {
        "naive_lost_update": run_d2_naive_lost_update(cfg),
        "relative_update": run_d2_relative_update(cfg),
        "select_for_update": run_d2_select_for_update(cfg),
        "serializable_retry": run_d2_serializable_retry(cfg),
    }


def main() -> int:
    cfg = lab_config()
    try:
        results = run_all(cfg)
    except Exception as exc:
        print(f"ERROR in D2: {exc}", file=sys.stderr)
        return 1

    naive = results["naive_lost_update"]
    print("=== D2: Isolation and Lost Update ===")
    print(f"  Naive READ COMMITTED : {format_balances(naive['balances'])}")
    print(format_timeline(naive["timeline"]))
    print(format_directed_graph("Precedence Graph:", naive["conflict_edges"], note="2-cycle => not conflict-serializable"))
    print(f"  Repair 1 (Relative SQL)  : {format_balances(results['relative_update']['balances'])}")
    print(f"  Repair 2 (FOR UPDATE)    : {format_balances(results['select_for_update']['balances'])} (T2 read A={results['select_for_update']['t2_observed_a']})")
    ssi = results["serializable_retry"]
    print(f"  Repair 3 (SERIALIZABLE)  : {format_balances(ssi['balances'])} (retries={ssi['t2_serialization_failures']}, sqlstates={ssi['sqlstates']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
