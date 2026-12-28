# grader-aggregation Specification

Behaviour contract for combining multiple graders on one trial (US-1).
IDs are stable: FR-1, FR-2; AC-1.1–AC-2.2. Full SRS: `docs/sdlc/EYWA-418-srs.md`.
Phase B pins (design.md §2.1): `any` passes when ≥1 grader passes;
`weighted` passes when the weight-normalised mean of grader scores is ≥ 0.5.
Pinned ACs AC-1.4–AC-1.6 close QA's Phase A blocking finding.

## ADDED Requirements

### Requirement: Declared aggregation rule (FR-1)

A task SHALL declare how its graders combine: `all` (trial passes only if every
grader passes), `any` (trial passes if any grader passes), or `weighted`
(weighted pass/fail threshold, with per-grader weights declared in the task).
When a task declares no rule, `all` SHALL apply. An unknown rule, or a
`weighted` rule without valid weights, SHALL be an infra error (exit 2), not a
trial failure.

#### Scenario: Scripted fail is not overwritten by a judge pass (AC-1.1)

- **WHEN** a task declares `all` and its scripted grader fails while the LLM judge passes
- **THEN** the trial is recorded as failed
- **AND** the report shows both graders' individual results (FR-2)

#### Scenario: Undeclared rule defaults to all (AC-1.2)

- **WHEN** a task with two graders declares no aggregation rule
- **THEN** the trial passes only if every grader passes

#### Scenario: Invalid weighted rule is an infra error (AC-1.3)

- **WHEN** a task declares `weighted` without weights
- **THEN** the gate exits 2 with a diagnostic naming the task
- **AND** no trials are graded

#### Scenario: Any passes when one grader passes (AC-1.4)

- **WHEN** a task declares `any` and one grader passes while another fails
- **THEN** the trial is recorded as passed
- **AND** both graders' individual results are retained (FR-2)

#### Scenario: Weighted passes above threshold (AC-1.5)

- **WHEN** a task declares `weighted` with weights summing to a normalised
  mean grader score of ≥ 0.5
- **THEN** the trial is recorded as passed

#### Scenario: Weighted fails below threshold (AC-1.6)

- **WHEN** a task declares `weighted` with weights summing to a normalised
  mean grader score of < 0.5
- **THEN** the trial is recorded as failed

### Requirement: Per-grader results retained (FR-2)

Every grader's result for a trial SHALL be retained in the gate report, keyed
by grader, so the combined verdict can be audited; no grader result SHALL be
overwritten by a later grader.

#### Scenario: Report keeps every grader result (AC-2.1)

- **WHEN** a trial is graded by scripted and judge graders
- **THEN** the trial record contains one entry per grader with its pass/fail,
  score, and detail

#### Scenario: Single-grader tasks unchanged (AC-2.2)

- **WHEN** a task has exactly one grader
- **THEN** its trial record shows that grader's result and the combined verdict equals it
