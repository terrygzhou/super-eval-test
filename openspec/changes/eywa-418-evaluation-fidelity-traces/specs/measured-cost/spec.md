# measured-cost Specification

Behaviour contract for cost and latency measurement in gate trials (US-2).
IDs are stable: FR-3–FR-6; AC-3.1–AC-6.2. Full SRS: `docs/sdlc/EYWA-418-srs.md`.
Phase B pin (design.md §2.2): with no rate table configured, cost is
instrumented but unpriced — `estimated_cost_usd` is 0.0 and usage/latency are
still recorded (AC-4.3).

## ADDED Requirements

### Requirement: Judge usage from the response (FR-3)

When a judge grader runs, the tokens it consumed SHALL be read from the judge
response's usage information. When a response carries no usage information,
the report SHALL record the usage as unavailable rather than inventing a value.

#### Scenario: Reported tokens equal response usage (AC-3.1)

- **WHEN** a judge response reports 120 tokens in and 30 tokens out for a trial
- **THEN** the trial's recorded usage is 120 in / 30 out (not a fixed constant)

#### Scenario: Missing usage is explicit (AC-3.2)

- **WHEN** a judge response carries no usage information
- **THEN** the trial record marks usage as unavailable
- **AND** the run still completes and grades the trial

### Requirement: Per-trial latency and cost (FR-4)

Each trial SHALL record its own latency and cost. The gate report SHALL
summarise trial latency with p50 and p95 in addition to the total.

#### Scenario: Latency percentiles reported (AC-4.1)

- **WHEN** a gate run completes N trials with differing latencies
- **THEN** the report contains per-trial latencies and p50 and p95 aggregates

#### Scenario: Per-trial cost present (AC-4.2)

- **WHEN** a gate run completes with a configured rate table
- **THEN** each trial record carries its estimated cost

#### Scenario: No rate table still instruments (AC-4.3)

- **WHEN** a gate run completes with no rate table configured
- **THEN** each trial record carries usage and latency, and `estimated_cost_usd` is 0.0 (instrumented, not priced)

### Requirement: Tool calls are actual step counts (FR-5)

The tool-call count for a trial SHALL be the number of steps actually executed
for that trial, not the trial count of the run.

#### Scenario: Tool calls reflect execution (AC-5.1)

- **WHEN** a trial executes 4 steps
- **THEN** its recorded tool-call count is 4, regardless of N

### Requirement: Optional cost limit (FR-6)

A task MAY declare a `max_cost_usd` limit. When declared, a trial whose
estimated cost exceeds the limit SHALL be flagged in the report; exceeding the
limit does not change the trial's pass/fail (grading decides pass/fail).

#### Scenario: Over-limit trial flagged, verdict unaffected (AC-6.1)

- **WHEN** a passing trial's estimated cost exceeds its task's `max_cost_usd`
- **THEN** the trial record is flagged as over the cost limit
- **AND** the trial still counts as passed

#### Scenario: No limit declared, no flag (AC-6.2)

- **WHEN** a task declares no `max_cost_usd`
- **THEN** no trial for that task carries a cost-limit flag
