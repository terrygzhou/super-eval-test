"""EYWA-418: gate fidelity & trial traces — tests by task/TC."""

from __future__ import annotations

import textwrap

import pytest

from src.task_suite import load_task, AggregationSpec, TaskSuiteError


def _write(tmp_path, name, body):
    f = tmp_path / name
    f.write_text(textwrap.dedent(body), encoding="utf-8")
    return f


# --- Task 1.1: AggregationSpec parsing/validation (TC-US1-01..03) ---

def test_aggregation_shorthand_all_parses(tmp_path):
    f = _write(tmp_path, "t.yaml", """
        name: t
        form: F
        data: {a: 1}
        aggregation: all
    """)
    task = load_task(str(f))
    assert task.aggregation is not None
    assert task.aggregation.rule == "all"
    assert task.aggregation.weights is None


def test_aggregation_weighted_with_weights_parses(tmp_path):
    f = _write(tmp_path, "t.yaml", """
        name: t
        form: F
        data: {a: 1}
        graders:
          - type: scripted
          - type: llm-judge
        aggregation:
          rule: weighted
          weights: {scripted: 0.6, llm-judge: 0.4}
    """)
    task = load_task(str(f))
    assert task.aggregation.rule == "weighted"
    assert task.aggregation.weights == {"scripted": 0.6, "llm-judge": 0.4}


def test_aggregation_weighted_without_weights_errors(tmp_path):
    f = _write(tmp_path, "t.yaml", """
        name: mytask
        form: F
        data: {a: 1}
        aggregation: weighted
    """)
    with pytest.raises(TaskSuiteError) as exc:
        load_task(str(f))
    assert "mytask" in str(exc.value)


def test_aggregation_unknown_rule_errors(tmp_path):
    f = _write(tmp_path, "t.yaml", """
        name: mytask
        form: F
        data: {a: 1}
        aggregation: majority
    """)
    with pytest.raises(TaskSuiteError) as exc:
        load_task(str(f))
    assert "mytask" in str(exc.value)


def test_aggregation_weighted_missing_grader_coverage_errors(tmp_path):
    f = _write(tmp_path, "t.yaml", """
        name: mytask
        form: F
        data: {a: 1}
        graders:
          - type: scripted
          - type: llm-judge
        aggregation:
          rule: weighted
          weights: {scripted: 1.0}
    """)
    with pytest.raises(TaskSuiteError):
        load_task(str(f))


def test_aggregation_weighted_nonpositive_weight_errors(tmp_path):
    f = _write(tmp_path, "t.yaml", """
        name: mytask
        form: F
        data: {a: 1}
        aggregation:
          rule: weighted
          weights: {scripted: 0.0}
    """)
    with pytest.raises(TaskSuiteError):
        load_task(str(f))


def test_no_aggregation_defaults_to_none(tmp_path):
    f = _write(tmp_path, "t.yaml", """
        name: t
        form: F
        data: {a: 1}
    """)
    assert load_task(str(f)).aggregation is None


def test_negative_max_cost_usd_errors(tmp_path):
    f = _write(tmp_path, "t.yaml", """
        name: mytask
        form: F
        data: {a: 1}
        cost_limits: {max_cost_usd: -1}
    """)
    with pytest.raises(TaskSuiteError) as exc:
        load_task(str(f))
    assert "mytask" in str(exc.value)

# --- Task 1.2: combine_grade_results (TC-US1-01,02,04,05,06,07) ---

from src.graders import GradeResult as _GR, combine_grade_results, _parse_judge_response, LlmJudgeGrader as _LJ
from src.task_suite import AggregationSpec as _Agg
from src.test_runner import TestRunResult as _TR, TestStepResult as _TS


def _gr(passed, score=None, gtype="scripted"):
    return _GR(passed=passed, score=score, grader_type=gtype)


def test_combine_all_requires_every_grader():
    assert combine_grade_results([_gr(True), _gr(False, gtype="llm-judge")], _Agg("all")).passed is False
    assert combine_grade_results([_gr(True), _gr(True, gtype="llm-judge")], _Agg("all")).passed is True


def test_combine_undeclared_defaults_all():
    assert combine_grade_results([_gr(True), _gr(False, gtype="llm-judge")], None).passed is False


def test_combine_any_passes_with_one_pass():
    assert combine_grade_results([_gr(False), _gr(True, gtype="llm-judge")], _Agg("any")).passed is True
    assert combine_grade_results([_gr(False), _gr(False, gtype="llm-judge")], _Agg("any")).passed is False


def test_combine_weighted_pass_above_half():
    spec = _Agg("weighted", {"scripted": 0.6, "llm-judge": 0.4})
    assert combine_grade_results([_gr(True, 1.0), _gr(True, 1.0, "llm-judge")], spec).passed is True
    assert combine_grade_results([_gr(True, 1.0), _gr(False, 0.0, "llm-judge")], spec).passed is True  # 0.6


def test_combine_weighted_fail_below_half_unnormalised_weights():
    spec = _Agg("weighted", {"scripted": 6, "llm-judge": 4})  # sums to 10, normalised
    assert combine_grade_results([_gr(False, 0.0), _gr(True, 1.0, "llm-judge")], spec).passed is False  # 0.4


def test_combine_weighted_score_none_falls_back_to_passed():
    spec = _Agg("weighted", {"scripted": 1.0, "llm-judge": 1.0})
    assert combine_grade_results([_gr(True, None), _gr(True, None, "llm-judge")], spec).passed is True
    # 1.0/0.0 fallback -> mean 0.5 -> passes at the >= 0.5 threshold


def test_combine_single_grader_equals_it():
    assert combine_grade_results([_gr(True)], None).passed is True
    assert combine_grade_results([_gr(False)], None).passed is False


# --- Task 2.1/2.2: judge parsing, usage, states (TC-US5-01,02,03,04, US2-01,02) ---

def _passed_run():
    r = _TR(form_name="F", variation=1)
    r.steps = [_TS(step="1", action="navigate", status="passed")]
    r.status = "passed"
    return r


def test_parse_fenced_json_with_prose():
    data, ok = _parse_judge_response('Here you go:\n```json\n{"passed": true, "score": 0.9}\n```\nDone.')
    assert ok is True and data["passed"] is True and data["score"] == 0.9


def test_parse_prose_wrapped_json():
    data, ok = _parse_judge_response('Verdict: {"passed": false, "score": 0.2} (see above)')
    assert ok is True and data["passed"] is False


def test_parse_prose_only_is_parse_miss():
    data, ok = _parse_judge_response("I think it was fine, no JSON here.")
    assert ok is False and data["passed"] is False


def test_parse_nested_braces_string_aware():
    data, ok = _parse_judge_response('x {"passed": true, "score": 1.0, "detail": "a } brace"} y')
    assert ok is True and data["detail"] == "a } brace"


def test_judge_usage_recorded_from_transport():
    def transport(base_url, model, prompt, api_key):
        from src.graders import JudgeResponse
        return JudgeResponse(content='{"passed": true, "score": 0.9}', usage={"tokens_in": 120, "tokens_out": 30})
    g = _LJ({"base_url": "http://j", "model": "m"}, transport=transport)
    res = g.grade(_passed_run())
    assert res.passed is True and res.usage["tokens_in"] == 120 and res.usage["tokens_out"] == 30
    assert res.state == "passed" and res.parse_ok is True


def test_judge_missing_usage_marked_unavailable():
    g = _LJ({"base_url": "http://j", "model": "m"}, transport=lambda *a: '{"passed": true, "score": 1.0}')
    res = g.grade(_passed_run())
    assert res.usage == {"available": False} and res.passed is True


def test_judge_tuple_transport_normalised():
    g = _LJ({"base_url": "http://j", "model": "m"}, transport=lambda *a: ('{"passed": true, "score": 0.5}', {"tokens_in": 5, "tokens_out": 2}))
    res = g.grade(_passed_run())
    assert res.usage["tokens_in"] == 5


def test_judge_unparseable_distinct_from_failed():
    g = _LJ({"base_url": "http://j", "model": "m"}, transport=lambda *a: "no json")
    res = g.grade(_passed_run())
    assert res.state == "unparseable" and res.parse_ok is False


def test_judge_down_state_unavailable():
    def boom(*a):
        raise RuntimeError("judge down")
    res = _LJ({"base_url": "http://j", "model": "m"}, transport=boom).grade(_passed_run())
    assert res.state == "unavailable" and res.passed is True  # scripted fallback


def test_judge_not_configured_state():
    res = _LJ({}).grade(_passed_run())
    assert res.state == "not_configured" and res.passed is True


def test_http_judge_returns_usage(monkeypatch):
    class _Resp:
        def raise_for_status(self): pass
        def json(self):
            return {"choices": [{"message": {"content": '{"passed": true, "score": 1.0}'}}],
                    "usage": {"prompt_tokens": 120, "completion_tokens": 30}}
    import httpx
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _Resp())
    from src.graders import _http_judge
    resp = _http_judge("http://j", "m", "p", "")
    assert resp.content == '{"passed": true, "score": 1.0}'
    assert resp.usage == {"tokens_in": 120, "tokens_out": 30, "available": True}

# --- Task 3.1: CostTracker.record_trial_entry + percentiles (TC-US2-03,04,05) ---

from src.cost_tracker import CostTracker as _CT


def test_record_trial_entry_per_trial_and_percentiles():
    ct = _CT(rate_table={"per_1k_input_usd": 0.1, "per_1k_output_usd": 0.3})
    for lat in (1.0, 2.0, 3.0, 4.0, 10.0):
        ct.record_trial_entry("t", 1, tokens_in=1000, tokens_out=1000, llm_calls=1,
                              latency_s=lat, tool_calls=4)
    totals = ct.run_totals()
    assert totals["latency_p50_s"] == 3.0  # nearest-rank: 3rd of 5
    assert totals["latency_p95_s"] == 10.0
    assert len(totals["per_trial"]) == 5
    assert totals["per_trial"][0]["tool_calls"] == 4
    assert totals["per_trial"][0]["estimated_cost_usd"] == 0.4  # rate table applied


def test_record_trial_entry_no_rate_table_unpriced():
    ct = _CT()
    rec = ct.record_trial_entry("t", 1, tokens_in=120, tokens_out=30, llm_calls=1,
                                latency_s=1.0, tool_calls=2)
    assert rec["estimated_cost_usd"] == 0.0
    assert rec["tokens_in"] == 120 and rec["tokens_out"] == 30


def test_percentiles_empty_are_zero():
    totals = _CT().run_totals()
    assert totals["latency_p50_s"] == 0.0 and totals["latency_p95_s"] == 0.0

# --- Task 4.1/4.2: stat_gate union diff + provenance guard (TC-US4, US3) ---

import json as _json
from src import stat_gate as _sg


def _entry(rate, ci, n=7, key="success_rate"):
    return {key: rate, "ci": ci, "n_trials": n}


def test_compare_added_and_removed():
    cur = {"new": _entry(1.0, [0.75, 1.0])}
    base = {"old": _entry(1.0, [0.75, 1.0])}
    res = _sg.compare_to_baseline(cur, base)
    assert res["tasks"]["new"]["verdict"] == "added"
    assert res["tasks"]["old"]["verdict"] == "removed"
    assert res["overall"] == "PASS"  # added/removed alone do not change verdict


def test_compare_removal_alone_passes():
    cur = {"keep": _entry(1.0, [0.75, 1.0])}
    base = {"keep": _entry(1.0, [0.75, 1.0]), "gone": _entry(1.0, [0.75, 1.0])}
    assert _sg.compare_to_baseline(cur, base)["overall"] == "PASS"


def test_compare_regression_via_success_rate_key():
    cur = {"t": _entry(0.0, [0.0, 0.3], key="success_rate")}
    base = {"t": _entry(1.0, [0.75, 1.0], key="success_rate")}
    assert _sg.compare_to_baseline(cur, base)["tasks"]["t"]["verdict"] == "regressed"


def test_compare_legacy_rate_key_still_works():
    cur = {"t": _entry(0.0, [0.0, 0.3], key="rate")}
    base = {"t": _entry(1.0, [0.75, 1.0], key="rate")}
    assert _sg.compare_to_baseline(cur, base)["overall"] == "FAIL"


def test_save_baseline_suite_hash_guard(tmp_path):
    p = tmp_path / "base.json"
    _sg.save_baseline({"tasks": {}, "provenance": {"suite_hash": "h1"}}, str(p))
    with pytest.raises(_sg.BaselineError) as exc:
        _sg.save_baseline({"tasks": {}, "provenance": {"suite_hash": "h2"}}, str(p))
    assert "h1" in str(exc.value) and "h2" in str(exc.value)
    assert _json.loads(p.read_text())["provenance"]["suite_hash"] == "h1"  # untouched


def test_save_baseline_allow_suite_change(tmp_path):
    p = tmp_path / "base.json"
    _sg.save_baseline({"tasks": {}, "provenance": {"suite_hash": "h1"}}, str(p))
    _sg.save_baseline({"tasks": {}, "provenance": {"suite_hash": "h2"}}, str(p), allow_suite_change=True)
    assert _json.loads(p.read_text())["provenance"]["suite_hash"] == "h2"

# --- Task 5.1: trial_trace (TC-US6-01,02,03,06) ---

from src.trial_trace import build_trial_trace, LocalTraceExporter, prune_traces
from src.test_runner import TestRunResult as _TR2, TestStepResult as _TS2
from src.graders import GradeResult as _GR2


def _fake_result(steps, artifacts=None, status="failed"):
    r = _TR2(form_name="F", variation=2)
    r.steps = steps
    r.status = status
    r.artifacts = artifacts or []
    r.total_duration_ms = 123
    return r


def test_build_trace_preserves_step_outcomes_and_order():
    steps = [_TS2(step="1", action="navigate", status="passed", duration_ms=10),
             _TS2(step="2", action="fill", status="failed", duration_ms=20, details="boom")]
    trace = build_trial_trace("task-a", 2, _fake_result(steps))
    assert [e["status"] for e in trace.events if e["type"] == "step"] == ["passed", "failed"]
    assert trace.outcomes["status"] == "failed"


def test_build_trace_includes_judge_llm_call_and_artifacts():
    judge = _GR2(passed=True, score=0.9, grader_type="llm-judge", state="passed",
                 parse_ok=True, usage={"tokens_in": 10, "tokens_out": 2})
    trace = build_trial_trace("task-a", 1, _fake_result([], artifacts=["shot.png"], status="passed"),
                              judge_result=judge)
    llm = [e for e in trace.events if e["type"] == "llm_call"]
    assert len(llm) == 1 and llm[0]["outcome"] == "passed" and llm[0]["parse_ok"] is True
    arts = [e for e in trace.events if e["type"] == "artifact"]
    assert arts and arts[0]["path"] == "shot.png" and arts[0]["trial"] == 1


def test_build_trace_no_artifacts_no_links():
    trace = build_trial_trace("task-a", 1, _fake_result([], artifacts=[]))
    assert [e for e in trace.events if e["type"] == "artifact"] == []


def test_local_exporter_writes_and_never_raises(tmp_path):
    exp = LocalTraceExporter(tmp_path)
    trace = build_trial_trace("task-a", 3, _fake_result([]))
    path = exp.export(trace)
    from pathlib import Path as _P
    assert path and _P(path).exists()
    data = _json.loads(_P(path).read_text())
    assert data["task"] == "task-a" and data["trial"] == 3
    # Bad output path still never raises
    exp2 = LocalTraceExporter(tmp_path / "x" / ".." / "ok")
    assert exp2.export(trace) is not None


def test_prune_traces_set_vs_none(tmp_path, monkeypatch):
    import os, time as _time
    d = tmp_path / "traces" / "t"
    d.mkdir(parents=True)
    old = d / "trial-1.json"; old.write_text("{}")
    recent = d / "trial-2.json"; recent.write_text("{}")
    os.utime(old, (_time.time() - 40 * 86400,) * 2)
    assert prune_traces(tmp_path, None) == 0 and old.exists()
    assert prune_traces(tmp_path, 30) == 1 and not old.exists() and recent.exists()

# --- Tasks 3.2/4.2/5.2/6.1: pipeline integration (TC-US2-06, US3-01/02/05, US6-03, US7) ---

import asyncio as _aio
from src.pipeline import Pipeline as _Pipeline


def _suite(tmp_path, tasks):
    d = tmp_path / "suite"; d.mkdir(exist_ok=True)
    for name, body in tasks.items():
        (d / f"{name}.yaml").write_text(textwrap.dedent(body), encoding="utf-8")
    return str(d)


class _GateRunner:
    """Fake runner: each trial yields exactly 4 steps; pass/fail by trial parity via flag."""

    def __init__(self, **_):
        self.pass_all = True

    async def start(self): pass
    async def close(self): pass

    async def run_form_tests(self, form_name, data, variation):
        r = _TR(form_name=form_name, variation=variation)
        r.steps = [_TS(step=str(i), action="navigate", status="passed" if self.pass_all else "failed")
                   for i in range(1, 5)]
        r.status = "passed" if self.pass_all else "failed"
        return r


def _patch_gate_runner(monkeypatch, runner):
    import src.pipeline as P
    monkeypatch.setattr(P, "TestRunner", lambda **kw: runner)


def test_pipeline_per_trial_tool_calls_and_provenance(monkeypatch, tmp_path):
    suite = _suite(tmp_path, {"happy": """
        name: happy
        form: F
        data: {a: 1}
    """})
    _patch_gate_runner(monkeypatch, _GateRunner())
    p = _Pipeline(output_dir=str(tmp_path / "out"), target_url="http://x",
                  source_root=".", mode="scripted")
    verdict = _aio.run(p.run_gate(suite_dir=suite, n_trials=5,
                                  baseline_path=str(tmp_path / "nope.json"),
                                  target_override="http://x"))
    report = _json.loads((tmp_path / "out" / "gate_report.json").read_text())
    trial = report["tasks"]["happy"]["trials"][0]
    assert trial["tool_calls"] == 4  # actual step count, not n_trials
    assert trial["latency_s"] >= 0
    prov = report["provenance"]
    for key in ("started_at", "git_sha", "model", "judge_model", "suite_hash", "n_trials", "seed"):
        assert key in prov, key
    assert prov["model"] == "none" and prov["judge_model"] == "none" and prov["seed"] == "none"
    assert prov["n_trials"] == 5
    # traces written locally for every trial
    traces = list((tmp_path / "out" / "traces" / "happy").glob("trial-*.json"))
    assert len(traces) == 5
    assert verdict["exit_code"] == 0


def test_pipeline_scripted_only_provenance_and_cost_flag_absent(monkeypatch, tmp_path):
    suite = _suite(tmp_path, {"happy": """
        name: happy
        form: F
        data: {a: 1}
    """})
    _patch_gate_runner(monkeypatch, _GateRunner())
    p = _Pipeline(output_dir=str(tmp_path / "out"), target_url="http://x",
                  source_root=".", mode="scripted")
    _aio.run(p.run_gate(suite_dir=suite, n_trials=5, baseline_path=None, target_override="http://x"))
    report = _json.loads((tmp_path / "out" / "gate_report.json").read_text())
    assert report["tasks"]["happy"]["trials"][0].get("cost_limit_exceeded") is None
    assert "latency_percentiles" in report


def test_pipeline_judge_provenance_host_and_prompt_hash(monkeypatch, tmp_path):
    suite = _suite(tmp_path, {"happy": """
        name: happy
        form: F
        data: {a: 1}
        graders:
          - type: scripted
          - type: llm-judge
            rubric: "check success"
        aggregation: all
    """})
    _patch_gate_runner(monkeypatch, _GateRunner())
    import src.graders as G
    monkeypatch.setattr(G, "_http_judge",
                        lambda url, model, prompt, key: G.JudgeResponse(
                            '{"passed": true, "score": 0.9}',
                            {"tokens_in": 120, "tokens_out": 30, "available": True}))
    p = _Pipeline(output_dir=str(tmp_path / "out"), target_url="http://x",
                  source_root=".", mode="scripted")
    p.config["judge"] = {"base_url": "http://judge-host:9000/v1", "model": "judge-m", "api_key": "secret-key-123"}
    _aio.run(p.run_gate(suite_dir=suite, n_trials=5, baseline_path=None, target_override="http://x"))
    report = _json.loads((tmp_path / "out" / "gate_report.json").read_text())
    prov = report["provenance"]
    assert prov["judge_host"] == "judge-host" and prov["judge_model"] == "judge-m"
    assert prov["judge_prompt_hash"] and "secret-key-123" not in _json.dumps(prov)
    assert prov["judge_prompt_hash"] != ""
    assert report["tasks"]["happy"]["trials"][0]["graders"][1]["usage"]["tokens_in"] == 120
    assert report["cost_totals"]["tokens_in"] == 5 * 120


def test_pipeline_max_cost_flagged_but_passed(monkeypatch, tmp_path):
    suite = _suite(tmp_path, {"happy": """
        name: happy
        form: F
        data: {a: 1}
        graders:
          - type: llm-judge
            rubric: "r"
        cost_limits: {max_cost_usd: 0.01}
    """})
    _patch_gate_runner(monkeypatch, _GateRunner())
    import src.graders as G
    monkeypatch.setattr(G, "_http_judge",
                        lambda *a: G.JudgeResponse('{"passed": true, "score": 1.0}',
                                                   {"tokens_in": 10000, "tokens_out": 10000, "available": True}))
    p = _Pipeline(output_dir=str(tmp_path / "out"), target_url="http://x",
                  source_root=".", mode="scripted")
    p.config["judge"] = {"base_url": "http://j", "model": "m"}
    p.config["cost"] = {"rate_table": {"per_1k_input_usd": 1.0, "per_1k_output_usd": 1.0}}
    _aio.run(p.run_gate(suite_dir=suite, n_trials=5, baseline_path=None, target_override="http://x"))
    report = _json.loads((tmp_path / "out" / "gate_report.json").read_text())
    trial = report["tasks"]["happy"]["trials"][0]
    assert trial["passed"] is True and trial["cost_limit_exceeded"] is True


def test_pipeline_log_correlation_match_span_only(monkeypatch, tmp_path):
    suite = _suite(tmp_path, {"happy": """
        name: happy
        form: F
        data: {a: 1}
    """})
    _patch_gate_runner(monkeypatch, _GateRunner())
    log_file = tmp_path / "server.log"
    log_file.write_text("2026-01-01 ERROR something exploded here\nINFO ok\n", encoding="utf-8")
    p = _Pipeline(output_dir=str(tmp_path / "out"), target_url="http://x",
                  source_root=".", mode="scripted")
    p.config["logs"] = {"type": "file", "log_file": str(log_file), "error_patterns": ["ERROR"]}
    _aio.run(p.run_gate(suite_dir=suite, n_trials=5, baseline_path=None,
                        target_override="http://x", log_correlation=True))
    report = _json.loads((tmp_path / "out" / "gate_report.json").read_text())
    matches = report["tasks"]["happy"]["trials"][0].get("log_matches")
    assert matches and matches[0]["span"] == "ERROR"  # match-span only, not whole line


def test_pipeline_unknown_trace_backend_is_infra(monkeypatch, tmp_path):
    suite = _suite(tmp_path, {"happy": "name: happy\nform: F\ndata: {a: 1}\n"})
    _patch_gate_runner(monkeypatch, _GateRunner())
    p = _Pipeline(output_dir=str(tmp_path / "out"), target_url="http://x",
                  source_root=".", mode="scripted")
    with pytest.raises(ValueError):
        _aio.run(p.run_gate(suite_dir=suite, n_trials=5, baseline_path=None,
                            target_override="http://x", trace_backend="phoenix"))
