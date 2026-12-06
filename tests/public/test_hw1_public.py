"""Public semantic tests for H1 — Conflict Serializability Checker."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from homework.hw1_serializability import build_precedence_graph, check_conflict_serializability  # noqa: E402


def _assert_valid_topological_order(order: list, graph: dict) -> None:
    assert order is not None
    assert len(order) == len(graph), f"Expected {len(graph)} txns, got {len(order)}"
    assert set(order) == set(graph.keys()), f"Node mismatch: {order} vs {list(graph.keys())}"
    pos = {tx: idx for idx, tx in enumerate(order)}
    for u, nbrs in graph.items():
        for v in nbrs:
            assert pos[u] < pos[v], f"Topological order violated for edge {u} -> {v} in {order}"


def test_h1_pub_01_d2_lost_update_cycle():
    ops = [("T1", "R", "A"), ("T2", "R", "A"), ("T1", "W", "A"), ("T2", "W", "A")]
    g = build_precedence_graph(ops)
    assert g == {"T1": {"T2"}, "T2": {"T1"}}
    ok, order = check_conflict_serializability(ops)
    assert ok is False
    assert order is None


def test_h1_pub_02_disjoint_items_accepts_any_valid_order():
    ops = [("T1", "R", "A"), ("T2", "R", "B"), ("T1", "W", "A"), ("T2", "W", "B")]
    g = build_precedence_graph(ops)
    assert g == {"T1": set(), "T2": set()}
    ok, order = check_conflict_serializability(ops)
    assert ok is True
    _assert_valid_topological_order(order, g)


def test_h1_pub_03_three_txn_acyclic_lecture_schedule():
    # Acyclic 3-transaction schedule where T3 starts before T2, yet must follow T1 -> serial order (T2, T1, T3)
    acyclic_ops = [
        ("T3", "R", "C"),
        ("T2", "R", "A"),
        ("T2", "W", "A"),
        ("T1", "R", "A"),
        ("T1", "W", "A"),
        ("T1", "R", "B"),
        ("T1", "W", "B"),
        ("T3", "R", "B"),
        ("T3", "W", "B"),
    ]
    g = build_precedence_graph(acyclic_ops)
    assert g == {"T2": {"T1"}, "T1": {"T3"}, "T3": set()}
    ok, order = check_conflict_serializability(acyclic_ops)
    assert ok is True
    _assert_valid_topological_order(order, g)


def test_h1_pub_04_empty_and_single_txn_no_self_loop():
    assert build_precedence_graph([]) == {}
    assert check_conflict_serializability([]) == (True, [])

    ops = [("T1", "W", "A"), ("T1", "R", "A"), ("T1", "W", "A")]
    g = build_precedence_graph(ops)
    assert g == {"T1": set()}
    assert check_conflict_serializability(ops) == (True, ["T1"])


def test_h1_pub_05_precedence_graph_ignores_read_read():
    ops = [("T1", "R", "A"), ("T2", "R", "A"), ("T3", "R", "A")]
    g = build_precedence_graph(ops)
    assert g == {"T1": set(), "T2": set(), "T3": set()}
