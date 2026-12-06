"""
H3 — Mini Recovery Engine (40 points)

Connection to Lab (D4 & Lecture 21):
    In D4, PostgreSQL survived a SIGKILL crash by replaying WAL redo records for
    committed transactions while ignoring uncommitted tuples via MVCC visibility.
    In this homework, you implement the classic educational STEAL + NO-FORCE WAL
    recovery model from Lecture 21: Repeat-History REDO followed by reverse-order
    UNDO. (Unlike full ARIES, there are no checkpoints, CLRs, or PageLSNs, and
    unlike PostgreSQL, uncommitted writes are explicitly undone via before-images.)

Task:
    Implement `analyze_wal` and `recover` according to the strict WAL contract
    below.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Optional, Union

TxId = Union[int, str]
RecordKind = Literal["BEGIN", "WRITE", "COMMIT"]


@dataclass(frozen=True)
class WalRecord:
    """
    Immutable Write-Ahead Log record.

    Valid forms:
      - `WalRecord(lsn=1, tx_id="T1", kind="BEGIN")` (item/before/after must be None)
      - `WalRecord(lsn=2, tx_id="T1", kind="WRITE", item="A", before=100, after=150)`
      - `WalRecord(lsn=3, tx_id="T1", kind="COMMIT")` (item/before/after must be None)
    """

    lsn: int
    tx_id: TxId
    kind: RecordKind
    item: Optional[str] = None
    before: Optional[int] = None
    after: Optional[int] = None


@dataclass(frozen=True)
class RecoveryResult:
    """Outcome of crash recovery."""

    state: dict[str, int]
    committed: frozenset[TxId]
    uncommitted: frozenset[TxId]


def analyze_wal(
    disk_state: Mapping[str, int],
    wal: Sequence[WalRecord],
) -> tuple[frozenset[TxId], frozenset[TxId]]:
    """
    Validate the WAL and partition started transactions into committed and uncommitted.

    Assumptions & Validation Rules (raise ValueError on any violation):
      1. `disk_state`: keys must be non-empty, non-whitespace `str`; values must
         be `int` (excluding `bool`).
      2. LSNs: every `WalRecord.lsn` must be an `int` (excluding `bool`) and
         strictly increasing across `wal` (`prev_lsn < curr_lsn`).
      3. `tx_id`: must be `int` (excluding `bool`) or non-empty, non-whitespace `str`.
      4. `kind` & payload:
         - `"BEGIN"` and `"COMMIT"` must have `item is None`, `before is None`,
           and `after is None`.
         - `"WRITE"` must have `item` as a key present in `disk_state`, and
           `before`, `after` as `int` (excluding `bool`).
         - Any other `kind` raises `ValueError`.
      5. Transaction lifecycle (no explicit ABORT records in this model):
         - A transaction must start with `"BEGIN"` before any `"WRITE"` or `"COMMIT"`.
         - Duplicate `"BEGIN"` for the same `tx_id`, or any record after `"COMMIT"`
           for the same `tx_id`, raises `ValueError`.
      6. Strict per-item write ownership (no dirty writes):
         - While a transaction `T` is active (started and not yet committed) and
           has written `item`, no other transaction may `"WRITE"` `item` until `T`
           commits. (Release `T`'s item write ownership when `T` commits.)

    Returns:
        `(committed, uncommitted)` where `committed` is the `frozenset` of
        transactions that have a `"COMMIT"` record, and `uncommitted` is the
        `frozenset` of started transactions that never committed.
    """
    # TODO: Validate disk_state and WAL records, enforce lifecycle & strict ownership.
    raise NotImplementedError("TODO: implement analyze_wal")


def recover(
    disk_state: Mapping[str, int],
    wal: Sequence[WalRecord],
) -> RecoveryResult:
    """
    Recover the database state from a crash-time `disk_state` and durable `wal`.

    Model & Algorithm (Repeat-History REDO + Reverse UNDO):
      - Inputs are immutable: do NOT mutate `disk_state` or `wal`.
      - Crash-snapshot assumption: `disk_state` obeys the WAL rule (any page
        update reflected in `disk_state` has its `WRITE` record already present
        in `wal`, and `COMMIT` appears only after all `WRITE`s of that txn).
      - Step 1 (Analysis): Call `analyze_wal(disk_state, wal)` to validate inputs
        and obtain `(committed, uncommitted)`.
      - Step 2 (Redo — Repeat History): Starting from a fresh copy of `disk_state`,
        replay `state[rec.item] = rec.after` for ALL `"WRITE"` records (both
        committed and uncommitted) in FORWARD LSN order.
      - Step 3 (Undo): For all `"WRITE"` records belonging to `uncommitted`
        transactions, apply `state[rec.item] = rec.before` in REVERSE LSN order.

    Idempotence Contract:
      - Pure repeatability: repeated calls with the same inputs return equal
        results without side effects.
      - Restart-idempotence: `recover(recover(disk_state, wal).state, wal)`
        must produce the exact same `RecoveryResult` as `recover(disk_state, wal)`.

    Returns:
        `RecoveryResult(state=..., committed=..., uncommitted=...)`
    """
    # TODO: Run Analysis, Forward Repeat-History REDO, and Reverse UNDO.
    raise NotImplementedError("TODO: implement recover")
