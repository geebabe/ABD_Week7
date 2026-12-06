"""
H1 — Conflict Serializability Checker (25 points)

Connection to Lab (D2):
    In D2, T1 and T2 interleaved reads and writes on account A and produced a
    lost update (total = 3100). The DBMS perspective abstracts each execution
    into a schedule of R(item) and W(item) operations and checks correctness via
    the conflict precedence (dependency) graph.

Task:
    Implement `build_precedence_graph` and `check_conflict_serializability`
    according to the formal contract below.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Optional, Union

TxId = Union[int, str]
Operation = tuple[TxId, str, str]  # (tx_id, op, item) where op in {"R", "W"}


def build_precedence_graph(
    operations: Sequence[Operation],
    transactions: Optional[Iterable[TxId]] = None,
) -> dict[TxId, set[TxId]]:
    """
    Build the conflict precedence (dependency) graph for a schedule.

    Nodes:
        - If `transactions` is provided (not None), the node set is the set of
          declared transaction IDs in `transactions`. Every `tx_id` appearing in
          `operations` must belong to `transactions`; otherwise raise ValueError.
          Declared transactions with zero operations must still appear as keys
          mapped to an empty set (`set()`).
        - If `transactions` is None, the node set is the set of distinct `tx_id`
          values appearing in `operations`.

    Edges:
        Add a directed edge `Ti -> Tj` (i.e. `Tj in graph[Ti]`) iff:
          1. `Ti != Tj` (no self-loops from repeated operations inside one txn),
          2. There exist indices `a < b` in `operations` with
             `operations[a] = (Ti, op_i, item_a)` and
             `operations[b] = (Tj, op_j, item_b)`,
          3. `item_a == item_b` (same data item), and
          4. At least one of `op_i`, `op_j` is `"W"` (R-W, W-R, or W-W conflict;
             R-R does NOT conflict).

    Validation (raise ValueError on any violation):
        - `operations` contains an element that is not a 3-tuple `(tx_id, op, item)`.
        - Any `tx_id` (in `operations` or `transactions`) is not an `int`
          (excluding `bool`) or non-empty, non-whitespace `str`.
        - Any `op` is not exact `"R"` or `"W"`.
        - Any `item` is not a non-empty, non-whitespace `str`.
        - `transactions` is provided and an operation references an undeclared `tx_id`.

    Returns:
        Adjacency dict mapping every node `tx_id` to a `set` of outgoing neighbor
        `tx_id`s.
    """
    # TODO: Validate inputs, register all nodes, and add directed conflict edges.
    raise NotImplementedError("TODO: implement build_precedence_graph")


def check_conflict_serializability(
    operations: Sequence[Operation],
    transactions: Optional[Iterable[TxId]] = None,
) -> tuple[bool, Optional[list[TxId]]]:
    """
    Determine whether `operations` is conflict-serializable.

    Uses the precedence graph from `build_precedence_graph(operations, transactions)`:
      - If the graph is acyclic, return `(True, serial_order)` where `serial_order`
        is a list containing every transaction node exactly once, and for every
        edge `u -> v` in the precedence graph, `u` appears before `v` in
        `serial_order`. Any valid topological order is accepted.
      - If the graph contains a cycle, return `(False, None)`.
      - An empty schedule (`operations=[]`, `transactions=None` or `[]`) is
        conflict-serializable and returns `(True, [])`.

    All validation rules from `build_precedence_graph` apply (raise ValueError).
    """
    # TODO: Build the precedence graph and run topological sort / cycle detection.
    raise NotImplementedError("TODO: implement check_conflict_serializability")
