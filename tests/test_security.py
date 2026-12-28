"""Security fixes from EYWA-412 initial review."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest import mock

import pytest


def test_resolve_source_shallow_timeout_and_separator(tmp_path):
    from src.cli import resolve_source

    dest = tmp_path / "out" / "source"
    dest.mkdir(parents=True)
    (dest / "stale").write_text("old")

    with mock.patch("src.cli.subprocess.run") as run:
        assert resolve_source("https://example.com/repo.git", str(tmp_path / "out")) == str(dest)
    args, kwargs = run.call_args
    assert args[0][:4] == ["git", "clone", "--depth", "1"]
    assert "--" in args[0] and args[0][-2] == "https://example.com/repo.git"
    assert kwargs == {"check": True, "timeout": 120}
    assert not (dest / "stale").exists()  # stale dir replaced


def test_resolve_source_local_path_unchanged():
    from src.cli import resolve_source

    assert resolve_source("/some/local/path", "./out") == "/some/local/path"


def test_test_runner_verifies_tls_by_default(tmp_path):
    from src.test_runner import TestRunner

    runner = TestRunner(target_url="https://example.com", artifacts_dir=str(tmp_path / "art"))
    assert runner.ignore_https_errors is False


def test_source_analyzer_skips_symlinks(tmp_path):
    from src.source_analyzer import SourceAnalyzer

    outside = tmp_path / "outside.py"
    outside.write_text("class Form:\n    pass\n")
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "link.py").symlink_to(outside)
    analyzer = SourceAnalyzer(str(tree), form_patterns=["**/*.py"])
    assert analyzer._filtered_glob("**/*.py") == []


def test_agent_workspace_guard_rejects_source(tmp_path):
    """The rmtree+copytree workspace must not be the source itself."""
    import asyncio

    from src.pipeline import Pipeline

    p = Pipeline(output_dir=str(tmp_path / "out"))
    p.agent_workspace = str(tmp_path)  # same as source_root below
    with pytest.raises(ValueError):
        asyncio.run(p.run_agent_mode(str(tmp_path), "http://localhost:8081"))
    assert Path(tmp_path).exists()  # guard fires before any rmtree
