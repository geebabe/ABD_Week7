# COMP5330 — Advanced Database Systems, Week 7
## TransactionLab: When Databases Go Wrong

**Format:** 60-minute practical session + 90–120 minutes homework
**Subjects:** Atomicity, Isolation & Lost Updates, Locking & Deadlocks, WAL Crash Recovery
**SQL Engine:** PostgreSQL 16 (Docker Compose) + Python 3.11+ (`psycopg`, `pytest`, `jupyterlab`)

---

## Quick Start (2 Minutes)

### 1. Pre-Class Setup (In-Class Practical)
Run these commands before class (see [SETUP.md](SETUP.md) for troubleshooting and native Postgres options):

```bash
docker compose up -d --wait
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python setup/verify_setup.py
```

`verify_setup.py` must print `WEEK7-SETUP ...` and exit `0`.

### 2. Start the Interactive Notebooks (or CLI Runners)
Open [handout/handout.md](handout/handout.md) as your session guide, then launch JupyterLab:

```bash
jupyter lab lab/
```

*(Prefer plain terminal scripts? Use `python scripts/run_d1.py`, `run_d2.py`, `run_d3.py`, and `d4_recovery.py`.)*

### 3. Homework Only (No Docker or PostgreSQL Required)
Homework `H1`–`H3` runs in pure Python with `pytest`:

```bash
pip install -r requirements-homework.txt
python -m pytest tests/public -v
python autograder/grade.py
```

---

## Learning Objectives & Curriculum Alignment

By the end of Week 7, you should be able to:
1. Explain **atomicity** and transaction boundaries using an observed invariant violation (`D1`).
2. Reproduce a **lost update** and distinguish database isolation guarantees from application correctness (`D2`).
3. Analyze conflicting operations and build a **conflict precedence graph** to test conflict serializability (`D2`, `H1`).
4. Observe row blocking (`pg_locks`, `pg_blocking_pids`) and **deadlocks** (`40P01`), interpret a **waits-for graph**, and apply lock ordering (`D3`, `H2`).
5. Explain **WAL durability** via observed crash recovery and distinguish real PostgreSQL recovery from textbook UNDO/REDO models (`D4`, `H3`).

| Component | Topic | Edinburgh ADBS Lecture | Required / Optional |
|---|---|---|---|
| **D1** (`lab/01_atomicity.ipynb`) | Atomicity & `ROLLBACK` | Lecture 19: Transactions | Required in class |
| **D2** (`lab/02_isolation.ipynb`) | `READ COMMITTED` lost update & relative SQL repair | Lecture 19: Concurrency & Serializability | Required in class (`FOR UPDATE` & `SERIALIZABLE` optional) |
| **D3** (`lab/03_locking.ipynb`) | Blocking, deadlock `40P01`, ordered prevention | Lecture 20: Locking | Required in class |
| **D4** (`lab/04_recovery.ipynb`) | `SIGKILL` crash & WAL redo logs | Lecture 21: Recovery | Instructor live demo in class; reproducible at home |
| **H1** (`homework/hw1_serializability.py`) | Conflict serializability checker | Lecture 19 | Required homework (**25 pts**) |
| **H2** (`homework/hw2_deadlock.py`) | Deadlock detection & victim policy | Lecture 20 | Required homework (**25 pts**) |
| **H3** (`homework/hw3_recovery.py`) | Simplified STEAL/NO-FORCE WAL recovery | Lecture 21 | Required homework (**40 pts**) |
| **Reflection** (`answers/reflection.md`) | Three short conceptual answers | Lectures 19–21 | Required homework (**10 pts**) |

*Note on extensions:* PostgreSQL 16 uses MVCC (`EvalPlanQual` and SSI for `SERIALIZABLE`) and REDO-only crash recovery rather than strict textbook 2PL and UNDO/REDO. Each notebook and [homework/README.md](homework/README.md) highlights these differences explicitly.

---

## Repository Map

- [SETUP.md](SETUP.md) — installation, verification fingerprint, native PostgreSQL fallback, and cleanup.
- [handout/handout.md](handout/handout.md) — 60-minute in-class guide.
- [lab/](lab/) — five interactive notebooks (`00_setup.ipynb` – `04_recovery.ipynb`).
- [scripts/](scripts/) — standalone CLI runners (`run_d1.py` – `run_d3.py`, `d4_recovery.py`).
- [homework/README.md](homework/README.md) — formal problem statements, contracts, and worked examples for `H1`–`H3`.
- [answers/reflection.md](answers/reflection.md) — written reflection template (`10 pts`).
- [autograder/grade.py](autograder/grade.py) — public self-check runner (`tests/public/` only).
- [rubric.md](rubric.md) — full 100-point grading contract.

---

## Public Self-Check vs. Submission

Run the public check before submitting:

```bash
python autograder/grade.py
```

- `autograder/grade.py` evaluates **only public tests** (`tests/public/`) in bounded `5.0s` subprocesses. Final grading runs additional private hidden tests plus manual marking of `answers/reflection.md`.
- **Submit:** `homework/hw1_serializability.py`, `homework/hw2_deadlock.py`, `homework/hw3_recovery.py`, and `answers/reflection.md`.

---

## Cleanup

Stop and remove the lab database container and volume when finished:

```bash
docker compose down -v
docker compose -f compose.recovery.yaml -p week7_recovery down -v
```

---

## References & Acknowledgements
- University of Edinburgh, *Advanced Database Systems* (Week 7): Lecture 19 (Transactions), Lecture 20 (Locking), Lecture 21 (Recovery) — <https://opencourse.inf.ed.ac.uk/adbs/week-7>.
- PostgreSQL 16 Documentation: [MVCC](https://www.postgresql.org/docs/16/mvcc.html), [Explicit Locking](https://www.postgresql.org/docs/16/explicit-locking.html), [WAL](https://www.postgresql.org/docs/16/wal.html), [`pg_ctl`](https://www.postgresql.org/docs/16/app-pg-ctl.html).
- Lab pedagogy ("SQL as instrument", `Predict -> Execute -> Observe -> Explain`, and property-based grading) adapted from COMP5330 Week 1 Lab conventions.
