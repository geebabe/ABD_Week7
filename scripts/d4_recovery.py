#!/usr/bin/env python3
"""D4 — Durability and Crash Recovery on an isolated disposable PostgreSQL 16 instance."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.db import DbConfig, connect, ensure_schema_and_seed, fetch_balances, recovery_config  # noqa: E402
from src.invariants import check_invariants, format_balances  # noqa: E402

COMPOSE_RECOVERY_FILE = ROOT / "compose.recovery.yaml"
RECOVERY_PROJECT = "week7_recovery"
RECOVERY_SERVICE = "db-recovery"


def _compose(args: list[str], *, check: bool = True, timeout: int = 60) -> subprocess.CompletedProcess[str]:
    cmd = [
        "docker",
        "compose",
        "-f",
        str(COMPOSE_RECOVERY_FILE),
        "-p",
        RECOVERY_PROJECT,
        *args,
    ]
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=timeout,
        check=False,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"OUTPUT:\n{proc.stdout}"
        )
    return proc


def _wait_for_pg_ready(cfg: DbConfig, timeout_s: float = 30.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with connect(cfg, autocommit=True, app_name="week7_d4_wait", connect_timeout=2) as conn:
                conn.execute("SELECT 1").fetchone()
                return
        except Exception as exc:
            last_err = exc
            time.sleep(0.3)
    raise TimeoutError(f"Disposable recovery DB did not accept connections within {timeout_s}s: {last_err}")


def run_d4_crash_recovery(
    cfg: DbConfig | None = None,
    *,
    pause_for_prediction: bool = False,
) -> dict[str, Any]:
    """Run one complete isolated SIGKILL crash-and-recovery trial on week7_recovery."""
    cfg = cfg or recovery_config()
    if cfg.database != "txlab_recovery":
        raise RuntimeError(f"Refusing D4 on non-recovery database {cfg.database!r}")

    # Start from a completely fresh volume for this isolated project.
    _compose(["down", "-v", "--remove-orphans"], check=False)
    try:
        _compose(["up", "-d", "--wait", RECOVERY_SERVICE], timeout=90)
        _wait_for_pg_ready(cfg)

        with connect(cfg, autocommit=False, app_name="week7_d4_setup") as conn:
            settings = {
                "fsync": conn.execute("SHOW fsync").fetchone()[0],
                "synchronous_commit": conn.execute("SHOW synchronous_commit").fetchone()[0],
                "full_page_writes": conn.execute("SHOW full_page_writes").fetchone()[0],
                "wal_level": conn.execute("SHOW wal_level").fetchone()[0],
            }
            ensure_schema_and_seed(conn, cfg)
            initial_balances = fetch_balances(conn)
            conn.commit()

            # T1: Committed transfer (100 from A to B)
            conn.execute("UPDATE accounts SET balance = balance - 100 WHERE account_id = 'A'")
            conn.execute("UPDATE accounts SET balance = balance + 100 WHERE account_id = 'B'")
            conn.commit()
            committed_balances = fetch_balances(conn)
            conn.commit()

        # T2: Uncommitted transfer (250 from C to A) kept open across SIGKILL
        t2_conn = connect(cfg, autocommit=False, app_name="week7_d4_uncommitted")
        try:
            t2_conn.execute("UPDATE accounts SET balance = balance - 250 WHERE account_id = 'C'")
            t2_conn.execute("UPDATE accounts SET balance = balance + 250 WHERE account_id = 'A'")
            uncommitted_t2_view = fetch_balances(t2_conn)

            if pause_for_prediction:
                input(
                    "\n[Prediction Pause] T1 committed A->B (100); T2 updated C->A (250) WITHOUT commit.\n"
                    "Predict (A, B, C) and total after SIGKILL + restart, then press Enter to kill the server... "
                )

            _compose(["kill", "-s", "SIGKILL", RECOVERY_SERVICE], timeout=20)
        finally:
            try:
                t2_conn.close()
            except Exception:
                pass

        # Restart on the preserved w7_recovery_data volume
        _compose(["up", "-d", "--wait", RECOVERY_SERVICE], timeout=90)
        _wait_for_pg_ready(cfg)

        with connect(cfg, autocommit=True, app_name="week7_d4_verify") as conn:
            recovered_balances = fetch_balances(conn)

        logs_proc = _compose(["logs", "--no-color", "--tail=80", RECOVERY_SERVICE], timeout=20)
        recovery_log_lines = [
            line for line in logs_proc.stdout.splitlines()
            if any(
                kw in line.lower()
                for kw in (
                    "not properly shut down",
                    "automatic recovery in progress",
                    "redo starts at",
                    "redo done at",
                    "database system is ready to accept connections",
                )
            )
        ]

        rep = check_invariants(recovered_balances)
        return {
            "settings": settings,
            "initial_balances": initial_balances,
            "after_t1_commit": committed_balances,
            "t2_uncommitted_view": uncommitted_t2_view,
            "recovered_balances": recovered_balances,
            "total": rep.total,
            "invariant_ok": rep.ok,
            "recovery_log_lines": recovery_log_lines,
        }
    finally:
        _compose(["down", "-v", "--remove-orphans"], check=False)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interactive", action="store_true", help="Pause for student prediction before SIGKILL")
    args = parser.parse_args()

    try:
        res = run_d4_crash_recovery(pause_for_prediction=args.interactive)
    except Exception as exc:
        print(f"ERROR in D4: {exc}", file=sys.stderr)
        return 1

    print("=== D4: Durability and Crash Recovery (Isolated SIGKILL Trial) ===")
    print(f"  Effective settings   : {res['settings']}")
    print(f"  Initial state        : {format_balances(res['initial_balances'])}")
    print(f"  After T1 COMMIT      : {format_balances(res['after_t1_commit'])}")
    print(f"  T2 uncommitted view  : {format_balances(res['t2_uncommitted_view'])}")
    print(f"  Recovered after crash: {format_balances(res['recovered_balances'])}")
    print("  Recovery log lines:")
    for line in res["recovery_log_lines"]:
        print(f"    {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
