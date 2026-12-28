# judge-parsing Specification

Behaviour contract for reading LLM-judge verdicts (US-5). IDs are stable:
FR-11, FR-12; AC-11.1–AC-12.2. Full SRS: `docs/sdlc/EYWA-418-srs.md`.

## ADDED Requirements

### Requirement: Robust judge response parsing (FR-11)

The judge grader SHALL extract the first JSON object from the judge response,
including when the response wraps it in prose or a code fence. Whether parsing
succeeded SHALL be recorded per trial.

#### Scenario: Fenced JSON parses (AC-11.1)

- **WHEN** the judge returns a JSON verdict inside a code fence with surrounding prose
- **THEN** the verdict is parsed and applied to the trial
- **AND** the trial records parse success

#### Scenario: No JSON is a parse miss, not a crash (AC-11.2)

- **WHEN** the judge returns prose with no JSON object
- **THEN** the trial records parse failure
- **AND** the gate completes the remaining trials

### Requirement: Judge outcomes distinguished (FR-12)

An unparseable judge response, a judged fail, and a judge that was unavailable
SHALL be three distinguishable outcomes in the trial record. A judge-unavailable
trial SHALL be distinguishable from a scripted-only run in the report.

#### Scenario: Unparseable is not a judged fail (AC-12.1)

- **WHEN** a judge response cannot be parsed
- **THEN** the trial's judge result is marked unparseable, distinct from a
  parsed verdict of fail

#### Scenario: Judge down is visible (AC-12.2)

- **WHEN** the judge endpoint is unavailable for a run that configured a judge
- **THEN** the report shows the judge as unavailable
- **AND** the trials are graded by the remaining graders under the declared rule
