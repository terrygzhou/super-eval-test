# EYWA-421 — Phase B task plan (trace backend)

Derived from `design.md` and the approved SRS. Owner for all tasks: Chief
Engineer (BUILD). Each task is one build/test cycle, independently
verifiable, TDD-ready: write the named tests first, then the code. TC IDs
from `test-cases.md`; AC IDs from the SRS. No task changes the exit 0/1/2
contract, N bounds, or `superApp gate` flag surface.

## T1 — TraceConfig, provenance, local trace writer

- **Title:** `src/trace_backend.py`: config + provenance + local writer
- **Done when:** `TraceConfig.from_config` parses the `trace:` block with env
  overrides (env > config > default), including `include_text` via
  `SUPERAPP_TRACE_INCLUDE_TEXT` (parsed `1`/`true`/`yes`); `collect_provenance`
  returns git SHA, suite hash, models, start time, N, seed-or-none;
  `write_local_trace` writes `--output/traces/gate-<run_id>.json` from
  `task_entries` alone, applying the same privacy gate as the spans
  (allow-list + `include_text` gate, no API keys).
- **Dependencies:** none (first task; run `openspec validate
  eywa-421-trace-backend` first — CLI not on PATH at design time).
- **Test expectation:** unit tests for config defaults/precedence and
  provenance (fallback SHA `unknown`, seed `None`).
- **TC IDs:** TC-US2-03, TC-US5-02, TC-US4-01
- **Owner:** Chief Engineer

## T2 — TraceEmitter (NoOp + OTel) and report fields

- **Title:** Emitter protocol, `NoOpTraceEmitter`, `OtelTraceEmitter` with
  injectable exporter, `flush()`; `gate_report.json` gains additive
  `trace_backend` block + `trace_local_path`.
- **Done when:** disabled/missing-OTel → NoOp; enabled → BatchSpanProcessor
  queue; `flush(timeout_s)` bounded and error-swallowed; `status` reports
  `disabled` / `ok` / `fallback` from exporter `last_error`.
- **Dependencies:** T1
- **Test expectation:** `StubOTLPExporter` (delay/fail_after_n) drives
  TC-US1-01…04; assert no exception escapes `flush`.
- **TC IDs:** TC-US1-01, TC-US1-02, TC-US1-03, TC-US1-04, TC-US5-03
- **Owner:** Chief Engineer

## T3 — Span hierarchy wiring in `_run_gate_impl`

- **Title:** `gate.run` → `task.{name}` → `trial.{i}`, `baseline.compare`,
  `cost.trial`; allow-listed attributes; text opt-in recorded.
- **Done when:** one task span per task, one trial span per trial in order,
  `baseline.compare` only when a baseline loaded, cost record on task span,
  `trace.text_included` + source on run span (including an
  env-source case via `SUPERAPP_TRACE_INCLUDE_TEXT`); trial loop logic unchanged.
- **Dependencies:** T1, T2
- **Test expectation:** `test_run_trace_hierarchy_and_provenance`,
  `test_no_text_by_default`, `test_text_opt_in_recorded`,
  `test_per_trial_cost_attributes_stored`.
- **TC IDs:** TC-US2-01, TC-US2-04, TC-US4-01, TC-US4-02, TC-US4-04
- **Owner:** Chief Engineer

## T4 — Phoenix compose service + install/config path

- **Title:** Add `phoenix` service to `compose.yaml` (localhost-bound
  6006/4317/4318, named data volume); uncomment-able `trace:` block in
  `config.example.yaml`; add OTel deps to `pyproject.toml`.
- **Done when:** `docker compose -f compose.yaml up -d phoenix` serves UI on
  `http://localhost:6006` and accepts OTLP on `http://localhost:4318`;
  image tag pinned (BUILD records the tag in compose + a design note);
  Phoenix data-volume path verified against the pinned image.
- **Dependencies:** T2 (config shape)
- **Test expectation:** smoke check only (health + one emitted run visible in
  UI); full coverage in T5/T8 demos.
- **TC IDs:** TC-US5-01
- **Owner:** Chief Engineer (human input: none — pin tag at build)

## T5 — Query store and `superApp traces query`

- **Title:** `src/trace_query.py`: `TraceStore` protocol, `PhoenixTraceStore`
  (httpx), `InMemoryTraceStore`, `query_traces_by_task`, `query_verdicts`;
  `superApp traces query` CLI.
- **Done when:** query by task + time range returns only matches, with a
  `run_id` filter closing FR-4 "by run"; verdicts query returns verdict +
  per-task results with no file read; Phoenix REST paths pinned against the
  T4 image, and the query-endpoint derivation pinned (host from
  `trace.endpoint`, port 6006 for UI/REST).
- **Dependencies:** T3 (span shapes), T4
- **Test expectation:** `test_query_by_task_and_time`,
  `test_reflect_reads_verdicts_from_store`.
- **TC IDs:** TC-US2-02, TC-US3-01, TC-US3-02
- **Owner:** Chief Engineer

## T6 — Retention prune

- **Title:** `prune_traces(retention_days, now=None, store=None)`; `superApp
  traces prune` CLI; best-effort prune at gate start (bounded, swallowed).
- **Done when:** default 90 days (Phase B default, not Terry's Q1 answer —
  Terry to flip), config-only override; injectable clock; explicit CLI and
  gate-start triggers both delete only pre-cutoff traces.
- **Dependencies:** T5
- **Test expectation:** `test_retention_expiry` (fixed clock, InMemory store).
- **TC IDs:** TC-US4-03, TC-US4-05
- **Owner:** Chief Engineer

## T7 — LEF injection and shared/separate backend

- **Title:** `lef.cycle_id` / `lef.config_version` from config/env on the
  run span; shared default (same endpoint) and separate-by-endpoint config.
- **Done when:** env beats config; no new gate flags; default = one store,
  separate endpoint = two stores.
- **Dependencies:** T2, T3
- **Test expectation:** `test_cycle_id_and_config_version_on_run_trace`,
  `test_shared_backend_default`, `test_separate_backend_config`.
- **TC IDs:** TC-US3-03, TC-US3-04
- **Owner:** Chief Engineer

## T8 — Full `tests/test_eywa421.py`, demos, baseline re-state

- **Title:** Assemble all named tests; run demo records (AC-4.2, AC-5.1,
  AC-6.2, AC-11.2) against real Phoenix; re-state the pytest baseline from
  the merged EYWA-418 head (do not copy the SRS's 108 — CE 7).
- **Done when:** `pytest` green including `tests/test_eywa421.py`; demo
  records (incl. one Phoenix-UI screenshot) pasted in the BUILD handoff;
  baseline re-stated from the merged head (57 collected at `a1e9b0b`, not
  the SRS's 108); AC-10.2 stated as the task-span/trial-span split, not a
  per-trial token breakdown; dt-kb citation for the gate recorded.
- **Dependencies:** T1–T7
- **Test expectation:** all 20 TCs in `test-cases.md` executed; Status set
  from actual runs only.
- **TC IDs:** all (TC-US1-01…TC-US5-03)
- **Owner:** Chief Engineer
