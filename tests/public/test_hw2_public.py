"""Public semantic tests for H2 — Deadlock Detection."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from homework.hw2_deadlock import detect_deadlocks, find_cyclic_sccs  # noqa: E402


def test_h2_pub_01_empty_and_no_edges():
    assert find_cyclic_sccs([], []) == []
    assert detect_deadlocks([], []) == (set(), set())
    assert find_cyclic_sccs([1, 2, 3], []) == []
    assert detect_deadlocks([1, 2, 3], []) == (set(), set())


def test_h2_pub_02_acyclic_blocking_chain_not_deadlocked():
    # Blocking alone is NOT a deadlock: 1 -> 2 -> 3
    assert find_cyclic_sccs([1, 2, 3], [(1, 2), (2, 3)]) == []
    assert detect_deadlocks([1, 2, 3], [(1, 2), (2, 3)]) == (set(), set())


def test_h2_pub_03_simple_two_txn_deadlock():
    sccs = find_cyclic_sccs([1, 2], [(1, 2), (2, 1)])
    assert sccs == [{1, 2}]
    deadlocked, victims = detect_deadlocks([1, 2], [(1, 2), (2, 1)])
    assert deadlocked == {1, 2}
    assert victims == {2}


def test_h2_pub_04_upstream_waiter_excluded_from_cycle():
    # 10 waits on 1, while 1 <-> 2 form a cycle. 10 is blocked, NOT deadlocked.
    sccs = find_cyclic_sccs([1, 2, 10], [(10, 1), (1, 2), (2, 1)])
    assert sccs == [{1, 2}]
    deadlocked, victims = detect_deadlocks([1, 2, 10], [(10, 1), (1, 2), (2, 1)])
    assert deadlocked == {1, 2}
    assert victims == {2}


def test_h2_pub_05_two_independent_cycles_one_victim_each():
    deadlocked, victims = detect_deadlocks([1, 2, 5, 6, 7], [(1, 2), (2, 1), (5, 6), (6, 7), (7, 5)])
    assert deadlocked == {1, 2, 5, 6, 7}
    assert victims == {2, 7}


def test_h2_pub_06_find_cyclic_sccs_helper_only():
    sccs = find_cyclic_sccs([1, 2, 5, 6, 7, 9], [(1, 2), (2, 1), (5, 6), (6, 7), (7, 5), (9, 1)])
    assert {frozenset(c) for c in sccs} == {frozenset({1, 2}), frozenset({5, 6, 7})}
