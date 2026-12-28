## Why

EYWA-418 Phases 0–1 shipped local traces only; the trace backend was explicitly
deferred to Phase 2 (ADR-022 on EYWA-420, gate ruling on head `c246a08`).
`docs/diagrams/phoenix-gate-integration.mmd` already models OTel spans
(`gate.run` → `task.{name}` → `trial.{i}`, `baseline.compare`, `cost.trial`)
flowing via an OTel Collector to a Phoenix store with a queryable read path,
shared with LEF, and a Phoenix-query feature so REFLECT can read historical
verdicts instead of parsing files. Phases 0–1 do not depend on that backend.
This change specifies the Phase 2 decision — local-file only, Phoenix via OTel,
or another store — and its guardrails (sync/async, no-op when absent, retention,
cost, privacy/data-residency, LEF sharing). WHAT only: no architecture, module
layout, ports, or install mechanics are decided here; those are Phase B.

## What Changes

- **Backend decision (recommended: Phoenix via OTel, self-hosted).** A shared,
  queryable trace store for gate and LEF, with the local-file store retained as
  the always-on fallback (FR-2, FR-5, FR-12). Option (a) local-file only and
  option (c) other store stay recorded as the rejected/alternative options;
  Terry's approval picks the winner (FR-11, AC-11.1).
- **Non-blocking emission.** Traces are emitted without blocking or changing
  the gate verdict or exit code 0/1/2, whether the backend is present, slow,
  or absent (FR-1, FR-2, AC-1.1, AC-1.2, AC-2.1).
- **Trace hierarchy + queryable read path.** One run trace containing
  per-task and per-trial traces, baseline-compare and cost records, with
  run provenance; stored traces are queryable (by task/run/time) without
  parsing local files (FR-3, FR-4, AC-3.1, AC-4.1).
- **REFLECT / LEF read path and cross-project linking.** REFLECT reads
  historical verdicts from the store, not files; gate traces carry the LEF
  cycle id and config version when injected (FR-6, FR-7, AC-6.1, AC-7.1).
- **Guardrails.** Prompt/output text excluded by default (opt-in only),
  retention configurable and enforced, per-run cost/size reported, backend
  endpoint and enable/disable configurable without code change (FR-8–FR-11).
- **Contract preserved.** `superApp gate` exit 0/1/2, N bounds 5–10
  (default 7), and the other `superApp` commands unchanged; no new required
  flags (FR-1, FR-2, AC-1.2, AC-11.2).

## Capabilities

### New Capabilities

- `trace-backend`: FR-1–FR-12 (US-1–US-5) — Phase 2 trace backend decision,
  emission, queryable store, REFLECT read path, privacy/retention/cost
  guardrails, install/config and local-file fallback.

### Modified Capabilities

- None at spec level: the existing `add-eval-gate` capabilities and the
  EYWA-418 change (`eywa-418-evaluation-fidelity-traces`, FR-13–FR-15 trial
  traces) keep their behaviour; this change adds where their traces go and
  how they are read back.

## Impact

- **Behaviour**: `superApp gate` gains optional backend emission and a
  queryable trace store; reports gain additive trace-store fields only.
  No change to the exit contract.
- **Dependencies**: one new external dependency if option (b) is approved
  (Phoenix via OTel, self-hosted); none if (a) wins. Install/config path
  is a Phase B decision, required to be documented and configurable
  (FR-11, AC-11.1).
- **Data**: traces may contain form values / prompt-output text; privacy
  default and retention are Phase 2 guardrails, decided in this SRS
  (FR-8, FR-9), not in build.
- **Out of scope**: building the backend (Phase B / Chief Engineer),
  merging PR #2 for EYWA-418, `superApp ab`, production/online monitoring.
