# trace-backend Specification

Phase 2 trace backend for `superApp gate` (EYWA-421). WHAT only — no
architecture detail, module layout, ports, or install mechanics (Phase B).
Sources (read): issue EYWA-421; `docs/diagrams/phoenix-gate-integration.mmd`;
EYWA-420 / ADR-022 (EYWA-418 gate ruling, head `c246a08`); EYWA-418 SRS
(`docs/sdlc/EYWA-418-srs.md` on `agent/enterprise-architect/eywa-418`,
FR-13–FR-15 trial traces); `src/cli.py` (`superApp gate`), `src/pipeline.py`
(`run_gate`). `openspec` CLI not on PATH — hand-authored layout, flagged in
the SRS comment; `openspec validate eywa-421-trace-backend` pending CLI.

Counts: 5 user stories · 12 functional requirements (11 Must, 1 Should) ·
23 acceptance criteria. Every FR traces to a US; every US has ≥1 FR.

## 1. User stories

### US-1: Gate runs without waiting on the trace backend

**Story:** As a CI operator running `superApp gate`, I want trace emission to
never block or change my gate verdict, so that a slow or absent backend cannot
make a good run look bad.

**Priority:** Must

**Independent test:** Run a gate against a stub target with the backend
stopped, then with it slow; both runs exit 0/1/2 exactly as the verdict
requires and complete all N trials per task.

**Functional requirements:** FR-1 (US-1), FR-2 (US-1)

**Acceptance scenarios**

1. **Scenario:** Backend absent, gate still gates
   - Given no trace backend is reachable
   - When the gate runs N trials per task
   - Then traces are written locally and the gate exits 0, 1, or 2 as its verdict requires

2. **Scenario:** Backend slow or failing mid-run
   - Given the backend stops responding after some trials
   - When the remaining trials complete
   - Then every trial still grades, the gate completes, and the report notes the backend fallback

**Acceptance criteria:** AC-1.1, AC-1.2, AC-2.1, AC-2.2

**Out of scope:** How emission is implemented (sync vs async mechanism) — Phase B; this story fixes only that it never blocks the verdict.

---

### US-2: Developer queries shared trace history

**Story:** As a developer investigating a regression, I want gate traces
queryable in one shared store instead of parsing local files per run, so that
I can find the failing trials behind a verdict across runs.

**Priority:** Must

**Independent test:** After two gate runs, query the store by task and by
time and retrieve the second run's failing trial trace without opening any
local trace file.

**Functional requirements:** FR-3 (US-2), FR-4 (US-2), FR-5 (US-2)

**Acceptance scenarios**

1. **Scenario:** Run trace contains task and trial traces
   - Given a completed gate run
   - When its run trace is inspected in the store
   - Then it contains one trace per task and per trial, plus baseline-compare and cost records, with run provenance

2. **Scenario:** Query by task and time
   - Given traces stored from earlier runs
   - When a developer queries by task and time range
   - Then only matching trial traces are returned, without parsing local files

3. **Scenario:** Local files remain the fallback
   - Given the chosen backend is unavailable
   - When the gate runs
   - Then local-file traces are complete enough to diagnose the run on their own

**Acceptance criteria:** AC-3.1, AC-3.2, AC-4.1, AC-4.2, AC-5.1, AC-5.2

**Out of scope:** The store's query language / UI — Phase B.

---

### US-3: REFLECT reads historical verdicts from the store

**Story:** As REFLECT (LEF), I want to read historical gate verdicts from the
same trace store instead of parsing report files, so that feedback closes the
loop on what the gate actually saw.

**Priority:** Must

**Independent test:** After a gate run, REFLECT's read path returns that
run's verdict and per-task results from the store with no file read.

**Functional requirements:** FR-6 (US-3), FR-7 (US-3), FR-12 (US-3)

**Acceptance scenarios**

1. **Scenario:** REFLECT queries verdicts, no file parsing
   - Given a completed gate run stored in the backend
   - When REFLECT asks for historical verdicts for a task
   - Then it receives verdicts and per-task results from the store

2. **Scenario:** Gate trace linked to its LEF cycle
   - Given LEF injects its cycle id and config version into a gate run
   - When the run trace is stored
   - Then the trace carries that cycle id and config version

3. **Scenario:** Gate and LEF share one backend by default
   - Given no separate-backend configuration
   - When gate and LEF both emit traces
   - Then both write to, and can query, the same store

**Acceptance criteria:** AC-6.1, AC-6.2, AC-7.1, AC-12.1, AC-12.2

**Out of scope:** REFLECT's feedback / diff logic itself (LEF, unchanged).

---

### US-4: Terry sets privacy, retention, and cost guardrails

**Story:** As Terry (approver / data owner), I want the backend's privacy,
retention, and cost behaviour decided in the spec, so that no prompt or
output text leaves the host by accident and history does not grow unbounded.

**Priority:** Must

**Independent test:** With defaults, a run's stored traces contain no full
prompt or output text; with retention set to a short period and time
advanced past it, expired traces are gone; each run reports its store size.

**Functional requirements:** FR-8 (US-4), FR-9 (US-4), FR-10 (US-4)

**Acceptance scenarios**

1. **Scenario:** Text excluded by default
   - Given the default configuration
   - When a gate run stores traces
   - Then no full prompt or output text is stored; only metadata and attributes are

2. **Scenario:** Text opt-in only
   - Given text inclusion explicitly enabled
   - When a gate run stores traces
   - Then prompt/output text is stored and the run records that it was enabled

3. **Scenario:** Retention enforced
   - Given a configured retention period and traces older than it
   - When expiry runs
   - Then only traces within the retention period remain

4. **Scenario:** Cost visible per run
   - Given a completed gate run
   - When its report is inspected
   - Then it states how much trace data the run stored (record count and/or size) and per-trial cost attributes

**Acceptance criteria:** AC-8.1, AC-8.2, AC-9.1, AC-9.2, AC-10.1, AC-10.2

**Out of scope:** Exact retention default value (open question Q1 for Terry);
pricing of a hosted option — (b) is self-hosted, so cost is storage, not a bill.

---

### US-5: Operator installs, configures, and disables the backend

**Story:** As an operator setting up the gate, I want one documented install
and config path for the chosen backend, with a disable switch and local-file
fallback, so that I can turn the backend on without code changes or risk.

**Priority:** Must

**Independent test:** Follow only the documented install/config path on a
fresh checkout; run the gate with the backend enabled, then disabled, and
confirm both complete with the exit contract unchanged and no required flags
added to existing invocations.

**Functional requirements:** FR-11 (US-5), FR-5 (US-5)

**Acceptance scenarios**

1. **Scenario:** Documented install and config path
   - Given the Phase B architecture solution for the approved option
   - When an operator follows it
   - Then the backend is running and the gate emits to it, using only configuration (endpoint, enable/disable)

2. **Scenario:** Disabled means local only
   - Given the backend is disabled in configuration
   - When the gate runs
   - Then no backend emission is attempted and local-file traces are complete

**Acceptance criteria:** AC-11.1, AC-11.2, AC-5.1

**Out of scope:** Package names, service manifests, container details — Phase B.

## 2. Functional requirements

Stable IDs. MoSCoW: Must except FR-7 (Should).

| ID | Requirement | Trace |
|---|---|---|
| FR-1 | Trace emission is non-blocking: backend latency, slowness, or failure never changes the gate verdict, exit code 0/1/2, or the number of trials run. | (US-1) |
| FR-2 | Graceful no-op when the backend is absent: traces are written as local files, the gate completes normally, and the report notes the fallback. | (US-1) |
| FR-3 | Each run produces one run trace containing one trace per task and per trial (in order, with timings and outcomes), plus baseline-compare and per-trial cost records, and run provenance (start time, git SHA, models, suite hash, N, seed-or-none). | (US-2) |
| FR-4 | Stored traces have a queryable read path: query by task, by run, and by time range, returning matching trial traces without parsing local files. | (US-2) |
| FR-5 | Local-file traces are always written and remain complete enough to diagnose a run on their own, whether or not a backend is configured, present, or failing. | (US-2), (US-5) |
| FR-6 | REFLECT/LEF can read historical gate verdicts and per-task results from the same store via the queryable read path, without parsing report or trace files. | (US-3) |
| FR-7 | When LEF injects its cycle id and config version into a gate run, the stored run trace carries both, linking cycle to gate run. | (US-3) |
| FR-8 | Privacy/data-residency: by default only metadata and attributes are stored — no full prompt or output text; text is stored only when explicitly enabled, and the run records whether text inclusion was on. The backend is self-hosted/local by default; no text leaves the host unless explicitly enabled. | (US-4) |
| FR-9 | Retention is configurable and enforced: traces older than the configured retention period expire; traces within it remain. The default value is an open question for Terry (Q1). | (US-4) |
| FR-10 | Cost visibility: each run reports the trace data it stored (record count and/or size) and retains per-trial cost attributes (tokens, LLM calls, latency, estimated $) in the store. | (US-4) |
| FR-11 | The chosen backend has one documented install/config path (Phase B deliverable) using only configuration — endpoint/address, enable/disable, text inclusion, retention — with no new required flags on existing `superApp gate` invocations. | (US-5) |
| FR-12 | Gate and LEF share one backend instance by default; a separate instance is possible only by explicit configuration. | (US-3) |

## 3. Acceptance criteria

Testable; verification method per AC: **test** (automated), **demo** (run it),
**inspection** (read the artifact).

| AC | Statement | Method |
|---|---|---|
| AC-1.1 | Backend slow/failing mid-run → every trial still grades; gate completes with its verdict's exit code; report notes the fallback. | test |
| AC-1.2 | Backend latency does not change the verdict or exit code versus the same run with the backend absent. | test |
| AC-2.1 | No backend reachable → local-file traces written; gate exits 0, 1, or 2 as its verdict requires. | test |
| AC-2.2 | Backend disabled in configuration → no emission attempted; local-file traces complete. | test |
| AC-3.1 | Stored run trace contains one trace per task and per trial, in order, with timings and outcomes. | test |
| AC-3.2 | Stored run trace contains baseline-compare and per-trial cost records and run provenance (time, SHA, models, suite hash, N, seed-or-none). | inspection |
| AC-4.1 | Query by task and time range returns only matching trial traces. | test |
| AC-4.2 | Querying a stored trial trace needs no local trace file read. | demo |
| AC-5.1 | Backend absent or failing → local-file traces alone suffice to diagnose the failed trial (steps, tool calls, LLM calls in order). | demo |
| AC-5.2 | Backend present → local-file traces are still written for the run. | test |
| AC-6.1 | REFLECT read path returns historical verdicts and per-task results for a task from the store. | test |
| AC-6.2 | REFLECT read path works after a run with no report/trace file parsing. | demo |
| AC-7.1 | LEF-injected cycle id + config version appear on the stored run trace. | test |
| AC-8.1 | Default configuration → stored traces contain no full prompt or output text. | test |
| AC-8.2 | Text inclusion enabled → prompt/output text stored and the run records text inclusion was on. | test |
| AC-9.1 | Traces older than the configured retention period expire; newer traces remain. | test |
| AC-9.2 | Retention is set by configuration only, without code change. | inspection |
| AC-10.1 | Run report states the trace data stored (record count and/or size). | inspection |
| AC-10.2 | Stored per-trial records retain cost attributes (tokens, LLM calls, latency, estimated $). | test |
| AC-11.1 | Phase B architecture solution names the install/config path for the approved option; following it enables emission with configuration only. | inspection |
| AC-11.2 | Existing `superApp gate` invocation with no new flags completes with no config change (backend off by default until configured). | demo |
| AC-12.1 | Default configuration → gate and LEF traces land in the same store. | test |
| AC-12.2 | Separate-backend configuration → gate and LEF traces land in different stores. | test |

## 4. Traceability (US → FR → AC)

| US | FRs | ACs |
|---|---|---|
| US-1 | FR-1, FR-2 | AC-1.1, AC-1.2, AC-2.1, AC-2.2 |
| US-2 | FR-3, FR-4, FR-5 | AC-3.1, AC-3.2, AC-4.1, AC-4.2, AC-5.1, AC-5.2 |
| US-3 | FR-6, FR-7, FR-12 | AC-6.1, AC-6.2, AC-7.1, AC-12.1, AC-12.2 |
| US-4 | FR-8, FR-9, FR-10 | AC-8.1, AC-8.2, AC-9.1, AC-9.2, AC-10.1, AC-10.2 |
| US-5 | FR-11, FR-5 | AC-11.1, AC-11.2, AC-5.1 |

Every FR traces to ≥1 US; every US has ≥1 FR; every AC maps to exactly one
FR group above. Counts: 5 US · 12 FR · 23 AC (AC-1.1 … AC-12.2, with
AC-5.1 shared by US-2 and US-5 by FR-5's dual trace).

## 5. AC → evidence mapping (REVIEW PROTOCOL v1.1 rule B)

Each Phase 2 acceptance criterion maps to a named test or evidence artifact.
Phase B names the exact files; these are the required artifact names, none
deferred to build/verify without a name:

| AC | Evidence artifact (Phase B names the file; this name is the contract) |
|---|---|
| AC-1.1, AC-1.2 | `tests/test_eywa421.py` — `test_backend_failure_mid_run_keeps_verdict`, `test_backend_latency_does_not_change_exit_code` |
| AC-2.1, AC-2.2 | `tests/test_eywa421.py` — `test_no_backend_writes_local_traces`, `test_disabled_backend_no_emission` |
| AC-3.1, AC-3.2 | `tests/test_eywa421.py` — `test_run_trace_hierarchy_and_provenance`; `docs/sdlc/EYWA-421-architecture-solution.md` (inspection) |
| AC-4.1, AC-4.2 | `tests/test_eywa421.py` — `test_query_by_task_and_time`; demo record in Phase B handoff comment |
| AC-5.1, AC-5.2 | `tests/test_eywa421.py` — `test_local_traces_complete_without_backend`, `test_local_traces_written_with_backend`; demo record |
| AC-6.1, AC-6.2 | `tests/test_eywa421.py` — `test_reflect_reads_verdicts_from_store`; demo record |
| AC-7.1 | `tests/test_eywa421.py` — `test_cycle_id_and_config_version_on_run_trace` |
| AC-8.1, AC-8.2 | `tests/test_eywa421.py` — `test_no_text_by_default`, `test_text_opt_in_recorded` |
| AC-9.1, AC-9.2 | `tests/test_eywa421.py` — `test_retention_expiry`; `docs/sdlc/EYWA-421-architecture-solution.md` (inspection) |
| AC-10.1, AC-10.2 | `docs/sdlc/EYWA-421-architecture-solution.md` (inspection); `tests/test_eywa421.py` — `test_per_trial_cost_attributes_stored` |
| AC-11.1, AC-11.2 | `docs/sdlc/EYWA-421-architecture-solution.md` (inspection); demo record |
| AC-12.1, AC-12.2 | `tests/test_eywa421.py` — `test_shared_backend_default`, `test_separate_backend_config` |

## 6. Constraints

- Existing exit contract 0/1/2 and N bounds 5–10 (default 7) are a public
  contract consumed by CI and LEF (FR-1, FR-2).
- Gate runs use fixed task inputs only — no LLM data generation (existing
  `add-eval-gate` behaviour).
- The gate must work offline with no trace backend running (FR-2).
- Python 3.12+; the existing Wilson-CI gate stays the spine.
- No new core dependency until Terry approves option (b) or (c); option (a)
  adds none.

## 7. Assumptions

- A-1. The `phoenix-gate-integration.mmd` span shapes (gate.run →
  task.{name} → trial.{i}, baseline.compare, cost.trial) describe the trace
  content Phase 2 must preserve; their mechanism is Phase B.
- A-2. LEF and the gate share the same OTel emission idea (diagram), so one
  shared store is feasible; FR-12 records it as a default, not a lock-in.
- A-3. Self-hosted Phoenix means no hosted billing; "cost" is storage and
  compute on the operator's own infrastructure.
- A-4. The existing test suite (108 passed at `c246a08`, EYWA-420) remains
  the regression baseline for Phase B.
