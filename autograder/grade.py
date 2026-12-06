#!/usr/bin/env python3
"""
COMP5330 Week 7 -- Student Public Self-Check Runner.

Runs ONLY the public test suite (`tests/public/`) in bounded subprocesses.
It does NOT run private hidden tests and does NOT grade `answers/reflection.md`
(10 points, manually marked).

Note: Subprocess timeouts bound execution time for stuck loops, but this runner
is NOT a security sandbox against untrusted code.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent

PUBLIC_MODULES = [
    ("H1", "Conflict Serializability Checker", "homework/hw1_serializability.py", "tests/public/test_hw1_public.py", 25),
    ("H2", "Deadlock Detection", "homework/hw2_deadlock.py", "tests/public/test_hw2_public.py", 25),
    ("H3", "Mini Recovery Engine", "homework/hw3_recovery.py", "tests/public/test_hw3_public.py", 40),
]


def _run_module_tests(test_relpath: str, timeout_s: float) -> dict[str, object]:
    """Run one pytest file in a bounded subprocess and inspect structured per-test outcomes."""
    runner_code = """
import json, sys, pytest

class Collector:
    def __init__(self):
        self.items = []
    def pytest_runtest_logreport(self, report):
        if report.when == "call" or (report.when == "setup" and report.failed):
            status = "passed" if report.passed else "failed"
            longrepr = str(report.longrepr) if report.failed else ""
            if report.failed and "NotImplementedError" in longrepr:
                status = "todo"
            self.items.append({
                "nodeid": report.nodeid.split("::")[-1],
                "status": status,
                "message": longrepr.splitlines()[-1] if longrepr else "",
            })

col = Collector()
rc = pytest.main(["-q", "--tb=short", sys.argv[1]], plugins=[col])
print("__JSON_RESULT__" + json.dumps({"rc": rc, "items": col.items}))
"""
    try:
        proc = subprocess.run(
            [sys.executable, "-c", runner_code, str(ROOT / test_relpath)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "passed": 0, "total": 0, "items": [], "error": f"Timed out after {timeout_s:.1f}s"}

    for line in proc.stdout.splitlines():
        if line.startswith("__JSON_RESULT__"):
            payload = json.loads(line[len("__JSON_RESULT__") :])
            items = payload["items"]
            passed = sum(1 for it in items if it["status"] == "passed")
            todos = sum(1 for it in items if it["status"] == "todo")
            if payload["rc"] in (2, 3, 4) and not items:
                return {
                    "status": "import_or_collection_error",
                    "passed": 0,
                    "total": 0,
                    "items": [],
                    "error": (proc.stderr or proc.stdout).strip().splitlines()[-1] if (proc.stderr or proc.stdout).strip() else "Collection error",
                }
            return {
                "status": "ok" if passed == len(items) and items else ("incomplete" if todos == len(items) else "partial"),
                "passed": passed,
                "todos": todos,
                "total": len(items),
                "items": items,
                "error": None,
            }

    err = (proc.stderr or proc.stdout).strip()
    last = err.splitlines()[-1] if err else f"Exited with code {proc.returncode}"
    return {"status": "error", "passed": 0, "total": 0, "items": [], "error": last}


def check_reflection_stub() -> tuple[bool, str]:
    import re

    path = ROOT / "answers" / "reflection.md"
    if not path.exists():
        return False, "answers/reflection.md is missing"
    text = path.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^##\s+Question\s+([123])\b.*$", text)
    if len(sections) < 7:
        return False, "answers/reflection.md is missing Question 1-3 headings"

    template_prefixes = (
        "#",
        "---",
        "*your answer:*",
        "write concise, direct answers",
        "why is the",
        "how do the",
        "in **h3**",
    )
    counts: dict[str, int] = {}
    for idx in range(1, len(sections), 2):
        qnum = sections[idx]
        body = sections[idx + 1]
        words = []
        for line in body.splitlines():
            s = line.strip()
            if not s or s.lower().startswith(template_prefixes):
                continue
            words.extend(s.split())
        counts[qnum] = len(words)

    thin = [f"Q{q} ({counts.get(q, 0)} words)" for q in ("1", "2", "3") if counts.get(q, 0) < 10]
    total_words = sum(counts.values())
    if thin:
        return False, f"incomplete reflection sections: {', '.join(thin)} (10 pts manual)"
    return True, f"answers/reflection.md contains prose across Q1-Q3 ({total_words} words; 10 pts manual)"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=["H1", "H2", "H3"], help="Run public checks for one homework only")
    parser.add_argument("--timeout", type=float, default=5.0, help="Per-module timeout in seconds (default: 5.0)")
    args = parser.parse_args()

    print("COMP5330 Week 7 -- PUBLIC Self-Check (NOT final grade; hidden tests & 10-pt reflection excluded)\n")
    selected = [m for m in PUBLIC_MODULES if args.task in (None, m[0])]
    any_failed = False

    for code, title, hw_file, test_file, weight in selected:
        res = _run_module_tests(test_file, timeout_s=args.timeout)
        print(f"[{code}] {title} ({hw_file} | {weight} pts total in final grading)")
        if res["error"]:
            any_failed = True
            print(f"  ERROR: {res['error']}")
            continue
        for item in res["items"]:
            tag = {"passed": "PASS", "todo": "TODO", "failed": "FAIL"}[item["status"]]
            suffix = f" -- {item['message']}" if item["status"] != "passed" and item["message"] else ""
            print(f"  {tag:<4}  {item['nodeid']}{suffix}")
        print(f"  Public summary: {res['passed']}/{res['total']} public tests passed\n")
        if res["passed"] < res["total"]:
            any_failed = True

    refl_ok, refl_msg = check_reflection_stub()
    print(f"[Reflection] 10 pts (manual grading): {'OK' if refl_ok else 'PENDING'} -- {refl_msg}\n")
    return 1 if any_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
