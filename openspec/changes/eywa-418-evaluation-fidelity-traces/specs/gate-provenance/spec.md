# gate-provenance Specification

Behaviour contract for attributing a gate run to its inputs and environment
(US-3). IDs are stable: FR-7, FR-8; AC-7.1–AC-8.2. Full SRS:
`docs/sdlc/EYWA-418-srs.md`.

## ADDED Requirements

### Requirement: Provenance block (FR-7)

Every gate report SHALL carry a provenance block identifying: start time, the
source revision (git SHA) under test, the model under test, the judge model
(when a judge ran, otherwise "none"), the hash of the task suite used, the
trial count N, and the seed when one is configured (otherwise "none").

#### Scenario: Report identifies its run (AC-7.1)

- **WHEN** a gate run completes
- **THEN** its report contains start time, git SHA, model, judge model,
  suite hash, N, and seed-or-none

#### Scenario: No-judge run says so (AC-7.2)

- **WHEN** a gate run uses scripted graders only
- **THEN** the provenance judge-model field reads "none", not a model name

### Requirement: Suite-hash guard on baseline save (FR-8)

Saving a baseline SHALL be rejected when the suite hash differs from the
baseline's recorded suite hash, unless the operator explicitly allows a suite
change. A rejected save SHALL leave the previous baseline untouched.

#### Scenario: Changed suite rejected (AC-8.1)

- **WHEN** the suite hash differs from the stored baseline's hash and no
  allow-suite-change option is given
- **THEN** the save is rejected with a diagnostic naming both hashes
- **AND** the stored baseline is unchanged

#### Scenario: Explicit allow saves (AC-8.2)

- **WHEN** the suite hash differs and the operator allows a suite change
- **THEN** the new baseline is saved and records the new suite hash
