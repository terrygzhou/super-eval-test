# gate-contract Specification

Behaviour contract preserving the existing gate interface (US-8). IDs are
stable: FR-17, FR-18; AC-17.1–AC-18.2. Full SRS: `docs/sdlc/EYWA-418-srs.md`.

## ADDED Requirements

### Requirement: Exit contract and trial bounds preserved (FR-17)

The gate SHALL keep exit 0 (pass / baseline established), 1 (significant
regression, fail-on-regression active), 2 (infra error), and trial count N
bounded to 5–10 with default 7. A missing or empty suite SHALL still fail
fast with exit 2 before any trial runs.

#### Scenario: Exit codes unchanged (AC-17.1)

- **WHEN** a gate run passes, regresses, or hits an infra error
- **THEN** it exits 0, 1, or 2 respectively, as before this change

#### Scenario: Trial bounds enforced (AC-17.2)

- **WHEN** the operator requests N outside 5–10, or omits N
- **THEN** N outside 5–10 exits 2 and an omitted N runs 7 trials per task

### Requirement: Other commands unchanged (FR-18)

The `run`, `analyze`, and `generate` commands and agent mode SHALL behave as
before; this change adds no flags to them and changes no existing flag.

#### Scenario: Existing commands unaffected (AC-18.1)

- **WHEN** an operator runs `run`, `analyze`, or `generate` as before
- **THEN** behaviour and output are unchanged

#### Scenario: No new required flags (AC-18.2)

- **WHEN** an existing CI invocation of `superApp gate` runs without new flags
- **THEN** it completes under the new behaviour with no configuration change
