"""Domain invariant checks for the TransactionLab banking scenario."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


EXPECTED_ACCOUNTS = ("A", "B", "C")
EXPECTED_TOTAL = 3000


@dataclass(frozen=True)
class InvariantReport:
    balances: dict[str, int]
    total: int
    nonnegative: bool
    conserves_total: bool

    @property
    def ok(self) -> bool:
        return (
            tuple(sorted(self.balances)) == EXPECTED_ACCOUNTS
            and self.nonnegative
            and self.conserves_total
        )


def check_invariants(balances: Mapping[str, int], expected_total: int = EXPECTED_TOTAL) -> InvariantReport:
    """Evaluate per-account non-negativity and total balance conservation."""
    clean = {k: int(v) for k, v in sorted(balances.items())}
    total = sum(clean.values())
    nonnegative = all(v >= 0 for v in clean.values())
    conserves_total = total == expected_total and tuple(sorted(clean)) == EXPECTED_ACCOUNTS
    return InvariantReport(
        balances=clean,
        total=total,
        nonnegative=nonnegative,
        conserves_total=conserves_total,
    )


def format_balances(balances: Mapping[str, int], expected_total: int = EXPECTED_TOTAL) -> str:
    """Format balances and invariant status in a single readable line."""
    rep = check_invariants(balances, expected_total=expected_total)
    parts = ", ".join(f"{k}={v}" for k, v in rep.balances.items())
    status = "OK" if rep.ok else f"VIOLATION (expected total {expected_total}, got {rep.total})"
    return f"({parts}) | total={rep.total} | {status}"
