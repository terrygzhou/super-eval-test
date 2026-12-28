# EYWA-418 — Architecture Solution: gate fidelity and trial traceability

Phase B (HOW). Derives from the approved Phase A SRS
(`docs/sdlc/EYWA-418-srs.md`, commit `b7d3938`) and the OpenSpec change
`openspec/changes/eywa-418-evaluation-fidelity-traces/` (`design.md` +
`tasks.md` + `test-cases.md`). IDs are identical to the SRS; Phase B adds
only the pinned ACs AC-1.4–AC-1.6 and AC-4.3 (QA's blocking findings).
No requirements re-derived; the gate stays scripted, curated-suite,
N-trial (5–10, default 7), exit 0/1/2.

## 1. Solution overview

A fidelity pass inside the existing `superApp gate`
(`src/pipeline.py:_run_gate_impl`): five existing modules change
(`pipeline.py`, `graders.py`, `stat_gate.py`, `cost_tracker.py`,
`task_suite.py`), one small new module (`src/trial_trace.py`) serialises
per-trial traces. No new command, no new core dependency, no new infra.
Local-file traces are the contract; a tracing backend is an optional
exporter, deferred to Phase 2.

**Traceability (US → FR/AC → HLD → LLD → task → TC):**

| US | FR / AC | HLD | LLD | Task | TCs |
|---|---|---|---|---|---|
| US-1 | FR-1, FR-2 · AC-1.1–AC-1.6, AC-2.1–AC-2.2 | §2.1 aggregation semantics | `task_suite` validation; `combine_grade_results` | 1.1, 1.2 | TC-US1-01…07 |
| US-2 | FR-3–FR-6 · AC-3.1–AC-4.3, AC-5.1, AC-6.1–AC-6.2 | §2.2 rate table / per-trial recording | `graders` usage; `cost_tracker` entries + p50/p95; `pipeline` loop | 2.1, 2.2, 3.1, 3.2 | TC-US2-01…08 |
| US-3 | FR-7, FR-8 · AC-7.1, AC-7.2, AC-8.1, AC-8.2 | §2.3 provenance | `stat_gate.save_baseline` guard; `pipeline` provenance block | 4.2 | TC-US3-01…05 |
| US-4 | FR-9, FR-10 · AC-9.1, AC-9.2, AC-10.1, AC-10.2 | §2.6 symmetric diff | `stat_gate.compare_to_baseline` union + `_rate()` | 4.1 | TC-US4-01…04 |
| US-5 | FR-11, FR-12 · AC-11.1, AC-11.2, AC-12.1, AC-12.2 | §2.5 judge states | `graders._parse_judge_response`, transport `JudgeResponse` | 2.1, 2.2 | TC-US5-01…04 |
| US-6 | FR-13–FR-15 · AC-13.1–AC-15.2 | §2.4 local-first traces | `trial_trace` model + `LocalTraceExporter`; `pipeline` export; retention prune (task 5.3) | 5.1, 5.2, 5.3 | TC-US6-01…07 |
| US-7 | FR-16 · AC-16.1, AC-16.2 | §2.7 / LLD 3.7 | `LogMonitor` wiring behind `--log-correlation` | 6.1 | TC-US7-01, TC-US7-02 |
| US-8 | FR-17, FR-18 · AC-17.1, AC-17.2, AC-18.1, AC-18.2 | §2.7 compatibility | `cli` optional flags only; other commands untouched | 6.2, 7.1 | TC-US8-01…04 |

## 2. HLD

### 2.1 Context and component view

```mermaid title="EYWA-418 HLD context"
flowchart LR
  OP["CI operator / LEF"] -->|"superApp gate"| GATE["Gate run<br/>(pipeline._run_gate_impl)"]
  GATE -->|"fixed task data"| TARGET["Target app (Playwright)"]
  GATE -->|"rubric + transcript"| JUDGE["Judge LLM<br/>(OpenAI-compatible)"]
  GATE -->|"JSON + MD reports"| REPORT["gate_report.json / .md<br/>+ cost.json"]
  GATE -->|"local trace files"| TRACES["output/traces/&lt;task&gt;/trial-*.json"]
  GATE -.->|"optional exporter (Phase B+)"| BACKEND["Tracing backend<br/>(deferred; local-first)"]
  GATE -->|"optional, off by default"| LOGS["LogMonitor (server logs)"]
```

*Figure 1 — System context. Covers FR-13, FR-14, FR-16, FR-17, FR-18.*

### 2.2 Pinned decisions (SRS open questions + advisory blockers)

- **Aggregation (§2.1 of design.md):** `all` default; `any` = ≥1 grader
  passes; `weighted` = weight-normalised mean of grader scores ≥ 0.5
  (score falls back to 1.0/0.0 from `passed`); weights validated at
  suite load → exit 2 before trials. Task format:
  `aggregation: all|any` shorthand, or
  `aggregation: {rule: weighted, weights: {scripted: 0.6, llm-judge: 0.4}}`.
- **Rate table:** existing `config.cost.rate_table`; no table →
  instrumented, not priced (`estimated_cost_usd` 0.0, usage/latency
  recorded — AC-4.3). `max_cost_usd` joins the existing `cost_limits`
  mapping (no rename).
- **Provenance:** model-under-test `"none"` in scripted mode; judge
  model/host/prompt-hash additive; git SHA with `"unknown"` fallback;
  suite hash = sha256 over sorted task-file bytes, guarding baseline
  saves; seed `"none"`.
- **Traces:** local files always; backend behind a
  `TrialTraceExporter` protocol, opt-in via `config.trace.backend`
  (default `local`). Phoenix vs Langfuse deferred to Phase 2 (the
  one-way-door licence choice). Retention: task 5.3 prunes old
  `trial-*.json` on startup when `config.trace.retention_days` is set,
  no-op when `None` (operator-managed default). Trace content echoes
  verbatim trial data (synthetic fixtures only, no redaction in Phase B).
- **Judge states:** `passed | failed | unparseable | unavailable |
  not_configured`; `unparseable` is a state, not a fail.
- **Baseline diff:** union iteration (`added` / `removed`); rate lookup
  prefers `success_rate`, falls back to legacy `rate` (fixes the latent
  pipeline/`stat_gate` key mismatch).

### 2.3 Components, data/control flow, integration points

Components are the existing modules; integration points already exist:
`TestRunner.run_form_tests` (trial execution), `resolve_graders`
(grading), `CostTracker` (cost), `stat_gate.compare_to_baseline`
(baseline), `LogMonitor` (phase-4 log correlation, wired into the gate
only when enabled). No new infra is assumed. Data flow: task file →
trial → all graders → combine → per-trial cost entry → trace file →
report (JSON + Markdown) with provenance and percentiles.

### 2.4 Technology choices

Python 3.12 stdlib only for gate changes (matches `stat_gate` /
`cost_tracker` precedent; SRS C-4); `httpx` for the judge (existing);
JSON trace files (matches `gate_report.json` / `cost.json`); no `eval`
extra and no new dependency — all five fidelity fixes are local.
Follows the `add-eval-gate` design (Wilson-CI spine, `Grader` protocol,
task-as-data). No ADR issue needed — no one-way door in this change.

### 2.5 Non-functional approach

Performance: recording moves inside the trial loop (one delta per
trial, `len(result.steps)` tool calls); p50/p95 computed from recorded
latencies (NFR-1). Reliability: trace/judge/parse/log failures degrade,
never fail the gate (NFR-2). Security/privacy: traces under the
gitignored output dir; log correlation records match-spans only;
synthetic fixtures only; judge key never in provenance (NFR-3,
Compliance F4/F5). Compatibility: report additions are additive fields;
`run`/`analyze`/`generate` and agent mode untouched (NFR-6, FR-18).

### 2.6 Risks / mitigations

| Risk | Mitigation |
|---|---|
| `weighted` threshold disputed later | 0.5 pinned in design + AC-1.5/AC-1.6; task-level threshold is a one-field follow-up. |
| Judge usage absent on some endpoints | `available: False` state (AC-3.2). |
| Trace files grow unbounded | gitignored output dir; `retention_days` hook. |
| Backend choice stalls Phase 2 | Local files are the contract now. |
| Per-trial recording changes `cost.json` shape | Additive `per_trial` key; `per_task`/`totals` preserved. |

## 3. LLD

Full detail in `openspec/changes/eywa-418-evaluation-fidelity-traces/design.md`
§3. Summary per component (each traces to HLD + FR/AC):

- **`src/task_suite.py`** — `Task.aggregation: AggregationSpec | None`;
  `_coerce_task` validates rule/weights/`max_cost_usd` (FR-1, FR-6).
- **`src/graders.py`** — `GradeResult` gains `state`, `parse_ok`,
  `usage`; `_parse_judge_response` extracts the first balanced JSON
  object (fence/prose-aware); transport returns
  `JudgeResponse(content, usage)`, normalising legacy `str` / tuple
  returns (FR-3, FR-11, FR-12).
- **`src/cost_tracker.py`** — `record_trial_entry` per trial;
  `per_task()` / `run_totals()` aggregate; `latency_p50_s` /
  `latency_p95_s` added; `record_trial()` kept as wrapper
  (FR-3–FR-6).
- **`src/stat_gate.py`** — union iteration in `compare_to_baseline`;
  `_rate()` normalises `success_rate`/`rate`; `save_baseline(...,
  allow_suite_change=False)` hash guard (FR-7–FR-10).
- **`src/trial_trace.py`** (new) — `TrialTrace` + `build_trial_trace`
  + `LocalTraceExporter` (never raises; `trace_fallback` flag);
  `TrialTraceExporter` protocol for future backends (FR-13–FR-15).
- **`src/pipeline.py`** — `_run_gate_impl`: grade **all** graders,
  combine per rule, per-trial cost/latency/tool-calls, trace export,
  optional log correlation; assemble provenance + percentiles into
  JSON/Markdown reports. State machine unchanged (SRS Figure 4).

```mermaid title="Gate trial flow (LLD)"
sequenceDiagram
  participant P as _run_gate_impl
  participant R as TestRunner
  participant G as Graders (all)
  participant CT as CostTracker
  participant TE as TraceExporter
  P->>R: run_form_tests(task, data, trial)
  R-->>P: TestRunResult (steps, artifacts)
  P->>G: grade(result) for every grader
  G-->>P: GradeResult list (usage, state)
  P->>P: combine per declared aggregation rule
  P->>CT: record_trial_entry(latency, len(steps), usage)
  P->>TE: export(build_trial_trace(...))
  P->>P: append trial detail (per-grader, cost, trace path)
```

*Figure 2 — Per-trial flow. Covers FR-1–FR-6, FR-13–FR-16.*

- **`src/cli.py` / `config.example.yaml`** — optional flags only:
  `--log-correlation`, `--allow-suite-change`, `--trace-backend`
  (default `local`); document `trace:` config (FR-8, FR-14, FR-16).

Configuration: `config.cost.rate_table`, `config.judge.*`,
`config.trace.{backend, retention_days}`; CLI flags override.
Failure handling: only suite-load and target-startup errors are infra
errors (exit 2); everything else degrades. Test strategy: pytest,
existing `tests/test_*.py` plus `test_trial_trace.py`, stubbed judges
and fake targets; TC IDs in `test-cases.md`. Baseline 57 passed at
`b7d3938` must stay green.

**Deferred (explicit):** tracing-backend choice (Phase 2); task-level
`weighted` threshold field (0.5 final for BUILD); judge calibration,
`superApp ab`, agent-mode grading (roadmap Phases 2–3).

## 4. Task plan

Ordered list from `openspec/changes/eywa-418-evaluation-fidelity-traces/tasks.md`
(owner: Chief Engineer unless noted; every task cites TCs and is one
build/test cycle, TDD-first):

1. **1.1** Task aggregation parsing/validation (`task_suite.py`) — TC-US1-01…06
2. **1.2** `combine_grade_results` (`graders.py`, threshold 0.5 final) — TC-US1-01…07
3. **2.1** `GradeResult` states + first-JSON parsing — TC-US5-01…03
4. **2.2** Judge transport returns usage — TC-US2-01, TC-US2-02, TC-US5-04
5. **3.1** Per-trial cost entries + percentiles (`cost_tracker.py`) — TC-US2-03…08
6. **3.2** Per-trial wiring in `_run_gate_impl` — TC-US2-04…08, TC-US8-01
7. **4.1** Symmetric baseline diff + rate-key normalisation — TC-US4-01…04
8. **4.2** Baseline hash guard + provenance block (incl. judge host/prompt-hash, no key — TC-US3-05) — TC-US3-01…05
9. **5.1** `trial_trace.py` model + local exporter — TC-US6-01…04, TC-US6-06
10. **5.2** Export every trial; mid-run fallback — TC-US6-01, TC-US6-05
11. **5.3** Retention pruning on startup (set → prune, `None` → keep all) — TC-US6-07
12. **6.1** `--log-correlation` (match-spans only) — TC-US7-01, TC-US7-02
13. **6.2** `--allow-suite-change`, `--trace-backend`, config docs — TC-US3-03, TC-US6-05, TC-US8-02…04
14. **7.1** Full `pytest` + `openspec validate` (QA) — all TCs
15. **7.2** Stub-target demo evidence: exits 0/1/2, judge-down, failed-trace open (QA) — TC-US5-04, TC-US6-01, TC-US8-01

Human input / access needed: none for BUILD. Phase 2 needs Terry's
tracing-backend licence decision (Phoenix vs Langfuse) and the
judge-calibration slice decision.

## 5. Test cases

`docs/sdlc/EYWA-418-test-cases.md` (identical copy in the change dir):
41 TCs (TC-US1-01…TC-US8-04, incl. TC-US3-05 judge provenance controls
and TC-US6-07 retention pruning from the design-review pins), every US
≥1 TC, every AC (40, incl. the 4 Phase B pins) ≥1 TC, every TC cites a
US + AC with Type, Preconditions, Given/When/Then, and expected result.
