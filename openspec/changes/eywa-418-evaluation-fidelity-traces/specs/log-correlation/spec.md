# log-correlation Specification

Behaviour contract for optional server-log correlation in gate trials (US-7,
Should). IDs are stable: FR-16; AC-16.1–AC-16.2. Full SRS:
`docs/sdlc/EYWA-418-srs.md`.

## ADDED Requirements

### Requirement: Optional log correlation, off by default (FR-16)

When log correlation is enabled for a gate run, server-log error patterns
observed during a trial SHALL be correlated into that trial's record. When it
is not enabled, gate behaviour SHALL be exactly as without it, and the exit
contract is unchanged either way.

#### Scenario: Enabled run records log errors per trial (AC-16.1)

- **WHEN** log correlation is enabled and a trial's server log contains an error pattern
- **THEN** the trial record shows the correlated log error

#### Scenario: Default run unaffected (AC-16.2)

- **WHEN** log correlation is not enabled
- **THEN** no log correlation is attempted
- **AND** the gate behaves as it does today, exit 0 / 1 / 2
