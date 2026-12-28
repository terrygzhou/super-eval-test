# Test cases: EYWA-418 evaluation fidelity & trial traces (Phase B)

Source: SRS `docs/sdlc/EYWA-418-srs.md` (US-1–US-8, FR-1–FR-18, AC-1.1–AC-18.2)
+ Phase B pins AC-1.4–AC-1.6, AC-4.3 (design.md §2.1–§2.2).
Coverage gate: every US ≥1 TC; every TC cites a US and ≥1 AC; every AC ≥1 TC.
Types: `unit` / `integration` / `contract` / `e2e` (demo against a stub target).
Stubbed judge transports and fake targets only — no live LLM needed except demos.

## US-1 — Declared grader aggregation (FR-1, FR-2)

### TC-US1-01 — `all`: scripted fail + judge pass → failed, both retained
- **AC:** AC-1.1, AC-2.1 · **Type:** unit · **Preconditions:** task declares `all` with scripted + llm-judge graders; stub judge passes.
- **Given** a trial whose scripted grader fails and judge passes
- **When** the trial is graded and combined
- **Then** the trial is failed and the record holds one entry per grader (pass/fail, score, detail).

### TC-US1-02 — Undeclared rule defaults to `all`
- **AC:** AC-1.2 · **Type:** unit · **Preconditions:** two-grader task, no `aggregation` key.
- **Given** one grader passes and the other fails
- **When** the trial is combined
- **Then** the trial is failed.

### TC-US1-03 — `weighted` without weights → exit 2, no trials
- **AC:** AC-1.3 · **Type:** unit · **Preconditions:** task declares `weighted` without weights.
- **Given** the suite is loaded
- **When** the gate starts
- **Then** it exits 2 naming the task and no trial runs.

### TC-US1-04 — `any` passes when one grader passes
- **AC:** AC-1.4 · **Type:** unit · **Preconditions:** task declares `any`.
- **Given** scripted fails, judge passes
- **When** the trial is combined
- **Then** the trial passes and both grader results are retained.

### TC-US1-05 — `weighted` passes at/above 0.5 normalised mean
- **AC:** AC-1.5 · **Type:** unit · **Preconditions:** weights `{scripted: 0.6, llm-judge: 0.4}`.
- **Given** scripted scores 1.0, judge scores 1.0 → mean 1.0; and a second case scripted 1.0 / judge 0.0 → mean 0.6
- **When** combined
- **Then** both trials pass.

### TC-US1-06 — `weighted` fails below 0.5 normalised mean
- **AC:** AC-1.6 · **Type:** unit · **Preconditions:** weights `{scripted: 0.6, llm-judge: 0.4}`.
- **Given** scripted scores 0.0, judge scores 1.0 → mean 0.4
- **When** combined
- **Then** the trial fails. (Edge: weights summing ≠ 1.0 are normalised, not rejected.)

### TC-US1-07 — Single-grader trial unchanged
- **AC:** AC-2.2 · **Type:** unit · **Preconditions:** task with exactly one grader.
- **Given** the grader passes (and a second run where it fails)
- **When** combined
- **Then** the record shows only that grader and the combined verdict equals it.

## US-2 — Measured cost and latency (FR-3–FR-6)

### TC-US2-01 — Recorded judge tokens equal response usage
- **AC:** AC-3.1 · **Type:** unit · **Preconditions:** stub judge transport returns usage 120 in / 30 out.
- **Given** a judged trial
- **When** graded
- **Then** recorded usage is 120/30, not a constant.

### TC-US2-02 — Missing usage is unavailable, run completes
- **AC:** AC-3.2 · **Type:** unit · **Preconditions:** stub judge response has no `usage`.
- **Given** a judged trial
- **When** graded
- **Then** usage is marked unavailable and the run completes and grades.

### TC-US2-03 — Per-trial latencies + p50/p95 in report
- **AC:** AC-4.1 · **Type:** unit · **Preconditions:** fake trials with distinct known latencies.
- **Given** N trials with differing latencies
- **When** the run completes
- **Then** the report contains per-trial latencies and p50/p95 aggregates computed from them.

### TC-US2-04 — Per-trial cost under a configured rate table
- **AC:** AC-4.2 · **Type:** unit · **Preconditions:** `config.cost.rate_table` set; stub usage known.
- **Given** a judged trial
- **When** cost is recorded per trial
- **Then** the trial record carries its estimated cost from the rate table.

### TC-US2-05 — No rate table: instrumented, unpriced
- **AC:** AC-4.3 · **Type:** unit · **Preconditions:** no rate table configured.
- **Given** a judged trial with usage
- **When** cost is recorded
- **Then** usage and latency are recorded and `estimated_cost_usd` is 0.0.

### TC-US2-06 — Tool-call count is actual step count
- **AC:** AC-5.1 · **Type:** integration · **Preconditions:** stub target executing exactly 4 steps; N=5.
- **Given** a 4-step trial
- **When** the trial completes
- **Then** its recorded tool-call count is 4 regardless of N.

### TC-US2-07 — Over-`max_cost_usd` passing trial flagged, still passed
- **AC:** AC-6.1 · **Type:** unit · **Preconditions:** task declares `max_cost_usd`; rate table makes the trial exceed it.
- **Given** a passing trial over the limit
- **When** the report is written
- **Then** the trial is flagged over the cost limit and still counts passed.

### TC-US2-08 — No `max_cost_usd` → no cost-limit flags
- **AC:** AC-6.2 · **Type:** unit · **Preconditions:** task declares no cost limit.
- **Given** any trial for that task
- **When** the report is written
- **Then** no trial carries a cost-limit flag.

## US-3 — Report provenance (FR-7, FR-8)

### TC-US3-01 — Provenance block present and complete
- **AC:** AC-7.1 · **Type:** integration · **Preconditions:** stub-target gate run.
- **Given** a completed gate run
- **When** the report is inspected
- **Then** it identifies start time, git SHA, model, judge model, suite hash, N, and seed-or-none.

### TC-US3-02 — Scripted-only run: judge model reads "none"
- **AC:** AC-7.2 · **Type:** integration · **Preconditions:** no judge configured.
- **Given** a scripted-only run
- **When** provenance is inspected
- **Then** the judge-model field reads `"none"` (and model-under-test reads `"none"`).

### TC-US3-03 — Suite-hash mismatch rejects save, baseline untouched
- **AC:** AC-8.1 · **Type:** unit · **Preconditions:** stored baseline with hash H1; new report with hash H2; no allow flag.
- **Given** a baseline save is attempted
- **When** hashes differ
- **Then** the save is rejected naming both hashes and the stored baseline is unchanged.

### TC-US3-04 — Explicit allow saves with the new hash
- **AC:** AC-8.2 · **Type:** unit · **Preconditions:** as TC-US3-03, with `--allow-suite-change`.
- **Given** the allow flag is set
- **When** the save runs
- **Then** the new baseline is saved and records the new suite hash.

### TC-US3-05 — Judge provenance controls: host only, prompt hash, no key
- **AC:** AC-7.1 · **Type:** unit · **Preconditions:** judge configured with `api_key`, endpoint host, and a prompt template + rubric.
- **Given** a completed gate run with a judge
- **When** provenance and trace files are inspected
- **Then** provenance contains `judge_host` (host only, no key) and `judge_prompt_hash` (sha256), and a scan of provenance + trace files finds no `api_key` value.

## US-4 — Symmetric baseline diff (FR-9, FR-10)

### TC-US4-01 — Baseline-only task listed as removed
- **AC:** AC-9.1 · **Type:** unit · **Preconditions:** baseline contains task B absent from current suite.
- **Given** the comparison runs
- **When** B is missing from current
- **Then** B is listed as `removed`, not dropped.

### TC-US4-02 — Current-only task listed as added (established)
- **AC:** AC-9.2 · **Type:** unit · **Preconditions:** current suite adds task C absent from baseline.
- **Given** the comparison runs
- **When** C is new
- **Then** C is listed as `added` (established) with no regressed/improved verdict.

### TC-US4-03 — Removal alone → overall PASS
- **AC:** AC-10.1 · **Type:** unit · **Preconditions:** one task removed, remaining tasks unchanged.
- **Given** the comparison runs
- **When** no task regressed
- **Then** the overall verdict is PASS.

### TC-US4-04 — One CI-indicated regression → overall FAIL
- **AC:** AC-10.2 · **Type:** integration · **Preconditions:** pipeline-shaped entries (key `success_rate`) with one regressed task.
- **Given** a regression indicated by CI non-overlap
- **When** the comparison runs
- **Then** the overall verdict is FAIL (exercises the `success_rate`/`rate` normalisation end-to-end).

## US-5 — Robust judge verdicts (FR-11, FR-12)

### TC-US5-01 — Fenced JSON with surrounding prose parses
- **AC:** AC-11.1 · **Type:** unit · **Preconditions:** judge returns prose + ```json fence with verdict.
- **Given** the fenced response
- **When** graded
- **Then** the verdict is applied and parse success is recorded.

### TC-US5-02 — Prose-only response is a parse miss, run continues
- **AC:** AC-11.2 · **Type:** unit · **Preconditions:** judge returns prose with no JSON object.
- **Given** the prose-only response
- **When** the trial is graded
- **Then** parse failure is recorded and remaining trials complete.

### TC-US5-03 — Unparseable is distinct from a judged fail
- **AC:** AC-12.1 · **Type:** unit · **Preconditions:** one unparseable, one parsed-fail response.
- **Given** both trials
- **When** graded
- **Then** the first is marked `unparseable`, the second is a judged fail — distinguishable in the record.

### TC-US5-04 — Judge down: unavailable, remaining graders grade
- **AC:** AC-12.2 · **Type:** e2e (demo) · **Preconditions:** judge endpoint does not respond; stub target.
- **Given** a run with a configured but unreachable judge
- **When** the run completes
- **Then** the report shows the judge as unavailable and trials grade by the remaining graders.

## US-6 — Trial traces (FR-13–FR-15)

### TC-US6-01 — Failed trial's trace inspectable after the run
- **AC:** AC-13.1 · **Type:** e2e (demo) · **Preconditions:** stub target with a failing trial, no tracing backend.
- **Given** a failed trial in a completed run
- **When** the developer opens its local trace file
- **Then** steps, tool calls, and LLM calls appear in order with timings and outcomes, without re-running.

### TC-US6-02 — Trace records each step's outcome individually
- **AC:** AC-13.2 · **Type:** unit · **Preconditions:** fake `TestRunResult` with passed + failed steps.
- **Given** a mixed-outcome trial
- **When** the trace is built
- **Then** each step's outcome is recorded individually.

### TC-US6-03 — No backend: local-file traces, gate still gates
- **AC:** AC-14.1 · **Type:** integration · **Preconditions:** no tracing backend reachable.
- **Given** a gate run
- **When** it completes
- **Then** traces are written as local files and the gate exits 0, 1, or 2 as its verdict requires.

### TC-US6-04 — Backend stops mid-run: fallback noted, trials still grade
- **AC:** AC-14.2 · **Type:** integration · **Preconditions:** stub exporter that drops after k trials.
- **Given** a mid-run backend failure
- **When** the run completes
- **Then** remaining trials grade, the gate completes, and the report notes the fallback.

### TC-US6-05 — Screenshot linked by trial id
- **AC:** AC-15.1 · **Type:** inspection · **Preconditions:** trial captures a screenshot.
- **Given** the captured artifact
- **When** the trial record / trace is inspected
- **Then** the artifact is linked by trial id.

### TC-US6-06 — No artifacts → no artifact links
- **AC:** AC-15.2 · **Type:** unit · **Preconditions:** trial with no captured artifacts.
- **Given** the trial record
- **When** inspected
- **Then** it shows no artifact links.

### TC-US6-07 — Retention pruning on startup (set vs `None`)
- **AC:** AC-13.1, AC-14.1 · **Type:** unit · **Preconditions:** old and recent `trial-*.json` files in the output traces dir.
- **Given** `config.trace.retention_days` is set
- **When** the gate starts
- **Then** traces older than the limit are pruned and recent traces remain inspectable; with `retention_days` unset (`None`), nothing is pruned.

## US-7 — Optional log correlation in the gate (FR-16)

### TC-US7-01 — Enabled: log error correlated into the trial record
- **AC:** AC-16.1 · **Type:** integration · **Preconditions:** log correlation enabled; stub server log contains an error pattern.
- **Given** a trial with a matching log span
- **When** the trial completes
- **Then** the trial record shows the correlated log error (match-span only).

### TC-US7-02 — Disabled: no correlation, exit contract unchanged
- **AC:** AC-16.2 · **Type:** integration · **Preconditions:** flag off (default).
- **Given** a gate run
- **When** it completes
- **Then** no correlation is attempted and exits are 0/1/2 as before.

## US-8 — Existing gate contract preserved (FR-17, FR-18)

### TC-US8-01 — Pass / regression / infra-error exit 0 / 1 / 2
- **AC:** AC-17.1 · **Type:** e2e (demo) · **Preconditions:** stub target for pass and regression; missing suite for infra error.
- **Given** the three runs
- **When** each completes
- **Then** they exit 0, 1, and 2 respectively.

### TC-US8-02 — N outside 5–10 → exit 2; omitted N → 7
- **AC:** AC-17.2 · **Type:** contract · **Preconditions:** CLI invocation variants.
- **Given** `--n 4` and `--n 11`, then no `--n`
- **When** the gate runs
- **Then** out-of-range exits 2 and the omitted case runs 7 trials per task.

### TC-US8-03 — `run`, `analyze`, `generate` behave as before
- **AC:** AC-18.1 · **Type:** unit (pytest regression) · **Preconditions:** existing test suite.
- **Given** the pre-change suite
- **When** `pytest` runs
- **Then** all baseline tests pass (57 at `b7d3938`) plus new tests.

### TC-US8-04 — Existing gate invocation with no new flags completes
- **AC:** AC-18.2 · **Type:** e2e (demo) · **Preconditions:** pre-change CI invocation.
- **Given** `superApp gate` with no new flags and no config change
- **When** it runs after this change
- **Then** it completes under the new behaviour.

## Coverage check

| US | TCs | ACs covered |
|---|---|---|
| US-1 | TC-US1-01…07 | AC-1.1–AC-1.6, AC-2.1, AC-2.2 |
| US-2 | TC-US2-01…08 | AC-3.1, AC-3.2, AC-4.1–AC-4.3, AC-5.1, AC-6.1, AC-6.2 |
| US-3 | TC-US3-01…05 | AC-7.1, AC-7.2, AC-8.1, AC-8.2 |
| US-4 | TC-US4-01…04 | AC-9.1, AC-9.2, AC-10.1, AC-10.2 |
| US-5 | TC-US5-01…04 | AC-11.1, AC-11.2, AC-12.1, AC-12.2 |
| US-6 | TC-US6-01…07 | AC-13.1, AC-13.2, AC-14.1, AC-14.2, AC-15.1, AC-15.2 |
| US-7 | TC-US7-01…02 | AC-16.1, AC-16.2 |
| US-8 | TC-US8-01…04 | AC-17.1, AC-17.2, AC-18.1, AC-18.2 |

All 40 ACs (36 SRS + 4 Phase B pins) covered; no TC without a US; no US without a TC.
