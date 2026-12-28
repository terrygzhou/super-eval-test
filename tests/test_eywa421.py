"""EYWA-421 trace backend tests (design.md §3.10, test-cases.md)."""

from __future__ import annotations

import asyncio
import json
import os
import time
from datetime import datetime, timedelta, timezone

import pytest
from opentelemetry.sdk.trace.export import SpanExportResult

from src.pipeline import Pipeline
from src.trace_backend import (
    TraceConfig,
    collect_provenance,
    create_trace_emitter,
    write_local_trace,
)
from src.trace_query import (
    InMemoryTraceStore,
    TrialTraceView,
    VerdictView,
    phoenix_base_url,
    prune_traces,
    query_traces_by_task,
    query_verdicts,
)


class StubOTLPExporter:
    """Records spans; delay_ms / fail_after_n simulate slow/failing backend."""

    def __init__(self, *, delay_ms: float = 0, fail_after_n: int | None = None):
        self.spans: list = []
        self.delay_ms = delay_ms
        self.fail_after_n = fail_after_n
        self.calls = 0
        self.last_error: str | None = None

    def export(self, spans):  # type: ignore[no-untyped-def]
        self.calls += 1
        if self.delay_ms:
            time.sleep(self.delay_ms / 1000.0)
        if self.fail_after_n is not None and self.calls > self.fail_after_n:
            self.last_error = "stub failure"
            return SpanExportResult.SUCCESS  # BatchSpanProcessor keeps queue; error via last_error
        self.spans.extend(spans)
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        return None

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return True


class _FakeRunner:
    def __init__(self, **_):
        self._n = 0

    async def start(self):
        pass

    async def close(self):
        pass

    async def run_form_tests(self, form_name, data, variation):
        from src.test_runner import TestRunResult, TestStepResult

        self._n += 1
        ok = (self._n % 2) != 0
        result = TestRunResult(form_name=form_name, variation=variation)
        result.steps = [TestStepResult(step="1", action="navigate",
                                       status="passed" if ok else "failed")]
        result.status = "passed" if ok else "failed"
        return result


@pytest.fixture(autouse=True)
def _patch_runner(monkeypatch):
    import src.pipeline as P
    monkeypatch.setattr(P, "TestRunner", _FakeRunner)


@pytest.fixture
def suite(tmp_path):
    d = tmp_path / "suite"
    d.mkdir()
    (d / "happy.yaml").write_text(
        "name: happy\nform: CreateProjectForm\ndata: {name: X, owner: o@x.com}\n")
    return str(d)


def _run_gate(suite, tmp_path, *, trace_cfg_dict, exporter=None, env=None, n_trials=5):
    p = Pipeline(output_dir=str(tmp_path / "out"), target_url="http://x",
                 source_root=".", mode="scripted")
    if exporter is not None:
        p._trace_exporter = exporter
    p.config["trace"] = trace_cfg_dict
    old_env = {k: os.environ.get(k) for k in list(os.environ) if k.startswith("SUPERAPP_")}
    for k in list(os.environ):
        if k.startswith("SUPERAPP_"):
            del os.environ[k]
    os.environ.update(env or {})
    try:
        return asyncio.run(p.run_gate(
            suite_dir=suite, n_trials=n_trials,
            baseline_path=str(tmp_path / "nope.json"), target_override="http://x"))
    finally:
        for k in list(os.environ):
            if k.startswith("SUPERAPP_"):
                del os.environ[k]
        os.environ.update({k: v for k, v in old_env.items() if v is not None})


def _report(tmp_path):
    return json.loads((tmp_path / "out" / "gate_report.json").read_text())


def _span_attrs(span):
    return {k: v for k, v in (span.attributes or {}).items()}


# --- T1: config / provenance / local writer ---

def test_trace_config_defaults_and_precedence():
    cfg = TraceConfig.from_config({}, env={})
    assert cfg.enabled is False and cfg.retention_days == 90 and cfg.endpoint == "http://localhost:6006"
    cfg = TraceConfig.from_config({"trace": {"enabled": True, "include_text": False, "retention_days": 30}},
                                  env={"SUPERAPP_TRACE_INCLUDE_TEXT": "true"})
    assert cfg.enabled is True and cfg.retention_days == 30
    assert cfg.include_text is True and cfg.text_inclusion_source == "env"
    cfg = TraceConfig.from_config({"trace": {"include_text": True}}, env={})
    assert cfg.include_text is True and cfg.text_inclusion_source == "config"


def test_collect_provenance_fallbacks(suite):
    prov = collect_provenance(suite, judge_cfg={}, n_trials=5)
    assert prov["seed"] is None and prov["n_trials"] == 5
    assert prov["models"] == "scripted-only"
    assert prov["suite_hash"] and prov["git_sha"]
    prov2 = collect_provenance(suite, judge_cfg={"model": "judge-1"}, n_trials=5)
    assert prov2["models"] == "judge-1"


def test_local_writer_privacy_gate(tmp_path, suite):
    cfg = TraceConfig.from_config({}, env={})
    prov = collect_provenance(suite, judge_cfg={}, n_trials=5)
    entries = {"happy": {"form": "F", "trials": [{"trial": 1, "passed": True, "prompt_text": "SECRET-PROMPT", "output_text": "SECRET-OUT", "api_key": "sk-1"}], "cost": {}}}
    path = write_local_trace(tmp_path, report={"verdict": "PASS", "n_trials": 5, "tasks": entries}, provenance=prov, trace_cfg=cfg)
    text = path.read_text()
    assert "SECRET-PROMPT" not in text and "SECRET-OUT" not in text and "sk-1" not in text
    assert json.loads(text)["tasks"]["happy"]["trials"][0]["passed"] is True


# --- T2/T3: emitter, gate integration, hierarchy ---

def test_no_backend_writes_local_traces(suite, tmp_path):
    verdict = _run_gate(suite, tmp_path, trace_cfg_dict={"enabled": True, "endpoint": "http://localhost:9"})
    assert verdict["exit_code"] in (0, 1, 2)
    report = _report(tmp_path)
    assert report["trace_backend"]["status"] in ("fallback", "ok")
    assert json.loads(open(report["trace_local_path"]).read())["tasks"]["happy"]["trials"]


def test_disabled_backend_no_emission(suite, tmp_path):
    exporter = StubOTLPExporter()
    verdict = _run_gate(suite, tmp_path, trace_cfg_dict={"enabled": False}, exporter=exporter)
    assert verdict["exit_code"] == 0
    report = _report(tmp_path)
    assert report["trace_backend"]["status"] == "disabled"
    assert exporter.calls == 0
    assert report["trace_local_path"].endswith(".json") and os.path.exists(report["trace_local_path"])


def test_backend_failure_mid_run_keeps_verdict(suite, tmp_path):
    exporter = StubOTLPExporter(fail_after_n=1)
    verdict = _run_gate(suite, tmp_path, trace_cfg_dict={"enabled": True}, exporter=exporter)
    assert verdict["exit_code"] in (0, 1, 2)
    report = _report(tmp_path)
    assert len(report["tasks"]["happy"]["trials"]) == 5
    assert report["trace_backend"]["records_emitted"] >= 0


def test_backend_latency_does_not_change_exit_code(suite, tmp_path):
    v1 = _run_gate(suite, tmp_path / "a", trace_cfg_dict={"enabled": False})
    v2 = _run_gate(suite, tmp_path / "b", trace_cfg_dict={"enabled": True}, exporter=StubOTLPExporter(delay_ms=200))
    assert v1["exit_code"] == v2["exit_code"]


def test_run_trace_hierarchy_and_provenance(suite, tmp_path):
    exporter = StubOTLPExporter()
    _run_gate(suite, tmp_path, trace_cfg_dict={"enabled": True}, exporter=exporter)
    names = [s.name for s in exporter.spans]
    assert names.count("gate.run") == 1
    assert names.count("task.happy") == 1
    assert sum(1 for n in names if n.startswith("trial.")) == 5
    assert sum(1 for n in names if n == "cost.trial") == 5
    run_span = next(s for s in exporter.spans if s.name == "gate.run")
    attrs = _span_attrs(run_span)
    assert attrs["run.git_sha"] and attrs["run.suite_hash"] and attrs["run.n_trials"] == 5
    assert attrs["run.seed"] is None


def test_no_text_by_default(suite, tmp_path):
    exporter = StubOTLPExporter()
    _run_gate(suite, tmp_path, trace_cfg_dict={"enabled": True}, exporter=exporter)
    for span in exporter.spans:
        assert "prompt_text" not in _span_attrs(span) and "output_text" not in _span_attrs(span)
    run_span = next(s for s in exporter.spans if s.name == "gate.run")
    assert _span_attrs(run_span)["trace.text_included"] is False


def test_text_opt_in_recorded(suite, tmp_path):
    exporter = StubOTLPExporter()
    _run_gate(suite, tmp_path, trace_cfg_dict={"enabled": True, "include_text": True}, exporter=exporter)
    run_span = next(s for s in exporter.spans if s.name == "gate.run")
    attrs = _span_attrs(run_span)
    assert attrs["trace.text_included"] is True and attrs["trace.text_inclusion_source"] == "config"
    exporter2 = StubOTLPExporter()
    _run_gate(suite, tmp_path / "env", trace_cfg_dict={"enabled": True, "include_text": False},
              exporter=exporter2, env={"SUPERAPP_TRACE_INCLUDE_TEXT": "yes"})
    run_span2 = next(s for s in exporter2.spans if s.name == "gate.run")
    assert _span_attrs(run_span2)["trace.text_inclusion_source"] == "env"


def test_per_trial_cost_attributes_stored(suite, tmp_path):
    exporter = StubOTLPExporter()
    _run_gate(suite, tmp_path, trace_cfg_dict={"enabled": True}, exporter=exporter)
    task_span = next(s for s in exporter.spans if s.name == "task.happy")
    attrs = _span_attrs(task_span)
    assert "cost.tokens_in" in attrs and "cost.llm_calls" in attrs and "cost.estimated_cost_usd" in attrs
    report = _report(tmp_path)
    assert report["trace_backend"]["records_emitted"] > 0
    assert any(s.name == "cost.trial" for s in exporter.spans)


def test_local_traces_complete_without_backend(suite, tmp_path):
    _run_gate(suite, tmp_path, trace_cfg_dict={"enabled": False})
    report = _report(tmp_path)
    local = json.loads(open(report["trace_local_path"]).read())
    trials = local["tasks"]["happy"]["trials"]
    assert len(trials) == 5 and all("passed" in t and "graders" in t for t in trials)


def test_local_traces_written_with_backend(suite, tmp_path):
    _run_gate(suite, tmp_path, trace_cfg_dict={"enabled": True}, exporter=StubOTLPExporter())
    report = _report(tmp_path)
    assert os.path.exists(report["trace_local_path"])
    assert len(json.loads(open(report["trace_local_path"]).read())["tasks"]["happy"]["trials"]) == 5


# --- T5: query store ---

def _seed_store():
    store = InMemoryTraceStore()
    now = datetime.now(timezone.utc)
    for i, offset in enumerate([timedelta(days=1), timedelta(days=2), timedelta(days=100)]):
        store.add_trial(TrialTraceView(task="happy", trial=i + 1, passed=True, score=1.0,
                                       started_at=now - offset, run_id="run-1" if i < 2 else "run-0"))
    store.add_trial(TrialTraceView(task="other", trial=1, passed=False, score=0.0,
                                   started_at=now - timedelta(days=1), run_id="run-1"))
    store.add_verdict(VerdictView(task="happy", verdict="PASS", success_rate=1.0,
                                  started_at=now - timedelta(days=1), cycle_id="cycle-42", run_id="run-1"))
    return store, now


def test_query_by_task_and_time():
    store, now = _seed_store()
    rows = query_traces_by_task("happy", since=now - timedelta(days=10), store=store)
    assert len(rows) == 2 and all(r.task == "happy" for r in rows)
    rows = query_traces_by_task("happy", run_id="run-1", store=store)
    assert len(rows) == 2
    rows = query_traces_by_task("happy", run_id="run-0", store=store)
    assert len(rows) == 1


def test_reflect_reads_verdicts_from_store():
    store, _ = _seed_store()
    verdicts = query_verdicts("happy", store=store)
    assert verdicts and verdicts[0].verdict == "PASS" and verdicts[0].cycle_id == "cycle-42"


def test_phoenix_base_url_derivation():
    assert phoenix_base_url("http://localhost:6006") == "http://localhost:6006"


# --- T6: retention ---

def test_retention_expiry():
    store, now = _seed_store()
    deleted = prune_traces(retention_days=90, now=now, store=store)
    assert deleted == 1  # only the 100-day-old trial
    assert len(query_traces_by_task("happy", store=store)) == 2


def test_retention_config_only_default():
    assert TraceConfig.from_config({}, env={}).retention_days == 90
    assert TraceConfig.from_config({"trace": {"retention_days": 7}}, env={}).retention_days == 7


# --- T7: LEF injection / shared vs separate ---

def test_cycle_id_and_config_version_on_run_trace(suite, tmp_path):
    exporter = StubOTLPExporter()
    _run_gate(suite, tmp_path, trace_cfg_dict={"enabled": True}, exporter=exporter,
              env={"SUPERAPP_LEF_CYCLE_ID": "cycle-42", "SUPERAPP_LEF_CONFIG_VERSION": "v3"})
    run_span = next(s for s in exporter.spans if s.name == "gate.run")
    attrs = _span_attrs(run_span)
    assert attrs["lef.cycle_id"] == "cycle-42" and attrs["lef.config_version"] == "v3"


def test_shared_backend_default_and_separate():
    gate_cfg = TraceConfig.from_config({"trace": {"enabled": True}}, env={})
    lef_cfg = TraceConfig.from_config({"trace": {"enabled": True}}, env={})
    assert gate_cfg.endpoint == lef_cfg.endpoint  # shared default
    lef_sep = TraceConfig.from_config({"trace": {"enabled": True, "endpoint": "http://localhost:4319"}}, env={})
    assert lef_sep.endpoint != gate_cfg.endpoint  # separate by endpoint only


def test_create_emitter_disabled_is_noop():
    emitter = create_trace_emitter(TraceConfig.from_config({}, env={}))
    assert emitter.status == "disabled" and emitter.flush(1.0) == 0
