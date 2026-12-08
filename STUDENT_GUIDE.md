# TransactionLab: Student Guide
**COMP5330 · Advanced Database Systems · Week 7 · Transactions, Locking, and Crash Recovery**

*Reading: Ramakrishnan & Gehrke, Chapters 16–18 · University of Edinburgh ADBS Week 7 (Lectures 19–21)*

This guide accompanies the classroom walkthrough slides ([`Lab Walkthrough - Transactions, Locking & Recovery.pptx`](Lab%20Walkthrough%20-%20Transactions,%20Locking%20&%20Recovery.pptx)), the Google Colab notebook ([`ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb`](ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb)), and the standalone Python homework (`H1`–`H3` + Reflection). Keep it open alongside the slides and notebook.

---

## 1. Laboratory Overview and Structure

| Part | Slides | Topic | Environment | In-Lab / Homework Work | Questions / Deliverable |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **Part 0 · Setup** | Slides 1–2 | Environment & `CHECK` constraint | Google Colab (CPU) | Run setup once, verify `WEEK7-SETUP` | — |
| **Part 1 · Transactions** | Slides 3–4 | Atomicity (`D1`), Lost Updates (`D2`) & Conflicts | Google Colab (CPU) | `TODO 1`–`TODO 3` | `Q1`–`Q4` |
| **Part 2 · Locking** | Slides 5–6 | `S`/`X` Locks, Blocking, Deadlocks & Ordering (`D3`) | Google Colab (CPU) | `TODO 4` | `Q5`–`Q6` |
| **Part 3 · Recovery** | Slides 7–8 | WAL Rules, Immediate Crash (`D4`) & `STEAL`/`FORCE` | Google Colab (CPU) | `TODO 5` | `Q7`–`Q8` |
| **Part 4 · Homework** | Slide 9 | `H1`–`H3` + Written Reflection | **Standalone Python + `pytest`** | Implement 3 modules + reflection | `homework/*.py`, `answers/reflection.md` |

> **Slides vs. Colab Notebook (At a Glance):**  
> Slides 3–8 introduce core concepts using textbook bank examples (`£100` transfer vs. `6%` interest) and simplified pseudocode (`conflicts()`, `can_grant()`, `resolve()`, `undo()`). In this lab, you observe those exact mechanisms live on **PostgreSQL 16** (`D1`–`D4`, `TODO 1`–`5`, `Q1`–`Q8`) and then implement the full algorithms in standalone Python (`H1`–`H3`). You do **not** need PostgreSQL or Docker for the assessed homework.

---

## 2. Getting Started with Google Colab

You only need a web browser and a Google account for the classroom walkthrough.

1. Open the **Open in Colab** badge in [`README.md`](README.md) for [`ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb`](ADB_Lab_Transactions_Locking_Recovery_Walkthrough.ipynb).
2. Confirm **Runtime → Change runtime type** is set to **CPU** (no GPU or Google Drive mounting is required).
3. Select **File → Save a copy in Drive** before making any edits so your work is saved.
4. Follow the **Predict → Implement → Run → Observe → Explain** loop (Slide 2 & Slide 9):
   - **Predict** what will happen *before* running each code cell (a reasoned prediction you later explain is worth far more than guessing after seeing the output).
   - **Implement** the `TODO` placeholder where instructed (`TODO 1`–`TODO 5`).
   - **Run** cells top to bottom with **Shift+Enter**, one at a time.
   - **Observe & Explain** the balances, timelines, or PostgreSQL logs in your **Your response** cell (`Q1`–`Q8`).

### Optional Local Fallback (Docker + PostgreSQL 16)

If you prefer running `D1`–`D4` locally instead of Google Colab, follow [`SETUP.md`](SETUP.md):

```bash
docker compose up -d --wait
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python setup/verify_setup.py
jupyter lab lab/00_setup.ipynb
```

---

## 3. Running the Setup Section (Part 0 — Run Once)

Run the collapsed **Part 0: One-Time Environment & PostgreSQL 16 Setup (Run Once)** code cell **once** before running Parts 1–3:

- On a fresh Colab VM, Part 0 installs `psycopg[binary]`, installs PostgreSQL 16 inside the temporary runtime (~30–45 seconds), initializes `/tmp/week7_pg/lab_data` on port `54329`, and seeds accounts `A=1000`, `B=1000`, `C=1000` (`total = 3000`).
- Verify the output line `WEEK7-SETUP 428AED53-3000` and confirm PostgreSQL `16.x` is reported.
- Next, run the Part 0 warm-up cell (`UPDATE accounts SET balance = -50 WHERE account_id = 'A'`) and verify that the table `CHECK (balance >= 0)` constraint rejects the negative balance (`SQLSTATE 23514`).
- **If the Colab runtime disconnects or restarts:** return to Part 0 and run the setup cell once again. Do not run Part 0 repeatedly between normal cells.

---

## 4. Classroom Walkthrough Modules, Slides & Five TODOs

### Part 1 · Transactions and Serializability (`Slides 3–4` ↔ `D1`, `D2` & `H1`)

**Slide Connection (`Slides 3–4`):**  
Slide 3 shows how two valid programs interleaved (`T1` transfer and `T2` interest) lose money (`£2114` instead of `£2120`), using lecture operation notation such as `R1(A)` and `W2(B)`. Slide 4 defines a **conflict** (two operations from **different transactions**, on the **same object**, with **at least one write**) and states the core theorem: a schedule is **conflict serializable** if and only if its conflict precedence graph is **acyclic**.

- **D1 — Atomicity (`Run 1a`, `1b`, `1c`):**
  - Run `1a` executes with `autocommit=True` and simulates a crash between debiting `A` and crediting `B`, violating the `SUM(balance) = 3000` invariant even though `balance >= 0` holds per row.
  - **`TODO 1` (`d1_transfer_with_rollback`):** Handle the simulated crash inside an explicit transaction (`autocommit=False`) so the partial debit does not take effect.
  - **`TODO 2` (`d1_transfer_and_commit`):** Finalize both updates in an explicit transaction so a second connection can observe the committed transfer.
  - **Questions:** Answer **`Q1`** (Run `1a` autocommit vs. `CHECK`) and **`Q2`** (`1b` vs. `1c` visibility and durability).

- **D2 — Isolation & Lost Updates (`D2a` & `Repair 1`):**
  - `D2a` reproduces Slide 3's interleaving anomaly in PostgreSQL 16 under `READ COMMITTED` (`T1`: `A -> B` `100`, `T2`: `A -> C` `200`, schedule `R1(A), R2(A), W1(A), W2(A)`), producing `total = 3100` and the precedence cycle `T1 <-> T2`.
  - **`TODO 3` (`d2_t2_relative_update`):** Update `A` and `C` for `T2` directly inside SQL using relative balance arithmetic rather than computing balances beforehand in Python.
  - **Homework Link (`H1`):** Instead of the simplified `conflicts()` snippet on Slide 4, you implement the full conflict precedence graph builder and serializability checker in `homework/hw1_serializability.py`.
  - **Questions:** Answer **`Q3`** (`D2a` conflicting operations and precedence graph cycle) and **`Q4`** (why relative SQL updates fix the single-row lost update under `READ COMMITTED`, and why they cannot enforce cross-row invariants read earlier in Python).

### Part 2 · Locking and Deadlocks (`Slides 5–6` ↔ `D3` & `H2`)

**Slide Connection (`Slides 5–6`):**  
Slide 5 presents the `S`/`X` lock compatibility matrix (`S + S` compatible; any `X` conflicts), compares `none`, `2PL`, and `Strict 2PL`, and illustrates **cascading aborts** when `T2` reads uncommitted data from `T1`. Slide 6 models a waits-for graph (`Ti -> Tj` when `Ti` waits for `Tj`'s lock) and compares deadlock detection against **Wait-Die** (*old waits for young*) and **Wound-Wait** (*young waits for old*).

> **PostgreSQL 16 vs. Textbook 2PL (Important):**  
> Unlike textbook `2PL`, PostgreSQL's plain `SELECT` uses **MVCC snapshots** rather than acquiring `S`-locks, so dirty reads and cascading aborts never occur. However, `UPDATE` and `SELECT ... FOR UPDATE` acquire exclusive row locks and hold them until `COMMIT`/`ROLLBACK` (mirroring Strict 2PL write locking), and PostgreSQL resolves cycles via **deadlock detection** (`SQLSTATE 40P01`) rather than Wait-Die or Wound-Wait.

- **D3 Stages 1 & 2 — Blocking vs. Deadlock:**
  - Stage 1 shows unidirectional blocking (`T2 -> T1` on row `A`) via `pg_stat_activity` / `pg_locks`.
  - Stage 2 completes a circular wait (`T1 <-> T2` when `T1` requests `B` while `T2` holds `B` and waits for `A`), triggering PostgreSQL's deadlock detector (`SQLSTATE 40P01`) and server log `DETAIL:`.
- **D3 Stage 3 — Deadlock Prevention:**
  - **`TODO 4` (`d3_lock_accounts_sorted`):** Acquire row locks (`FOR UPDATE`) on `src` and `dst` in a consistent canonical ascending `account_id` order before updating.
  - **Homework Link (`H2`):** Instead of Slide 5–6's `can_grant()` and `resolve()` helpers, you implement waits-for graph SCC detection (`find_cyclic_sccs`) and deterministic victim selection (`detect_deadlocks`) in `homework/hw2_deadlock.py`.
  - **Questions:** Answer **`Q5`** (blocking vs. deadlock and victim selection) and **`Q6`** (why canonical ordering prevents cycles and what assumption it requires).

### Part 3 · WAL and Crash Recovery (`Slides 7–8` ↔ `D4` & `H3`)

**Slide Connection (`Slides 7–8`):**  
Slide 7 contrasts durable storage (**disk pages** and **stable log**) against volatile memory (**buffer pool** and **unflushed log tail**) and states the two WAL rules: **(1) Log before data** and **(2) Log before commit**, using `<Txn, Obj, old, new>` notation. Slide 8 outlines three recovery phases—**Analysis** (winners vs. losers), forward **Redo**, and backward **Undo**—alongside the 2×2 `STEAL / NO-STEAL` × `FORCE / NO-FORCE` matrix.

- **D4 — Immediate Shutdown & WAL Recovery:**
  - PostgreSQL enforces both WAL rules (`fsync=on`, `synchronous_commit=on`) and undergoes an unclean crash (`pg_ctl stop -m immediate`, simulating `SIGKILL`).
  - **`TODO 5` (`d4_commit_policy`):** Finalize `T1` cleanly before the crash, then execute `T2` without committing (`commit=False`).
  - **PostgreSQL 16 vs. Homework `H3`:** On restart, PostgreSQL replays the WAL forward (`redo starts at ...`) to recover committed `T1`, while uncommitted `T2` is hidden automatically by MVCC (`xmin`/`pg_xact`) without a crash-time `UNDO` pass. In **`H3` (`homework/hw3_recovery.py`)**, you implement Slide 8's textbook `STEAL + NO-FORCE` engine: **Analysis**, **forward Repeat-History `REDO`**, and **reverse-LSN `UNDO`** using `before`-images.
  - **Questions:** Answer **`Q7`** (which transaction survived restart vs. which disappeared) and **`Q8`** (how WAL `redo` restores committed writes and why uncommitted changes do not appear).

### Tips for Completing `Q1`–`Q8`

1. Cite exact numbers observed from cell outputs (e.g., `(A, B, C)`, `total`, `SQLSTATE` codes, or WAL log lines).
2. Name the underlying DBMS mechanism (`autocommit`, MVCC visibility, `R-W`/`W-W` conflicts, `EvalPlanQual`, `waiter -> blocker` cycle, WAL `redo`).
3. Keep each answer concise (2–4 clear sentences).

---

## 5. Assessed Homework (`H1`–`H3` & Reflection — 100 Points)

The assessed homework is completed in **standalone Python** inside your cloned repository (no PostgreSQL or Docker required). Read [`homework/README.md`](homework/README.md) for formal specifications and edge-case rules.

```bash
git clone https://github.com/geebabe/ABD_Week7.git
cd ABD_Week7
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-homework.txt
```

| Component | Target File | Points | Core Requirements |
| :--- | :--- | ---: | :--- |
| **H1** | `homework/hw1_serializability.py` | **25** (`8 + 17`) | `build_precedence_graph` and `check_conflict_serializability`. Add `Ti -> Tj` for `R-W`, `W-R`, `W-W` conflicts across distinct transactions (`R-R` does not conflict; no self-loops). Return `(True, serial_order)` or `(False, None)`. Raise `ValueError` on invalid input. |
| **H2** | `homework/hw2_deadlock.py` | **25** (`9 + 16`) | `find_cyclic_sccs` and `detect_deadlocks`. Model `waiter -> blocker` edges; deadlocked iff in an SCC of size `>= 2`; victim is `max(C)` per cyclic SCC. Reject self-loops `(u, u)`, undeclared IDs, `bool`, or non-`int` IDs with `ValueError`. |
| **H3** | `homework/hw3_recovery.py` | **40** (`12 + 28`) | `analyze_wal` and `recover` (STEAL + NO-FORCE). Validate `disk_state`, strictly increasing integer LSNs, `BEGIN -> WRITE* -> COMMIT` lifecycle, and strict per-item write ownership. Apply forward Repeat-History `REDO` (`after`) then reverse-LSN `UNDO` (`before`) for `uncommitted` transactions only. Keep inputs unmutated and `recover` restart-idempotent. |
| **Reflection** | `answers/reflection.md` | **10** (`3 + 3 + 4`) | Write 3–5 concise sentences for Reflection Q1, Q2, and Q3 connecting `D2`–`D4` to `H1`–`H3` and PostgreSQL internals. |

---

## 6. Running Public Tests & Understanding the Grading Rubric

Run these commands from the repository root after editing `homework/*.py` and `answers/reflection.md`:

```bash
python -m pytest tests/smoke -v    # Verifies module exports and notebook structure
python -m pytest tests/public -v   # Runs all 17 public tests (5 H1 + 6 H2 + 6 H3)
python autograder/grade.py         # Runs bounded 5.0s subprocess checks + reflection check
```

### Grading Rubric Summary ([`rubric.md`](rubric.md))

- **Public tests vs. final grade:** The 17 public tests verify baseline behavior only. Final autograding runs both public tests and a private hidden test suite checking edge cases, invariants, and invalid-input exceptions.
- **Execution timeout:** Each homework module runs in a bounded subprocess with a **`5.0s` per-module timeout**. Keep solutions deterministic and efficient.
- **Reflection (10 pts, manually marked):**
  - **9–10 (Full Marks):** Names exact DBMS mechanisms (`R-W`/`W-W` conflicts, `EvalPlanQual`, `waiter -> blocker` vs. precedence graph, MVCC `xmin`/`pg_xact` vs. reverse UNDO) and explains *why* they produce the observed behavior.
  - **7–8 (Good):** Correct conclusions, omits one mechanism detail.
  - **5–6 (Satisfactory):** Accurate observations without linking to graph edges or recovery internals.
  - **< 5 (Weak):** Missing answers or incorrect mechanism claims.

---

## 7. Submission Instructions & Academic Integrity

Submit the following four files from your repository according to your course portal instructions:

1. `homework/hw1_serializability.py`
2. `homework/hw2_deadlock.py`
3. `homework/hw3_recovery.py`
4. `answers/reflection.md`

If your instructor also requests your classroom walkthrough notebook, export it from Google Colab using **File → Download → Download `.ipynb`**.

**Before-you-leave & pre-submission checklist (Slide 9):**
- [ ] Worked in your own Colab copy (**File → Save a copy in Drive**) with `TODO 1`–`5` and `Q1`–`Q8` saved.
- [ ] `python -m pytest tests/smoke -v` passes.
- [ ] `python -m pytest tests/public -v` passes (`17/17`).
- [ ] `python autograder/grade.py` passes all public checks and reports all three reflection questions complete.
- [ ] No `NotImplementedError` placeholders remain in `homework/hw1_serializability.py`, `homework/hw2_deadlock.py`, or `homework/hw3_recovery.py`.

**Academic integrity:** You may discuss concepts from the slides and lab experiments with classmates, but all submitted code (`homework/*.py`) and written answers (`answers/reflection.md`, `Q1`–`Q8`) must be your own work.

---

## 8. Common Errors and Troubleshooting

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `RuntimeError: Environment not initialized` in Colab | Colab runtime restarted or Part 0 was skipped | Re-run the **Part 0** setup cell once, then re-run your current cell. |
| `NotImplementedError: TODO ...` in Walkthrough | A classroom `TODO` placeholder was not replaced yet | Implement the `TODO` in the cell before pressing **Shift+Enter**. |
| Concurrent cell hangs in `D2` or `D3` | Interrupted barrier or stale lock | Wait up to `8s` for `statement_timeout`, interrupt execution, and call `reset_accounts(cfg)`. |
| `pytest` fails with `ModuleNotFoundError: homework` | Running `pytest` from outside the repo root | `cd` into `ABD_Week7` and run `python -m pytest tests/public -v`. |
| `autograder/grade.py` reports `TIMEOUT` | Infinite loop or slow algorithm (`> 5.0s`) | Check `while` loops, cycle handling in `H1`/`H2`, and LSN traversal in `H3`. |
| `ValueError` tests fail in `H1` or `H2` | Python `isinstance(True, int)` is `True` | Explicitly reject `bool` (`isinstance(x, bool)`) before accepting `int`. |
| Local `verify_setup.py` fails to connect | Local Docker PostgreSQL is not running | Run `docker compose up -d --wait` (only needed for optional local `D1`–`D4` labs, not homework). |
