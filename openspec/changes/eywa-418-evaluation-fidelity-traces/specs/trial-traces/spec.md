# trial-traces Specification

Behaviour contract for per-trial traces (US-6). IDs are stable: FR-13–FR-15;
AC-13.1–AC-15.2. Full SRS: `docs/sdlc/EYWA-418-srs.md`. The tracing backend
(technology) is a Phase B decision; these requirements are backend-agnostic.

## ADDED Requirements

### Requirement: Ordered trial trace (FR-13)

Each gate trial SHALL produce a trace recording, in execution order, the
trial's steps, tool calls, and LLM calls, each with its timing and outcome.
A failed trial's trace SHALL be openable without re-running the gate.

#### Scenario: Failed trial traceable after the run (AC-13.1)

- **WHEN** a trial fails and the gate run finishes
- **THEN** the trial's trace lists its steps, tool calls, and LLM calls in
  order with timings
- **AND** the trace can be inspected without re-running the trial

#### Scenario: Trace distinguishes step outcomes (AC-13.2)

- **WHEN** a trial has both passed and failed steps
- **THEN** the trace records each step's outcome individually

### Requirement: Local fallback without a backend (FR-14)

When no tracing backend is reachable, traces SHALL be written as local files
and the gate SHALL still complete with its normal exit code (0 / 1 / 2). Trace
export SHALL NOT be a hard dependency of the gate.

#### Scenario: No backend, gate still gates (AC-14.1)

- **WHEN** no tracing backend is running
- **THEN** traces are written to local files
- **AND** the gate exits 0, 1, or 2 as its verdict requires

#### Scenario: Backend failure does not fail the gate (AC-14.2)

- **WHEN** the tracing backend stops responding mid-run
- **THEN** remaining trials still grade and the gate completes
- **AND** the report notes the fallback

### Requirement: Artifacts linked by trial id (FR-15)

Trial artifacts captured during a trial (e.g. screenshots, saved page state)
SHALL be linked to the trial by its trial id in the trace and the report.

#### Scenario: Artifact resolves to its trial (AC-15.1)

- **WHEN** a trial captures a screenshot
- **THEN** the trial record links the artifact by trial id

#### Scenario: No artifact, no dangling link (AC-15.2)

- **WHEN** a trial captures no artifacts
- **THEN** its record shows no artifact links
