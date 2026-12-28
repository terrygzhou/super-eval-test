# EYWA-418 — SRS: Gate fidelity and trial traceability (Phases 0–1)

**Phase:** A — SRS (WHAT, technology-agnostic). No architecture detail here;
libraries, exporters, and module layout are Phase B decisions.
**Sources (read):** `docs/evaluation-review-and-roadmap.md` (prior review,
commit `bb1cc8d`); `openspec/changes/add-eval-gate/` (existing gate specs);
`src/pipeline.py`, `src/graders.py`, `src/stat_gate.py`, `src/cost_tracker.py`.
**Counts:** 8 user stories · 18 functional requirements (17 Must, 1 Should) ·
36 acceptance criteria. Every FR traces to a US; every US has ≥1 FR.

## 1. Purpose, scope, stakeholders

**Purpose.** Make the existing `superApp gate` verdict trustworthy and its
failures diagnosable: declare how graders combine, measure cost/latency from
real responses, attribute every report to a model, suite, and revision, show
added/removed tasks in baseline diffs, parse judge verdicts robustly, and keep
an ordered trace per trial that survives a missing tracing backend.

**Scope.** Phases 0 (fidelity) and 1 (traceability) of the roadmap only.
The gate remains a scripted, curated-suite, N-trial gate with a Wilson-95% CI
and exit 0/1/2 contract.

**Stakeholders.** Terry (approver / only gate to Phase B); CI operator (exit
contract); developer investigating a regression (traces, provenance);
QA Engineer (AC coverage); Chief Engineer (buildability, Phase B);
Legal Counsel / AI Safety & Compliance Architect (advisory: data, privacy,
compliance flags — see NFR-3).

## 2. User stories

### US-1: Declared grader aggregation

**Story:** As a CI operator, I want each task to declare how its graders combine so that a gate verdict does not depend on which grader happens to run last.

**Priority:** Must

**Independent test:** A task with a failing scripted grader and a passing judge, declared `all`, records a failed trial and keeps both grader results.

**Functional requirements:** FR-1 (US-1), FR-2 (US-1)

**Acceptance scenarios**

1. **Scenario:** Last-wins fixed
   - Given a task declaring `all` with scripted fail and judge pass
   - When the gate grades the trial
   - Then the trial is failed and both grader results appear in the report

2. **Scenario:** Undeclared rule
   - Given a multi-grader task with no aggregation rule
   - When the gate grades a trial
   - Then the trial passes only if every grader passes

3. **Scenario:** Invalid rule
   - Given a task declaring `weighted` without weights
   - When the gate loads the suite
   - Then the gate exits 2 naming the task, before any trial

**Acceptance criteria:** AC-1.1, AC-1.2, AC-1.3, AC-2.1, AC-2.2

**Out of scope:** New grader types (Phase 2).

---

### US-2: Measured cost and latency

**Story:** As a developer, I want gate cost and latency measured from the actual judge responses and step executions so that cost and speed comparisons between runs are real, not estimated from constants.

**Priority:** Must

**Independent test:** A stubbed judge returning known usage produces a trial record with exactly that usage, and a 4-step trial records 4 tool calls.

**Functional requirements:** FR-3 (US-2), FR-4 (US-2), FR-5 (US-2), FR-6 (US-2)

**Acceptance scenarios**

1. **Scenario:** Real judge usage
   - Given a judge response reporting 120 tokens in / 30 out
   - When the trial is graded
   - Then the recorded usage is 120 / 30

2. **Scenario:** Missing usage
   - Given a judge response with no usage information
   - When the trial is graded
   - Then usage is recorded as unavailable and the run completes

3. **Scenario:** Latency distribution
   - Given N trials with differing latencies
   - When the run completes
   - Then the report carries per-trial latencies and p50/p95

**Acceptance criteria:** AC-3.1, AC-3.2, AC-4.1, AC-4.2, AC-5.1, AC-6.1, AC-6.2

**Out of scope:** Pricing rate-table design (existing behaviour, Phase B).

---

### US-3: Report provenance

**Story:** As a developer comparing two gate reports, I want each report to state when it ran, on which revision, with which models, and against which suite so that a baseline can be reproduced and attributed.

**Priority:** Must

**Independent test:** Run the gate and inspect the report's provenance block for start time, git SHA, model, judge model, suite hash, N, and seed-or-none.

**Functional requirements:** FR-7 (US-3), FR-8 (US-3)

**Acceptance scenarios**

1. **Scenario:** Provenance present
   - Given a completed gate run
   - When the report is inspected
   - Then it identifies start time, git SHA, model, judge model, suite hash, N, and seed-or-none

2. **Scenario:** Suite changed since baseline
   - Given a stored baseline for an older suite hash
   - When a baseline save is attempted without allowing a suite change
   - Then the save is rejected and the stored baseline is unchanged

**Acceptance criteria:** AC-7.1, AC-7.2, AC-8.1, AC-8.2

**Out of scope:** Where provenance is stored beyond the report (Phase B).

---

### US-4: Symmetric baseline diff

**Story:** As a CI operator, I want baseline comparison to show tasks that were added or removed as well as regressed or improved so that a task disappearing from the suite cannot hide a regression.

**Priority:** Must

**Independent test:** Compare a current suite missing one baseline task and adding another; the report lists one removed and one added task, and the overall verdict follows only the remaining tasks.

**Functional requirements:** FR-9 (US-4), FR-10 (US-4)

**Acceptance scenarios**

1. **Scenario:** Removed task visible
   - Given a baseline task absent from the current suite
   - When the comparison runs
   - Then the report lists it as removed

2. **Scenario:** New task flagged
   - Given a current task absent from the baseline
   - When the comparison runs
   - Then it is listed as added (established), with no regressed/improved verdict

**Acceptance criteria:** AC-9.1, AC-9.2, AC-10.1, AC-10.2

**Out of scope:** Re-scoring removed tasks against the current target.

---

### US-5: Robust judge verdicts

**Story:** As a developer, I want judge verdicts parsed from prose or code fences and judge problems distinguished from app failures so that a chatty or unavailable judge does not look like a failing application.

**Priority:** Must

**Independent test:** Feed the judge grader a fenced JSON verdict and a prose-only response; the first grades normally, the second is recorded as a parse miss, and both complete the run.

**Functional requirements:** FR-11 (US-5), FR-12 (US-5)

**Acceptance scenarios**

1. **Scenario:** Fenced verdict parses
   - Given a judge response with JSON inside a code fence, surrounded by prose
   - When the trial is graded
   - Then the verdict is applied and parse success is recorded

2. **Scenario:** Unparseable is not a fail
   - Given a judge response with no JSON object
   - When the trial is graded
   - Then the judge result is marked unparseable, distinct from a judged fail

3. **Scenario:** Judge unavailable
   - Given a configured judge endpoint that does not respond
   - When the run completes
   - Then the report shows the judge as unavailable and trials grade by the remaining graders

**Acceptance criteria:** AC-11.1, AC-11.2, AC-12.1, AC-12.2

**Out of scope:** Judge calibration against human labels (Phase 2).

---

### US-6: Trial traces

**Story:** As a developer investigating a failed trial, I want an ordered trace of its steps, tool calls, and LLM calls with timings so that I can diagnose a failure without re-running the gate blind.

**Priority:** Must

**Independent test:** Run a gate against a stub target with no tracing backend; the failed trial's local trace lists steps, tool calls, and LLM calls in order, and the gate still exits 0/1/2.

**Functional requirements:** FR-13 (US-6), FR-14 (US-6), FR-15 (US-6)

**Acceptance scenarios**

1. **Scenario:** Failed trial traceable after the run
   - Given a failed trial in a completed run
   - When the developer opens its trace
   - Then steps, tool calls, and LLM calls appear in order with timings and outcomes

2. **Scenario:** No backend, gate still gates
   - Given no tracing backend is reachable
   - When the gate runs
   - Then traces are written as local files and the gate exits 0, 1, or 2 as its verdict requires

3. **Scenario:** Artifacts linked
   - Given a trial that captured a screenshot
   - When the trial record is inspected
   - Then the artifact is linked by trial id

**Acceptance criteria:** AC-13.1, AC-13.2, AC-14.1, AC-14.2, AC-15.1, AC-15.2

**Out of scope:** Choosing the tracing backend (Phase B); trace retention policy.

---

### US-7: Optional log correlation in the gate

**Story:** As a developer, I want server-log errors correlated into gate trials when I enable it so that a passing form flow can still be seen to have produced a server-side error.

**Priority:** Should

**Independent test:** Run the gate with log correlation enabled against a target whose log has an error pattern; the trial record shows the correlated error. Run it disabled; behaviour is unchanged.

**Functional requirements:** FR-16 (US-7)

**Acceptance scenarios**

1. **Scenario:** Enabled correlation
   - Given log correlation enabled and a trial whose server log contains an error pattern
   - When the trial completes
   - Then the trial record shows the correlated log error

2. **Scenario:** Default unchanged
   - Given log correlation not enabled
   - When the gate runs
   - Then no correlation is attempted and the exit contract is unchanged

**Acceptance criteria:** AC-16.1, AC-16.2

**Out of scope:** Log-based grading rules (Phase 2 `log` grader).

---

### US-8: Existing gate contract preserved

**Story:** As a CI operator, I want the exit codes, trial bounds, and the other `superApp` commands unchanged so that existing CI invocations keep working without configuration changes.

**Priority:** Must

**Independent test:** Run pass, regression, and infra-error gates and confirm exits 0/1/2; run `run`, `analyze`, and `generate` and confirm unchanged behaviour.

**Functional requirements:** FR-17 (US-8), FR-18 (US-8)

**Acceptance scenarios**

1. **Scenario:** Exit codes unchanged
   - Given a passing, a regressing, and an infra-error gate run
   - When each completes
   - Then they exit 0, 1, and 2 respectively

2. **Scenario:** Existing CI invocation unchanged
   - Given an existing `superApp gate` invocation with no new flags
   - When it runs after this change
   - Then it completes with no configuration change

**Acceptance criteria:** AC-17.1, AC-17.2, AC-18.1, AC-18.2

**Out of scope:** New commands (e.g. `superApp ab`, Phase 3).

## 3. Functional requirements

Stable IDs. MoSCoW: Must except FR-16 (Should).

| ID | Requirement | Trace |
|---|---|---|
| FR-1 | Task declares grader aggregation: `all` / `any` / `weighted` (with declared weights). Undeclared → `all`. Unknown rule or `weighted` without valid weights → infra error (exit 2) before trials. | (US-1) |
| FR-2 | Every grader's result for a trial is retained in the report, keyed by grader; no grader overwrites another. | (US-1) |
| FR-3 | Judge tokens come from the judge response's usage information; missing usage is recorded as unavailable, never invented. | (US-2) |
| FR-4 | Each trial records its own latency and cost; the report summarises latency with p50 and p95 alongside the total. | (US-2) |
| FR-5 | A trial's tool-call count is the number of steps actually executed for that trial. | (US-2) |
| FR-6 | A task may declare `max_cost_usd`; an over-limit trial is flagged in the report without changing its pass/fail. | (US-2) |
| FR-7 | Every gate report carries provenance: start time, git SHA, model under test, judge model (or "none"), suite hash, N, seed (or "none"). | (US-3) |
| FR-8 | A baseline save is rejected when the suite hash differs from the stored baseline's, unless the operator explicitly allows a suite change; a rejected save leaves the baseline untouched. | (US-3) |
| FR-9 | Baseline comparison reports the union of current and baseline tasks: added, removed, regressed, improved, unchanged. | (US-4) |
| FR-10 | Overall verdict unchanged: no baseline → established; any regressed → FAIL; otherwise PASS. Added/removed tasks alone do not change it. | (US-4) |
| FR-11 | The judge grader extracts the first JSON object from the response, including inside prose or a code fence; parse success is recorded per trial. | (US-5) |
| FR-12 | Unparseable judge response, judged fail, and judge-unavailable are three distinguishable outcomes; a judge-unavailable run is distinguishable from a scripted-only run. | (US-5) |
| FR-13 | Each trial produces an ordered trace of steps, tool calls, and LLM calls with timings and outcomes, inspectable without re-running the gate. | (US-6) |
| FR-14 | With no tracing backend reachable, traces are written as local files and the gate still completes with its normal exit code. | (US-6) |
| FR-15 | Trial artifacts (e.g. screenshots, saved page state) are linked to their trial by trial id in the trace and report. | (US-6) |
| FR-16 | Optional log correlation: when enabled, server-log error patterns during a trial are correlated into its record; off by default, exit contract unchanged either way. | (US-7) |
| FR-17 | Exit contract preserved: 0 pass/established, 1 significant regression (fail-on-regression active), 2 infra error; N bounded 5–10, default 7; missing/empty suite fails fast with exit 2. | (US-8) |
| FR-18 | `run`, `analyze`, `generate`, and agent mode behave as before; no new required flags anywhere. | (US-8) |

## 4. Acceptance criteria

Testable; verification method per AC: **test** (automated), **demo** (run it),
**inspection** (read the artifact).

| AC | Statement | Method |
|---|---|---|
| AC-1.1 | `all` + scripted fail + judge pass → trial failed; both grader results shown. | test |
| AC-1.2 | Undeclared rule with two graders → trial passes only if every grader passes. | test |
| AC-1.3 | `weighted` without weights → exit 2 naming the task, no trials graded. | test |
| AC-2.1 | Multi-grader trial record holds one entry per grader (pass/fail, score, detail). | test |
| AC-2.2 | Single-grader trial record shows that grader; combined verdict equals it. | test |
| AC-3.1 | Recorded judge tokens equal the response usage (e.g. 120/30), not a constant. | test |
| AC-3.2 | Response with no usage → usage marked unavailable; run completes and grades. | test |
| AC-4.1 | Report contains per-trial latencies and p50/p95 aggregates. | test |
| AC-4.2 | Each trial record carries its estimated cost under a configured rate table. | test |
| AC-5.1 | A 4-step trial records tool-call count 4 regardless of N. | test |
| AC-6.1 | Over-`max_cost_usd` passing trial is flagged and still counts passed. | test |
| AC-6.2 | Task without `max_cost_usd` → no cost-limit flags. | test |
| AC-7.1 | Report contains start time, git SHA, model, judge model, suite hash, N, seed-or-none. | inspection |
| AC-7.2 | Scripted-only run → provenance judge-model field reads "none". | inspection |
| AC-8.1 | Suite-hash mismatch, no allow flag → save rejected naming both hashes; baseline unchanged. | test |
| AC-8.2 | Suite-hash mismatch with allow flag → new baseline saved with the new hash. | test |
| AC-9.1 | Baseline-only task listed as removed, not dropped. | test |
| AC-9.2 | Current-only task listed as added (established), no regressed/improved verdict. | test |
| AC-10.1 | Removal alone, no regression → overall PASS (or established with no baseline). | test |
| AC-10.2 | One task with CI-indicated regression → overall FAIL. | test |
| AC-11.1 | Fenced JSON with surrounding prose parses; parse success recorded. | test |
| AC-11.2 | Prose-only judge response → parse failure recorded; remaining trials complete. | test |
| AC-12.1 | Unparseable judge result marked unparseable, distinct from a parsed fail. | test |
| AC-12.2 | Judge down → report shows judge unavailable; trials grade by remaining graders. | demo |
| AC-13.1 | Failed trial's trace lists steps, tool calls, LLM calls in order with timings, inspectable after the run. | demo |
| AC-13.2 | Trace records each step's outcome individually (passed and failed steps). | test |
| AC-14.1 | No backend → local-file traces; gate exits 0/1/2 as its verdict requires. | test |
| AC-14.2 | Backend stops mid-run → trials still grade; gate completes; report notes the fallback. | demo |
| AC-15.1 | Screenshot captured by a trial is linked by trial id. | inspection |
| AC-15.2 | Trial with no artifacts shows no artifact links. | test |
| AC-16.1 | Enabled + log error pattern → trial record shows the correlated error. | test |
| AC-16.2 | Disabled → no correlation attempted; exit 0/1/2 unchanged. | test |
| AC-17.1 | Pass / regression / infra-error runs exit 0 / 1 / 2. | test |
| AC-17.2 | N outside 5–10 → exit 2; N omitted → 7 trials per task. | test |
| AC-18.1 | `run`, `analyze`, `generate` behave as before. | demo |
| AC-18.2 | Existing `superApp gate` invocation with no new flags completes with no config change. | demo |

## 5. Non-functional requirements

- **NFR-1 Performance.** Trace and cost recording add no extra trials and no
  extra target-app runs; the gate's trial count and target interaction stay as
  today. p50/p95 must be computed from recorded trials, not re-measured.
- **NFR-2 Reliability.** Trace export, judge parsing, and log correlation
  never fail the gate: a missing backend or judge degrades the report, not the
  exit code (FR-14, FR-12, AC-14.2). A run must complete all N trials per task
  unless an infra error stops it.
- **NFR-3 Security / privacy.** Judge transcripts and traces may contain form
  values typed during trials; they are treated as trial data, written under the
  run's output directory, and no new external service is assumed until Phase B
  decides the tracing backend (self-hosted, private-first per the roadmap).
  PII handling of production data is out of scope — the gate uses curated
  fixed inputs, not live traffic.
- **NFR-4 Accessibility / usability.** Machine report (JSON) and human report
  (Markdown) must both carry the new fields (per-grader results, provenance,
  percentiles, trace links); a failed trial must be diagnosable from the
  report plus its trace without re-running.
- **NFR-5 Compliance.** No compliance claims are made in this phase; any
  one-way-door or legal flag (tracing backend licence, data residency) is
  surfaced by the advisory reviews for Terry, not decided here.
- **NFR-6 Compatibility.** Existing report consumers and the LEF `superApp`
  invocation surface are unaffected (FR-17, FR-18). Report additions are
  additive fields, not renames.

## 6. Success criteria

Measurable, technology-agnostic:

1. A multi-grader task's verdict follows its declared rule in 100% of trials
   (AC-1.1–AC-2.2).
2. Recorded judge tokens match response usage in 100% of judged trials where
   usage is present (AC-3.1).
3. Every gate report contains a complete provenance block (AC-7.1).
4. Every baseline diff accounts for every task in the union of suites
   (AC-9.1, AC-9.2).
5. A failed trial can be opened as a trace after the run with no re-run
   (AC-13.1), and the gate passes with no tracing backend (AC-14.1).
6. Existing `pytest` suite stays green and exit codes 0/1/2 are unchanged
   (AC-17.1, AC-18.1) — baseline evidence: 57 passed at `bb1cc8d`.

## 7. Data / entities (conceptual only)

No schema, types, or storage choices here — those are Phase B.

- **GateRun** — one `superApp gate` invocation; has a provenance identity
  (time, revision, models, suite hash, N, seed) and an overall verdict.
- **Task** — a curated, fixed-input test case with declared graders and an
  aggregation rule (FR-1); may declare a cost limit (FR-6).
- **Trial** — one execution of a Task; has a verdict, a trace, per-grader
  results, and a cost/latency record.
- **GraderResult** — one grader's verdict for one trial; retained, never
  overwritten (FR-2).
- **CostRecord** — measured usage, latency, step count, and estimated cost
  for one trial (FR-3–FR-5).
- **Trace** — ordered steps, tool calls, and LLM calls for one trial, with
  timings and outcomes (FR-13); may link Artifacts by trial id (FR-15).
- **Baseline** — a stored previous GateRun summary keyed by suite hash
  (FR-8); compared symmetrically (FR-9).
- **Artifact** — something captured during a trial (e.g. screenshot, saved
  page state), linked by trial id (FR-15).

```mermaid title="Gate run conceptual entities"
erDiagram
  GATE_RUN ||--o{ TASK : "runs"
  TASK ||--o{ TRIAL : "executes"
  TRIAL ||--|| TRACE : "has"
  TRIAL ||--o{ GRADER_RESULT : "keeps"
  TRIAL ||--|| COST_RECORD : "measures"
  TRIAL ||--o{ ARTIFACT : "captures"
  GATE_RUN }o--|| BASELINE : "compares to"
```

*Figure 1 — Conceptual entities. Covers FR-2, FR-7, FR-8, FR-9, FR-13, FR-15.*

## 8. Interfaces (requirement level only)

- **Gate command interface.** Existing invocation unchanged (FR-18); new
  behaviour is expressed through existing report outputs plus optional
  trace export. Any new operator options (suite-change allowance, log
  correlation on/off, trace destination) are Phase B interface decisions —
  this SRS requires only that they exist as options, not their names.
- **Task file interface.** Tasks may declare an aggregation rule and an
  optional cost limit in addition to their current graders; undeclared
  aggregation means `all` (FR-1).
- **Judge interface.** The judge response may carry usage information; its
  absence is a valid state (FR-3). Judge verdicts may be wrapped in prose or
  a code fence (FR-11).
- **Report interface.** Machine (JSON) and human (Markdown) reports gain
  additive fields: per-grader results, provenance, latency percentiles,
  per-trial cost, baseline added/removed sections, judge state, trace links.
  No existing field is renamed or removed (NFR-6).
- **Trace interface.** Backend-agnostic: a local-file export always exists
  (FR-14); a reachable backend, when Phase B chooses one, receives the same
  ordered trial trace.

## 9. Scope

**In scope:** FR-1–FR-18 as above (Phases 0–1 of the roadmap).

**Explicitly out:** new grader packs (state / trajectory / pairwise);
judge calibration against human labels; `superApp ab` A/B; agent-mode
(OpenHands conversation) grading; online/production sampling; RAG metrics;
suite growth beyond the existing curated tasks; prompt management; a
leaderboard. Library choices (tracing backend, metric pack) and packaging
decisions are Phase B, not this SRS.

## 10. Constraints and assumptions

**Constraints**

- C-1. Existing exit contract 0/1/2 and N bounds 5–10 (default 7) are a
  public contract consumed by CI and LEF (FR-17).
- C-2. Gate runs use fixed task inputs only — no LLM data generation in gate
  mode (existing `add-eval-gate` behaviour).
- C-3. The gate must work offline with no tracing backend running (FR-14).
- C-4. No new core dependency is assumed; any new dependency is a Phase B
  packaging decision (flagged for Terry's advisory review, not decided here).
- C-5. Python 3.12+; the existing `Grader` protocol and Wilson-CI gate stay
  the spine (roadmap §4).

**Assumptions**

- A-1. Judge responses usually carry usage information; absence is handled
  explicitly rather than assumed (FR-3).
- A-2. Trial artifacts, when captured, are already written under the run's
  output directory (existing pipeline behaviour); this SRS only requires the
  link by trial id.
- A-3. A "seed" applies only where randomness exists (e.g. judge sampling);
  where there is none, provenance records "none".
- A-4. The existing test suite (57 passed at `bb1cc8d`) remains the
  regression baseline for Phase B.

## 11. Diagrams (WHAT level only)

```mermaid title="Gate actors and responsibilities"
flowchart LR
  CI["CI operator"] -->|"superApp gate"| GATE["Gate run"]
  DEV["Developer"] -->|"inspects report + trace"| GATE
  GATE -->|"grades trials"| JUDGE["Judge LLM"]
  GATE -->|"writes"| REPORT["Report: verdict, cost, provenance"]
  GATE -->|"writes"| TRACE["Trial trace"]
  TERRY["Terry (approver)"] -->|"approves SRS / decides open questions"| GATE
```

*Figure 2 — Actors. Covers FR-13, FR-14, FR-17, FR-18; the approval gate is
the Phase A → Phase B boundary.*

```mermaid title="Gate run sequence (requirement level)"
sequenceDiagram
  participant Op as CI operator
  participant G as Gate run
  participant T as Target app
  participant J as Judge LLM
  participant R as Report + trace
  Op->>G: run gate (suite, N)
  G->>T: execute each task N times
  G->>J: grade trials (when configured)
  G->>G: combine graders per declared rule
  G->>R: write per-grader results, measured cost, provenance, trace links
  G-->>Op: exit 0 / 1 / 2
```

*Figure 3 — Gate run contract. Covers FR-1, FR-2, FR-3, FR-7, FR-11, FR-12,
FR-13, FR-17.*

```mermaid title="Gate verdict lifecycle"
stateDiagram-v2
  [*] --> Running
  Running --> Established: first run, no baseline
  Running --> Pass: baseline present, no regression
  Running --> Fail: any task regressed
  Running --> InfraError: suite missing / invalid rule / target down
  Established --> [*]
  Pass --> [*]
  Fail --> [*]
  InfraError --> [*]
```

*Figure 4 — Verdict states. Covers FR-9, FR-10, FR-17. Added/removed tasks
do not move the state on their own (FR-10).*

## Open questions (flagged, not guessed)

1. **Weighted aggregation definition** — what threshold and weight
   normalisation does `weighted` use? Proposed default in FR-1 is only that
   weights must be declared and valid; the exact combination rule is a
   Phase B detail unless Terry rules on it now.
2. **Default aggregation** — `all` is proposed for undeclared tasks (safer
   than today's last-wins). Confirm, or choose `any`.
3. **Trace backend choice** — Phoenix vs Langfuse (roadmap §6 decision 1) is
   deliberately deferred to Phase B; this SRS only requires the local
   fallback (FR-14). If Terry prefers deciding now, say so in the approval.
4. **Judge calibration** — roadmap decision 2 (human-label 20–30 trials now,
   Phase 2) is out of this SRS's scope; confirm Phase 2 placement.
5. **Agent mode** — roadmap decision 3 (Phase 3) likewise out of scope;
   confirm the gate stays scripted-only until then.
6. **Dependency policy** — roadmap decision 4 (`eval` extra vs core) is a
   Phase B packaging call; C-4 assumes no new core dependency.
