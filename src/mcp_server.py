"""Thin CLI-backed MCP server for SuperApp (stdio transport).

All tools shell out to the ``superApp`` CLI (or ``python -m src.cli`` as a
fallback) and return the JSON artifacts those commands write, so the server
stays a dumb adapter over the single CLI contract. Importable without side
effects: ``main()`` is only invoked via ``superApp mcp`` / ``superApp-mcp``.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:  # mcp < 2
    from mcp.server.fastmcp import FastMCP
except ImportError:  # mcp >= 2: FastMCP renamed to MCPServer
    from mcp.server.mcpserver import MCPServer as FastMCP

mcp = FastMCP("superApp")

# Module-level override for tests: when set, _cli_cmd() returns this verbatim.
_CLI_CMD: list[str] | None = None

_TAIL_CHARS = 2000
_JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()


# --- helpers ---------------------------------------------------------------


def _cli_cmd() -> list[str]:
    """Argv prefix for invoking the CLI (``superApp`` or ``-m src.cli``)."""
    if _CLI_CMD:
        return list(_CLI_CMD)
    found = shutil.which("superApp")
    if found:
        return [found]
    return [sys.executable, "-m", "src.cli"]


def _isolated_output(tool: str) -> str:
    """Unique per-call output dir so concurrent agent calls never clobber."""
    return str(
        Path("./superApp_output/mcp-runs") / f"{tool}-{uuid.uuid4().hex[:8]}"
    )


def _read_json(path: str | Path) -> Any | None:
    """Parsed JSON at *path*, or None if missing / unreadable / invalid."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _tail(text: str) -> str:
    return text[-_TAIL_CHARS:] if text else ""


def _run_sync(argv: list[str]) -> tuple[int, str, str]:
    """Run *argv* to completion; return (exit_code, stdout_tail, stdout)."""
    result = subprocess.run(argv, capture_output=True, text=True)
    combined = (result.stdout or "") + (result.stderr or "")
    return result.returncode, _tail(combined), result.stdout or ""


def _opt_flag(argv: list[str], flag: str, value: str) -> list[str]:
    """Append ``flag value`` unless *value* is empty."""
    if value:
        argv += [flag, value]
    return argv


# --- job manager -------------------------------------------------------------


def _start_job(argv: list[str], output: str) -> str:
    """Start ``_cli_cmd() + argv`` in a background thread; return the job id.

    *argv* is the CLI suffix (e.g. ``["gate", "--target", ...]``); the CLI
    prefix is prepended here so tests can monkeypatch ``_CLI_CMD``.
    """
    job_id = uuid.uuid4().hex[:12]
    record: dict[str, Any] = {
        "id": job_id,
        "argv": _cli_cmd() + list(argv),
        "output": output,
        "status": "running",
        "exit_code": None,
        "stdout_tail": "",
        "started": datetime.now(timezone.utc).isoformat(),
        "finished": None,
    }
    with _JOBS_LOCK:
        _JOBS[job_id] = record
    Path(output).mkdir(parents=True, exist_ok=True)
    threading.Thread(target=_run_job, args=(record,), daemon=True).start()
    return job_id


def _run_job(record: dict[str, Any]) -> None:
    try:
        result = subprocess.run(record["argv"], capture_output=True, text=True)
        record["exit_code"] = result.returncode
        record["stdout_tail"] = _tail(
            (result.stdout or "") + (result.stderr or "")
        )
        record["status"] = "done"
    except Exception as exc:  # pragma: no cover - spawn failures only
        record["exit_code"] = None
        record["stdout_tail"] = _tail(str(exc))
        record["status"] = "error"
    finally:
        record["finished"] = datetime.now(timezone.utc).isoformat()


def _get_job(job_id: str) -> dict[str, Any] | None:
    with _JOBS_LOCK:
        record = _JOBS.get(job_id)
        return dict(record) if record is not None else None


# --- tools -------------------------------------------------------------------


@mcp.tool()
def analyze(source: str, output: str | None = None) -> dict[str, Any]:
    """Analyze source code for form schemas (phase 1 only)."""
    out = output or _isolated_output("analyze")
    argv = _cli_cmd() + ["analyze", "--source", source, "--output", out]
    exit_code, stdout_tail, _ = _run_sync(argv)
    return {
        "exit_code": exit_code,
        "stdout_tail": stdout_tail,
        "schemas": _read_json(Path(out) / "data" / "schemas.json"),
        "output": out,
    }


@mcp.tool()
def generate(
    schemas: str,
    output: str | None = None,
    llm_url: str = "",
    llm_model: str = "",
    llm_api_key: str = "",
    variations: int = 3,
) -> dict[str, Any]:
    """Generate test data from an existing schemas.json (phase 2 only)."""
    out = output or _isolated_output("generate")
    argv = _cli_cmd() + [
        "generate", "--schemas", schemas, "--output", out,
    ]
    _opt_flag(argv, "--llm-url", llm_url)
    _opt_flag(argv, "--llm-model", llm_model)
    _opt_flag(argv, "--llm-api-key", llm_api_key)
    argv += ["--variations", str(variations)]
    exit_code, stdout_tail, _ = _run_sync(argv)
    return {
        "exit_code": exit_code,
        "stdout_tail": stdout_tail,
        "test_data": _read_json(Path(out) / "data" / "test_data.json"),
        "output": out,
    }


@mcp.tool()
def run_pipeline_start(
    target: str,
    source: str,
    output: str | None = None,
    mode: str = "scripted",
    variations: int = 3,
    dry_run: bool = False,
    llm_url: str = "",
    llm_model: str = "",
) -> dict[str, Any]:
    """Start the full pipeline as a background job; poll via job_status."""
    out = output or _isolated_output("run")
    argv = [
        "run", "--target", target, "--source", source, "--output", out,
        "--mode", mode, "--variations", str(variations),
    ]
    if dry_run:
        argv.append("--dry-run")
    _opt_flag(argv, "--llm-url", llm_url)
    _opt_flag(argv, "--llm-model", llm_model)
    return {"job_id": _start_job(argv, out), "output": out}


@mcp.tool()
def gate_start(
    target: str,
    output: str | None = None,
    suite: str = "tasks",
    n: int = 7,
    baseline: str = "",
    cost_gate: bool = False,
    fail_on_regression: bool = True,
) -> dict[str, Any]:
    """Start the evaluation gate as a background job; poll via job_status."""
    out = output or _isolated_output("gate")
    argv = [
        "gate", "--target", target, "--suite", suite, "--n", str(n),
        "--output", out,
    ]
    _opt_flag(argv, "--baseline", baseline)
    if cost_gate:
        argv.append("--cost-gate")
    if not fail_on_regression:
        argv.append("--no-fail-on-regression")
    return {"job_id": _start_job(argv, out), "output": out}


@mcp.tool()
def job_status(job_id: str) -> dict[str, Any]:
    """Poll a started job's status (running/done/error)."""
    return _get_job(job_id) or {"error": "unknown job_id"}


@mcp.tool()
def job_result(job_id: str) -> dict[str, Any]:
    """Fetch a job's record plus parsed gate/correlation reports, if present."""
    record = _get_job(job_id)
    if record is None:
        return {"error": "unknown job_id"}
    out = Path(record["output"])
    gate_report = _read_json(out / "gate_report.json")
    if gate_report is not None:
        record["gate_report"] = gate_report
    correlation = _read_json(out / "logs" / "correlation_report.json")
    if correlation is not None:
        record["correlation_report"] = correlation
    return record


@mcp.tool()
def traces_query(
    task: str,
    since: str = "",
    until: str = "",
    run_id: str = "",
    endpoint: str = "",
) -> dict[str, Any]:
    """Query stored trial traces for a task."""
    argv = _cli_cmd() + ["traces", "query", "--task", task]
    _opt_flag(argv, "--since", since)
    _opt_flag(argv, "--until", until)
    _opt_flag(argv, "--run-id", run_id)
    _opt_flag(argv, "--endpoint", endpoint)
    exit_code, stdout_tail, stdout = _run_sync(argv)
    parsed = _read_json_text(stdout)
    if isinstance(parsed, list):
        return {"exit_code": exit_code, "rows": parsed}
    return {"exit_code": exit_code, "error": stdout_tail or f"exit code {exit_code}"}


def _read_json_text(text: str) -> Any | None:
    try:
        return json.loads(text) if text.strip() else None
    except ValueError:
        return None


@mcp.tool()
def traces_prune(retention_days: int = 90, endpoint: str = "") -> dict[str, Any]:
    """Prune traces older than *retention_days*."""
    argv = _cli_cmd() + [
        "traces", "prune", "--retention-days", str(retention_days),
    ]
    _opt_flag(argv, "--endpoint", endpoint)
    exit_code, stdout_tail, stdout = _run_sync(argv)
    parsed = _read_json_text(stdout)
    if isinstance(parsed, dict):
        return {"exit_code": exit_code, **parsed}
    return {"exit_code": exit_code, "result": parsed, "stdout_tail": stdout_tail}


@mcp.tool()
def openhands_status() -> dict[str, Any]:
    """Check OpenHands container status."""
    exit_code, stdout_tail, _ = _run_sync(_cli_cmd() + ["openhands-status"])
    return {"exit_code": exit_code, "stdout_tail": stdout_tail}


@mcp.tool()
def openhands_start() -> dict[str, Any]:
    """Start the OpenHands Agent Server container."""
    exit_code, stdout_tail, _ = _run_sync(_cli_cmd() + ["openhands-start"])
    return {"exit_code": exit_code, "stdout_tail": stdout_tail}


@mcp.tool()
def openhands_stop() -> dict[str, Any]:
    """Stop the OpenHands Agent Server container."""
    exit_code, stdout_tail, _ = _run_sync(_cli_cmd() + ["openhands-stop"])
    return {"exit_code": exit_code, "stdout_tail": stdout_tail}


def main() -> None:
    """Serve over stdio (the ``superApp mcp`` / ``superApp-mcp`` entry point)."""
    mcp.run()


if __name__ == "__main__":
    main()
