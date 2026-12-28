# Evaluation libraries research — DeepEval, Inspect AI, and peers vs. super-eval-test

**Date:** 2026-12-28 · **Issue:** EYWA-418 · **Author:** Researcher
**Scope:** Do DeepEval / Inspect AI (and Promptfoo, Ragas, Phoenix, Langfuse) fill gaps
in the existing `superApp gate` — or should the homegrown spine stay?

## Executive summary

Keep the homegrown spine. The gate's differentiator is not scoring — it is
*statistical*: curated YAML task suite → N trials → Wilson 95% CI vs. a stored
baseline → exit 0/1/2 (`src/stat_gate.py`, `src/graders.py`). None of the
candidates ships that regression-on-CI contract; each would be an adapter at one
seam, not a replacement. **Recommendation: adopt DeepEval only as an optional
`Grader` (Phase 2, `eval` extra) for richer LLM-judge metrics (G-Eval/DAG),
adopt Inspect AI only if agent-mode grading ever needs sandbox isolation, and
keep trace storage local-file first with Phoenix vs. Langfuse deferred as the
Phase 2 one-way door** — matching the design already approved on `8893d28`.
Promptfoo is the cheapest experiment (YAML assertions, Node CLI) but adds a
second language/runtime for a Python/Playwright project. Ragas is RAG-only —
not a fit for a browser-form E2E gate.

## What this project already has (verified in code)

| Capability | Where | Status |
|---|---|---|
| Task suite as versioned YAML (form, data, graders, cost limits) | `src/task_suite.py`, `tasks/*.yaml` | done |
| N trials per task (default 7, 5–10) | `src/pipeline.py` `run_gate` | done |
| Scripted grader (step pass/fail + error indicators) | `src/graders.py:37` `ScriptedGrader` | done |
| LLM-judge grader, separate judge endpoint, injectable transport | `src/graders.py:98` `LlmJudgeGrader` | done, single JSON `{passed, score}` |
| `Grader` Protocol — new graders are additive | `src/graders.py:30` | extension point |
| Wilson CI + baseline compare (CI non-overlap, not raw-rate delta) | `src/stat_gate.py:35,67` | done, stdlib-only |
| Cost/latency tracking, exit 0/1/2, JSON/MD/JUnit reports | `src/cost_tracker.py`, `src/pipeline.py` | done |
| Judge provenance / per-trial traces | — | Phase B (approved, unbuilt) |

Gaps a library could plausibly close: judge metric richness (rubric → only a
binary+score prompt today), judge calibration, agent-mode grading (OpenHands
traces), trace viewer/backend, and pass@k-style multi-epoch reporting.

## Source inventory (all links verified 200 on 2026-12-28)

| Tool | Source | Licence / owner |
|---|---|---|
| DeepEval | https://github.com/confident-ai/deepeval · https://deepeval.com/docs/metrics-llm-evals | Apache-2.0, Confident AI |
| Inspect AI | https://github.com/UKGovernmentBEIS/inspect_ai · https://inspect.aisi.org.uk/ | MIT, UK AISI / Meridian Labs |
| Promptfoo | https://github.com/promptfoo/promptfoo | MIT, now OpenAI (announced 2026-03-09, still open source) |
| Arize Phoenix | https://github.com/Arize-ai/phoenix | Elastic License 2.0 (source-available, not MIT) |
| Langfuse | https://github.com/langfuse/langfuse | MIT (core) |
| Ragas | https://github.com/vibrantlabsai/ragas | Apache-2.0 |

Comparisons cross-checked against:
https://agnost.ai/blog/inspect-ai-vs-deepeval-vs-promptfoo and
https://evalshift.dev/blog/best-ai-agent-evaluation-tools (both Dec 2026),
plus a head-to-head on one agent (https://woq.si/blog/best-open-source-llm-eval-tools).

## Quality assessment

**DeepEval** — pytest-style Python; 50+ metrics, almost all LLM judges
(1 judge call per metric per case). G-Eval (custom criteria, CoT, 0–1 score,
default threshold 0.5 — same convention as this gate's weighted threshold) and
DAG (decision-tree, more deterministic) are the interesting ones for the judge
seam. Agent metrics (Task Completion, Tool Correctness, Plan Adherence,
Step Efficiency) score full traces via `@observe` — only relevant once agent
mode produces traces. Weakness: judge-heavy cost, and its metrics assume the
model under test is an LLM API, not a browser form. Default judge is OpenAI;
custom `DeepEvalBaseLLM` needed for the local Qwen judge (work, not plug-in).

**Inspect AI** — Task = Dataset + Solver + Scorer, Python, CLI
(`inspect eval` / `inspect eval-set`). Strengths are *execution*, not judging:
built-in ReAct agent, Docker sandbox per sample, 200+ prebuilt benchmarks,
standard errors and pass@k over epochs. Scorers are mostly final-answer checks;
trajectory/tool checks are custom scorers you write. Weakness for this project:
it would run the agent, but super-eval-test's solver is Playwright against a
live web app — Inspect's sandbox model fits code/terminal agents, not browser
forms. Heavy dependency; no CI gate contract (exit codes are yours to wire).

**Promptfoo** — YAML config, Node CLI, assertions + `trajectory:*` checks
(tool-used, tool-sequence, step-count, goal-success), red-teaming, GitHub
Action with pass-rate threshold. Cheapest to try, but Node runtime in a
Python project, and trajectory assertions need trace spans the gate doesn't
emit yet (Phase B traces are the prerequisite).

**Phoenix / Langfuse** — trace stores with eval annotations, not gate
replacements. Phoenix: single container + SQLite, OTel/OpenInference.
Langfuse: MIT core, but production self-host needs ClickHouse + Postgres +
Redis + blob storage. Both deferred in the approved Phase B design; Phoenix
licence is Elastic-2.0, not Apache/MIT (an earlier thread note said
"Apache-2.0 / MIT" — that was imprecise; Phoenix is Elastic-2.0).

**Ragas** — RAG metrics only (faithfulness, context precision/recall).
super-eval-test has no retrieval layer; skip.

## Gap / white-space analysis

- **Judge quality is the real gap**, not framework coverage. The current judge
  returns one JSON blob with no reasoning, no calibration set, no agreement
  check vs. scripted verdict. DeepEval's G-Eval (reasoning + score) or DAG
  would improve this directly, behind the existing `Grader` Protocol — no spine
  change. This is the one adoption worth prototyping.
- **Agent-mode grading is the second gap.** Scripted + LLM-judge graders are
  built for `run` mode (Playwright steps). OpenHands agent traces have no
  grader at all. Inspect's ReAct/agent-bridge model or DeepEval's trace
  metrics both fit here; neither fits the browser gate.
- **Statistics are already better than the libraries'.** Wilson CI on N trials
  with a stored baseline is stricter than DeepEval's per-case threshold or
  Promptfoo's pass-rate. Do not trade this away for a library default.
- **Traces are local files now; a viewer is the only white space.** Phoenix
  is the lower-friction first backend (one container); Langfuse if prompt
  management / datasets are wanted later.

## Recommendation (against this project's needs)

1. **Phase B as approved (BUILD now):** no new dependency. Homegrown spine,
   local-file traces, stdlib-only. This keeps the CI contract and judge
   provenance work unblocked.
2. **Phase 2, first library: DeepEval, as an optional `eval` extra.**
   Implement `DeepEvalGrader(Grader)` mapping `type: deepeval` in task YAML to
   G-Eval/DAG metrics against the local Qwen judge. Keep it opt-in per task so
   CI stays cheap; measure judge–scripted agreement on the existing 3 sample
   tasks before trusting it. Do not adopt the Confident AI cloud.
3. **Phase 2/3, Inspect AI only for agent mode**, if OpenHands grading needs
   isolated execution; otherwise skip — its sandboxing solves a problem the
   browser gate doesn't have.
4. **Trace backend: Phoenix first** (single container, SQLite, OTel), Langfuse
   only if prompt/dataset management becomes a requirement. Set a default
   `retention_days` when either lands.
5. **Skip:** Promptfoo (second runtime, needs Phase B traces first — revisit
   only if red-teaming becomes a requirement), Ragas (no RAG layer).

## Risks / caveats

- DeepEval and Inspect default judges assume hosted models; both need a local
  judge adapter for Qwen. Budget for that, not just `pip install`.
- The Dec 2026 head-to-head (woq.si) found judge *evidence* (history vs.
  final answer only) mattered more than tool choice — Phase B's verbatim
  trace echo is therefore load-bearing for any future judge upgrade.
- Vendor drift: Promptfoo's OpenAI acquisition (2026-03) and Phoenix's
  Elastic-2.0 licence are the two "one-way door" facts to re-check at
  Phase 2 selection.
