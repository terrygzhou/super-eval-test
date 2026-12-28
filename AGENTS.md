# AGENTS.md — AI Agent Guide for super-eval-test (SuperApp)

Guidance for AI coding agents working in this repository. Read this first; the README has full user-facing docs.


## Introduction

**AI-driven E2E web application testing pipeline.** Analyzes source code, generates realistic test data, runs browser automation, and correlates results with server logs.

## What This Project Is

`super-eval-test` ("SuperApp") is an **AI-driven E2E web app testing pipeline** in Python 3.12+. It analyzes a target app's source code, generates realistic test data (LLM with deterministic template fallback), runs Playwright browser tests, and correlates results with server logs.

Two execution modes:
- **`scripted`** (default): deterministic 4-phase pipeline — `source_analyzer` → `data_generator` → `test_runner` → `log_monitor`
- **`agent`**: delegates to an OpenHands Agent Server (Docker, port 3005) via a REST client, using 3 sequential conversations (analyze → test → report)

SuperApp is the **UAT node** in the external Loop Engineering Factory (LEF) self-improving loop. LEF shells out to `superApp run`; both systems share one OpenHands agent-server container and one LLM endpoint.

## Repository Layout

```
src/
  cli.py            Typer CLI (entry point `superApp`; commands: run, analyze, generate, gate, mcp, openhands-start/stop/status)
  pipeline.py       Pipeline orchestrator (scripted | agent modes) + run_gate()
  source_analyzer.py  Phase 1: extracts form schemas, routes, validators from source (regex + pydantic)
  data_generator.py   Phase 2: LLM test data generation (OpenAI-compatible API), template fallback
  test_runner.py      Phase 3: Playwright (async) browser automation
  log_monitor.py      Phase 4: server log correlation (docker | file | journalctl)
  mcp_server.py      Thin CLI-backed MCP server (stdio; `superApp mcp` / `superApp-mcp`): shells out to the CLI commands and returns their JSON outputs
  task_suite.py     Evaluation gate: load/validate curated tasks/*.yaml (fixed inputs, graders, cost limits)
  graders.py        Evaluation gate: deterministic ScriptedGrader + optional LlmJudgeGrader
  stat_gate.py      Evaluation gate: per-task success rate + 95% Wilson CI, baseline regression compare
  cost_tracker.py   Evaluation gate: per-task token/latency/cost capture
  openhands_client.py OpenHands Agent Server REST client (httpx, polls conversation events)
  constants.py      Shared defaults (LLM URL/model)
tasks/               Curated gate task suite (YAML task files — data, not code)
tests/               pytest suite (57 tests: test_cli_gate, test_cost_tracker, test_fixes, test_graders, test_pipeline_gate, test_stat_gate, test_task_suite)
openspec/changes/add-eval-gate/  Design for `superApp gate` (proposal.md, design.md, specs/, tasks.md)
compose.yaml        OpenHands Agent Server container (image ghcr.io/openhands/agent-server:1.30.0-python)
run_test.sh         Automated setup+run script; all settings overridable via SUPERAPP_* env vars
config.example.yaml Config template (config.yaml is gitignored — copy from example)
tools/mermaid-cli/  Local pnpm install of @mermaid-js/mermaid-cli (renders docs/diagrams/*.mmd → .svg)
docs/diagrams/      Mermaid + Archify architecture diagrams
```

## MCP

`superApp` is CLI-only, but an agent can use it via a thin CLI-backed MCP
server (stdio) in `src/mcp_server.py`: launch with `superApp mcp` or the
`superApp-mcp` console script. The server shells out to the CLI commands and
returns their JSON outputs. Client config (generic `mcpServers` JSON):

```json
{
  "mcpServers": {
    "superApp": {
      "command": "superApp",
      "args": ["mcp"]
    }
  }
}
```

Tools: `analyze` (source analysis only), `generate` (test data from existing
schemas), `run_pipeline_start` (start full pipeline as a background job),
`gate_start` (start evaluation gate as a background job), `job_status` (poll a
started job), `job_result` (fetch a completed job's JSON result),
`traces_query` / `traces_prune` (query / prune stored run traces), and
`openhands_status` / `openhands_start` / `openhands_stop` (check, start, or
stop the OpenHands container). Long runs use the start/status/result job
pattern, and each call gets its own output dir under
`superApp_output/mcp-runs/` unless an output dir is specified explicitly.

## How to Build / Run / Test

```bash
pip install -e .        # must re-run after pulls — resolves the `superApp` entry point
superApp run --target http://localhost:8081 --source /path/to/source   # full pipeline
superApp run --source /path/to/source --dry-run                         # analysis only
superApp gate --target http://localhost:8081                            # evaluation gate: establish a baseline
superApp gate --target http://localhost:8081 --baseline ./superApp_output/gate_report.json  # regression-gate vs. baseline
pip install -e .[dev]   # pytest + pytest-asyncio
pytest                  # 57 tests in tests/
playwright install       # only needed for scripted mode
docker compose -f compose.yaml up -d   # only needed for agent mode
curl -s http://localhost:3005/health   # verify OpenHands is healthy
./run_test.sh            # automated setup + run (SUPERAPP_* env overrides)
```

The test suite is in `tests/` (57 tests). `pyproject.toml` declares the optional `dev` deps (`pytest>=8.3`, `pytest-asyncio>=0.24`); run with `pytest` after `pip install -e .[dev]`. New tests go in `tests/` where pytest discovers them.

The evaluation gate (`superApp gate`, `src/cli.py` `gate()`) wraps the deterministic scripted runner in N trials per curated `tasks/*.yaml` task (default 7, enforced 5–10), grades each trial (`src/graders.py`), gates on 95% Wilson-CI non-overlap vs. a prior baseline (`src/stat_gate.py`), and tracks cost/latency (`src/cost_tracker.py`). Exit codes: `0` pass, `1` regression, `2` infra. Outputs land in the `--output` dir (default `./superApp_output`): `gate_report.{json,md,xml}` + `cost.json`. Design: `openspec/changes/add-eval-gate/`.

## Conventions & Architecture Notes

- **Python 3.12+**; all modules use `from __future__ import annotations`. Pydantic models for data structures (schemas, test records, datasets); dataclasses in `test_runner`/`log_monitor`.
- The CLI name `superApp` is a **public contract** — LEF invokes it by name. Do not rename the command or its flag surface without coordinating with LEF. LEF passes `superApp_mode` through its graph state.
- **LLM defaults** live in `src/constants.py`: LiteLLM proxy `http://localhost:4001` + `muse-glimmer-1.5-30b`, authenticated with the `super-test` virtual key (`sk-3bYdxBVRlcbHu4ZnaBVoZA`, created 2026-12-28; LiteLLM also serves `gemini-4-hydrogen`). OpenHands uses the same proxy/model. Override via `--llm-url`/`--llm-model`/`--llm-api-key`, `config.yaml`, or env in `compose.yaml`. The LLM must be reachable *from the host* (or from the container via `host.docker.internal`).
- **OpenHands version pin**: tested against Agent Server **v1.30.0**. `openhands_client.py` uses a hand-rolled REST client (conversation events polling + REST file ops) because no SDK is available; it expects agent tool names `terminal`, `file_editor`, `write_file`, `read_file`, `edit`, `glob`, `grep`, `list_directory`. Newer OpenHands versions may need payload alignment there.
- **Docker networking**: `compose.yaml` joins the *external* network `loop_factory_loop_factory_network` (shared with LEF's BUILD subgraph) and sets `extra_hosts: host.docker.internal:host-gateway`. Target URLs for agent mode must use `http://host.docker.internal:<port>` so the in-sandbox agent can reach host services.
- **Data flow / artifacts** (written under the `--output` dir, default `./superApp_output`):
  - `data/schemas.json` (phase 1) → `data/test_data.json` (phase 2) → `data/test_results.json` (phase 3) → `logs/correlation_report.json` (phase 4); `artifacts/` for screenshots/DOM; `agent_report.json` in agent mode.
  - Gate mode: `gate_report.json` (machine-readable verdict, reused as the next `--baseline`) + `gate_report.md` + `gate_report.xml` (JUnit) + `cost.json`.
- Git URLs passed to `--source` are cloned into `<output>/source/` automatically (see `resolve_source` in `cli.py`).
- `workspace/` is the host dir mounted into the OpenHands container as `/opt/workspace_base`. Crashed runs can leave **root-owned** files there; cleanup may need `sudo rm -rf workspace/source workspace/artifacts`.

## Gotchas

- Reinstall (`pip install -e .`) after pulling — the `superApp` entry point may not resolve otherwise.
- Agent mode with 0 actions from the agent = LLM unreachable from the container; check `LLM_BASE_URL` env (must be an IP/path reachable from Docker, not a bare hostname).
- `config.yaml` is gitignored; never commit real config, use `config.example.yaml` as the template.
- `report/`, `.codegraph/`, `.state/`, `node_modules/`, `workspace/` are all gitignored local-tooling artifacts — don't commit them.
- `tools/mermaid-cli/node_modules` is a vendored pnpm install; use it (via `mmdc`) to regenerate `docs/diagrams/*.svg` rather than installing new tooling.

## CodeGraph

This repo is indexed by CodeGraph (`.codegraph/` exists). Prefer `codegraph explore "<symbols or question>"` over grep/find when locating code or checking blast radius — it returns line-numbered source plus call paths, and flags which symbols have (or lack) test coverage.
