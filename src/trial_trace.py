"""Trial traces — ordered, inspectable per-trial records (FR-13–FR-15).

Local-first: every trial writes ``<output>/traces/<task>/trial-<n>.json``
with stdlib only. A tracing backend is an optional exporter behind the
``TrialTraceExporter`` protocol (default: local files only).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class TrialTrace:
    task: str
    trial: int
    started_at: str = ""
    events: list[dict[str, Any]] = field(default_factory=list)
    outcomes: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "trial": self.trial,
            "started_at": self.started_at,
            "events": self.events,
            "outcomes": self.outcomes,
        }


@runtime_checkable
class TrialTraceExporter(Protocol):
    def export(self, trace: TrialTrace) -> str | None: ...


class LocalTraceExporter:
    """Writes traces as local JSON files; never raises."""

    def __init__(self, output_dir: str | Path):
        self.output_dir = Path(output_dir)
        self.fallback = False

    def export(self, trace: TrialTrace) -> str | None:
        try:
            dest = self.output_dir / "traces" / trace.task / f"trial-{trace.trial}.json"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(trace.to_dict(), indent=2, default=str), encoding="utf-8")
            return str(dest)
        except Exception:
            self.fallback = True
            return None


def build_trial_trace(task: str, trial: int, result: Any,
                      judge_result: Any | None = None,
                      started_at: str | None = None) -> TrialTrace:
    """Build an ordered trace from a TestRunResult (+ optional judge result)."""
    events: list[dict[str, Any]] = []
    for step in getattr(result, "steps", []) or []:
        events.append({
            "type": "step",
            "step": getattr(step, "step", ""),
            "action": getattr(step, "action", ""),
            "status": getattr(step, "status", ""),
            "details": getattr(step, "details", ""),
            "duration_ms": getattr(step, "duration_ms", 0),
            "timestamp": getattr(step, "timestamp", None),
        })
    if judge_result is not None:
        events.append({
            "type": "llm_call",
            "grader_type": getattr(judge_result, "grader_type", "llm-judge"),
            "outcome": getattr(judge_result, "state", "") or ("passed" if getattr(judge_result, "passed", False) else "failed"),
            "passed": bool(getattr(judge_result, "passed", False)),
            "score": getattr(judge_result, "score", None),
            "parse_ok": getattr(judge_result, "parse_ok", None),
            "usage": getattr(judge_result, "usage", None),
            "detail": getattr(judge_result, "detail", ""),
        })
    for artifact in getattr(result, "artifacts", []) or []:
        events.append({"type": "artifact", "trial": int(trial), "path": str(artifact)})
    steps = getattr(result, "steps", []) or []
    outcomes = {
        "status": getattr(result, "status", ""),
        "steps_total": len(steps),
        "steps_passed": sum(1 for s in steps if getattr(s, "status", "") == "passed"),
        "steps_failed": sum(1 for s in steps if getattr(s, "status", "") in ("failed", "error")),
        "total_duration_ms": getattr(result, "total_duration_ms", 0),
    }
    return TrialTrace(
        task=task,
        trial=int(trial),
        started_at=started_at or datetime.now(timezone.utc).isoformat(),
        events=events,
        outcomes=outcomes,
    )


def prune_traces(output_dir: str | Path, retention_days: int | None) -> int:
    """Delete ``trial-*.json`` older than ``retention_days``; no-op when None.

    Returns the number of files pruned.
    """
    if retention_days is None:
        return 0
    cutoff = time.time() - float(retention_days) * 86400
    traces_root = Path(output_dir) / "traces"
    pruned = 0
    for path in sorted(traces_root.glob("*/trial-*.json")):
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
                pruned += 1
        except OSError:
            continue
    return pruned
