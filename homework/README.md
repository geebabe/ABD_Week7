# Week 7 Homework — TransactionLab Algorithms & Reflection

**Total Score:** 100 points
**Environment:** Pure Python 3.11+ and `pytest` (no Docker or PostgreSQL required)

---

## Grading Breakdown

| Component | File | Points | Grading Method |
|---|---|---:|---|
| **H1:** Conflict Serializability Checker | `homework/hw1_serializability.py` | **25** | Autograded (public + private hidden tests) |
| **H2:** Deadlock Detection | `homework/hw2_deadlock.py` | **25** | Autograded (public + private hidden tests) |
| **H3:** Mini Recovery Engine | `homework/hw3_recovery.py` | **40** | Autograded (public + private hidden tests) |
| **Reflection:** 3 Conceptual Questions | `answers/reflection.md` | **10** | Manually marked (`3 + 3 + 4`) |
| **Total** | | **100** | |

### Public vs. Private Grading
- **Public self-check (`python autograder/grade.py` / `pytest tests/public -v`):** Gives fast feedback on core behavior classes and partial-credit helpers. It runs **only public tests** and does **not** reflect your final private score or grade `answers/reflection.md`.
- **Final assessment:** Instructor grading runs both the public suite and a private hidden test suite (covering additional edge cases, invalid inputs, and invariants within the published contracts below) plus manual marking of `answers/reflection.md`.
- **Execution & timeout note:** Both the public self-check (`autograder/grade.py`) and the private instructor grader run each homework module in a bounded subprocess with a default **`5.0s` per-module timeout** (configurable via `--timeout`). This catches non-terminating loops cleanly, but is **not** a security sandbox against malicious untrusted code. Keep your implementations deterministic and fast (`< 1s` per test).

---

## Homework-Only Setup (Local or Colab)

```bash
pip install -r requirements-homework.txt
python -m pytest tests/public -v
python autograder/grade.py
```

---

## H1 — Conflict Serializability Checker (25 pts)

### Learning Objective & Lab Connection
In **D2**, concurrent `READ COMMITTED` transactions `T1` and `T2` produced a lost update (`total = 3100`). Formal concurrency control models executions as schedules of `R(item)` and `W(item)` operations and tests **conflict serializability** via the precedence (dependency) graph (Lecture 19).

### Contract (`homework/hw1_serializability.py`)
- `build_precedence_graph(operations, transactions=None) -> dict[TxId, set[TxId]]` (**8 pts partial credit** via structural graph tests)
- `check_conflict_serializability(operations, transactions=None) -> tuple[bool, list[TxId] | None]` (**17 pts** across serializability & valid topological order tests)

**Rules:**
- `TxId`: `int` (excluding `bool`) or non-empty, non-whitespace `str`.
- `Operation`: `(tx_id, op, item)` where `op` is `"R"` or `"W"` (case-sensitive) and `item` is a non-empty, non-whitespace `str`.
- `transactions`: optional iterable of declared `TxId`s. If given, every `tx_id` in `operations` must belong to `transactions`, and declared transactions with zero operations still appear as isolated nodes.
- **Conflict edge `Ti -> Tj`:** exists iff `Ti != Tj`, `operations[a]` (`Ti`) precedes `operations[b]` (`Tj`) (`a < b`) on the same `item`, and at least one operation is `"W"`. `R-R` does not conflict. Self-loops are never created.
- **Return:** `(True, serial_order)` if acyclic (any valid topological ordering of all nodes is accepted), or `(False, None)` if cyclic. Empty schedule returns `(True, [])`.
- **Invalid input:** raise `ValueError`.

### Worked Example
`operations = [("T1", "R", "A"), ("T2", "R", "A"), ("T1", "W", "A"), ("T2", "W", "A")]`
- `R1(A)` before `W2(A)` and `W1(A)` before `W2(A)` add `T1 -> T2`.
- `R2(A)` before `W1(A)` adds `T2 -> T1`.
- Cycle `T1 <-> T2` -> `check_conflict_serializability` returns `(False, None)`.

---

## H2 — Deadlock Detection (25 pts)

### Learning Objective & Lab Connection
In **D3**, `T1` and `T2` formed a circular lock wait detected by PostgreSQL (`SQLSTATE 40P01`). Lock managers represent blocking dependencies as a directed **waits-for graph** (`waiter -> blocker`) and find cycles to pick a deadlock victim (Lecture 20).

### Contract (`homework/hw2_deadlock.py`)
- `find_cyclic_sccs(transactions, waits_for) -> list[set[int]]` (**9 pts partial credit** via SCC structure tests)
- `detect_deadlocks(transactions, waits_for) -> tuple[set[int], set[int]]` (**16 pts** across cycle membership, victim selection, and invalid input tests)

**Rules:**
- `transactions`: iterable of `int` (excluding `bool`), deduplicated.
- `waits_for`: iterable of `(waiter, blocker)` pairs (`waiter -> blocker`), deduplicated.
- **Invalid input (`ValueError`):** non-`int` or `bool` IDs, non-2-tuple edges, undeclared endpoints not in `transactions`, and **self-loops `(u, u)`** (explicitly disallowed).
- **Cycle membership:** a transaction is deadlocked iff it belongs to a Strongly Connected Component (SCC) of size `>= 2`. Transactions that merely wait on (or are waited on by) a cyclic SCC are **not** deadlocked.
- **Deterministic victim rule:** select `max(C)` (highest integer ID) for each cyclic SCC `C`.
  - *Policy clarification:* `max(C)` is an **artificial deterministic policy** chosen so grading is unambiguous. It represents the youngest transaction only when transaction IDs strictly encode creation order.
  - *Single-pass note:* Selecting one victim per cyclic SCC does **not** guarantee breaking every cycle in a complex overlapping SCC (e.g., a figure-8 sharing a non-victim node) in a single pass; in a real DBMS, subsequent detection passes handle remaining cycles.

### Worked Example
`transactions = [1, 2, 10]`, `waits_for = [(1, 2), (2, 1), (10, 1)]`
- `1` and `2` form cyclic SCC `{1, 2}`. `10` waits on `1` but is not in any cycle.
- Result: `deadlocked = {1, 2}`, `victims = {2}`.

---

## H3 — Mini Recovery Engine (40 pts)

### Learning Objective & Lab Connection
In **D4**, PostgreSQL survived `SIGKILL` via WAL replay (`redo starts at ...`). Lecture 21 introduces the **STEAL + NO-FORCE** buffer pool policy with **Write-Ahead Logging (WAL)**, where crash recovery uses **Analysis**, **Repeat-History REDO**, and **Reverse-Order UNDO**.

**How this educational model differs from PostgreSQL 16 and full ARIES:**
1. **No explicit `ABORT` records, checkpoints, CLRs, or `PageLSN`s:** `H3` models a complete durable WAL prefix containing `BEGIN`, `WRITE(item, before, after)`, and `COMMIT` over single-value integer items with strict per-item write ownership (no dirty writes).
2. **Textbook UNDO vs. PostgreSQL MVCC:** `H3` explicitly overwrites uncommitted changes in reverse LSN order using `before`-images. Real PostgreSQL 16 stores multiple row versions (`xmin`/`xmax` + `pg_xact` commit status) and performs physical **REDO only** during crash recovery—uncommitted tuple versions become invisible to MVCC snapshots and are reclaimed later by `VACUUM` without an UNDO pass.

### Contract (`homework/hw3_recovery.py`)
- `analyze_wal(disk_state, wal) -> tuple[frozenset[TxId], frozenset[TxId]]` (**12 pts partial credit**)
- `recover(disk_state, wal) -> RecoveryResult` (**28 pts** across REDO/UNDO semantics, edge cases, immutability, restart-idempotence, and validation)

**Algorithm:**
1. **Analysis (`analyze_wal`):** Validate `disk_state`, strictly increasing integer LSNs, valid record kinds/payloads, valid transaction lifecycle (`BEGIN` -> `WRITE`* -> optional `COMMIT`), and strict per-item write ownership across active transactions. Partition started transactions into `(committed, uncommitted)`.
2. **Redo (Repeat History):** Starting from a copy of `disk_state` (never mutating caller inputs), apply `state[item] = after` for **all** `WRITE` records (committed and uncommitted) in **forward LSN order**.
3. **Undo:** Apply `state[item] = before` for all `WRITE` records of `uncommitted` transactions in **reverse LSN order**.
4. **Idempotence:** `recover` is pure and satisfies restart-idempotence: `recover(recover(disk_state, wal).state, wal) == recover(disk_state, wal)`.

### Worked Example
Initial state: `A=100, B=200`. `T1` writes `A: 100 -> 150` and commits; `T2` writes `B: 200 -> 250` and crashes without committing. Suppose NO-FORCE left `A=100` on disk and STEAL flushed `B=250` to disk (`disk_state = {"A": 100, "B": 250}`):
- Forward REDO sets `A=150`, `B=250`.
- Reverse UNDO (`T2` only) restores `B=200`.
- `RecoveryResult(state={"A": 150, "B": 200}, committed=frozenset({"T1"}), uncommitted=frozenset({"T2"}))`.

---

## Written Reflection (10 pts)

Answer the three concise conceptual questions in `answers/reflection.md`:
1. **Q1 (3 pts):** Why the D2 naive schedule is not conflict-serializable even though both transactions commit.
2. **Q2 (3 pts):** How precedence graphs (`H1`) and waits-for graphs (`H2`) differ.
3. **Q3 (4 pts):** Why reverse-order `UNDO` is necessary in `H3`, and how `H3`'s simplified recovery model differs from PostgreSQL 16 and full ARIES.
