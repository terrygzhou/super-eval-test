# Evaluation Review & Roadmap — EYWA-418

**Status:** Draft for Terry's review (pre-build). No code changes in this issue.
**Scope:** Review the repo's current agent-evaluation capability, identify gaps and
opportunities, and propose solutions leveraging open-source agentic evaluation
libraries, repos, or products.
**Baseline evidence:** `pytest -q` → **57 passed** (2026-12-28, branch
`agent/enterprise-architect/eywa-418`). Prior design:
`docs/superpowers/specs/2026-09-18-suet-gate-design.md`; prior OpenSpec change:
`openspec/changes/add-eval-gate/`.

---

## 1. Current capability — what exists today

The repo already has a real evaluation layer. It is narrower than "agent
evaluation" in general: it is a **deterministic, scripted regression gate over
web forms**, not an evaluation of the LLM agent itself.

| Capability | Where | What it does well |
|---|---|---|
| `superApp gate` CLI | `src/cli.py:258-352` | CI-native exit contract: `0` pass/established, `1` regression, `2` infra error; fails fast on a missing/empty suite. |
| Curated task suite | `src/task_suite.py`, `tasks/*.yaml` (3 tasks) | Tasks are **data, not code**: fixed inputs, no LLM data generation in gate mode, so runs are comparable across model/prompt changes. |
| N-trial statistical gate | `src/stat_gate.py` | Per-task success rate + **Wilson 95% CI** (stdlib-only); gates only on CI non-overlap vs a stored baseline, never on single-run noise. |
| Graders | `src/graders.py` | `Grader` protocol; deterministic `ScriptedGrader` (all steps passed, no error indicator); optional `LlmJudgeGrader` on a **separate** judge config (reduces self-preference bias), injectable transport for tests. |
| Cost / latency | `src/cost_tracker.py` | Per-task and run totals: tokens, LLM calls, latency, tool calls, estimated USD from a configurable rate table (default 0 = "instrumented, not priced"). |
| Reports | `src/pipeline.py:484-671` | `gate_report.json` + `gate_report.md` + JUnit XML + `cost.json`, written on every gate run. |
| Agent mode (unevaluated) | `src/pipeline.py:106-239`, `src/openhands_client.py` | Three sequential OpenHands conversations (analyze → test → report). Events are counted and printed — **no grading, no trials, no scores**. |
| Scripted 4-phase pipeline | `src/pipeline.py`, `source_analyzer.py`, `data_generator.py`, `test_runner.py`, `log_monitor.py` | Source analysis → LLM data generation (template fallback) → Playwright → server-log correlation. Gate mode bypasses data generation. |

**Verdict on current state:** a sound, honest *outcome* gate for scripted form
flows, with good statistics and a CI contract. Everything agent-shaped — the
OpenHands agent, LLM-generated data, judge quality, cost truth, traces — is
still unmeasured or approximated.

---

## 2. Capability map: testing vs evaluation

The distinction the next build should preserve:

```mermaid title="Current vs target evaluation scope"
flowchart LR
  subgraph NOW["Today: outcome-only, scripted"]
    T1["Task YAML (fixed inputs)"] --> T2["Playwright form run x N"] --> T3["ScriptedGrader / LLM judge"] --> T4["Wilson CI vs baseline -> exit 0/1/2"]
  end
  subgraph TARGET["Target: outcome + trajectory + process"]
    A1["Trial + OTel trace (steps, tools, LLM calls)"] --> A2["Grader pack: state / regex / judge / pairwise / trajectory"] --> A3["Judge calibration vs human labels"] --> A4["Wilson CI + cost p50/p95 + provenance"] --> A5["Gate / A-B / online sampling"]
  end
```

| Dimension | Today | Gap |
|---|---|---|
| **Outcome** (did the form succeed?) | ✅ Wilson-gated | — |
| **Trajectory** (right tool calls, in order, no thrash?) | ❌ steps recorded, never graded | No process grading; a pass via 12 flailing steps scores the same as 3 clean steps. |
| **State / side effects** (DB, API, log outcome?) | ❌ runner steps only; `LogMonitor` not used in gate (`src/pipeline.py:527-614`) | Design doc promised `TestRunner` + `LogMonitor`; gate uses `TestRunner` only. |
| **Judge quality** | ⚠️ single pass, uncalibrated | No human-labeled slice, no agreement metric, no pairwise/position-bias control. |
| **Cost truth** | ⚠️ fabricated when judge enabled | `src/pipeline.py:590-595`: tokens hardcoded `400` in / `80` out per trial, `tool_calls = n_trials` (not actual step counts). |
| **Provenance** | ❌ | Report has no timestamp, git SHA, model/judge model, suite hash, or seed. Two reports cannot be reproduced or attributed. |
| **Agent mode** | ❌ ungraded | The OpenHands agent is the product's headline feature and has no evaluation at all. |
| **A/B comparison** | ❌ deferred in design | `superApp ab` was stubbed as future work; no candidate abstraction exists. |
| **Online / production** | ❌ out of scope | No sampling of live traffic, no drift detection. |

---

## 3. Gaps, ranked

### P0 — Fidelity (cheap, no new dependency, fix first)

1. **Grader combination is last-wins.** `src/pipeline.py:576-580` overwrites
   `grade` for each grader after the first; a scripted fail can be silently
   overwritten by an LLM-judge pass. No aggregation rule (all / any / weighted /
   judge-veto) is declared in the task file.
2. **Cost is estimated, not measured.** Judge usage is not read from the HTTP
   response (`src/graders.py:172-192` discards `usage`); latency is a single
   per-task sum with no p50/p95; `tool_calls` is a placeholder.
3. **No provenance block.** Without model, judge model, suite hash, git SHA and
   timestamp in `gate_report.json`, a baseline is a number with no story.
4. **Baseline diff is asymmetric.** `compare_to_baseline` (`src/stat_gate.py:89`)
   iterates only *current* tasks: a removed task disappears silently, a new task
   is "established" without flagging. Docstring (`src/stat_gate.py:73-77`) also
   describes point-vs-interval comparison while the code uses interval
   non-overlap — minor drift, worth fixing in the same pass.
5. **Judge failure mode is biased.** Unparseable JSON → `passed: False`
   (`src/graders.py:90-94`): a chatty judge looks like a failing app.
   Judge unavailable → silent fallback to scripted, indistinguishable in the
   report unless you read `detail`.

### P1 — Depth (grader packs + calibration + traces)

6. **Only two grader types**, both step-status based. Missing: state/assert
   graders (regex/DOM text, API/DB assertion, log assertion), trajectory
   graders (required/ forbidden tool sequences, step budget), pairwise judge
   (candidate A vs B, position-swapped).
7. **Judge uncalibrated.** No human-labeled golden slice, no agreement
   reporting, no rubric library — every task invents its rubric inline.
8. **No traces.** A failed trial shows step statuses only: no LLM call
   payloads, tool arguments, screenshots linked to the trial, or timing per
   step. Debugging a regression means re-running blind.
9. **Suite is 3 tasks, one form** (`CreateProjectForm`), all scripted. The gate
   cannot distinguish "app regressed" from "this form regressed".

### P2 — Reach (A/B, agent mode, online)

10. **No A/B.** Comparing two models/prompts requires two full gate runs and
    eyeballing; no paired design, no shared baseline, no win/loss verdict.
11. **Agent mode ungraded.** Conversation events are counted (`on_event`
    counter, `src/pipeline.py:174-187`) but never turned into trials:
    success, tool-call count, error count, and duration per conversation are
    all available and unused.
12. **No online evaluation.** Production traffic is never sampled; the gate only
    sees curated tasks.

---

## 4. Open-source library survey — fit for this repo

Constraints that decide the choice: Python 3.12, local/open-weight LLM
(`Qwen3.6-27B` on `:8080`), self-hosted / private-first (EyWALink sovereignty),
offline-capable CI, no new heavy runtime if avoidable, and the existing
`Grader` protocol + Wilson gate should stay the spine.

| Option | What it gives | Fit / verdict |
|---|---|---|
| **Arize Phoenix** ([arize-ai/phoenix](https://github.com/Arize-ai/phoenix)) | OTel/OpenInference tracing (model, retrieval, tool calls), datasets, experiments, LLM/code evaluators, judge-alignment, human annotation, self-hosted (ELv2), `arize-phoenix-otel` / `phoenix-evals` Python packages. | **Adopt (traces + experiments).** Best private-first fit; OTel-native, so instrumentation survives a backend change. Phase 1. |
| **Langfuse** ([langfuse/langfuse](https://github.com/langfuse/langfuse)) | OTel-based traces, datasets, evals, prompt/skill management, self-host or cloud. | **Alternative to Phoenix.** Choose one tracing backend, not both. Langfuse wins on prompt management; Phoenix wins on local single-container + eval depth. *Decision needed (§6).* |
| **DeepEval** ([confident-ai/deepeval](https://github.com/confident-ai/deepeval)) | Rich metric pack (G-Eval, hallucination, answer relevancy, tool correctness…), pytest-style, optional Confident AI cloud. | **Adopt as optional metric pack** behind `Grader` protocol — use its metrics, not its harness. Phase 2. |
| **Promptfoo** ([promptfoo/promptfoo](https://github.com/promptfoo/promptfoo)) | Declarative YAML assertions, many provider/model comparisons, red-teaming, CI-native. | **Borrow, don't embed.** Node-based; use as a companion CLI for prompt/model sweeps, or port its assertion idiom into task YAML. Phase 3 (A/B). |
| **Ragas** ([vibrantlabsai/ragas](https://github.com/vibrantlabsai/ragas)) | RAG metrics: faithfulness, context precision/recall, answer relevancy; test-set generation. | **Only if RAG lands.** SuperApp has no retrieval layer today; do not adopt speculatively. |
| **Inspect AI** ([inspect-ai](https://pypi.org/project/inspect-ai)) | UK AISI benchmark framework: tasks, scorers, reproducible multi-epoch runs. | **Reference / future benchmark suite.** More benchmark-oriented than CI-gate-oriented; revisit if model selection becomes a first-class question. |
| **LangSmith** | Datasets, experiments, traces, Python SDK. | Good, but vendor-tied to LangChain ecosystem; weaker lock-in fit than Phoenix/Langfuse. |
| **OpenAI Evals** | Simple harness with string/JSON/Python/model-graded graders. | Tied to OpenAI models; our judge is a local OpenAI-compatible endpoint, so the *grader idea* transfers, the package adds little. |

**Recommendation:** keep the homegrown spine (task YAML → N trials → Wilson CI
→ exit contract → JUnit). Add **Phoenix (OTel) for traces**, **DeepEval metrics
as an optional grader pack**, and **Promptfoo-style assertions in YAML** for
A/B. Everything else is borrowed ideas, not dependencies. Optional deps live in
a pyproject `eval` extra so the core gate stays dependency-light and offline.

---

## 5. Proposed bridges (by gap)

| Gap | Bridge | Concrete shape |
|---|---|---|
| Last-wins graders | Aggregation rule | Task declares `aggregation: all \| any \| weighted`; `resolve_graders` returns a composite; each grader's `GradeResult` kept per trial in the report (no overwrite). |
| Fabricated cost | Real usage capture | `_http_judge` returns `(content, usage)`; `CostTracker.record_trial` takes per-trial records; report carries per-trial latency + `p50`/`p95` and `max_cost_usd` limit. |
| No provenance | Provenance block | `gate_report.json` gains `run: {started_at, git_sha, model, judge_model, suite_hash, n_trials, seed}`; baseline save rejects a mismatched suite hash unless `--allow-suite-change`. |
| Baseline asymmetry | Symmetric diff | `compare_to_baseline` also reports `removed` tasks; overall verdict unchanged but the report shows them. |
| Judge bias | Robust parse + calibration | Extract first JSON object / code fence; record `judge_parse_ok`. Golden slice: `tasks/calibration/*.yaml` with human labels; `superApp calibrate` reports agreement % and per-rubric confusion; gate warns if agreement < threshold. |
| Grader depth | New grader types | `state` (DOM text/regex/API), `log` (reuses `LogMonitor` error patterns), `trajectory` (required/forbidden sequences, step budget), `pairwise` (A vs B, position swapped, double-judged). |
| No traces | OTel spans | `trial` → `step` → `llm_call` spans with OpenInference conventions; exporter = Phoenix (docker profile) or local JSON file. Trial artifacts (screenshot/DOM) linked by trial id. |
| Suite too thin | Suite growth | ≥1 task per form family + ≥2 judge tasks + calibration slice; suite hash in provenance makes growth safe. |
| No A/B | `superApp ab` | `--candidate-a/--candidate-b` (model/prompt/judge config), paired trials on the same suite, verdict from Wilson CI on the paired win rate; reuses gate engine. |
| Agent mode ungraded | Agent trials | Grade each OpenHands conversation: `execution_status`, event/error counts, tool-call count, duration; N repetitions → same Wilson gate over conversation outcomes. |
| No online eval | Sampling | Phoenix project evaluators on sampled live traces; weekly `superApp gate` against a production-derived (sanitized) task slice. Phase 4, optional. |

---

## 6. Decisions needed from Terry (review before build)

1. **Tracing backend:** Phoenix (single self-hosted container, ELv2) or
   Langfuse (stronger prompt management)? *Recommendation: Phoenix — OTel
   first, and it already fits the "one container" pattern of `compose.yaml`.*
2. **Judge calibration effort:** human-label a 20–30 trial golden slice now, or
   ship the judge uncalibrated and calibrate later? *Recommendation: label a
   small slice in Phase 1 — an uncalibrated judge is a guess with a score.*
3. **Agent mode in scope now?** Grade OpenHands conversations in Phase 3, or
   keep the gate scripted-only and revisit? *Recommendation: Phase 3, after
   fidelity fixes — agent trials are the biggest capability jump.*
4. **Dependency policy:** optional `eval` extra (recommended) vs core deps?
   *Recommendation: extra — CI gate must stay fast and offline.*

---

## 7. Phased plan (with AC → evidence mapping)

### Phase 0 — Fidelity fixes (S, no new deps)
Aggregation rule; real judge usage + per-trial cost/latency percentiles;
provenance block; symmetric baseline diff; robust judge parsing; `LogMonitor`
in gate (optional flag); fix `stat_gate` docstring.
| Acceptance criterion | Evidence artifact |
|---|---|
| Task with scripted + judge graders passes only under the declared aggregation rule | `tests/test_graders.py` composite tests; gate report keeps every grader's result |
| Judge tokens in report equal the `usage` from the judge response (not 400/80) | Stub-transport test asserting token fields; `cost.json` |
| Report contains git SHA, models, suite hash, timestamp | `tests/test_pipeline_gate.py` provenance assertions on `gate_report.json` |
| Removed task appears in baseline diff | `tests/test_stat_gate.py` removed-task case |

### Phase 1 — Traceability (M)
OTel spans per trial/step/LLM call; Phoenix exporter (docker profile) with
local JSON fallback; trial artifact linking.
| Acceptance criterion | Evidence artifact |
|---|---|
| A failed gate trial is openable as a trace showing steps, tool calls, and LLM calls | Phoenix UI screenshot / exported trace JSON in the PR |
| Gate runs with no Phoenix running (JSON exporter) and still exits 0/1/2 | Integration test with `OTEL_EXPORTER=none/json` |
| No new core dependency (OTel in `eval` extra) | `pyproject.toml` extras; `pip install -e .` gate test still passes |

### Phase 2 — Grader depth + calibration (M)
`state`, `log`, `trajectory`, `pairwise` graders; DeepEval metric pack behind
the protocol; golden calibration slice + `superApp calibrate`.
| Acceptance criterion | Evidence artifact |
|---|---|
| Each new grader type has pass/fail unit tests and one task in `tasks/` | `tests/test_graders.py` + suite YAMLs |
| Calibration reports agreement % for the judge vs human labels | `calibrate` output on the golden slice; threshold warning in gate report |
| Pairwise judge swaps positions and reports double-judged win rate | Unit test with scripted transport returning opposite verdicts by position |

### Phase 3 — A/B + agent-mode trials (L)
`superApp ab` with paired trials; OpenHands conversation grading.
| Acceptance criterion | Evidence artifact |
|---|---|
| `superApp ab` verdict matches Wilson CI on paired win rate; same suite, same N | `tests/test_ab.py` with stubbed candidates |
| Agent-mode run produces per-conversation trials (status, tool calls, duration) gated by Wilson CI | Integration test against stubbed OpenHands events |
| Existing `run`/`gate` behaviour unchanged | Full `pytest` green; CLI help diff |

### Phase 4 — Online sampling (L, optional)
Phoenix project evaluators on sampled live traces; weekly production-derived
gate slice.
| Acceptance criterion | Evidence artifact |
|---|---|
| Live traces sampled at configured rate are scored without a batch job | Phoenix evaluator config + sample report |
| Drift in live score vs gate baseline raises a flag in the weekly report | Weekly report artifact |

**Non-goals (all phases):** replacing the gate with a library harness; RAG
metrics until a retrieval layer exists; prompt management UI; multi-model
leaderboard.

**Risks:** small-N power (N=7 gives wide CIs — the gate is deliberately
conservative; do not shrink N); judge drift when the judge model changes
(calibration re-run required); target flakiness masquerading as regression
(keep `--fail-on-regression` off for local runs); Phoenix adds a container to
the local stack (mitigated by JSON fallback).

---

## 8. Suggested next steps

1. Terry reviews §§4–6 and picks the four decisions.
2. Specify + Plan step turns Phases 0–1 into an OpenSpec change (proposal,
   design, tasks) with the AC → evidence tables above as acceptance criteria.
3. Build Phase 0 first — it makes every later phase measurable.
