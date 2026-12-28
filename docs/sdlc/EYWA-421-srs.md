# EYWA-421 — SRS: Phase 2 trace backend decision (local-file vs Phoenix/OTel)

**Phase:** A — SRS (WHAT, technology-agnostic). No architecture detail here;
exporters, collector, store internals, and install mechanics are Phase B.
**Derives from:** OpenSpec change `openspec/changes/eywa-421-trace-backend/`
(`proposal.md` + `specs/trace-backend/spec.md`) — identical US/FR/AC IDs.
**Sources (read):** issue EYWA-421; `docs/diagrams/phoenix-gate-integration.mmd`;
EYWA-420 / ADR-022 (EYWA-418 gate ruling, head `c246a08`); EYWA-418 SRS
(`docs/sdlc/EYWA-418-srs.md` on `agent/enterprise-architect/eywa-418`,
FR-13–FR-15 trial traces); `src/cli.py` (`superApp gate`), `src/pipeline.py`
(`run_gate`). `openspec` CLI not on PATH — change hand-authored in the
existing layout; `openspec validate eywa-421-trace-backend` pending CLI.
**Counts:** 5 user stories · 12 functional requirements (11 Must, 1 Should) ·
23 acceptance criteria. Every FR traces to a US; every US has ≥1 FR.

## 1. Purpose, scope, stakeholders

**Purpose.** Decide, before any build, where Phase 2 gate traces live and
how they are read back: keep them as local files only, emit them to a
self-hosted Phoenix store via OTel with a queryable read path shared with
LEF, or choose another store — with the guardrails (sync/async, no-op when
absent, retention, cost, privacy/data-residency, LEF sharing) fixed in the
spec, not discovered during build. Phases 0–1 shipped local traces only
(EYWA-418); this is the decision that unblocks Phase B.

**Scope.** The Phase 2 trace backend decision and its behaviour only. The
gate remains a scripted, curated-suite, N-trial gate with a Wilson-95% CI
and exit 0/1/2 contract. Building the backend, merging PR #2 for EYWA-418,
and `superApp ab` are out of scope.

**Stakeholders.** Terry (approver / only gate to Phase B; picks option
(a)/(b)/(c) and open questions Q1–Q3); CI operator (exit contract, non-
blocking emission); developer investigating a regression (queryable history);
REFLECT / LEF (historical verdicts, cross-project linking); QA Engineer
(AC coverage); Chief Engineer (buildability, Phase B); Legal Counsel /
AI Safety & Compliance Architect (advisory: data, privacy, compliance flags).

## 2. User stories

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

## 3. Functional requirements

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

## 4. Acceptance criteria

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

**Traceability (US → FR → AC):** US-1 → FR-1, FR-2 → AC-1.1, AC-1.2,
AC-2.1, AC-2.2 · US-2 → FR-3, FR-4, FR-5 → AC-3.1, AC-3.2, AC-4.1,
AC-4.2, AC-5.1, AC-5.2 · US-3 → FR-6, FR-7, FR-12 → AC-6.1, AC-6.2,
AC-7.1, AC-12.1, AC-12.2 · US-4 → FR-8, FR-9, FR-10 → AC-8.1, AC-8.2,
AC-9.1, AC-9.2, AC-10.1, AC-10.2 · US-5 → FR-11, FR-5 → AC-11.1,
AC-11.2, AC-5.1. Every FR traces to ≥1 US; every US has ≥1 FR.

**AC → evidence mapping (REVIEW PROTOCOL v1.1 rule B).** Every AC maps to
a named test or evidence artifact (Phase B names the exact files; these
names are the contract — no AC is deferred without one):

- AC-1.1, AC-1.2 → `tests/test_eywa421.py` — `test_backend_failure_mid_run_keeps_verdict`, `test_backend_latency_does_not_change_exit_code`
- AC-2.1, AC-2.2 → `tests/test_eywa421.py` — `test_no_backend_writes_local_traces`, `test_disabled_backend_no_emission`
- AC-3.1, AC-3.2 → `tests/test_eywa421.py` — `test_run_trace_hierarchy_and_provenance`; `docs/sdlc/EYWA-421-architecture-solution.md` (inspection)
- AC-4.1, AC-4.2 → `tests/test_eywa421.py` — `test_query_by_task_and_time`; demo record in Phase B handoff comment
- AC-5.1, AC-5.2 → `tests/test_eywa421.py` — `test_local_traces_complete_without_backend`, `test_local_traces_written_with_backend`; demo record
- AC-6.1, AC-6.2 → `tests/test_eywa421.py` — `test_reflect_reads_verdicts_from_store`; demo record
- AC-7.1 → `tests/test_eywa421.py` — `test_cycle_id_and_config_version_on_run_trace`
- AC-8.1, AC-8.2 → `tests/test_eywa421.py` — `test_no_text_by_default`, `test_text_opt_in_recorded`
- AC-9.1, AC-9.2 → `tests/test_eywa421.py` — `test_retention_expiry`; `docs/sdlc/EYWA-421-architecture-solution.md` (inspection)
- AC-10.1, AC-10.2 → `docs/sdlc/EYWA-421-architecture-solution.md` (inspection); `tests/test_eywa421.py` — `test_per_trial_cost_attributes_stored`
- AC-11.1, AC-11.2 → `docs/sdlc/EYWA-421-architecture-solution.md` (inspection); demo record
- AC-12.1, AC-12.2 → `tests/test_eywa421.py` — `test_shared_backend_default`, `test_separate_backend_config`

## 5. Non-functional requirements

- **NFR-1 Performance.** Emission adds no extra trials and no extra
  target-app runs; backend latency never changes the verdict or exit code
  (FR-1, AC-1.2). Any emission overhead is measured and reported in Phase B,
  not assumed here.
- **NFR-2 Reliability.** The gate completes all N trials per task unless an
  infra error stops it, with the backend present, slow, failing, or absent
  (FR-1, FR-2, AC-1.1, AC-2.1). Local-file traces are the always-available
  record (FR-5).
- **NFR-3 Security / privacy.** Default storage is metadata and attributes
  only; full prompt/output text is opt-in and recorded when on (FR-8,
  AC-8.1, AC-8.2). The backend is self-hosted/local by default (sovereignty
  by design); no text leaves the host unless explicitly enabled. Form values
  typed during trials are treated as trial data under the run's output
  directory, as in EYWA-418.
- **NFR-4 Accessibility / usability.** The queryable read path returns the
  same information local files carry, so a failed trial is diagnosable from
  the store or from files (FR-4, FR-5, AC-4.1, AC-5.1). No new UI is
  specified in this phase.
- **NFR-5 Compliance.** Licence, data-residency, and retention-default
  questions are flagged for Legal / AI Safety & Compliance review and
  Terry's gate (FR-8, FR-9, Q1); no compliance claim is made until then.
- **NFR-6 Compatibility.** Existing report consumers and the LEF `superApp`
  invocation surface are unaffected: report additions are additive fields,
  no existing field renamed or removed, no new required flags (FR-11,
  AC-11.2).

## 6. Success criteria

Measurable, technology-agnostic:

1. A gate run exits 0/1/2 exactly as its verdict requires with the backend
   absent, slow, or failing — 100% of runs (AC-1.1, AC-1.2, AC-2.1).
2. Every stored run trace accounts for every task and every trial, plus
   baseline-compare and cost records (AC-3.1, AC-3.2).
3. A failing trial is retrievable by task and time from the store without
   parsing local files (AC-4.1, AC-4.2), and REFLECT reads verdicts from
   the store with no file parsing (AC-6.1, AC-6.2).
4. Default traces contain zero full prompt/output text; retention expiry
   removes exactly the traces older than the configured period (AC-8.1,
   AC-9.1).
5. Local-file traces alone diagnose a failed trial when the backend is
   absent (AC-5.1), and the existing `pytest` suite stays green (baseline:
   108 passed at `c246a08`, EYWA-420).

## 7. Data / entities (conceptual only)

No schema, types, or storage choices here — those are Phase B.

- **GateRun** — one `superApp gate` invocation; has a provenance identity
  (time, revision, models, suite hash, N, seed) and an overall verdict.
  Produces one **RunTrace** (FR-3).
- **RunTrace** — the stored record of one GateRun: one trace per task and
  per trial, baseline-compare and per-trial cost records, and provenance
  (FR-3). May carry a LEF cycle id and config version (FR-7).
- **TaskTrace / TrialTrace** — ordered steps, tool calls, and LLM calls
  for one task / one trial, with timings and outcomes (FR-3, FR-5).
- **TraceStore** — the queryable backend holding RunTraces; shared by gate
  and LEF by default (FR-12); subject to retention (FR-9) and text
  inclusion rules (FR-8).
- **LocalTraceFile** — the always-written local-file record of a run,
  complete enough to diagnose on its own (FR-2, FR-5).
- **CostRecord** — measured usage, latency, step count, and estimated cost
  for one trial (FR-10; EYWA-418 cost tracking).

```mermaid title="Phase 2 trace entities (conceptual)"
erDiagram
  GATE_RUN ||--|| RUN_TRACE : "produces"
  RUN_TRACE ||--o{ TASK_TRACE : "contains"
  TASK_TRACE ||--o{ TRIAL_TRACE : "contains"
  GATE_RUN ||--o{ COST_RECORD : "measures"
  RUN_TRACE --> TRACE_STORE : "stored in"
  GATE_RUN ||--|| LOCAL_TRACE_FILE : "also writes"
```

*Figure 1 — Conceptual entities. Covers FR-3, FR-5, FR-7, FR-9, FR-10, FR-12.*

## 8. Interfaces (requirement level only)

- **Gate command interface.** Existing invocation unchanged (FR-11,
  AC-11.2); emission is enabled/configured through configuration, not new
  required flags.
- **Backend configuration interface.** Endpoint/address, enable/disable,
  text inclusion, and retention are configuration-only (FR-8, FR-9, FR-11).
  Names and file format are Phase B decisions.
- **Query interface.** Read traces by task, by run, and by time range;
  return matching trial traces and historical verdicts (FR-4, FR-6). Query
  language and transport are Phase B decisions.
- **LEF injection interface.** When LEF injects its cycle id and config
  version, the run trace carries both (FR-7). Injection mechanism is Phase B.
- **Report interface.** Machine and human reports gain additive fields:
  backend fallback note, stored-data count/size, text-inclusion state
  (FR-2, FR-8, FR-10). No existing field is renamed or removed (NFR-6).

## 9. Scope

**In scope:** FR-1–FR-12 as above — the Phase 2 backend decision
((a) local-file only, (b) Phoenix via OTel self-hosted, or (c) other),
non-blocking emission, queryable read path, REFLECT/LEF sharing,
privacy/retention/cost guardrails, install/config path, local-file fallback.

**Explicitly out:** building the backend (Phase B); merging PR #2 for
EYWA-418; `superApp ab` / A/B; agent-mode (OpenHands) traces; online /
production monitoring; the store's UI and query language; pricing a hosted
option; LEF's REFLECT feedback logic.

## 10. Constraints and assumptions

**Constraints**

- C-1. Existing exit contract 0/1/2 and N bounds 5–10 (default 7) are a
  public contract consumed by CI and LEF (FR-1, FR-2).
- C-2. Gate runs use fixed task inputs only — no LLM data generation in gate
  mode (existing `add-eval-gate` behaviour).
- C-3. The gate must work offline with no trace backend running (FR-2).
- C-4. No new core dependency is assumed until Terry approves (b) or (c);
  option (a) adds none (FR-11, FR-12).
- C-5. Python 3.12+; the existing Wilson-CI gate stays the spine.
- C-6. EYWA-418 Phases 0–1 behaviour (local traces, provenance, exit
  contract) is already shipped and must be preserved.

**Assumptions**

- A-1. The `phoenix-gate-integration.mmd` span shapes (`gate.run` →
  `task.{name}` → `trial.{i}`, `baseline.compare`, `cost.trial`) describe
  the trace content Phase 2 must preserve; their mechanism is Phase B.
- A-2. LEF and the gate share the same emission idea (diagram), so one
  shared store is feasible; FR-12 records it as a default, not a lock-in.
- A-3. Self-hosted Phoenix means no hosted billing; "cost" is storage and
  compute on the operator's own infrastructure.
- A-4. The existing test suite (108 passed at `c246a08`, EYWA-420) remains
  the regression baseline for Phase B.
- A-5. dt-kb was unavailable at spec time (same as ADR-022 / EYWA-418), so
  no KB citation is claimed here; Terry's gate gathers one (Q3).

**Open questions for Terry (flagged, not guessed)**

- Q1. Retention default value (FR-9): what period should traces keep by
  default? The mechanism is specified; the number is Terry's.
- Q2. Confirm the defaults: text excluded by default (FR-8) and one shared
  backend for gate + LEF (FR-12). Reply "approved with changes" to flip either.
- Q3. Points for this card (proposed: 8 — see Part 1) and a dt-kb citation
  for the gate, per the issue acceptance criteria.

## 11. Diagrams (WHAT level only)

```mermaid title="Trace flow: gate, store, REFLECT"
flowchart LR
  CI["CI operator"] -->|"superApp gate"| GATE["Gate run"]
  GATE -->|"emits run trace (non-blocking)"| STORE["Trace store (shared, queryable)"]
  GATE -->|"always writes"| LOCAL["Local trace files"]
  LEF["LEF / REFLECT"] -->|"injects cycle id + config version"| GATE
  LEF -->|"reads historical verdicts"| STORE
  DEV["Developer"] -->|"queries by task / time"| STORE
  DEV -->|"fallback: reads"| LOCAL
  TERRY["Terry (approver)"] -->|"picks (a)/(b)/(c) + Q1–Q3"| GATE
```

*Figure 2 — Actors and trace flow. Covers FR-1, FR-2, FR-4, FR-5, FR-6,
FR-7, FR-12.*

```mermaid title="Backend present or absent: same gate verdict"
flowchart TD
  RUN["Gate run (N trials per task)"] --> EMIT["Emit traces"]
  EMIT --> PRESENT{"Backend present?"}
  PRESENT -->|"yes"| STORE_OK["Store run trace + query path"]
  PRESENT -->|"no / slow / failing"| LOCAL_ONLY["Local-file traces only"]
  STORE_OK --> VERDICT["Exit 0 / 1 / 2 by verdict"]
  LOCAL_ONLY --> VERDICT
  STORE_OK --> LOCAL_TOO["Local-file traces still written"]
  LOCAL_TOO --> VERDICT
```

*Figure 3 — Fallback behaviour. Covers FR-1, FR-2, FR-5, AC-1.1, AC-2.1,
AC-5.2.*
