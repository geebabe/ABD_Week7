"""Smoke checks verifying starter modules import cleanly and expose expected APIs."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from homework import hw1_serializability, hw2_deadlock, hw3_recovery  # noqa: E402


def test_starters_export_expected_symbols():
    assert callable(hw1_serializability.build_precedence_graph)
    assert callable(hw1_serializability.check_conflict_serializability)
    assert callable(hw2_deadlock.find_cyclic_sccs)
    assert callable(hw2_deadlock.detect_deadlocks)
    assert callable(hw3_recovery.analyze_wal)
    assert callable(hw3_recovery.recover)
    assert hw3_recovery.WalRecord is not None
    assert hw3_recovery.RecoveryResult is not None


def test_unfinished_starters_or_solutions_do_not_crash_on_import():
    # Allows CI to pass cleanly even when student TODOs raise NotImplementedError.
    for fn, args in [
        (hw1_serializability.build_precedence_graph, ([],)),
        (hw2_deadlock.find_cyclic_sccs, ([], [])),
        (hw3_recovery.analyze_wal, ({}, [])),
    ]:
        try:
            fn(*args)
        except NotImplementedError:
            pass


def test_walkthrough_notebook_structure_and_placeholders():
    import json

    wt_path = ROOT / "ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb"
    assert wt_path.exists(), "Missing walkthrough notebook ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb"
    nb = json.loads(wt_path.read_text(encoding="utf-8"))
    sources = "\n".join("".join(c.get("source", [])) for c in nb["cells"])

    for todo in ("TODO 1", "TODO 2", "TODO 3", "TODO 4", "TODO 5"):
        assert todo in sources, f"Missing placeholder {todo} in walkthrough notebook"
    for q in ("Q1.", "Q2.", "Q3.", "Q4.", "Q5.", "Q6.", "Q7.", "Q8."):
        assert q in sources, f"Missing question {q} in walkthrough notebook"
    for i, cell in enumerate(nb["cells"]):
        if cell.get("cell_type") == "code":
            assert cell.get("outputs") == [], f"Walkthrough cell {i} has cached outputs"
            assert cell.get("execution_count") is None, f"Walkthrough cell {i} has execution_count"
