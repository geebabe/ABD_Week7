# Grading Rubric — COMP5330 Week 7 (TransactionLab)

**Total Score:** 100 points
**Deliverables to Submit:**
- `homework/hw1_serializability.py` (25 pts)
- `homework/hw2_deadlock.py` (25 pts)
- `homework/hw3_recovery.py` (40 pts)
- `answers/reflection.md` (10 pts)

---

## 1. Point Breakdown

| Component | Sub-component / Partial Credit | Points | Grading Method |
|---|---|---:|---|
| **H1:** Conflict Serializability | `build_precedence_graph` (graph structure & conflict edges) | 8 | Autograded (public + private tests) |
| | `check_conflict_serializability` (cycle detection, any valid topo order, validation) | 17 | Autograded (public + private tests) |
| **H2:** Deadlock Detection | `find_cyclic_sccs` (cyclic SCCs of size >= 2, no self-loops) | 9 | Autograded (public + private tests) |
| | `detect_deadlocks` (exact cycle participants, `max(C)` victim rule, validation) | 16 | Autograded (public + private tests) |
| **H3:** Mini Recovery Engine | `analyze_wal` (LSN order, lifecycle, strict write ownership, partitions) | 12 | Autograded (public + private tests) |
| | `recover` (forward repeat-history REDO, reverse UNDO, immutability, restart-idempotence) | 28 | Autograded (public + private tests) |
| **Reflection:** Conceptual Answers | Q1: D2 schedule & conflict serializability / EPQ | 3 | Manually marked |
| | Q2: Precedence graph vs. waits-for graph & blocking | 3 | Manually marked |
| | Q3: Reverse-order UNDO & PostgreSQL / ARIES contrast | 4 | Manually marked |
| **Total** | | **100** | **90 auto + 10 manual** |

---

## 2. Public Self-Check vs. Final Private Grading

- **Public self-check (`python autograder/grade.py` or `python -m pytest tests/public -v`):**
  - Runs **only the 17 public test cases** (`5` in H1, `6` in H2, `6` in H3) plus a structural completeness check on `answers/reflection.md`.
  - Passing all public tests confirms baseline behavior, **not** a 90/90 final score.
- **Final private grading:**
  - Evaluates all public tests **plus** a private hidden test suite covering additional edge cases, invariants, and documented invalid-input rules inside [homework/README.md](homework/README.md).
  - Never hardcode test outputs; tests check semantic properties (e.g., accepting any valid topological order in `H1`, checking exact SCC sets and restart-idempotence in `H2`/`H3`).
- **Execution timeout & sandbox disclosure:**
  - Both the public runner and private grader execute each homework module in a bounded subprocess with a default **`5.0s` per-module timeout** (`--timeout`), catching syntax/import errors, `NotImplementedError`, and infinite loops gracefully.
  - Subprocess timeouts bound execution time only; they do **not** constitute a security sandbox against malicious untrusted code.

---

## 3. Written Reflection Quality Bands (10 pts)

| Band | What it looks like |
|---|---|
| **Full Marks (9–10)** | Names exact DBMS mechanisms (`R-W`/`W-W` conflicts, `EvalPlanQual`, `waiter -> blocker` vs. conflict precedence, MVCC `xmin`/`pg_xact` REDO-only vs. reverse UNDO) and explains *why* they produce the observed behavior. |
| **Good (7–8)** | Correct technical conclusions, but omits one specific mechanism (e.g., misses cross-row EPQ limitation in Q1 or ARIES distinction in Q3). |
| **Satisfactory (5–6)** | Restates lab observations accurately ("lost update happened", "SQLite/Postgres recovered T1") without connecting to graph edges or recovery internals. |
| **Weak (<5)** | Missing answers, factually incorrect mechanism claims, or conflates blocking with deadlock / PostgreSQL crash recovery with textbook UNDO. |
