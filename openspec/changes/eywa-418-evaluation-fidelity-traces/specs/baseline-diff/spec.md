# baseline-diff Specification

Behaviour contract for comparing a gate run to a stored baseline (US-4).
IDs are stable: FR-9, FR-10; AC-9.1–AC-10.2. Full SRS:
`docs/sdlc/EYWA-418-srs.md`.

## ADDED Requirements

### Requirement: Symmetric baseline diff (FR-9)

The comparison SHALL report every task in the union of current and baseline
suites: tasks present only in the current suite are reported as added, tasks
present only in the baseline are reported as removed, and tasks in both keep
their regressed / improved / unchanged verdict.

#### Scenario: Removed task is visible (AC-9.1)

- **WHEN** the baseline contains a task absent from the current suite
- **THEN** the report lists that task as removed
- **AND** the task is not silently dropped

#### Scenario: New task is flagged as added (AC-9.2)

- **WHEN** the current suite contains a task absent from the baseline
- **THEN** the report lists that task as added (established)
- **AND** it carries no regressed / improved verdict

### Requirement: Verdict rules preserved (FR-10)

The overall verdict SHALL remain: no baseline → established; any regressed
task → FAIL; otherwise PASS. Added and removed tasks SHALL NOT change the
overall verdict on their own.

#### Scenario: Removal alone does not fail (AC-10.1)

- **WHEN** a task was removed and no remaining task regressed
- **THEN** the overall verdict is PASS (or established, when there is no baseline)

#### Scenario: One regression still fails (AC-10.2)

- **WHEN** one task's CI indicates a significant regression
- **THEN** the overall verdict is FAIL
