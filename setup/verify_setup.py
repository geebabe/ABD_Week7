#!/usr/bin/env python3
"""Week 7 TransactionLab -- environment and database setup check."""
from __future__ import annotations

import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.db import connect, ensure_schema_and_seed, fetch_balances, lab_config  # noqa: E402
from src.invariants import check_invariants  # noqa: E402


def fail(msg: str, fix: str) -> None:
    print(f"\n  FAIL  {msg}\n  FIX   {fix}\n")
    sys.exit(1)


def main() -> int:
    print("COMP5330 Week 7 lab -- setup check")
    print(f"  python  {sys.version.split()[0]}")
    if sys.version_info < (3, 11):
        fail(f"Python {sys.version.split()[0]} is older than 3.11", "Use Python 3.11 or newer")

    try:
        import psycopg
    except ImportError:
        fail("psycopg is not installed", "pip install -r requirements.txt")
    print(f"  psycopg {psycopg.__version__}")

    cfg = lab_config()
    print(f"  target  {cfg.host}:{cfg.port}/{cfg.database} (user={cfg.user})")

    try:
        with connect(cfg, autocommit=False, app_name="week7_verify") as conn:
            ver_num = int(conn.execute("SHOW server_version_num").fetchone()[0])
            ver_str = conn.execute("SHOW server_version").fetchone()[0].split()[0]
            print(f"  pg      {ver_str} (version_num={ver_num})")
            if ver_num < 160000:
                fail(f"PostgreSQL {ver_str} is older than 16", "Use postgres:16.6-alpine in compose.yaml")

            ensure_schema_and_seed(conn, cfg)
            balances = fetch_balances(conn)
            conn.commit()
    except Exception as exc:
        fail(
            f"Could not connect or initialize {cfg.host}:{cfg.port}/{cfg.database}: {exc}",
            "Run: docker compose up -d --wait",
        )

    rep = check_invariants(balances)
    if not rep.ok:
        fail(f"Unexpected initial balances: {balances}", "Run reset_accounts() or docker compose down -v && docker compose up -d --wait")

    digest_input = f"A={balances['A']},B={balances['B']},C={balances['C']},total={rep.total}"
    fp = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()[:8].upper()
    print("\n  OK  everything checks out.")
    print(f"\n      WEEK7-SETUP {fp}-{rep.total}  (pg {ver_str}, psycopg {psycopg.__version__}, port {cfg.port})\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
