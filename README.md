# COMP5330 — Advanced Database Systems, Week 7
## TransactionLab: Transactions, Locking, and Crash Recovery

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/geebabe/ABD_Week7/blob/main/ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb)

**Format:** 40–60 minute classroom walkthrough + 90–120 minute standalone Python homework  
**Topics:** Atomicity, Isolation & Lost Updates, Locking & Deadlocks, WAL Crash Recovery  
**Guides:** [Student Guide (Markdown)](STUDENT_GUIDE.md) | [Student Guide (PDF)](STUDENT_GUIDE.pdf) | [Homework Specs](homework/README.md) | [Grading Rubric](rubric.md)

---

## Learning Objectives

By the end of this laboratory, you will be able to:

1. Explain how explicit transaction boundaries (`BEGIN`, `COMMIT`, `ROLLBACK`) enforce multi-statement atomicity.
2. Reproduce a lost update under `READ COMMITTED`, repair it with relative SQL updates, and analyze schedules using conflict precedence graphs.
3. Distinguish lock blocking (`pg_locks` / `pg_stat_activity`) from deadlocks (`SQLSTATE 40P01`) and prevent cycles via canonical lock ordering.
4. Observe PostgreSQL 16 Write-Ahead Logging (WAL) crash recovery after `pg_ctl stop -m immediate` and compare it with STEAL/NO-FORCE REDO + UNDO recovery.

---

## Three Workflows

| Workflow | Purpose | Environment | Entry Point |
| :--- | :--- | :--- | :--- |
| **1. Classroom Walkthrough** | Live SQL experiments (`D1`–`D4`), five `TODO`s, `Q1`–`Q8` | Google Colab (CPU runtime) | [`ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb`](ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb) |
| **2. Assessed Homework** | `H1`–`H3` algorithms (90 pts) + Reflection (10 pts) | **Standalone Python 3.11+ & `pytest` (no PostgreSQL or Docker needed)** | [`homework/README.md`](homework/README.md) |
| **3. Optional Local Lab** | Fallback local PostgreSQL 16 experiments (`D1`–`D4`) | Docker + Python `.venv` | [`SETUP.md`](SETUP.md) & [`lab/`](lab/) |

> **Important:** The assessed homework (`H1`–`H3` and `answers/reflection.md`) runs in **standalone Python** and does **not** require PostgreSQL or Docker.

---

## Quick Start

### 1. Classroom Walkthrough (Google Colab)

1. Click the **Open In Colab** badge above to open [`ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb`](ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb).
2. Confirm **Runtime → Change runtime type** is set to **CPU** (no GPU or Google Drive mount required).
3. Choose **File → Save a copy in Drive** before editing.
4. Run the **Part 0** setup cell **once** to install PostgreSQL 16 in the temporary runtime and verify `WEEK7-SETUP`.
5. Complete the five live-coding `TODO`s (`TODO 1`–`TODO 5`) and record your answers in the `Q1`–`Q8` response cells.

### 2. Homework (Standalone Python + `pytest` — No PostgreSQL/Docker)

Clone the repository and install only the lightweight homework dependency (`pytest`):

```bash
git clone https://github.com/geebabe/ABD_Week7.git
cd ABD_Week7
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-homework.txt
```

Implement the three starter modules and written reflection:

- `homework/hw1_serializability.py` — **H1: Conflict Serializability Checker** (25 pts)
- `homework/hw2_deadlock.py` — **H2: Deadlock Detection & Victim Policy** (25 pts)
- `homework/hw3_recovery.py` — **H3: Mini Recovery Engine** (40 pts)
- `answers/reflection.md` — **Written Conceptual Reflection Q1–Q3** (10 pts)

Run the public test suite and self-check runner:

```bash
python -m pytest tests/public -v
python autograder/grade.py
```

- `tests/public/` contains **17 public tests** (`5` for H1, `6` for H2, `6` for H3) verifying baseline behavior.
- Final grading runs additional private hidden tests (bounded at `5.0s` per module) plus manual marking of `answers/reflection.md`. See [`rubric.md`](rubric.md).

### 3. Optional Local Laboratory (Docker + PostgreSQL 16 Fallback)

If you cannot use Google Colab and want to run the `D1`–`D4` PostgreSQL experiments locally (see [`SETUP.md`](SETUP.md) for troubleshooting):

```bash
docker compose up -d --wait
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python setup/verify_setup.py
jupyter lab lab/00_setup.ipynb
```

Stop and clean up Docker containers when finished:

```bash
docker compose down -v
docker compose -f compose.recovery.yaml -p week7_recovery down -v
```

---

## Submission Requirements

Submit your completed homework files as instructed by your course portal:

- `homework/hw1_serializability.py`
- `homework/hw2_deadlock.py`
- `homework/hw3_recovery.py`
- `answers/reflection.md`

If your instructor also asks for your classroom walkthrough responses, download your Colab copy via **File → Download → Download `.ipynb`**.

Before submitting, verify:
- `python -m pytest tests/smoke -v` passes.
- `python -m pytest tests/public -v` passes all 17 public tests (`5/5`, `6/6`, `6/6`).
- `python autograder/grade.py` shows `17/17` public tests passing and no missing reflection sections.

---

## Repository Structure

```text
ABD_Week7/
├── ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb   # Google Colab classroom walkthrough
├── README.md                                                 # Course overview & quick start
├── STUDENT_GUIDE.md / STUDENT_GUIDE.pdf                      # Detailed student guide
├── SETUP.md                                                  # Local Docker fallback setup
├── rubric.md                                                 # 100-point grading rubric
├── answers/reflection.md                                     # Written reflection (10 pts)
├── autograder/grade.py                                       # Public self-check runner
├── homework/
│   ├── README.md                                             # Formal H1-H3 contracts
│   ├── hw1_serializability.py                                # H1 starter (25 pts)
│   ├── hw2_deadlock.py                                       # H2 starter (25 pts)
│   └── hw3_recovery.py                                       # H3 starter (40 pts)
├── lab/                                                      # Local fallback notebooks (00-04)
├── scripts/                                                  # D1-D4 CLI scripts for local lab
├── setup/verify_setup.py                                     # Local Postgres verification
├── sql/                                                      # Schema & seed SQL
├── src/                                                      # Shared DB, graph & invariant helpers
├── tests/
│   ├── public/                                               # 17 public pytest cases (H1-H3)
│   ├── smoke/                                                # Starter & notebook structure checks
│   └── integration/                                          # Local Postgres D1-D4 checks
├── compose.yaml / compose.recovery.yaml                      # Local PostgreSQL 16 containers
└── requirements-homework.txt / requirements.txt              # Python dependencies
```

---

## References

- University of Edinburgh, *Advanced Database Systems* (Week 7: Transactions, Locking, Recovery) — <https://opencourse.inf.ed.ac.uk/adbs/week-7>
- Ramakrishnan & Gehrke, *Database Management Systems*, Chapters 16–18
- PostgreSQL 16 Documentation: [MVCC](https://www.postgresql.org/docs/16/mvcc.html), [Explicit Locking](https://www.postgresql.org/docs/16/explicit-locking.html), [WAL](https://www.postgresql.org/docs/16/wal.html), [`pg_ctl`](https://www.postgresql.org/docs/16/app-pg-ctl.html)
