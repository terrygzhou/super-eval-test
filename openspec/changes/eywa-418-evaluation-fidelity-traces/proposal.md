## Why

EYWA-418's review (`docs/evaluation-review-and-roadmap.md`, commit `bb1cc8d`)
found the existing `superApp gate` is a sound outcome gate (N trials, Wilson 95%
CI, exit 0/1/2) but its fidelity is approximated and its trials are opaque:
multi-grader results are last-wins, judge tokens are hardcoded (400 in / 80 out),
`tool_calls` equals `n_trials`, reports carry no provenance, baseline diffs hide
removed tasks, unparseable judge JSON silently scores as fail, and a failed trial
shows step statuses only. This change specifies Phases 0–1 of that roadmap:
fidelity fixes plus trial traceability — WHAT only; libraries, exporters and
module layout are Phase B (architecture) decisions.

## What Changes

- **Declared grader aggregation** (FR-1, FR-2): a task declares how multiple
  graders combine (`all` / `any` / `weighted`); every grader's result is kept
  per trial instead of being overwritten.
- **Measured cost and latency** (FR-3–FR-6): judge usage read from the judge
  response, per-trial latency with p50/p95, actual step counts as tool calls,
  optional `max_cost_usd` limit.
- **Provenance** (FR-7, FR-8): every report identifies when, where, with what
  models, and against which suite hash it ran; baseline saves guard the hash.
- **Symmetric baseline diff** (FR-9, FR-10): added and removed tasks are
  reported separately; overall verdict rules unchanged.
- **Robust judge parsing** (FR-11, FR-12): first-JSON/code-fence extraction,
  parse success recorded, unparseable / judged-fail / judge-unavailable
  distinguished.
- **Trial traces** (FR-13–FR-15): ordered step / tool-call / LLM-call trace per
  trial, local-file fallback when no tracing backend runs, artifacts linked by
  trial id.
- **Optional log correlation** (FR-16, Should): server-log errors correlated
  into gate trials when enabled, off by default.
- **Contract preserved** (FR-17, FR-18): exit 0/1/2, N bounds 5–10 (default 7),
  and the other `superApp` commands unchanged.

## Capabilities

### New Capabilities

- `grader-aggregation`: FR-1, FR-2 (US-1)
- `measured-cost`: FR-3–FR-6 (US-2)
- `gate-provenance`: FR-7, FR-8 (US-3)
- `baseline-diff`: FR-9, FR-10 (US-4)
- `judge-parsing`: FR-11, FR-12 (US-5)
- `trial-traces`: FR-13–FR-15 (US-6)
- `log-correlation`: FR-16 (US-7)
- `gate-contract`: FR-17, FR-18 (US-8)

### Modified Capabilities

- None at spec level: the existing `add-eval-gate` capabilities
  (`gate-run`, `regression-gating`, `cost-tracking`, `task-suite`) keep their
  behaviour; this change refines how their results are combined, measured,
  attributed, and traced.

## Impact

- **Behaviour**: `superApp gate` reports only (plus optional trace export);
  no new gate command, no change to the exit contract.
- **Dependencies**: none decided here — tracing backend and packaging
  (e.g. optional extra) are Phase B choices. The gate must work with no
  tracing backend running (FR-14).
- **Out of scope** (later phases of the roadmap): new grader packs
  (state / trajectory / pairwise), judge calibration, `superApp ab`, agent-mode
  grading, online sampling, RAG metrics, suite growth.
- **Sources**: `docs/evaluation-review-and-roadmap.md`; `src/pipeline.py`
  (last-wins grading, hardcoded usage), `src/graders.py` (judge parse),
  `src/stat_gate.py` (baseline compare), `src/cost_tracker.py`.
