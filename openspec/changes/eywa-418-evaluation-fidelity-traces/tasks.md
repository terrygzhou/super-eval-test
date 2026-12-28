# Tasks: EYWA-418 evaluation fidelity & trial traces (Phase B)

Dependency-ordered. Every task: verifiable done criterion, owner, TC IDs,
one build/test cycle, TDD-ready (write the failing test first).
Specs: `specs/`; design: `design.md`; test cases: `test-cases.md`.
Baseline: `pytest` = 57 passed at `b7d3938` — keep green throughout.

## 1. Aggregation + task validation (`src/task_suite.py`, `src/pipeline.py`)

- [ ] 1.1 Add `AggregationSpec` to `Task`; parse `aggregation` (shorthand
  string or `{rule, weights}`) and validate in `_coerce_task` (unknown
  rule, missing/invalid weights, negative `max_cost_usd` → error naming
  the task). **Done:** unit tests cover valid `all`/`any`/`weighted`
  and each invalid form. **Owner:** Chief Engineer. **TCs:**
  TC-US1-01, TC-US1-02, TC-US1-03, TC-US1-04, TC-US1-05, TC-US1-06.
  **Depends:** none.
- [ ] 1.2 Add `combine_grade_results(results, spec)` in `src/graders.py`
  (`all` / `any` / `weighted` with §2.1 semantics, threshold 0.5 final
  for BUILD). **Done:** unit tests for pass/fail under each rule, incl.
  `score=None` fallback. **Owner:** Chief Engineer. **TCs:**
  TC-US1-01, TC-US1-02, TC-US1-03, TC-US1-04, TC-US1-05, TC-US1-06,
  TC-US1-07. **Depends:** 1.1 (types only).

## 2. Judge parsing + measured usage (`src/graders.py`)

- [ ] 2.1 Extend `GradeResult` (`state`, `parse_ok`, `usage`); rewrite
  `_parse_judge_response` with first-balanced-JSON extraction (fence +
  prose). **Done:** fenced, prose-wrapped, prose-only, and malformed
  fixtures parse as designed. **Owner:** Chief Engineer. **TCs:**
  TC-US5-01, TC-US5-02, TC-US5-03. **Depends:** none.
- [ ] 2.2 Judge transport returns `JudgeResponse(content, usage)`;
  `_http_judge` extracts `usage`; `_call_judge` normalises `str` /
  tuple / `JudgeResponse`. **Done:** stub transport reporting 120/30
  records 120/30; no-usage stub records `available: False`; legacy
  `str` transports still pass. **Owner:** Chief Engineer. **TCs:**
  TC-US2-01, TC-US2-02, TC-US5-04. **Depends:** 2.1.

## 3. Per-trial cost/latency (`src/cost_tracker.py`, `src/pipeline.py`)

- [ ] 3.1 Add `record_trial_entry`; aggregate in `per_task()` /
  `run_totals()`; add `latency_p50_s` / `latency_p95_s`; keep
  `record_trial()` as a wrapper. **Done:** existing `test_cost_tracker.py`
  green plus per-trial + percentile tests (incl. no-rate-table → 0.0).
  **Owner:** Chief Engineer. **TCs:** TC-US2-03, TC-US2-04, TC-US2-05,
  TC-US2-06, TC-US2-07, TC-US2-08. **Depends:** none.
- [ ] 3.2 Wire per-trial recording into `_run_gate_impl` (inside the
  trial loop; `tool_calls = len(result.steps)`; flag `max_cost_usd`
  overruns per trial). **Done:** 4-step trial at N=5 records 4; over-limit
  passing trial flagged, still passed. **Owner:** Chief Engineer.
  **TCs:** TC-US2-04, TC-US2-05, TC-US2-06, TC-US2-07, TC-US2-08,
  TC-US8-01.
  **Depends:** 1.2, 2.2, 3.1.

## 4. Symmetric baseline diff + provenance (`src/stat_gate.py`, `src/pipeline.py`)

- [ ] 4.1 Union iteration in `compare_to_baseline` (`added` / `removed`);
  `_rate()` prefers `success_rate`, falls back to `rate`. **Done:**
  added/removed/regressed cases pass end-to-end via pipeline entries.
  **Owner:** Chief Engineer. **TCs:** TC-US4-01, TC-US4-02, TC-US4-03,
  TC-US4-04. **Depends:** none.
- [ ] 4.2 `save_baseline(..., allow_suite_change=False)` suite-hash guard;
  provenance block in the report (start time, git SHA with `unknown`
  fallback, model `"none"` scripted, judge model/host/prompt hash,
  suite hash, N, seed `"none"`). **Done:** AC-7.1/7.2, AC-8.1/8.2 tests
  pass; scripted-only judge field reads `"none"`. **Owner:** Chief
  Engineer. **TCs:** TC-US3-01, TC-US3-02, TC-US3-03, TC-US3-04,
  TC-US3-05. **Done (TC-US3-05):** with a judge configured, provenance
  carries `judge_host` (host only, no key) and `judge_prompt_hash`, and
  a scan of provenance + trace files finds no `api_key` value.
  **Depends:** 4.1 (hash computed at suite load).

## 5. Trial traces (`src/trial_trace.py`, `src/pipeline.py`)

- [ ] 5.1 `TrialTrace` + `build_trial_trace` + `LocalTraceExporter`
  (never raises; `trace_fallback` flag). **Done:** failed-trial trace
  lists steps/LLM call in order with timings; artifact linked by trial
  id; no-artifact trial has no links. **Owner:** Chief Engineer.
  **TCs:** TC-US6-01, TC-US6-02, TC-US6-03, TC-US6-04, TC-US6-06.
  **Depends:** 2.2 (judge call data).
- [ ] 5.2 Export every trial in `_run_gate_impl`; backend drop mid-run
  falls back locally and notes it. **Done:** no-backend run exits 0/1/2
  with local files; stub backend dropping after k trials still grades.
  **Owner:** Chief Engineer. **TCs:** TC-US6-01, TC-US6-05.
  **Depends:** 5.1.
- [ ] 5.3 Retention pruning on startup: when `config.trace.retention_days`
  is set, delete `trial-*.json` older than the limit before the run;
  when `None` (default), keep all traces (operator-managed). **Done:**
  set-limit run prunes old traces and keeps recent ones; `None` prunes
  nothing. **Owner:** Chief Engineer. **TCs:** TC-US6-07.
  **Depends:** 5.1.

## 6. Log correlation + CLI (`src/pipeline.py`, `src/cli.py`)

- [ ] 6.1 `--log-correlation` flag (default off): correlate match-spans
  only into the trial record via `LogMonitor`. **Done:** enabled +
  error pattern → record shows it; disabled → no correlation, exit
  unchanged. **Owner:** Chief Engineer. **TCs:** TC-US7-01, TC-US7-02.
  **Depends:** 3.2 (trial-record shape).
- [ ] 6.2 `--allow-suite-change`, `--trace-backend` flags (default
  `local`); document `trace:` in `config.example.yaml`. **Done:**
  `--help` shows flags; existing invocations unchanged. **Owner:**
  Chief Engineer. **TCs:** TC-US3-03, TC-US6-05, TC-US8-02, TC-US8-03,
  TC-US8-04. **Depends:** 4.2, 5.2.

## 7. Verification

- [ ] 7.1 Full `pytest` green (57 baseline + new); `openspec validate
  eywa-418-evaluation-fidelity-traces` passes. **Done:** both commands
  recorded in the VERIFY handoff. **Owner:** QA Engineer.
  **TCs:** all. **Depends:** 1–6.
- [ ] 7.2 Stub-target integration run (demo): pass / regression /
  infra-error exits 0/1/2; judge-down demo; failed-trial trace opened
  after the run. **Done:** evidence pasted in the VERIFY comment.
  **Owner:** QA Engineer. **TCs:** TC-US5-04, TC-US6-01, TC-US8-01.
  **Depends:** 6.2.

## Out of scope (unchanged)

Tracing backend choice, judge calibration, `superApp ab`, agent-mode
grading, online sampling — roadmap Phases 2–3.
