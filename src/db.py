"""Database connection, safety-guarded reset, and lock-observation helpers."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql


REPO_ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = REPO_ROOT / "sql"
DISPOSABLE_DB_NAMES = frozenset({"txlab", "txlab_recovery"})
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


@dataclass(frozen=True)
class DbConfig:
    host: str
    port: int
    user: str
    password: str
    database: str

    @classmethod
    def from_env(cls, *, prefix: str = "LAB_", default_port: int = 54329, default_db: str = "txlab") -> "DbConfig":
        return cls(
            host=os.environ.get(f"{prefix}PGHOST", "127.0.0.1"),
            port=int(os.environ.get(f"{prefix}PGPORT", str(default_port))),
            user=os.environ.get(f"{prefix}PGUSER", "labuser"),
            password=os.environ.get(f"{prefix}PGPASSWORD", "labpass"),
            database=os.environ.get(f"{prefix}PGDATABASE", default_db),
        )

    def dsn(self) -> str:
        return (
            f"host={self.host} port={self.port} user={self.user} "
            f"password={self.password} dbname={self.database}"
        )


def lab_config() -> DbConfig:
    return DbConfig.from_env(prefix="LAB_", default_port=54329, default_db="txlab")


def recovery_config() -> DbConfig:
    return DbConfig.from_env(prefix="REC_", default_port=54330, default_db="txlab_recovery")


def verify_disposable_target(conn: psycopg.Connection[Any], config: DbConfig) -> None:
    """Refuse destructive resets or session kills unless connected to a verified disposable lab DB."""
    if config.host not in LOOPBACK_HOSTS and os.environ.get("LAB_ALLOW_REMOTE") != "1":
        raise RuntimeError(
            f"Refusing lab reset on non-loopback host {config.host!r} "
            "(set LAB_ALLOW_REMOTE=1 only for an explicit classroom server)."
        )
    if config.database not in DISPOSABLE_DB_NAMES:
        raise RuntimeError(
            f"Refusing lab operation on non-disposable database {config.database!r}; "
            f"expected one of {sorted(DISPOSABLE_DB_NAMES)}."
        )
    row = conn.execute("SELECT current_database(), current_user").fetchone()
    if row is None or row[0] != config.database:
        raise RuntimeError(f"Connected database mismatch: expected {config.database!r}, got {row!r}.")


def connect(
    config: DbConfig,
    *,
    autocommit: bool = False,
    isolation_level: str | None = None,
    statement_timeout_ms: int = 8000,
    lock_timeout_ms: int | None = None,
    app_name: str = "week7_lab",
    connect_timeout: int = 5,
) -> psycopg.Connection[Any]:
    """Open a PostgreSQL connection with bounded timeouts and explicit isolation."""
    conn = psycopg.connect(
        host=config.host,
        port=config.port,
        user=config.user,
        password=config.password,
        dbname=config.database,
        autocommit=autocommit,
        connect_timeout=connect_timeout,
        application_name=app_name,
    )
    try:
        if isolation_level is not None:
            allowed = {"READ UNCOMMITTED", "READ COMMITTED", "REPEATABLE READ", "SERIALIZABLE"}
            norm = isolation_level.strip().upper()
            if norm not in allowed:
                raise ValueError(f"Unsupported isolation level: {isolation_level!r}")
            conn.execute(f"SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL {norm}")
        if statement_timeout_ms is not None:
            conn.execute(
                sql.SQL("SET statement_timeout = {}").format(sql.Literal(int(statement_timeout_ms)))
            )
        if lock_timeout_ms is not None:
            conn.execute(
                sql.SQL("SET lock_timeout = {}").format(sql.Literal(int(lock_timeout_ms)))
            )
        if not autocommit:
            conn.commit()
        return conn
    except Exception:
        conn.close()
        raise


def ensure_schema_and_seed(conn: psycopg.Connection[Any], config: DbConfig) -> None:
    """Create the accounts table and seed A=1000, B=1000, C=1000."""
    verify_disposable_target(conn, config)
    schema_sql = (SQL_DIR / "01_schema.sql").read_text(encoding="utf-8")
    seed_sql = (SQL_DIR / "02_seed.sql").read_text(encoding="utf-8")
    conn.execute(schema_sql)
    conn.execute(seed_sql)
    conn.commit()


def reset_accounts(config: DbConfig, *, terminate_other_sessions: bool = True) -> dict[str, int]:
    """Safely terminate stray lab sessions on the disposable DB and restore initial balances."""
    with connect(config, autocommit=True, app_name="week7_reset") as conn:
        verify_disposable_target(conn, config)
        if terminate_other_sessions:
            conn.execute(
                """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = current_database()
                  AND pid <> pg_backend_pid()
                """
            )
    with connect(config, autocommit=False, app_name="week7_reset") as conn:
        ensure_schema_and_seed(conn, config)
        balances = fetch_balances(conn)
        conn.commit()
    if balances != {"A": 1000, "B": 1000, "C": 1000}:
        raise RuntimeError(f"Reset verification failed: got {balances}")
    return balances


def fetch_balances(conn: psycopg.Connection[Any]) -> dict[str, int]:
    """Return current balances keyed by account_id in sorted order."""
    rows = conn.execute(
        "SELECT account_id, balance FROM accounts ORDER BY account_id"
    ).fetchall()
    return {str(aid).strip(): int(bal) for aid, bal in rows}


def fetch_blocking_snapshot(conn: psycopg.Connection[Any]) -> list[dict[str, Any]]:
    """Return active/blocked sessions and their pg_blocking_pids in the current database."""
    rows = conn.execute(
        """
        SELECT
            a.pid,
            a.application_name,
            a.state,
            a.wait_event_type,
            a.wait_event,
            pg_blocking_pids(a.pid) AS blocking_pids,
            LEFT(a.query, 120) AS query_snippet
        FROM pg_stat_activity a
        WHERE a.datname = current_database()
          AND a.pid <> pg_backend_pid()
          AND a.application_name LIKE 'week7_%'
        ORDER BY a.pid
        """
    ).fetchall()
    return [
        {
            "pid": r[0],
            "application_name": r[1],
            "state": r[2],
            "wait_event_type": r[3],
            "wait_event": r[4],
            "blocking_pids": list(r[5] or []),
            "query": r[6],
        }
        for r in rows
    ]


def fetch_lock_rows(conn: psycopg.Connection[Any]) -> list[dict[str, Any]]:
    """Return lock rows for week7_ sessions on the current database."""
    rows = conn.execute(
        """
        SELECT
            l.pid,
            a.application_name,
            l.locktype,
            COALESCE(c.relname, '') AS relation,
            l.mode,
            l.granted,
            l.tuple::text AS tuple_tid,
            l.transactionid::text AS xid
        FROM pg_locks l
        JOIN pg_stat_activity a ON a.pid = l.pid
        LEFT JOIN pg_class c ON c.oid = l.relation
        WHERE a.datname = current_database()
          AND a.application_name LIKE 'week7_%'
          AND l.locktype IN ('relation', 'tuple', 'transactionid')
        ORDER BY l.pid, l.locktype, l.granted
        """
    ).fetchall()
    return [
        {
            "pid": r[0],
            "application_name": r[1],
            "locktype": r[2],
            "relation": r[3],
            "mode": r[4],
            "granted": r[5],
            "tuple_tid": r[6],
            "xid": r[7],
        }
        for r in rows
    ]
