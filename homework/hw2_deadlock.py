"""
H2 — Deadlock Detection (25 points)

Connection to Lab (D3):
    In D3, T1 and T2 held locks on A and B while waiting for each other's row,
    forming a circular wait detected by PostgreSQL (SQLSTATE 40P01). In a lock
    manager, the waits-for graph models who is waiting for whom.

Task:
    Implement `find_cyclic_sccs` and `detect_deadlocks` using Tarjan's or
    Kosaraju's strongly connected components (SCC) algorithm and the published
    deterministic victim policy.
"""
from __future__ import annotations

from collections.abc import Iterable


def find_cyclic_sccs(
    transactions: Iterable[int],
    waits_for: Iterable[tuple[int, int]],
) -> list[set[int]]:
    """
    Find all cyclic strongly connected components (SCCs) in a waits-for graph.

    Graph semantics:
        - Nodes: integer transaction IDs from `transactions` (deduplicated).
        - Directed edge `(waiter, blocker)` means `waiter -> blocker` (`waiter`
          is waiting for `blocker` to release a lock). Duplicate edges are
          collapsed.
        - A transaction participates in a deadlock cycle if and only if it belongs
          to a directed cycle of length >= 2, which (without self-loops) is
          equivalent to belonging to an SCC of size >= 2.

    Validation (raise ValueError on any violation):
        - Any transaction ID in `transactions` is not an `int` or is a `bool`.
        - Any element in `waits_for` is not a 2-tuple `(waiter, blocker)`.
        - Any edge endpoint `waiter` or `blocker` is not an `int` (or is `bool`),
          or is not declared in `transactions`.
        - Self-loop `(u, u)`: explicitly DISALLOWED (`raise ValueError`), because
          a transaction cannot block waiting for its own lock.

    Returns:
        List of sets, one set per cyclic SCC (each of size >= 2). Order of SCCs
        in the returned list does not matter.
    """
    # TODO: Validate inputs, build adjacency sets, and compute cyclic SCCs (size >= 2).
    raise NotImplementedError("TODO: implement find_cyclic_sccs")


def detect_deadlocks(
    transactions: Iterable[int],
    waits_for: Iterable[tuple[int, int]],
) -> tuple[set[int], set[int]]:
    """
    Detect deadlocked transactions and choose deterministic victims.

    Published Victim Policy (autograding contract):
        For each cyclic SCC `C`, select exactly ONE victim: `max(C)` (the
        highest integer transaction ID in `C`).

        Important:
        - This max-ID rule is an artificial deterministic policy used so
          grading is unambiguous. In a real DBMS, the highest ID corresponds
          to the youngest transaction only when IDs strictly encode creation
          order.
        - One detection pass returns one victim per cyclic SCC. In a complex
          SCC containing overlapping cycles (e.g. a figure-8), removing one
          victim may break only some cycles, requiring another detection pass
          in a live lock manager.
        - A transaction that merely waits on (or is waited on by) a cyclic SCC
          without belonging to any cycle is NOT in `deadlocked`.

    Returns:
        `(deadlocked, victims)` where:
          - `deadlocked` is the `set[int]` of all transactions participating in
            at least one cycle (union of all cyclic SCCs).
          - `victims` is the `set[int]` containing `max(C)` for each cyclic SCC `C`.
    """
    # TODO: Use `find_cyclic_sccs` and apply the max-ID victim rule per cyclic SCC.
    raise NotImplementedError("TODO: implement detect_deadlocks")
