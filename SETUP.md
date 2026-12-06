# Week 7 Lab — Setup, Verification, and Troubleshooting

Complete Steps 1–3 **before class**. Downloading the PostgreSQL image takes ~104 MB and a few seconds on home Wi-Fi.

---

## 1. Full Lab Setup (In-Class D1–D4 + Homework)

### Prerequisites
- **Python 3.11 or 3.12+** (with `venv` and `pip`)
- **Docker Desktop** (or Docker Engine + Compose v2)

### Start PostgreSQL 16 (Loopback Port `54329`)
The lab container binds strictly to `127.0.0.1:54329` (not `5432`) to avoid conflicts with any existing local PostgreSQL service, using disposable lab-only credentials (`labuser` / `labpass` / `txlab`):

```bash
docker compose up -d --wait
```

### Install Python Dependencies
```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Verify Environment
```bash
python setup/verify_setup.py
```

Expected output ends with:
```text
  OK  everything checks out.

      WEEK7-SETUP 428AED53-3000  (pg 16.6, psycopg 3.2.13, port 54329)
```

---

## 2. Homework-Only Setup (Local or Colab — Zero Docker)

Homework `H1`–`H3` requires only Python 3.11+ and `pytest`:

```bash
pip install -r requirements-homework.txt
python -m pytest tests/public -v
python autograder/grade.py
```

---

## 3. Native PostgreSQL 16 Fallback (No Docker for D1–D3)

If Docker cannot run on your machine, you may point `D1`–`D3` at a local native PostgreSQL 16 server that has a disposable database named `txlab`:

```bash
export LAB_PGHOST=127.0.0.1
export LAB_PGPORT=5432
export LAB_PGUSER=labuser
export LAB_PGPASSWORD=labpass
export LAB_PGDATABASE=txlab
python setup/verify_setup.py
```

*Safety guard:* `src/db.py` refuses resets unless the target database is a loopback `txlab` or `txlab_recovery` database. **D4** (`scripts/d4_recovery.py`) requires Docker (`compose.recovery.yaml`); if Docker is unavailable, use the captured trace fallback inside `lab/04_recovery.ipynb`.

---

## 4. Cleanup

```bash
# Remove primary lab container and volume
docker compose down -v

# Remove disposable D4 recovery container and volume (if any)
docker compose -f compose.recovery.yaml -p week7_recovery down -v
```

---

## 5. Troubleshooting

| Symptom | Cause / Fix |
|---|---|
| `failed to connect to the docker API` | Start Docker Desktop and wait until its status shows running, then re-run `docker compose up -d --wait`. |
| Port `54329` (or `54330`) already in use | Override with `LAB_PGPORT=54331 docker compose up -d --wait` and `export LAB_PGPORT=54331`. |
| `psycopg` import error | Activate `.venv` first (`source .venv/bin/activate`) or run `.venv/bin/python setup/verify_setup.py`. |
| Notebook imports fail (`ModuleNotFoundError: src`) | Launch `jupyter lab` from the `Advanced_DB_W7/` root directory (or verify the bootstrap cell in the notebook). |
| A concurrent cell hangs or leaves locks open | Wait up to 8s for `statement_timeout`, interrupt the kernel, and run `reset_accounts(cfg)` (which cleanly terminates stale `txlab` sessions). |
| Windows `python` opens Microsoft Store | Use `py -3 -m venv .venv` and `.venv\Scripts\python.exe`. |
| `postgres:16.6-alpine` fails on ARM64/Apple Silicon | Ensure Docker Desktop is up to date; `postgres:16.6-alpine` ships native `linux/arm64` and `linux/amd64` images. |
