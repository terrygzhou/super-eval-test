# EYWA-421 — Phase B design: trace backend (Phoenix via OTel)

**Phase:** B — Architecture Solution (HOW). Derives from the approved Phase A
SRS (`docs/sdlc/EYWA-421-srs.md`, `specs/trace-backend/spec.md`, SHA
`371429ddd9e4457db909cc0632947b3c92364048`) and Terry's approval
(`approved`, reply to the advisory dispatch). Identical US/FR/AC IDs throughout.
**Decision:** option **(b)** — Phoenix via OTel, self-hosted, shared with LEF,
local-file fallback always. Options (a) local-file only and (c) other store are
recorded as rejected (see §1.1). `openspec` CLI still not on PATH, so this
change stays hand-authored in the existing layout; `openspec validate
eywa-421-trace-backend` remains a BUILD first task (Task 1) — do not build
until it passes or the layout delta is recorded.

## 1. Solution overview

### 1.1 Decision and rejected options

| Option | Verdict | Rationale |
|---|---|---|
| (a) Local-file only | Rejected | No shared queryable history; REFLECT keeps parsing files. FR-4/FR-6 unmet. |
| **(b) Phoenix via OTel, self-hosted** | **Chosen** | Matches `docs/diagrams/phoenix-gate-integration.mmd` (span shapes, shared store, REFLECT query); sovereignty-by-design; no hosted bill. Adds one service + one Python dep family. |
| (c) Other store | Rejected | No candidate named in the SRS; would re-open the Type-1 decision for no stated gain. Revisit only if ELv2 (below) blocks a hosted service. |

**ADR-lite (recorded here, not a separate ADR issue — Terry's `approved` was
unqualified):** Phoenix is **ELv2** (not Apache/MIT) — free self-host, but may
not be offered as a hosted/managed service with a substantial feature set.
Fine for the internal gate; a future "Phoenix as a service" offer needs its
own decision. This is a Phase B lock-in, stated now so it is not discovered
late (SPEC REVIEW: SAFETY 1, LEGAL 7). Promote this to a standalone
ADR at the gate audit (EA finding 4); until then this ADR-lite is the record.

### 1.2 Traceability: US → FR/AC → HLD → LLD → task → TC

| US | FR / AC | HLD | LLD | Task | TC |
|---|---|---|---|---|---|
| US-1 | FR-1, FR-2 · AC-1.1, AC-1.2, AC-2.1, AC-2.2 | §2.2 (async, no-op) | `TraceEmitter`, `flush()` | T2, T3 | TC-US1-01…04 |
| US-2 | FR-3, FR-4, FR-5 · AC-3.1–3.2, AC-4.1, AC-4.2, AC-5.1, AC-5.2 | §2.3, §2.4 | span hierarchy, `TraceStore`, local writer | T1, T3, T5 | TC-US2-01…04 |
| US-3 | FR-6, FR-7, FR-12 · AC-6.1, AC-6.2, AC-7.1, AC-12.1, AC-12.2 | §2.3, §2.5 | `trace_query.py`, LEF injection | T5, T7 | TC-US3-01…04 |
| US-4 | FR-8, FR-9, FR-10 · AC-8.1, AC-8.2, AC-9.1, AC-9.2, AC-10.1, AC-10.2 | §2.6 | allow-list, `prune_traces`, cost spans | T3, T6 | TC-US4-01…05 |
| US-5 | FR-11, FR-5 · AC-11.1, AC-11.2, AC-5.1 | §2.7 | `trace:` config, compose service | T1, T4 | TC-US5-01…03 |

## 2. HLD

### 2.1 System context (C4 L1) — covers FR-1–FR-12

```mermaid title="HLD context: gate, Phoenix store, REFLECT"
flowchart LR
  CI["CI operator<br/>superApp gate"] --> GATE["superApp gate<br/>(src/pipeline.py _run_gate_impl)"]
  GATE -->|"always writes"| LOCAL["Local trace files<br/>--output/traces/*.json"]
  GATE -->|"async OTLP/HTTP, BatchSpanProcessor"| PHX["Phoenix (self-hosted)<br/>compose service, localhost only"]
  LEF["LEF / REFLECT"] -->|"cycle id + config version<br/>(config / env, no flags)"| GATE
  LEF -->|"query verdicts (trace_query)"| PHX
  DEV["Developer"] -->|"superApp traces query"| PHX
  GATE -->|"best-effort prune at start"| PHX
```

*Figure 1 — C4 L1 context. Covers FR-1, FR-2, FR-4, FR-5, FR-6, FR-7, FR-11, FR-12.*

### 2.2 Container view (C4 L2) and emission decision — covers FR-1, FR-2

```mermaid title="HLD containers: emission is queued, never in the trial loop"
flowchart TD
  TRIAL["Trial loop (_run_gate_impl)<br/>unchanged: runner → graders → CI"] --> EMIT["TraceEmitter<br/>(src/trace_backend.py)"]
  EMIT -->|"enqueue only"| Q["BatchSpanProcessor<br/>in-process queue"]
  Q -->|"background export, bounded batch"| EXP["OTLP/HTTP exporter<br/>(endpoint from trace: config)"]
  EXP --> PHX["Phoenix"]
  EMIT -->|"flush(timeout=export_timeout_s)<br/>at report assembly, errors swallowed"| REPORT["Report assembly<br/>gate_report.json +<br/>trace_backend fields"]
  REPORT --> EXIT["Exit 0/1/2 (unchanged)"]
```

*Figure 2 — C4 L2. Covers FR-1, FR-2, AC-1.1, AC-1.2, NFR-1, NFR-2.*

**Sync vs async (decided): async by construction.** Span *creation* is a
synchronous enqueue into the OTel `BatchSpanProcessor` queue (microseconds,
in the trial loop); the *export* runs in the processor's background thread.
A slow/stopped backend therefore cannot change the verdict, exit code, or
trial count (FR-1). The only synchronous touch is `flush()` at report
assembly, bounded by `trace.export_timeout_s` (default **2.0 s**), wrapped in
`try/except` — a flush failure sets `trace_backend.status = "fallback"` and
never reaches the exit-code calculation. This is the graceful no-op (FR-2):
`enabled: false` (the default) or a missing `opentelemetry` import selects
`NoOpTraceEmitter`, which still writes the local file.

**No Collector initially (deviation from the diagram, deliberate).** The
diagram's OTel Collector is an optional fan-out, not a need: Phoenix itself
accepts OTLP. Direct gate → Phoenix on `:4318` keeps one service. Inserting a
Collector later is a two-way door (config-only endpoint change); do not add
one until LEF needs a second destination.

### 2.3 Components and responsibilities

| Component | Location | Responsibility | Traces to |
|---|---|---|---|
| `TraceConfig` / config loading | `src/trace_backend.py` | Parse `trace:` block + env overrides; defaults: disabled, localhost, 90-day retention | FR-8–FR-12 |
| `TraceEmitter` (`NoOp` / `Otel`) | `src/trace_backend.py` | Span lifecycle, allow-listed attributes, flush, `last_error` | FR-1–FR-3 |
| Local trace writer | `src/trace_backend.py` | Always writes `--output/traces/gate-<run_id>.json` from `task_entries` | FR-2, FR-5 |
| Provenance collector | `src/trace_backend.py` | Git SHA, suite hash, models, start time, N, seed-or-none | FR-3, AC-3.2 |
| `TraceStore` + `PhoenixTraceStore` / `InMemoryTraceStore` | `src/trace_query.py` | Query by task/time; delete-before (retention) | FR-4, FR-6, FR-9 |
| Query / prune functions + CLI | `src/trace_query.py`, `src/cli.py` (`traces query`, `traces prune`) | Named read path for REFLECT/developer; retention trigger | FR-4, FR-6, FR-9 |
| Phoenix service | `compose.yaml` | Self-hosted store + UI, localhost-bound | FR-11, FR-12 |
| Gate wiring | `src/pipeline.py` `_run_gate_impl` | Create emitter before trials; spans per task/trial; flush before reports | FR-1–FR-3 |

### 2.4 Data and control flow — covers FR-3, FR-5

1. Gate start: load suite → collect provenance → create emitter (no-op if
   disabled) → best-effort prune (bounded, swallowed) → trials unchanged.
2. Per task/trial: existing runner/graders/CI run exactly as today; emitter
   opens `task.{name}` / `trial.{i}` spans around them, recording outcome,
   score, latency (measured `t0` as today), grader types.
3. After `compare_to_baseline`: one `baseline.compare` span per task
   (verdict, CI delta) — only when a baseline was loaded.
4. After `CostTracker.record_trial`: cost attributes land on the task span;
   one `cost.trial` span per trial carries latency/outcome (see LLD §3.3 on
   the per-task aggregation decision).
5. Report assembly: `flush()` → write `gate_report.json` (+ additive
   `trace_backend` block), `gate_report.md`, `gate_report.xml`, `cost.json`,
   and always the local trace file. Exit code logic untouched.

### 2.5 LEF sharing and injection — covers FR-7, FR-12

Default: gate and LEF point at the **same** endpoint
(`http://localhost:4318`), so their spans co-reside (FR-12, AC-12.1). A
separate backend is only an explicit different endpoint on either side
(AC-12.2) — no shared-instance flag, no code change. LEF injects
`lef.cycle_id` and `lef.config_version` via config keys
`trace.lef_cycle_id` / `trace.config_version` or env
`SUPERAPP_LEF_CYCLE_ID` / `SUPERAPP_LEF_CONFIG_VERSION` (env wins). No new
`superApp gate` flags (FR-11). Single-tenant constraint is explicit: spans
carry `superapp.project` (gate) and LEF sets its own; queries filter by
task name, so cross-project bleed is visible in the UI but not conflated.
Multi-tenant isolation / RBAC is **deferred to BUILD+** — see §2.8.

### 2.6 Privacy, retention, cost — covers FR-8–FR-10, NFR-3, NFR-5

- **Allow-list only.** Span attributes are built from an enumerated set
  (task, trial, outcome, score, CI, cost, provenance, LEF ids, text-inclusion
  state). Form values, prompt/output text, and API keys never enter spans by
  default. Text appears only when `trace.include_text: true`, and the run
  span then records `trace.text_included=true` plus
  `trace.text_inclusion_source` (`config` / `env` / `default`) — who/when via
  the run's provenance timestamp (SPEC REVIEW: SAFETY 3, 6; LEGAL 2). The `env`
  source is `SUPERAPP_TRACE_INCLUDE_TEXT` (parsed `1`/`true`/`yes`, case-insensitive;
  precedence env > config > default, as for the LEF ids). The same gate applies
  to the local trace file (see §3.1): it gets the allow-list, the `include_text`
  gate, and the no-API-keys rule — it is retention-exempt, so text there would
  never prune. The allow-list + text opt-in serve the Privacy Act 1988 (Cth) / APPs
  data-residency posture (LEGAL design finding).
- **Residency = endpoint config.** Default is localhost; pointing the
  endpoint elsewhere is an explicit operator decision, not a silent default
  (FR-11, NFR-3). Phase B contract: plain `http://` OTLP, no headers/auth option
  in `TraceConfig` — a non-localhost endpoint that needs https/headers is an
  explicit operator choice recorded in their config, to be promoted to config
  keys only when a second destination appears.
- **Retention default: 90 days** (Phase B default, config-only override via
  `trace.retention_days`; Terry can flip it without code. This is a Phase B
  default, **not** Terry's Q1 answer (his `approved` predated Phase B and
  stated no number) — treat 90 days as the default for Terry to flip at the
  gate audit.
  Enforced by `prune_traces()` — explicit `superApp traces prune` plus a
  best-effort prune at gate start. Local files are **exempt**: they live
  only under `--output` (gitignored) and are the operator's record, not the
  shared store (LEGAL 4). Accepted risk:
   local files have no auto-expiry until the operator prunes/deletes `--output`.
- **Cost:** report gains `trace_backend.records_emitted` (count) — AC-10.1
  picks **count** (not "count and/or size"; QA 5). Per-trial cost attributes
  (tokens, LLM calls, latency, estimated $) stay in `cost.json` and on task
  spans, as today (AC-10.2).

### 2.7 Install / config path — covers FR-11, AC-11.1, AC-11.2

1. `docker compose -f compose.yaml up -d phoenix` (new service, Task 4).
2. Copy `config.example.yaml` → `config.yaml`, uncomment the `trace:` block,
   set `enabled: true`. No `superApp gate` flag changes.
3. Verify: `superApp gate` (existing invocation) writes local traces and
   emits to Phoenix; `superApp traces query --task <name>` returns them.

Backend **off by default** (`enabled: false`): an existing invocation with no
config change gates exactly as today (AC-11.2).

### 2.8 Technology choices, rationale, NFR approach, risks

| Choice | Rationale |
|---|---|
| Python `opentelemetry-api` + `opentelemetry-sdk` + `opentelemetry-exporter-otlp-proto-http` | Repo is Python 3.12; OTel is the diagram's emission standard; lazy import keeps gate working pre-`pip install -e .` (AGENTS.md gotcha). |
| Phoenix self-hosted (`compose.yaml`), localhost-bound `:6006`, `:4317`, `:4318` | Sovereignty; same compose pattern as OpenHands. Tag pinned at BUILD (Task 4) — not assumed here. |
| Direct OTLP, no Collector | One less service; Collector is a future two-way door (§2.2). |
| `httpx` for query/prune (already a dependency) | No new dep for the read path. |
| Retention via `prune_traces()` + Phoenix REST, not a Phoenix-native TTL | Phoenix TTL is not assumed (CE 5); prune is unit-testable against `InMemoryTraceStore`. |

**NFR approach.** Performance: enqueue-only emission; flush bounded 2 s;
no extra trials (NFR-1). Reliability: every emission/flush/prune wrapped;
emitter failures never propagate (NFR-2). Security: localhost bind, no auth
in Phase B, secrets never in spans (NFR-3). Compatibility: report additions
additive only; `CostTracker` API unchanged (NFR-6).

**Risks / mitigations.** (1) Phoenix REST path drift between versions →
pin image at BUILD, verify paths there, abstract behind `TraceStore`
protocol. (2) Baseline discrepancy (CE 7): SRS §6 cites 108 tests at
`c246a08` (EYWA-418 branch, PR #2 unmerged); this worktree collects 57.
BUILD re-states the baseline from the merged head before claiming green —
do not copy 108. (3) Phoenix SQLite volume path → verify against pinned
image in Task 4. (4) Single-tenant store → explicit constraint; RBAC deferred
until a second tenant appears (SAFETY 2).

## 3. LLD

### 3.1 `src/trace_backend.py` — config, provenance, emitter, local writer

```python
@dataclass(frozen=True)
class TraceConfig:
    enabled: bool = False                 # trace.enabled
    endpoint: str = "http://localhost:4318"  # OTLP/HTTP; trace.endpoint
    include_text: bool = False            # trace.include_text / SUPERAPP_TRACE_INCLUDE_TEXT (env > config > default)
    retention_days: int = 90              # trace.retention_days
    export_timeout_s: float = 2.0         # trace.export_timeout_s
    lef_cycle_id: str | None = None       # trace.lef_cycle_id / SUPERAPP_LEF_CYCLE_ID
    config_version: str | None = None     # trace.config_version / SUPERAPP_LEF_CONFIG_VERSION
    @classmethod
    def from_config(cls, cfg: dict, *, env: Mapping[str, str] | None = None) -> TraceConfig: ...

def collect_provenance(suite_dir: str, *, judge_cfg: dict, n_trials: int) -> dict:
    """{started_at (UTC ISO), git_sha, suite_hash (sha256 over sorted suite
    files), models (judge model or 'scripted-only'), n_trials, seed: None}.
    Git SHA via `git rev-parse HEAD` (cwd = repo root, fallback 'unknown').
    Gate has no seed today — record None explicitly, never invent one."""

class TraceEmitter(Protocol):
    def start_run(self, provenance: dict, trace_cfg: TraceConfig) -> None: ...
    def start_task(self, task_name: str) -> None: ...
    def end_task(self, *, outcome: dict, cost: dict | None) -> None: ...
    def trial_span(self, task_name: str, trial: int) -> contextlib.AbstractContextManager: ...
    def baseline_compare(self, task_name: str, entry: dict) -> None: ...
    def flush(self, timeout_s: float) -> int: ...  # returns records emitted
    @property
    def status(self) -> Literal["disabled", "ok", "fallback"]: ...

class NoOpTraceEmitter: ...      # enabled=False or otel import failed
class OtelTraceEmitter: ...      # BatchSpanProcessor + OTLP/HTTP exporter;
                                 # exporter injectable for tests (StubOTLPExporter)
```

**Span shapes (preserved from the diagram, A-1).** Root `gate.run`
(attributes: all provenance + `trace.text_included` + source + `lef.cycle_id`
/ `lef.config_version` when injected) → child `task.{name}` → child
`trial.{i}` (attributes: `trial.passed`, `trial.score`, `trial.latency_s`,
`trial.graders`); sibling `baseline.compare` per task after comparison;
`cost.trial` per trial (latency + outcome). Attribute values are built from
the §2.6 allow-list only; text attributes (`trial.prompt_text`,
`trial.output_text`) added only when `include_text`.

**Local writer.** `write_local_trace(output_dir, *, report, provenance,
trace_cfg, run_id) -> Path` writes
`--output/traces/gate-<run_id>.json` (run_id = UTC timestamp + sha256[:8] of
provenance) containing the same hierarchy as the spans, built from
`task_entries` — independent of the emitter, so it is complete when the
backend is absent, slow, or disabled (FR-5, AC-5.1, AC-5.2). The writer
applies the **same privacy gate as the spans**: allow-listed fields only,
form values / prompt-output text only when `include_text` is on, no API keys
ever (FR-8, AC-8.1). Without this, the retention-exempt local file could
store text the spans omit.

### 3.2 Gate wiring in `src/pipeline.py::_run_gate_impl`

- After `load_suite` / before trials: `TraceConfig.from_config(self.config)`,
  `collect_provenance(...)`, create emitter, best-effort `prune_traces(...)`
  (only when enabled; `try/except`, never blocks).
- Trial loop: wrap each trial in `emitter.trial_span(...)`; record measured
  latency on the span. Existing grading/CI logic untouched.
- After `compare_to_baseline`: `emitter.baseline_compare(...)` per task.
- After `CostTracker.record_trial`: attach cost dict to the task span.
- Report assembly: `records = emitter.flush(config.export_timeout_s)`
  (swallowed), then write reports + local trace file, then set
  `report["trace_backend"] = {enabled, status, endpoint, records_emitted,
  text_included, retention_days}` and `report["trace_local_path"]`.
  Exit-code calculation is after, unchanged.

### 3.3 Cost decision (honest to current code)

`CostTracker.record_trial` aggregates tokens/LLM calls over all N trials per
task — there is no per-trial token capture today, and changing that would
touch existing tests. So: task spans carry the full cost record
(tokens_in/out, llm_calls, tool_calls, estimated_cost_usd, latency_s);
`trial.{i}` spans carry per-trial latency and outcome. AC-10.2 is satisfied
at that split; `test_per_trial_cost_attributes_stored` asserts both halves.
No `CostTracker` signature change (CE 1).

### 3.4 `src/trace_query.py` — the named read path (QA 4, CE 6)

```python
@dataclass(frozen=True)
class TrialTraceView: task: str; trial: int; passed: bool; score: float | None;
                      started_at: datetime; attributes: dict
@dataclass(frozen=True)
class VerdictView: task: str; verdict: str; success_rate: float;
                   started_at: datetime; cycle_id: str | None

class TraceStore(Protocol):
    def query_spans(self, *, task: str, since: datetime | None, until: datetime | None, run_id: str | None = None) -> list[TrialTraceView]: ...  # run_id closes FR-4 "by run" (EA finding 1)
    def delete_before(self, cutoff: datetime) -> int: ...  # returns deleted count

class PhoenixTraceStore(TraceStore): ...  # httpx; REST paths pinned at BUILD
                                         # against the chosen image (Task 5)
class InMemoryTraceStore(TraceStore): ... # tests only; injectable clock

def query_traces_by_task(task, *, since=None, until=None, run_id=None, store=None) -> list[TrialTraceView]: ...
def query_verdicts(task, *, since=None, until=None, run_id=None, store=None) -> list[VerdictView]: ...
def prune_traces(*, retention_days: int, now: datetime | None = None, store=None) -> int:
    """Delete-before now - retention_days. `now` injectable (QA 3);
    gate-start prune passes no `now`; tests pass a fixed one."""
```

CLI: `superApp traces query --task <name> [--since <RFC3339>] [--until
<RFC3339>] [--run-id <id>] [--endpoint <phoenix-base-url>]` and `superApp traces prune
[--retention-days N] [--endpoint ...]`, both printing JSON. Default endpoint
derivation (pinned, T5): take the host from `trace.endpoint` and use port
**6006** for the Phoenix UI/REST base (e.g. `http://localhost:4318` → `http://localhost:6006`).
No gate flags.

### 3.5 Data model / schema

No new DB schema: Phoenix owns span storage (SQLite under its data volume).
The only new persisted shapes are JSON: the local trace file (mirrors span
hierarchy + provenance + report task entries) and the additive
`gate_report.json.trace_backend` block. No migrations.

### 3.6 Configuration

```yaml
# config.example.yaml — trace: block (commented, as with judge:)
# trace:
#   enabled: false
#   endpoint: "http://localhost:4318"
#   include_text: false            # or SUPERAPP_TRACE_INCLUDE_TEXT (env > config > default)
#   retention_days: 90
#   export_timeout_s: 2.0
#   lef_cycle_id: ""        # or SUPERAPP_LEF_CYCLE_ID
#   config_version: ""      # or SUPERAPP_LEF_CONFIG_VERSION
```

### 3.7 Failure handling / recovery

| Failure | Behaviour |
|---|---|
| Backend down at start | NoOp-like emission (flush returns 0), `status: fallback`, local file complete, exit by verdict |
| Backend dies mid-run | Queue absorbs; flush exports what it can; `last_error` from exporter → `fallback` |
| OTel import missing | `NoOpTraceEmitter`, same as disabled; no crash |
| Prune fails | Swallowed; next run or `traces prune` retries |
| Phoenix down at query time | CLI exits 2 with the endpoint in the error; gate unaffected (read path only) |

### 3.8 Security controls

Localhost-only binds; no auth in Phase B (single-operator, explicit
constraint — RBAC deferred, SAFETY 5); allow-listed attributes only; no
secrets in spans; text inclusion is config/env-sourced (`SUPERAPP_TRACE_INCLUDE_TEXT`)
and recorded. Non-localhost endpoints are explicit operator decisions
(plain `http://` in Phase B; see §2.6).

### 3.9 Diagrams (LLD)

```mermaid title="LLD: gate.run span hierarchy (FR-3, FR-10)"
flowchart TD
  RUN["gate.run<br/>provenance, lef ids,<br/>text_included + source"] --> TASK["task.{name}<br/>outcome, CI, cost record"]
  TASK --> TRIAL["trial.{i}<br/>passed, score, latency"]
  RUN --> BASE["baseline.compare<br/>(per task, if baseline)"]
  RUN --> COST["cost.trial (per trial)<br/>latency, outcome"]
```

*Figure 3 — Span hierarchy. Covers FR-3, FR-10, AC-3.1, AC-3.2, AC-10.2.*

```mermaid title="LLD: retention prune (FR-9, AC-9.1)"
flowchart TD
  TRIGGER["Trigger: gate start (best-effort)<br/>or `superApp traces prune`"] --> CALC["cutoff = now - retention_days<br/>(now injectable in tests)"]
  CALC --> DELETE["TraceStore.delete_before(cutoff)"]
  DELETE --> RESULT["Report deleted count;<br/>newer traces untouched"]
```

*Figure 4 — Retention. Covers FR-9, AC-9.1, AC-9.2.*

### 3.10 Test strategy per component

`tests/test_eywa421.py` (the SRS contract names) with injected fixtures:
`StubOTLPExporter` (records spans; `delay_ms`, `fail_after_n`), fixed clock,
`InMemoryTraceStore`, stub suite + stub runner (no live LLM/Phoenix for unit
tests). Demo records (VERIFY): AC-4.2, AC-5.1, AC-6.2, AC-11.2 against a
real Phoenix container, plus one Phoenix-UI screenshot of the emitted run
as visual-truth evidence (Design finding). Full TC list in `test-cases.md`;
every task cites its TC IDs.

## 4. Task plan (summary — full plan in `tasks.md`)

T1 config + provenance + local writer → T2 emitter + report fields →
T3 span wiring in `_run_gate_impl` → T4 Phoenix compose + config block →
T5 query store + `traces` CLI → T6 retention prune → T7 LEF injection +
shared/separate → T8 full `test_eywa421.py` + demos + baseline re-state.
Owner: Chief Engineer (BUILD). Human input needed only at T4 (pin Phoenix
image tag — BUILD verifies, no Terry decision) and T8 demo record.

## 5. Deferred to BUILD (with reasons)

- Phoenix image tag + REST paths + data-volume path — version facts, verified
  against the pinned image (Task 4/5), not assumed here.
- Collector insertion — only if a second destination appears (§2.2).
- RBAC / multi-tenant isolation — single-operator Phase B (§2.5).
- `openspec validate` — CLI not on PATH; Task 1 first step.
- Standalone ADR for the Type-1 (b) / ELv2 decision — ADR-lite in §1.1
  until the gate audit promotes it.
- dt-kb citation for the gate — `kbsearch.sh` was unreadable in this
  worktree (Permission denied); still outstanding, gather at the gate audit.
