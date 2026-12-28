"""Tests for the CLI-backed MCP server (src/mcp_server.py).

Hermetic: subprocess.run / _CLI_CMD are faked, so no LiteLLM, Playwright,
or Docker is needed. FastMCP's decorator returns the plain function, so
tools are called directly.
"""

from __future__ import annotations

import json
import sys
import time
from types import SimpleNamespace

import pytest

import src.mcp_server as ms


def _fake_result(returncode=0, stdout="", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


def _wait_done(job_id: str, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = ms.job_status(job_id)
        if status.get("status") in ("done", "error"):
            return status
        time.sleep(0.02)
    raise AssertionError(f"job {job_id} did not finish: {ms.job_status(job_id)}")


# --- analyze -----------------------------------------------------------------


def test_analyze_happy_path(monkeypatch, tmp_path):
    def fake_run(argv, **kwargs):
        out = argv[argv.index("--output") + 1]
        data = __import__("pathlib").Path(out) / "data"
        data.mkdir(parents=True, exist_ok=True)
        (data / "schemas.json").write_text(
            json.dumps([{"form_name": "login", "fields": [{"name": "user"}]}]),
            encoding="utf-8",
        )
        return _fake_result(0, "Found 1 form schemas")

    monkeypatch.setattr(ms.subprocess, "run", fake_run)

    result = ms.analyze(str(tmp_path / "src"), output=str(tmp_path / "out"))

    assert result["exit_code"] == 0
    assert "Found 1" in result["stdout_tail"]
    assert result["schemas"] == [
        {"form_name": "login", "fields": [{"name": "user"}]}
    ]


def test_analyze_missing_schemas_file(monkeypatch, tmp_path):
    monkeypatch.setattr(
        ms.subprocess, "run", lambda argv, **kw: _fake_result(1, "boom")
    )
    result = ms.analyze("src", output=str(tmp_path / "out"))
    assert result["exit_code"] == 1
    assert result["schemas"] is None


# --- _cli_cmd ------------------------------------------------------------------


def test_cli_cmd_fallback_when_which_returns_none(monkeypatch):
    monkeypatch.setattr(ms, "_CLI_CMD", None)
    monkeypatch.setattr(ms.shutil, "which", lambda name: None)
    assert ms._cli_cmd() == [sys.executable, "-m", "src.cli"]


def test_cli_cmd_prefers_superApp_on_path(monkeypatch):
    monkeypatch.setattr(ms, "_CLI_CMD", None)
    monkeypatch.setattr(ms.shutil, "which", lambda name: "/usr/local/bin/superApp")
    assert ms._cli_cmd() == ["/usr/local/bin/superApp"]


# --- job lifecycle ---------------------------------------------------------------


def test_job_lifecycle(monkeypatch, tmp_path):
    monkeypatch.setattr(
        ms, "_CLI_CMD", [sys.executable, "-c", "print('hello-job')"]
    )
    job_id = ms._start_job([], str(tmp_path / "jobout"))

    status = _wait_done(job_id)
    assert status["status"] == "done"
    assert status["finished"] is not None
    assert status["started"] is not None

    result = ms.job_result(job_id)
    assert result["exit_code"] == 0
    assert "hello-job" in result["stdout_tail"]


def test_job_unknown_id():
    assert ms.job_status("no-such-job") == {"error": "unknown job_id"}
    assert ms.job_result("no-such-job") == {"error": "unknown job_id"}


def test_job_result_includes_gate_report(monkeypatch, tmp_path):
    monkeypatch.setattr(
        ms, "_CLI_CMD", [sys.executable, "-c", "print('gate done')"]
    )
    job_id = ms._start_job([], str(tmp_path / "gateout"))
    _wait_done(job_id)
    # Simulate the gate having written its report after the (fake) run.
    (tmp_path / "gateout" / "gate_report.json").write_text(
        json.dumps({"verdict": "pass", "exit_code": 0}), encoding="utf-8"
    )
    result = ms.job_result(job_id)
    assert result["gate_report"] == {"verdict": "pass", "exit_code": 0}


# --- gate_start argv ---------------------------------------------------------------


def test_gate_start_builds_correct_argv(monkeypatch, tmp_path):
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = list(argv)
        return _fake_result(0, "gate done")

    monkeypatch.setattr(ms.subprocess, "run", fake_run)
    monkeypatch.setattr(ms, "_CLI_CMD", ["superApp"])

    started = ms.gate_start(
        "http://localhost:8081",
        output=str(tmp_path / "gate"),
        suite="tasks",
        n=7,
        baseline="",
        cost_gate=False,
        fail_on_regression=True,
    )

    assert started["job_id"]
    assert started["output"] == str(tmp_path / "gate")
    _wait_done(started["job_id"])

    argv = captured["argv"]
    assert argv[0] == "superApp"
    assert "gate" in argv
    assert argv[argv.index("--target") + 1] == "http://localhost:8081"
    assert argv[argv.index("--suite") + 1] == "tasks"
    assert argv[argv.index("--n") + 1] == "7"
    assert argv[argv.index("--output") + 1] == str(tmp_path / "gate")
    # Empty / default optionals are skipped.
    assert "--baseline" not in argv
    assert "--cost-gate" not in argv
    assert "--no-fail-on-regression" not in argv


def test_gate_start_optional_flags(monkeypatch, tmp_path):
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = list(argv)
        return _fake_result(0)

    monkeypatch.setattr(ms.subprocess, "run", fake_run)
    monkeypatch.setattr(ms, "_CLI_CMD", ["superApp"])

    started = ms.gate_start(
        "http://x",
        output=str(tmp_path / "gate2"),
        baseline=str(tmp_path / "baseline.json"),
        cost_gate=True,
        fail_on_regression=False,
    )
    _wait_done(started["job_id"])

    argv = captured["argv"]
    assert argv[argv.index("--baseline") + 1] == str(tmp_path / "baseline.json")
    assert "--cost-gate" in argv
    assert "--no-fail-on-regression" in argv


# --- remaining tools (argv + parsing) ----------------------------------------------


def test_traces_query_parses_json_rows(monkeypatch):
    def fake_run(argv, **kwargs):
        assert argv[:3] == ["superApp", "traces", "query"]
        assert argv[argv.index("--task") + 1] == "login"
        assert "--since" not in argv  # empty optionals skipped
        return _fake_result(0, json.dumps([{"task": "login", "passed": True}]))

    monkeypatch.setattr(ms.subprocess, "run", fake_run)
    monkeypatch.setattr(ms, "_CLI_CMD", ["superApp"])

    result = ms.traces_query("login")
    assert result == {"exit_code": 0, "rows": [{"task": "login", "passed": True}]}


def test_generate_skips_empty_llm_flags(monkeypatch, tmp_path):
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = list(argv)
        out = argv[argv.index("--output") + 1]
        data = __import__("pathlib").Path(out) / "data"
        data.mkdir(parents=True, exist_ok=True)
        (data / "test_data.json").write_text(
            json.dumps({"records": [1, 2]}), encoding="utf-8"
        )
        return _fake_result(0, "generated")

    monkeypatch.setattr(ms.subprocess, "run", fake_run)
    monkeypatch.setattr(ms, "_CLI_CMD", ["superApp"])

    result = ms.generate(
        str(tmp_path / "schemas.json"), output=str(tmp_path / "gen")
    )
    assert result["exit_code"] == 0
    assert result["test_data"] == {"records": [1, 2]}
    argv = captured["argv"]
    assert argv[argv.index("--schemas") + 1] == str(tmp_path / "schemas.json")
    assert "--llm-url" not in argv
    assert "--llm-model" not in argv
    assert "--llm-api-key" not in argv
    assert argv[argv.index("--variations") + 1] == "3"


def test_openhands_status_argv(monkeypatch):
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = list(argv)
        return _fake_result(0, "running")

    monkeypatch.setattr(ms.subprocess, "run", fake_run)
    monkeypatch.setattr(ms, "_CLI_CMD", ["superApp"])
    assert ms.openhands_status() == {
        "exit_code": 0, "stdout_tail": "running",
    }
    assert captured["argv"] == ["superApp", "openhands-status"]


def test_read_json_missing_and_invalid(tmp_path):
    assert ms._read_json(tmp_path / "nope.json") is None
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert ms._read_json(bad) is None
