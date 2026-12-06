"""ASCII timeline and dependency/waits-for graph printers for live demos."""
from __future__ import annotations

from typing import Iterable, Mapping, Sequence


def format_timeline(events: Sequence[tuple[str, str]]) -> str:
    """Format an ordered sequence of (actor, action) schedule events."""
    lines = ["Schedule Timeline:"]
    for idx, (actor, action) in enumerate(events, start=1):
        lines.append(f"  {idx:02d}. [{actor}] {action}")
    return "\n".join(lines)


def format_directed_graph(title: str, edges: Iterable[tuple[str, str]], note: str | None = None) -> str:
    """Format a small directed graph in readable ASCII."""
    unique_edges = sorted(set(edges))
    lines = [title]
    if not unique_edges:
        lines.append("  (no edges)")
    else:
        for src, dst in unique_edges:
            lines.append(f"  {src} -> {dst}")
    if note:
        lines.append(f"  Note: {note}")
    return "\n".join(lines)


def format_blocking_table(rows: Sequence[Mapping[str, object]]) -> str:
    """Format pg_stat_activity + pg_blocking_pids rows for terminal display."""
    if not rows:
        return "(no active week7_ sessions)"
    lines = ["PID   | App             | State               | Wait              | Blocked By | Query"]
    lines.append("-" * 96)
    for r in rows:
        wait = f"{r['wait_event_type']}:{r['wait_event']}" if r["wait_event_type"] else "-"
        blockers = ",".join(str(p) for p in (r["blocking_pids"] or [])) or "-"
        lines.append(
            f"{str(r['pid']):<5} | {str(r['application_name']):<15} | "
            f"{str(r['state']):<19} | {wait:<17} | {blockers:<10} | {r['query']}"
        )
    return "\n".join(lines)
