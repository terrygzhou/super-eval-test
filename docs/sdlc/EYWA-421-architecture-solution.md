# EYWA-421 — Architecture Solution: Phase 2 trace backend (Phoenix via OTel)

**Phase:** B — Architecture Solution (HLD + LLD + task plan). Derives from
`openspec/changes/eywa-421-trace-backend/design.md` + `tasks.md` +
`test-cases.md` on the same change (identical US/FR/AC/TC IDs), and from the
approved Phase A SRS (`docs/sdlc/EYWA-421-srs.md`, SHA
`371429ddd9e4457db909cc0632947b3c92364048`). Terry approved the SRS
(`approved`, reply to the advisory dispatch) — option **(b)**, Phoenix via
OTel, self-hosted, shared with LEF, local-file fallback always.
**Sources (read):** approved SRS + OpenSpec spec; the four `SPEC REVIEW:`
comments in the advisory thread; `src/pipeline.py` (`_run_gate_impl`),
`src/cli.py` (`gate`), `src/cost_tracker.py`, `src/stat_gate.py`,
`docs/diagrams/phoenix-gate-integration.mmd`, `pyproject.toml`,
`compose.yaml`, `config.example.yaml`. `openspec` CLI still not on PATH —
change hand-authored in the existing layout; `openspec validate` is BUILD
Task 1. Baseline note: this worktree collects **57** tests, not the SRS §6
"108 at `c246a08`" (CE 7 — `c246a08` is on the unmerged EYWA-418 branch);
BUILD re-states the baseline from the merged head.

## 1. Solution overview

### 1.1 Decision

| Option | Verdict |
|---|---|
| (a) Local-file only | Rejected — no shared queryable history; FR-4/FR-6 unmet |
| **(b) Phoenix via OTel, self-hosted** | **Chosen** — matches the existing integration diagram; sovereignty-by-design; no hosted bill |
| (c) Other store | Rejected — no candidate named; re-open only if ELv2 blocks a hosted service |

Phoenix is **ELv2** (not Apache/MIT): free self-host, but not offerable as a
hosted/managed service with a substantial feature set — recorded now so the
"Phoenix as a service" idea needs its own decision later (SAFETY 1). This
ADR-lite is promoted to a standalone ADR at the gate audit (EA finding 4).

### 1.2 Traceability: US → FR/AC → HLD → LLD → task → TC

| US | FR / AC | HLD | LLD | Task | TC |
|---|---|---|---|---|---|
| US-1 | FR-1, FR-2 · AC-1.1, AC-1.2, AC-2.1, AC-2.2 | §2.2 async, no-op | `TraceEmitter`, `flush()` | T2, T3 | TC-US1-01…04 |
| US-2 | FR-3, FR-4, FR-5 · AC-3.1–3.2, AC-4.1, AC-4.2, AC-5.1, AC-5.2 | §2.3, §2.4 | span hierarchy, `TraceStore`, local writer | T1, T3, T5 | TC-US2-01…04 |
| US-3 | FR-6, FR-7, FR-12 · AC-6.1, AC-6.2, AC-7.1, AC-12.1, AC-12.2 | §2.3, §2.5 | `trace_query.py`, LEF injection | T5, T7 | TC-US3-01…04 |
| US-4 | FR-8, FR-9, FR-10 · AC-8.1, AC-8.2, AC-9.1, AC-9.2, AC-10.1, AC-10.2 | §2.6 | allow-list, `prune_traces`, cost spans | T3, T6 | TC-US4-01…05 |
| US-5 | FR-11, FR-5 · AC-11.1, AC-11.2, AC-5.1 | §2.7 | `trace:` config, compose service | T1, T4 | TC-US5-01…03 |

## 2. HLD

### 2.1 Context (C4 L1)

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

*Figure 1 — C4 L1. Covers FR-1, FR-2, FR-4, FR-5, FR-6, FR-7, FR-11, FR-12.*

### 2.2 Containers and emission (C4 L2) — FR-1, FR-2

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

**Async, decided.** Span creation is a synchronous enqueue; export runs in
the processor's background thread, so backend latency/slowness/failure cannot
change the verdict, exit code, or trial count (FR-1). The only synchronous
touch is `flush()` at report assembly, bounded by `trace.export_timeout_s`
(default **2.0 s**), `try/except`'d — failure sets
`trace_backend.status = "fallback"`, before exit-code logic. Disabled (the
default) or a missing `opentelemetry` import selects `NoOpTraceEmitter`;
the local file is still written (FR-2, FR-5).

**No Collector initially.** The diagram's Collector is an optional fan-out;
Phoenix accepts OTLP directly (`:4318`), so gate → Phoenix keeps one
service. A Collector is a later, config-only two-way door.

### 2.3 Components

| Component | Location | Responsibility |
|---|---|---|
| `TraceConfig` / config loading | `src/trace_backend.py` | `trace:` block + env overrides; defaults disabled / localhost / 90-day retention |
| `TraceEmitter` (NoOp / Otel) | `src/trace_backend.py` | Span lifecycle, allow-listed attributes, flush, `last_error` |
| Local trace writer + provenance | `src/trace_backend.py` | Always writes `--output/traces/gate-<run_id>.json`; git SHA, suite hash, models, seed-or-none |
| `TraceStore` + `PhoenixTraceStore` / `InMemoryTraceStore` | `src/trace_query.py` | Query by task/time; delete-before (retention) |
| Query / prune + CLI | `src/trace_query.py`, `src/cli.py` (`traces query`, `traces prune`) | Named read path; retention trigger |
| Phoenix service | `compose.yaml` | Self-hosted store + UI, localhost-bound |
| Gate wiring | `src/pipeline.py` `_run_gate_impl` | Emitter before trials; spans per task/trial; flush before reports |

### 2.4 Data / control flow

1. Gate start: load suite → provenance → emitter → best-effort prune
   (bounded, swallowed) → trials unchanged.
2. Per task/trial: existing runner/graders/CI; emitter opens
   `task.{name}` / `trial.{i}` with outcome, score, measured latency.
3. After `compare_to_baseline`: `baseline.compare` span per task (baseline
   loaded only).
4. After `CostTracker.record_trial`: cost attributes on the task span;
   `cost.trial` per trial (latency + outcome — see LLD §3.3).
5. Report assembly: `flush()` → `gate_report.json` (+ additive
   `trace_backend` block), `gate_report.md`, `gate_report.xml`,
   `cost.json`, local trace file. Exit logic untouched.

### 2.5 LEF sharing — FR-7, FR-12

Default: gate and LEF point at the same endpoint
(`http://localhost:4318`); separate backend = explicit different endpoint
on either side (AC-12.2). LEF injects `lef.cycle_id` / `lef.config_version`
via config keys or env `SUPERAPP_LEF_CYCLE_ID` /
`SUPERAPP_LEF_CONFIG_VERSION` (env wins), no new gate flags. Spans carry
`superapp.project`; single-tenant is an explicit constraint, RBAC deferred.

### 2.6 Privacy, retention, cost — FR-8–FR-10

- **Allow-list only** (SAFETY 3, LEGAL 2): task, trial, outcome, score, CI,
  cost, provenance, LEF ids, text-inclusion state. Form values, prompt /
  output text, and API keys appear only when `trace.include_text: true`;
  the run then records `trace.text_included` plus
  `trace.text_inclusion_source` (`config`/`env`/`default`). The `env`
  source is `SUPERAPP_TRACE_INCLUDE_TEXT` (parsed `1`/`true`/`yes`,
  case-insensitive; precedence env > config > default). The same gate applies
  to the local trace file — allow-list, `include_text`, no API keys (see
  §3.1); it is retention-exempt, so text there would never prune. The
  allow-list + text opt-in serve the Privacy Act 1988 (Cth) / APPs
  data-residency posture.
- **Residency = endpoint config**, default localhost. A non-localhost
  endpoint is an explicit operator decision; Phase B contract is plain
  `http://` OTLP with no headers/auth option (promote to config keys only
  when a second destination appears).
- **Retention default 90 days** (Phase B default, config-only override;
  not Terry's Q1 answer — his `approved` predated Phase B and stated no
  number, so treat it as the default for Terry to flip). Enforced by
  `prune_traces()`: explicit `superApp traces prune` + best-effort at gate
  start. Local files are exempt (operator's `--output` record, gitignored);
  accepted risk: no auto-expiry until the operator prunes/deletes `--output`.
- **Cost:** `trace_backend.records_emitted` (count — AC-10.1 picks count,
  not "count and/or size", QA 5); per-trial cost attributes stay in
  `cost.json` and on task spans (AC-10.2).

### 2.7 Install / config path — FR-11, AC-11.1, AC-11.2

1. `docker compose -f compose.yaml up -d phoenix`
2. Copy `config.example.yaml` → `config.yaml`, uncomment the `trace:` block,
   set `enabled: true`. No gate flag changes.
3. Verify: `superApp gate` writes local traces and emits to Phoenix;
   `superApp traces query --task <name>` returns them.

Backend **off by default**: an existing invocation with no config change
gates exactly as today (AC-11.2).

### 2.8 Tech choices, NFRs, risks

| Choice | Rationale |
|---|---|
| `opentelemetry-api` + `-sdk` + `-exporter-otlp-proto-http` | Python 3.12 repo; diagram's emission standard; lazy import survives pre-`pip install -e .` |
| Phoenix self-hosted, localhost `:6006`/`:4317`/`:4318` | Sovereignty; compose pattern as OpenHands. Tag pinned at BUILD, not assumed here |
| Direct OTLP, no Collector | One less service; Collector is a future two-way door |
| `httpx` (existing dep) for query/prune | No new read-path dependency |

**NFRs.** Performance: enqueue-only emission, 2 s flush bound, no extra
trials. Reliability: every emission/flush/prune wrapped; emitter failures
never propagate. Security: localhost binds, no auth Phase B, no secrets in
spans. Compatibility: report additions additive; `CostTracker` unchanged.
**Risks.** Phoenix REST path drift → pin image, verify at BUILD, abstract
behind `TraceStore`. Baseline 57 vs 108 → re-state at BUILD (CE 7). Phoenix
data-volume path → verify against pinned image (Task 4). Single-tenant →
explicit constraint.

## 3. LLD

### 3.1 `src/trace_backend.py`

```python
@dataclass(frozen=True)
class TraceConfig:
    enabled: bool = False
    endpoint: str = "http://localhost:4318"
    include_text: bool = False   # trace.include_text / SUPERAPP_TRACE_INCLUDE_TEXT (env > config > default)
    retention_days: int = 90
    export_timeout_s: float = 2.0
    lef_cycle_id: str | None = None
    config_version: str | None = None
    @classmethod
    def from_config(cls, cfg: dict, *, env=None) -> TraceConfig: ...  # env > config > default

def collect_provenance(suite_dir: str, *, judge_cfg: dict, n_trials: int) -> dict:
    """{started_at (UTC ISO), git_sha, suite_hash (sha256 over sorted suite
    files), models (judge model or 'scripted-only'), n_trials, seed: None}.
    Git SHA via `git rev-parse HEAD` (fallback 'unknown'); gate has no seed
    today — record None explicitly."""

class TraceEmitter(Protocol):
    def start_run(self, provenance: dict, cfg: TraceConfig) -> None: ...
    def start_task(self, task_name: str) -> None: ...
    def end_task(self, *, outcome: dict, cost: dict | None) -> None: ...
    def trial_span(self, task_name: str, trial: int) -> AbstractContextManager: ...
    def baseline_compare(self, task_name: str, entry: dict) -> None: ...
    def flush(self, timeout_s: float) -> int: ...
    @property
    def status(self) -> Literal["disabled", "ok", "fallback"]: ...

class NoOpTraceEmitter: ...   # disabled or otel import failed
class OtelTraceEmitter: ...   # BatchSpanProcessor + OTLP/HTTP; exporter injectable for tests
```

**Span shapes** (diagram A-1 preserved): root `gate.run` (provenance +
`trace.text_included` + source + LEF ids when injected) → `task.{name}` →
`trial.{i}` (`trial.passed`, `trial.score`, `trial.latency_s`,
`trial.graders`); sibling `baseline.compare` per task; `cost.trial` per
trial. Text attributes only when `include_text`.

**Local writer.** `write_local_trace(output_dir, *, report, provenance,
trace_cfg, run_id) -> Path` writes `--output/traces/gate-<run_id>.json`
(run_id = UTC timestamp + sha256[:8] of provenance), same hierarchy as the
spans, built from `task_entries` — complete when the backend is absent,
slow, or disabled (FR-5, AC-5.1, AC-5.2). The writer applies the **same
privacy gate as the spans**: allow-listed fields only, form values /
prompt-output text only when `include_text` is on, no API keys ever
(FR-8, AC-8.1).

### 3.2 Gate wiring (`src/pipeline.py::_run_gate_impl`)

After `load_suite`: `TraceConfig.from_config(self.config)` →
`collect_provenance(...)` → emitter → best-effort `prune_traces(...)`
(enabled only, swallowed). Trial loop wraps each trial in
`emitter.trial_span(...)`; existing grading/CI untouched. After
`compare_to_baseline`: `baseline_compare(...)` per task. After
`CostTracker.record_trial`: cost dict on the task span. Report assembly:
`flush()` → reports + local trace → `report["trace_backend"]` and
`report["trace_local_path"]`. Exit-code logic after, unchanged.

### 3.3 Cost decision (honest to current code)

`CostTracker.record_trial` aggregates tokens/LLM calls over all N trials
per task; no per-trial token capture exists. Task spans carry the full cost
record; `trial.{i}` spans carry per-trial latency and outcome. AC-10.2 is
satisfied at that split; `test_per_trial_cost_attributes_stored` asserts
both halves. No `CostTracker` signature change (CE 1).

### 3.4 `src/trace_query.py` — named read path (QA 4, CE 6)

```python
@dataclass(frozen=True)
class TrialTraceView: task, trial, passed, score, started_at, attributes
@dataclass(frozen=True)
class VerdictView: task, verdict, success_rate, started_at, cycle_id

class TraceStore(Protocol):
    def query_spans(self, *, task, since, until, run_id=None) -> list[TrialTraceView]: ...  # run_id closes FR-4 "by run" (EA finding 1)
    def delete_before(self, cutoff: datetime) -> int: ...

class PhoenixTraceStore(TraceStore): ...   # httpx; REST paths pinned at BUILD
class InMemoryTraceStore(TraceStore): ...  # tests only; injectable clock

def query_traces_by_task(task, *, since=None, until=None, run_id=None, store=None): ...
def query_verdicts(task, *, since=None, until=None, run_id=None, store=None): ...
def prune_traces(*, retention_days, now=None, store=None) -> int:
    """cutoff = now - retention_days; `now` injectable (QA 3)."""
```

CLI: `superApp traces query --task <name> [--since|--until <RFC3339>]
[--run-id <id>] [--endpoint <base-url>]` and `superApp traces prune
[--retention-days N] [--endpoint ...]`, printing JSON. Default endpoint
derivation (pinned, T5): take the host from `trace.endpoint` and use port
**6006** for the Phoenix UI/REST base (e.g. `http://localhost:4318` →
`http://localhost:6006`).

### 3.5 Data model, config, failure handling, security

No new DB schema: Phoenix owns span storage (SQLite under its data volume).
New persisted shapes: the local trace JSON and the additive
`gate_report.json.trace_backend` block. No migrations. `trace:` config
(commented block added to `config.example.yaml`):

```yaml
# trace:
#   enabled: false
#   endpoint: "http://localhost:4318"
#   include_text: false            # or SUPERAPP_TRACE_INCLUDE_TEXT (env > config > default)
#   retention_days: 90
#   export_timeout_s: 2.0
#   lef_cycle_id: ""        # or SUPERAPP_LEF_CYCLE_ID
#   config_version: ""      # or SUPERAPP_LEF_CONFIG_VERSION
```

Failure handling: backend down → `status: fallback`, local file complete;
dies mid-run → queue absorbs, flush exports what it can; OTel import
missing → NoOp; prune failure → swallowed, retried next run; Phoenix down
at query time → CLI exit 2 with endpoint (gate unaffected). Security:
localhost-only binds; no auth Phase B (single-operator); allow-listed
attributes; no secrets in spans; text inclusion config/env-sourced
(`SUPERAPP_TRACE_INCLUDE_TEXT`); residency via endpoint config
(non-localhost = explicit operator decision).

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

**Test strategy.** `tests/test_eywa421.py` with injected `StubOTLPExporter`
(`delay_ms`, `fail_after_n`), fixed clock, `InMemoryTraceStore`, stub
suite/runner. Demos (VERIFY): AC-4.2, AC-5.1, AC-6.2, AC-11.2 against a
real Phoenix container, plus one Phoenix-UI screenshot of the emitted
run as visual-truth evidence. 20 TCs in `test-cases.md` (see §5).

## 4. Task plan

| Task | Title | TC IDs |
|---|---|---|
| T1 | TraceConfig + provenance + local writer (`openspec validate` first) | TC-US2-03, TC-US5-02, TC-US4-01 |
| T2 | TraceEmitter (NoOp/Otel) + `trace_backend` report fields | TC-US1-01…04, TC-US5-03 |
| T3 | Span hierarchy wiring in `_run_gate_impl` | TC-US2-01, TC-US2-04, TC-US4-01, TC-US4-02, TC-US4-04 |
| T4 | Phoenix compose service + config block + OTel deps | TC-US5-01 |
| T5 | Query store + `superApp traces query` | TC-US2-02, TC-US3-01, TC-US3-02 |
| T6 | Retention prune + `traces prune` + gate-start prune | TC-US4-03, TC-US4-05 |
| T7 | LEF injection + shared/separate backend | TC-US3-03, TC-US3-04 |
| T8 | Full `tests/test_eywa421.py` + demos + baseline re-state | all 20 TCs |

Full done-criteria, dependencies, and test expectations per task:
`openspec/changes/eywa-421-trace-backend/tasks.md`. Owner: Chief Engineer.
Human input needed only at T4 (pin Phoenix image tag — BUILD verifies) and
T8 (demo record). No Terry decision blocks BUILD.

## 5. Test cases

`test-cases.md` (change dir + `docs/sdlc/EYWA-421-test-cases.md`,
identical): 20 TCs — US-1: 4, US-2: 4, US-3: 4, US-4: 5, US-5: 3. Every
US acceptance scenario has ≥1 TC; every TC cites a US and ≥1 AC; tasks cite
TC IDs; no TC without a US.

## 6. SPEC REVIEW dispositions (Phase A advisory thread)

- **QA — CONCERNS:** (2) slow/failing fixture → `StubOTLPExporter`
  `delay_ms` / `fail_after_n`, named in T2; (3) retention trigger/clock →
  injectable `now` + gate-start and CLI triggers, T6; (4) named query entry
  point → `query_traces_by_task` / `query_verdicts` + `traces` CLI, T5;
  (5) AC-10.1 picks **count**; (6) AC-5.1 demo uses the enumerated
  steps/tool/LLM order as its assertion list. All addressed.
- **CE — PASS:** integration points as designed (report-assembly hook,
  `CostTracker` untouched, no-op tracer); provenance + LEF injection are
  new work as flagged (T1/T7); Phoenix TTL not assumed (T6); query path is
  a two-repo contract via `trace_query.py`; baseline re-stated (T8).
- **LEGAL — CONCERNS:** PII defined via the allow-list — form values and
  prompt/output text only under text opt-in (T3); retention default 90
  days recorded here, local files explicitly exempt; shared store = same
  metadata-only default, LEF cycle ids are identifiers; licence recorded
  (ELv2, §1.1). All addressed.
- **SAFETY — CONCERNS:** ELv2 recorded; single-tenant explicit, RBAC
  deferred; PII/allow-list + text-inclusion source recorded; retention 90
  days; localhost bind (no auth Phase B); text wording fixed to
  prompt/output text. All addressed; `openspec validate` → Task 1.

## 7. Deferred to BUILD (with reasons)

Phoenix image tag + REST paths + data-volume path (version facts, pinned
and verified at BUILD); Collector insertion (only if a second destination
appears); RBAC / multi-tenant isolation (single-operator Phase B);
`openspec validate` (CLI not on PATH); standalone ADR for the Type-1 (b)
decision (ADR-lite in §1.1 until the gate audit); dt-kb citation for the
gate (still outstanding — `kbsearch.sh` unreadable in this worktree).
