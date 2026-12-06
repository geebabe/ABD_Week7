# COMP5330 · Week 7 Lab Handout
### *TransactionLab: When Databases Go Wrong*

**Duration:** 60 minutes in class · 90–120 minutes homework
**Scenario:** Three bank accounts `A`, `B`, `C` begin at `1,000` units each (`total = 3,000`).
**Invariants:** Every individual account must satisfy `balance >= 0` (`CHECK` constraint in PostgreSQL), and valid transfers must conserve `SUM(balance) = 3,000` (application invariant).

Every activity follows **Predict → Execute → Observe → Explain → Challenge**. Write or commit to your prediction *before* running each code cell.

---

## Session Timeline (60 Minutes)

| Time | Activity | Notebook / Script | Format |
|---|---|---|---|
| 0–5 | Setup check & invariants | `lab/00_setup.ipynb` / `setup/verify_setup.py` | Self-check |
| 5–14 | **D1:** All or Nothing (Atomicity) | `lab/01_atomicity.ipynb` / `scripts/run_d1.py` | Student run + prediction |
| 14–27 | **D2:** Silent Corruption (Lost Update) | `lab/02_isolation.ipynb` / `scripts/run_d2.py` | Student run + challenge |
| 27–40 | **D3:** Blocking & Deadlock | `lab/03_locking.ipynb` / `scripts/run_d3.py` | Student run + live `pg_locks` |
| 40–55 | **D4:** Surviving a Crash (WAL) | `lab/04_recovery.ipynb` / `scripts/d4_recovery.py` | Instructor live demo + prediction |
| 55–60 | Debrief & Homework Briefing | `homework/README.md` | Discussion |

---

## 0 · Setup Check (5 min) — `lab/00_setup.ipynb`

1. Verify `python setup/verify_setup.py` prints `WEEK7-SETUP ...`.
2. In `lab/00_setup.ipynb`, confirm `(A=1000, B=1000, C=1000) | total=3000` and observe PostgreSQL rejecting a negative balance with `SQLSTATE 23514` (`CheckViolation`).
3. **Checkpoint:** Why can PostgreSQL's `CHECK (balance >= 0)` constraint *not* detect a transfer that debits `A` without crediting `B`?

---

## 1 · D1: Atomicity — All or Nothing (9 min) — `lab/01_atomicity.ipynb`

Transfer `100` from `A` to `B` under three execution modes (resetting to `(1000, 1000, 1000)` before each run):
1. **Run 1a (`autocommit=True`):** Debit `A`, then raise a simulated crash before crediting `B`.
2. **Run 1b (`autocommit=False` + `ROLLBACK`):** Same debit and crash inside an explicit transaction, catching the error with `conn.rollback()`.
3. **Run 1c (`autocommit=False` + `COMMIT`):** Debit `A`, credit `B`, and `conn.commit()`.

- **Explain:** Why can two individually valid SQL statements still produce an invalid business state?
- **Challenge cell:** Reverse the debit/credit order for a `1500` transfer and compare `autocommit=True` vs. `autocommit=False` when `CHECK (balance >= 0)` rejects the debit.

---

## 2 · D2: Isolation — Silent Corruption (13 min) — `lab/02_isolation.ipynb`

Run two concurrent connections (`T1`: `A -> B` `100`; `T2`: `A -> C` `200`) at default `READ COMMITTED`. Both transactions finish their initial `SELECT balance FROM accounts WHERE account_id = 'A'` (`1000`) before the barrier opens:
1. **Observe the lost update:** `T1` writes `900`, credits `B`, and commits; `T2` overwrites `A` with `800`, credits `C`, and commits -> `(800, 1100, 1200)`, **`total = 3100`**.
2. **Inspect the precedence graph:** `R1(A) < W2(A)` (`T1 -> T2`) and `R2(A) < W1(A)` (`T2 -> T1`) form a cycle (`T1 <-> T2`).
3. **Student Challenge:** Fix `challenge_transfer()` so concurrent execution preserves `total = 3000`.
4. **Core Repair (Relative SQL):** Run `UPDATE accounts SET balance = balance - amt ...` and connect it to PostgreSQL's `EvalPlanQual` (EPQ) lock-wait re-evaluation.
   - *Reflection link:* Why does this work for single-row updates yet still fail multi-row checks done in Python?
5. **Optional Exploration:** Run the `SELECT ... FOR UPDATE` and `SERIALIZABLE` (`SQLSTATE 40001` retry) cells if ahead (or after class).

---

## 3 · D3: Locking & Deadlock (13 min) — `lab/03_locking.ipynb`

Unlike textbook Strict 2PL, PostgreSQL plain `SELECT` does **not** lock rows; `UPDATE` and `SELECT ... FOR UPDATE` acquire row-level locks.
1. **Stage 1 (Blocking != Deadlock):** `T1` updates `A`, `T2` updates `B`, then `T2` tries to update `A` and blocks. Inspect `pg_stat_activity`, `pg_blocking_pids`, and `pg_locks` (`granted=False`). Notice the waits-for graph `T2 -> T1` is **acyclic**.
2. **Stage 2 (Circular Wait):** `T1` now tries to update `B`. Within ~1s (`deadlock_timeout`), PostgreSQL detects `T1 <-> T2`, aborts one victim (`SQLSTATE 40P01`), and lets the survivor commit (`total = 3000`). Inspect the server log `DETAIL:` lines.
3. **Stage 3 (Ordered Prevention):** Both `T1` and `T2` lock `A` before `B` (`ORDER BY account_id FOR UPDATE`). Observe zero deadlocks and `total = 3000`.

---

## 4 · D4: Durability & Crash Recovery (15 min) — `lab/04_recovery.ipynb`

*(Instructor live demonstration in class; reproducible at home via `python scripts/d4_recovery.py --interactive`.)*

1. Isolated PostgreSQL 16 instance (`compose.recovery.yaml`, project `week7_recovery`, port `54330`) runs with `fsync=on`, `synchronous_commit=on`, `full_page_writes=on`.
2. `T1` transfers `100` from `A` to `B` and **commits**. `T2` transfers `250` from `C` to `A` and **does not commit**.
3. **Predict** `(A, B, C)` and `total` before the instructor runs `kill -s SIGKILL db-recovery`.
4. **Restart & Inspect:** Verify `(900, 1100, 1000) | total=3000` and read the WAL redo log lines (`automatic recovery in progress`, `redo starts at ...`).
5. **Classroom fallback:** If Docker is unavailable, inspect the verified trace embedded in `lab/04_recovery.ipynb`.

---

## 5 · After Class — Homework (`homework/README.md`)

Complete all work in pure Python (`pytest` only, no Docker needed):
- **H1 (`homework/hw1_serializability.py` — 25 pts):** Conflict precedence graph & topological order.
- **H2 (`homework/hw2_deadlock.py` — 25 pts):** Cyclic SCC deadlock detector & deterministic victim policy.
- **H3 (`homework/hw3_recovery.py` — 40 pts):** Simplified STEAL/NO-FORCE Repeat-History REDO + Reverse UNDO engine.
- **Written Reflection (`answers/reflection.md` — 10 pts):** Three short conceptual questions connecting `D2`–`D4` and `H1`–`H3`.

Run `python autograder/grade.py` for public feedback before submitting.
