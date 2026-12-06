"""Public semantic tests for H3 — Mini Recovery Engine."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from homework.hw3_recovery import RecoveryResult, WalRecord, analyze_wal, recover  # noqa: E402


def test_h3_pub_01_spec_worked_example():
    # Initial A=100, B=200; T1 commits A=150; T2 uncommitted writes B=250.
    disk = {"A": 100, "B": 250}  # NO-FORCE on A, STEAL on B
    wal = [
        WalRecord(1, "T1", "BEGIN"),
        WalRecord(2, "T1", "WRITE", "A", 100, 150),
        WalRecord(3, "T2", "BEGIN"),
        WalRecord(4, "T2", "WRITE", "B", 200, 250),
        WalRecord(5, "T1", "COMMIT"),
    ]
    committed, uncommitted = analyze_wal(disk, wal)
    assert committed == frozenset({"T1"})
    assert uncommitted == frozenset({"T2"})

    res = recover(disk, wal)
    assert res == RecoveryResult(
        state={"A": 150, "B": 200},
        committed=frozenset({"T1"}),
        uncommitted=frozenset({"T2"}),
    )


def test_h3_pub_02_empty_wal_preserves_disk():
    disk = {"A": 1000, "B": 2000}
    assert analyze_wal(disk, []) == (frozenset(), frozenset())
    res = recover(disk, [])
    assert res.state == {"A": 1000, "B": 2000}
    assert res.committed == frozenset()
    assert res.uncommitted == frozenset()


def test_h3_pub_03_no_force_committed_write_missing_from_disk():
    disk = {"A": 100, "B": 200}  # neither flush reached disk
    wal = [
        WalRecord(1, "T1", "BEGIN"),
        WalRecord(2, "T1", "WRITE", "A", 100, 90),
        WalRecord(3, "T1", "WRITE", "B", 200, 210),
        WalRecord(4, "T1", "COMMIT"),
    ]
    res = recover(disk, wal)
    assert res.state == {"A": 90, "B": 210}
    assert res.committed == frozenset({"T1"})
    assert res.uncommitted == frozenset()


def test_h3_pub_04_steal_uncommitted_write_on_disk_is_undone():
    disk = {"A": 999}  # uncommitted T1 stole page A
    wal = [
        WalRecord(1, "T1", "BEGIN"),
        WalRecord(2, "T1", "WRITE", "A", 100, 999),
    ]
    res = recover(disk, wal)
    assert res.state == {"A": 100}
    assert res.committed == frozenset()
    assert res.uncommitted == frozenset({"T1"})


def test_h3_pub_05_repeated_writes_require_reverse_undo_order():
    # If undone forward instead of reverse, final A becomes 200 instead of 100!
    disk = {"A": 300}
    wal = [
        WalRecord(1, "T1", "BEGIN"),
        WalRecord(2, "T1", "WRITE", "A", 100, 200),
        WalRecord(3, "T1", "WRITE", "A", 200, 300),
    ]
    res = recover(disk, wal)
    assert res.state == {"A": 100}


def test_h3_pub_06_analyze_wal_partitions_active_and_committed():
    disk = {"A": 10, "B": 20, "C": 30}
    wal = [
        WalRecord(10, 1, "BEGIN"),
        WalRecord(20, 2, "BEGIN"),
        WalRecord(30, 1, "WRITE", "A", 10, 15),
        WalRecord(40, 2, "WRITE", "B", 20, 25),
        WalRecord(50, 2, "COMMIT"),
    ]
    committed, uncommitted = analyze_wal(disk, wal)
    assert committed == frozenset({2})
    assert uncommitted == frozenset({1})
