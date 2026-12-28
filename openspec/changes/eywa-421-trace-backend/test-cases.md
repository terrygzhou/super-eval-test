# EYWA-421 — Phase B test cases (trace backend)

Derives from the approved SRS (`docs/sdlc/EYWA-421-srs.md`). One TC per US
acceptance scenario, plus edge cases. Every TC cites a US and an AC; every
task in `tasks.md` cites its TC IDs. Fixtures (design.md §3.10): injected
`StubOTLPExporter` (`delay_ms`, `fail_after_n`), `InMemoryTraceStore`,
injectable clock, stub suite/runner — no live LLM or Phoenix for unit /
integration tests; demos run against a real Phoenix container.

## US-1: Gate runs without waiting on the trace backend

## TC-US1-01: Backend absent, gate still gates

**User story:** US-1

**Traces to:** FR-2 (US-1), AC-2.1

**Type:** integration

**Priority:** Must

**Preconditions:** Stub suite (1 task, N=5); `trace.enabled: true`, endpoint pointing at an unlistened port; stub runner returns deterministic grades.

**Steps (Given / When / Then):**

1. Given no trace backend is reachable
2. When the gate runs N trials per task
3. Then local-file traces are written and the gate exits 0, 1, or 2 as its verdict requires

**Expected result:** `gate_report.json` written, `trace_backend.status == "fallback"`, local trace file exists under `--output/traces/`, exit code matches the verdict.

**Evidence:** `tests/test_eywa421.py` — `test_no_backend_writes_local_traces`

**Status:** Not run

---

## TC-US1-02: Backend fails mid-run, every trial still grades

**User story:** US-1

**Traces to:** FR-1 (US-1), AC-1.1

**Type:** integration

**Priority:** Must

**Preconditions:** `StubOTLPExporter` with `fail_after_n=2` (exports ok for first 2 batches, then raises); stub suite, N=5.

**Steps (Given / When / Then):**

1. Given the backend stops responding after some trials
2. When the remaining trials complete
3. Then every trial still grades, the gate completes, and the report notes the backend fallback

**Expected result:** All N trials recorded per task; exit code by verdict; `trace_backend.status == "fallback"` and `trace_backend.error` set.

**Evidence:** `tests/test_eywa421.py` — `test_backend_failure_mid_run_keeps_verdict`

**Status:** Not run

---

## TC-US1-03: Backend latency does not change verdict or exit code

**User story:** US-1

**Traces to:** FR-1 (US-1), AC-1.2

**Type:** integration

**Priority:** Must

**Preconditions:** Same stub suite/runner; run A with backend absent, run B with `StubOTLPExporter(delay_ms=500)`; identical fixtures so latency is the only variable.

**Steps (Given / When / Then):**

1. Given a slow backend (500 ms export delay)
2. When the gate runs the same suite with and without it
3. Then verdict and exit code are identical between the two runs

**Expected result:** Exit codes and verdicts equal; all trials graded in both runs.

**Evidence:** `tests/test_eywa421.py` — `test_backend_latency_does_not_change_exit_code`

**Status:** Not run

---

## TC-US1-04: Disabled backend attempts no emission

**User story:** US-1

**Traces to:** FR-2 (US-1), AC-2.2

**Type:** unit

**Priority:** Must

**Preconditions:** `trace.enabled: false` (default); counting stub exporter injected.

**Steps (Given / When / Then):**

1. Given the backend is disabled in configuration
2. When the gate runs
3. Then no emission is attempted and local-file traces are complete

**Expected result:** Exporter call count == 0; `trace_backend.status == "disabled"`; local trace file complete (all trials).

**Evidence:** `tests/test_eywa421.py` — `test_disabled_backend_no_emission`

**Status:** Not run

---

## US-2: Developer queries shared trace history

## TC-US2-01: Run trace contains task, trial, baseline, cost, provenance

**User story:** US-2

**Traces to:** FR-3 (US-2), AC-3.1, AC-3.2

**Type:** integration

**Priority:** Must

**Preconditions:** Stub suite with a loaded baseline; `StubOTLPExporter` recording spans; gate run with a baseline comparison.

**Steps (Given / When / Then):**

1. Given a completed gate run with a baseline
2. When its run trace is inspected in the store
3. Then it contains one trace per task and per trial, plus baseline-compare and cost records, with run provenance

**Expected result:** Exactly one `task.{name}` per task, one `trial.{i}` per trial in order, one `baseline.compare`, provenance attributes (started_at, git SHA, suite hash, models, N, seed-or-none) present on `gate.run`.

**Evidence:** `tests/test_eywa421.py` — `test_run_trace_hierarchy_and_provenance`; inspection of `docs/sdlc/EYWA-421-architecture-solution.md`

**Status:** Not run

---

## TC-US2-02: Query by task and time returns only matches, no file parsing

**User story:** US-2

**Traces to:** FR-4 (US-2), AC-4.1, AC-4.2

**Type:** integration

**Priority:** Must

**Preconditions:** `InMemoryTraceStore` seeded with two runs (different tasks, different times) via `query_traces_by_task` fixture data.

**Steps (Given / When / Then):**

1. Given traces stored from earlier runs
2. When a developer queries by task and time range
3. Then only matching trial traces are returned, without parsing local files

**Expected result:** Returned set equals exactly the seeded trials for that task in range; no local trace file is opened (assert via store-only call). The `run_id` filter returns only that run's trials (FR-4 "by run").

**Evidence:** `tests/test_eywa421.py` — `test_query_by_task_and_time`; demo record (AC-4.2) against real Phoenix in VERIFY

**Status:** Not run

---

## TC-US2-03: Local files alone diagnose a failed trial (backend absent)

**User story:** US-2

**Traces to:** FR-5 (US-2), AC-5.1

**Type:** e2e

**Priority:** Must

**Preconditions:** Backend disabled; stub runner produces one failing trial with steps/tool/LLM calls recorded in the local file.

**Steps (Given / When / Then):**

1. Given the chosen backend is unavailable
2. When the gate runs and the local trace file is read alone
3. Then the failed trial's steps, tool calls, and LLM calls appear in order

**Expected result:** Local file contains the failing trial with ordered steps/tool calls/LLM calls; no store access needed.

**Evidence:** `tests/test_eywa421.py` — `test_local_traces_complete_without_backend`; demo record in Phase B handoff

**Status:** Not run

---

## TC-US2-04: Local files still written when backend present

**User story:** US-2

**Traces to:** FR-5 (US-2), AC-5.2

**Type:** integration

**Priority:** Must

**Preconditions:** `StubOTLPExporter` healthy; gate run with backend enabled.

**Steps (Given / When / Then):**

1. Given the backend is present and receiving spans
2. When the gate completes
3. Then local-file traces are still written for the run

**Expected result:** `--output/traces/gate-*.json` exists and contains all trials, alongside successful export.

**Evidence:** `tests/test_eywa421.py` — `test_local_traces_written_with_backend`

**Status:** Not run

---

## US-3: REFLECT reads historical verdicts from the store

## TC-US3-01: REFLECT read path returns verdicts and per-task results

**User story:** US-3

**Traces to:** FR-6 (US-3), AC-6.1

**Type:** integration

**Priority:** Must

**Preconditions:** `InMemoryTraceStore` seeded with a completed gate run (verdict + per-task results).

**Steps (Given / When / Then):**

1. Given a completed gate run stored in the backend
2. When REFLECT asks for historical verdicts for a task
3. Then it receives verdicts and per-task results from the store

**Expected result:** `query_verdicts(task)` returns the run's verdict and per-task success rates, with no file read.

**Evidence:** `tests/test_eywa421.py` — `test_reflect_reads_verdicts_from_store`

**Status:** Not run

---

## TC-US3-02: REFLECT read path works with no report/trace file parsing

**User story:** US-3

**Traces to:** FR-6 (US-3), AC-6.2

**Type:** e2e

**Priority:** Must

**Preconditions:** Real Phoenix container up; gate run emitted; report/trace files moved aside after the run.

**Steps (Given / When / Then):**

1. Given a completed gate run stored in Phoenix and no local files available
2. When REFLECT queries the store
3. Then verdicts and per-task results are returned from the store alone

**Expected result:** Query succeeds with local files absent (demo record, not a unit test).

**Evidence:** Demo record in Phase B handoff (real Phoenix); `tests/test_eywa421.py` — `test_reflect_reads_verdicts_from_store`

**Status:** Not run

---

## TC-US3-03: LEF cycle id and config version appear on the run trace

**User story:** US-3

**Traces to:** FR-7 (US-3), AC-7.1

**Type:** integration

**Priority:** Should

**Preconditions:** `SUPERAPP_LEF_CYCLE_ID=cycle-42` and `SUPERAPP_LEF_CONFIG_VERSION=v3` set; stub suite.

**Steps (Given / When / Then):**

1. Given LEF injects its cycle id and config version into a gate run
2. When the run trace is stored
3. Then the trace carries that cycle id and config version

**Expected result:** `gate.run` span attributes `lef.cycle_id == "cycle-42"` and `lef.config_version == "v3"`.

**Evidence:** `tests/test_eywa421.py` — `test_cycle_id_and_config_version_on_run_trace`

**Status:** Not run

---

## TC-US3-04: Gate and LEF share one backend by default; separate by config

**User story:** US-3

**Traces to:** FR-12 (US-3), AC-12.1, AC-12.2

**Type:** integration

**Priority:** Must

**Preconditions:** Two `InMemoryTraceStore` instances acting as store A and store B; gate + LEF emitters configurable by endpoint.

**Steps (Given / When / Then):**

1. Given no separate-backend configuration, when gate and LEF both emit, then both land in the same store
2. Given a separate endpoint configured for LEF, when both emit, then gate and LEF land in different stores
3. Then the default and separate cases are distinguishable by endpoint config alone

**Expected result:** Default: both emitters write store A. Separate: gate → A, LEF → B. No code change between cases.

**Evidence:** `tests/test_eywa421.py` — `test_shared_backend_default`, `test_separate_backend_config`

**Status:** Not run

---

## US-4: Terry sets privacy, retention, and cost guardrails

## TC-US4-01: Default configuration stores no full prompt/output text

**User story:** US-4

**Traces to:** FR-8 (US-4), AC-8.1

**Type:** integration

**Priority:** Must

**Preconditions:** Default config (`include_text: false`); fixture with prompt/output text available to the emitter; stub suite.

**Steps (Given / When / Then):**

1. Given the default configuration
2. When a gate run stores traces
3. Then no full prompt or output text is stored; only metadata and attributes are

**Expected result:** No `prompt_text` / `output_text` attributes on any recorded span; `trace.text_included == false` on the run span. The local trace file likewise contains no prompt/output text or API-key text by default (same privacy gate, §3.1).

**Evidence:** `tests/test_eywa421.py` — `test_no_text_by_default`

**Status:** Not run

---

## TC-US4-02: Text opt-in stores text and records it was on

**User story:** US-4

**Traces to:** FR-8 (US-4), AC-8.2

**Type:** integration

**Priority:** Must

**Preconditions:** `trace.include_text: true` via config, and separately via `SUPERAPP_TRACE_INCLUDE_TEXT=true` (env > config); fixture with prompt/output text.

**Steps (Given / When / Then):**

1. Given text inclusion explicitly enabled
2. When a gate run stores traces
3. Then prompt/output text is stored and the run records that it was enabled

**Expected result:** Text attributes present on trial spans; run span records `trace.text_included == true` and `trace.text_inclusion_source == "config"` (config case) or `"env"` (env case, which wins over config).

**Evidence:** `tests/test_eywa421.py` — `test_text_opt_in_recorded`

**Status:** Not run

---

## TC-US4-03: Traces older than retention expire; newer remain

**User story:** US-4

**Traces to:** FR-9 (US-4), AC-9.1

**Type:** unit

**Priority:** Must

**Preconditions:** `InMemoryTraceStore` seeded with traces at T-100d, T-10d, T-1d; injectable clock fixed at T; `retention_days=90`.

**Steps (Given / When / Then):**

1. Given traces older than the configured retention period
2. When `prune_traces(now=T)` runs
3. Then only traces within the retention period remain

**Expected result:** T-100d trace deleted (count == 1); T-10d and T-1d traces remain. No wall-clock dependence.

**Evidence:** `tests/test_eywa421.py` — `test_retention_expiry`

**Status:** Not run

---

## TC-US4-04: Cost visible per run — report count and per-trial cost attributes

**User story:** US-4

**Traces to:** FR-10 (US-4), AC-10.1, AC-10.2

**Type:** integration

**Priority:** Must

**Preconditions:** Stub suite with an LLM-judge task (tokens/LLM calls > 0); `StubOTLPExporter` recording spans.

**Steps (Given / When / Then):**

1. Given a completed gate run
2. When its report and stored spans are inspected
3. Then the report states the trace data stored (record count) and per-trial records retain cost attributes

**Expected result:** `gate_report.json.trace_backend.records_emitted` is a positive count; task spans carry tokens/LLM calls/latency/estimated $; `cost.trial` spans exist per trial.

**Evidence:** `tests/test_eywa421.py` — `test_per_trial_cost_attributes_stored`; inspection of `docs/sdlc/EYWA-421-architecture-solution.md`

**Status:** Not run

---

## TC-US4-05: Retention is config-only, no code change

**User story:** US-4

**Traces to:** FR-9 (US-4), AC-9.2

**Type:** inspection

**Priority:** Must

**Preconditions:** `docs/sdlc/EYWA-421-architecture-solution.md` and `config.example.yaml` available.

**Steps (Given / When / Then):**

1. Given the Phase B architecture solution
2. When the retention setting is inspected
3. Then it is set by configuration only, without code change

**Expected result:** `trace.retention_days` appears in config and design; no retention literal in `src/trace_backend.py` except the 90-day default.

**Evidence:** Inspection record in Phase B handoff comment

**Status:** Not run

---

## US-5: Operator installs, configures, and disables the backend

## TC-US5-01: Documented install/config path enables emission

**User story:** US-5

**Traces to:** FR-11 (US-5), AC-11.1

**Type:** e2e

**Priority:** Must

**Preconditions:** Fresh checkout; `compose.yaml` with Phoenix service; `config.example.yaml` trace block.

**Steps (Given / When / Then):**

1. Given the Phase B architecture solution for the approved option
2. When an operator follows it (compose up, uncomment `trace:` block, set `enabled: true`)
3. Then the backend is running and the gate emits to it, using only configuration

**Expected result:** Phoenix UI shows the run's spans; no code or flag changes were needed.

**Evidence:** Demo record in Phase B handoff (steps + `superApp traces query` output)

**Status:** Not run

---

## TC-US5-02: Disabled means local only

**User story:** US-5

**Traces to:** FR-11 (US-5), FR-5 (US-5), AC-5.1

**Type:** integration

**Priority:** Must

**Preconditions:** `trace.enabled: false`; Phoenix container stopped.

**Steps (Given / When / Then):**

1. Given the backend is disabled in configuration
2. When the gate runs
3. Then no backend emission is attempted and local-file traces are complete

**Expected result:** Gate completes by verdict; local trace file complete; `trace_backend.status == "disabled"`.

**Evidence:** `tests/test_eywa421.py` — `test_disabled_backend_no_emission`, `test_local_traces_complete_without_backend`

**Status:** Not run

---

## TC-US5-03: Existing gate invocation needs no new flags or config

**User story:** US-5

**Traces to:** FR-11 (US-5), AC-11.2

**Type:** e2e

**Priority:** Must

**Preconditions:** No `config.yaml` trace block; existing `superApp gate` invocation as documented.

**Steps (Given / When / Then):**

1. Given an existing `superApp gate` invocation with no new flags and no config change
2. When the gate runs
3. Then it completes with the exit contract unchanged (backend off by default)

**Expected result:** Exit 0/1/2 by verdict; local traces written; `trace_backend.status == "disabled"`.

**Evidence:** Demo record in Phase B handoff (`superApp gate --help` unchanged flag surface)

**Status:** Not run

---

## Coverage gate

- Every US has ≥1 TC (US-1: 4, US-2: 4, US-3: 4, US-4: 5, US-5: 3 = 20 TCs).
- Every US acceptance scenario has ≥1 TC (US-1: 2, US-2: 3, US-3: 3, US-4: 4, US-5: 2).
- Every TC cites a US and ≥1 AC; every task in `tasks.md` cites TC IDs.
- No TC without a US.
