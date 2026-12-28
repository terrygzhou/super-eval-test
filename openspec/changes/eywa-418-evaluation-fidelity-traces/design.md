# Design: EYWA-418 evaluation fidelity & trial traces (Phase B)

Approved SRS: `docs/sdlc/EYWA-418-srs.md` (commit `b7d3938`; 8 US, 18 FR,
36 AC). This design derives from it without re-deriving requirements.
Advisory reviews addressed: QA TESTABILITY, Chief Engineer BUILDABILITY,
Legal DATA/PRIVACY, AI Safety COMPLIANCE FLAGS (all on the dispatch thread).
Phase B pins added: AC-1.4–AC-1.6 (`any` / `weighted` success cases),
AC-4.3 (no rate table). No code changes in this artifact.

## 1. Solution overview

The change is a fidelity pass inside the existing `superApp gate`
(`src/pipeline.py:_run_gate_impl`), not a new subsystem. Five existing
modules change; one small new module (`src/trial_trace.py`) serialises
per-trial traces. No new CLI command, no new core dependency, no new infra.
The gate stays scripted, curated-suite, N-trial (5–10, default 7), exit 0/1/2.

Traceability: US → FR/AC → HLD → LLD → task → TC (full table in
`docs/sdlc/EYWA-418-architecture-solution.md` §1).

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

## 2. HLD — Phase B decisions (pinned open questions)

### 2.1 Aggregation semantics (SRS open Q1–Q2; QA [BLOCKING])

- `all` (default when undeclared): trial passes iff every grader passes.
- `any`: trial passes iff ≥1 grader passes.
- `weighted`: each grader contributes a score (its `GradeResult.score`, or
  1.0/0.0 from `passed` when `score is None`); trial passes iff the
  weight-normalised mean `Σ(wᵢ·sᵢ) / Σwᵢ ≥ 0.5`. Weights are declared per
  grader type in the task; validation (all graders covered, all weights
  positive, sum > 0) happens at suite load, so a bad rule exits 2 before
  any trial (AC-1.3). Weights are normalised internally — authors need not
  sum to 1.0. Threshold 0.5 is **final for BUILD**; a task-level threshold
  field is a follow-up (no SRS basis to guess now).

Task format (extends `Task` in `src/task_suite.py`):

```yaml
aggregation: all            # shorthand: all | any | weighted
# or, for weighted:
aggregation:
  rule: weighted
  weights: {scripted: 0.6, llm-judge: 0.4}
```

### 2.2 Rate table / cost (QA [BLOCKING]; Chief Engineer [BLOCKING])

Existing behaviour is the design: `config.cost.rate_table` (keys
`per_1k_input_usd`, `per_1k_output_usd`); **no table → instrumented, not
priced** — usage and latency recorded, `estimated_cost_usd` = 0.0 (AC-4.3).
`max_cost_usd` is added as a third key inside the existing `cost_limits`
mapping, alongside `max_tokens_out` / `max_latency_s` — no rename, so
existing task files keep working (FR-6, AC-6.1/AC-6.2).

### 2.3 Provenance (Chief Engineer [BLOCKING]; Compliance F2)

- Model under test: `"none"` in scripted mode (there is no model under
  test; only the judge is an LLM). Judge model: configured model or
  `"none"` when scripted-only (AC-7.2); when a judge is configured but
  down, record the configured model plus `judge_state: unavailable`.
- Additive fields (NFR-6): `judge_host` (endpoint host only, no key),
  `judge_prompt_hash` (sha256 of the built judge prompt template + rubric
  hash), `started_at` (UTC ISO-8601), `git_sha` via
  `git rev-parse HEAD` with fallback `"unknown"` outside a repo.
- Suite hash: sha256 over the sorted task file bytes (path + content),
  computed at load; the same hash guards baseline saves (FR-8).
- Seed: `"none"` (no randomness in scripted gate mode today; FR-7).

### 2.4 Traces and backend (Compliance F1, F3, F4; SRS open Q3)

- **Local-first, always.** Every trial writes
  `output/traces/<task>/trial-<n>.json` (stdlib only, no dependency).
  A tracing backend is an optional exporter behind a small protocol
  (`TrialTraceExporter.export(trace) -> None`); default is local-only.
  Phoenix vs Langfuse is **deferred**: the protocol + local files are the
  contract; picking a backend is a Phase 2 decision, and any future
  backend is opt-in via `config.trace.backend`, never the default.
- Trace content: ordered steps (action, status, details, duration_ms),
  the judge LLM call (timing, outcome, parse state, usage), and artifact
  paths from `TestRunResult` (FR-13, FR-15). Scripted trials have no other
  LLM calls — the trace must not imply any (Chief Engineer note).
- Retention: BUILD default = keep all traces under the gitignored
  `superApp_output/`; a `config.trace.retention_days` (default `None` =
  operator-managed) prunes old `trial-*.json` on startup. Task 5.3
  implements this: prune on startup when set, no-op when `None`.
- Export failures never fail the gate: a mid-run backend drop flips
  `trace_fallback: true` in the report and continues locally (AC-14.2).

### 2.5 Judge outcomes (FR-12)

`GradeResult` gains `state` ∈ `passed | failed | unparseable | unavailable
| not_configured` and `parse_ok: bool`. `unparseable` is a state, not a
fail; `unavailable` (exception / HTTP error) falls back to the scripted
verdict as today, but is recorded distinctly. Aggregation reads `passed`
only, so a judge fallback never silently changes `all` semantics beyond
what the recorded results show.

### 2.6 Baseline diff (FR-9, FR-10; Chief Engineer latent-bug note)

`compare_to_baseline` iterates the **union** of current and baseline task
keys: current-only → `added` (established), baseline-only → `removed`,
both → regressed/improved/unchanged as today. Overall verdict unchanged.
Rate lookup normalises the key: prefer `success_rate`, fall back to legacy
`rate` — fixing the pipeline/`stat_gate` key mismatch so AC-10.2 holds
end-to-end, not only in unit tests.

### 2.7 Non-functional approach

- **Performance (NFR-1):** cost/latency recording moves *inside* the trial
  loop (one `time.time()` delta per trial, `len(result.steps)` as
  tool-call count); no extra trials, no extra target runs. p50/p95 are
  computed from recorded per-trial latencies, never re-measured.
- **Reliability (NFR-2):** trace export, judge parsing, log correlation
  all catch-all degrade; only suite-load and target-startup errors are
  infra errors (exit 2).
- **Security / privacy (NFR-3, Compliance F4, F5):** traces and logs live
  under the output dir (gitignored); log correlation records the matching
  span/pattern only, never the whole line; fixtures stay synthetic
  (`test-…@example.com` convention) — BUILD must not introduce real data.
  Trace content rule: step `details` / judge `detail` echo verbatim trial
  data (synthetic fixtures only, no redaction in Phase B); re-check at the
  Phase 2 backend choice (Phoenix vs Langfuse).
- **Observability:** per-trial cost/latency + traces are the observability
  surface; no new service.
- **Compatibility (NFR-6):** report additions are additive fields only;
  `run`/`analyze`/`generate` and agent mode untouched (FR-18).

### 2.8 Tech choices and rationale

| Choice | Rationale |
|---|---|
| Python 3.12 stdlib only for gate changes | Matches existing gate modules (`stat_gate`, `cost_tracker` are stdlib-only); no packaging decision needed (SRS C-4). |
| `httpx` for judge (existing) | Already used; `_http_judge` just also returns `usage`. |
| JSON trace files | Inspectable without a backend; matches `gate_report.json`/`cost.json` precedent. |
| No `eval` extra, no new dependency | All five fidelity fixes are local; defer packaging to when a real library arrives (Phase 2). |
| Keep `CostTracker`, extend it | Per-trial entries aggregate into the existing per-task/totals shape; `to_cost_json()` unchanged in structure. |

ADR alignment: follows `add-eval-gate` design (Wilson CI spine, `Grader`
protocol, task-as-data). No ADR issue needed — no one-way door in this
change; the tracing-backend licence choice remains the Phase 2 door.

## 3. LLD

### 3.1 `src/task_suite.py` — aggregation + cost-limit validation

- `Task` gains `aggregation: AggregationSpec | None` (dataclass:
  `rule: str`, `weights: dict[str, float] | None`).
- `_coerce_task` validates: unknown rule → `TaskSuiteError` (names the
  task); `weighted` requires a weights mapping covering every declared
  grader type, all `> 0`; `cost_limits.max_cost_usd`, if present, must be
  a non-negative number. Errors surface as exit 2 via existing load path.
- Trace: FR-1, FR-6 → AC-1.3, AC-6.2.

### 3.2 `src/graders.py` — judge usage, parsing, states

- `GradeResult` gains `state: str = ""` (derived: `passed`/`failed` when
  not set by judge), `parse_ok: bool | None = None`,
  `usage: dict | None = None` (keys `tokens_in`, `tokens_out`, or
  `available: False` when the response carried no usage).
- `_parse_judge_response(content) -> dict` with `parse_ok`: strip code
  fences, then extract the **first** balanced `{…}` object by brace-depth
  scan (string-aware); parse failure returns `parse_ok=False` and the
  caller marks `state="unparseable"`, `passed=False` (score 0.0) — the
  trial is graded, never crashed (AC-11.1, AC-11.2, AC-12.1).
- Judge transport returns `JudgeResponse(content: str, usage: dict | None)`.
  `_http_judge` reads `resp.json().get("usage")` (`prompt_tokens` /
  `completion_tokens`). Injectable transports may return `str` (legacy),
  a `JudgeResponse`, or a `(content, usage)` tuple — `_call_judge`
  normalises all three (keeps existing tests working).
- `LlmJudgeGrader._judge`: exception → `state="unavailable"`, falls back
  to scripted verdict; no `base_url` → `state="not_configured"`.
  Trace: FR-3, FR-11, FR-12 → AC-3.1, AC-3.2, AC-11.1, AC-11.2,
  AC-12.1, AC-12.2.

### 3.3 `src/cost_tracker.py` — per-trial recording + percentiles

- New `record_trial_entry(task, trial, *, tokens_in, tokens_out,
  llm_calls, latency_s, tool_calls, estimated_cost_usd=None)` appends a
  per-trial record; `per_task()` aggregates entries by sum (tokens,
  llm_calls, latency, tool_calls) and mean cost; `run_totals()` gains
  `latency_p50_s` / `latency_p95_s` (nearest-rank over per-trial
  latencies; `0.0` when no trials) and `per_trial` list.
- Existing `record_trial()` kept as a thin wrapper over one entry so
  `tests/test_cost_tracker.py` stays green. Cost via existing
  `_estimate_cost_usd` (no table → 0.0). Trace: FR-3–FR-6 →
  AC-3.1, AC-4.1, AC-4.2, AC-4.3, AC-5.1, AC-6.1, AC-6.2.

### 3.4 `src/stat_gate.py` — symmetric diff, rate key, baseline guard

- `compare_to_baseline` iterates `set(current) | set(baseline)`; added →
  `{"verdict": "added", "current": ci}`; removed →
  `{"verdict": "removed", "baseline_ci": …}`; neither affects `overall`.
  `_rate(entry)` helper: `success_rate` first, `rate` fallback.
- `save_baseline(report, path, *, allow_suite_change=False)`: when the
  stored baseline's `provenance.suite_hash` differs from the new
  report's, raise `BaselineError` naming both hashes unless allowed;
  a rejected save writes nothing (AC-8.1, AC-8.2).
- Trace: FR-7 (hash), FR-8, FR-9, FR-10 → AC-8.1, AC-8.2, AC-9.1,
  AC-9.2, AC-10.1, AC-10.2.

### 3.5 `src/trial_trace.py` (new) — trace model + local exporter

- `TrialTrace` dataclass: `task`, `trial`, `started_at`, ordered
  `events` (`step` | `llm_call` | `artifact`), `outcomes`. Built from a
  `TestRunResult` + judge `GradeResult` by `build_trial_trace(...)`.
- `LocalTraceExporter(output_dir)`: writes
  `traces/<task>/trial-<n>.json`; `export()` never raises (swallow +
  record fallback flag on the exporter). `TrialTraceExporter` protocol
  for future backends. Trace: FR-13, FR-14, FR-15 → AC-13.1, AC-13.2,
  AC-14.1, AC-14.2, AC-15.1, AC-15.2.

### 3.6 `src/pipeline.py` — `_run_gate_impl` restructure

Per task: validate aggregation once (load already did); per trial, in
order: (1) `t0 = time.time()`; run trial; (2) grade **all** graders,
collecting `GradeResult`s (no last-wins); (3) combine via aggregation
rule; (4) record per-trial cost/latency/tool-calls (`len(result.steps)`);
(5) build + export trace; (6) if log correlation enabled, correlate
match-spans into the trial record. Trial detail record gains:
`graders` (list of `{type, passed, score, detail, state, parse_ok,
usage}`), `combined_rule`, `latency_s`, `tool_calls`,
`estimated_cost_usd`, `cost_limit_exceeded` (only when a limit is
declared), `trace_path`, optional `log_matches`. After the task loop,
assemble `provenance` (§2.3) and `latency_percentiles` into the report
and Markdown report. State machine for the run is unchanged (Figure 4
of the SRS).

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

### 3.7 `src/cli.py` + `config.example.yaml`

- New optional flags (all default to today's behaviour): `--log-correlation`
  (FR-16), `--allow-suite-change` (FR-8), `--trace-backend <name>`
  (default `local`; unknown names → exit 2). No flag changes to other
  commands.
- `config.example.yaml`: document `trace: {backend: local}` and the
  `cost.rate_table` example (already present in code). Trace:
  FR-8, FR-14, FR-16, FR-17, FR-18 → AC-8.1, AC-8.2, AC-14.1,
  AC-16.1, AC-16.2, AC-17.1, AC-17.2, AC-18.1, AC-18.2.

### 3.8 Failure handling, configuration, security controls

- Aggregation/judge/parse/trace/log-correlation errors degrade, never
  abort (NFR-2); suite-load and target-start errors abort with exit 2.
- Configuration: `config.cost.rate_table`, `config.judge.*`,
  `config.trace.{backend, retention_days}`; CLI flags override.
- Security: judge `api_key` never in provenance/traces; judge host only.
  Synthetic fixtures only (Legal flag 2). No auth/RBAC/data-model change
  — the change is inside the gate's existing modules.

### 3.9 Test strategy per component

Unit tests in the existing `tests/test_*.py` files (pytest, stubbed
judge transports / fake targets, no live LLM); integration via
`tests/test_pipeline_gate.py` stub target. TC IDs in `test-cases.md`;
every task cites its TCs. Baseline: 57 passed at `b7d3938` — must stay
green, plus new tests.

## 4. Risks / mitigations

| Risk | Mitigation |
|---|---|
| `weighted` threshold disputed later | 0.5 pinned in design + AC-1.5/AC-1.6; task-level threshold is a one-field follow-up, no rework of `all`/`any`. |
| Judge usage absent on some endpoints | `available: False` state (AC-3.2); cost still computed from tokens when present. |
| Trace files grow unbounded | gitignored output dir; `retention_days` hook (Compliance F3). |
| Backend choice (Phoenix/Langfuse) stalls Phase 2 | Local files are the contract now; backend is an exporter behind a protocol. |
| Per-trial recording changes `cost.json` shape | Additive `per_trial` key; `per_task`/`totals` keys preserved. |

## 5. Deferred (explicit, with reason)

- Tracing backend choice (Phoenix vs Langfuse) — Phase 2; local files suffice now.
- Task-level `weighted` threshold field — 0.5 final for BUILD (task 1.2); a task field is a follow-up.
- Judge calibration, `superApp ab`, agent-mode grading — roadmap Phases 2–3.
- Trace retention: task 5.3 prunes on startup when `retention_days` is set, no-op when `None` (operator-managed default).
